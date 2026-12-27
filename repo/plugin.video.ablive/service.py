# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps lists and guides fresh, moves a dead channel to a copy that works, and reminds you."""
import json
import os
import socket
import sys
import threading
import time

import xbmc
import xbmcgui

from resources.lib import af3_hub, checkup, common as c, play, refresh, sports, store

REACH = (('iptv-org.github.io', 443), ('1.1.1.1', 443), ('8.8.8.8', 443))


class Player(xbmc.Player):
    """Watches what AB Live started. A link that does not open, never answers or freezes is left for the next one:
    another link of the same channel, then the next channel in the list."""
    MOST = 12                                   # channels passed over in a row before it gives up

    def __init__(self):
        super().__init__()
        self.at = 0                             # which start is being watched
        self.av = self.error = self.ended = self.stopped = 0
        self.on = 0                             # since when it plays
        self.place, self.moved, self.moves = None, 0, False
        self.good, self.stale, self.sized = {}, set(), False
        self.answers = {}                       # start: [when it was asked, what its link said]
        self.online_at = self.hold = self.quiet = self.lag = self.next_lag = 0

    def onPlayBackError(self):
        self.error = time.time()

    def onPlayBackEnded(self):
        self.ended = time.time()

    def onAVStarted(self):
        self.av = time.time()

    def onPlayBackStopped(self):
        self.stopped = time.time()

    def look(self):
        """Four times a second."""
        raw = c.home().getProperty('ABLive.Playing')
        if not raw:
            self.at = 0
            return
        state, now = json.loads(raw), time.time()
        if state['at'] != self.at:
            self.at, self.on, self.hold = state['at'], 0, 0
            self.place, self.moved, self.moves, self.sized = None, now, False, False
            self.quiet, self.lag, self.next_lag = now, self.next_lag, 0
        if not self.on and self.av > self.at and self.isPlaying():
            self.on = self.moved = now
            c.home().setProperty('ABLive.On', str(self.at))
            self.good[state.get('key')] = now
            if state.get('trail'):
                store.seen(state['key'], ok=int(now))
            if len(state.get('trail', ())) > 1:
                store.watched(state['key'])
                c.touch('Live')
        if self.on and not self.sized and now - self.on > 6 and state.get('trail'):
            self.sized = True                   # the real size of the picture, whatever the list calls it
            size = xbmc.getInfoLabel('Player.Process(videoheight)').replace(',', '').strip()
            if size.isdigit():
                store.seen(state['key'], h=int(size))
        if now < self.hold:
            return
        if state.get('check'):
            return self.check(state, raw, now)
        why = self.trouble(state, now)
        if why == 'over':
            c.home().clearProperty('ABLive.Playing')
        elif why:
            self.move_on(state, raw, why)

    def check(self, state, raw, now):
        """Its link is looked at while what was on goes on. A row of quick presses opens only the last channel."""
        ch = store.channel(state['key'])
        if not ch:
            return self.move_on(state, raw, 'not there')
        said = self.answers.get(self.at)
        if not said:
            known = now - self.good.get(state['key'], 0) < 7200 and not play.unnamed(ch)
            self.answers = {self.at: [now, True if known else None]}
            said = self.answers[self.at]
            if not known:
                threading.Thread(target=self.ask, args=(ch, said, len(state['trail']) > 1), daemon=True).start()
                return
        if said[1] is None and now - said[0] < max(5, c.number('skip_after', 10)):
            return
        if not said[1]:
            return self.move_on(state, raw, 'no answer' if said[1] is None else 'its link is dead')
        if c.home().getProperty('ABLive.Playing') == raw:
            self.start(state['key'], state, state['after'], state['trail'][:-1], state.get('again'), True, said[1] == 'hls')

    @staticmethod
    def ask(ch, said, deep):
        try:
            said[1] = play.alive(ch, deep=deep)
        except Exception as e:
            c.warn('%s: %r' % (ch['name'], e))
            said[1] = True

    def trouble(self, state, now):
        """What is wrong with it, in a word. 'over': somebody stopped it. None: nothing."""
        if self.ended > self.at:                # a live channel has no end; a show from the archive does
            return 'ended' if state.get('trail') or not self.on else 'over'
        # These can also be about the one before it, which was still busy when this one was asked for: what counts
        # is that nothing plays a moment later. Kodi can say "stopped" for a link that would not open too: its own box
        # over the screen tells it from somebody pressing Stop.
        if self.isPlaying():
            self.quiet = now
        elif max(self.error, self.stopped) > self.at:
            if xbmc.getCondVisibility('Window.IsActive(okdialog)'):
                xbmc.executebuiltin('Dialog.Close(okdialog,true)')
                self.error = max(self.error, now)
            if self.error > self.at:
                return 'error' if now - self.quiet > .6 else None
            if self.on:
                return 'over' if now - self.stopped > 1 else None
            return 'over' if now - max(self.quiet, self.stopped) > 3 else None
        if not state.get('trail') or not (state['next'] or state.get('after')):
            return None
        limit = max(5, c.number('skip_after', 10))
        if not self.on:
            wait = 25 if state.get('slow') else limit + self.lag
            if xbmc.getInfoLabel('VideoPlayer.VideoCodec') and not xbmc.getCondVisibility('Player.Caching'):     # it is open: a slow start, of the sound for one, is not a dead link
                wait += 10
            return 'no answer' if now - self.at > wait else None
        if xbmc.getCondVisibility('Player.Paused'):
            self.moved = now
            return None
        try:
            place = self.getTime()
        except RuntimeError:
            return None
        if place != self.place:
            self.moves = self.moves or self.place is not None
            self.place = place
            if not xbmc.getCondVisibility('Player.Caching'):
                self.moved = now
        elif not self.moves and not xbmc.getCondVisibility('Player.Caching'):
            self.moved = now                    # some streams never tell the time: only buffering counts then
        return 'froze' if now - self.moved > limit else None

    def move_on(self, state, raw, why):
        now, was_on, limit = time.time(), self.on, max(5, c.number('skip_after', 10))
        if c.home().getProperty('ABLive.Playing') != raw:        # somebody chose another one this moment
            return
        c.log('%s: %s' % (state['name'], why))
        if why in ('no answer', 'froze') and self.isPlaying():
            self.next_lag = 10                  # Kodi may let go of it only when its server gives up
        after = state.get('after') or []
        if after and not self.online():
            if self.isPlaying():                # nothing would open now: wait here for the network
                self.hold = now + 3
                return
            c.home().clearProperty('ABLive.Playing')
            return c.notify(c.T(30476), xbmcgui.NOTIFICATION_WARNING)
        if after and was_on and now - was_on > 30 and not state.get('again'):
            return self.start(state['key'], state, after, [], True)     # it was fine until now: once more first
        if state.get('check') and c.flag('failover', True):         # Kodi never saw it: its other links are channels too
            spare = [x['key'] for x in play.alternates(store.channel(state['key']) or {'base': ''})][:4]
            after = [k for k in spare if k not in state['trail']] + [k for k in after if k not in spare]
        if state['next'] and (not after or now - state.get('first', now) < limit * 1.2):
            return self.next_link(state)
        if state.get('key'):
            store.seen(state['key'], off=int(now))
            self.good.pop(state['key'], None)
            if self.may_renew(state['key']):
                self.stale.add(state['key'])
        trail = state.get('trail') or []
        if was_on and now - was_on > 30:
            trail = trail[-1:]
        while after and len(trail) <= self.MOST:
            key, after = after[0], after[1:]
            if store.off(key) and now - store.health()[key]['off'] < 900:      # found off a little while ago
                continue
            if self.start(key, state, after, trail):
                return
        self.give_up(state, len(trail) > 1)

    def start(self, key, state, after, trail, again=False, checked=False, hls=False):
        windowed = bool(state.get('windowed')) and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(ablive-player.xml)')
        return play.live(-1, key, windowed, after=after, trail=trail, again=again, checked=checked, hls=hls)

    def next_link(self, state):
        n = state['next'].pop(0)
        state['at'] = time.time()
        c.home().setProperty('ABLive.Playing', json.dumps(state))
        c.log('next in line: %s' % n['url'])
        if not state.get('after'):
            c.notify(c.T(30221) % n['name'], ms=3000)
        li = play.item(n['url'], state['name'], state['art'], n['headers'], n['props'], n['live'])
        li.getVideoInfoTag().setTitle(state['name'])
        self.play(li.getPath(), li, bool(state.get('windowed')) and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(ablive-player.xml)'))

    def give_up(self, state, many):
        play.stop()
        if many:                                # a whole row of them: more likely the line than the channels
            store.forgive(state.get('trail', ()))
            self.stale = set()
            return c.notify(c.T(30477), xbmcgui.NOTIFICATION_WARNING)
        if state.get('key') and self.may_renew(state['key']):
            self.stale.discard(state['key'])
            c.notify(c.T(30469) % state['name'], ms=4000)
            threading.Thread(target=self.renew, args=(state,), daemon=True).start()
        else:
            c.notify(c.T(30465) % state['name'], xbmcgui.NOTIFICATION_WARNING)

    def online(self):
        """Is it the channel or the whole network?"""
        if time.time() - self.online_at < 20:
            return True
        for host in REACH:
            try:
                socket.create_connection(host, 2).close()
                self.online_at = time.time()
                return True
            except OSError:
                pass
        return False

    def renew_stale(self):
        """The lists of the channels that were passed over are read again once nothing plays: new links, or none."""
        keys, self.stale = self.stale, set()
        for sid in {ch['src'] for ch in map(store.channel, keys) if ch and self.may_renew(ch['key'])}:
            c.home().setProperty('ABLive.Refreshing', '1')
            try:
                refresh.refresh_source(store.source(sid))
                c.touch()
            except Exception as e:
                c.warn('list read again: %r' % e)
            finally:
                c.home().clearProperty('ABLive.Refreshing')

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
            play.live(-1, state['key'], bool(state.get('windowed')), after=[])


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
        try:
            if not self.stop_work():
                store.shrink()
        except Exception as e:
            c.warn('shrink: %r' % e)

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
        c.home().clearProperty('ABLive.Testing')
        self.test = None
        af3_hub.Tab(self).start()
        ticks = -20                             # let the skin and the box start first
        quarters = 0
        while not self.waitForAbort(.25):
            try:
                self.player.look()
            except Exception as e:
                c.warn('player: %r' % e)
            quarters += 1
            if quarters % 4:
                continue
            want = c.home().getProperty('ABLive.Test')
            if want:
                c.home().clearProperty('ABLive.Test')
                if self.test and self.test.is_alive():
                    self.test.halt = True
                elif want != '-':
                    self.test = checkup.Checkup(want, self.player.online)
                    self.test.start()
            ticks += 1
            if ticks < 0:
                continue
            if ticks == 0:
                af3_hub.convert()
            if ticks == 0 and refresh.mend():   # links pasted with other text around them
                c.home().setProperty('ABLive.GuideDue', str(int(time.time())))
            if ticks == 0 and refresh.seed():   # the public Arabic playlist it starts with
                c.home().setProperty('ABLive.GuideDue', str(int(time.time())))
            if ticks % 30 == 0:
                try:
                    self.remind()
                    self.rows()
                except Exception as e:
                    c.warn('service: %r' % e)
            if self.player.stale and ticks % 5 == 0 and not self.player.isPlaying() and not c.home().getProperty('ABLive.Playing'):
                self.background(self.player.renew_stale)
            # nothing heavy in the first two minutes after a start, unless you just asked for it
            asked = ticks % 5 == 0 and c.home().getProperty('ABLive.GuideDue')
            if (asked or (ticks >= 100 and ticks % 300 == 100)) and not self.player.isPlaying():
                self.background(self.refresh_due)
        if self.test:
            self.test.halt = True
        if self.worker and self.worker.is_alive():
            self.worker.join(4)


if __name__ == '__main__':
    Service().run()
