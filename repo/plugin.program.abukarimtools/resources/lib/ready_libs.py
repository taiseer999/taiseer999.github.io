# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
ready_libs.py - ABUKARIM TOOLS (5.2.95)

"Ready Libraries" (مكتبات جاهزة): well-known libraries as widget rows of the
Arctic Fuse 3 Movies (1101) and TV Shows (1102) hubs, ticked in one list:

  - Trakt: four of the most liked public lists, a row each;
  - TMDb: Streaming services, Genres, Studios, World - a row of picture tiles
    in each hub (a tile opens its titles), with a Stacked_Folder row under it
    that shows the titles of the focused tile, as the New Look rows do.
    The tiles are TMDb Helper custom nodes shipped in resources/ready_libs
    (tools/gen_ready_libs.py), after the filters of the most installed Nuvio
    collection. No Nuvio account and no AIOMetadata.

The rows are appended to the hub widgets files; a row that is still ticked is
left where the user moved it. Everything written carries a guid starting with
"guid-abkl"; unticking removes exactly that. Home, the sub-menus and all
other rows are never touched. ensure() (from trakt_hubs.ensure at boot) puts
the rows back - without network - into a hub file that was replaced
wholesale.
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
RES = 'special://home/addons/resource.images.abk.landscape/resources/%s.png'
WIDGET_SUFFIX = '&widget=true&reload=$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload)]'
HUBS = (('movie', 'skinvariables-shortcut-1101widgets.json'),
        ('tv', 'skinvariables-shortcut-1102widgets.json'))
_OLD_HIDE = 'abk_trakt'                  # trakt_hubs.OFF_TAG

# key, label id, picture, hub, Trakt user, Trakt list
TRAKT = (
    ('imdb_movies', 32901, '1001', 'movie', 'justin', 'imdb-top-rated-movies'),
    ('imdb_tv', 32902, 'imdbtv', 'tv', 'justin', 'imdb-top-rated-tv-shows'),
    ('mcu', 32903, 'Mar', 'movie', 'donxy', 'marvel-cinematic-universe'),
    ('latest_4k', 32904, '4k', 'movie', 'giladg', 'latest-4k-releases'),
)
# key (= file stem), label id, picture
TILES = (
    ('services', 32905, 'netflix1'),
    ('genres', 32906, 'genre'),
    ('studios', 32907, 'collection'),
    ('world', 32908, 'popular'),
)
ORDER = tuple(e[0] for e in TRAKT) + tuple(e[0] for e in TILES)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools ReadyLibs] %s' % msg, level)


def _ar(sid):
    """Row names are Arabic whatever Kodi's language is, like My Lists."""
    from resources.lib.trakt_hubs import AR, _clean
    return _clean(AR(sid))


# ───────────────────────── state ─────────────────────────

def picks():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            got = json.load(f).get('picks')
        return [k for k in ORDER if k in got] if isinstance(got, list) else []
    except Exception:
        return []


def _save(keys):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'picks': list(keys)}, f)
        os.replace(tmp, STATE_FILE)
        return True
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)
        return False


# ───────────────────────── rows ─────────────────────────

def ours(item):
    return isinstance(item, dict) and str(item.get('guid') or '').startswith(PREFIX)


def rows(kind, keys):
    """[(key, [widget items])] of one hub, no network."""
    q = lambda s: urllib.parse.quote(s, safe='')
    out = []
    for key, lab, pic, hub, user, slug in TRAKT:
        if key in keys and hub == kind:
            name = _ar(lab)
            out.append((key, [{
                'label': name, 'icon': RES % pic, 'target': 'videos',
                'path': 'plugin://%s/?info=trakt_userlist&list_name=%s&list_slug=%s&plugin_category=%s'
                        '&tmdb_type=both&user_slug=%s%s' % (TMDBH, q(name), slug, q(name), user, WIDGET_SUFFIX),
                'guid': '%s-%s' % (PREFIX, key),
                'widget_style': 'Flyer' if kind == 'movie' else 'Landscape'}]))
    for key, lab, pic in TILES:
        if key in keys:
            name = _ar(lab)
            out.append((key, [
                {'label': name, 'icon': RES % pic, 'target': 'videos',
                 'path': 'plugin://%s/?info=dir_custom_node&filename=%s_%s.json&plugin_category=%s&basedir=%s%s'
                         % (TMDBH, key, kind, q(name), q(BASEDIR), WIDGET_SUFFIX),
                 'guid': '%s-%s-%s' % (PREFIX, key, kind), 'widget_style': 'Landscape'},
                {'label': 'Stacked Folder', 'path': 'Stacked_Folder', 'target': '',
                 'icon': 'special://skin/extras/icons/list-ol.png',
                 'guid': '%s-%s-%s-stack' % (PREFIX, key, kind), 'widget_style': 'Poster'}]))
    return out


def merge(data, wanted):
    """Hub rows with `wanted` in them. A row already there keeps its place and
    what the user changed on it; rows no longer wanted go; new ones are added
    at the end, a tile row together with its stacked row."""
    allowed = {it['guid'] for _k, items in wanted for it in items}
    have = {it['guid'] for it in data if ours(it)}
    # a stacked row whose tile row was deleted in the skin would follow a
    # stranger: it goes, and comes back with the tile row
    lone = {it['guid'] for _k, items in wanted for it in items[1:] if items[0]['guid'] not in have}
    out = [it for it in data if not ours(it) or (it['guid'] in allowed and it['guid'] not in lone)]
    for _k, items in wanted:
        if items[0]['guid'] not in have:
            out += items
    return out


def _write_hub(name, kind, keys):
    """True written, False unchanged, None no usable file."""
    path = os.path.join(NODES, name)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, list):
            return None
        new = merge(data, rows(kind, keys))
        if new == data:
            return False
        tmp = path + '.abk.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(json.dumps(new, ensure_ascii=False, indent=4))
        os.replace(tmp, path)
        return True
    except Exception as e:
        _log('%s: %s' % (name, e), xbmc.LOGWARNING)
        return None


def apply(keys):
    """{file name: True / False / None}"""
    return {name: _write_hub(name, kind, keys) for kind, name in HUBS}


def ensure():
    """Boot: a hub file with none of our rows although some are ticked for it
    (restore, Widgets Layout, a skin profile). Returns the files written."""
    keys = picks()
    written = []
    for kind, name in HUBS if keys else ():
        path = os.path.join(NODES, name)
        if not rows(kind, keys) or not os.path.isfile(path):
            continue
        try:
            with open(path, 'r', encoding='utf-8') as f:
                if PREFIX in f.read():
                    continue
        except Exception:
            continue
        if _write_hub(name, kind, keys):
            written.append(name)
    return written


# ───────────────────────── dialog ─────────────────────────

def _choose(current):
    items, order = [], []
    for key, lab, pic, hub, _u, _s in TRAKT:
        items.append((key, T(lab), '%s  •  Trakt' % T(32911 if hub == 'movie' else 32912), pic))
    for key, lab, pic in TILES:
        items.append((key, T(lab), '%s  •  TMDb' % T(32913), pic))
    lis = []
    for key, label, info, pic in items:
        li = xbmcgui.ListItem(label, info, offscreen=True)
        li.setArt({'icon': RES % pic, 'thumb': RES % pic})
        lis.append(li)
        order.append(key)
    sel = xbmcgui.Dialog().multiselect(T(32900), lis, useDetails=True,
                                       preselect=[i for i, k in enumerate(order) if k in current])
    return None if sel is None else [order[i] for i in sel]


def run():
    from resources.lib import paths
    if not os.path.isdir(xbmcvfs.translatePath('special://home/addons/%s/' % AF3_ID)):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    if not paths.has_addon(TMDBH):
        xbmcgui.Dialog().ok(TITLE, T(30874))
        return
    if not any(os.path.isfile(os.path.join(NODES, name)) for _k, name in HUBS):
        xbmcgui.Dialog().ok(TITLE, T(32914))
        return
    current = picks()
    keys = _choose(current)
    if keys is None:
        return
    if any(k in keys for k, _l, _p in TILES):
        try:                                          # the tiles' pictures
            from resources.lib import af3_newlook
            if not af3_newlook.ensure_icons():
                _log('resource.images.abk.landscape missing - some tiles have no picture', xbmc.LOGWARNING)
        except Exception as e:
            _log('pictures check failed: %s' % e, xbmc.LOGWARNING)
    _save(keys)
    res = apply(keys)
    _log('picks %s -> %s' % (','.join(keys) or '-', res))
    bad = [n for (kind, n) in HUBS if res[n] is None and (rows(kind, keys) or rows(kind, current))]
    if any(res.values()):
        try:
            from resources.lib import trakt_hubs
            trakt_hubs._rebuild()
        except Exception as e:
            _log('rebuild failed: %s' % e, xbmc.LOGWARNING)
    if bad:
        xbmcgui.Dialog().ok(TITLE, T(32914))
        return
    msg = T(32909) % len(keys) if keys else T(32910)
    xbmcgui.Dialog().notification(TITLE, msg, xbmcgui.NOTIFICATION_INFO, 4000)
