# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""A Live TV tab in Arctic Fuse 3, made only of the skin's own shortcuts.

Nothing in the skin is changed: the tab is one of AF3's own hubs (1107, Live TV, when it is free), and what it
shows are skinvariables' menu files, the ones AF3's own shortcut editor writes. What was there before is kept in
af3.json and comes back with "remove". It runs only when you ask for it."""
import json
import os
import time
import uuid

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import common as c, store

SKIN = 'skin.arctic.fuse.3'
SKINVARS = 'script.skinvariables'
HUBS = 'skinvariables-shortcut-hubs.json'
STATE = 'af3.json'
ICON = 'special://skin/extras/icons/%s.png'
PREFER = ('1107', '1106', '1104', '1103', '1109', '1102', '1101')


def _path(reload_on='', **kw):
    link = c.url(**kw)
    return link + ('&reload=$INFO[Window(Home).Property(ABLive.Reload.%s)]' % reload_on if reload_on else '')


def _yt():
    return xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)')


def rows():
    """Every row the tab can have: (string id, icon, path, style, on by default)."""
    kinds = {r['kind'] for r in store.rows('SELECT DISTINCT kind FROM vod')}
    out = [(30100, 'heart', _path('Live', action='favs', widget=1), 'Square', True),
           (30106, 'football', _path('Sports', action='games', widget=1), 'Landscape', True),
           (30105, 'livetv', _path('Live', action='now', widget=1), 'Landscape', True),
           (30102, 'recent', _path('Live', action='recent', widget=1), 'Square', True),
           (30147, 'film', _path('Live', action='now', kind='movies', widget=1), 'Landscape', False),
           (30103, 'layer-group', _path(action='groups', widget=1), 'Square', True)]
    if 'movie' in kinds:
        out += [(30144, 'film', _path('Vod', action='vod', kind='movie', sort='added', widget=1), 'Poster', True),
                (30145, 'star', _path('Vod', action='vod', kind='movie', sort='rating', widget=1), 'Poster', False)]
    if 'series' in kinds:
        out.append((30146, 'tv', _path('Vod', action='vod', kind='series', sort='added', widget=1), 'Poster', True))
    out.append((30107, 'football', _path(action='leagues', widget=1), 'Square', False))
    return out


def submenu():
    """The tab's side menu: every part of the add-on one press away."""
    kinds = {r['kind'] for r in store.rows('SELECT DISTINCT kind FROM vod')}
    out = [(sid, icon, 'RunScript(%s,tab=%s)' % (c.ID, tab), '') for sid, icon, tab in
           ((30400, 'tvguide', 'guide'), (30401, 'livetv', 'channels'), (30402, 'football', 'sports'))]
    if kinds:
        out.append((30403, 'film', 'RunScript(%s,tab=vod)' % c.ID, ''))
    out += [(30104, 'search', _path(action='search'), 'videos'), (30100, 'heart', _path(action='favs'), 'videos'), (30107, 'calendar', _path(action='leagues'), 'videos')]
    if _yt():
        out.append((30148, 'youtube', 'RunScript(plugin.video.youtube)', ''))
    out.append((30113, 'settings', _path(action='setup'), 'videos'))
    return out


# ---- the files --------------------------------------------------------------

def _guid():
    return 'guid-' + uuid.uuid4().hex[:8]


def folder():
    user = xbmc.getInfoLabel('Skin.String(SkinVariables.SkinUser)')
    return xbmcvfs.translatePath('special://profile/addon_data/%s/nodes/%s%s/' % (SKINVARS, SKIN, '-' + user if user else ''))


def _read(name):
    """(what the file holds, True when it is the user's own copy rather than the skin's default)."""
    for root, own in ((folder(), True), (xbmcvfs.translatePath('special://skin/shortcuts/'), False)):
        try:
            with open(os.path.join(root, name), 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, list):
                return data, own
        except (OSError, ValueError):
            continue
    return None, False


def _write(name, data):
    os.makedirs(folder(), exist_ok=True)
    target = os.path.join(folder(), name)
    with open(target + '.part', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=True)
    os.replace(target + '.part', target)


def _file(window, what):
    return 'skinvariables-shortcut-%s%s.json' % (window, what)


def _put_back(name, saved):
    if saved is None:                       # there was no copy of the user's own: the skin's default counts again
        try:
            os.remove(os.path.join(folder(), name))
        except OSError:
            pass
    else:
        _write(name, saved)


def _skin_string(key):
    return xbmc.getInfoLabel('Skin.String(%s)' % key)


def _set(key, value):
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (key, value) if value else 'Skin.Reset(%s)' % key, True)


def _rebuild():
    """The skin's own build list, so it runs exactly when and how AF3 would run it itself."""
    _set('Shortcuts.RebuildDateTime', time.strftime('%Y-%m-%d %H:%M:%S'))
    xbmc.executebuiltin('RunScript(%s,run_executebuiltin=special://skin/shortcuts/skinvariables-build-templates.json,use_rules=True)' % SKINVARS)


def _ready():
    if xbmc.getSkinDir() != SKIN:
        xbmcgui.Dialog().ok('AB Live', c.T(30210))
        return False
    return True


def _off(hub):
    return str(hub.get('disabled', '')).strip().lower() == 'true'


def _hub(hubs, window):
    return next((h for h in hubs if isinstance(h, dict) and str(h.get('window')) == window), None)


# ---- what the menu does -----------------------------------------------------

def menu():
    if not _ready():
        return
    state = c.read_json(STATE, {})
    options = [c.T(30211 if state.get('window') else 30212)]
    if state.get('window'):
        options.append(c.T(30213))
    pick = xbmcgui.Dialog().select(c.T(30160), options)
    if pick == 0:
        install()
    elif pick == 1:
        remove()


def install():
    if not _ready():
        return
    hubs, own = _read(HUBS)
    if not hubs:
        xbmcgui.Dialog().ok('AB Live', c.T(30214))
        return
    state = c.read_json(STATE, {})
    window = state.get('window')
    if not window:
        free = [w for w in PREFER if _hub(hubs, w) and _off(_hub(hubs, w))]
        window = free[0] if free else None
    if not window:                          # every tab is in use: let the user say which one goes
        used = [w for w in PREFER if _hub(hubs, w)]
        names = [xbmc.getInfoLabel(_hub(hubs, w)['label']) if _hub(hubs, w).get('label', '').startswith('$') else _hub(hubs, w).get('label', w) for w in used]
        pick = xbmcgui.Dialog().select(c.T(30215), names)
        if pick < 0:
            return
        window = used[pick]
    every = rows()
    widgets_file, submenu_file = _file(window, 'widgets'), _file(window, 'submenu')
    now_there, _own = _read(widgets_file)
    ours = {w.get('path'): w for w in now_there or [] if isinstance(w, dict) and str(w.get('path', '')).startswith(c.BASE)}
    chosen = [i for i, r in enumerate(every) if (r[2] in ours if state.get('window') and ours else r[4])]
    picks = xbmcgui.Dialog().multiselect(c.T(30216), [c.T(r[0]) for r in every], preselect=chosen)
    if not picks:
        return

    if not state.get('window'):
        saved = {'window': window, 'at': int(time.time()), 'hub': dict(_hub(hubs, window)), 'hubs_own': own,
                 'type': _skin_string('HomeSwitcher.%s.Type' % window), 'mode': _skin_string('HomeSwitcher.%s.Mode' % window)}
        for what, name in (('widgets', widgets_file), ('submenu', submenu_file)):
            data, mine = _read(name)
            saved[what] = data if mine else None
        c.write_json(STATE, saved)

    # rows you kept stay as you left them (name, style, order); new ones go after them
    want = {every[i][2]: every[i] for i in picks}
    kept = [w for w in now_there or [] if isinstance(w, dict) and w.get('path') in want] if state.get('window') else []
    have = {w['path'] for w in kept}
    others = [w for w in now_there or [] if isinstance(w, dict) and w.get('path') and not str(w['path']).startswith(c.BASE)] if state.get('window') else []
    _write(widgets_file, kept + [{'label': c.T(r[0]), 'icon': ICON % r[1], 'path': r[2], 'target': 'videos', 'guid': _guid(),
                                  'widget_style': r[3]} for p, r in want.items() if p not in have] + others)
    _write(submenu_file, [{'label': c.T(sid), 'icon': ICON % icon, 'path': path, 'target': target, 'guid': _guid()}
                          for sid, icon, path, target in submenu()])
    hub = _hub(hubs, window)
    fresh = not state.get('window')
    hub.update(disabled='')
    if fresh:
        hub.update(label=c.T(30217), icon=ICON % 'livetv', path='', target='')
    hub.setdefault('guid', _guid())
    _write(HUBS, hubs)
    _set('HomeSwitcher.%s.Type' % window, 'Custom')     # 1107 is Kodi's PVR page unless it is told otherwise
    if fresh:
        _set('HomeSwitcher.%s.Mode' % window, 'Standard')
    c.touch()
    _rebuild()
    c.log('AF3 tab on hub %s with %d rows' % (window, len(picks)))
    c.notify(c.T(30218), ms=6000)


def freshen():
    """The tab of an earlier version: its side menu now opens the app. Rows stay as they are."""
    window = c.read_json(STATE, {}).get('window')
    if window and _ready():
        _write(_file(window, 'submenu'), [{'label': c.T(sid), 'icon': ICON % icon, 'path': path, 'target': target, 'guid': _guid()}
                                          for sid, icon, path, target in submenu()])
        _rebuild()
        c.notify(c.T(30218), ms=6000)


def remove():
    state = c.read_json(STATE, {})
    window = state.get('window')
    if not window or not _ready() or not xbmcgui.Dialog().yesno('AB Live', c.T(30219)):
        return
    hubs, _own = _read(HUBS)
    for i, h in enumerate(hubs or []):
        if str(h.get('window')) == window:
            hubs[i] = state['hub']
    if hubs:
        _write(HUBS, hubs)
    _put_back(_file(window, 'widgets'), state.get('widgets'))
    _put_back(_file(window, 'submenu'), state.get('submenu'))
    _set('HomeSwitcher.%s.Type' % window, state.get('type'))
    _set('HomeSwitcher.%s.Mode' % window, state.get('mode'))
    c.write_json(STATE, {})
    _rebuild()
    c.notify(c.T(30220), ms=6000)
