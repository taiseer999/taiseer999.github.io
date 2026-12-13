# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
moonrise_from_af3.py - ABUKARIM TOOLS (5.2.2)

"Moonrise: Widgets from AF3". Builds the Home rows and the own main-menu
items of the Moonrise skin (CE-Repo/skin.moonrise) from the Arctic Fuse 3
menu this box already has - the same idea as lucent_from_af3.py:

  AF3 (script.skinvariables nodes)               Moonrise
  skinvariables-shortcut-homewidgets.json    ->  custom rows (Skin.String
  skinvariables-shortcut-<window>widgets.json    CustomRow.<n>.*), max 18
  skinvariables-shortcut-hubs.json           ->  own menu items (script.
  skinvariables-shortcut-<window>submenu.json    skinvariables node
                                                 skin.moonrise/custommenu)

Moonrise has one Home page, so the rows are the home widgets first, then the
widgets of every enabled hub in hub order; a label that repeats gets its
hub's name in front. Moonrise shows a row as posters or landscape: AF3's
Landscape / Gatefold / Square / Wide styles -> landscape, everything else ->
posters. Left out: hidden rows, AF3's Stacked Folder rows (they follow the
row above them), and paths that are skin expressions ($INFO / $VAR), which a
skin string would hand to the add-on as text. A special://skin/ path (AF3's
own smart playlists) points to the AF3 folder instead, so it still works.

A hub becomes a menu item that opens a folder: the hub's own path when it is
one, otherwise its TMDb Helper "Browse" entry, otherwise the first entry of
its sub-menu, otherwise its first widget. AF3's Live TV hub turns on
Moonrise's own Live TV item instead.

The values are written as Moonrise's own scripts write them (scripts/
moonrise_slots.py): skin strings and the shortcut file, then the skin's
rowsgen.py builds the row slots and reloads the skin once when their number
changed. Moonrise must be the active skin (skin strings belong to it).
"""
import json
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

MOONRISE = 'skin.moonrise'
AF3 = 'skin.arctic.fuse.3'
# 5.2.3: script.skinvariables keeps AF3's menu in its own nodes folder; the
# skin's addon_data is where older builds had it - read the first that has it
AF3_DATA = ('special://profile/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/',
            'special://profile/addon_data/skin.arctic.fuse.3/')
AF3_HOME = 'special://home/addons/%s/' % AF3
TITLE = 'ABUKARIM TOOLS'
NROWS = 18                                       # Moonrise: CustomRow 1-18
ROW_FIELDS = ('Path', 'Label', 'Target', 'Icon', 'Addon', 'Art', 'Hidden')
LAND = ('landscape', 'gatefold', 'square', 'wide', 'episode', 'thumb')
CMENU_DIR = 'special://profile/addon_data/script.skinvariables/nodes/%s/' % MOONRISE
CMENU_FILE = 'skinvariables-shortcut-custommenu.json'
CMENU_PROP = 'SkinVariables.ShortcutsNode.%s-%s' % (MOONRISE, CMENU_FILE)
CMENU_RELOAD = 'SkinVariables.ShortcutsNode.Reload'
CMENU_COUNT = 'moonrise.cmenu.n'
LIVETV_HUB = '1107'
# AF3's TMDbHelper refresh token ($INFO is not parsed again from a skin string)
_RELOAD = re.compile(r'&?reload=\$INFO\[[^\]]*\]')
_SKINEXPR = re.compile(r'\$(INFO|VAR|EXP|ESCINFO|ESCVAR|PARAM|LOCALIZE|NUMBER|ADDON)\[')
# AF3's own windows (hubs, its pages): nothing behind them in Moonrise
_AF3_WINDOW = re.compile(r'(?i)^\s*activatewindow\(\s*11\d\d\s*[,)]')


def _log(msg):
    xbmc.log('[AbukarimTools MoonriseFromAF3] %s' % msg, xbmc.LOGINFO)


def _load(name):
    for folder in AF3_DATA:
        path = xbmcvfs.translatePath(folder + 'skinvariables-shortcut-%s.json' % name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            xbmc.log('[AbukarimTools MoonriseFromAF3] %s: %s' % (path, e), xbmc.LOGWARNING)
            continue
        if isinstance(data, list):
            return [i for i in data if isinstance(i, dict)]
    return []


def _label(text):
    text = text or ''
    m = re.fullmatch(r'\$LOCALIZE\[(\d+)\]', text.strip())
    if m:
        text = xbmc.getLocalizedString(int(m.group(1))) or text
    text = re.sub(r'\$LOCALIZE\[(\d+)\]', lambda g: xbmc.getLocalizedString(int(g.group(1))), text)
    return re.sub(r'\[/?(COLOR|B|I|UPPERCASE|LOWERCASE|CAPITALIZE)[^\]]*\]', '', text).strip()


def _hidden(item):
    return str(item.get('disabled', '')).lower() == 'true' or bool(item.get('abk_hidden'))


def _fix_path(path):
    """Usable path for Moonrise, or '' when it cannot be carried over."""
    path = _RELOAD.sub('', (path or '').strip()).replace('?&', '?')
    if path.endswith('?'):
        path = path[:-1]
    if not path or path == 'Stacked_Folder' or _SKINEXPR.search(path):
        return ''
    if path.lower().startswith('special://skin/'):       # AF3's own playlists / nodes
        path = AF3_HOME + path[len('special://skin/'):]
        if not xbmcvfs.exists(path):
            return ''
    return path


def addon_of(path):
    """The add-on behind a path (Moonrise's moonrise_slots.addon_of)."""
    m = re.search(r'plugin://([^/?"\s,)]+)', path or '')
    if m:
        return m.group(1)
    m = re.match(r'(?is)\s*run(?:addon|script)\(\s*"?([^",)/\s]+)/?"?\s*[,)]', path or '')
    if m and m.group(1) != 'script.skinvariables' and not re.search(r'[/:]', m.group(1)):
        return m.group(1)
    return ''


def _row(item, hub=''):
    """A Moonrise row from an AF3 widget, (row, None) or (None, reason)."""
    if _hidden(item):
        return None, None                            # hidden in AF3: hidden here too, silently
    raw = (item.get('path') or '').strip()
    if raw == 'Stacked_Folder':
        return None, None                            # follows the row above: nothing to follow here
    path = _fix_path(raw)
    label = _label(item.get('label')) or raw
    if not path or '://' not in path:
        return None, label
    style = (item.get('widget_style') or '').lower()
    return {'Path': path, 'Label': label, 'Target': item.get('target') or '',
            'Icon': '', 'Addon': addon_of(path),
            'Art': 'landscape' if style in LAND else 'poster', 'Hidden': '',
            '_hub': hub}, None


def _hub_action(hub, window):
    """(path, target) a hub opens in Moonrise, or ('', '')."""
    own = _fix_path(hub.get('path'))
    if own and '://' in own:
        return own, hub.get('target') or 'videos'
    sub = [s for s in _load('%ssubmenu' % window) if not _hidden(s)] if window else []
    folders = [(_fix_path(s.get('path')), s.get('target')) for s in sub]
    folders = [(p, t) for p, t in folders if p and '://' in p]
    for p, t in folders:                             # TMDb Helper "Browse"
        if 'info=dir_' in p:
            return p, t or 'videos'
    if folders:
        return folders[0][0], folders[0][1] or 'videos'
    for s in sub:                                    # a builtin of its own (not an AF3 window)
        p = _fix_path(s.get('path'))
        if p and '://' not in p and not _AF3_WINDOW.match(p):
            return p, ''
    for w in _load('%swidgets' % window) if window else []:
        p = _fix_path(w.get('path'))
        if not _hidden(w) and p and '://' in p:
            return p, w.get('target') or 'videos'
    return '', ''


def build():
    """(rows, menu, livetv, dropped) from the AF3 files."""
    rows, dropped, seen = [], [], set()
    home_label = T(32091)

    def add(items, hub):
        for w in items:
            row, bad = _row(w, hub)
            if bad:
                dropped.append('%s: %s' % (hub or home_label, bad))
            if not row or row['Path'] in seen:
                continue
            seen.add(row['Path'])
            rows.append(row)

    add(_load('homewidgets'), '')
    menu, livetv = [], False
    for hub in _load('hubs'):
        if _hidden(hub):
            continue
        window = str(hub.get('window') or '')
        label = _label(hub.get('label'))
        if window == LIVETV_HUB:
            livetv = True                            # Moonrise has a Live TV item of its own
            continue
        add(_load('%swidgets' % window) if window else [], label)
        path, target = _hub_action(hub, window)
        if path and label:
            menu.append({'label': label, 'icon': '', 'path': path, 'target': target or '',
                         'addon': addon_of(path)})
        elif label:
            dropped.append('%s: %s' % (T(32699), label))

    # a label already used: its hub's name in front
    count = {}
    for r in rows:
        count[r['Label']] = count.get(r['Label'], 0) + 1
    for r in rows:
        if count[r['Label']] > 1 and r['_hub']:
            r['Label'] = '%s · %s' % (r['_hub'], r['Label'])
    dropped += ['%s: %s' % (r['_hub'] or home_label, r['Label']) for r in rows[NROWS:]]
    return rows[:NROWS], menu, livetv, dropped


def _set_string(name, value):
    if value:
        # quoted, as Moonrise does: commas, brackets and quotes in a path survive
        xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (
            name, value.replace('\\', '\\\\').replace('"', '\\"')), True)
    else:
        xbmc.executebuiltin('Skin.Reset(%s)' % name, True)


def _write_rows(rows):
    for n in range(1, NROWS + 1):
        row = rows[n - 1] if n <= len(rows) else {}
        for f in ROW_FIELDS:
            _set_string('CustomRow.%d.%s' % (n, f), row.get(f, ''))


def _write_menu(items):
    folder = xbmcvfs.translatePath(CMENU_DIR)
    if not xbmcvfs.exists(CMENU_DIR):
        xbmcvfs.mkdirs(CMENU_DIR)
    with open(os.path.join(folder, CMENU_FILE), 'w', encoding='utf-8') as f:
        json.dump(items, f, indent=4, ensure_ascii=False)
    _set_string(CMENU_COUNT, str(len(items)))
    home = xbmcgui.Window(10000)
    home.clearProperty(CMENU_PROP)               # skinvariables caches the file here
    home.setProperty(CMENU_RELOAD, str(time.time()))


def run():
    if xbmc.getSkinDir() != MOONRISE:
        xbmcgui.Dialog().ok(TITLE, T(32695))         # switch to Moonrise first
        return
    if not _load('hubs') and not _load('homewidgets'):
        _log('no AF3 menu in %s' % ' / '.join(AF3_DATA))
        xbmcgui.Dialog().ok(TITLE, T(32095))         # no AF3 menu on this box
        return
    if not xbmcgui.Dialog().yesno(TITLE, T(32696)):  # replaces the rows and menu items?
        return
    try:
        rows, menu, livetv, dropped = build()
        if not rows and not menu:
            _log('AF3 menu found, but nothing to carry over')
            xbmcgui.Dialog().ok(TITLE, T(32095))
            return
        _write_rows(rows)
        _write_menu(menu)
        if livetv:
            xbmc.executebuiltin('Skin.SetBool(ShowMenu.LiveTV)', True)
        # which add-on rows can show (Home runs it too when stale)
        xbmc.executebuiltin('RunScript(special://skin/scripts/moonrise_slots.py,probe)', True)
    except Exception as e:
        _log('failed: %s' % e)
        xbmcgui.Dialog().ok(TITLE, T(32697) % e)
        return
    _log('%d rows, %d menu items, live tv %s, %d left out' % (len(rows), len(menu), livetv, len(dropped)))
    msg = T(32698) % (len(rows), len(menu))
    if dropped:
        msg += '[CR][CR]' + T(32700) + '[CR]' + '[CR]'.join(dropped[:12])
        if len(dropped) > 12:
            msg += '[CR]…'
    xbmcgui.Dialog().ok(TITLE, msg)
    # Moonrise builds as many row slots / menu pills as are used and reloads
    # itself once when that number changed - never under the AB Tools page
    try:
        from resources.lib.settings_engine import close_pages
        close_pages(xbmc.Monitor())
    except Exception as e:
        _log('close pages: %s' % e)
    xbmc.executebuiltin('RunScript(special://skin/scripts/moonrise_rowsgen.py)')


if __name__ == '__main__':
    run()
