# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Over the full-screen picture: the play bar, Quick Channels, and the channel list with its groups.
It is an invisible dialog until it is needed, so every key reaches it first."""
import json
import threading
import time

import xbmc
import xbmcgui

from resources.lib import common as c, layout, library, play, store
from resources.lib.screens import BACK, DOWN, LEFT, MENU, RIGHT, SELECT, STOP, UP, focused, li, pick

INFO_KEY, PAUSE, PLAYPAUSE, PAGE_UP, PAGE_DOWN, CH_UP, CH_DOWN, NEXT, PREV, PREV_CH = 11, 12, 229, 5, 6, 184, 185, 14, 15, 186
DIGITS = {58 + n: str(n) for n in range(10)}
DIGITS.update({140 + n: str(n) for n in range(2, 10)})


class Overlay(xbmcgui.WindowXMLDialog):
    ch = None                # what plays
    listed = ()              # the list up and down go through
    gid = 'all'
    result = 'stop'

    def setup(self, ch, listed, gid, guide=None, fresh=False):
        self.ch, self.listed, self.gid = ch, listed or [ch], gid
        self.guide = guide or library.Guide()
        self.own_guide = guide is None
        self.mode, self.until, self.digits, self.digits_at = '', 0, '', 0
        self.opened = time.time() if fresh else 0
        self.side_gid = gid
        self.side_list = self.listed
        self.quick_for = None
        self.ended = False
        self.sleep_at = 0
        return self

    def onInit(self):
        if self.ended:
            return
        self.setFocusId(200)
        if self.opened:
            self.setProperty('wait', '1')
            self.set_mode('toast', 6)
        threading.Thread(target=self.watch, daemon=True).start()

    # ---- the clock behind it

    def watch(self):
        monitor, lost, drawn, armed, gone = xbmc.Monitor(), 0, 0, False, 0
        while not self.ended and not monitor.waitForAbort(.2):
            now = time.time()
            playing = xbmc.getCondVisibility('Player.HasVideo')
            state = c.home().getProperty('ABLive.Playing')
            told = json.loads(state) if state else {}
            waits = bool(told) and c.home().getProperty('ABLive.On') != str(told['at'])     # the service is still at it
            if told.get('key') != self.ch['key'] and self.ch['key'] in told.get('trail', ()):
                self.moved_on(told['key'])
            if playing and self.opened and not waits and xbmc.getCondVisibility('!Player.Caching'):
                self.opened = 0
                self.clearProperty('wait')
            if not self.opened:                 # stopped, or somebody left full screen another way
                full = xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(12901)')
                lost = 0 if playing and full or waits else lost + 1
                if lost > 12:
                    return self.finish('stop' if not playing else 'back')
            else:                               # the service clears this when nothing is left to try
                armed = armed or bool(state)
                if now - self.opened > (90 if state else 40) or (armed and not state and not xbmc.getCondVisibility('Player.HasMedia')):
                    return self.finish('stop')
            # a skin that is loaded anew takes this dialog off the screen without telling it
            gone = 0 if xbmc.getCondVisibility('Window.IsActive(ablive-player.xml)') else gone + 1
            if gone > 9:
                return self.finish('reload')
            if self.mode in ('bar', 'toast') and self.until and now > self.until:
                self.set_mode('')
            if self.digits and now - self.digits_at > 1.6:
                self.jump()
            if self.sleep_at and now > self.sleep_at:
                play.stop()
                return self.finish('stop')
            if self.mode and now - drawn > 20:
                drawn = now
                self.header()

    def moved_on(self, key):
        """That channel is off: the service went on to this one."""
        ch = next((x for x in self.listed if x['key'] == key), None) or store.channel(key)
        if not ch:
            return
        self.ch, self.quick_for = ch, None
        self.opened = time.time()
        self.setProperty('wait', '1')
        if self.mode in ('', 'toast'):
            self.set_mode('toast', 6)
        else:
            self.header()

    def finish(self, how):
        if not self.ended:
            self.result, self.ended = how, True
            if self.own_guide:
                self.guide.close()
            self.close()

    # ---- what it shows

    def set_mode(self, mode, seconds=0):
        self.until = time.time() + seconds if seconds else 0
        if mode in ('bar', 'toast', 'quick'):
            self.header()
        self.mode = mode
        self.setProperty('mode', mode)

    def header(self):
        ch, now = self.ch, time.time()
        on, after = self.guide.at(ch, now)
        put = self.setProperty
        put('logo', ch['logo'] or '')
        put('name', c.show_name(ch['name']))
        put('group', '%s   %s' % (library.number(ch), library.group_name(ch['grp'] or '')))
        put('title', library.tidy(on['title'])[0] if on else c.T(30405))
        put('time', c.clock(on['start']) if on else '')
        put('span', '%s – %s' % (c.clock(on['start']), c.clock(on['stop'])) if on else '')
        put('left', c.T(30410) % max(0, int(on['stop'] - now) // 60) if on else '')
        put('next', library.tidy(after['title'])[0] if after else '')
        put('ntime', c.clock(after['start']) if after else '')
        put('fav', '1' if ch['key'] in store.user()['favs'] else '')
        done = (now - on['start']) / max(1, on['stop'] - on['start']) if on else 0
        try:
            self.getControl(110).setWidth(max(1, int(1766 * done)))
        except RuntimeError:
            pass

    def row(self, ch, now):
        on, _after = self.guide.at(ch, now)
        out = li(c.show_name(ch['name']), icon=ch['logo'] or ICON_TV, num=library.number(ch), playing=1 if ch['key'] == self.ch['key'] else '')
        if on:
            out.setProperties({'now': library.tidy(on['title'])[0], 'pct': '1', 'plot': on['descr'] or on['sub'] or '',
                               'meta': '%s – %s   •   %s' % (c.clock(on['start']), c.clock(on['stop']), c.T(30410) % max(0, int(on['stop'] - now) // 60))})
        return out

    def near(self, listed, span):
        """The part of a long list around what plays."""
        at = next((i for i, x in enumerate(listed) if x['key'] == self.ch['key']), 0)
        a = max(0, min(at - span, len(listed) - 2 * span))
        return a, listed[a:a + 2 * span], at - a

    def quick(self):
        if self.quick_for != self.ch['key']:
            self.quick_for = self.ch['key']
            self.quick_from, part, at = self.near(self.listed, 25)
            box, now = self.getControl(300), time.time()
            box.reset()
            box.addItems([self.row(x, now) for x in part])
            box.selectItem(at)
        self.set_mode('quick')
        self.setFocusId(300)

    def side(self):
        box = self.getControl(410)
        self.groups = [g for g in library.groups() if g['n'] or g['id'] == library.SWITCH]
        box.reset()
        box.addItems([li(g['title'], str(g['n'] or ''), g['icon'], star=g.get('star'), flag=g.get('flag')) for g in self.groups])
        self.side_gid, self.side_list = self.gid, self.listed
        box.selectItem(next((i for i, g in enumerate(self.groups) if g['id'] == self.gid), 0))
        self.side_channels()
        self.set_mode('side')
        self.setFocusId(400)

    def side_channels(self):
        self.side_from, part, at = self.near(self.side_list, 60)
        box, now = self.getControl(400), time.time()
        box.reset()
        box.addItems([self.row(x, now) for x in part])
        box.selectItem(max(0, at))

    # ---- what it does

    def tune(self, ch, by=1):
        if not ch or ch['key'] == self.ch['key']:
            return self.set_mode('toast', 4)
        self.ch = ch
        self.setProperty('wait', '1')
        self.set_mode('toast', 6)
        self.setFocusId(200)
        ok = play.live(-1, ch['key'], after=play.following(self.listed, ch['key'], by) or None)
        self.opened = time.time() if ok else 0
        if not ok:
            self.clearProperty('wait')

    def step(self, by):
        at = next((i for i, x in enumerate(self.listed) if x['key'] == self.ch['key']), -1)
        self.tune(self.listed[(at + by) % len(self.listed)], by)

    def jump(self):
        n, self.digits = int(self.digits), ''
        self.clearProperty('number')
        hit = next((x for x in self.listed if library.number(x) == n), None) or next((x for x in library.channels('all') if library.number(x) == n), None)
        if hit:
            self.tune(hit)
        else:
            c.notify(c.T(30411) % n, ms=2000)

    def options(self):
        ch = self.ch
        recent = [k for k in store.user()['recent'] if k != ch['key']]
        rows = [(c.T(30422), 'audio', 'audio'), (c.T(30423), 'subs', 'subs'), (c.T(30421), 'copies', 'copies'),
                (c.T(30131 if ch['key'] in store.user()['favs'] else 30130), 'fav', 'star_o'), (c.T(30412), 'sleep', 'timer'), (c.T(30413), 'info', 'info')]
        on = self.guide.at(ch, time.time())[0]
        if on and library.catchup(ch, on['start']):
            rows.insert(0, (c.T(30133), 'start', 'replay'))
        if recent:
            rows.append((c.T(30414), 'last', 'history'))
        rows += [(c.T(30415), 'osd', 'tune'), (c.T(30416), 'stop', 'stop')]
        self.do(pick(c.show_name(ch['name']), rows, library.tidy(on['title'])[0] if on else ''), recent, on)

    def do(self, what, recent=(), on=None):
        if what == 'audio':
            xbmc.executebuiltin('ActivateWindow(osdaudiosettings)')
        elif what == 'subs':
            xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
        elif what == 'copies':
            key = copies(self.ch)
            if key:
                self.tune(store.channel(key))
        elif what == 'fav':
            store.toggle('favs', self.ch['key'])
            c.touch('Live')
            self.header()
        elif what == 'sleep':
            m = pick(c.T(30412), [(c.T(30417), 0, 'close')] + [(c.T(30418) % n, n, 'timer') for n in (15, 30, 45, 60, 90, 120)])
            if m is not None:
                self.sleep_at = time.time() + m * 60 if m else 0
        elif what == 'info':
            xbmc.executebuiltin('ActivateWindow(playerprocessinfo)')
        elif what == 'last' and recent:
            self.tune(store.channel(recent[0]))
        elif what == 'start' and on:
            self.finish('past')
            play.past(-1, self.ch['key'], on['start'], on['stop'])
        elif what == 'osd':
            self.finish('osd')
        elif what == 'stop':
            play.stop()
            self.finish('stop')

    # ---- keys

    def onClick(self, cid):
        if cid == 201:
            xbmc.Player().pause()
        elif cid == 202:
            self.finish('guide')
        elif cid == 203:
            self.side()
        elif cid == 204:
            self.do('copies')
        elif cid == 205:
            self.do('fav')
        elif cid == 206:
            self.do('audio')
        elif cid == 207:
            self.do('subs')
        elif cid == 208:
            self.options()
        elif cid == 300:
            self.tune(self.listed[self.quick_from + self.getControl(300).getSelectedPosition()])
        elif cid == 400 and self.side_list:
            self.gid, self.listed = self.side_gid, self.side_list
            self.quick_for = None
            self.tune(self.side_list[self.side_from + self.getControl(400).getSelectedPosition()])
        elif cid == 410:
            g = self.groups[self.getControl(410).getSelectedPosition()]
            if g['id'] == library.SWITCH:
                data = store.user()
                data['by'] = '' if data['by'] == 'cc' else 'cc'
                store.save_user(data)
                self.gid = self.gid if self.gid in ('favs', 'recent', 'all') else 'all'     # the other kind of group is not listed now
                self.side()
                self.getControl(410).selectItem(next((i for i, x in enumerate(self.groups) if x['id'] == library.SWITCH), 0))
                return self.setFocusId(410)
            self.side_gid, self.side_list = g['id'], library.channels(g['id'])
            self.side_channels()
            if self.side_list:
                self.setFocusId(400)

    def onAction(self, action):
        a = action.getId()
        if self.ended:
            return
        if a in DIGITS:
            self.digits = (self.digits + DIGITS[a])[-5:]
            self.digits_at = time.time()
            self.setProperty('number', self.digits)
            return
        if a == STOP:
            play.stop()
            return self.finish('stop')
        if a in (PAGE_UP, CH_UP, NEXT):
            return self.step(1 if a != PAGE_DOWN else -1) if self.mode != 'side' else None
        if a in (PAGE_DOWN, CH_DOWN, PREV):
            return self.step(-1) if self.mode != 'side' else None
        if a == PREV_CH:
            recent = [k for k in store.user()['recent'] if k != self.ch['key']]
            return self.do('last', recent)
        if a in (MENU, INFO_KEY):
            return self.options()
        if self.mode and not focused(self):     # never without a highlight: keys would go nowhere
            self.setFocusId({'bar': 201, 'quick': 201, 'side': 410}.get(self.mode, 200))
        if self.mode in ('', 'toast'):
            if a in BACK:
                return self.finish('back')
            if a == UP:
                return self.step(1)
            if a == DOWN:
                return self.step(-1)
            if a == LEFT:
                return self.side()
            if a in (SELECT, RIGHT, PAUSE, PLAYPAUSE):
                self.set_mode('bar', 8)
                self.setFocusId(201)
            return
        if a in BACK:
            self.set_mode('')
            return self.setFocusId(200)
        if self.mode == 'bar':
            self.until = time.time() + 8
            if a == DOWN:
                self.quick()
        elif self.mode == 'quick' and a == UP and focused(self) != 300:
            self.set_mode('bar', 8)


ICON_TV = library.ICON % 'channels'


def copies(ch):
    """The same channel in other qualities and playlists."""
    found = play.alternates(ch)
    names = {s['id']: s['name'] for s in store.sources()}
    if not found:
        c.notify(c.T(30419))
        return None
    return pick(c.T(30421), [(c.show_name(x['name']), x['key'], '', '%s   %s' % (names.get(x['src'], ''), library.group_name(x['grp'])), x['logo']) for x in found], c.show_name(ch['name']))


def watch(ch, listed=None, gid='all', guide=None, fresh=False):
    """Full screen with the overlay over it. Gives back (how it ended, channel, list, group)."""
    if not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)') and not fresh:
        xbmc.executebuiltin('ActivateWindow(fullscreenvideo)')
    w = Overlay('ablive-player.xml', layout.ready(), 'Default', '1080i').setup(ch, listed, gid, guide, fresh)
    w.doModal()
    out = w.result, w.ch, w.listed, w.gid
    del w
    return out


def over_widget(key):
    """A channel was started from one of the skin's rows: give it the same play bar."""
    monitor, end = xbmc.Monitor(), time.time() + 60
    while not xbmc.getCondVisibility('Player.HasVideo + Window.IsActive(fullscreenvideo)'):
        if time.time() > end or monitor.waitForAbort(.2) or (time.time() > end - 35 and not c.home().getProperty('ABLive.Playing')):
            return
    told = json.loads(c.home().getProperty('ABLive.Playing') or '{}')
    if key in told.get('trail', ()):            # it was off, and the service went on
        key = told['key']
    ch = store.channel(key)
    if not ch or c.home().getProperty('ABLive.App'):
        return
    c.home().setProperty('ABLive.App', 'player')
    try:
        user = store.user()
        gid = 'favs' if key in user['favs'] else '%s|%s' % (ch['src'], ch['grp'])
        how = watch(ch, library.channels(gid), gid)[0]
    finally:
        c.home().clearProperty('ABLive.App')
    after(how, None)


def after(how, app):
    """Leave the full-screen window the way the person asked to."""
    if how == 'osd':
        xbmc.executebuiltin('ActivateWindow(videoosd)')
    elif how in ('back', 'guide') and xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
        if app is None and how == 'back':       # opened from a row: Back means stop watching
            play.stop()
        elif app is None:
            xbmc.executebuiltin('RunScript(%s,tab=guide)' % c.ID)
        else:
            xbmc.executebuiltin('Action(FullScreen)')
