# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every list the add-on shows. Each one is a plain plugin path, so any of them can be a widget."""
import re
import time

import xbmc
import xbmcgui
import xbmcplugin

from resources.lib import catchup, common as c, play, sports, store

ICONS = 'special://home/addons/%s/resources/media/' % c.ID
ADULT = re.compile(r'\b(xxx|adults?|porn|18\+|\+18)', re.I)
PAGE = 100


class Listing:
    def __init__(self, handle, params):
        self.h, self.p = handle, params
        self.widget = params.get('widget') == '1'
        self.items = []

    def add(self, li, link, folder=False):
        self.items.append((link, li, folder))

    def folder(self, label, icon, **kw):
        li = xbmcgui.ListItem(label)
        art = icon if '/' in icon else ICONS + icon
        li.setArt({'icon': art, 'thumb': art})
        self.add(li, c.url(**kw), True)

    def action(self, label, icon, **kw):
        li = xbmcgui.ListItem(label)
        li.setArt({'icon': ICONS + icon, 'thumb': ICONS + icon})
        li.setProperty('IsPlayable', 'false')
        self.add(li, c.url(**kw))

    def more(self, total, page):
        if not self.widget and total > (page + 1) * PAGE:
            args = {k: v for k, v in self.p.items() if k != 'page'}
            self.folder(c.T(30119), 'next.png', page=page + 1, **args)

    def end(self, content='videos', cache=False):
        xbmcplugin.setContent(self.h, content)
        xbmcplugin.addDirectoryItems(self.h, self.items, len(self.items))
        xbmcplugin.addSortMethod(self.h, xbmcplugin.SORT_METHOD_UNSORTED)
        xbmcplugin.endOfDirectory(self.h, True, False, cache)


def _run(**kw):
    return 'RunPlugin(%s)' % c.url(**kw)


# ---- live -------------------------------------------------------------------

def visible(src='', grp=None, user=None):
    user = user or store.user()
    hidden, adult = set(user['hidden']), c.flag('hide_adult', True)
    where, args = ['1=1'], []
    if src:
        where.append('src=?')
        args.append(src)
    if grp is not None:
        where.append('grp=?')
        args.append(grp)
    on = {s['id'] for s in store.sources() if s.get('on', True)}
    found = [ch for ch in store.rows('SELECT * FROM channels WHERE %s ORDER BY src, idx' % ' AND '.join(where), args)
            if ch['src'] in on and '%s|%s' % (ch['src'], ch['grp']) not in hidden and not (adult and ADULT.search(ch['grp'] or ''))]
    if src or len(on) < 2:
        return found
    seen = set()                                # playlists overlap: each link once, from the first that has it
    return [ch for ch in found if not (ch['url'] in seen or seen.add(ch['url']))]


def in_order(keys):
    if not keys:
        return []
    found = {ch['key']: ch for ch in store.rows('SELECT * FROM channels WHERE key IN (%s)' % store.marks(keys), keys)}
    return [found[k] for k in keys if k in found]


def channels(ls, listed, lead_show=False):
    """lead_show: the programme is the title and the channel comes second ('on now' rows)."""
    user = store.user()
    guide = store.now_next(listed)
    now = time.time()
    for ch in listed:
        on, after = guide.get(ch['key'], [None, None])
        name = ('%d  %s' % (ch['chno'], ch['name'])) if ch['chno'] and c.flag('numbers') and not ls.widget else ch['name']
        label = on['title'] if lead_show and on else name
        li = xbmcgui.ListItem(label, ch['name'] if lead_show else (on['title'] if on else ''))
        if on and not lead_show and not ls.widget:
            li.setLabel('%s  [COLOR gray]%s[/COLOR]' % (name, on['title']))
        logo = ch['logo'] or ICONS + 'channel.png'
        art = {'icon': logo, 'thumb': logo, 'poster': logo, 'clearlogo': ch['logo']}
        if on and on['icon']:
            art.update(landscape=on['icon'], fanart=on['icon'])
        li.setArt(art)
        plot = []
        if on:
            plot.append('%s – %s  [B]%s[/B]' % (c.clock(on['start']), c.clock(on['stop']), on['title']))
            if on['descr'] or on['sub']:
                plot.append(on['descr'] or on['sub'])
            li.setProperty('progress', str(int(100 * (now - on['start']) / max(1, on['stop'] - on['start']))))
        if after:
            plot.append('%s: %s  %s' % (c.T(30123), c.clock(after['start']), after['title']))
        tag = li.getVideoInfoTag()
        tag.setMediaType('video')
        tag.setTitle(label)
        tag.setPlot('\n'.join(plot))
        if on:
            tag.setGenres([x for x in on['cat'].split(' / ') if x])
        li.setProperty('IsPlayable', 'true')
        menu = [(c.T(30131 if ch['key'] in user['favs'] else 30130), _run(action='fav', key=ch['key'])),
                (c.T(30132), 'Container.Update(%s)' % c.url(action='schedule', key=ch['key']))]
        if on and catchup.available(ch['cu_type'], ch['cu_days'], on['start']):
            menu.append((c.T(30133), 'PlayMedia(%s)' % c.url(action='past', key=ch['key'], start=on['start'], stop=on['stop'])))
        menu += [(c.T(30134), 'Container.Update(%s)' % c.url(action='copies', key=ch['key'])),
                 (c.T(30135), _run(action='assign', key=ch['key'])),
                 (c.T(30136), _run(action='hide', group='%s|%s' % (ch['src'], ch['grp'])))]
        li.addContextMenuItems(menu)
        ls.add(li, c.url(action='live', key=ch['key']))


def favs(ls):
    listed = in_order(store.user()['favs'])
    if ls.widget and not listed:            # the row still has something before you pick favourites
        listed = visible()[:20]
    channels(ls, listed)
    ls.end()


def recent(ls):
    channels(ls, in_order(store.user()['recent']))
    ls.end()


def groups(ls):
    from resources.lib import library
    found, names = {}, {s['id']: s['name'] for s in store.sources()}
    for ch in visible():
        g = found.setdefault((ch['src'], ch['grp']), [0, ''])
        g[0] += 1
        g[1] = g[1] or ch['logo']
    many = len({k[0] for k in found}) > 1
    for (src, grp), (count, logo) in found.items():
        label = library.group_name(grp) or c.T(30124)
        if many:
            label += '  [COLOR gray]%s[/COLOR]' % names.get(src, '')
        li = xbmcgui.ListItem(label, str(count))
        li.setArt({'icon': logo or ICONS + 'groups.png', 'thumb': logo or ICONS + 'groups.png'})
        li.getVideoInfoTag().setPlot('%d %s' % (count, c.T(30125)))
        li.addContextMenuItems([(c.T(30136), _run(action='hide', group='%s|%s' % (src, grp)))])
        ls.add(li, c.url(action='group', src=src, grp=grp or '-none-'), True)
    ls.end()


def group(ls):
    grp = ls.p.get('grp')
    listed = visible(ls.p.get('src', ''), '' if grp == '-none-' else grp)
    page = int(ls.p.get('page', 0))
    channels(ls, listed[page * PAGE:(page + 1) * PAGE])
    ls.more(len(listed), page)
    ls.end()


def copies(ls):
    ch = store.channel(ls.p['key'])
    channels(ls, [ch] + play.alternates(ch) if ch else [])
    ls.end()


def on_now(ls):
    """Films on air (kind=movies) or everything your favourites and recent channels show now."""
    if ls.p.get('kind') == 'movies':
        now = int(time.time()) - store.shift_seconds()
        words = ('%movie%', '%film%', '%cinema%', '%فيلم%', '%أفلام%', '%افلام%')
        eids = {r['eid'] for r in store.rows('SELECT eid FROM epg WHERE start<=? AND stop>? AND (%s)'
                                             % ' OR '.join(['cat LIKE ?'] * len(words)), (now, now) + words)}
        listed, seen = [], set()
        for ch in sorted(visible(), key=lambda x: (-c.quality(x['name']), x['idx'])):
            if ch['eid'] in eids and ch['base'] not in seen:
                seen.add(ch['base'])
                listed.append(ch)
    else:
        user = store.user()
        listed = in_order(list(dict.fromkeys(user['favs'] + user['recent']))) or visible()[:40]
        guide = store.now_next(listed)
        listed = [ch for ch in listed if guide.get(ch['key'], [None])[0]]
    channels(ls, listed[:40], lead_show=True)
    ls.end()


def schedule(ls):
    ch = store.channel(ls.p['key'])
    if not ch:
        return ls.end()
    now = time.time()
    back = min(ch['cu_days'] or 1, c.number('epg_past', 3)) if ch['cu_type'] else 0
    last = ''
    for p in store.schedule(ch, int(now - back * 86400 - (0 if back else 1)), int(now + 3 * 86400)):
        when = c.day(p['start'])
        if when != last:
            last = when
            head = xbmcgui.ListItem('[B][COLOR FFFFC83D]%s[/COLOR][/B]' % when)
            head.setProperty('IsPlayable', 'false')
            ls.add(head, c.url(action='none'))
        replay = p['stop'] <= now and catchup.available(ch['cu_type'], ch['cu_days'], p['start'])
        on = p['start'] <= now < p['stop']
        text = '%s   %s' % (c.clock(p['start']), p['title'])
        if on:
            text = '[COLOR FF62D26F]● %s[/COLOR]' % text
        elif p['stop'] <= now:
            text = ('↺ %s' if replay else '[COLOR gray]%s[/COLOR]') % text
        li = xbmcgui.ListItem(text)
        li.setArt({'thumb': p['icon'] or ch['logo'], 'icon': ch['logo'], 'fanart': p['icon']})
        tag = li.getVideoInfoTag()
        tag.setTitle(text)
        tag.setPlot('\n'.join(x for x in (p['sub'], p['descr']) if x))
        tag.setDuration(p['stop'] - p['start'])
        if on:
            li.setProperty('IsPlayable', 'true')
            link = c.url(action='live', key=ch['key'])
        elif replay:
            li.setProperty('IsPlayable', 'true')
            link = c.url(action='past', key=ch['key'], start=p['start'], stop=p['stop'])
        elif p['start'] > now:
            link = c.url(action='remind', key=ch['key'], start=p['start'], title=p['title'])
        else:
            link = c.url(action='none')
        ls.add(li, link)
    if not ls.items:
        ls.action(c.T(30153), 'guide.png', action='none')
    ls.end()


def search(ls):
    q = ls.p.get('q')
    if not q:                       # the text goes into the path, so Back never asks for it again
        q = '' if ls.widget else xbmcgui.Dialog().input(c.T(30104))
        xbmcplugin.endOfDirectory(ls.h, False)
        if q:
            xbmc.executebuiltin('Container.Update(%s,replace)' % c.url(action='search', q=q))
        return
    n = c.norm(q).strip()
    if not n:
        return ls.end()
    everyone = visible()
    chans = [ch for ch in everyone if n in c.norm(ch['name'])][:60]
    channels(ls, chans)
    if not ls.widget:
        have = {ch['key'] for ch in chans}
        now = int(time.time()) - store.shift_seconds()
        by_eid = {}
        for ch in everyone:
            if ch['eid']:
                by_eid.setdefault(ch['eid'], ch)
        shown = 0
        for p in store.rows('SELECT * FROM epg WHERE stop>? AND instr(norm(title), ?) ORDER BY start LIMIT 200', (now, n)):
            ch = by_eid.get(p['eid'])
            if not ch or shown >= 40:
                continue
            store.moved(p, store.shift_seconds() + (ch['shift'] or 0) * 60)
            on = p['start'] <= time.time()
            if on and ch['key'] in have:
                continue
            shown += 1
            li = xbmcgui.ListItem('%s %s   %s  [COLOR gray]%s[/COLOR]' % (c.day(p['start']), c.clock(p['start']), p['title'], ch['name']))
            li.setArt({'thumb': p['icon'] or ch['logo'], 'icon': ch['logo']})
            li.getVideoInfoTag().setPlot(p['descr'])
            li.setProperty('IsPlayable', 'true' if on else 'false')
            ls.add(li, c.url(action='live', key=ch['key']) if on else c.url(action='remind', key=ch['key'], start=p['start'], title=p['title']))
        off = {kind: _allowed(kind) for kind in ('movie', 'series')}
        for v in store.rows('SELECT * FROM vod WHERE instr(norm, ?) ORDER BY added DESC LIMIT 80', (n,)):
            if v['src'] in off[v['kind']][1] and (v['src'], v['cat']) not in off[v['kind']][0]:
                title(ls, v)
    ls.end()


# ---- on demand --------------------------------------------------------------

def title(ls, v):
    li = xbmcgui.ListItem(v['name'])
    li.setArt({'poster': v['icon'], 'thumb': v['icon'], 'icon': v['icon'] or ICONS + 'movies.png'})
    movie = v['kind'] == 'movie'
    play._tag(li, 'movie' if movie else 'tvshow', v['name'], v['year'], v['plot'], v['tmdb'], v['rating'])
    if movie:
        li.setProperty('IsPlayable', 'true')
        ls.add(li, c.url(action='movie', src=v['src'], id=v['id']))
    else:
        ls.add(li, c.url(action='series', src=v['src'], id=v['id']), True)


def _allowed(kind):
    """Categories to leave out (adults), and the sources that are on."""
    off = set()
    if c.flag('hide_adult', True):
        off = {(x['src'], x['id']) for x in store.rows('SELECT * FROM vod_cats WHERE kind=?', (kind,)) if ADULT.search(x['name'])}
    return off, {s['id'] for s in store.sources() if s.get('on', True)}


def vod(ls):
    kind, sort, page = ls.p.get('kind', 'movie'), ls.p.get('sort', 'added'), int(ls.p.get('page', 0))
    order = {'added': 'added DESC', 'rating': 'rating DESC, year DESC', 'year': 'year DESC, added DESC', 'name': 'name'}.get(sort, 'added DESC')
    where, args = 'kind=?', [kind]
    if ls.p.get('src'):
        where += ' AND src=? AND cat=?'
        args += [ls.p['src'], ls.p.get('cat', '')]
    if sort == 'rating':
        where += ' AND rating<10'            # panels give unrated uploads a 10
    off, on = _allowed(kind)
    size = 40 if ls.widget else PAGE
    found, seen = [], set()
    for v in store.rows('SELECT * FROM vod WHERE %s ORDER BY %s' % (where, order), args):
        ident = v['tmdb'] or (v['norm'], v['year'])
        if v['src'] not in on or (v['src'], v['cat']) in off or ident in seen:
            continue
        seen.add(ident)
        found.append(v)
        if len(found) > (page + 1) * size:
            break
    for v in found[page * size:(page + 1) * size]:
        title(ls, v)
    ls.more(len(found) if not ls.widget else 0, page)
    ls.end('movies' if kind == 'movie' else 'tvshows')


def vod_cats(ls):
    kind = ls.p.get('kind', 'movie')
    if not ls.widget:
        for sort, sid in (('added', 30140), ('rating', 30141), ('year', 30142), ('name', 30143)):
            ls.folder(c.T(sid), 'movies.png' if kind == 'movie' else 'series.png', action='vod', kind=kind, sort=sort)
    off, on = _allowed(kind)
    for x in store.rows('SELECT k.*, (SELECT COUNT(*) FROM vod v WHERE v.kind=k.kind AND v.src=k.src AND v.cat=k.id) n '
                        'FROM vod_cats k WHERE k.kind=? ORDER BY k.src, k.ord', (kind,)):
        if x['n'] and x['src'] in on and (x['src'], x['id']) not in off:
            ls.folder(x['name'] or '-', 'movies.png' if kind == 'movie' else 'series.png',
                      action='vod', kind=kind, src=x['src'], cat=x['id'])
    ls.end()


def series(ls):
    src = store.source(ls.p['src'])
    found = store.rows("SELECT * FROM vod WHERE src=? AND kind='series' AND id=?", (ls.p['src'], ls.p['id']))
    if not src or not found:
        return ls.end()
    show = found[0]
    try:
        eps = play.episodes(src, show['id'])
    except Exception as e:
        c.warn('series %s: %r' % (show['id'], e))
        c.notify(c.T(30154), xbmcgui.NOTIFICATION_WARNING)
        return ls.end()
    seasons = sorted({e['season'] for e in eps})
    if len(seasons) > 1 and 'season' not in ls.p:
        for s in seasons:
            li = xbmcgui.ListItem('%s %d' % (c.T(30126), s))
            li.setArt({'poster': show['icon'], 'thumb': show['icon'], 'icon': show['icon']})
            play._tag(li, 'season', '%s %d' % (c.T(30126), s), show['year'], show['plot'], show=show['name'], season=s)
            ls.add(li, c.url(action='series', src=show['src'], id=show['id'], season=s), True)
        return ls.end('seasons')
    want = int(ls.p.get('season', seasons[0] if seasons else 0))
    for e in eps:
        if e['season'] != want:
            continue
        li = xbmcgui.ListItem(e['title'] or '%d' % e['episode'])
        li.setArt({'thumb': e['thumb'] or show['icon'], 'poster': show['icon'], 'icon': show['icon']})
        play._tag(li, 'episode', e['title'], plot=e['plot'], show=show['name'], season=e['season'], episode=e['episode'])
        li.setProperty('IsPlayable', 'true')
        ls.add(li, c.url(action='episode', src=show['src'], id=e['id'], ext=e['ext'], series=show['id'],
                         season=e['season'], episode=e['episode'], name=e['title']))
    ls.end('episodes')


# ---- sports -----------------------------------------------------------------

def game(ls, g, mine):
    league = sports.league_name(g['league'])
    name = sports.title(g)
    hide = c.flag('hide_scores')
    scored = g.get('home') and g['home']['score'] != '' and not hide
    if g['state'] == 'live':
        when = '● %s' % (c.T(30127) if hide or not g['status'] else g['status'])
    elif g['state'] == 'post':
        when = c.T(30128)
    elif g['state'] == 'off':
        when = c.T(30129)
    else:
        when = '%s %s' % (c.day(g['start']), c.clock(g['start']))
    label = name
    if scored:                          # each number stays beside its team in either reading direction
        label = '%s %s - %s %s' % (sports.team_name(g['home']), g['home']['score'], g['away']['score'], sports.team_name(g['away']))
    li = xbmcgui.ListItem(label if ls.widget else '%s   [COLOR gray]%s • %s[/COLOR]' % (label, when, league), when)
    icon, card = sports.art(g)
    li.setArt({'icon': icon, 'thumb': card or icon, 'poster': icon, 'landscape': card, 'fanart': card})
    tag = li.getVideoInfoTag()
    tag.setMediaType('video')
    tag.setTitle(label)
    tag.setPlot('\n'.join(x for x in ('%s • %s' % (league, when), g['venue'], ', '.join(g['nets'][:4])) if x))
    menu = []
    for side in ('home', 'away'):
        if g.get(side):
            menu.append((c.T(30138 if g[side]['id'] in mine else 30137) % sports.team_name(g[side]), _run(action='team', id=g[side]['id'])))
    if g['state'] == 'pre':
        menu.append((c.T(30139), _run(action='remind', game=g['id'], start=g['start'], title=name)))
    li.addContextMenuItems(menu)
    li.setProperty('IsPlayable', 'true')
    ls.add(li, c.url(action='game', id=g['id']))


def games(ls):
    mine = set(store.user()['teams'])
    lid = ls.p.get('league')
    if lid:
        found = sports.games([lid], back=2, ahead=6)
    else:
        found = sports.current(sports.games())
    if ls.p.get('mine') == '1':
        found = [g for g in found if sports.is_mine(g, mine)]
    for g in found[:40] if ls.widget else found:
        game(ls, g, mine)
    if not found and not ls.widget:
        ls.action(c.T(30155), 'sports.png', action='none')
    ls.end()


def leagues(ls):
    for lid in sports.followed():
        ls.folder(sports.league_name(lid), 'sports.png', action='games', league=lid)
    if not ls.widget:
        ls.action(c.T(30108), 'settings.png', action='pick_leagues')
    ls.end()


# ---- menus ------------------------------------------------------------------

def root(ls):
    if not store.sources():
        ls.action(c.T(30111), 'add.png', action='add_source')
        ls.action(c.T(30112), 'settings.png', action='settings')
        return ls.end()
    counts = {r['kind']: r['n'] for r in store.rows('SELECT kind, COUNT(*) n FROM vod GROUP BY kind')}
    ls.folder(c.T(30100), 'favourites.png', action='favs')
    ls.folder(c.T(30102), 'recent.png', action='recent')
    ls.folder(c.T(30103), 'groups.png', action='groups')
    ls.folder(c.T(30105), 'guide.png', action='now')
    ls.folder(c.T(30106), 'sports.png', action='games')
    ls.folder(c.T(30107), 'sports.png', action='leagues')
    if counts.get('movie'):
        ls.folder(c.T(30109), 'movies.png', action='vod_cats', kind='movie')
    if counts.get('series'):
        ls.folder(c.T(30110), 'series.png', action='vod_cats', kind='series')
    ls.folder(c.T(30104), 'search.png', action='search')
    ls.folder(c.T(30113), 'settings.png', action='setup')
    ls.end()


def setup(ls):
    ls.action(c.T(30111), 'add.png', action='add_source')
    for s in store.sources():
        state = c.T(30116) % s['error'] if s.get('error') else '%d %s' % (s.get('channels', 0), c.T(30125))
        if s.get('titles'):
            state += ' • %d %s' % (s['titles'], c.T(30118))
        exp = (s.get('account') or {}).get('expires')
        if exp:
            state += ' • %s %s' % (c.T(30117), time.strftime('%Y-%m-%d', time.localtime(exp)))
        ls.action('%s   [COLOR gray]%s[/COLOR]' % (s['name'], state if s.get('on', True) else c.T(30115)), 'groups.png',
                  action='edit_source', id=s['id'])
    ls.action(c.T(30114), 'refresh.png', action='refresh')
    ls.action(c.T(30160), 'af3.png', action='af3')
    ls.action(c.T(30161), 'movies.png', action='tmdb_player')
    ls.action(c.T(30108), 'sports.png', action='pick_leagues')
    ls.action(c.T(30162), 'groups.png', action='choose_groups')
    ls.action(c.T(30112), 'settings.png', action='settings')
    ls.end()
