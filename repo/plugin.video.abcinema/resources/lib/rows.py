# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The rows of Home: the widgets of the build as they stand in Arctic Fuse 3, in the order of its menu."""
import hashlib
import json
import re
from urllib.parse import unquote

import xbmc

from resources.lib import af3_hub, common as c, data

_LOCALIZE = re.compile(r'\$LOCALIZE\[(\d+)\]')
_RELOAD = re.compile(r'[&?](?:reload|widget)=(?:\$INFO\[[^\]]*\]+|[^&]*)')


def clean(path):
    """A widget's address without the parts that only make the skin load it again."""
    path = path.replace('&amp;', '&')
    path = _RELOAD.sub(lambda m: '?' if m.group(0)[0] == '?' else '', path)
    return path.replace('?&', '?').rstrip('?&')


def label(text):
    return data.plain(_LOCALIZE.sub(lambda m: xbmc.getLocalizedString(int(m.group(1))), xbmc.getInfoLabel(text) if text.startswith('$') and 'LOCALIZE' not in text else text))


def row_id(path):
    return hashlib.md5(unquote(path).encode('utf-8')).hexdigest()[:10]


def _filled(path):
    """What an address takes from the skin as it runs is put into it."""
    return re.sub(r'\$INFO\[([^\],]+)[^\]]*\]', lambda m: xbmc.getInfoLabel(m.group(1)), path)


def _usable(path):
    return bool(re.match(r'(?!script://)[a-z]+://', path)) and '$' not in path and (not path.startswith('special://') or path.endswith(('.xsp', '/')))


def _merged(path):
    """Both are in Continue Watching already."""
    q = data.query(path)
    return q.get('info') == 'trakt_ondeck' or (q.get('info') == 'trakt_inprogress' and q.get('tmdb_type') == 'movie')


def from_skin():
    """Every widget of Home and of the hubs. A row that follows the one above it (AF3's Stacked Folder) hangs on that one."""
    out, seen = [], set()
    hubs = [h for h in af3_hub.read(af3_hub.HUBS, True)[0] or [] if isinstance(h, dict) and not af3_hub.off(h)]
    for name, title in [('home', '')] + [(str(h.get('window')), label(h.get('label') or '')) for h in hubs]:
        above = None                                # the widget a stacked row would follow
        for w in af3_hub.read('skinvariables-shortcut-%swidgets.json' % name, True)[0] or []:
            path = str(w.get('path') or '') if isinstance(w, dict) else ''
            if not path or str(w.get('disabled', '')).lower() == 'true' or c.ID in path:
                continue
            if path.startswith('Stacked_'):
                if above and above['below'] < 3:
                    above['below'] += 1
                continue
            above = None
            path = _filled(clean(path))
            k = unquote(path).lower()
            if not _usable(path) or k in seen or _merged(path):
                continue
            seen.add(k)
            above = {'id': row_id(path), 'name': label(str(w.get('label') or '')) or title, 'hub': title, 'path': path, 'below': 0}
            out.append(above)
    return out


SECTIONS = {'korean': re.compile('كوري|korea', re.I), 'arabic': re.compile('عرب|arab', re.I)}


def section(name):
    """The widgets of the user's own Korean or Arabic hub in Arctic Fuse 3, whether Home shows them as well or not."""
    out, seen = [], set()
    for h in af3_hub.read(af3_hub.HUBS, True)[0] or []:
        if not isinstance(h, dict) or af3_hub.off(h) or not SECTIONS[name].search(label(h.get('label') or '')):
            continue
        for w in af3_hub.read('skinvariables-shortcut-%swidgets.json' % h.get('window'), True)[0] or []:
            path = _filled(clean(str(w.get('path') or ''))) if isinstance(w, dict) and str(w.get('disabled', '')).lower() != 'true' else ''
            if path and c.ID not in path and not path.startswith('Stacked_') and _usable(path) and path not in seen:
                seen.add(path)
                out.append({'id': row_id(path), 'name': label(str(w.get('label') or '')), 'path': path})
    return out


def defaults():
    h = data.helper
    made = (('row_trend_m', h('trending_week', tmdb_type='movie')), ('row_trend_t', h('trending_week', tmdb_type='tv')), ('row_new', h('now_playing', tmdb_type='movie')),
            ('row_pop_m', h('popular', tmdb_type='movie')), ('row_pop_t', h('popular', tmdb_type='tv')), ('row_top_m', h('top_rated', tmdb_type='movie')),
            ('row_top_t', h('top_rated', tmdb_type='tv')))
    return [{'id': row_id(p), 'name': c.T(k), 'hub': '', 'path': p, 'below': 0} for k, p in made]


def every():
    """All rows, those that are hidden too, in the user's order; new widgets of the skin come after them."""
    try:
        found = from_skin()
    except (OSError, ValueError, json.JSONDecodeError) as e:
        c.warn('widgets of the skin: %r' % e)
        found = []
    if len(found) < 3:
        have = {r['id'] for r in found}
        found += [r for r in defaults() if r['id'] not in have]
    p = c.prefs()
    place = {k: i for i, k in enumerate(p['order'])}
    found.sort(key=lambda r: place.get(r['id'], len(place)))
    for r in found:
        r['off'] = r['id'] in p['hidden']
    return found


def library_rows(tab):
    """[(title, address)] of a tab of the library."""
    T, h = c.T, data.helper
    both = (('movie', T('movies'), 'movies'), ('tv', T('tvshows'), 'tvshows'))
    out = []
    for kind, name, node in both:
        if tab not in ('all', node, 'history'):
            continue
        add = lambda what, path: out.append(('%s|%s' % (what, name), path))
        if tab == 'history':
            add(T('history'), h('trakt_history', tmdb_type=kind))
            add(T('watched'), h('trakt_mostwatched', tmdb_type=kind))
            continue
        add(T('watchlist'), h('trakt_watchlist', tmdb_type=kind))
        add(T('favourites'), h('trakt_favorites', tmdb_type=kind))
        add(T('owned'), h('trakt_collection', tmdb_type=kind))
        add(T('kodi_lib'), 'videodb://%s/titles/' % node)
    return out
