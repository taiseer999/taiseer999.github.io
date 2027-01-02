# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The full-screen app: Home, Search, Library, Calendar, Settings, and a page for every title, in one window.

Only the window's own thread touches the window. Workers read lists and hand what should be shown to post(), which
wakes that thread through a notification: a window that is changed from several threads at once can freeze Kodi."""
import collections
import gc
import itertools
import json
import random
import re
import threading
import time
import traceback
from urllib.parse import urlencode

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import af3_hub, common as c, data, layout as L, palette, rows, trailers, weather

T = c.T
LEFT, RIGHT, UP, DOWN, SELECT, INFO, MENU = 1, 2, 3, 4, 7, 11, 117
BACK = (9, 10, 92, 110)
PAGE_UP, PAGE_DOWN = 5, 6
TOOLS, LIVE, TUBE = 'plugin.program.abukarimtools', 'plugin.video.ablive', 'plugin.video.youtube'
OUT = {'live': LIVE, 'youtube': TUBE}       # tabs that open another add-on
GENRES = ((28, 28, 10759), (12, 12, 10759), (16, 16, 16), (35, 35, 35), (80, 80, 80), (99, 99, 99), (18, 18, 18), (10751, 10751, 10751), (14, 14, 10765), (36, 36, 0),
          (27, 27, 0), (9648, 9648, 9648), (10749, 10749, 0), (878, 878, 10765), (53, 53, 0), (10752, 10752, 10768), (37, 37, 37))
GENRE_NAMES = {28: ('Action', 'حركة'), 12: ('Adventure', 'مغامرات'), 16: ('Animation', 'رسوم متحركة'), 35: ('Comedy', 'كوميديا'), 80: ('Crime', 'جريمة'), 99: ('Documentary', 'وثائقي'),
               18: ('Drama', 'دراما'), 10751: ('Family', 'عائلي'), 14: ('Fantasy', 'فانتازيا'), 36: ('History', 'تاريخ'), 27: ('Horror', 'رعب'), 9648: ('Mystery', 'غموض'),
               10749: ('Romance', 'رومانسية'), 878: ('Science fiction', 'خيال علمي'), 53: ('Thriller', 'إثارة'), 10752: ('War', 'حرب'), 37: ('Western', 'غرب أمريكي')}
LTR = '\u200e'                               # keeps Arabic parts of a line in the order they were put in
DOT = LTR + '  [COLOR 80FFFFFF]•[/COLOR]  ' + LTR
PLAY = LTR + '\u00a0' * 6                   # room for the triangle on the Play button
ICON = L.UI + 'i_%s.png'


class Jobs(threading.Thread):
    """Runs named jobs off the window's thread, the newest of each name only."""

    def __init__(self):
        super().__init__(daemon=True)
        self.jobs, self.cond, self.gone = collections.OrderedDict(), threading.Condition(), False
        self.start()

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
                job = self.jobs.pop(due[0])[1]
            try:
                job()
            except OSError as e:                # a list that did not load
                c.warn(e)
            except Exception:
                c.warn(traceback.format_exc())


class Pump(xbmc.Monitor):
    """Made on the window's thread, so Kodi calls it there."""
    app = None

    def onNotification(self, sender, method, _data):
        if sender == c.ID and self.app:
            if method.endswith('.close'):
                return self.app.quit()
            self.app.drain()


# ---- what goes on a card -----------------------------------------------------------

def size_of(text):
    n = len(text)
    return 'a' if n <= 3 else 'b' if n <= 6 else 'c' if n <= 10 else 'd'


def side(text):
    """An Arabic part of a line that runs from the left: kept together, numbers in their places."""
    return '\u200f%s\u200f' % text if any('\u0600' <= ch <= '\u06ff' for ch in text) else text


def titled(name, sub=''):
    """A row's title with something smaller and paler after it."""
    return LTR + side(name) + (LTR + '  [COLOR 80FFFFFF]%s[/COLOR]' % side(sub) if sub else '')


def joined(words):
    return ('، ' if any('\u0600' <= ch <= '\u06ff' for ch in ''.join(words)) else ', ').join(words)


def turned(text):
    """In a window that runs from the right its lines do too: the marks that keep a line's parts in order say so."""
    return text.replace(LTR, '\u200f') if L.RTL else text


def li(label, **props):
    out = xbmcgui.ListItem(turned(label), offscreen=True)
    out.setProperties({k: turned(str(v)) for k, v in props.items() if v not in (None, '')})
    return out


def code(x):
    return 'S%d E%d' % (x['season'], x['episode']) if x['season'] >= 0 else 'E%d' % x['episode']


def card(x, shape='wide', inside=False, **more):
    """A title as a row of a list. inside: an episode on the page of its series."""
    pic = (x['poster'] or x['card']) if shape == 'poster' else (x['card'] or x['poster'])
    name, props = x['name'], {}
    if x['kind'] == 'episode':
        props['chip'] = 'E%d' % x['episode'] if inside else code(x)
        if not inside:
            name = x['show'] or name
    elif x['kind'] in ('folder', 'video') and (x['dir'] or not pic):
        own, wide = data.tile(x['icon'])
        pic = own if wide else ''
        if wide:
            props['bare'] = 1                   # it has its name on it
        else:
            props['icon'] = own or ICON % ('folder' if x['dir'] else 'movie')
    elif x['kind'] == 'person':
        pic = x['poster']
        if not pic:
            props['icon'] = ICON % 'person'
    if x['seen']:
        props['seen'] = 1
    if x['at'] and x['total']:
        props['bar'] = L.UI + 'bars/%d.png' % max(5, min(100, int(x['at'] / x['total'] * 20 + .5) * 5))
    if not inside and x['kind'] in ('tvshow', 'episode') and c.prefs()['new'] and data.is_new(x):
        props['new'] = 1
    props.update(more)
    props['acc'] = palette.known(x['fanart'] or x['card'] or x['poster'])
    if props.get('chip'):
        props['chipw'] = size_of(props['chip'])
    out = li(name, **props)
    if pic:
        out.setArt({'thumb': pic})
    return out


def seasons_text(n):
    return T('seasons1') if n == 1 else T('seasons2') if n == 2 else T('seasons', n) if n <= 10 else T('seasons_many', n)


def eyebrow(x):
    """'SERIES · 3 SEASONS · ENDED'"""
    k = x['kind']
    parts = [T({'movie': 'movie', 'tvshow': 'series', 'season': 'series', 'episode': 'series', 'person': 'person'}[k])] if k in ('movie', 'tvshow', 'season', 'episode', 'person') else []
    if k in ('tvshow', 'episode') and x.get('seasons'):
        parts.append(seasons_text(x['seasons']))
    if k == 'tvshow' and x.get('status'):
        parts.append(x['status'])
    return ' · '.join(parts).upper()


def score_text(x):
    s = data.imdb_score(x)
    return '[COLOR %s]%s[/COLOR]  %s' % (s[1], s[0], s[2]) if s else ''


def facts(x, full_date=False):
    """One line: episode, year, age rating, genres, length, score, with dots between them."""
    parts = []
    if x['kind'] == 'episode':
        parts.append('%s%s · %s' % (code(x), LTR, side(x['name'])) if x['name'] else code(x))
    parts.append(c.day(x['date']) if full_date and x.get('date') else str(x['year'] or ''))
    parts += [x.get('mpaa') or '', joined((x.get('genres') or [])[:2]), c.length(x['length']) if x.get('length') else '', '' if c.prefs()['ratings'] else score_text(x)]
    return LTR + DOT.join(p if '[COLOR' in p or LTR in p else side(p) for p in parts if p)


def credit(x):
    """Who made it. TMDb Helper gives a series' creators as its directors or writers."""
    people, word = (x.get('directors') or [])[:2], 'directed'
    if x['kind'] != 'movie':
        people, word = (x.get('writers') or x.get('directors') or [])[:2], 'created'
    return LTR + '%s%s [COLOR D9FFFFFF]%s[/COLOR]' % (T(word), LTR, joined(people)) if people else ''


def series_of(x):
    """The series an episode or a season belongs to."""
    out = dict(x, kind='tvshow', name=x['show'] or x['name'], season=-1, episode=-1, at=0, total=0, seen=False, length=0, date='', plot='', rating=0, scores={}, path='')
    d = data.known(x)
    return data.full(dict(out, name=d['name'], year=d['year'], plot=d['plot'])) if d else out


class App(xbmcgui.WindowXML):
    def setup(self, tab, title=None):
        self.page, self.first_title = '', title
        self.tab = tab
        self.queue, self.lock, self.called = collections.deque(), threading.Lock(), 0
        self.later, self.fetch, self.more = Jobs(), Jobs(), [Jobs(), Jobs()]
        self.turn = 0
        self.items = {}                         # list id: the items in it
        self.stack = []                         # pages under a title's page or a grid
        self.first, self.leaving, self.again = True, False, False
        self.shown = {}                         # page: when its lists were last read
        self.d, self.dz = None, ''
        self.grid_more, self.grid_of = {}, {}
        self.genre, self.kind = 0, 'movie'
        self.query, self.answer = '', None
        self.wish = self.lwish = self.gone = ''
        self.left, self.order, self.pics = 0.0, {}, {}
        self.intro, self.came, self.cinema, self.found = False, {}, None, {}
        self.lit, self.lit_in, self.tried = None, 'h', set()
        self.ltab, self.going, self.cal_start = 'all', {}, L.CAL
        self.home, self.spots, self.spot_at, self.under = [], [], 0, 0
        self.coloured = af3_hub.switched('Ratings.EnableColor')
        self.lwish = self.ltab
        self.held, self.sec_now, self.season_now = 0, '', None
        self.last_focus = {}
        self.picked, self.pick_how = set(), ''
        self.kept, self.hub_now = {}, ''
        return self

    # ---- the window's thread and the others

    def post(self, job):
        """Run a job on the window's own thread, soon."""
        now = time.time()
        with self.lock:
            call = not self.queue or now - self.called > .4         # one call is enough for all that waits
            self.queue.append(job)
            if call:
                self.called = now
        if call:
            xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'JSONRPC.NotifyAll', 'params': {'sender': c.ID, 'message': 'draw'}}))

    def drain(self):
        while not self.leaving:
            with self.lock:
                if not self.queue:
                    return
                job = self.queue.popleft()
            try:
                job()
            except Exception:
                c.warn(traceback.format_exc())

    def soon(self, name, job, wait):
        self.later.ask(name, lambda: self.post(job), wait)

    def work(self, name, job):
        """A list to read: taken by whichever of two workers is next."""
        self.turn += 1
        self.more[self.turn % 2].ask(name, job)

    def setProperty(self, key, value):
        super().setProperty(key, turned(value))

    def put(self, **props):
        for k, v in props.items():
            self.setProperty(k, str(v) if v not in (None, False) else '')

    def focused(self):
        try:
            return self.getFocusId()
        except RuntimeError:
            return 0

    def aim(self, cid, tries=10):
        """Give the highlight to a control. What is being shown at this moment takes it only a frame or two later,
        so it is tried again until it has it, unless somebody moved on meanwhile."""
        before = self.focused()
        try:
            self.setFocusId(cid)
        except RuntimeError:
            pass
        if tries and cid >= 200 or L.TAB <= cid < L.TAB + 60:
            def again():
                if self.focused() in (0, before, 196) and before != cid:
                    self.aim(cid, tries - 1) if tries else None
            self.soon('aim', again, .06)

    # Lists that run from the right hold their items backwards (layout.from_right). Here an item's number is always
    # its place in the order it was given; these know where in the list that is.

    def lined(self, cid, cards):
        how = L.LISTS.get(cid)
        if not how:
            return cards
        if how['kind'] == 'row':
            return cards[::-1]
        n, out = how['n'], []
        for i in range(0, len(cards), n):
            line = cards[i:i + n]
            out += [li('', pad=1) for _ in range(n - len(line))] + line[::-1]
        return out

    def place_of(self, cid, i, n):
        how = L.LISTS.get(cid)
        return i if not how else n - 1 - i if how['kind'] == 'row' else i - i % how['n'] + how['n'] - 1 - i % how['n']

    def index(self, cid):
        """The number of the item under the highlight, -1 for none."""
        n = len(self.items.get(cid) or [])
        if not n:
            return -1
        i = self.getControl(cid).getSelectedPosition()
        i = self.place_of(cid, i, n) if i >= 0 else -1          # the way there and back is the same
        return i if 0 <= i < n else -1

    def select(self, cid, i):
        self.getControl(cid).selectItem(self.place_of(cid, i, len(self.items[cid])))

    def at(self, cid):
        """The item under the highlight of a list."""
        i = self.index(cid)
        return self.items[cid][i] if i >= 0 else None

    def fill(self, cid, items, cards, keep=True):
        """New rows for a list, with the highlight where it was."""
        box = self.getControl(cid)
        old = self.at(cid) if keep else None
        mine = self.focused() == cid
        how = L.LISTS.get(cid)
        if how and 'x' in how:                  # a short list ends at the right edge as well
            box.setPosition(how['x'] + max(0, how['n'] - len(cards)) * how['pitch'], how['y'])
        box.reset()
        box.addItems(self.lined(cid, cards))
        self.items[cid] = items
        n = next((i for i, x in enumerate(items) if old and data.same(x) == data.same(old)), 0)
        if items and (n or how):
            self.select(cid, n)
        if mine:
            self.aim(cid)

    def set_bar(self, bar, part):
        """How much of a hero block's bar is filled."""
        wide, box = max(6, int(L.BAR * min(1, part))), self.getControl(bar)
        box.setWidth(wide)
        if L.RTL:
            box.setPosition(L.BAR_ROOM[bar] - wide, 12)

    # ---- opening and closing

    def onInit(self):
        if not self.first:
            if xbmc.getInfoLabel('Container(990).NumItems') == '0':
                return self.start_again()
            return self.come_back()
        self.first = False
        self.pump = Pump()
        self.pump.app = self
        self.getControl(990).addItems([li('1')])
        p = c.prefs()
        self.put(accent=palette.choose(p['colour']), t_live=p['live'] and c.has(LIVE) and 1, t_youtube=p['youtube'] and c.has(TUBE) and 1, t_calendar=p['calendar'] and 1, **{'t_' + k: p[k] and rows.section(k) and 1 for k in L.HUB_TABS})
        self.put(weather=p['weather'] and 1, g_disc=T('discover'))
        if p['motion']:
            self.put(motion=1)
        self.soon('ready', lambda: self.put(ready=1), 1.15 if self.intro else 0)
        self.cinema = trailers.Director(lambda on: self.post(lambda: self.put(trailer=on and 1)))
        self.cinema.window = self.number
        data.remember()
        self.go(self.tab, True)
        if self.first_title:
            self.open_title(self.first_title)

    def start_again(self):
        """The skin was loaded anew underneath and this window is empty now: a new one takes over."""
        c.log('the skin was reloaded: the app opens anew')
        self.again = True
        self.quit()

    def come_back(self):
        """From the player or another window."""
        self.put(busy='')
        if self.gone:                           # from the add-on of a tab: the highlight goes back to the page that is shown
            self.gone = ''
            self.to_tabs()
        self.soon('regain', self.regain, .15)
        self.soon('going', lambda: self.work('cw', self.read_going), 3)
        if self.page == 'detail' and self.d and self.d['kind'] == 'tvshow':
            self.soon('next', lambda: self.fetch.ask('next', lambda d=self.d: self.read_next(d)), 4)

    def regain(self, again=True):
        """Brought to the front by its number the window has no highlight, and no key does anything then."""
        if self.focused() not in (0, 196):
            return
        if again and self.held:
            self.aim(self.held)
            self.soon('regain', lambda: self.regain(False), .9)
        elif self.page in L.TABS:
            self.to_tabs()
        else:
            self.into_page()

    def quit(self):
        self.leaving = True
        if self.cinema:
            self.cinema.stop()
        self.pump.app = None
        for j in [self.later, self.fetch] + self.more:
            j.stop()
        self.close()

    def clear_up(self):
        """After the window has closed: lets go of everything that holds on to it, so that Kodi can free it."""
        if self.cinema:
            self.cinema.stop()
            self.cinema.join(4)
        end = time.time() + 1
        for j in [self.later, self.fetch] + self.more:
            j.stop()
            j.join(max(.05, end - time.time()))
            j.jobs.clear()
        self.queue.clear()
        self.items.clear()
        self.pump = self.done = self.lit = self.d = None

    # ---- keys

    def onAction(self, action):
        a, cid = action.getId(), self.focused()
        if self.getProperty('about'):
            if a in BACK + (RIGHT if L.RTL else LEFT,):
                self.close_about()
            return
        if self.getProperty('panel'):
            if a in BACK + (RIGHT if L.RTL else LEFT, MENU):
                self.close_panel()
            return
        if a in BACK:
            return self.back(cid)
        if a in (MENU, INFO):
            return self.options(cid, a == INFO)
        if a in (LEFT, RIGHT, UP, DOWN, PAGE_UP, PAGE_DOWN):
            if L.LISTS.get(cid, {}).get('kind') == 'grid' and self.items.get(cid) and self.index(cid) < 0:
                self.select(cid, len(self.items[cid]) - 1)          # past the end of the last line
            if cid in self.items or cid == 8000:
                self.soon('look', self.look, .05)
            elif not cid:
                self.home_in()

    def close_about(self):
        self.put(about='')
        self.aim(7104)

    def home_in(self):
        """Nothing has the highlight (a list was emptied under it): back to somewhere that can take it."""
        self.onFocus(199) if self.page not in ('detail', 'grid') else self.aim(7101 if self.page == 'detail' else L.FOUND_ID)
        if not self.focused():
            self.to_tabs()

    def back(self, cid):
        if self.page == 'detail':
            if self.dz:
                return self.onFocus(192)
            return self.pop()
        if self.page == 'grid':
            return self.pop()
        if L.TAB <= cid < L.TAB + 60:
            if self.page != 'home':
                self.go('home', False)
                return self.to_tabs()
            return self.quit()
        if self.page == 'home' and cid > L.HOME and cid < L.HOME + L.HOME_ROWS:
            return self.aim(L.HOME)
        if self.page in L.HUB_TABS and L.HUB < cid < L.HUB + L.HUB_ROWS:
            return self.aim(next((i for i in range(L.HUB, cid) if self.items.get(i)), cid)) if any(self.items.get(i) for i in range(L.HUB, cid)) else self.to_tabs()
        if self.page == 'settings' and cid == 8100:
            return self.aim(8000)
        if self.page == 'search' and cid not in (201, 202, 203, 204) and self.query:
            return self.aim(203)
        if self.page == 'search' and cid == 203 and self.query:
            return self.clear_search()
        self.to_tabs()

    def to_tabs(self):
        self.put(bar=1)
        self.wish = self.page
        self.aim(L.TAB + L.TABS.index(self.page))

    def tab_now(self):
        """The page of the tab that the highlight rests on."""
        if self.wish in OUT:
            if self.getProperty('bar') and self.focused() == L.TAB + L.TABS.index(self.wish):
                self.leave_for(self.wish)
        elif self.wish != self.page and self.wish in L.TABS and self.page in L.TABS:
            self.go(self.wish, False)

    def leave_for(self, name, again=False):
        """Opens the add-on of a tab: once each time the highlight comes to it, and with OK."""
        now = time.time()
        if (self.gone == name and not again) or now - self.left < 2.5:
            return
        self.gone, self.left = name, now
        self.trailer(None)
        xbmc.executebuiltin('RunScript(%s)' % OUT[name])

    def lib_now(self):
        if self.lwish != self.ltab:
            self.ltab = self.lwish
            self.put(ltab=self.ltab)
            self.load_library()

    def onFocus(self, cid):
        """The numbers below 200 only pass the highlight on to where it belongs at this moment."""
        if cid == 195:
            if self.page == 'home' and self.spots and L.HOME <= self.held < L.HOME + L.HOME_ROWS:
                self.spot_show()
                return self.aim(L.SPOT)
            return self.to_tabs()
        if cid == 194:
            self.put(lbar=1)
            return self.aim(L.LIB_TAB + L.LIB_TABS.index(self.ltab))
        if cid == 193:
            sec = self.getProperty('sec')
            return self.aim(L.SEC_TAB + 50 + L.SECTIONS.index(sec)) if sec else self.aim(7210 if self.getProperty('d_tv') else 7101)
        if cid == 197:
            return self.aim(self.section_list())
        if cid == 192:
            self.place('')
            return self.aim(7101)
        if cid == 198:
            up = self.items.get(7210) and self.getProperty('d_tv')
            self.place('ep' if up else '')
            return self.aim(7210 if up else 7101)
        if cid == 199:
            self.tab_now() if self.wish not in OUT else None
            self.lib_now()
            return self.into_page()
        if cid == 196:
            return None
        self.held = cid                         # what had it last, for the numbers above
        if L.HOME <= cid < L.HOME + L.HOME_ROWS and self.getProperty('spot'):
            self.put(spot='')                   # from here on the page shows what the highlight is on
        if cid not in self.items or self.page == 'detail':
            self.trailer(None)
        if L.TAB <= cid < L.TAB + len(L.TABS):
            self.put(bar=1, lbar='')
            self.wish = L.TABS[cid - L.TAB]
            if self.wish != self.gone:
                self.gone = ''
            if self.wish == self.page == 'home' and self.spots and not self.getProperty('spot'):
                self.soon('spot', self.spot_show, .2)           # two quick presses went past its buttons
            return self.soon('tab', self.tab_now, 4 if self.wish in OUT else .3)
        if L.LIB_TAB <= cid < L.LIB_TAB + len(L.LIB_TABS):
            self.put(bar='', lbar=1)
            self.lwish = L.LIB_TABS[cid - L.LIB_TAB]
            return self.soon('lib', self.lib_now, .35)
        self.put(bar='', lbar='')
        if self.page == 'detail':
            self.place('' if 7100 <= cid < 7200 else 'ep' if cid in (7200, 7210) else 'sec' if cid >= 7300 and cid < 7600 else self.dz)
            if L.SEC_TAB <= cid < L.SEC_TAB + len(L.SECTIONS):
                i = cid - L.SEC_TAB
                self.put(sec=L.SECTIONS[i])
                return self.aim(cid + 50)
            if 7101 <= cid <= 7106:
                self.put(d_hint='' if cid == 7101 else T({7102: 'sync', 7103: 'trailer', 7104: 'about', 7105: 'choose_player', 7106: 'pick_again'}[cid]))
        if cid in self.items or 7300 <= cid < 7400:
            self.soon('look', self.look, .05)

    def into_page(self):
        """Down from the bar at the top."""
        cid = self.focused()
        if self.page == 'home' and self.getProperty('spot') and self.held not in L.SPOT_BUTTONS:
            return self.aim(L.SPOT)
        target = {'home': L.HOME, 'korean': L.HUB, 'arabic': L.HUB, 'settings': 8000, 'calendar': self.cal_start, 'weather': L.WX_HOURS if self.items.get(L.WX_HOURS) else L.WX_DAYS, 'library': 194, 'search': 203,
                  'detail': 193 if not self.getProperty('d_tv') else 7210}.get(self.page, 0)
        last = self.last_focus.get(self.page)
        if self.page == 'library' and self.held in range(L.LIB_TAB, L.LIB_TAB + 60):
            target = next((L.LIB + r for r in range(L.LIB_ROWS) if self.items.get(L.LIB + r) and self.getProperty('row%d' % (L.LIB + r))), 0)
        elif self.page == 'search' and self.held in (201, 202, 203, 204):
            target = next((L.FIND + r for r in range(L.FIND_ROWS) if self.items.get(L.FIND + r)), 0) if self.query else L.GRID_ID if self.items.get(L.GRID_ID) else 0
        elif last and self.items.get(last) and self.page in ('home', 'calendar') + L.HUB_TABS:
            target = last
        if self.getProperty('n_title') and self.getProperty('n_retry') and self.page in ('home', 'calendar', 'library', 'weather') + L.HUB_TABS:
            target = 4001 if self.page != 'library' or self.held in range(L.LIB_TAB, L.LIB_TAB + 60) else target
        elif target in self.items and not self.items[target]:
            target = next((i for i in range(target, target + 24) if self.items.get(i)), 0)
        if target in (193, 194):
            return self.onFocus(target)
        self.aim(target or self.held or cid)

    def look(self):
        """The highlight rests on something: show what it is, and read its details."""
        cid = self.focused()
        if cid == 8000:
            return self.settings_rows()
        if cid in (7200, 7210) or 7300 <= cid < 7500:
            return self.look_detail(cid)
        x = self.at(cid)
        if not x or self.page == 'weather':
            return
        self.last_focus[self.page] = cid
        if cid in (L.GRID_ID, L.FOUND_ID):
            self.grid_end(cid)
        if self.page == 'calendar':
            return self.soon('accent', lambda: self.tint(x), .3)
        if L.HOME <= cid < L.HOME + L.HOME_ROWS:
            self.more_rows(cid - L.HOME)
            self.soon('feed', lambda: self.feed(cid - L.HOME), .4)
        self.hero(x)
        self.trailer(x)
        if data.wants(x):
            self.soon('details', lambda: self.fetch.ask('details', lambda: self.learn(x)), .35)

    def ask_scores(self, x):
        """The ratings come from several sites and can take a while: asked for on their own, after the rest."""
        k = data.key(x)
        if k and k not in self.tried and c.prefs()['ratings'] and (data.known(x) or {}).get('scored') != data.ASKED:
            self.soon('scores', lambda: self.lit is x and (self.tried.add(k), self.work('scores', lambda: self.learn(x, True))), .8)

    def trailer(self, x):
        """The title whose trailer may play; None: there is none to play, and one that plays ends."""
        if x is None or self.page not in ('home', 'search', 'library', 'grid') + L.HUB_TABS or not c.prefs()['trailers'] or self.getProperty('panel'):
            x = None
        if not self.cinema:
            return
        if self.getProperty('trailer') and (not x or data.key(x) != self.cinema.now):
            self.put(trailer='')
        self.cinema.want(x)

    def learn(self, x, scores=False):
        if data.details(x, scores):
            self.post(lambda: (self.hero(x, self.lit_in), self.trailer(x) if self.lit_in == 'h' and self.at(self.focused()) is x else None) if self.lit is x else None)

    def onClick(self, cid):
        self.put(busy='')
        if L.TAB <= cid < L.TAB + 60:
            self.wish = L.TABS[(cid - L.TAB) % 50]
            return self.leave_for(self.wish, True) if self.wish in OUT else self.onFocus(199)
        if L.LIB_TAB <= cid < L.LIB_TAB + 60:
            return self.onFocus(199)
        if cid in (L.SPOT + 2, 204):
            return self.pick_for_me()
        if cid in (L.SPOT, L.SPOT + 1) and self.spots:
            x = self.spots[self.spot_at]
            return self.play(x) if cid == L.SPOT and x['kind'] == 'movie' else self.open_title(x)
        if cid == 4001:
            self.to_tabs()
            self.shown = {}
            return self.go(self.page, False)
        if cid == 201:
            return self.pick_genre()
        if cid == 202:
            return self.pick_recent()
        if cid == 203:
            text = xbmcgui.Dialog().input(T('search_hint'), self.query).strip()
            return self.find(text) if text else None
        if cid == 7600:
            return self.close_about()
        if cid == 900:
            return self.chosen()
        if cid in (8000, 8100):
            return self.aim(8100) if cid == 8000 else self.setting()
        if cid == 7101:
            return self.play_title()
        if cid == 7102:
            return self.sync(self.d)
        if cid == 7103:
            return self.play_trailer(self.d)
        if cid == 7104:
            return self.about()
        if cid == 7105:
            return self.play_title(ask=True)
        if cid == 7106:
            return self.pick(self.pick_how, True)
        if cid == 7200:
            return self.aim(7210)
        if 7300 <= cid < 7400:
            return self.aim(self.section_list())
        x = self.at(cid)
        if not x or self.page == 'weather':
            return
        if cid == 7210:
            return self.play(x)
        if cid == L.SEC + 20:
            return self.run('PlayMedia("%s")' % x['path'])
        if cid == L.HOME and self.getProperty('cw'):
            return self.play(x)
        self.open(x)

    def open(self, x):
        """What OK does on a card."""
        k = x['kind']
        if k == 'person' and x['tmdb']:
            return self.open_grid([T('people'), x['name']], data.helper('credits_in_both', tmdb_type='person', tmdb_id=x['tmdb']))
        if data.key(x):
            return self.open_title(x)
        if data.wants(x):
            return self.find_first(x, self.open)
        if x['dir']:
            return self.open_grid([re.sub('[\u200e\u200f]', '', self.getProperty('row%d' % self.focused()).split('  [')[0]) or T('see_all'), x['name']], x['path'])
        self.run('PlayMedia("%s")' % x['path'])

    def find_first(self, x, then):
        """A title without its number at TMDb: looked up, then what was asked for goes on."""
        page = self.page
        self.put(busy=1)

        def job():
            try:
                data.identify(x)
            except OSError as e:
                c.log('search: %s' % e)
            x['sought'] = 1
            self.post(lambda: (self.put(busy=''), then(x) if self.page == page else None))
        self.fetch.ask('find', job)

    def run(self, builtin):
        self.trailer(None)
        self.put(busy=1)
        self.soon('busy', lambda: self.put(busy=''), 8)
        xbmc.executebuiltin(builtin)

    # ---- pages

    def go(self, page, focus):
        self.page = page
        self.put(page=page, n_title='', bg='')
        now = time.time()
        fresh = now - self.shown.get(page, 0) < 1200
        if page == 'home':
            self.load_home(fresh)
        elif page == 'search':
            self.load_search(fresh)
        elif page == 'library':
            self.put(ltab=self.ltab)
            self.load_library(fresh)
        elif page in L.HUB_TABS:
            self.load_hub(page, fresh)
        elif page == 'calendar' and not fresh:
            self.load_calendar()
        elif page == 'settings':
            self.load_settings()
        elif page == 'weather':
            self.load_weather()
        self.shown[page] = self.shown.get(page, 0) if fresh else now
        if focus:
            self.to_tabs()

    def say(self, title='', body='', retry=False):
        self.put(n_title=title, n_body=body, n_retry=retry and 1)

    def scores(self, prefix, f):
        """The line of ratings, with the pictures of the running skin when it is Arctic Fuse 3."""
        got = []
        if f and c.prefs()['ratings'] and f['kind'] in ('movie', 'tvshow', 'season', 'episode'):
            movie = f['kind'] == 'movie'
            if movie not in self.order:
                self.order[movie] = data.scores_order(movie)
            got = data.ratings(f, self.order[movie])
        kind = 'color' if self.coloured else 'monochrome'      # as it is set in the skin
        if kind not in self.pics:
            where = ('special://skin/' if xbmc.getSkinDir() == af3_hub.SKIN else 'special://home/addons/%s/' % af3_hub.SKIN) + 'media/flags/%s/ratings/' % kind
            self.pics[kind] = where if xbmcvfs.exists(where + 'imdb.png') else ''
        pics = self.pics[kind]
        for i in range(L.SLOTS):
            k, pic, name, colour, text = got[i] if i < len(got) else ('',) * 5
            n = '%s_r%d' % (prefix, i)
            self.setProperty(n + 'i', pics + pic + '.png' if pics and pic else '')
            self.setProperty(n + 'w', '1' if k in ('imdb', 'mal') else '')
            text = text and ('\u00a0' * 3 + text if L.RTL else text + '\u00a0' * 3)              # room before the end of its pill
            self.setProperty(n, text if pics or not text else '[COLOR %s]%s[/COLOR]  %s' % (colour, name, text))

    def enter(self, prefix, what):
        """Something else is shown in a hero block: its texts come in anew."""
        if self.came.get(prefix) != what and c.prefs()['motion']:
            self.put(**{prefix + '_in': '0'})
            self.soon('in' + prefix, lambda: self.put(**{prefix + '_in': '1'}), .03)
        self.came[prefix] = what

    def follows(self, x):
        """A folder of Home whose content is shown in the row under it: that gives the picture behind the page."""
        i = self.focused() - L.HOME
        if not (x['dir'] and 0 <= i + 1 < len(self.home) and self.home[i + 1].get('stacked')):
            return False
        below = self.items.get(L.HOME + i + 1)
        if self.fed.get(i + 1) == x['path'] and below and below[0]['fanart']:
            self.put(bg=below[0]['fanart'])
        return True

    def hero(self, x, prefix='h'):
        """The block that tells what the highlight is on, and the picture behind everything."""
        f = data.full(x)
        self.lit, self.lit_in = x, prefix
        self.enter(prefix, (self.page, x['kind'], x['tmdb'], x['season'], x['episode'], x['name']))
        self.ask_scores(x)
        s = self.setProperty
        folder = x['kind'] in ('folder', 'video')
        show = x['kind'] == 'episode'
        s(prefix + '_eye', eyebrow(f))
        s(prefix + '_logo', f.get('logo') or '' if not folder and x['kind'] != 'person' else '')
        s(prefix + '_name', (f['show'] or f['name']) if show else f['name'])
        s(prefix + '_meta', facts(f) if not folder else '')
        part = x['at'] / x['total'] if x['at'] and x['total'] else 0
        s(prefix + '_left', c.left(x['total'] - x['at']) if part else '')
        if part:
            for bar in L.BARS[prefix]:
                self.set_bar(bar, part)
        self.scores(prefix, f)
        made = credit(f) if x['kind'] in ('movie', 'tvshow') and not part else ''
        s(prefix + '_plot', x['plot'] or f['plot'])
        s(prefix + '_credit', made)
        if f['fanart']:
            s('bg', f['fanart'])
        elif not folder or not self.follows(x):
            s('bg', '')
        self.soon('accent', lambda: self.tint(f), .25)

    def tint(self, x):
        link = x['fanart'] or x['card'] or x['poster'] or (data.tile(x['icon'])[0] if x['dir'] else '')

        cid = self.focused()

        def show(color):
            self.put(accent=color)
            if cid in self.items and self.focused() == cid and self.items[cid]:
                self.getControl(cid).getSelectedItem().setProperty('acc', color)    # its glow and bar

        def job():
            color = palette.accent(link)
            self.post(lambda: show(color))
        self.more[0].ask('accent', job)

    # ---- home

    def load_home(self, fresh):
        if fresh:
            return self.soon('look', self.look_first, .05)
        self.home = [{'id': 'cw', 'name': T('cw'), 'hub': '', 'path': '', 'below': 0}]
        for r in rows.every():
            if r['off']:
                continue
            self.home.append(r)
            for n in range(r['below']):             # rows that show what the highlight is on in the row above them
                self.home.append({'id': '%s/%d' % (r['id'], n + 1), 'name': r['name'], 'hub': '', 'path': '', 'below': 0, 'stacked': True})
        if len(self.home) > L.HOME_ROWS:
            c.warn('%d rows, %d are shown' % (len(self.home), L.HOME_ROWS))
        del self.home[L.HOME_ROWS:]
        self.kept = c.read_json('rows.json', {})
        self.asked, self.pending, self.fed = set(), set(), {}
        for cid in [k for k in self.items if L.HOME <= k < L.HOME + L.HOME_ROWS and self.items[k]]:
            self.getControl(cid).reset()
        for i in range(L.HOME_ROWS):
            self.put(**{'row%d' % (L.HOME + i): ''})
            self.items[L.HOME + i] = []
        self.spots = []
        self.put(cw=1, h_wait=1, spot='')
        self.more_rows(0)
        if c.prefs()['spot'] and c.has(data.HELPER):
            self.work('spots', self.read_spots)
        if c.prefs()['new']:
            self.fetch.ask('fresh', self.read_fresh, 2)

    def more_rows(self, at):
        """Reads rows until there are some below this one: all at once would take long when there are many."""
        ahead = 0
        for i in range(len(self.home)):
            r = self.home[i]
            if i not in self.asked and not r.get('stacked'):
                self.asked.add(i)
                self.pending.add(i)
                if self.kept.get(r['id']):
                    self.show_row(i, r, self.kept[r['id']])
                self.work('cw', self.read_going) if r['id'] == 'cw' else self.work('row%d' % i, lambda i=i, r=r: self.read_row(i, r))
            if i > at and (self.items.get(L.HOME + i) or i in self.pending):
                ahead += 1
                if ahead >= 5:
                    return

    def feed(self, i):
        """The row under this one shows what the highlight is on here."""
        n = i + 1
        if n >= len(self.home) or not self.home[n].get('stacked'):
            return
        x, r = self.at(L.HOME + i), self.home[n]
        path = x['path'] if x and x['dir'] and '://' in x['path'] else ''
        if self.fed.get(n) == path:
            return
        self.fed[n] = path

        def show(got):
            if self.fed.get(n) != path or n >= len(self.home) or self.home[n] is not r:
                return
            self.put(**{'row%d' % (L.HOME + n): titled(x['name'], r['name']) if got else ''})
            self.fill_home(n, got, False)
            self.feed(n)
            if got and got[0]['fanart'] and self.page == 'home' and self.focused() == L.HOME + i and self.at(L.HOME + i) is x:
                self.put(bg=got[0]['fanart'])       # behind a folder stands what is in it
                self.soon('accent', lambda: self.tint(got[0]), .1)

        def job():
            try:
                got = data.listing(path, 30)[0]
            except OSError as e:
                c.warn('%s: %s' % (r['name'], e))
                got = []
            self.post(lambda: show(got))
        self.work('row%d' % n, job) if path else show([])

    def read_going(self):
        items = data.without_removed(data.continue_watching(str(int(time.time()))))
        self.post(lambda: self.got_going(items))

    def got_going(self, items):
        self.going = {data.same(x): x for x in items}
        if self.home and self.home[0]['id'] == 'cw':
            self.show_row(0, self.home[0], items, True)
        if self.page == 'detail' and self.d and self.d['kind'] == 'movie':
            self.play_label()

    def fill_home(self, i, items, keep=True):
        """Folders have wide cards, also where titles are posters."""
        wide = sum(1 for x in items if x['kind'] == 'folder') * 2 > len(items)
        self.put(**{'wide%d' % (L.HOME + i): 1 if wide else ''})
        shape = 'wide' if wide else c.prefs()['shape']
        self.fill(L.HOME + i, items, [card(x, shape) for x in items], keep)

    def read_row(self, i, r):
        items, state = [], 'empty'
        try:
            items = data.listing(r['path'], 30)[0]
        except OSError as e:
            c.warn('%s: %s' % (r['name'], e))
            state = 'failed'
        self.found[r['id']] = '' if items else state            # the settings tell why a row is not there
        self.post(lambda: self.show_row(i, r, items, True))

    def show_row(self, i, r, items, new=False):
        if i >= len(self.home) or self.home[i]['id'] != r['id']:
            return                              # the rows were changed meanwhile
        cid = L.HOME + i
        before = self.items.get(cid) or []
        if new:
            self.pending.discard(i)
            if items or r['id'] == 'cw':
                self.kept[r['id']] = items
            else:
                items = before                  # did not load this time: what it had stays
        if items != before or (items and not self.getProperty('row%d' % cid)):
            if items:
                self.put(**{'row%d' % cid: titled(r['name'], r['hub'] if r['hub'] != r['name'] else '')})
            self.fill_home(i, items)
            if not items:
                gone = self.focused() in (cid, 0)
                self.put(**{'row%d' % cid: ''})
                if gone and self.page == 'home':
                    self.soon('home_in', self.home_in, .05)
        if items and self.getProperty('h_wait'):
            self.put(h_wait='')
            self.soon('look', self.look_first, .05)
        self.feed(i)
        if new and not items:
            self.more_rows(max(0, self.focused() - L.HOME) if L.HOME <= self.focused() < L.HOME + L.HOME_ROWS else 0)       # the next one comes in its place
        if new and not self.pending:
            if not any(self.items.get(L.HOME + n) for n in range(L.HOME_ROWS)):
                self.put(h_wait='')
                if self.page == 'home':
                    self.say(T('home_empty'), T('home_empty2') if c.has(data.HELPER) else T('need_tmdbh'), True)
            kept = {k: v[:20] for k, v in self.kept.items() if any(h['id'] == k for h in self.home)}
            self.fetch.ask('keep', lambda: c.write_json('rows.json', kept))

    def read_fresh(self):
        data.read_fresh()
        self.post(self.mark_fresh)

    def mark_fresh(self):
        """The mark of a new episode on the cards that are there already."""
        on = c.prefs()['new']
        for cid, items in self.items.items():
            if not (L.HOME <= cid < L.HOME + L.HOME_ROWS or L.LIB <= cid < L.LIB + L.LIB_ROWS or L.HUB <= cid < L.HUB + L.HUB_ROWS):
                continue
            box = None
            for i, x in enumerate(items):
                if x['kind'] in ('tvshow', 'episode'):
                    box = box or self.getControl(cid)
                    box.getListItem(self.place_of(cid, i, len(items))).setProperty('new', '1' if on and data.is_new(x) else '')

    def look_first(self):
        """The page opens on the bar at the top: the first title shows behind it all the same."""
        if self.page != 'home' or self.at(self.focused()):
            return
        if self.spots:
            return self.spot_show()
        last = self.last_focus.get('home') or 0
        cid = last if self.items.get(last) else next((L.HOME + n for n in range(L.HOME_ROWS) if self.items.get(L.HOME + n)), 0)
        if cid:
            x = self.at(cid) or self.items[cid][0]
            self.hero(x)
            if data.wants(x):
                self.fetch.ask('details', lambda: data.details(x) and self.post(lambda: self.page == 'home' and self.hero(x)))

    def read_spots(self):
        """What is trending, films and series in turns, for the top of Home."""
        lists = []
        for kind in ('movie', 'tv'):
            try:
                lists.append([x for x in data.listing(data.helper('trending_week', tmdb_type=kind), 20)[0][:10] if x['fanart'] and data.key(x)])
            except OSError as e:
                c.log('spotlight: %s' % e)
        for one in lists:
            random.shuffle(one)
        got = [x for pair in itertools.zip_longest(*lists) for x in pair if x][:L.SPOTS]
        for x in got:
            data.details(x)                     # its logo

        def show():
            self.spots, self.spot_at = got, 0
            self.put(**{'spot_n%d' % n: 1 if n < len(got) else '' for n in range(L.SPOTS)})
            self.look_first()
        if got and c.prefs()['spot']:
            self.post(show)

    def spot_show(self, step=0):
        """One of them, and after a while the next, for as long as the highlight is above the rows."""
        if self.page != 'home' or not self.spots or self.items.get(self.focused()):
            return
        top = xbmcgui.getCurrentWindowId() == self.number and not self.getProperty('panel') and not xbmc.getCondVisibility('System.HasActiveModalDialog | System.ScreenSaverActive')
        if top or not step:
            self.spot_at = (self.spot_at + step) % len(self.spots)
            self.put(spot=self.spot_at + 1)
            self.hero(self.spots[self.spot_at])
        self.soon('spot', lambda: self.spot_show(1), 9)

    # ---- a suggestion

    def pick_for_me(self):
        i = 1 if c.arabic() else 0
        choices = [(T('pick_any'), 'casino', 'any', False), (T('pick_list'), 'bookmark', 'list', False), (T('pick_short'), 'schedule', 'short', False), (T('pick_tv'), 'tv', 'tv', False)]
        choices += [(GENRE_NAMES[g][i], 'movie', str(g), False) for g in (35, 28, 53, 27, 10751, 10749, 878, 80, 16, 18)]
        self.panel(T('pick'), T('pick2'), choices, self.pick)

    def pick(self, how, again=False):
        """Opens a well rated title that was not seen, another one each time."""
        under, self.pick_how = self.d, how
        self.put(busy=1)

        def job():
            got = []
            try:
                got = self.candidates(how)
            except OSError as e:
                c.log('suggestion: %s' % e)
            got = [x for x in got if data.key(x) and not x['seen']]
            new = [x for x in got if data.key(x) not in self.picked] or got
            self.post(lambda: show(random.choice(new) if new else None))

        def show(x):
            self.put(busy='')
            if self.d is not under or self.getProperty('panel'):
                return                          # gone elsewhere meanwhile
            if not x:
                return c.notify(T('pick_none'))
            self.picked.add(data.key(x))
            self.show_title(x) if again else self.open_title(x)
            self.put(d_pick=1)
            if again:
                self.soon('again', lambda: self.aim(7106), .25)
        self.work('pick', job)

    @staticmethod
    def candidates(how):
        if how == 'list':
            return [x for kind in ('movie', 'tv') for x in data.listing(data.helper('trakt_watchlist', tmdb_type=kind), 100)[0]]
        kind = 'tv' if how == 'tv' or how == 'any' and random.random() < .4 else 'movie'
        ask = {'sort_by': 'popularity.desc', 'vote_average.gte': 6.8, 'vote_count.gte': 150 if kind == 'tv' else 400, 'with_id': 'True'}
        if how == 'short':
            ask.update({'with_runtime.gte': 60, 'with_runtime.lte': 95})
        elif how.isdigit():
            ask['with_genres'] = how
        for page in (random.randint(1, 15 if how in ('any', 'tv') else 8), 1):
            got = data.listing(data.helper('discover', tmdb_type=kind, page=page, **ask))[0]
            if got:
                return got
        return []

    # ---- the weather

    def load_weather(self, tries=12):
        """Kodi fetches it when somebody asks; until then the page waits."""
        if self.page != 'weather':
            return
        now = weather.read()
        if not now:
            if not xbmc.getInfoLabel('Weather.Plugin') or not tries:
                self.put(w_wait='', w_temp='')
                return self.say(T('w_none'), T('w_none2'), True)
            self.put(w_wait=1 if not self.getProperty('w_temp') else '')
            return self.soon('weather', lambda: self.load_weather(tries - 1), 1)
        self.say()
        self.put(w_wait='', w_icon=now['icon'], w_place=now['place'], w_temp=now['temp'], w_words=now['words'], w_feels=T('w_feels', now['feels']) if now['feels'] else '',
                 w_hours=now['hours'] and 1, w_days=now['days'] and 1, accent=palette.fixed or now['light'])
        for i in range(L.FACTS):
            k, pic, v = now['facts'][i] if i < len(now['facts']) else ('', '', '')
            self.put(**{'w_f%d' % i: v, 'w_f%dn' % i: k and T(k), 'w_f%di' % i: pic and ICON % pic})
        for cid, got in ((L.WX_HOURS, now['hours']), (L.WX_DAYS, now['days'])):
            self.fill(cid, got, [li(x['name'], icon=x['icon'], temp=x['temp'] if 'high' not in x else '%s [COLOR 80FFFFFF]%s[/COLOR]' % (x['high'], x['low']), rain=x.get('rain'), words=x.get('words')) for x in got], False)
        self.soon('weather', self.load_weather, 600)

    # ---- search and looking around

    def load_search(self, fresh):
        if not fresh and not self.items.get(L.GRID_ID):
            self.load_discover()
        x = self.items.get(L.GRID_ID) if not self.query else next((self.items[L.FIND + r] for r in range(3) if self.items.get(L.FIND + r)), None)
        if x:
            self.hero(x[0])

    def load_discover(self):
        self.put(s_wait=1)
        name = GENRE_NAMES[self.genre][1 if c.arabic() else 0] if self.genre else T('all_genres')
        self.put(g_disc=titled(T('discover'), '%s · %s' % (T('movies' if self.kind == 'movie' else 'tvshows'), name)))
        if self.genre:
            g = next(x for x in GENRES if x[0] == self.genre)
            path = data.helper('discover', tmdb_type=self.kind, with_genres=(g[1] if self.kind == 'movie' else g[2]) or g[1], with_id='True')
        else:
            path = data.helper('trending_week', tmdb_type=self.kind)
        self.fetch.ask('grid', lambda: self.read_grid(L.GRID_ID, path))

    def pick_genre(self):
        i = 1 if c.arabic() else 0
        choices = [(T('movies'), 'movie', ('kind', 'movie'), self.kind == 'movie'), (T('tvshows'), 'tv', ('kind', 'tv'), self.kind == 'tv'), (T('all_genres'), 'grid_view', ('genre', 0), not self.genre)]
        choices += [(GENRE_NAMES[g][i], 'explore', ('genre', g), g == self.genre) for g, _m, tv in GENRES if self.kind == 'movie' or tv]

        def done(v):
            setattr(self, v[0], v[1])
            if v[0] == 'kind' and self.genre and v[1] == 'tv' and not next(x for x in GENRES if x[0] == self.genre)[2]:
                self.genre = 0
            self.clear_search(False)
            self.load_discover()
        self.panel(T('search'), T('discover'), choices, done)

    def pick_recent(self):
        past = c.prefs()['searches']
        choices = [(q, 'history', q, False) for q in past]
        if past:
            choices.append((T('forget'), 'delete', None, False))
        if not choices:
            return self.onClick(203)

        def done(v):
            if v is None:
                return c.save_pref('searches', [])
            self.find(v)
        self.panel(T('search'), T('recent'), choices, done)

    def find(self, text):
        past = c.prefs()['searches']
        c.save_pref('searches', [text] + [x for x in past if x != text][:11])
        self.query, self.answer = text, text
        self.say()
        self.put(q=text, s_wait=1, h_name='')
        for r in range(L.FIND_ROWS):
            self.put(**{'row%d' % (L.FIND + r): ''})
            self.items[L.FIND + r] = []
        left = [L.FIND_ROWS]
        shape = c.prefs()['shape']

        def read(r, kind, name):
            try:
                got = data.listing(data.helper('search', tmdb_type=kind, query=text), 30)[0]
            except OSError as e:
                c.warn(e)
                got = []
            self.post(lambda: show(r, name, got))

        def show(r, name, got):
            if self.query != text:
                return
            left[0] -= 1
            if got:
                self.put(s_wait='', **{'row%d' % (L.FIND + r): titled(T(name), str(len(got)))})
                self.fill(L.FIND + r, got, [card(x, 'poster' if x['kind'] == 'person' else shape) for x in got], False)
                if self.page == 'search' and not any(self.items.get(L.FIND + n) for n in range(r)):
                    self.hero(got[0])
            if not left[0]:
                self.put(s_wait='')
                top = next((L.FIND + n for n in range(L.FIND_ROWS) if self.items.get(L.FIND + n)), 0)
                if top and self.page == 'search' and self.focused() in (0, 196, 202, 203, 204):
                    self.aim(top)
                    self.soon('look', self.look, .2)
                if self.page == 'search' and not any(self.items.get(L.FIND + n) for n in range(L.FIND_ROWS)):
                    self.say(T('nothing', text), T('nothing2'))
        for r, (kind, name) in enumerate((('movie', 'movies'), ('tv', 'tvshows'), ('person', 'people'))):
            self.work('find%d' % r, lambda r=r, kind=kind, name=name: read(r, kind, name))

    def clear_search(self, focus=True):
        self.query = ''
        self.say()
        self.put(q='', s_wait='')
        if focus:
            self.aim(203)
        if self.items.get(L.GRID_ID):
            self.hero(self.at(L.GRID_ID) or self.items[L.GRID_ID][0])
        else:
            self.load_discover()

    # ---- grids

    def read_grid(self, cid, path, more=False):
        try:
            got, after = data.listing(path)
        except OSError as e:
            c.warn(e)
            got, after = [], ''
        self.post(lambda: self.show_grid(cid, path, got, after, more))

    def show_grid(self, cid, path, got, after, more):
        if more and self.grid_of.get(cid) != path:
            return
        cards = [card(x, chip=None if x['kind'] != 'episode' else code(x)) for x in got]
        if more:
            have = self.items[cid]
            if cid in L.LISTS and len(have) % L.LISTS[cid]['n']:        # its last line is not full: that one changes
                was, have = self.index(cid), have + got
                self.fill(cid, have, [card(x, chip=None if x['kind'] != 'episode' else code(x)) for x in have], False)
                self.select(cid, max(0, was))
            else:
                self.getControl(cid).addItems(self.lined(cid, cards))
                self.items[cid] = have + got
        else:
            self.fill(cid, got, cards, False)
            self.put(**{'s_wait' if cid == L.GRID_ID else 'g_wait': ''})
            if cid == L.FOUND_ID and self.page == 'grid':
                if got:
                    self.soon('grid', lambda: (self.aim(cid), self.look()), .05)
                else:
                    self.say(self.getProperty('crumb').split('›')[-1].strip(), T('home_empty'))
            elif got and cid == L.GRID_ID and self.page == 'search' and not self.query:
                self.hero(got[0])
        self.grid_more[cid] = after
        self.grid_of[cid] = after

    def grid_end(self, cid):
        """Two rows before the end the next page is read."""
        after = self.grid_more.get(cid)
        if after and self.index(cid) >= len(self.items[cid]) - 8:
            self.grid_more[cid] = ''
            self.fetch.ask('more', lambda: self.read_grid(cid, after, True))

    def push(self):
        cid = self.focused()
        if cid == 900:                          # opened from the sheet, which is closing: back to where that came from
            cid = self.under
        frame = {'page': self.page, 'focus': cid, 'd': self.d, 'crumb': self.getProperty('crumb'), 'pick': self.getProperty('d_pick')}
        if self.page == 'grid':
            frame.update(items=self.items.get(L.FOUND_ID), place=self.index(L.FOUND_ID), more=self.grid_more.get(L.FOUND_ID))
        self.stack.append(frame)

    def pop(self):
        f = self.stack.pop()
        self.say()
        self.page = f['page']
        if f['page'] == 'detail':
            self.show_title(f['d'])
            self.put(d_pick=f['pick'])
        else:
            self.d = None
            if f['page'] == 'grid':
                self.put(crumb=f['crumb'], g_wait='')
                self.fill(L.FOUND_ID, f['items'], [card(x) for x in f['items']], False)
                self.grid_more[L.FOUND_ID] = self.grid_of[L.FOUND_ID] = f['more']
                self.select(L.FOUND_ID, max(0, f['place']))
            self.put(page=f['page'])

        def there():
            if f['focus'] < 200 and f['page'] != 'detail':
                self.to_tabs()
                return self.look_first()
            if f['focus'] in L.SPOT_BUTTONS:
                self.spot_show()
            self.aim(f['focus'] if f['page'] != 'detail' or f['focus'] < 7200 else 7101)
            self.soon('look', self.look, .1)
        self.soon('return', there, .03)

    def open_grid(self, crumb, path):
        self.push()
        self.page = 'grid'
        self.say()
        self.items[L.FOUND_ID] = []
        self.getControl(L.FOUND_ID).reset()
        self.put(page='grid', crumb=LTR + (LTR + '  ›  ' + LTR).join(['[COLOR B8FFFFFF]%s[/COLOR]' % x for x in crumb[:-1]] + crumb[-1:]), g_wait=1)
        path = data.without(path, 'widget', 'reload')
        self.fetch.ask('grid', lambda: self.read_grid(L.FOUND_ID, path))

    # ---- library

    def load_library(self, fresh=False):
        if fresh and any(self.items.get(L.LIB + r) for r in range(L.LIB_ROWS)):
            return self.hero(self.at(self.last_focus.get('library') or L.LIB) or next(self.items[L.LIB + r][0] for r in range(L.LIB_ROWS) if self.items.get(L.LIB + r)))
        tab, shape = self.ltab, c.prefs()['shape']
        self.say()
        self.put(l_wait=1, h_name='')
        todo = rows.library_rows(tab)[:L.LIB_ROWS]
        for r in range(L.LIB_ROWS):
            self.put(**{'row%d' % (L.LIB + r): ''})
            self.items[L.LIB + r] = []
        left = [len(todo)]

        def read(r, title, path):
            got = []
            try:
                got = data.listing(path, 40)[0]
            except OSError as e:
                c.log('library: %s' % e)
            self.post(lambda: show(r, title, got))

        def show(r, title, got):
            if self.ltab != tab:
                return
            left[0] -= 1
            if got:
                name, sub = title.split('|')
                lone = self.getProperty('l_wait')
                self.put(l_wait='', **{'row%d' % (L.LIB + r): titled(name, '%s · %d%s' % (sub, len(got), '+' if len(got) == 40 else ''))})
                self.fill(L.LIB + r, got, [card(x, shape) for x in got], False)
                if lone and self.page == 'library':
                    self.hero(got[0])
            if not left[0]:
                self.put(l_wait='')
                if self.page == 'library' and not any(self.items.get(L.LIB + n) for n in range(L.LIB_ROWS)):
                    self.put(bg='')
                    self.say(T('lib_empty'), T('lib_empty2'), True)
        for r, (title, path) in enumerate(todo):
            self.work('lib%d' % r, lambda r=r, title=title, path=path: read(r, title, path))

    # ---- the Korean and the Arabic section

    def load_hub(self, name, fresh):
        full = [L.HUB + r for r in range(L.HUB_ROWS) if self.items.get(L.HUB + r)]
        if fresh and self.hub_now == name and full:
            last = self.last_focus.get(name)
            return self.hero(self.at(last if last in full else full[0]))
        self.hub_now = name
        self.last_focus.pop(name, None)
        self.say()
        self.put(k_wait=1, h_name='')
        for r in range(L.HUB_ROWS):
            self.put(**{'row%d' % (L.HUB + r): ''})
            self.items[L.HUB + r] = []
        todo = rows.section(name)[:L.HUB_ROWS]
        left = [len(todo)]
        kept = self.kept or c.read_json('rows.json', {})

        def read(r, w):
            got = []
            try:
                got = data.listing(w['path'], 30)[0]
            except OSError as e:
                c.warn('%s: %s' % (w['name'], e))
            self.post(lambda: show(r, w, got, True))

        def show(r, w, got, last):
            if self.hub_now != name:
                return
            left[0] -= 1 if last else 0
            cid = L.HUB + r
            if got and got != self.items[cid]:
                alone = self.getProperty('k_wait')
                self.put(k_wait='', **{'row%d' % cid: titled(w['name'])})
                self.fill(cid, got, [card(x, c.prefs()['shape']) for x in got])
                if alone and self.page == name:
                    self.hero(got[0])
            if not left[0]:
                self.put(k_wait='')
                if self.page == name and not any(self.items.get(L.HUB + n) for n in range(L.HUB_ROWS)):
                    self.put(bg='')
                    self.say(T('home_empty'), T('hub_empty2'), True)
        for r, w in enumerate(todo):
            if kept.get(w['id']):                   # as it was in Home, until it is read anew
                show(r, w, kept[w['id']], False)
            self.work('hub%d' % r, lambda r=r, w=w: read(r, w))
        if not todo:
            show(0, {'name': '', 'id': ''}, [], False)

    # ---- calendar

    def load_calendar(self):
        self.put(c_wait=1)
        for r in range(L.DAYS):
            self.put(**{'row%d' % (L.CAL + r): ''})
            self.items[L.CAL + r] = []
        self.fetch.ask('calendar', self.read_calendar)

    def read_calendar(self):
        got = data.coming(-7, 30)
        days = collections.OrderedDict()
        for x in sorted(got, key=lambda x: (x['date'], x['air'])):
            days.setdefault(x['date'], []).append(x)
        self.post(lambda: self.show_calendar(list(days.items())))

    def show_calendar(self, days):
        self.put(c_wait='')
        today = c.today()
        past = [d for d in days if d[0] < today]
        days = (past[-max(4, L.DAYS - (len(days) - len(past))):] + [d for d in days if d[0] >= today])[:L.DAYS]
        words = {today: 'today', c.today(-1): 'yesterday', c.today(1): 'tomorrow'}
        self.cal_start = L.CAL
        for r, (date, got) in enumerate(days):
            cid = L.CAL + r
            when = time.strptime(date, '%Y-%m-%d')
            if date < today:
                self.cal_start = min(cid + 1, L.CAL + len(days) - 1)
            self.put(**{'row%d' % cid: str(when.tm_mday), 'wd%d' % cid: T(words[date]) if date in words else xbmc.getLocalizedString(11 + when.tm_wday),
                        'mo%d' % cid: xbmc.getLocalizedString(20 + when.tm_mon), 'now%d' % cid: 1 if date == today else ''})
            cards = []
            for x in got:
                new = '' if x['episode'] != 1 else T('premiere') if x['season'] == 1 else T('new_season')
                sub = x['stacked_titles'] or (x['name'] if x['kind'] == 'episode' else '')
                chip = (x['stacked'] or (code(x) if x['episode'] >= 0 else '')).split(',')[0]
                cards.append(card(x, chip=chip + (' · ' + new if new else ''), sub=' · '.join(s for s in (T('aired') if date < today and not sub else '', x['air'], sub) if s) or ' ', past=1 if date < today else ''))
            self.fill(cid, got, cards, False)
        if not days and self.page == 'calendar':
            self.say(T('cal_empty'), T('cal_empty2'), True)

    # ---- a title's page

    def open_title(self, x):
        self.push()
        want = (x['season'], x['episode']) if x['kind'] == 'episode' else None
        self.show_title(series_of(x) if x['kind'] in ('episode', 'season') else x, want)

    def show_title(self, x, want=None):
        self.page, self.d, self.want, self.lit = 'detail', x, want, None
        self.next = self.season_now = None
        self.place('')
        tv = x['kind'] == 'tvshow'
        for cid in (7200, 7210) + tuple(L.SEC + 10 * i for i in range(len(L.SECTIONS))):
            self.getControl(cid).reset()
            self.items[cid] = []
        self.put(d_tv=tv and 1, d_pick='', sec='', d_trailer='', d_hint='', **{'has_' + s: '' for s in L.SECTIONS})
        self.title_block()
        self.play_label()
        self.put(page='detail')
        self.aim(7101)
        self.soon('accent', lambda: self.tint(data.full(x)), .1)
        self.fetch.ask('details', lambda: self.read_title(x))
        if tv:
            self.work('seasons', lambda: self.read_seasons(x))
        self.work('sections', lambda: self.read_sections(x))

    def title_block(self):
        f = data.full(self.d)
        line = facts(f, full_date=f['kind'] == 'movie')
        self.scores('d', f)
        self.put(d_eye=eyebrow(f), d_logo=f.get('logo'), d_name=f['name'], d_meta=line, d_plot=f['plot'], d_credit=credit(f), d_trailer=1 if f.get('trailer') else self.getProperty('d_trailer'),
                 d_line=f['name'])
        if f['fanart']:
            self.put(bg=f['fanart'])

    def read_title(self, x):
        got = data.details(x)

        def show():
            if self.d is not x:
                return
            if got:
                if not x['name'] or x['kind'] == 'tvshow':
                    self.d.update(name=got['name'])
                self.title_block()
                self.tint(data.full(x))
            elif not x['plot']:
                self.put(d_plot=T('no_details'))
        self.post(show)
        if got and c.prefs()['ratings'] and got.get('scored') != data.ASKED:       # these take longer: they come after the rest
            self.work('scores', lambda: data.details(x, True) and self.post(lambda: self.scores('d', data.full(x)) if self.d is x else None))

    def read_seasons(self, x):
        got = [s for s in data.listing(data.helper('seasons', tmdb_type='tv', tmdb_id=x['tmdb'], nextpage='false'))[0] if s['season'] >= 0]
        got.sort(key=lambda s: s['season'] or 999)
        self.read_next(x)

        def show():
            if self.d is not x or not got:
                return
            want = self.want[0] if self.want else self.next['season'] if self.next else next((s['season'] for s in got if not s['seen']), got[0]['season'])
            n = next((i for i, s in enumerate(got) if s['season'] == want), 0)
            self.fill(7200, got, [li(T('season', s['season']) if s['season'] else T('specials')) for s in got], False)
            self.select(7200, n)
            self.season(got[n]['season'])
        self.post(show)

    def read_next(self, x):
        """The episode that Play goes to: what was started, or Trakt's next one."""
        now = [e for e in self.going.values() if e['kind'] == 'episode' and e['tmdb'] == x['tmdb']]
        if not now:
            try:
                now = [e for e in data.listing(data.helper('trakt_upnext', tmdb_type='tv', tmdb_id=x['tmdb'], reload=int(time.time())), 3)[0] if e['kind'] == 'episode' and e['episode'] > 0]
            except OSError as e:
                c.log('next episode: %s' % e)

        def show():
            if self.d is x and not self.want:       # one that was opened itself is what Play goes to
                self.next = now[0] if now else None
                self.play_label()
        self.post(show)

    def season(self, n):
        x = self.d
        self.season_now = n

        def job():
            got = [e for e in data.listing(data.helper('episodes', tmdb_type='tv', tmdb_id=x['tmdb'], season=n, nextpage='false'))[0] if e['episode'] >= 0]

            def show():
                if self.d is not x or self.season_now != n:
                    return
                for i, e in enumerate(got):
                    e.update(season=e['season'] if e['season'] >= 0 else n, tmdb=x['tmdb'], show=x['name'])
                    go = self.going.get(data.same(e))
                    if go:
                        e.update(at=go['at'], total=go['total'])
                self.fill(7210, got, [card(e, inside=True) for e in got], False)
                goal = self.want if self.want and self.want[0] == n else (self.next['season'], self.next['episode']) if self.next else None
                i = next((i for i, e in enumerate(got) if goal and (e['season'], e['episode']) == tuple(goal)), None)
                if i is None:
                    i = next((i for i, e in enumerate(got) if not e['seen']), 0)
                if i:
                    self.select(7210, i)
                if got and (self.want and self.want == (got[i]['season'], got[i]['episode']) or not self.next and n > 0):
                    self.next = got[i]
                    self.play_label()
                if self.focused() == 7210:
                    self.soon('look', self.look, .05)
            self.post(show)
        self.fetch.ask('season', job)

    def read_sections(self, x):
        kind = 'movie' if x['kind'] == 'movie' else 'tv'
        for i, (name, info) in enumerate((('cast', 'cast'), ('related', 'recommendations'), ('trailers', 'videos'), ('set', 'collection'))):
            if self.d is not x:
                return
            if name == 'set' and kind != 'movie':
                continue
            try:
                if name == 'set' and not (data.details(x) or {}).get('set', 1):       # it belongs to none
                    continue
                got = data.listing(data.helper(info, tmdb_type=kind, tmdb_id=x['tmdb'], nextpage='false'), 30)[0]
            except OSError as e:
                c.log('%s: %s' % (name, e))
                continue
            self.post(lambda i=i, name=name, got=got: self.show_section(x, i, name, got))

    def show_section(self, x, i, name, got):
        if self.d is not x or not got:
            return
        cid = L.SEC + 10 * i
        cards = []
        for g in got:
            if name == 'cast':
                out = li(g['name'], sub=g['role'])
                if g['poster']:
                    out.setArt({'thumb': data.picture(g['poster'], 'w185')})
                cards.append(out)
            else:
                cards.append(card(dict(g, kind='video') if name == 'trailers' else g))
        self.fill(cid, got, cards, False)
        self.put(**{'has_' + name: 1})
        if name == 'trailers':
            self.put(d_trailer=1)
        if not self.getProperty('sec'):
            self.put(sec=name)

    def section_list(self):
        sec = self.getProperty('sec')
        return L.SEC + 10 * L.SECTIONS.index(sec) if sec else 7101

    def place(self, dz):
        if dz != self.dz or not dz:
            self.dz = dz
            self.put(dz=dz)
            if not dz and self.d:
                f = data.full(self.d)
                self.put(bg=f['fanart'] or self.getProperty('bg'))

    def look_detail(self, cid):
        """On a season, an episode, or something in the sections."""
        if not self.d:
            return
        name = self.d['name']
        x = self.at(cid)
        if x and cid not in (L.SEC + 10, L.SEC + 30):
            self.enter('b', (cid, x['name'], x['season'], x['episode']))
        if cid == 7200 and x:
            if x['season'] != self.season_now:
                self.season(x['season'])
            self.scores('b', None)
            self.put(d_line=name, b_eye=T('season', x['season']).upper() if x['season'] else T('specials'), b_logo='', b_name=name, b_meta=str(x['year'] or ''), b_left='', b_plot=x['plot'], b_credit='')
            return
        if cid == 7210 and x:
            part = x['at'] / x['total'] if x['at'] and x['total'] else 0
            self.put(d_line=LTR + '%s [COLOR B8FFFFFF]· %s[/COLOR]' % (side(name) + LTR, T('season', x['season']) if x['season'] else T('specials')), b_eye=T('episode', x['episode']).upper(), b_logo='', b_name=x['name'],
                     b_meta=LTR + DOT.join(side(p) if '[COLOR' not in p else p for p in (c.length(x['length']) if x['length'] else '', c.day(x['date'])) if p), b_left=c.left(x['total'] - x['at']) if part else '', b_plot=x['plot'], b_credit='')
            self.scores('b', x)
            if part:
                self.set_bar(L.BARS['b'][0], part)
            return
        if cid in (L.SEC + 10, L.SEC + 30) and x:
            self.hero(x, 'b')
            self.put(b_logo='', bg=data.full(self.d)['fanart'])
            return
        if cid in (L.SEC, L.SEC + 20) and x:
            person = cid == L.SEC
            self.scores('b', None)
            return self.put(b_eye=T('cast' if person else 'trailers').upper(), b_logo='', b_name=x['name'], b_meta=x['role'] if person else '', b_left='', b_plot='' if person else x['plot'], b_credit='')
        f = data.full(self.d)
        self.scores('b', f)
        self.put(b_eye=eyebrow(f), b_logo='', b_name=name, b_meta=facts(f), b_left='', b_plot='', b_credit=credit(f))

    def play_label(self):
        d = self.d
        x = self.next if d['kind'] == 'tvshow' else self.going.get(data.same(d)) or d
        if not x:
            return self.put(d_play=PLAY + T('play'))
        part = x['at'] and x['total']
        if d['kind'] == 'tvshow':
            text = T('resume_ep' if part else 'play_ep', x['season'], x['episode'])
        else:
            text = T('resume' if part else 'play')
        self.put(d_play=PLAY + text + (LTR + '   [COLOR 8C000000]%s[/COLOR]' % side(T('of', c.clock(x['at']), c.clock(x['total']))) if part else ''))

    def play_title(self, ask=False):
        d = self.d
        if d['kind'] == 'movie':
            return self.play(dict(d, at=1) if data.same(d) in self.going else d, ask)
        if self.next:
            return self.play(self.next, ask)
        self.play(dict(d, kind='episode', season=1, episode=1, show=d['name'], name=''), ask)

    def about(self):
        f = data.full(self.d)
        cast = self.items.get(L.SEC) or []
        made = (('f_release', c.day(f['date']) if f['kind'] == 'movie' or f.get('date') else str(f['year'] or '')), ('f_mpaa', f.get('mpaa')), ('f_status', f.get('status')), ('f_runtime', c.length(f['length']) if f.get('length') else ''),
                ('f_genre', joined(f.get('genres') or [])), ('f_scores', '   '.join('[COLOR %s]%s[/COLOR] %s' % (colour, name, text) for _k, _pic, name, colour, text in data.ratings(f, data.scores_order(f['kind'] == 'movie')))),
                ('f_director', joined((f.get('directors') or [])[:4])), ('f_writer', joined((f.get('writers') or [])[:4])), ('f_cast', joined([x['name'] for x in cast[:6]])),
                ('f_studio', joined((f.get('studios') or [])[:4])), ('f_country', joined((f.get('countries') or [])[:4])))
        box = self.getControl(7600)
        box.reset()
        box.addItems([li(T(k), v=v) for k, v in made if v])
        other = f.get('original')
        self.put(a_eye='%s · %s' % (T('about').upper(), eyebrow(f)), a_orig=T('original', other) if other and other != f['name'] else '', about=1)
        self.soon('about', lambda: self.aim(7600), .05)

    # ---- playing

    def play(self, x, ask=False):
        """Through the build: AB Tools' Search All, or TMDb Helper with the player you set there."""
        if x['path'] and not x['path'].startswith('plugin://') and not x['dir'] and not ask:
            return self.run('PlayMedia("%s"%s)' % (x['path'].replace('"', '\\"'), ',resume' if x['at'] else ''))
        episode = x['kind'] == 'episode'
        if data.wants(x) and not data.key(x) and (not x['path'] or x['path'].startswith('plugin://%s/' % data.HELPER)):
            return self.find_first(x, lambda y: self.play(y, ask))
        if not data.key(x) or x['kind'] not in ('movie', 'episode'):
            if x['path'] and not x['dir'] and 'tmdb_id=None' not in x['path']:
                return self.run('PlayMedia("%s")' % x['path'])
            return c.notify(T('unplayable'))
        how = 'ask' if ask else c.prefs()['player']
        d = data.known(x) or {}
        if how == 'search' and c.has(TOOLS):
            q = {'mode': 'ab_search', 'media_type': 'episode' if episode else 'movie', 'tmdb_id': x['tmdb'], 'imdb': d.get('imdb') or ('' if episode else x['imdb']),
                 'year': d.get('year') or x['year'] or '', 'premiered': x['date'], 'title': x['name']}
            if episode:
                q.update(season=x['season'], episode=x['episode'], showname=x['show'] or d.get('name') or '')
            return self.run('RunPlugin("plugin://%s/?%s")' % (TOOLS, urlencode({k: v for k, v in q.items() if v not in ('', None)})))
        args = ['play=%s' % ('tv' if episode else 'movie'), 'tmdb_id=%s' % x['tmdb']] + (['season=%d' % x['season'], 'episode=%d' % x['episode']] if episode else []) + (['ignore_default=true'] if how == 'ask' else [])
        self.run('RunScript(%s,%s)' % (data.HELPER, ','.join(args)))

    def play_trailer(self, x):
        f = data.full(x)
        first = (self.items.get(L.SEC + 20) or [None])[0] if self.page == 'detail' else None
        link = first['path'] if first else f.get('trailer')
        if not link:
            return c.notify(T('no_trailer'))
        self.run('PlayMedia("%s")' % link)

    def sync(self, x):
        k = x['kind']
        args = ['sync_options', 'tmdb_type=%s' % ('movie' if k == 'movie' else 'tv'), 'tmdb_id=%s' % x['tmdb']]
        if k in ('episode', 'season'):
            args.append('season=%d' % x['season'])
        if k == 'episode':
            args.append('episode=%d' % x['episode'])
        self.run('RunScript(%s,%s)' % (data.HELPER, ','.join(args)))

    # ---- the panel with choices

    def panel(self, eye, title, choices, done):
        """choices: (label, icon, value, chosen)"""
        self.choices, self.done, self.under = choices, done, self.focused()
        self.trailer(None)
        box = self.getControl(900)
        box.reset()
        box.addItems([li(label, icon=ICON % icon, tone=icon if re.fullmatch('FF[0-9A-F]{6}', icon) else '', on=1 if sel else '') for label, icon, _v, sel in choices])
        self.put(p_eye=eye.upper(), panel=title)
        self.soon('panel', lambda: self.aim(900), .05)

    def close_panel(self):
        self.put(panel='')
        self.aim(self.under)

    def chosen(self):
        v = self.choices[self.getControl(900).getSelectedPosition()][2]
        self.close_panel()
        self.done(v)

    def options(self, cid, info=False):
        """Menu key, or OK held down, on a card."""
        if cid == 8100:
            return self.move_row()
        if self.page == 'weather':
            return
        x = self.d if 7100 <= cid < 7200 else self.spots[self.spot_at] if cid in L.SPOT_BUTTONS and self.spots else self.at(cid)
        if not x or x['kind'] in ('folder', 'video', 'person', 'season'):
            return
        if info and self.page != 'detail':
            return self.open(x)
        choices = []
        if x['kind'] in ('movie', 'episode'):
            choices += [(T('play_now'), 'play_arrow', 'play', False), (T('choose_player'), 'tune', 'ask', False)]
        if data.key(x) and not (self.page == 'detail' and cid < 7300):
            choices.append((T('open'), 'info', 'open', False))
        if data.key(x):
            choices.append((T('sync'), 'playlist_add', 'sync', False))
        if x['kind'] in ('movie', 'tvshow') and data.full(x).get('trailer'):
            choices.append((T('trailer'), 'movie', 'trailer', False))
        if cid == L.HOME and self.getProperty('cw'):
            choices.append((T('cw_off'), 'close', 'cw_off', False))

        def done(v):
            {'cw_off': lambda: self.drop(x), 'play': lambda: self.play(x), 'ask': lambda: self.play(x, True), 'open': lambda: self.open_title(x), 'sync': lambda: self.sync(x), 'trailer': lambda: self.play_trailer(x)}[v]()
        if choices:
            self.panel(x['show'] if x['kind'] == 'episode' and x['show'] else eyebrow(x), x['name'], choices, done)

    def drop(self, x):
        """Takes a title out of Continue Watching. It comes back once it is watched on."""
        n = next((i for i, y in enumerate(self.items.get(L.HOME) or []) if data.same(y) == data.same(x)), 0)
        data.remove(x)
        self.got_going([y for y in self.going.values() if data.same(y) != data.same(x)])
        if self.home and self.home[0]['id'] == 'cw' and self.items.get(L.HOME):
            self.select(L.HOME, min(n, len(self.items[L.HOME]) - 1))        # the next title takes its place

    # ---- settings

    SECTIONS = (('rows', 'dashboard'), ('look', 'palette'), ('play', 'play_arrow'), ('tabs', 'widgets'), ('system', 'extension'), ('about', 'info'))
    SYSTEM = {'y_video': 'ActivateWindow(Videos,addons://sources/video/,return)', 'y_programs': 'ActivateWindow(Programs,addons://sources/executable/,return)',
              'y_manage': 'ActivateWindow(AddonBrowser)', 'y_skin': 'ActivateWindow(SkinSettings)', 'y_kodi': 'ActivateWindow(Settings)',
              'y_tools': 'ActivateWindow(Programs,plugin://%s/,return)' % TOOLS, 'y_power': 'ActivateWindow(ShutdownMenu)'}

    def load_settings(self):
        self.sec_now = ''
        box = self.getControl(8000)
        at = max(0, box.getSelectedPosition())
        box.reset()
        box.addItems([li(T('s_' + name), icon=ICON % icon, on=1 if i == at else '') for i, (name, icon) in enumerate(self.SECTIONS)])
        box.selectItem(at)
        self.settings_rows(at)

    def settings_rows(self, at=None, keep=False):
        box = self.getControl(8000)
        at = box.getSelectedPosition() if at is None else at
        name = self.SECTIONS[at][0]
        if name == self.sec_now and not keep:
            return
        self.sec_now = name
        for i in range(len(self.SECTIONS)):
            box.getListItem(i).setProperty('on', '1' if i == at else '')
        p, out = c.prefs(), []

        def switch(key, label, sub, value=None):
            out.append((key, li(label, sub=sub, switch='on' if (p[key] if value is None else value) else 'off')))

        def value(key, label, sub, text, go=True):
            out.append((key, li(label, sub=sub, value=text, go=1 if go else '')))
        if name == 'rows':
            for r in rows.every():
                why = self.found.get(r['id'])
                out.append((r, li(r['name'], sub=(r['hub'] or T('home')) + (' · ' + T('r_' + why) if why and not r['off'] else ''), switch='off' if r['off'] else 'on')))
            value('refresh', T('refresh'), T('refresh2'), '')
            value('reset', T('reset_rows'), T('reset_rows2'), '')
        elif name == 'look':
            value('shape', T('shape'), T('shape2'), T(p['shape']))
            value('size', T('size'), T('size2'), T('z_' + p['size']))
            value('colour', T('colour'), T('colour2'), T('c_' + p['colour']))
            switch('motion', T('motion'), T('motion2'))
            switch('ratings', T('ratings'), T('ratings2'))
            switch('weather', T('weather'), T('weather2'))
            switch('spot', T('spot'), T('spot2'))
            switch('new', T('new_set'), T('new_set2'))
            if c.arabic():
                switch('rtl', T('rtl'), T('rtl2'))
        elif name == 'play':
            switch('trailers', T('auto'), T('auto2'))
            value('player', T('player'), T('player2'), T({'search': 'p_search', 'tmdbh': 'p_tmdbh', 'ask': 'p_ask'}[p['player']]))
            gone = len(c.read_json('removed.json', {}))
            if gone:
                value('cw_back', T('cw_back'), T('cw_back2', gone), '')
        elif name == 'tabs':
            switch('live', T('live'), T('live2') if c.has(LIVE) else 'AB Live: ' + T('a_missing'))
            switch('youtube', T('youtube'), T('youtube2') if c.has(TUBE) else 'YouTube: ' + T('a_missing'))
            switch('calendar', T('calendar'), T('calendar2'))
            for k in L.HUB_TABS:
                if rows.section(k):
                    switch(k, T(k), T(k + '2'))
            switch('af3', T('af3'), T('af32'), af3_hub.active())
            value('wait', T('wait'), T('wait2'), T('secs', p['wait']))
            if af3_hub.is_home():
                switch('start', T('start'), T('start2'))
        elif name == 'system':
            for k in self.SYSTEM:
                if k != 'y_tools' or c.has(TOOLS):
                    value(k, 'AB Tools' if k == 'y_tools' else T(k), '', '')
        else:
            value('', T('a_version'), '', '%s  %s' % (c.NAME, c.version()), False)
            for addon, label in ((data.HELPER, 'TMDb Helper'), (TOOLS, 'AB Tools'), (LIVE, 'AB Live'), (TUBE, 'YouTube')):
                value('', label, '', (xbmc.getInfoLabel('System.AddonVersion(%s)' % addon) or '✓') if c.has(addon) else T('a_missing'), False)
        box = self.getControl(8100)
        pos = box.getSelectedPosition() if keep else 0
        box.reset()
        box.addItems([x for _k, x in out])
        self.setting_keys = [k for k, _x in out]
        if 0 < pos < len(out):
            box.selectItem(pos)
        self.put(s_title=T('s_' + name), s_sub=T('s_%s2' % name))

    def setting(self):
        k, p = self.setting_keys[self.getControl(8100).getSelectedPosition()], c.prefs()
        if isinstance(k, dict):                 # one of Home's rows
            hidden = [x for x in p['hidden'] if x != k['id']]
            c.save_pref('hidden', hidden if k['off'] else hidden + [k['id']])
            self.shown.pop('home', None)
        elif k in ('new', 'motion', 'trailers', 'start', 'ratings', 'live', 'youtube', 'calendar', 'weather') + L.HUB_TABS:
            c.save_pref(k, not p[k])
            if k == 'motion':
                self.put(motion='' if p[k] else 1, h_in='', b_in='')
            if k == 'new':
                self.fetch.ask('fresh', self.read_fresh) if not p[k] else self.mark_fresh()
            if k == 'weather':
                self.put(weather='' if p[k] else 1)
            if k in ('live', 'youtube', 'calendar') + L.HUB_TABS:
                self.put(**{'t_' + k: 1 if not p[k] and (k not in OUT or c.has(OUT[k])) else ''})
        elif k == 'af3':
            af3_hub.remove() if af3_hub.active() else af3_hub.install()
        elif k in self.SYSTEM:
            return self.run(self.SYSTEM[k])
        elif k == 'spot':
            c.save_pref('spot', not p['spot'])
            self.shown.pop('home', None)
        elif k in ('shape', 'rtl', 'size'):
            c.save_pref(k, not p[k] if k == 'rtl' else {'wide': 'poster', 'poster': 'wide', 'normal': 'large', 'large': 'normal'}[p[k]])
            self.tab, self.again = 'settings', True
            return self.quit()
        elif k == 'colour':
            return self.choose('colour', T('colour'), [(T('c_title'), 'movie', 'title')] + [(T('c_' + n), v, n) for n, v in palette.READY], lambda v: (self.shown.clear(), self.put(accent=palette.choose(v))))
        elif k == 'player':
            return self.choose('player', T('player'), [(T('p_search'), 'search', 'search'), (T('p_tmdbh'), 'play_arrow', 'tmdbh'), (T('p_ask'), 'tune', 'ask')])
        elif k == 'wait':
            return self.choose('wait', T('wait'), [(T('secs', n), 'schedule', n) for n in (0, 1, 2, 3, 5)])
        elif k in ('refresh', 'reset', 'cw_back'):
            if k == 'cw_back':
                c.write_json('removed.json', {})
            if k == 'reset':
                c.save_pref('hidden', [])
                c.save_pref('order', [])
            self.shown = {}
            self.go('home', False)
            return self.to_tabs()
        else:
            return
        self.settings_rows(keep=True)
        self.aim(8100)

    def choose(self, key, title, choices, then=None):
        now = c.prefs()[key]

        def done(v):
            c.save_pref(key, v)
            if then:
                then(v)
            self.settings_rows(keep=True)
            self.aim(8100)
        self.panel(T('settings'), title, [(a, b, v, v == now) for a, b, v in choices], done)

    def move_row(self):
        n = self.getControl(8100).getSelectedPosition()
        k = self.setting_keys[n] if 0 <= n < len(self.setting_keys) else None
        if not isinstance(k, dict):
            return
        order = [r['id'] for r in self.setting_keys if isinstance(r, dict)]

        def done(v):
            to = {'up': max(0, n - 1), 'down': min(len(order) - 1, n + 1), 'first': 0}[v]
            order.insert(to, order.pop(n))
            c.save_pref('order', order)
            self.shown.pop('home', None)
            self.settings_rows(keep=True)
            self.getControl(8100).selectItem(to)
            self.aim(8100)
        self.panel(T('s_rows'), k['name'], [(T('up'), 'arrow_upward', 'up', False), (T('down'), 'arrow_downward', 'down', False), (T('first'), 'swap_vert', 'first', False)], done)


def number():
    """The id of the window just made: Kodi gives a window of an add-on the first free one, so ours is the last in
    use before a gap, and it carries our mark."""
    for n in range(13000, 13100):
        try:
            if xbmcgui.Window(n).getProperty('abcinema'):
                return n
        except Exception:                       # RuntimeError or ValueError, by Kodi's version: not in use
            pass
    return 0


def run(tab='home', tmdb_type=None, tmdb_id=None):
    home = c.home()
    if home.getProperty(c.OPEN):                # it is open: to the front with it, when something lies on top
        mine = home.getProperty(c.WINDOW)
        if mine.isdigit() and int(mine) != xbmcgui.getCurrentWindowId():
            c.log('already open underneath: to the front')
            xbmc.executebuiltin('ActivateWindow(%s)' % mine)
        return
    home.setProperty(c.OPEN, 'app')
    try:
        title = None
        if tmdb_id and re.fullmatch(r'\d+', tmdb_id):
            title = data.item({'type': 'movie' if tmdb_type == 'movie' else 'tvshow', 'label': '', 'file': data.helper('details', tmdb_type=tmdb_type, tmdb_id=tmdb_id)})
        intro = True
        while tab:
            L.room(rows.every())
            L.CROWD = not c.arabic() and any(c.prefs()[k] and rows.section(k) for k in L.HUB_TABS)
            w = App('abcinema-main.xml', L.ready(), 'Default', '1080i').setup(tab if tab in L.TABS and tab not in OUT else 'home', title)
            # not asked for in onInit: another window can have come on top by then, and its id would be taken for ours
            w.setProperty('abcinema', '1')
            w.number = number()
            if w.number:
                home.setProperty(c.WINDOW, str(w.number))
            w.intro, intro = intro, False
            w.doModal()
            w.leaving = True
            home.clearProperty(c.WINDOW)
            w.clear_up()
            tab, title = (w.tab if not w.page or w.tab == 'settings' else w.page if w.page in L.TABS else 'home') if w.again else '', None
            del w
            gc.collect()
        data.store()
    finally:
        home.clearProperty(c.WINDOW)
        home.clearProperty(c.OPEN)
    offer_tab()


def offer_tab():
    """On the way out, once: a tab in Arctic Fuse 3."""
    if xbmc.getSkinDir() != af3_hub.SKIN or c.read_json('prefs.json', {}).get('asked') or af3_hub.active():
        return
    c.save_pref('asked', 1)
    if xbmcgui.Dialog().yesno(c.NAME, T('af3_ask')):
        af3_hub.install()
