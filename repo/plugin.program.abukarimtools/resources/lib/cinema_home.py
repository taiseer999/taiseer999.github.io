# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
cinema_home.py - ABUKARIM TOOLS (5.4.0)

Customizations > Home screen > "AB Cinema Home" (الرئيسية: AB Cinema): AB
Cinema (plugin.video.abcinema) takes the place of every widget of Arctic Fuse
3. The menu then holds Add-ons (in the place of Home), AB Cinema and Skin
settings; no hub loads a widget any more. Switched off, everything is exactly as it was.

Two whole sets of AF3's menu files (script.skinvariables nodes: the hubs menu,
and the widgets / submenu of Home and every hub) are kept in <nodes>/abk_cinema/:
    off/         the user's own menus. AB Cinema reads its rows from here.
    on/          the menus of this mode, with what the user changed in them
    state.json   {"on", "place": which set is in use, "strings": {...}}
Only one of them is in use; switching copies one out and the other in. It is
inside the nodes folder so that it travels with every backup.

The other tools (Trakt Lists, Ready Libraries, Hide Shortcuts, tabs ...) write
into the files in use. They must go on working on the user's own menus, so
they run inside lifted(): the user's set is put in place, the tool works, and
the set of this mode comes back. A menu build asked for meanwhile
(skin_rebuild.force) waits until then.

"place" is written before and after each step: a box switched off in between
is put right by boot().
"""
import contextlib
import json
import os
import re
import shutil
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
AF3_ID = 'skin.arctic.fuse.3'
CINEMA = 'plugin.video.abcinema'
NEEDS = (1, 3, 0)                     # the first AB Cinema that reads its rows from off/
NODES = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'), 'script.skinvariables', 'nodes', AF3_ID)
ROOT = os.path.join(NODES, 'abk_cinema')
STATE = os.path.join(ROOT, 'state.json')
HUBS = 'skinvariables-shortcut-hubs.json'
_FILE = re.compile(r'^skinvariables-shortcut-(?:hubs|(?:home|\d+)(?:widgets|submenu))\.json$')
WINDOWS = ('1101', '1102', '1103', '1104', '1106', '1107', '1109', '1975', '1976')
CINEMA_HUB, SETTINGS_HUB = '1109', '1103'
# modes of default.py that read or write the menu files
TOUCH = frozenset((
    'af3_shortcuts', 'trakt_hubs', 'streaming_rows', 'ready_libs', 'hide_shortcuts', 'widget_keep', 'korean_toggle',
    'dplex_toggle', 'arabic_hub', 'youtube_tab', 'dexhub_tab', 'dexhub_dexworld', 'af3_hubside', 'af3_mwhubs',
    'af3_newlook', 'menu_reconcile', 'lucent_from_af3', 'mr_from_af3', 'profile_export', 'profile_restore'))

BUSY = 'ABK.CinemaLift'               # Window(Home): a tool of another script is at work on the user's set
_LOCK = threading.RLock()
_depth = [0]
_build = [False]


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools CinemaHome] %s' % msg, level)


# ───────────────────────── files ─────────────────────────

def _load(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _dump(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.abk.part', 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=4))
    os.replace(path + '.abk.part', path)


def state():
    st = _load(STATE)
    return st if isinstance(st, dict) else {}


def _set_state(**kw):
    st = state()
    st.update(kw)
    _dump(STATE, st)
    return st


def is_on():
    return bool(state().get('on'))


def _names(folder):
    try:
        return [n for n in os.listdir(folder) if _FILE.match(n)]
    except OSError:
        return []


def _copy(source, target):
    """target holds exactly the menu files of source afterwards."""
    os.makedirs(target, exist_ok=True)
    have = _names(source)
    for n in have:
        shutil.copyfile(os.path.join(source, n), os.path.join(target, n + '.abk.part'))
        os.replace(os.path.join(target, n + '.abk.part'), os.path.join(target, n))
    for n in _names(target):
        if n not in have:
            os.remove(os.path.join(target, n))


def _own():
    """The user's menus into use."""
    if state().get('place') == 'on':
        _copy(NODES, os.path.join(ROOT, 'on'))          # with what was changed in them
    _set_state(place='>off')
    _copy(os.path.join(ROOT, 'off'), NODES)
    _set_state(place='off')


def _cinema():
    """The menus of this mode into use."""
    if state().get('place') == 'off':
        _copy(NODES, os.path.join(ROOT, 'off'))
    _set_state(place='>on')
    _copy(os.path.join(ROOT, 'on'), NODES)
    _set_state(place='on')


# ───────────────────────── the other tools ─────────────────────────

@contextlib.contextmanager
def lifted():
    """The user's own menus are in place while this is open. Does nothing while the mode is off, or inside another."""
    with _LOCK:
        home = xbmcgui.Window(10000)
        mine = False
        if not _depth[0] and is_on():
            end = time.time() + 20
            while _other(home) and time.time() < end and not xbmc.Monitor().waitForAbort(.25):
                pass
            if state().get('place') == 'on' and not _other(home):
                mine = True
        _depth[0] += 1
        kept = {}
        try:
            if mine:
                home.setProperty(BUSY, str(time.time()))
                _own()
                kept = {n: _load(os.path.join(ROOT, 'on', n)) for n in _names(os.path.join(ROOT, 'on'))}
                kept_state = state()
                _build[0] = False
            yield
        finally:
            _depth[0] -= 1
            if mine:
                try:
                    if not is_on():                     # the tool replaced the whole folder (Widgets Layout)
                        for n, data in kept.items():
                            _dump(os.path.join(ROOT, 'on', n), data)
                        _dump(STATE, dict(kept_state, on=True, place='off'))
                    _cinema()
                    _skin_strings(True)
                except Exception as e:
                    _log('the menus were not put back: %s' % e, xbmc.LOGERROR)
                home.clearProperty(BUSY)
                if _build[0]:
                    _build[0] = False
                    _rebuild()


def _other(home):
    """Another script has the user's set in place; a mark that is too old is from one that was stopped."""
    try:
        return time.time() - float(home.getProperty(BUSY) or 0) < 900
    except ValueError:
        return False


def before_build(final=False):
    """skin_rebuild.force asks: True when this build has to wait for the set of this mode."""
    if not is_on() or state().get('place') == 'on':
        return False
    if final:                                           # the last step of setup: nothing comes after it
        with _LOCK:
            _cinema()
        return False
    _build[0] = True
    return True


def begin_setup():
    """Setup works on the user's own menus from start to end; its one build (final) brings this mode back."""
    try:
        if is_on() and state().get('place') != 'off':
            with _LOCK:
                _own()
    except Exception as e:
        _log('setup: %s' % e, xbmc.LOGWARNING)


def forget():
    """A backup without this mode was written over the menus."""
    shutil.rmtree(ROOT, ignore_errors=True)


def user_file(name):
    """Where the user's own copy of a menu file is right now."""
    st = state()
    return os.path.join(ROOT, 'off', name) if st.get('on') and st.get('place') == 'on' else os.path.join(NODES, name)


# ───────────────────────── this mode's menus ─────────────────────────

def _arabic():
    from resources.lib import addon_tabs
    return addon_tabs._arabic()


def _skin_file(name):
    return _load(xbmcvfs.translatePath('special://home/addons/%s/shortcuts/%s' % (AF3_ID, name)))


def _addon_rows():
    names = ('إضافات الفيديو', 'إضافات البرامج') if _arabic() else ('Video add-ons', 'Program add-ons')
    return [{'label': label, 'path': 'addons://sources/%s/' % kind, 'icon': 'special://skin/extras/icons/addon.png', 'target': target,
             'guid': 'guid-abkaddon%d' % i, 'widget_style': 'Square', 'widget_limit': ''}
            for i, (label, kind, target) in enumerate(zip(names, ('video', 'executable'), ('videos', 'programs')))]


def _menus():
    """{file: content}"""
    hubs = _load(os.path.join(NODES, HUBS)) or _skin_file(HUBS)
    if not isinstance(hubs, list) or not hubs:
        return None
    have = {str(h.get('window')): h for h in hubs if isinstance(h, dict)}

    def entry(window, **kw):
        old = have.get(window) or {}
        out = {'label': old.get('label', ''), 'icon': old.get('icon', ''), 'path': '', 'target': '', 'window': window,
               'slot': old.get('slot') or window[-2:], 'disabled': ''}
        if old.get('guid'):
            out['guid'] = old['guid']
        out.update(kw)
        return out
    first = [
        entry(CINEMA_HUB, label='AB Cinema', icon='special://home/addons/%s/resources/media/tab.png' % CINEMA, path='RunScript(%s)' % CINEMA),
        entry(SETTINGS_HUB, label='إعدادات السكن' if _arabic() else 'Skin settings', icon='special://skin/extras/icons/skinsettings.png', path='ActivateWindow(skinsettings)')]
    used = (CINEMA_HUB, SETTINGS_HUB)
    files = {HUBS: first + [dict(h, disabled='True') for w, h in have.items() if w not in used]}
    for w in ('home',) + WINDOWS:
        files['skinvariables-shortcut-%swidgets.json' % w] = [] if w != 'home' else _addon_rows()
    for w in (CINEMA_HUB, SETTINGS_HUB):
        files['skinvariables-shortcut-%ssubmenu.json' % w] = []
    for n in _names(NODES):                             # every hub keeps its side menu
        if n not in files:
            files[n] = _load(os.path.join(NODES, n))
    return files


_ADDONS = ('Add-ons', 'الإضافات')


def _wanted():
    """{skin string: its value in this mode}. Arctic Fuse 3 cannot do without its Home, and a Home without a
    widget is a black page with the focus on nothing: it becomes the Add-ons page (_addon_rows)."""
    out = {'HomeSwitcher.Home.Type': 'Custom', 'HomeSwitcher.Home.Mode': 'Wall', 'HomeSwitcher.Home.Spotlight.Target': '',
           'HomeSwitcher.Home.Name': _ADDONS[_arabic()], 'HomeSwitcher.Home.Icon': 'special://skin/extras/icons/addon.png'}
    for w in (CINEMA_HUB, SETTINGS_HUB):
        out.update({'HomeSwitcher.%s.Type' % w: 'Custom', 'HomeSwitcher.%s.Mode' % w: 'Standard', 'HomeSwitcher.%s.Spotlight.Target' % w: ''})
    return out


def _put_string(name, value):
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (name, value) if value else 'Skin.Reset(%s)' % name, True)


def _skin_strings(on):
    """The strings of this mode. A value that is not ours is the user's, and comes back with the user's menus."""
    if xbmc.getSkinDir() != AF3_ID:
        return
    kept = state().get('strings')
    if not on:
        for k, v in (kept or {}).items():
            _put_string(k, v)
        return
    want, new = _wanted(), dict(kept or {})
    have = {k: xbmc.getInfoLabel('Skin.String(%s)' % k) for k in want}
    for k, v in have.items():
        if k not in new or (v != want[k] and v not in _ADDONS):
            new[k] = v
    if new != kept:
        _set_state(strings=new)
    for k, v in want.items():
        if have[k] != v:
            _put_string(k, v)


def _rebuild():
    try:
        from resources.lib import skin_rebuild
        skin_rebuild.force(AF3_ID)
    except Exception as e:
        _log('AF3 rebuild failed: %s' % e, xbmc.LOGWARNING)


def set_on(want):
    """(ok, changed)"""
    with _LOCK:
        if want == is_on():
            return True, False
        if want:
            files = _menus()
            if files is None:
                return False, False
            forget()
            _copy(NODES, os.path.join(ROOT, 'off'))
            for n, data in files.items():
                _dump(os.path.join(ROOT, 'on', n), data)
            _dump(STATE, {'on': True, 'place': 'off', 'at': int(time.time())})
            _skin_strings(True)
            _cinema()
        else:
            if state().get('place') != 'off':
                _own()
            _skin_strings(False)
            forget()
        _log('AB Cinema is the home: %s' % want)
    _rebuild()
    return True, True


def boot():
    """At start: an unfinished switch is finished; without AB Cinema the user's own menus come back."""
    try:
        st = state()
        if not st.get('on'):
            return
        xbmcgui.Window(10000).clearProperty(BUSY)
        if not os.path.isfile(xbmcvfs.translatePath('special://home/addons/%s/addon.xml' % CINEMA)):
            _log('AB Cinema is not there any more - the menus of before come back')
            set_on(False)
            return
        if st.get('place') != 'on':
            if st.get('place') == '>off':
                _own()
            _cinema()
            _rebuild()
        _skin_strings(True)
    except Exception as e:
        _log('boot: %s' % e, xbmc.LOGWARNING)


# ───────────────────────── menu ─────────────────────────

def _cinema_version():
    """Its version as numbers, None when it is missing or disabled."""
    try:
        text = xbmcaddon.Addon(CINEMA).getAddonInfo('version')
    except Exception:
        return None
    return tuple(int(x) for x in re.findall(r'\d+', text)[:3])


def _ready():
    """AB Cinema is there and new enough; installs it when the user agrees."""
    dialog, have = xbmcgui.Dialog(), _cinema_version()
    if have is None:
        if not dialog.yesno(TITLE, T(32986)):
            return False
        xbmc.executebuiltin('InstallAddon(%s)' % CINEMA)
        monitor, end = xbmc.Monitor(), time.time() + 180
        while have is None and time.time() < end and not monitor.waitForAbort(1):
            have = _cinema_version()
    if have is None:
        dialog.ok(TITLE, T(32405) % ('AB Cinema', CINEMA))
        return False
    if have < NEEDS:
        dialog.ok(TITLE, T(32987) % '.'.join(str(x) for x in NEEDS))
        return False
    return True


def run():
    from resources.lib import toggle_ui
    dialog, on = xbmcgui.Dialog(), is_on()
    if not os.path.isdir(xbmcvfs.translatePath('special://home/addons/%s/' % AF3_ID)):
        dialog.ok(TITLE, T(32406))
        return
    rows = [toggle_ui.item(T(32983), on, T(32984)), toggle_ui.item(T(32985), not on, T(32988))]
    got = dialog.select(T(32981), rows, preselect=0 if on else 1, useDetails=True)
    if got < 0 or (got == 0) == on or (got == 0 and not _ready()):
        return
    try:
        ok, _changed = set_on(got == 0)
    except Exception as e:
        _log('failed: %s' % e, xbmc.LOGERROR)
        ok = False
    if not ok:
        dialog.ok(TITLE, T(32990))
        return
    dialog.notification(TITLE, T(32989 if got == 0 else 32991), xbmcgui.NOTIFICATION_INFO, 4000)
