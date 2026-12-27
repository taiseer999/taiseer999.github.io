# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The full-screen app: Guide, Channels, Sports and On Demand in one window.

Keys only change what should be on screen; one thread draws it. However fast the remote repeats, the screen
goes straight to where the highlight ended up instead of working through every step."""
import json
import sys
import threading
import time
import traceback

import xbmc
import xbmcgui

from resources.lib import actions, checkup, common as c, layout, library, overlay, play, refresh, screens, sports, store
from resources.lib.layout import (CELLS, CH_H, CH_ROWS, GRID_W, GRID_X, PX_MIN, ROW_H, ROW_Y, ROWS, SPORT_ROWS, VOD_ROWS)
from resources.lib.screens import BACK, DOWN, INFO, LEFT, MENU, RIGHT, SELECT, STOP, UP, li, pick

PAGE_UP, PAGE_DOWN, CH_UP, CH_DOWN, FORWARD, REWIND, PLAYPAUSE, PLAY, PAUSE = 5, 6, 184, 185, 77, 78, 229, 79, 12
SPAN = int(GRID_W / PX_MIN * 60)
TABS = {101: 'guide', 102: 'channels', 103: 'sports', 104: 'vod'}
HALF = 1800


class Drawer(threading.Thread):
    """Runs named jobs, the newest of each name, off the window's own thread."""

    def __init__(self):
        super().__init__(daemon=True)
        self.jobs, self.cond, self.gone = {}, threading.Condition(), False
        self.busy = None                        # (name, since) while a job runs

    def ask(self, name, job, wait=0.0):
        with self.cond:
            self.jobs[name] = (time.time() + wait, job)
            self.cond.notify()

    def stop(self):
        with self.cond:
            self.gone = True
            self.cond.notify()

    def run(self):
        while True:
            with self.cond:
                if self.gone:
                    return
                now = time.time()
                due = [n for n, (at, _j) in self.jobs.items() if at <= now]
                if not due:
                    self.cond.wait(min([at for at, _j in self.jobs.values()], default=now + 60) - now)
                    continue
                name = min(due, key=lambda n: self.jobs[n][0])
                job = self.jobs.pop(name)[1]
            self.busy = (name, time.time())
            try:
                job()
            except RuntimeError:                # the window closed in the middle of it
                if self.gone:
                    return
                c.warn(traceback.format_exc())
            except Exception:
                c.warn(traceback.format_exc())
            finally:
                self.busy = None


class App(xbmcgui.WindowXML):
    def setup(self, tab='guide'):
        self.tab = tab
        self.guide = library.Guide()
        # what is drawn, what is read for the screen, what may take long: none of them waits for another
        self.draw, self.slow, self.back_work = Drawer(), Drawer(), Drawer()
        self.handling, self.told = None, set()
        self.found, self.which, self.scores_at, self.asked = [], {}, 0, False
        self.kept = {}                          # what each control shows now, so that nothing is set twice
        self.ready = self.leaving = False
        self.groups, self.gid, self.chans = [], '', []
        self.row, self.top, self.ctop = 0, 0, 0
        self.t0, self.at = 0, 0                 # the guide's left edge; the moment the highlight stands on (0: now)
        self.playing = None
        self.digits, self.digits_at = '', 0
        self.query = ''
        self.day, self.sport_filter, self.games = 0, 'mine', {}
        self.kind, self.vod_rows = 'movie', {}
        self.idle_at = time.time()
        self.first = True
        self.here = self.wanted = 0
        self.shape = None
        self.again = False
        return self

    # ---- opening and closing

    def onInit(self):
        self.window_thread = threading.current_thread()
        self.window_id = xbmcgui.getCurrentWindowId()
        if not self.first and xbmc.getInfoLabel('Container(990).NumItems') == '0':
            return self.start_again()
        if not self.first:                      # back from full screen or from another window
            self.kept = {}
            want = c.home().getProperty('ABLive.Tab')
            if want:
                c.home().clearProperty('ABLive.Tab')
                return self.show_tab(want, True)
            return self.come_back()
        self.first = False
        self.getControl(990).addItems([li('1')])
        self.setProperty('tab', self.tab)
        for k in ('g_c1', 'g_c2'):              # a colour that is empty at first stays white
            self.setProperty(k, 'FF27304A')
        self.draw.start()
        self.slow.start()
        self.back_work.start()
        self.rebase()
        self.clock()
        threading.Thread(target=self.tick, daemon=True).start()
        if not store.sources() or not store.rows('SELECT 1 FROM channels LIMIT 1'):
            self.slow.ask('first', self.first_lists)
        else:
            self.slow.ask('groups', lambda: self.load_groups(True))
        self.show_tab(self.tab, True)

    def start_again(self):
        """The skin was loaded anew underneath: this window's lists are empty now and its controls are gone (touching
        them can bring Kodi down). A new window takes over; what plays goes on."""
        c.log('the skin was reloaded: the app opens anew')
        self.again = True
        self.leaving = True
        for d in (self.draw, self.slow, self.back_work):
            d.stop()
        self.close()

    def come_back(self):
        """The highlight returns to where it was."""
        if self.tab in ('sports', 'vod') and self.here:
            self.setProperty('tab', self.tab)
            return self.aim(self.here)
        self.show_tab(self.tab, True)

    def first_lists(self):
        """Nothing downloaded yet: the default playlist comes in while the screen is already there."""
        self.setProperty('busy', c.T(30192))
        refresh.seed()
        try:
            if not c.home().getProperty('ABLive.Refreshing'):
                c.home().setProperty('ABLive.Refreshing', '1')
                try:
                    refresh.refresh_sources(lambda: self.leaving, only=store.sources()[0]['id'] if store.sources() else None)   # the service fetches the rest
                finally:
                    c.home().clearProperty('ABLive.Refreshing')
            else:                               # the service is at it already
                while c.home().getProperty('ABLive.Refreshing') and not self.leaving and not xbmc.Monitor().waitForAbort(.5):
                    pass
            actions.guide_later()
        finally:
            self.clearProperty('busy')
        self.load_groups(True)

    def leave(self):
        self.leaving = True
        self.draw.stop()
        self.slow.stop()
        self.back_work.stop()
        if self.playing:
            play.stop()
        self.close()

    def tick(self):
        monitor = xbmc.Monitor()
        self.minute, self.seen = 0, c.home().getProperty('ABLive.Reload.Live')
        while not self.leaving and not monitor.waitForAbort(.25):
            try:
                self.watchful(time.time())
            except Exception:
                if not self.leaving:
                    c.warn(traceback.format_exc())

    def watchful(self, now):
        """Four times a second: the clock, a typed number, changed lists, a picture that ended."""
        playing = self.playing
        self.stuck(now)
        if c.home().getProperty('ABLive.Tab') and not xbmc.getCondVisibility('System.HasModalDialog'):
            here = xbmcgui.getCurrentWindowId()
            if here != self.window_id and here != 12005:
                self.show()
            else:
                xbmc.executebuiltin('Action(noop)')
        if self.tab == 'sports' and self.scores_at and now - self.scores_at > 60 and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
            self.scores_at = now
            self.back_work.ask('scores', self.get_scores)
        if self.digits and now - self.digits_at > 1.4:
            self.jump()
        if int(now // 60) != self.minute:
            self.minute = int(now // 60)
            self.draw.ask('clock', self.clock)
            self.refresh_view()
        stamp = c.home().getProperty('ABLive.Reload.Live')
        if stamp != self.seen and not self.moving:      # lists or guide changed underneath
            self.seen = stamp
            self.guide.forget()
            self.which = {}
            self.slow.ask('groups', lambda: self.load_groups(False), .5)
        told = c.home().getProperty('ABLive.Playing') if playing else ''
        if told and not xbmc.getCondVisibility('Window.IsActive(ablive-player.xml)'):
            told = json.loads(told)
            if told.get('key') != playing['key'] and playing['key'] in told.get('trail', ()):
                self.moved_on(told['key'])
        if playing and not told and not xbmc.getCondVisibility('Player.HasMedia') and now - playing['at'] > 25:
            self.playing = None
            self.draw.ask('playing', self.show_playing)
            self.refresh_view()
        if playing and self.tab in ('guide', 'channels') and now - self.idle_at > 120 and xbmc.getCondVisibility(
                'Player.HasVideo + !Window.IsActive(fullscreenvideo) + !System.HasModalDialog'):
            self.idle_at = now
            self.wake('ABLive.Full')

    def moved_on(self, key):
        """The channel that was chosen is off and the service went on to this one: the highlight goes along."""
        ch = store.channel(key)
        if not ch:
            return
        old, self.playing = self.playing['key'], {'key': key, 'ch': ch, 'at': time.time()}
        if 0 <= self.row < len(self.chans) and self.chans[self.row]['key'] == old:
            self.row = next((i for i, x in enumerate(self.chans) if x['key'] == key), self.row)
        self.draw.ask('playing', self.show_playing)
        self.refresh_view()

    def stuck(self, now):
        """Anything that takes longer than it should says in the log where it is, once."""
        jobs = [(d, d.busy) for d in (self.draw, self.slow, self.back_work)] + [(self.window_thread, self.handling)]
        for thread, busy in jobs:
            limit = 60 if thread is self.back_work else 8
            if busy and now - busy[1] > limit and busy not in self.told and not xbmc.getCondVisibility('System.HasModalDialog | Window.IsActive(fullscreenvideo)'):
                self.told.add(busy)
                frame = sys._current_frames().get(thread.ident)
                c.warn('"%s" has been at it for %d s:\n%s' % (busy[0], now - busy[1], ''.join(traceback.format_stack(frame)[-8:]) if frame else '?'))

    def wake(self, what):
        """Full screen has to be opened from the window's own thread: hand it a key it understands."""
        c.home().setProperty(what, '1')
        xbmc.executebuiltin('Action(noop)')

    def clock(self):
        now = time.time()
        self.setProperty('clock', c.clock(now))
        d = time.localtime(now)
        self.setProperty('clockday', '%s %d/%d   %s' % (xbmc.getLocalizedString(11 + d.tm_wday), d.tm_mday, d.tm_mon, c.clock(now)))

    # ---- helpers for the drawn controls

    def put(self, cid, what, *args):
        """Call a control's setter only when the value is new."""
        if self.kept.get((cid, what)) == args:
            return
        self.kept[(cid, what)] = args
        getattr(self.getControl(cid), what)(*args)

    def box(self, cid, x, w, y=None):
        self.put(cid, 'setPosition', int(x), self.ys(cid) if y is None else y)
        self.put(cid, 'setWidth', int(max(1, w)))

    def ys(self, cid):
        y = self.kept.get((cid, 'y'))
        if y is None:
            y = self.kept[(cid, 'y')] = self.getControl(cid).getY()
        return y

    LISTS = (600, 700, 5001, 6001, 6501) + tuple(range(5210, 5210 + SPORT_ROWS)) + tuple(range(6210, 6210 + VOD_ROWS))

    def aim(self, cid):
        """Give the highlight to a control that can take it. An empty list cannot, and then nothing on screen would
        have it and no key would work: the tab's own button holds it until the list has filled."""
        self.wanted = 0
        if cid in self.LISTS and not self.getControl(cid).size():
            self.wanted = cid
            cid = next(i for i, x in TABS.items() if x == self.tab)
        self.setFocusId(cid)

    def filled(self, cid):
        """A list has its rows now: if the highlight was waiting for it, there it goes."""
        if self.wanted == cid:
            xbmc.sleep(80)                      # Kodi hands the rows over a moment later
            if self.wanted == cid and screens.focused(self) in tuple(TABS) + (0,):
                self.aim(cid)

    # ---- tabs

    def show_tab(self, tab, focus=False):
        self.tab = tab
        self.setProperty('tab', tab)
        if tab in ('guide', 'channels'):
            self.refresh_view()
            if focus:
                self.aim(1001 if tab == 'guide' else 3001)
        elif tab == 'sports':
            self.slow.ask('sports', self.load_sports)
            if focus:
                self.aim(5001)
        elif tab == 'vod':
            self.slow.ask('vod', self.load_vod)
            if focus:
                self.aim(6001)

    def refresh_view(self):
        if self.tab == 'guide':
            self.draw.ask('rows', self.draw_guide)
            self.draw.ask('info', self.draw_info, .12)
        elif self.tab == 'channels':
            self.draw.ask('rows', self.draw_channels)
            self.draw.ask('cinfo', self.draw_channel_info, .12)

    # ---- groups

    def load_groups(self, opening):
        if self.moving and not opening:         # it waits until what is being moved has its place
            self.seen = None
            return
        self.groups = library.groups()
        rows = [li(g['title'], str(g['n'] or ''), g['icon'], star=g.get('star'), flag=g.get('flag')) for g in self.groups]
        shape = [(g['id'], g['title'], g['n']) for g in self.groups]
        if shape == self.shape and not opening: # nothing new to list: leave the lists, and the highlight, alone
            return self.pick_group(self.gid, True) if self.last_key[0] else self.load_opening()
        self.shape = shape
        held = screens.focused(self)                # a list that is emptied lets go of the highlight
        for cid in (600, 700):
            box = self.getControl(cid)
            box.reset()
            box.addItems(rows if cid == 600 else [li(g['title'], str(g['n'] or ''), g['icon'], star=g.get('star'), flag=g.get('flag')) for g in self.groups])
        if held in (600, 700):
            self.aim(held)
        if opening or not self.last_key[0]:     # also while nobody has touched the remote: the guide just came in
            self.load_opening()
        else:
            self.pick_group(self.gid, True)

    def load_opening(self):
        last = store.user().get('group')
        ids = {g['id']: g['n'] for g in self.groups}
        self.pick_group(last if ids.get(last) else 'favs' if ids.get('favs') else self.best_group())

    def best_group(self):
        """Where to open the first time: the group with the most channels that have a guide."""
        have = {'%s|%s' % (r['src'], r['grp']): r['n'] for r in store.rows('SELECT src, grp, COUNT(*) n FROM channels WHERE eid IN (SELECT DISTINCT eid FROM epg) GROUP BY src, grp')}
        shown = [g for g in self.groups if '|' in g['id'] and g['n']]
        return max(shown, key=lambda g: (g['id'].startswith('arabic|') and g['id'] in have, have.get(g['id'], 0)))['id'] if shown else 'all'

    def pick_group(self, gid, stay=False):
        key = self.chans[self.row]['key'] if stay and self.row < len(self.chans) else None
        self.gid = gid
        self.chans = library.channels(gid, self.query)
        self.row = next((i for i, x in enumerate(self.chans) if x['key'] == key), 0) if key else 0
        if not stay and self.playing:
            self.row = next((i for i, x in enumerate(self.chans) if x['key'] == self.playing['key']), 0)
        self.top = self.ctop = max(0, self.row - 3)
        title = next((g['title'] for g in self.groups if g['id'] == gid), '%s: %s' % (c.T(30104), self.query))
        self.setProperty('group', title)
        self.setProperty('guidenote', '' if self.chans else c.T(30408 if gid == 'favs' else 30428))
        at = next((i for i, g in enumerate(self.groups) if g['id'] == gid), 0)
        for cid in (600, 700):
            if not (screens.focused(self) == cid):
                self.getControl(cid).selectItem(at)
        self.ready = True
        self.refresh_view()

    def passing_group(self, cid):
        """The group under the highlight shows after a short stop on it."""
        i = self.getControl(cid).getSelectedPosition()
        if 0 <= i < len(self.groups) and self.groups[i]['id'] != self.gid and self.groups[i]['n']:
            self.pick_group(self.groups[i]['id'])

    def switch_groups(self):
        """Kinds or countries: the list stays open, with the highlight on the first of the new ones."""
        data = store.user()
        data['by'] = '' if data['by'] == 'cc' else 'cc'
        store.save_user(data)
        self.groups = library.groups()
        self.gid = next((g['id'] for g in self.groups if '|' in g['id']), 'all') if data['by'] else self.best_group()
        self.load_groups(False)
        store_group(self.gid)
        at = next((i for i, g in enumerate(self.groups) if g['id'] == self.gid), 0)
        for cid in (600, 700):
            self.getControl(cid).selectItem(at)
        self.refresh_view()

    def open_groups(self):
        if not self.getControl(600).size():     # being filled at this moment: stay, the next press finds it
            return
        self.setProperty('groups', '1')
        self.aim(600)

    def close_groups(self):
        self.clearProperty('groups')
        self.aim(1001)

    def search(self):
        q = screens.ask(c.T(30104), self.query)
        if q:
            self.query = q
            if self.tab not in ('guide', 'channels'):
                self.show_tab('guide')
            self.setProperty('busy', c.T(30425))
            self.slow.ask('search', lambda: (self.pick_group('search'), self.clearProperty('busy')))
            self.clearProperty('groups')
            self.aim(1001 if self.tab == 'guide' else 3001)

    # ---- the guide

    def rebase(self):
        """Back to now: the left edge a little before it, on a half hour."""
        self.at = 0
        now = int(time.time())
        self.t0 = (now - 600) // HALF * HALF

    def moment(self):
        return self.at or int(time.time())

    def block(self, ch=None):
        """The block under the highlight."""
        ch = ch or self.chans[self.row]
        at = self.moment()
        for b in self.guide.blocks(ch, at // 7200 * 7200 - 7200, at + 14400):
            if b['start'] <= at < b['stop']:
                return b
        return {'start': at, 'stop': at + HALF, 'title': '', 'sub': '', 'descr': '', 'cat': '', 'icon': '', 'gap': True}

    def draw_guide(self):
        if self.tab != 'guide':
            return
        now = int(time.time())
        if not self.at and not self.t0 <= now < self.t0 + SPAN - 1800:
            self.rebase()
        n = len(self.chans)
        self.row = max(0, min(self.row, n - 1))
        # the highlight keeps to the middle of the rows
        self.top = max(0, min(self.row - ROWS // 2, n - ROWS))
        self.draw_highlight(now)                # the highlight answers first, the rows follow
        t0, t1 = self.t0, self.t0 + SPAN
        for i in range(8):                      # the times along the top
            t = t0 + i * HALF
            x = GRID_X + (t - t0) / 60 * PX_MIN
            self.put(1120 + i, 'setPosition', int(x + 6 if t < t1 else -3000), layout.RULER_Y)
            self.put(1120 + i, 'setLabel', c.clock(t))
        today = time.localtime(t0)[:3] == time.localtime(now)[:3]
        self.setProperty('guideday', '' if today else c.day(t0))
        for r in range(ROWS):
            i = self.top + r
            base = 2000 + 100 * (i % ROWS)      # a row keeps its controls while it moves: one step redraws one row
            self.put(base, 'setPosition', 0, ROW_Y + r * ROW_H)
            self.put(base, 'setVisible', i < n)
            if i < n:
                self.draw_row(base, self.chans[i], i, t0, t1, now)
        inside = t0 <= now < t1
        x = GRID_X + (now - t0) / 60 * PX_MIN
        self.put(1110, 'setPosition', int(x) if inside else -50, ROW_Y)
        self.put(1111, 'setPosition', int(x) - 5 if inside else -50, layout.RULER_Y + 30)

    def draw_row(self, base, ch, i, t0, t1, now):
        user = self.favs()
        here = i == self.row
        self.put(base + 1, 'setVisible', here)
        self.put(base + 4, 'setLabel', ('↕  ' if self.moving and self.moving[1] == ch['key'] else '') + ('[COLOR FF77777C]%s[/COLOR]' if store.off(ch['key']) else '[COLOR FFFFFFFF]%s[/COLOR]' if here else '%s') % c.show_name(ch['name']))
        self.put(base + 5, 'setLabel', str(library.number(ch)))
        self.put(base + 3, 'setImage', ch['logo'] or overlay.ICON_TV, True)
        self.put(base + 6, 'setVisible', ch['key'] in user)
        self.put(base + 7, 'setVisible', bool(ch['cu_type']))
        k = 0
        for b in self.guide.blocks(ch, t0, t1):
            if k >= CELLS:
                break
            a, z = max(b['start'], t0), min(b['stop'], t1)
            x, w = GRID_X + (a - t0) / 60 * PX_MIN, (z - a) / 60 * PX_MIN
            if b['stop'] > t1:                  # runs off the screen, as the design has it
                w += 40
            if w < 12:
                continue
            live, past = b['start'] <= now < b['stop'], b['stop'] <= now
            t = self.t
            self.box(base + 10 + k, x + 2, w - 5)
            self.put(base + 10 + k, 'setColorDiffuse', '0x' + (t['card'] if not live or b.get('gap') else t['now']))
            self.put(base + 10 + k, 'setVisible', True)
            done = live and not b.get('gap')
            self.put(base + 70 + k, 'setVisible', bool(done))
            if done:
                self.box(base + 70 + k, x + 16, max(1, (min(now, z) - a) / 60 * PX_MIN - 24))
            title, times = self.cell_text(ch, b, now)
            wide = w > 64
            color = 'FF8E8E93' if past or b.get('gap') else 'FFFFFFFF'
            for off, text, y in ((30, title, 10), (50, times, 46)):
                self.put(base + off + k, 'setVisible', wide and bool(text))
                if wide and text:
                    self.box(base + off + k, x + 18, w - 30, y if times else 22)
                    self.put(base + off + k, 'setLabel', '[COLOR %s]%s[/COLOR]' % (color, text) if off == 30 else text)
            k += 1
        for k in range(k, CELLS):
            for off in (10, 30, 50, 70):
                self.put(base + off + k, 'setVisible', False)

    def cell_text(self, ch, b, now):
        if b.get('gap'):
            return c.T(30462), ''
        title, mark = library.tidy(b['title'])
        if mark:
            title += '  [COLOR %s]%s[/COLOR]' % ('FFFF5A5F' if mark == 'live' else 'FFF5B041', c.T(30127 if mark == 'live' else 30426))
        if b['stop'] <= now and library.catchup(ch, b['start']):
            title = '↺ ' + title
        return title, '%s – %s' % (c.clock(b['start']), c.clock(b['stop']))

    def draw_highlight(self, now):
        if not self.chans:
            self.put(1150, 'setVisible', False)
            return
        ch, b = self.chans[self.row], self.block()
        a, z = max(b['start'], self.t0), min(b['stop'], self.t0 + SPAN)
        x, w = GRID_X + (a - self.t0) / 60 * PX_MIN, max(24, (z - a) / 60 * PX_MIN + (40 if b['stop'] > self.t0 + SPAN else 0))
        self.put(1150, 'setPosition', 0, ROW_Y + (self.row - self.top) * ROW_H)
        self.put(1150, 'setVisible', True)
        self.box(1151, x + 2, w - 5)
        self.box(1152, x + 2, 6)
        title, times = self.cell_text(ch, b, now)
        for cid, text, y in ((1153, title, 10), (1154, times, 46)):
            self.put(cid, 'setVisible', w > 64)
            self.box(cid, x + 18, w - 30, y if times else 22)
            self.put(cid, 'setLabel', text)
        live = b['start'] <= now < b['stop'] and not b.get('gap')
        self.put(1155, 'setVisible', live)
        if live:
            self.box(1155, x + 16, max(1, (now - a) / 60 * PX_MIN - 24))

    def draw_info(self):
        """The panel above the guide: what the highlight is on."""
        if self.tab != 'guide':
            return
        put = self.setProperty
        if not self.chans:
            return put('i_channel', '')
        now = time.time()
        ch, b = self.chans[self.row], self.block()
        live, gap = b['start'] <= now < b['stop'], b.get('gap')
        quality = library.quality(ch)
        when = '' if gap else c.T(30105) if live else c.day(b['start'])
        put('i_channel', '  •  '.join(x for x in (str(library.number(ch)), c.show_name(ch['name']), when) if x))
        put('i_logo', ch['logo'] or overlay.ICON_TV)
        put('i_poster', b['icon'] if str(b['icon']).startswith('http') and str(b['icon']).count('http') == 1 else '')
        title, mark = library.tidy(b['title'])
        put('i_title', title or c.show_name(ch['name']))
        tags = [c.T(30127) if mark == 'live' and b['stop'] > now else '', c.T(30426) if mark == 'new' else c.T(30427) if ch['cu_type'] else '', quality, (b['cat'] or '').split(' / ')[0][:26]]
        for i, t in enumerate(tags):
            put('i_tag%d' % (i + 1), t)
        put('i_meta', c.T(30405) if gap else '   •   '.join(x for x in ('%s – %s' % (c.clock(b['start']), c.clock(b['stop'])), c.T(30410) % (max(0, int(b['stop'] - now)) // 60) if live else '', b['sub']) if x))
        put('i_live', '1' if live and not gap else '')
        if live and not gap:
            self.put(1201, 'setWidth', max(1, int(480 * (now - b['start']) / (b['stop'] - b['start']))))
        put('i_plot', b['descr'] or '')

    def across(self, by):
        """Left or right along the row."""
        b, now = self.block(), int(time.time())
        ch = self.chans[self.row]
        if by < 0:
            if b['start'] <= now < b['stop'] and not (self.held and library.catchup(ch, b['start'] - 60)):
                return self.open_groups()
            if b['stop'] <= now and not library.catchup(ch, b['start'] - 60):
                return self.open_groups()
            to = self.block_at(b['start'] - 1)
        else:
            if b['stop'] - now > c.number('epg_days', 3) * 86400:
                return
            to = self.block_at(b['stop'] + 1)
        live = to['start'] <= now < to['stop']
        self.at = 0 if live else to['start'] + 1
        if live:
            self.rebase()
        elif to['start'] < self.t0:
            self.t0 = to['start'] // HALF * HALF
        elif to['start'] > self.t0 + SPAN - 40 * 60 or (to['stop'] > self.t0 + SPAN and to['start'] > self.t0 + SPAN // 2):
            self.t0 = to['start'] // HALF * HALF - HALF
        self.refresh_view()

    def block_at(self, when):
        keep, self.at = self.at, when
        try:
            return self.block()
        finally:
            self.at = keep

    def up_down(self, by):
        n = len(self.chans)
        if not n:
            return
        to = self.row + by
        if abs(by) == 1 and not 0 <= to < n:
            if self.held:
                return self.aim(next(i for i, t in TABS.items() if t == self.tab)) if by < 0 else None
            if by < 0:                          # the first channel: up to the tabs
                return self.aim(next(i for i, t in TABS.items() if t == self.tab))
            to = 0
        self.row = max(0, min(n - 1, to))
        self.refresh_view()

    # ---- the channel list

    def draw_channels(self):
        if self.tab != 'channels':
            return
        now, n = time.time(), len(self.chans)
        self.row = max(0, min(self.row, n - 1))
        self.ctop = max(0, min(self.row - CH_ROWS // 2, n - CH_ROWS))
        favs = self.favs()
        for r in range(CH_ROWS):
            i = self.ctop + r
            b = 4000 + 50 * (i % CH_ROWS)
            self.put(b, 'setPosition', 0, r * CH_H)
            self.put(b, 'setVisible', i < n)
            if i >= n:
                continue
            ch = self.chans[i]
            on = self.guide.at(ch, now)[0]
            plays = bool(self.playing and self.playing['key'] == ch['key'])
            name = ('↕  ' if self.moving and self.moving[1] == ch['key'] else '') + c.show_name(ch['name'])
            quality = library.quality(ch)
            if store.off(ch['key']):
                name, quality = '[COLOR FF77777C]%s[/COLOR]' % name, c.T(30479)
            self.put(b + 1, 'setVisible', plays)
            self.put(b + 2, 'setLabel', str(library.number(ch)))
            self.put(b + 4, 'setImage', ch['logo'] or overlay.ICON_TV, True)
            self.put(b + 5, 'setLabel', name if on else '')
            self.put(b + 6, 'setLabel', ('[COLOR FFE4E4E8]%s[/COLOR]' if i == self.row else '%s') % library.tidy(on['title'])[0] if on else '')
            self.put(b + 12, 'setLabel', '' if on else name)
            self.put(b + 7, 'setVisible', ch['key'] in favs)
            self.put(b + 8, 'setVisible', bool(ch['cu_type']))
            self.put(b + 9, 'setVisible', bool(quality))
            self.put(b + 10, 'setLabel', quality)
        y = (self.row - self.ctop) * CH_H
        self.put(3010, 'setPosition', 0, y + 2 if n else -2000)
        self.put(3011, 'setPosition', 0, y + 18 if n else -2000)

    def draw_channel_info(self):
        if self.tab != 'channels' or not self.chans:
            return
        put, now = self.setProperty, time.time()
        ch = self.chans[self.row]
        on, after = self.guide.at(ch, now)
        put('c_name', c.show_name(ch['name']))
        put('c_group', library.group_name(ch['grp']))
        put('c_title', library.tidy(on['title'])[0] if on else '')
        put('c_time', c.clock(on['start']) if on else '')
        put('c_left', '%s   •   %s' % (c.T(30410) % (int(on['stop'] - now) // 60), c.clock(on['stop'])) if on else '')
        put('c_plot', on['descr'] if on else '')
        put('c_next', library.tidy(after['title'])[0] if after else '')
        put('c_ntime', c.clock(after['start']) if after else '')
        if on:
            self.put(3060, 'setWidth', max(1, int(470 * (now - on['start']) / (on['stop'] - on['start']))))

    def favs(self):
        stamp = int(time.time())
        if self.kept.get('favs_at') != stamp:
            self.kept['favs_at'], self.kept['favs'] = stamp, set(store.user()['favs'])
        return self.kept['favs']

    # ---- watching

    def ok(self, long=False):
        if not self.chans:
            return
        ch = self.chans[self.row]
        if long:
            return self.channel_menu(ch, self.block() if self.tab == 'guide' else None)
        if self.tab == 'guide':
            b, now = self.block(), time.time()
            if b['stop'] <= now and library.catchup(ch, b['start']):
                return self.past(ch, b)
            if not b['start'] <= now < b['stop']:
                return self.channel_menu(ch, b)
        self.watch(ch)

    def watch(self, ch, full=None, after=None):
        """The first OK plays it in the small picture, the second one opens it."""
        same = self.playing and self.playing['key'] == ch['key'] and xbmc.getCondVisibility('Player.HasMedia')
        if full is None:
            full = bool(same) or not c.flag('preview', True)
        store_group(self.gid)
        if same and full:
            return self.full()
        self.playing = {'key': ch['key'], 'ch': ch, 'at': time.time()}
        if not play.live(-1, ch['key'], windowed=not full, after=after if after is not None else play.following(self.chans, ch['key']) or None):
            self.playing = None
            return
        self.draw.ask('playing', self.show_playing)
        self.refresh_view()
        if full:
            self.full(fresh=True)

    def show_playing(self):
        ch = self.playing and self.playing['ch']
        self.setProperty('playing', '%s   %s' % (library.number(ch), c.show_name(ch['name'])) if ch else '')

    def full(self, fresh=False):
        if not self.playing:
            return
        keys = {x['key'] for x in self.chans}
        ch = self.playing['ch']
        gid = self.gid if ch['key'] in keys else '%s|%s' % (ch['src'], ch['grp'])
        listed = self.chans if gid == self.gid else library.channels(gid) or [ch]
        how, ch, listed, gid = overlay.watch(ch, listed, gid, self.guide, fresh)
        self.idle_at = time.time()
        if how == 'reload':
            self.playing = {'key': ch['key'], 'ch': ch, 'at': time.time()}
            return self.start_again()
        if how == 'stop':
            self.playing = None
        else:
            self.playing = {'key': ch['key'], 'ch': ch, 'at': time.time()}
        if gid != self.gid and self.tab in ('guide', 'channels'):
            self.pick_group(gid)
        self.row = next((i for i, x in enumerate(self.chans) if x['key'] == ch['key']), self.row)
        self.rebase()
        self.kept.pop('favs_at', None)
        if how == 'guide':
            self.tab = 'guide'
        if how != 'past':
            overlay.after(how, self)
        self.show_playing()
        self.come_back()

    def past(self, ch, b):
        self.playing = None
        play.past(-1, ch['key'], b['start'], b['stop'])

    def before(self, ch):
        """Everything that can still be watched from this channel, the latest first."""
        now = int(time.time())
        found = [p for p in store.schedule(ch, now - max(1, ch['cu_days'] or 1) * 86400, now) if p['stop'] <= now and library.catchup(ch, p['start'])]
        p = pick(c.show_name(ch['name']), [(library.tidy(p['title'])[0], p, 'replay', '%s   %s – %s' % (c.day(p['start']), c.clock(p['start']), c.clock(p['stop'])))
                                           for p in reversed(found[-300:])], c.T(30478))
        if p:
            self.past(ch, p)
        elif not found:
            c.notify(c.T(30462))

    # ---- your own order

    moving = None                               # (group, channel, where it was) or (list control, group, where it was)

    def shift(self, by):
        """The channel that is being moved goes along with the highlight."""
        to = max(0, min(len(self.chans) - 1, self.row + by))
        self.chans.insert(to, self.chans.pop(self.row))
        self.row = to
        self.refresh_view()

    def drop(self, keep=True):
        (gid, key, was), self.moving = self.moving, None
        if not keep:
            self.shift(was - self.row)
        elif gid == 'favs':
            data = store.user()
            data['favs'] = [ch['key'] for ch in self.chans] + [k for k in data['favs'] if k not in {ch['key'] for ch in self.chans}]
            store.save_user(data)
        elif self.row != was:
            data = store.user()
            data['order'].setdefault(gid, {})[key] = self.row
            store.save_user(data)
        self.refresh_view()

    def own(self):
        """Where the groups that can be moved begin: favourites, recent, all and the switch stay on top."""
        return next((i for i, g in enumerate(self.groups) if '|' in g['id']), len(self.groups))

    def dress(self, cid):
        box = self.getControl(cid)
        for i, g in enumerate(self.groups[:box.size()]):
            x, up = box.getListItem(i), self.moving and self.moving[1] == g['id']
            x.setLabel(('↕  ' if up else '') + g['title'])
            x.setLabel2(str(g['n'] or ''))
            x.setArt({'icon': g['icon']})
            x.setProperty('star', str(g.get('star') or ''))
            x.setProperty('flag', str(g.get('flag') or ''))

    def shift_group(self, cid):
        """Kodi has moved the highlight already: the group follows it."""
        at = next((i for i, g in enumerate(self.groups) if g['id'] == self.moving[1]), None)
        if at is None:
            self.moving = None
            return
        to = max(self.own(), self.getControl(cid).getSelectedPosition())
        if to != at:
            self.groups.insert(to, self.groups.pop(at))
            self.dress(cid)
        self.getControl(cid).selectItem(to)

    def drop_group(self, cid, keep=True):
        gid, was = self.moving[1:]
        self.moving = None
        at = next(i for i, g in enumerate(self.groups) if g['id'] == gid)
        if not keep:
            self.groups.insert(was, self.groups.pop(at))
            self.getControl(cid).selectItem(was)
        elif at != was:
            data = store.user()
            data['order'].setdefault('lands' if gid.startswith('cc|') else 'groups', {})[gid] = at - self.own()
            store.save_user(data)
        self.dress(600)
        self.dress(700)
        self.shape = [(g['id'], g['title'], g['n']) for g in self.groups]

    def group_menu(self, cid):
        i = self.getControl(cid).getSelectedPosition()
        if not 0 <= i < len(self.groups) or self.groups[i]['id'] == library.SWITCH:
            return
        g = self.groups[i]
        rows = [(c.T(30483), 'halt', 'stop') if checkup.running() else (c.T(30481), 'test', 'check')]
        if '|' in g['id']:
            rows.append((c.T(30495), 'move', 'move'))
            if not g['id'].startswith('cc|'):
                rows.append((c.T(30136), 'hide', 'hide'))
        if store.user()['order']:
            rows.append((c.T(30496), 'reset', 'refresh'))
        got = pick(g['title'], rows, '%s %s' % (g['n'], c.T(30125)) if g['n'] else '')
        if got == 'halt':
            checkup.stop()
        elif got == 'test':
            if g['n'] <= 400 or xbmcgui.Dialog().yesno('AB Live', c.T(30494) % g['n']):
                checkup.start(g['id'])
        elif got == 'move':
            self.moving = cid, g['id'], i
            self.dress(cid)
            c.notify(c.T(30482), ms=5000)
        elif got == 'hide':
            store.toggle('hidden', g['id'])
            self.gid = 'all'
            c.touch('Live')
        elif got == 'reset':
            data = store.user()
            data['order'] = {}
            store.save_user(data)
            self.slow.ask('groups', lambda: self.load_groups(False))

    def moving_key(self, a, cid):
        """While something is being moved, the keys only move it."""
        groups = self.moving[0] in (600, 700)
        if cid != (self.moving[0] if groups else {'guide': 1001, 'channels': 3001}.get(self.tab)):
            return self.drop_group(self.moving[0]) if groups else self.drop()
        if a in BACK or a == STOP:
            return self.drop_group(cid, False) if groups else self.drop(False)
        if a in (UP, DOWN, PAGE_UP, PAGE_DOWN, CH_UP, CH_DOWN):
            if groups:
                return self.shift_group(cid)
            return self.shift({UP: -1, DOWN: 1}.get(a) or (-8 if a in (PAGE_UP, CH_UP) else 8))
        if a in (LEFT, RIGHT):
            return self.drop_group(cid) if groups else self.drop()

    def channel_menu(self, ch, b):
        now = time.time()
        fav = ch['key'] in store.user()['favs']
        rows = [(c.T(30447), 'watch', 'play')]
        plot = title = ''
        if b and not b.get('gap'):
            title = '%s   %s – %s' % (c.day(b['start']), c.clock(b['start']), c.clock(b['stop']))
            plot = b['descr'] or ''
            if library.catchup(ch, b['start']):
                rows.append((c.T(30133), 'start', 'replay'))
            if b['start'] > now:
                rows.append((c.T(30139), 'remind', 'bell'))
        rows += [(c.T(30131 if fav else 30130), 'fav', 'star' if fav else 'star_o'), (c.T(30421), 'copies', 'copies'), (c.T(30135), 'assign', 'guide'),
                 (c.T(30136), 'hide', 'hide')]
        if self.gid not in ('recent', 'search') and len(self.chans) > 1:
            rows.insert(-1, (c.T(30480), 'move', 'move'))
        if ch['cu_type'] and ch['eid']:
            rows.insert(-4, (c.T(30478), 'before', 'history'))
        got = pick(library.tidy(b['title'])[0] if b and not b.get('gap') else c.show_name(ch['name']), rows, title or c.show_name(ch['name']), plot)
        if got == 'watch':
            self.watch(ch, True)
        elif got == 'start':
            self.past(ch, b)
        elif got == 'before':
            self.before(ch)
        elif got == 'remind':
            actions.remind(b['start'], '%s • %s' % (b['title'], c.show_name(ch['name'])), ch['key'])
        elif got == 'fav':
            store.toggle('favs', ch['key'])
            self.kept.pop('favs_at', None)
            c.touch('Live')
        elif got == 'copies':
            key = overlay.copies(ch)
            if key:
                self.watch(store.channel(key), True)
        elif got == 'move':
            self.moving = self.gid, ch['key'], self.row
            c.notify(c.T(30482), ms=5000)
        elif got == 'assign':
            actions.assign(ch['key'])
            self.guide.forget()
        elif got == 'hide' and xbmcgui.Dialog().yesno('AB Live', '%s: %s' % (c.T(30136), library.group_name(ch['grp']))):
            store.toggle('hidden', '%s|%s' % (ch['src'], ch['grp']))
            self.gid = 'all'
            c.touch('Live')
        self.refresh_view()

    def jump(self):
        n, self.digits = int(self.digits), ''
        self.clearProperty('number')
        hit = next((i for i, x in enumerate(self.chans) if library.number(x) == n), None)
        if hit is None:
            every = library.channels('all')
            hit = next((i for i, x in enumerate(every) if library.number(x) == n), None)
            if hit is None:
                return c.notify(c.T(30411) % n, ms=2000)
            self.gid, self.chans = 'all', every
            self.setProperty('group', c.T(30407))
        self.row = hit
        self.refresh_view()

    # ---- sports

    FILTERS = (('mine', 30450), ('live', 30451), ('today', 30120), ('tomorrow', 30121), ('yesterday', 30122), ('soccer', 30452), ('basketball', 30453), ('other', 30454), ('leagues', 30107))

    def load_sports(self):
        """What is here already shows at once; the feed is asked behind it."""
        chips = self.getControl(5001)
        if not chips.size():
            chips.addItems([li(c.T(sid), on=1 if f == self.sport_filter else '') for f, sid in self.FILTERS])
            self.filled(5001)
        self.found = sports.games(sports.everything(), ask=False)
        self.setProperty('sportsnote', '' if self.found else c.T(30425))
        if self.found:
            self.fill_sports()
        self.scores_at = time.time()
        self.back_work.ask('scores', self.get_scores)

    def get_scores(self):
        gone = lambda: self.leaving or self.tab != 'sports'
        for days in ((0,), (1,), None):         # today first, then tomorrow, then the days around them
            found = sports.games(sports.everything(), only=days, stop=gone)
            if gone():
                return
            self.asked = True
            if found or days is None:
                self.found = found
                self.slow.ask('sports', self.fill_sports)
        self.which_channels(found)

    def fill_sports(self):
        if self.tab != 'sports':
            return
        found, now, f = self.found, time.time(), self.sport_filter
        teams, mine_leagues = set(store.user()['teams']), sports.followed()
        day = lambda g: time.localtime(g['start'])[:3]
        on = lambda diff: time.localtime(now + diff * 86400)[:3]
        live = [g for g in found if g['state'] == 'live']
        rows = []
        if f == 'mine':                         # the leagues you follow; the other pages show every league there is
            found = [g for g in found if g['league'] in mine_leagues or sports.is_mine(g, teams)]
            live = [g for g in found if g['state'] == 'live']
            mine = [g for g in found if sports.is_mine(g, teams) and g['state'] in ('live', 'pre')]
            rows = [(c.T(30455), mine[:20]), (c.T(30451), live), (c.T(30120), [g for g in found if day(g) == on(0) and g['state'] == 'pre']),
                    (c.T(30121), [g for g in found if day(g) == on(1)]), (c.T(30456), sorted([g for g in found if g['state'] == 'post'], key=lambda g: -g['start']))]
        else:
            part = {'live': live, 'today': [g for g in found if day(g) == on(0)], 'tomorrow': [g for g in found if day(g) == on(1)], 'yesterday': [g for g in found if day(g) == on(-1)],
                    'soccer': [g for g in found if g['league'].startswith('soccer')], 'basketball': [g for g in found if g['league'].startswith('basketball')],
                    'other': [g for g in found if not g['league'].startswith(('soccer', 'basketball'))]}.get(f, [])
            part = [g for g in part if g['state'] != 'post' or f in ('yesterday', 'today')]
            order = {lid: i for i, lid in enumerate(sports.everything())}
            for lid in dict.fromkeys(g['league'] for g in sorted(part, key=lambda g: order[g['league']])):
                rows.append((sports.league_name(lid), [g for g in part if g['league'] == lid]))
        rows = [(t, gs[:30]) for t, gs in rows if gs][:SPORT_ROWS]
        held = screens.focused(self)
        was = dict(self.games)
        self.games = {5210 + r: rows[r][1] if r < len(rows) else [] for r in range(SPORT_ROWS)}
        for cid, gs in self.games.items():
            r = cid - 5210
            box, old = self.getControl(cid), was.get(cid, [])
            self.setProperty('row%d' % cid, rows[r][0] if r < len(rows) else '')
            same = bool(gs) and [g['id'] for g in old] == [g['id'] for g in gs] and box.size() == len(gs)
            if same:                            # the same games: only what they say changes, the highlight stays
                for i, g in enumerate(gs):
                    if g != old[i]:
                        box.getListItem(i).setProperties(self.card(g, teams))
            elif gs or box.size():
                at = box.getSelectedPosition() if held == cid else 0
                box.reset()
                box.addItems([li(sports.title(g), **self.card(g, teams)) for g in gs])
                if held == cid and gs:
                    box.selectItem(min(max(at, 0), len(gs) - 1))
                    self.aim(cid)
        if held in self.games and not self.games[held]:
            self.aim(5001)
        busy = self.back_work.busy              # nothing yet, nothing at all, or nobody answers: three different things
        self.setProperty('sportsnote', '' if rows else c.T(30155) if found else c.T(30425) if busy and busy[0] == 'scores' and not self.asked else c.T(30466) if sports.unreachable else c.T(30155))
        if not rows:
            self.setProperty('g_title', '')
        elif held in self.games and self.games[held]:
            self.hero_focus()
        else:
            self.hero(rows[0][1][0])

    def card(self, g, teams):
        p = screens.game_props(g)
        out = {k: p[k] for k in ('c1', 'c2', 'home', 'hlogo', 'alogo', 'live')}
        hit = self.which.get(g['id'])
        out.update(score=screens.score(g, '-') if g['state'] != 'pre' else '', when=screens.when(g, True), mine='1' if sports.is_mine(g, teams) else '',
                   sub=sub_line(g, c.show_name(hit[0][1]['name']), len(hit) - 1) if hit else sub_line(g))
        return out

    def which_channels(self, found):
        """Your best channel for each game, written on its card as it is found."""
        want = [g for g in found if g['state'] in ('live', 'pre') and g['id'] not in self.which]
        mine_leagues = set(sports.followed())
        want.sort(key=lambda g: (g['league'] not in mine_leagues, g['state'] != 'live', g['start']))
        if not want:
            return
        began, matcher = time.time(), sports.Matcher(want)
        for n, g in enumerate(want):
            if self.leaving or self.tab != 'sports':
                return
            self.which[g['id']] = [x for x in matcher.channels(g, 6) if x[0] >= 50]
            time.sleep(.004)
            if n % 12 == 11 or n == len(want) - 1:
                self.slow.ask('cards', self.write_channels)
        c.log('channels for %d games in %.1f s' % (len(want), time.time() - began))

    def write_channels(self):
        for cid, gs in self.games.items():
            box = self.getControl(cid)
            for i, g in enumerate(gs[:box.size()]):
                hit = self.which.get(g['id'])
                if hit:
                    box.getListItem(i).setProperty('sub', sub_line(g, c.show_name(hit[0][1]['name']), len(hit) - 1))
        self.hero_focus()

    def hero_focus(self):
        cid = screens.focused(self)
        gs = self.games.get(cid)
        if gs:
            i = self.getControl(cid).getSelectedPosition()
            if 0 <= i < len(gs):
                self.hero(gs[i])

    def hero(self, g):
        for k, v in screens.game_props(g).items():
            self.setProperty('g_' + k, v)
        hit = self.which.get(g['id'])
        self.setProperty('g_channel', '%s: %s' % (c.T(30401), '  •  '.join(dict.fromkeys(c.show_name(x[1]['name']) for x in hit[:3]))) if hit else ', '.join(g['nets'][:3]))

    def open_game(self, g):
        self.here = screens.focused(self)
        key = screens.game(g)
        if key:                                 # off: the other channels that show this game come next
            self.watch(store.channel(key), True, [x[1]['key'] for x in sports.channels(g) if x[1]['key'] != key])

    # ---- on demand

    def load_vod(self):
        from resources.lib.views import _allowed
        chips = self.getControl(6001)
        if not chips.size():
            chips.addItems([li(c.T(30109), on=1 if self.kind == 'movie' else ''), li(c.T(30110), on=1 if self.kind == 'series' else ''), li(c.T(30104))])
            self.filled(6001)
        off, on = _allowed(self.kind)
        self.vod_ok = off, on
        cats = [x for x in store.rows('SELECT k.*, (SELECT COUNT(*) FROM vod v WHERE v.kind=k.kind AND v.src=k.src AND v.cat=k.id) n FROM vod_cats k '
                                      'WHERE k.kind=? ORDER BY k.src, k.ord', (self.kind,)) if x['n'] and x['src'] in on and (x['src'], x['id']) not in off]
        rows = [(c.T(30140), 'added DESC', None), (c.T(30141), 'rating DESC, year DESC', None)] + [(library.group_name(x['name']), 'added DESC, name', (x['src'], x['id'])) for x in cats]
        any_ = store.rows('SELECT 1 FROM vod WHERE kind=? LIMIT 1', (self.kind,))
        self.setProperty('vodnote', '' if any_ else c.T(30457))
        self.vod_plan = rows if any_ else []
        self.vod_rows = {}
        self.setProperty('v_title', '')
        self.clearProperty('grid')
        for r in range(VOD_ROWS):
            self.getControl(6210 + r).reset()
            self.setProperty('row%d' % (6210 + r), '')
        for r in range(min(2, len(self.vod_plan))):
            self.fill_vod(r)

    def titles(self, order, cat, limit=40):
        off, on = self.vod_ok
        where, args = 'kind=?', [self.kind]
        if cat:
            where += ' AND src=? AND cat=?'
            args += list(cat)
        if order.startswith('rating'):
            where += ' AND rating<10 AND rating>0'
        out, seen = [], set()
        for v in store.rows('SELECT * FROM vod WHERE %s ORDER BY %s LIMIT %d' % (where, order, limit * 6), args):
            ident = v['tmdb'] or (v['norm'], v['year'])
            if v['src'] in on and (v['src'], v['cat']) not in off and ident not in seen:
                seen.add(ident)
                out.append(v)
                if len(out) >= limit:
                    break
        return out

    def fill_vod(self, r):
        if r >= min(VOD_ROWS, len(self.vod_plan)) or 6210 + r in self.vod_rows:
            return
        name, order, cat = self.vod_plan[r]
        found = self.titles(order, cat)
        if not found:                           # an empty row would trap the highlight
            self.vod_plan.pop(r)
            return self.fill_vod(r)
        cid = 6210 + r
        self.vod_rows[cid] = found
        rows = [poster(v) for v in found]
        if len(found) >= 40:
            rows.append(li(c.T(30458)))
        self.getControl(cid).addItems(rows)
        self.setProperty('row%d' % cid, name)
        if r == 0:
            self.setProperty('v_title', '')
            self.vod_hero(found[0])

    def vod_hero(self, v):
        self.setProperty('v_title', v['name'])
        self.setProperty('v_meta', screens.meta(v))
        self.setProperty('v_plot', v['plot'] or '')

    def vod_focus(self):
        cid = screens.focused(self)
        found = self.vod_rows.get(cid)
        if found:
            i = self.getControl(cid).getSelectedPosition()
            if 0 <= i < len(found):
                self.vod_hero(found[i])
            if cid != 6501:
                self.fill_vod(cid - 6210 + 1)
                self.fill_vod(cid - 6210 + 2)

    def grid(self, name, found):
        self.vod_rows[6501] = found
        box = self.getControl(6501)
        box.reset()
        box.addItems([poster(v) for v in found])
        self.setProperty('grid', name)
        self.setProperty('vodnote', '' if found else c.T(30459))
        if found:
            self.vod_hero(found[0])
            xbmc.sleep(60)
            self.aim(6501)

    def vod_search(self):
        q = c.norm(screens.ask(c.T(30104))).strip()
        if q:
            off, on = self.vod_ok
            found = [v for v in store.rows('SELECT * FROM vod WHERE instr(norm, ?)>0 ORDER BY year DESC LIMIT 300', (q,)) if v['src'] in on and (v['src'], v['cat']) not in off]
            self.grid('%s: %s' % (c.T(30104), q), found)

    # ---- the gear

    def tools(self):
        rows = [(c.T(30114), 'refresh', 'refresh'), (c.T(30113), 'sources', 'list'), (c.T(30111), 'add', 'add'), (c.T(30162), 'groups', 'folder'), (c.T(30108), 'leagues', 'trophy')]
        if xbmc.getSkinDir().startswith('skin.arctic.fuse'):
            rows.append((c.T(30160), 'af3', 'grid'))
        rows.append((c.T(30112), 'settings', 'settings'))
        got = pick('AB Live', rows, 'v' + c.addon().getAddonInfo('version'))
        if got == 'refresh':
            self.slow.ask('refresh', actions.run_refresh)
        elif got == 'sources':
            sid = pick(c.T(30113), [(s['name'], s['id'], 'list', c.T(30115) if not s.get('on', True) else c.T(30116) % s['error'] if s.get('error') else '') for s in store.sources()])
            if sid:
                actions.edit_source(sid)
                c.touch()
        elif got == 'add':
            actions.add_source()
        elif got == 'groups':
            actions.choose_groups()
        elif got == 'leagues':
            actions.pick_leagues()
            if self.tab == 'sports':
                self.slow.ask('sports', self.load_sports)
        elif got == 'af3':
            from resources.lib import af3_hub
            af3_hub.menu()
        elif got == 'settings':
            before = layout.theme()
            c.addon().openSettings()
            self.t = layout.theme()
            if before != self.t:
                c.notify(c.T(30460))
            self.refresh_view()

    # ---- keys

    def onFocus(self, cid):
        if cid in (1001, 3001):
            self.refresh_view()
        elif cid in self.games:
            self.slow.ask('hero', self.hero_focus, .12)
        elif cid in self.vod_rows:
            self.slow.ask('vhero', self.vod_focus, .12)

    def onClick(self, cid):
        self.handling = ('click %d' % cid, time.time())
        try:
            self.click(cid)
        finally:
            self.handling = None

    def click(self, cid):
        self.idle_at = time.time()
        if cid in TABS:
            self.clearProperty('groups')
            self.show_tab(TABS[cid], TABS[cid] in ('guide', 'channels'))
        elif cid == 105:
            self.search()
        elif cid == 106:
            self.tools()
        elif self.moving:
            if self.moving[0] in (600, 700):
                self.drop_group(self.moving[0])
            else:
                self.drop()
        elif cid in (1001, 3001):
            self.ok()
        elif cid in (600, 700):
            i = self.getControl(cid).getSelectedPosition()
            if 0 <= i < len(self.groups) and self.groups[i]['id'] == library.SWITCH:
                return self.slow.ask('groups', self.switch_groups)
            self.passing_group(cid)
            if cid == 600:
                self.close_groups()
            elif self.chans:
                self.aim(3001)
        elif cid == 5001:
            f = self.FILTERS[self.getControl(5001).getSelectedPosition()][0]
            if f == 'leagues':
                actions.pick_leagues()
            else:
                self.sport_filter = f
                self.chips(5001, [x[0] for x in self.FILTERS].index(f))
                return self.slow.ask('sports', self.fill_sports)
            self.slow.ask('sports', self.load_sports)
        elif cid in self.games:
            i = self.getControl(cid).getSelectedPosition()
            if 0 <= i < len(self.games[cid]):
                self.open_game(self.games[cid][i])
        elif cid == 6001:
            i = self.getControl(6001).getSelectedPosition()
            if i == 2:
                return self.vod_search()
            self.kind = ('movie', 'series')[i]
            self.chips(6001, i)
            self.slow.ask('vod', self.load_vod)
        elif cid in self.vod_rows:
            i = self.getControl(cid).getSelectedPosition()
            found = self.vod_rows[cid]
            self.here = cid
            if 0 <= i < len(found):
                if screens.title(found[i]):
                    self.playing = None
            elif i == len(found):
                name, order, cat = self.vod_plan[cid - 6210]
                self.grid(name, self.titles(order, cat, 600))

    def chips(self, cid, at):
        box = self.getControl(cid)
        for i in range(box.size()):
            box.getListItem(i).setProperty('on', '1' if i == at else '')

    held = False
    last_key = (0, 0)

    def onAction(self, action):
        self.handling = ('key %d' % action.getId(), time.time())
        try:
            self.key(action)
        finally:
            self.handling = None

    def key(self, action):
        a, cid = action.getId(), screens.focused(self)
        now = time.time()
        if a not in (0, 107, 999):              # noop and the mouse moving are not somebody at the remote
            self.held = a == self.last_key[0] and now - self.last_key[1] < .22
            self.last_key = (a, now)
            self.idle_at = now
        if c.home().getProperty('ABLive.Full'):
            c.home().clearProperty('ABLive.Full')
            return self.full()
        want = c.home().getProperty('ABLive.Tab')
        if want:
            c.home().clearProperty('ABLive.Tab')
            return self.show_tab(want, True)
        if a in overlay.DIGITS and self.tab in ('guide', 'channels'):
            self.digits = (self.digits + overlay.DIGITS[a])[-5:]
            self.digits_at = now
            return self.setProperty('number', self.digits)
        if a == STOP:
            play.stop()
            self.playing = None
            self.draw.ask('playing', self.show_playing)
            return self.refresh_view()
        if a in (PLAYPAUSE, PLAY, PAUSE) and self.playing:
            if xbmc.getCondVisibility('Player.Paused'):
                xbmc.Player().pause()
            return self.full()
        if not cid and a in (LEFT, RIGHT, UP, DOWN, SELECT) + BACK:
            return self.aim({'guide': 1001, 'channels': 3001, 'sports': 5001, 'vod': 6001}[self.tab])
        if cid:
            self.wanted = 0                     # the person moved on: nothing jumps any more
        if self.moving and a not in (0, 107, 999):
            if a != SELECT:                     # OK comes as a click
                self.moving_key(a, cid)
            return None
        if a in BACK:
            return self.back(cid)
        if cid in (600, 700) and a in (MENU, INFO):
            return self.group_menu(cid)
        if cid in (1001, 3001):
            return self.list_key(a)
        if cid == 600:
            if a == RIGHT:
                self.passing_group(600)
                return self.close_groups()
            if a in (UP, DOWN, PAGE_UP, PAGE_DOWN):
                self.slow.ask('pass', lambda: self.passing_group(600), .35)
            if a == LEFT:
                return self.aim(101)
        elif cid == 700:
            if a in (UP, DOWN, PAGE_UP, PAGE_DOWN):
                self.slow.ask('pass', lambda: self.passing_group(700), .35)
            if a == LEFT:
                return self.aim(102)
        elif cid in TABS or cid in (105, 106):
            if a == DOWN:
                self.clearProperty('groups')
                self.aim({'guide': 1001, 'channels': 3001, 'sports': 5001, 'vod': 6001}[self.tab])
        elif cid in self.games:
            if a in (LEFT, RIGHT):
                self.slow.ask('hero', self.hero_focus, .12)
            elif a in (MENU, INFO):
                i = self.getControl(cid).getSelectedPosition()
                if 0 <= i < len(self.games[cid]) and screens.game_menu(self.games[cid][i]):
                    self.slow.ask('sports', self.load_sports)
        elif cid in self.vod_rows and a in (LEFT, RIGHT, UP, DOWN):
            self.slow.ask('vhero', self.vod_focus, .12)
        elif cid == 6100:                       # down from the chips: to the rows, or to the page of posters
            self.aim(6501 if self.getProperty('grid') else 6210 if self.vod_rows else 6001)

    def list_key(self, a):
        if a in (UP, DOWN):
            return self.up_down(-1 if a == UP else 1)
        if a in (PAGE_UP, CH_UP, PAGE_DOWN, CH_DOWN):
            return self.up_down(-8 if a in (PAGE_UP, CH_UP) else 8)
        if a in (MENU, INFO):
            return self.ok(True)
        if not self.chans:
            if a == LEFT:
                return self.open_groups() if self.tab == 'guide' else self.aim(700)
            return None
        if self.tab == 'channels':
            if a == LEFT:
                self.aim(700)
            elif a == RIGHT and self.playing:
                self.full()
            return None
        if a in (LEFT, RIGHT):
            return self.across(-1 if a == LEFT else 1)
        if a in (FORWARD, REWIND):
            step = 7200 if a == FORWARD else -7200
            now = int(time.time())
            to = self.moment() + step
            if to < now and not library.catchup(self.chans[self.row], to):
                to = now
            self.at = 0 if abs(to - now) < 900 else to
            self.t0 = (to - 600) // HALF * HALF
            return self.refresh_view()

    def back(self, cid):
        """Now, then the groups, then the tabs, then out."""
        if cid == 1001:
            if self.at:
                self.rebase()
                return self.refresh_view()
            return self.open_groups()
        if cid == 600:
            self.clearProperty('groups')
            return self.aim(101)
        if cid == 3001:
            return self.aim(700) if self.getControl(700).size() else None
        if cid == 700:
            return self.aim(102)
        if cid == 6501:
            self.clearProperty('grid')
            self.vod_rows.pop(6501, None)
            return self.aim(6210)
        if cid in self.games or cid in self.vod_rows:
            box = self.getControl(cid)
            if box.getSelectedPosition() > 0:
                return box.selectItem(0)
            return self.aim(5001 if cid in self.games else 6001)
        if cid in (5001, 6001):
            return self.aim(103 if cid == 5001 else 104)
        if cid not in TABS and cid not in (105, 106):       # out only from the bar at the top
            return self.aim(next(i for i, x in TABS.items() if x == self.tab))
        self.leave()


def store_group(gid):
    if gid != 'search':
        data = store.user()
        if data.get('group') != gid:
            data['group'] = gid
            store.save_user(data)


def sub_line(g, channel='', more=0):
    now = time.time()
    day = '' if g['state'] == 'live' or time.localtime(g['start'])[:3] == time.localtime(now)[:3] else c.day(g['start'])
    return '  •  '.join(x for x in (day, channel + ('  +%d' % more if more > 0 else '') if channel else sports.league_name(g['league'])) if x)


def poster(v):
    out = li(v['name'], rating='%.1f' % v['rating'] if v['rating'] and v['rating'] < 10 else '')
    if v['icon']:
        out.setArt({'poster': v['icon']})
    return out


def run(tab='guide'):
    if c.home().getProperty('ABLive.App') == 'app':
        c.home().setProperty('ABLive.Tab', tab)
        return
    c.home().setProperty('ABLive.App', 'app')
    try:
        if refresh.seed():
            actions.guide_later()
        playing = None
        while tab:
            w = App('ablive-main.xml', layout.ready(), 'Default', '1080i').setup(tab if tab in TABS.values() else 'guide')
            w.t, w.playing = layout.theme(), playing
            w.doModal()
            w.leaving = True
            w.guide.close()
            tab, playing = (w.tab, w.playing) if w.again else ('', None)
            del w
    finally:
        for k in ('ABLive.App', 'ABLive.Tab', 'ABLive.Full'):
            c.home().clearProperty(k)
    skin_tab()


def skin_tab():
    """On the way out, once: offer the tab in Arctic Fuse 3."""
    if xbmc.getSkinDir() != 'skin.arctic.fuse.3' or store.user().get('af3_asked') or c.read_json('af3.json', {}).get('window') \
            or not store.rows('SELECT 1 FROM channels LIMIT 1'):
        return
    data = store.user()
    data['af3_asked'] = 1
    store.save_user(data)
    from resources.lib import af3_hub
    if xbmcgui.Dialog().yesno('AB Live', c.T(30182)):
        af3_hub.install()
