# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps lists and guides fresh, moves a dead channel to a copy that works, and reminds you."""
import json
import os
import sys
import threading
import time

import xbmc
import xbmcgui

from resources.lib import af3_hub, common as c, play, refresh, sports, store


class Player(xbmc.Player):
    """When the link that was just opened does not play, the next one in line is tried."""

    def __init__(self):
        super().__init__()
        self.failed = False
        self.started = self.was_on = False
        self.stopped = 0

    def onPlayBackError(self):
        self.failed, self.stopped = True, 0

    def onAVStarted(self):
        self.stopped, self.failed, self.started = 0, False, True

    def onPlayBackStopped(self):
        self.stopped = time.time()
        self.was_on, self.started = self.started, False

    def settle(self):
        """Kodi reports a link that would not open as "stopped", with its own box over the screen. That box is
        what tells it from somebody pressing Stop."""
        if not self.was_on and xbmc.getCondVisibility('Window.IsActive(okdialog)'):
            self.failed, self.stopped = True, 0
        elif time.time() - self.stopped > 3:
            self.stopped = 0
            c.home().clearProperty('ABLive.Playing')

    def next_link(self):
        self.failed = False
        raw = c.home().getProperty('ABLive.Playing')
        if not raw:
            return
        state = json.loads(raw)
        xbmc.sleep(400)
        xbmc.executebuiltin('Dialog.Close(okdialog,true)')       # Kodi's own box: what happens next is said below
        if time.time() - state['at'] > 45 or not state['next']:
            c.home().clearProperty('ABLive.Playing')
            if state.get('key') and self.may_renew(state['key']):
                c.notify(c.T(30469) % state['name'], ms=4000)
                threading.Thread(target=self.renew, args=(state,), daemon=True).start()
            else:
                c.notify(c.T(30465) % state['name'], xbmcgui.NOTIFICATION_WARNING)
            return
        n = state['next'].pop(0)
        state['at'] = time.time()
        c.home().setProperty('ABLive.Playing', json.dumps(state))
        c.log('did not play, next in line: %s' % n['url'])
        c.notify(c.T(30221) % n['name'], ms=3000)
        li = play.item(n['url'], state['name'], state['art'], n['headers'], n['props'], n['live'])
        li.getVideoInfoTag().setTitle(state['name'])
        self.play(li.getPath(), li, bool(state.get('windowed')) and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'))

    @staticmethod
    def may_renew(key):
        """Public playlists replace dead links all the time: worth a look when this one was read over half an hour ago."""
        ch = store.channel(key)
        src = ch and store.source(ch['src'])
        return bool(src and src['type'] == 'm3u' and time.time() - src.get('updated', 0) > 1800 and not c.home().getProperty('ABLive.Refreshing'))

    def renew(self, state):
        old = store.channel(state['key'])
        c.home().setProperty('ABLive.Refreshing', '1')
        try:
            refresh.refresh_source(store.source(old['src']))
            c.touch()
        except Exception as e:
            c.warn('list read again: %r' % e)
            return c.notify(c.T(30465) % state['name'], xbmcgui.NOTIFICATION_WARNING)
        finally:
            c.home().clearProperty('ABLive.Refreshing')
        new = store.channel(state['key'])
        c.log('%s: %s' % (state['name'], 'not in its list any more' if not new else 'a new link' if new['url'] != old['url'] else 'the same link still'))
        if not new:
            c.notify(c.T(30470) % state['name'], xbmcgui.NOTIFICATION_WARNING, ms=7000)
        elif new['url'] == old['url']:
            c.notify(c.T(30465) % state['name'], xbmcgui.NOTIFICATION_WARNING)
        elif not self.isPlaying() and not c.home().getProperty('ABLive.Playing'):    # nobody chose something else meanwhile
            play.live(-1, state['key'], bool(state.get('windowed')))


class Service(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.player = Player()
        self.worker = None
        self.cards_at = self.live_at = 0

    def stop_work(self):
        return self.abortRequested() or self.player.isPlaying()

    def refresh_due(self):
        """Lists, then guides. Gives way to playback and goes on afterwards, one guide at a time."""
        due = c.home().getProperty('ABLive.GuideDue')
        if c.home().getProperty('ABLive.Refreshing') or not store.sources():
            return
        c.home().setProperty('ABLive.Refreshing', '1')
        try:
            refresh.refresh_sources(self.stop_work, force=False)
        except Exception as e:
            c.warn('refresh: %r' % e)
        finally:
            c.home().clearProperty('ABLive.Refreshing')
        try:
            if refresh.refresh_guides(self.stop_work, int(due or 0)) and due:
                if c.home().getProperty('ABLive.GuideDue') == due:
                    c.home().clearProperty('ABLive.GuideDue')
                n = store.rows('SELECT COUNT(DISTINCT c.key) n FROM channels c WHERE EXISTS (SELECT 1 FROM epg WHERE eid=c.eid)')[0]['n']
                c.notify(c.T(30158) % n)
        except Exception as e:
            c.warn('guide: %r' % e)
            c.home().clearProperty('ABLive.GuideDue')
        try:
            if due or time.time() - c.read_json('pics.json', {}).get('at', 0) > 43200:
                refresh.pictures(self.stop_work)
        except Exception as e:
            c.warn('pictures: %r' % e)

    def draw(self):
        try:
            if sports.draw_cards(sports.current(sports.games())):
                c.touch('Sports')
        except Exception as e:
            c.warn('cards: %r' % e)

    @staticmethod
    def quietly(job):
        try:                                    # on Linux this lowers just this thread: Kodi and other add-ons come first
            if sys.platform.startswith('linux'):
                os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 15)
        except (AttributeError, OSError):
            pass
        job()

    def background(self, job):
        if not self.worker or not self.worker.is_alive():
            self.worker = threading.Thread(target=self.quietly, args=(job,), daemon=True)
            self.worker.start()
            return True
        return False

    def remind(self):
        data = c.read_json('user.json', {})
        now = time.time()
        due = [r for r in data.get('reminders', []) if r['start'] <= now + 60]
        if not due:
            return
        user = store.user()
        user['reminders'] = [r for r in user['reminders'] if r['start'] > now + 60]
        store.save_user(user)
        for r in due:
            if r['start'] < now - 900:              # the box was off at the time
                continue
            if xbmcgui.Dialog().yesno(c.T(30222), r['title'], autoclose=30000):
                xbmc.executebuiltin('PlayMedia(%s)' % (c.url(action='live', key=r['key']) if r['key'] else c.url(action='game', id=r['game'])))

    def rows(self):
        """The hub's rows follow the clock, but only while nothing plays and somebody could see them."""
        now = time.time()
        if self.player.isPlaying() or xbmc.getGlobalIdleTime() > 600 or not c.read_json('af3.json', {}).get('window'):
            return
        if now - self.live_at > 600:
            self.live_at = now
            c.touch('Live', 'Sports')
        if now - self.cards_at > 1800 and self.background(self.draw):
            self.cards_at = now

    def run(self):
        c.home().clearProperty('ABLive.Refreshing')
        c.home().clearProperty('ABLive.Playing')
        af3_hub.Tab(self).start()
        ticks = -20                             # let the skin and the box start first
        while not self.waitForAbort(1):
            if self.player.failed:
                self.player.next_link()
            elif self.player.stopped:
                self.player.settle()
            ticks += 1
            if ticks < 0:
                continue
            if ticks == 0:
                af3_hub.convert()
            if ticks == 0 and refresh.seed():   # the public Arabic playlist it starts with
                c.home().setProperty('ABLive.GuideDue', str(int(time.time())))
            if ticks % 30 == 0:
                try:
                    self.remind()
                    self.rows()
                except Exception as e:
                    c.warn('service: %r' % e)
            # nothing heavy in the first two minutes after a start, unless you just asked for it
            asked = ticks % 5 == 0 and c.home().getProperty('ABLive.GuideDue')
            if (asked or (ticks >= 100 and ticks % 300 == 100)) and not self.player.isPlaying():
                self.background(self.refresh_due)
        if self.worker and self.worker.is_alive():
            self.worker.join(4)


if __name__ == '__main__':
    Service().run()
