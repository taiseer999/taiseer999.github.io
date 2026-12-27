# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything that asks something or changes something."""
import glob
import os
import re
import shutil
import time
import xml.etree.ElementTree as ET

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import common as c, library, phone, play, refresh, sports, store, xtream
from resources.lib.leagues import LEAGUES

D = xbmcgui.Dialog


def _reload():
    if c.home().getProperty('ABLive.App') != 'app':
        xbmc.executebuiltin('Container.Refresh')


# ---- sources ----------------------------------------------------------------

def _iptv_simple():
    """Playlists already set up in Kodi's own IPTV Simple client: [(name, playlist, guide)]."""
    out = []
    root = xbmcvfs.translatePath('special://profile/addon_data/pvr.iptvsimple/')
    for f in sorted(glob.glob(os.path.join(root, 'instance-settings-*.xml')) or glob.glob(os.path.join(root, 'settings.xml'))):
        try:
            s = {x.get('id'): (x.text or '') for x in ET.parse(f).getroot().iter('setting')}
        except (ET.ParseError, OSError):
            continue
        link = s.get('m3uUrl') if s.get('m3uPathType', '1') == '1' else s.get('m3uPath')
        guide = s.get('epgUrl') if s.get('epgPathType', '1') == '1' else s.get('epgPath')
        if link:
            out.append((s.get('kodi_addon_instance_name') or 'IPTV Simple', link, guide or ''))
    return out


def add_source():
    ready = _iptv_simple()
    options = [c.T(30486), c.T(30170), c.T(30171), c.T(30172)] + [c.T(30173) % n for n, _l, _g in ready]
    pick = D().select(c.T(30111), options) - 1
    if pick < -1:
        return
    src, name = {'on': True}, None
    if pick == -1:
        got = phone.ask()
        if not got:
            return
        if got.get('link'):
            src.update(xtream.from_link(got['link']) or {'type': 'm3u', 'url': got['link']}, epg=got.get('epg', ''))
        else:
            base = got['server'] if '://' in got['server'] else 'http://' + got['server']
            src.update(type='xtream', url=xtream.clean_base(base), user=got['user'], **{'pass': got['pass']})
        name = got.get('name', '')
    elif pick == 0:
        base = D().input(c.T(30174), 'http://')
        user = D().input(c.T(30175)) if xtream.clean_base(base) not in ('', 'http:') else ''
        pw = D().input(c.T(30176)) if user else ''
        if not pw:
            return
        src.update(type='xtream', url=xtream.clean_base(base), user=user, **{'pass': pw})
    elif pick == 1:
        link = c.link(D().input(c.T(30177), 'http://'))
        if not re.match(r'https?://.+', link, re.I):
            return
        # a get.php link is an Xtream login: that way films, series and catch-up come along
        src.update(xtream.from_link(link) or {'type': 'm3u', 'url': link})
    elif pick == 2:
        link = D().browseSingle(1, c.T(30172), 'files', '.m3u|.m3u8')
        if not link:
            return
        src.update(type='m3u', url=link)
    else:
        name, link, guide = ready[pick - 3]
        src.update(xtream.from_link(link) or {'type': 'm3u', 'url': link}, epg=guide, name=name)
    host = re.sub(r'^https?://([^/:]+).*$', r'\1', src['url'], flags=re.I) if src['url'].lower().startswith('http') else os.path.basename(src['url'])
    src['name'] = (D().input(c.T(30178), src.get('name') or host) if name is None else name) or host
    if src['type'] == 'xtream':
        try:
            src['account'] = xtream.locate(src)
        except xtream.LoginError as e:
            return D().ok('AB Live', c.T(30179) % e)
        except xtream.NotXtream as e:
            c.warn('%s' % e)
            return D().ok('AB Live', c.T(30206) % src['url'])
        except Exception as e:
            c.warn('%s: %r' % (src['url'], e))
            if not D().yesno('AB Live', c.T(30180)):
                return
    elif 'epg' not in src:
        src['epg'] = c.link(D().input(c.T(30181)))
    store.save_source(src)
    run_refresh(src['id'])
    _reload()


def edit_source(sid):
    s = store.source(sid)
    if not s:
        return
    options = [(c.T(30114), 'refresh'), (c.T(30115) if s.get('on', True) else c.T(30183), 'toggle'), (c.T(30178), 'name'),
               (c.T(30181), 'epg'), (c.T(30184), 'ua')]
    if s['type'] == 'm3u':
        options.append((c.T(30177), 'url'))
    else:
        options += [(c.T(30174), 'url'), (c.T(30175), 'user'), (c.T(30185), 'backups'), (c.T(30186) % c.T(30188 if s.get('vod', True) else 30189), 'vod'),
                    (c.T(30187) % c.T(30188 if s.get('live', True) else 30189), 'live'), (c.T(30176), 'pass')]
    if len(s.get('guides') or []) > 1:
        options.append(('%s  (%d/%d)' % (c.T(30163), len(refresh.used_guides(s)), len(s['guides'])), 'guides'))
    options.append((c.T(30190), 'delete'))
    pick = D().select(s['name'], [o[0] for o in options])
    if pick < 0:
        return
    what = options[pick][1]
    if what == 'refresh':
        run_refresh(sid)
    elif what == 'delete':
        if not D().yesno('AB Live', c.T(30191) % s['name']):
            return
        store.drop_source(sid)
        c.touch()
    elif what == 'guides':
        guides(sid)
    elif what == 'toggle':
        s['on'] = not s.get('on', True)
        store.save_source(s)
        c.touch()
    elif what in ('vod', 'live'):
        s[what] = not s.get(what, True)
        store.save_source(s)
        run_refresh(sid)
    elif what == 'backups':
        text = D().input(c.T(30185), ', '.join(s.get('backups') or []))
        s['backups'] = [xtream.clean_base(x) for x in text.split(',') if x.strip()]
        store.save_source(s)
    else:
        text = D().input(options[pick][0], s.get(what, ''))
        if what in ('url', 'epg') and s['type'] == 'm3u':
            text = c.link(text) or text
        if text or what in ('epg', 'ua'):
            s[what] = xtream.clean_base(text) if what == 'url' and s['type'] == 'xtream' else text
            if s['type'] == 'xtream' and what in ('url', 'user', 'pass'):         # the login itself changed: check it before it counts
                s.update(active='', tried=0)
                try:
                    s['account'] = xtream.locate(s)
                except xtream.LoginError as e:
                    return D().ok('AB Live', c.T(30179) % e)
                except xtream.NotXtream:
                    return D().ok('AB Live', c.T(30206) % s['url'])
                except (OSError, ValueError, c.HttpError) as e:
                    c.warn('%r' % e)
                    return D().ok('AB Live', c.T(30207))
            store.save_source(s)
            if what in ('url', 'user', 'pass'):
                run_refresh(sid)
            elif what == 'epg':
                guide_later()
    _reload()


def guide_later():
    """The guide is the service's work: it runs in the background and waits while something plays."""
    c.home().setProperty('ABLive.GuideDue', str(int(time.time())))


def run_refresh(only=None):
    if c.home().getProperty('ABLive.Refreshing'):
        c.notify(c.T(30192))
        return False
    c.home().setProperty('ABLive.Refreshing', '1')
    bar = xbmcgui.DialogProgressBG()
    bar.create('AB Live', c.T(30192))
    monitor = xbmc.Monitor()
    try:
        failed = refresh.refresh_sources(monitor.abortRequested, lambda pct, text: bar.update(min(100, pct), 'AB Live', text), only)
    finally:
        bar.close()
        c.home().clearProperty('ABLive.Refreshing')
    guide_later()
    if failed:
        c.notify(c.T(30193) % ', '.join(dict.fromkeys(failed)), xbmcgui.NOTIFICATION_WARNING, 6000)
    else:
        n = store.rows('SELECT (SELECT COUNT(*) FROM channels) a, (SELECT COUNT(*) FROM vod) b')[0]
        c.notify(c.T(30194) % (n['a'], n['b']))
    return not failed


def guides(sid):
    """Which of a playlist's guides are downloaded."""
    s = store.source(sid)
    every = s.get('guides') or []
    used = refresh.used_guides(s)
    order = sorted(every, key=lambda g: (g not in used, refresh.guide_name(g)))
    picks = D().multiselect(c.T(30163), [refresh.guide_name(g) for g in order], preselect=[i for i, g in enumerate(order) if g in used])
    if picks is None:
        return
    s['use'] = [order[i] for i in picks]
    store.save_source(s)
    guide_later()


# ---- channels ---------------------------------------------------------------

def fav(key):
    c.notify(c.T(30195 if store.toggle('favs', key) else 30196), ms=2000)
    c.touch('Live')
    _reload()


def hide(group):
    store.toggle('hidden', group)
    c.touch('Live')
    _reload()


def choose_groups():
    """Every group at once: ticked ones show."""
    data = store.user()
    names = {s['id']: s['name'] for s in store.sources()}
    rows = store.rows('SELECT src, grp, COUNT(*) n, MIN(idx) i FROM channels GROUP BY src, grp ORDER BY src, i')
    keys = ['%s|%s' % (r['src'], r['grp']) for r in rows]
    many = len({r['src'] for r in rows}) > 1
    labels = ['%s  (%d)%s' % (library.group_name(r['grp']) or c.T(30124), r['n'], '  [%s]' % names.get(r['src'], '') if many else '') for r in rows]
    picks = D().multiselect(c.T(30162), labels, preselect=[i for i, k in enumerate(keys) if k not in data['hidden']])
    if picks is None:
        return
    data['hidden'] = [k for i, k in enumerate(keys) if i not in set(picks)]
    store.save_user(data)
    c.touch('Live')
    _reload()


def assign(key):
    """Choose by hand which guide channel belongs to a channel."""
    ch = store.channel(key)
    if not ch:
        return
    q = D().input(c.T(30198), ch['base'])
    if not q:
        return
    n = c.norm(q).strip()
    found = [r for r in store.rows('SELECT * FROM guide_ch') if n in c.norm(r['base']) or n in c.norm(r['id'])][:80]
    pick = D().select(ch['name'], [c.T(30199)] + ['%s  [%s]' % (r['base'] or r['id'], r['id']) for r in found])
    if pick < 0:
        return
    data = store.user()
    data['epg'].pop(key, None)
    if pick:
        data['epg'][key] = found[pick - 1]['eid']
    store.save_user(data)
    refresh.link_guide()
    c.touch('Live')
    _reload()


# ---- sports -----------------------------------------------------------------

def team(tid):
    store.toggle('teams', tid)
    c.touch('Sports')
    _reload()


def pick_leagues():
    ids, mine = list(LEAGUES), sports.followed()
    picks = D().multiselect(c.T(30108), [sports.league_name(x) for x in ids], preselect=[i for i, x in enumerate(ids) if x in mine])
    if picks is None:
        return
    data = store.user()
    data['leagues'] = [ids[i] for i in picks]
    store.save_user(data)
    c.touch('Sports')
    _reload()


def game(handle, gid):
    """Your channels for a game, best first; one press plays."""
    g = next((x for v in c.read_json('sports.json', {}).values() for x in v['games'] if x['id'] == gid), None)
    if not g:
        c.notify(c.T(30150), xbmcgui.NOTIFICATION_WARNING)
        return play.cancel(handle)
    found = sports.channels(g)
    if found and found[0][0] >= 200 and c.flag('autoplay_game'):
        return play.live(handle, found[0][1]['key'], after=[x[1]['key'] for x in found[1:]])
    names = {s['id']: s['name'] for s in store.sources()}
    rows = []
    for score, ch, why in found:
        li = xbmcgui.ListItem(ch['name'], '%s%s' % (why if why != ch['name'] else names.get(ch['src'], ''), '' if score > 58 else '  (?)'))
        li.setArt({'icon': ch['logo'], 'thumb': ch['logo']})
        rows.append(li)
    rows.append(xbmcgui.ListItem(c.T(30200), c.T(30201)))
    pick = D().select(sports.title(g), rows, useDetails=True)
    if pick < 0:
        return play.cancel(handle)
    if pick < len(found):
        return play.live(handle, found[pick][1]['key'], after=[x[1]['key'] for x in found[pick + 1:] + found[:pick]])       # the same game elsewhere
    # not listed, or the wrong ones: choose it by hand and keep it for this game
    q = D().input(c.T(30104))
    from resources.lib import views
    n = c.norm(q).strip()
    some = [ch for ch in views.visible() if n and n in c.norm(ch['name'])][:80]
    i = D().select(sports.title(g), [ch['name'] for ch in some]) if some else -1
    if i < 0:
        return play.cancel(handle)
    data = store.user()
    data['picks'][gid] = some[i]['key']
    if D().yesno('AB Live', c.T(30202) % sports.league_name(g['league'])):
        data['picks'][g['league']] = some[i]['key']
    store.save_user(data)
    play.live(handle, some[i]['key'], after=[])


def remind(start, title, key='', gid=''):
    data = store.user()
    entry = {'start': int(start), 'title': title, 'key': key, 'game': gid}
    same = [r for r in data['reminders'] if (r['start'], r['title']) == (entry['start'], title)]
    data['reminders'] = [r for r in data['reminders'] if r not in same and r['start'] > time.time() - 3600]
    if not same:
        data['reminders'].append(entry)
    store.save_user(data)
    c.notify(c.T(30204 if same else 30203) % title)


# ---- TMDb Helper ------------------------------------------------------------

def tmdb_player():
    folder = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.themoviedb.helper/players/')
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(c.path('resources', 'players', 'ablive.json'), os.path.join(folder, 'ablive.json'))
    c.notify(c.T(30205))
