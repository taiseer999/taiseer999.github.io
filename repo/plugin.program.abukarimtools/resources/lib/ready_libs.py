# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
ready_libs.py - ABUKARIM TOOLS (5.2.95; about 100 libraries in groups since 5.2.96,
about 300 since 5.2.98)

"Ready Libraries" (مكتبات جاهزة): well-known libraries as widget rows of the
Arctic Fuse 3 Movies (1101) and TV Shows (1102) hubs; the Arabic group goes
to the Arabic hub (1109), and to Movies / TV Shows on a build without it.

All of them are in resources/ready_libs/index.json (tools/gen_ready_libs.py):
  - 'paths'  one list (TMDb, Trakt or MDBList) = one row;
  - 'tiles'  a row of picture tiles (TMDb Helper custom node shipped beside
             the index) with a Stacked_Folder row under it that shows the
             titles of the focused tile, as the New Look rows do.

The two one-row choices have more Stacked_Folder rows ('depth' in the index,
5.2.99), each following the row above it: sections -> libraries -> tiles ->
titles. Landscape for the cards, Poster for the titles in the last one.

No doubles: build_tokens() reads what the hub already shows (its rows, its
sub-menu and the TMDb Helper nodes they open). A library whose 'same' tokens
are there is not offered and not added to that hub. Hidden shortcuts do not
count, so hiding one (hide_shortcuts.py) brings its library into the list.

A row that is still ticked is left where the user moved it. Everything written
carries a guid starting with "guid-abkl"; unticking removes exactly that. Home,
the sub-menus and all other rows are never touched. ensure() (from
trakt_hubs.ensure at boot) puts the rows back - without network - into a hub
file that was replaced wholesale.
"""
import json
import os
import urllib.parse

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TMDBH = 'plugin.video.themoviedb.helper'
AF3_ID = 'skin.arctic.fuse.3'
TITLE = 'ABUKARIM TOOLS'
PREFIX = 'guid-abkl'
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
NODES = os.path.join(_DATA, 'script.skinvariables', 'nodes', AF3_ID)
STATE_FILE = os.path.join(_DATA, 'plugin.program.abukarimtools', 'ready_libs.json')
BASEDIR = 'special://home/addons/plugin.program.abukarimtools/resources/ready_libs/'
WIDGET_SUFFIX = '&widget=true&reload=$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload)]'
HUBS = (('movie', '1101'), ('tv', '1102'), ('arabic', '1109'))
MANY_ROWS = 14                           # libraries in one hub before the "slow" question
_CACHE = {}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools ReadyLibs] %s' % msg, level)


def hub_file(num, part='widgets'):
    return os.path.join(NODES, 'skinvariables-shortcut-%s%s.json' % (num, part))


def _read(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, list) else None
    except Exception:
        return None


def index():
    if not _CACHE:
        with open(os.path.join(xbmcvfs.translatePath(BASEDIR), 'index.json'), 'r', encoding='utf-8') as f:
            data = json.load(f)
        _CACHE.update(groups=data['groups'], libs=data['libs'], by_key={x['key']: x for x in data['libs']})
    return _CACHE


def _kinds(lib):
    return list(lib.get('tiles') or lib.get('paths') or ())


def hubs_of(lib):
    """Hubs a library adds rows to."""
    if lib['group'] == 'arabic' and os.path.isfile(hub_file('1109')):
        return ['arabic']
    return _kinds(lib)


# ───────────────────────── what the build already shows ─────────────────────────

def _off(item):
    return str(item.get('disabled') or '').lower() == 'true'


def _params(path):
    try:
        return dict(urllib.parse.parse_qsl(path.split('?', 1)[1])) if '?' in path else {}
    except Exception:
        return {}


def _tokens(items, out, depth=0):
    for it in items if isinstance(items, list) else ():
        if not isinstance(it, dict) or _off(it) or ours(it):
            continue
        p = _params(str(it.get('path') or ''))
        info = p.get('info')
        if info == 'trakt_userlist':
            out.add('trakt:%s' % p.get('list_slug'))
        elif info == 'mdblist_userlist':
            out.add('mdb:%s' % p.get('list_id'))
        elif info == 'discover':
            if p.get('with_watch_providers'):
                out.update('prov:%s' % x for x in p['with_watch_providers'].split('|'))
            elif p.get('with_genres') and not any(k in p for k in ('with_keywords', 'with_original_language', 'with_origin_country')):
                out.add('genre:%s' % p['with_genres'])
        elif info == 'dir_custom_node' and depth < 3:
            try:
                base = xbmcvfs.translatePath(p.get('basedir') or 'special://profile/addon_data/%s/nodes/' % TMDBH)
                with open(os.path.join(base, p.get('filename') or ''), 'r', encoding='utf-8') as f:
                    _tokens(json.load(f).get('list'), out, depth + 1)
            except Exception:
                pass
        elif info:
            out.update(('info:%s' % info, 'info:%s:%s' % (info, p.get('tmdb_type'))))
        _tokens(it.get('submenu'), out, depth)


def build_tokens(num):
    out = set()
    for part in ('widgets', 'submenu'):
        _tokens(_read(hub_file(num, part)), out)
    return out


def doubles():
    """{hub: keys the build already covers there}"""
    out = {}
    for hub, num in HUBS:
        have = build_tokens(num)
        out[hub] = {x['key'] for x in index()['libs'] if hub in hubs_of(x) and have.intersection(x['same'])}
    return out


# ───────────────────────── state ─────────────────────────

def state():
    """{hub: [keys]} as last applied (5.2.95 kept one list for both hubs)."""
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            st = json.load(f)
    except Exception:
        return {}
    by = index()['by_key']
    if isinstance(st.get('hubs'), dict):
        return {h: [k for k in ks if k in by] for h, ks in st['hubs'].items() if isinstance(ks, list)}
    old = [k for k in st.get('picks') or [] if k in by]
    return {h: [k for k in old if h in _kinds(by[k])] for h in ('movie', 'tv')} if old else {}


def picks():
    st = state()
    return [x['key'] for x in index()['libs'] if any(x['key'] in ks for ks in st.values())]


def _save(hubs):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'hubs': hubs}, f)
        os.replace(tmp, STATE_FILE)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


# ───────────────────────── rows ─────────────────────────

def ours(item):
    return isinstance(item, dict) and str(item.get('guid') or '').startswith(PREFIX)


def rows(hub, keys):
    """[[widget items]] of one hub, no network. Row names are Arabic whatever
    Kodi's language is, like My Lists."""
    from resources.lib.trakt_hubs import _clean
    q = lambda s: urllib.parse.quote(s, safe='')
    out = []
    for lib in index()['libs']:
        key = lib['key']
        if key not in keys or hub not in hubs_of(lib):
            continue
        kinds = _kinds(lib)
        for kind in (kinds if hub == 'arabic' else [hub]):
            name = _clean(lib.get('row') or lib['ar'])
            if hub == 'arabic' and len(kinds) > 1:
                name += ' - أفلام' if kind == 'movie' else ' - مسلسلات'
            if lib.get('tiles'):
                guid = '%s-%s-%s' % (PREFIX, key, kind)
                out.append([
                    {'label': name, 'icon': lib['icon'], 'target': 'videos',
                     'path': 'plugin://%s/?info=dir_custom_node&filename=%s_%s.json&plugin_category=%s&basedir=%s%s'
                             % (TMDBH, key, kind, q(name), q(BASEDIR), WIDGET_SUFFIX),
                     'guid': guid, 'widget_style': 'Landscape'}] + [
                    {'label': 'Stacked Folder', 'path': 'Stacked_Folder', 'target': '',
                     'icon': 'special://skin/extras/icons/list-ol.png',
                     'guid': guid + '-stack' + (str(n) if n > 1 else ''),
                     'widget_style': 'Poster' if n == lib.get('depth', 1) else 'Landscape'}
                    for n in range(1, lib.get('depth', 1) + 1)])
            else:
                guid = '%s-%s' % (PREFIX, key) if len(kinds) == 1 else '%s-%s-%s' % (PREFIX, key, kind)
                out.append([{'label': name, 'icon': lib['icon'], 'target': 'videos',
                             'path': lib['paths'][kind] + WIDGET_SUFFIX, 'guid': guid,
                             'widget_style': 'Flyer' if kind == 'movie' else 'Landscape'}])
    return out


def merge(data, wanted):
    """Hub rows with `wanted` in them. A row already there keeps its place and
    what the user changed on it; rows no longer wanted go; new ones are added
    at the end, a tile row together with its stacked row."""
    allowed = {it['guid'] for items in wanted for it in items}
    have = {it['guid'] for it in data if ours(it)}
    # a stacked row whose tile row was deleted in the skin would follow a
    # stranger: it goes, and comes back with the tile row
    lone = {it['guid'] for items in wanted for it in items[1:] if items[0]['guid'] not in have}
    out = [it for it in data if not ours(it) or (it['guid'] in allowed and it['guid'] not in lone)]
    for items in wanted:
        if items[0]['guid'] not in have:
            out += items
    return _chains(out, wanted)


def _chains(data, wanted):
    """5.2.99: the one-row choices with all their stacked rows, right under
    them. One written by 5.2.96-5.2.98 (a single stacked row, posters) gets
    the new styles and name; a complete one is left as the user has it."""
    out = list(data)
    for items in wanted:
        head = next((it for it in out if ours(it) and it['guid'] == items[0]['guid']), None)
        if len(items) < 3 or head is None:
            continue
        have = {it['guid']: it for it in out if ours(it)}
        if all(it['guid'] in have for it in items):
            continue
        old = items[2]['guid'] not in have
        stack = []
        for it in items[1:]:
            it = dict(have.get(it['guid']) or it, **({'widget_style': it['widget_style']} if old else {}))
            it.pop('disabled', None)
            if 'disabled' in head:                    # a hidden row hides its stacked rows too
                it['disabled'] = head['disabled']
            stack.append(it)
        guids = {it['guid'] for it in stack}
        out = [it for it in out if not (ours(it) and it['guid'] in guids)]
        at = next(i for i, it in enumerate(out) if ours(it) and it['guid'] == head['guid'])
        if old:
            out[at] = dict(head, label=items[0]['label'], path=items[0]['path'])
        out[at + 1:at + 1] = stack
    return out


def _write_hub(hub, num, keys):
    """True written, False unchanged, None no usable file."""
    path = hub_file(num)
    data = _read(path)
    if data is None:
        return None
    try:
        return _store(path, data, merge(data, rows(hub, keys)))
    except Exception as e:
        _log('%s: %s' % (num, e), xbmc.LOGWARNING)
        return None


def _store(path, data, new):
    if new == data:
        return False
    tmp = path + '.abk.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(new, ensure_ascii=False, indent=4))
    os.replace(tmp, path)
    return True


def plan(keys, before=None, dbl=None):
    """{hub: keys}. What the build already covers in a hub is left out there,
    unless it was in that hub before."""
    before = state() if before is None else before
    dbl = doubles() if dbl is None else dbl
    return {hub: [x['key'] for x in index()['libs'] if x['key'] in keys and hub in hubs_of(x)
                  and (x['key'] not in dbl[hub] or x['key'] in before.get(hub, ()))] for hub, _n in HUBS}


def apply(hubs):
    return {hub: _write_hub(hub, num, hubs.get(hub) or []) for hub, num in HUBS}


def adopt():
    """5.3.1: the picks as the rows in the hub files show them - after a
    restore, which brings the rows but never AB Tools' own folder."""
    found = {}
    for hub, num in HUBS:
        have = {it['guid'] for it in _read(hub_file(num)) or [] if ours(it)}
        found[hub] = [x['key'] for x in index()['libs'] if have and hub in hubs_of(x)
                      and any(items[0]['guid'] in have for items in rows(hub, [x['key']]))]
    if found != {h: list(state().get(h) or []) for h, _n in HUBS}:
        _save(found)
        _log('picks taken from the rows: %s' % {h: len(v) for h, v in found.items()})


def ensure():
    """Boot: a hub file with none of our rows although some are ticked for it
    (restore, Widgets Layout, a skin profile). Returns the files written."""
    st = state()
    written = []
    for hub, num in HUBS if any(st.values()) else ():
        data = _read(hub_file(num))
        wanted = rows(hub, st.get(hub) or [])
        if data is None or not wanted:
            continue
        if any(ours(it) for it in data):              # only the stacked rows a one-row choice lacks (5.2.99)
            if _store(hub_file(num), data, _chains(data, wanted)):
                written.append(os.path.basename(hub_file(num)))
            continue
        if _write_hub(hub, num, st[hub]):
            written.append(os.path.basename(hub_file(num)))
    return written


# ───────────────────────── dialogs ─────────────────────────

def _li(label, info, icon):
    li = xbmcgui.ListItem(label, info, offscreen=True)
    li.setArt({'icon': icon, 'thumb': icon})
    return li


def _name(lib):
    try:
        arabic = xbmc.getLanguage(xbmc.ISO_639_1) == 'ar'
    except Exception:
        arabic = True
    return lib['ar' if arabic else 'en']


def _info(lib, dbl):
    where = hubs_of(lib)
    text = T(32917) if where == ['arabic'] else T(32913) if len(where) > 1 else T(32911 if where == ['movie'] else 32912)
    text += '  •  ' + {'tmdb': 'TMDb', 'trakt': 'Trakt', 'mdblist': 'MDBList'}[lib['src']]
    return text + ('  •  ' + T(32905) if all(lib['key'] in dbl[h] for h in where) else '')


def _pick_group(title, libs, chosen, dbl):
    lis = [_li(_name(x), _info(x, dbl), x['icon']) for x in libs]
    sel = xbmcgui.Dialog().multiselect(title, lis, useDetails=True,
                                       preselect=[i for i, x in enumerate(libs) if x['key'] in chosen])
    if sel is None:
        return
    chosen.difference_update(x['key'] for x in libs)
    chosen.update(libs[i]['key'] for i in sel)


def _choose(current, dbl):
    """The set of keys to apply, or None (left without saving)."""
    idx = index()
    chosen, ar = set(current), _name({'ar': True, 'en': False})
    shown, skipped = {}, 0
    for key, _en, _ar in idx['groups']:
        shown[key] = []
        for x in idx['libs']:
            if x['group'] == key:
                if x['key'] in current or not all(x['key'] in dbl[h] for h in hubs_of(x)):
                    shown[key].append(x)
                else:
                    skipped += 1
    one_row = [(idx['by_key']['sections'], 32937), (idx['by_key']['all'], 32929)]      # 5.2.98: two one-row choices
    pos = 0
    while True:
        lis = [_li(T(32901), T(32902) % len(chosen), 'DefaultAddonsInstalled.png'),
               ] + [_li(('[COLOR FF38C172]✓[/COLOR]  ' if x['key'] in chosen else '') + _name(x), T(sid), x['icon']) for x, sid in one_row]
        for key, en, arabic in idx['groups']:
            n = sum(x['key'] in chosen for x in shown[key])
            lis.append(_li(arabic if ar else en, T(32903) % (n, len(shown[key])), shown[key][0]['icon'] if shown[key] else ''))
        lis.append(_li(T(32962), T(32963), 'DefaultAddonPVRClient.png'))
        lis.append(_li(T(32918), (T(32906) % skipped) if skipped else T(32930), 'DefaultAddonNone.png'))
        lis.append(_li(T(32904), T(32902) % len(chosen), 'DefaultAddonNone.png'))
        pos = xbmcgui.Dialog().select(T(32900), lis, preselect=pos, useDetails=True)
        if pos < 0:
            if chosen == set(current) or not xbmcgui.Dialog().yesno(TITLE, T(32907)):
                return None
            return chosen
        if pos == 0:
            return chosen
        if pos <= len(one_row):
            chosen.symmetric_difference_update({one_row[pos - 1][0]['key']})
        elif pos == len(lis) - 1:
            chosen.clear()
        elif pos == len(lis) - 2:
            return 'hide'
        elif pos == len(lis) - 3:                     # 5.3.2: the page writes its own rows, the ticks here stay
            from resources.lib import my_libs
            my_libs.run()
        else:
            key, en, arabic = idx['groups'][pos - 1 - len(one_row)]
            _pick_group(arabic if ar else en, shown[key], chosen, dbl)


def _mdblist_ready():
    """MDBList lists need the user's own free key in TMDb Helper."""
    from resources.lib import trakt_hubs
    return bool(trakt_hubs._mdblist_key())


def run():
    from resources.lib import paths
    if not os.path.isdir(xbmcvfs.translatePath('special://home/addons/%s/' % AF3_ID)):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    if not paths.has_addon(TMDBH):
        xbmcgui.Dialog().ok(TITLE, T(30874))
        return
    if not any(os.path.isfile(hub_file(num)) for _h, num in HUBS):
        xbmcgui.Dialog().ok(TITLE, T(32914))
        return
    while True:
        before, dbl = state(), doubles()
        keys = _choose(picks(), dbl)
        if keys != 'hide':
            break
        from resources.lib import hide_shortcuts
        hide_shortcuts.run()
    if keys is None:
        return
    hubs = plan(keys, before, dbl)
    most = max(len(v) for v in hubs.values())
    if most > MANY_ROWS and hubs != before and not xbmcgui.Dialog().yesno(TITLE, T(32908) % most):
        return
    by = index()['by_key']
    if any(by[k]['src'] == 'mdblist' and k not in v for k in keys for v in [sum(before.values(), [])]) and not _mdblist_ready():
        xbmcgui.Dialog().ok(TITLE, T(32916))
    if any(by[k].get('tiles') for k in keys):
        try:                                          # pictures of the genre and service tiles
            from resources.lib import af3_newlook
            if not af3_newlook.ensure_icons():
                _log('resource.images.abk.landscape missing - some tiles have no picture', xbmc.LOGWARNING)
        except Exception as e:
            _log('pictures check failed: %s' % e, xbmc.LOGWARNING)
    res = apply(hubs)
    _save(hubs)
    _log('picks %s -> %s' % (hubs, res))
    if any(res.values()):
        try:
            from resources.lib import trakt_hubs
            trakt_hubs._rebuild()
        except Exception as e:
            _log('rebuild failed: %s' % e, xbmc.LOGWARNING)
    if any(res[h] is None and hubs[h] for h, _n in HUBS):
        xbmcgui.Dialog().ok(TITLE, T(32914))
        return
    xbmcgui.Dialog().notification(TITLE, T(32909) % len(keys) if keys else T(32910), xbmcgui.NOTIFICATION_INFO, 4000)
