# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The smaller screens: the side menu, a game's page, a title's page."""
import threading
import time

import xbmc
import xbmcgui

from resources.lib import common as c, layout, library, match, play, sports, store, xtream

LEFT, RIGHT, UP, DOWN, SELECT, INFO, STOP, MENU = 1, 2, 3, 4, 7, 11, 13, 117
BACK = (9, 10, 92, 110)
ICON = library.ICON


def li(label, label2='', icon='', **props):
    out = xbmcgui.ListItem(label, label2, offscreen=True)
    if icon:
        out.setArt({'icon': icon})
    if props:
        out.setProperties({k: str(v) for k, v in props.items() if v not in (None, '')})
    return out


def focused(window):
    """The control with the highlight, 0 when nothing has it: Kodi raises an error then, and a key that ends in
    an error does nothing at all."""
    try:
        return window.getFocusId()
    except RuntimeError:
        return 0


class Menu(xbmcgui.WindowXMLDialog):
    """A panel on the right. pick() gives back what stands behind the row that was chosen, or None."""

    def onInit(self):
        self.setProperty('title', self.title)
        self.setProperty('sub', self.sub)
        self.setProperty('plot', self.plot)
        self.at = 51 if self.plot else 50
        box = self.getControl(self.at)
        box.addItems([li(label, sub, icon if not pic else '', logo=pic) for label, sub, icon, pic, _v in self.rows])
        if self.start:
            box.selectItem(self.start)
        for _ in range(20):                     # the list shows a frame after its text is set, and takes no highlight before
            xbmc.sleep(40)
            self.setFocusId(self.at)
            if focused(self) == self.at:
                break

    def onClick(self, cid):
        if cid == self.at:
            self.value = self.rows[self.getControl(cid).getSelectedPosition()][4]
            self.close()

    def onAction(self, action):
        if action.getId() in BACK + (MENU, LEFT):
            self.close()
        elif focused(self) != self.at:
            self.setFocusId(self.at)


def pick(title, rows, sub='', plot='', start=0):
    """rows: [(label, value, icon name, second line, picture)], the last three optional."""
    full = []
    for r in rows:
        r = tuple(r) + ('',) * (5 - len(r))
        full.append((r[0], r[3], ICON % r[2] if r[2] else '', r[4], r[1]))
    if not full:
        return None
    w = Menu('ablive-menu.xml', layout.ready(), 'Default', '1080i')
    w.title, w.sub, w.plot, w.rows, w.start, w.value = title, sub, plot, full, start, None
    w.doModal()
    value = w.value
    del w
    return value


def ask(title, text=''):
    return xbmcgui.Dialog().input(title, text)


# ---- a game -----------------------------------------------------------------

def paint(color):
    """A team colour that white text and a crest can stand on."""
    try:
        rgb = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
    except (ValueError, TypeError):
        rgb = [58, 64, 78]
    light = max(rgb)
    k = .82 if light > 215 and sum(rgb) > 560 else 1
    if sum(rgb) < 90:                           # black: a dark slate, so that the card still shows
        rgb = [v + 34 for v in rgb]
    return 'FF%02X%02X%02X' % tuple(int(v * k * .86) for v in rgb)


def when(g, short=False):
    if g['state'] == 'off':
        return c.T(30129)
    if g['state'] == 'post':
        return c.T(30128)
    return c.clock(g['start']) if short else '%s  %s' % (c.day(g['start']), c.clock(g['start']))


def score(g, sep=' - '):
    if not g.get('home') or g['home']['score'] == '' or c.flag('hide_scores'):
        return ''
    return '\u200e%s%s%s' % (g['home']['score'], sep, g['away']['score'])


class Game(xbmcgui.WindowXMLDialog):
    def onInit(self):
        g = self.g
        self.played = None
        self.pages = []
        self.more = {}
        for k, v in game_props(g).items():
            self.setProperty(k, v)
        self.setProperty('venue', g.get('venue') or '')
        self.setProperty('page', 'channels')
        self.getControl(60).addItems([li(c.T(30401), on=1)])
        self.found = []
        self.setProperty('moments', c.T(30192))
        threading.Thread(target=self.load, daemon=True).start()

    def load(self):
        self.channels()
        try:
            self.more = match.fetch(self.g)
        except Exception as e:
            c.warn('game page: %r' % e)
            self.more = {}
        m = self.more
        if self.gone:
            return
        letters = {'W': 'ف', 'D': 'ت', 'L': 'خ'} if c.arabic() else {}
        colors = {'W': 'FF34C77B', 'D': 'FF9AA0AA', 'L': 'FFFF5A5F'}
        for side, name in (('home', 'hform'), ('away', 'aform')):
            self.setProperty(name, '  '.join('[COLOR %s]%s[/COLOR]' % (colors[x], letters.get(x, x)) for x in (m.get('form') or {}).get(side, [])))
        hide = c.flag('hide_scores')
        events = [] if hide else m.get('events') or []
        art = {'goal': 'sports', 'yellow': 'card_y', 'red': 'card_r', 'sub': 'refresh', 'break': 'timer'}
        self.getControl(72).addItems([li(e['text'], t=e['t'], ic=ICON % art[e['kind']]) for e in events if e['kind'] != 'sub'] or
                                     [li(text, t=day[2:].replace('-', '/')) for day, text in m.get('meetings') or []])
        self.setProperty('moments', '' if events or m.get('meetings') else c.T(30436))
        pages = []
        if m.get('stats') and not hide:
            pages.append((c.T(30437), self.stats))
        if m.get('lineups'):
            pages.append((c.T(30438), self.lineups))
        if m.get('table') and not hide:
            pages.append((c.T(30439), self.table))
        if m.get('meetings') and events:
            pages.append((c.T(30441), self.meetings))
        self.pages = [None] + [p[1] for p in pages]
        if pages:
            self.getControl(60).addItems([li(p[0]) for p in pages])

    def channels(self):
        names = {s['id']: s['name'] for s in store.sources()}
        tag = lambda s: 30433 if s >= 200 else 30434 if s >= 85 else 30435
        found = sports.channels(self.g)
        if self.gone:
            return
        rows = [li(c.show_name(ch['name']), why if why != ch['name'] else names.get(ch['src'], ''), ch['logo'], channel=1, tag=c.T(tag(s))) for s, ch, why in found]
        rows.append(li(c.T(30200), c.T(30201), ICON % 'search'))
        self.found = found
        self.getControl(70).addItems(rows)
        for _ in range(30):                     # a list takes the highlight only once its rows have arrived
            if self.gone or focused(self) not in (0, 59):
                break
            self.setFocusId(70)
            xbmc.sleep(60)

    def stats(self):
        out = [li('', mid=label, l=h, r=a) for label, h, a in self.more['stats']]
        chance = self.more.get('chance')
        if chance:
            out.insert(0, li('', mid=c.T(30442), l='%d%%' % chance[0], r='%d%%' % chance[2]))
        return out

    def lineups(self):
        a, b = (self.more['lineups'] + [{'men': [], 'formation': '', 'name': ''}])[:2]
        out = [li('', mid=c.T(30443), l=a['formation'] or '-', r=b['formation'] or '-')]
        for n in range(max(len(a['men']), len(b['men']))):
            out.append(li('', mid=' ', l=a['men'][n] if n < len(a['men']) else '', r=b['men'][n] if n < len(b['men']) else ''))
        return out

    def table(self):
        return [li(r['name'], r['line'], pos=r['pos'], mine=1 if r['mine'] else '') for r in self.more['table']]

    def meetings(self):
        return [li(text, day) for day, text in self.more['meetings']]

    def show(self, n):
        if n >= max(1, len(self.pages)):
            return
        chips = self.getControl(60)
        for i in range(chips.size()):
            chips.getListItem(i).setProperty('on', '1' if i == n else '')
        if n == 0:
            self.setProperty('page', 'channels')
            chips.controlDown(self.getControl(70))
        else:
            self.setProperty('page', 'facts')
            box = self.getControl(71)
            box.reset()
            box.addItems(self.pages[n]())
            chips.controlDown(box)

    def onClick(self, cid):
        if cid == 60:
            self.show(self.getControl(60).getSelectedPosition())
        elif cid == 70:
            n = self.getControl(70).getSelectedPosition()
            if n < len(self.found):
                self.played = self.found[n][1]['key']
                return self.leave()
            key = choose_channel(self.g)
            if key:
                self.played = key
                self.leave()

    def leave(self):
        self.gone = True
        self.close()

    def onAction(self, action):
        a = action.getId()
        if a in BACK:
            self.leave()
        elif a in (LEFT, RIGHT, UP, DOWN, SELECT) and not focused(self):
            self.setFocusId(70)
        elif a in (MENU, INFO):
            game_menu(self.g)
        elif a in (LEFT, RIGHT) and focused(self) == 60:
            self.show(self.getControl(60).getSelectedPosition())


def game_props(g):
    two = bool(g.get('home'))
    p = {'league': sports.league_name(g['league']), 'title': sports.title(g), 'home': '', 'away': '', 'hlogo': '', 'alogo': '', 'c1': 'FF27304A', 'c2': 'FF151A28',
         'big': '', 'status': '', 'live': ''}
    if two:
        h, a = g['home'], g['away']
        p.update(home=sports.team_name(h), away=sports.team_name(a), hlogo=h['logo'], alogo=a['logo'], c1=paint(h['color']), c2=paint(a['color']))
        p['big'] = score(g) or (c.clock(g['start']) if g['state'] == 'pre' else 'vs')
    else:
        p['big'] = ''
    if g['state'] == 'live':
        p['live'] = '1'
        p['status'] = '• %s  %s' % (c.T(30127), '' if c.flag('hide_scores') else g['status'])
    elif g['state'] == 'pre':
        left = g['start'] - time.time()
        soon = c.T(30444) % (int(left) // 3600, int(left) % 3600 // 60) if 0 < left < 86400 else ''
        p['status'] = '%s  %s' % (c.day(g['start']) if two else when(g), soon)
    else:
        p['status'] = '%s  %s' % (when(g), c.day(g['start']))
    return p


def choose_channel(g):
    """The right channel is not listed: find it by name, and keep it for this game (or its league)."""
    n = c.norm(ask(c.T(30104))).strip()
    from resources.lib.views import visible
    some = [ch for ch in visible() if n and n in c.norm(ch['name'])][:80]
    key = pick(sports.title(g), [(ch['name'], ch['key'], '', library.group_name(ch['grp']), ch['logo']) for ch in some]) if some else None
    if not key:
        return None
    data = store.user()
    data['picks'][g['id']] = key
    if xbmcgui.Dialog().yesno('AB Live', c.T(30202) % sports.league_name(g['league'])):
        data['picks'][g['league']] = key
    store.save_user(data)
    return key


def game_menu(g):
    mine = set(store.user()['teams'])
    rows = [(c.T(30138 if g[s]['id'] in mine else 30137) % sports.team_name(g[s]), ('team', g[s]['id']), 'star', '', g[s]['logo']) for s in ('home', 'away') if g.get(s)]
    if g['state'] == 'pre':
        rows.append((c.T(30139), ('remind', ''), 'bell'))
    rows.append((c.T(30108), ('leagues', ''), 'trophy'))
    got = pick(sports.title(g), rows, sports.league_name(g['league']))
    if not got:
        return False
    from resources.lib import actions
    if got[0] == 'team':
        store.toggle('teams', got[1])
        c.touch('Sports')
    elif got[0] == 'remind':
        actions.remind(g['start'], sports.title(g), '', g['id'])
    else:
        actions.pick_leagues()
    return True


def game(g):
    """The page of a game. Gives back the key of the channel to play, or None."""
    w = Game('ablive-game.xml', layout.ready(), 'Default', '1080i')
    w.g, w.gone, w.played = g, False, None
    w.doModal()
    key = w.played
    del w
    return key


# ---- a film or a series -----------------------------------------------------

class Title(xbmcgui.WindowXMLDialog):
    def onInit(self):
        v = self.v
        self.eps = []
        self.season = None
        self.setProperty('name', v['name'])
        self.setProperty('poster', v['icon'] or '')
        self.setProperty('plot', v['plot'] or '')
        self.setProperty('meta', meta(v))
        self.setProperty('movie', '1' if v['kind'] == 'movie' else '')
        self.star()
        self.setFocusId(80 if v['kind'] == 'movie' else 81)
        if v['kind'] != 'movie':
            self.setProperty('note', c.T(30425))
        threading.Thread(target=self.load, daemon=True).start()

    def star(self):
        self.setProperty('fav', '1' if ident(self.v) in store.user().get('titles', []) else '')

    def load(self):
        src = store.source(self.v['src'])
        try:
            if self.v['kind'] == 'movie':
                if src and src['type'] == 'xtream':
                    self.details((xtream.Client(src).movie(self.v['id']) or {}).get('info'))
                return
            info = xtream.Client(src).series(self.v['id'])
            self.details(info.get('info'))
            self.eps = play.episodes(src, self.v['id'], info)
        except Exception as e:
            c.warn('title %s: %r' % (self.v['id'], e))
        if self.gone or self.v['kind'] == 'movie':
            return
        self.setProperty('note', '' if self.eps else c.T(30445))
        self.seasons = sorted({e['season'] for e in self.eps})
        if self.seasons:
            self.getControl(60).addItems([li('%s %d' % (c.T(30126), n)) for n in self.seasons])
            self.show(0)
            self.setFocusId(90)

    def details(self, info):
        if not isinstance(info, dict) or self.gone:
            return
        plot = info.get('plot') or info.get('description')
        if plot and len(str(plot)) > len(self.v['plot'] or ''):
            self.setProperty('plot', str(plot))
        back = info.get('backdrop_path')
        back = back[0] if isinstance(back, list) and back else back
        if isinstance(back, str) and back.startswith('http'):
            self.setProperty('fanart', back)
        more = [str(info.get(k)) for k in ('genre', 'duration') if info.get(k)]
        if more:
            self.setProperty('meta', '   •   '.join([x for x in [meta(self.v)] if x] + more))

    def show(self, n):
        if n == self.season or n < 0:
            return
        self.season = n
        chips = self.getControl(60)
        for i in range(chips.size()):
            chips.getListItem(i).setProperty('on', '1' if i == n else '')
        self.here = [e for e in self.eps if e['season'] == self.seasons[n]]
        box = self.getControl(90)
        box.reset()
        rows = []
        for e in self.here:
            x = li('%d. %s' % (e['episode'], e['title'] or '%s %d' % (c.T(30446), e['episode'])), plot=e['plot'])
            if e['thumb']:
                x.setArt({'thumb': e['thumb']})
            rows.append(x)
        box.addItems(rows)

    def onClick(self, cid):
        if cid == 80:
            self.choice = ('movie', self.v['src'], self.v['id'])
        elif cid == 81:
            store.toggle('titles', ident(self.v))
            return self.star()
        elif cid == 60:
            return self.show(self.getControl(60).getSelectedPosition())
        elif cid == 90:
            e = self.here[self.getControl(90).getSelectedPosition()]
            self.choice = ('episode', self.v['src'], e['id'], e['ext'], self.v['id'], e['season'], e['episode'], e['title'])
        else:
            return
        self.gone = True
        self.close()

    def onAction(self, action):
        a = action.getId()
        if a in BACK:
            self.gone = True
            self.close()
        elif a in (LEFT, RIGHT, UP, DOWN, SELECT) and not focused(self):
            self.setFocusId(81)
        elif a in (LEFT, RIGHT) and focused(self) == 60:
            self.show(self.getControl(60).getSelectedPosition())


def ident(v):
    return '%s|%s|%s' % (v['src'], v['kind'], v['id'])


def meta(v):
    return '   •   '.join(x for x in (str(v['year'] or ''), '★ %.1f' % v['rating'] if v['rating'] and v['rating'] < 10 else '') if x)


def title(v):
    """The page of a film or a series. True when something was started."""
    w = Title('ablive-title.xml', layout.ready(), 'Default', '1080i')
    w.v, w.gone, w.choice = v, False, None
    w.doModal()
    choice = w.choice
    del w
    if not choice:
        return False
    getattr(play, choice[0])(-1, *choice[1:])
    return True


def wait_video(seconds=20):
    """True once a picture is there."""
    end, monitor = time.time() + seconds, xbmc.Monitor()
    while time.time() < end and not monitor.waitForAbort(.2):
        if xbmc.getCondVisibility('Player.HasVideo'):
            return True
    return False
