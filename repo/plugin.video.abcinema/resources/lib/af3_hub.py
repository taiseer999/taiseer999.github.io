# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""A tab in Arctic Fuse 3 that opens the app. From AB Live 2.2.3 by the same author.

Nothing in the skin is changed: the tab is one of AF3's own hubs (a hidden one when there is one), set up through
skinvariables' menu files, the ones AF3's own shortcut editor writes. What was there before is kept in af3.json
and comes back with "remove". Pressing OK on the tab is the hub's own click action; opening the app on arrival,
and going back to the tab before it when the app closes, is Tab at the end of this file (run by service.py)."""
import json
import os
import threading
import time
import uuid
import xml.etree.ElementTree as ElementTree

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import common as c

SKIN = 'skin.arctic.fuse.3'
SKINVARS = 'script.skinvariables'
HUBS = 'skinvariables-shortcut-hubs.json'
STATE = 'af3.json'
ICON = 'special://skin/extras/icons/%s.png'
PREFER = ('1106', '1107', '1104', '1103', '1109', '1102', '1101')


LAUNCH = 'RunScript(%s)' % c.ID


# ---- the files --------------------------------------------------------------

def _guid():
    return 'guid-' + uuid.uuid4().hex[:8]


def stored(key):
    """A setting of the skin from its file. Asked for by its name, Kodi can answer with another one's value once the
    skin was reloaded: it remembers the settings by their place. None when the file does not have it."""
    try:
        root = ElementTree.parse(xbmcvfs.translatePath('special://profile/addon_data/%s/settings.xml' % SKIN)).getroot()
    except (OSError, ElementTree.ParseError):
        return None
    have = {x.get('id') or '': x.text or '' for x in root.iter('setting')}
    return have.get(key, next((v for k, v in have.items() if k.lower() == key.lower()), None))


def switched(key):
    got = stored(key)
    return got == 'true' if got is not None else xbmc.getCondVisibility('Skin.HasSetting(%s)' % key)


def folder():
    user = stored('SkinVariables.SkinUser')
    if user is None:
        user = xbmc.getInfoLabel('Skin.String(SkinVariables.SkinUser)')
    return xbmcvfs.translatePath('special://profile/addon_data/%s/nodes/%s%s/' % (SKINVARS, SKIN, '-' + user if user else ''))


def _kept():
    """AB Tools' "AB Cinema Home": the menu in use is a bare one, the user's own menus are kept beside it.
    Their folder while it is so, else ''."""
    root = os.path.join(folder(), 'abk_cinema')
    try:
        with open(os.path.join(root, 'state.json'), 'r', encoding='utf-8') as f:
            state = json.load(f)
    except (OSError, ValueError):
        return ''
    if not isinstance(state, dict) or not state.get('on'):
        return ''
    return os.path.join(root, 'off') if state.get('place') != 'off' else folder()


def loading():
    """The skin was (re)loaded a moment ago: Arctic Fuse 3 walks through its hubs then and ends on Home. A window
    opened meanwhile would be left behind underneath."""
    return xbmc.getSkinDir() == SKIN and xbmc.getCondVisibility(
        '!String.IsEmpty(Window(1198).Property(SplashIsVisible)) | !String.IsEmpty(Window(Home).Property(ABK.ShortcutsBuilding))')


def to_come():
    """AB Tools still has a build of the menus or a reload of the skin to do."""
    root = xbmcvfs.translatePath('special://profile/addon_data/plugin.program.abukarimtools/')
    return any(os.path.exists(root + n) for n in ('skin_reload.pending', 'skinvariables_build.reload'))     # a build it only holds for later changes nothing


def is_home():
    """AB Cinema stands in for all widgets of the skin."""
    return bool(_kept())


def read(name, own_menus=False):
    """(what the file holds, True when it is the user's own copy rather than the skin's default).
    own_menus: the menus with the user's widgets, also while the bare ones are in use."""
    here = 'special://skin/' if xbmc.getSkinDir() == SKIN else 'special://home/addons/%s/' % SKIN      # its defaults count under another skin too
    for root, own in ((own_menus and _kept() or folder(), True), (xbmcvfs.translatePath(here + 'shortcuts/'), False)):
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
    """The skin's own build list, so it runs exactly when and how AF3 would run it itself. It reloads the skin, and a
    window of ours that is open then loses its lists: while the app is open it has to wait. Tab does it afterwards."""
    if c.home().getProperty('ABCinema.App'):
        state = c.read_json(STATE, {})
        state['rebuild'] = 1
        c.write_json(STATE, state)
        return
    _set('Shortcuts.RebuildDateTime', time.strftime('%Y-%m-%d %H:%M:%S'))
    xbmc.executebuiltin('RunScript(%s,run_executebuiltin=special://skin/shortcuts/skinvariables-build-templates.json,use_rules=True)' % SKINVARS)


def _ready():
    if xbmc.getSkinDir() != SKIN:
        xbmcgui.Dialog().ok(c.NAME, c.T('af3_only'))
        return False
    return True


def off(hub):
    return str(hub.get('disabled', '')).strip().lower() == 'true'


def _hub(hubs, window):
    return next((h for h in hubs if isinstance(h, dict) and str(h.get('window')) == window), None)


# ---- what the menu does -----------------------------------------------------

def active():
    """The tab is there and still opens the app: another tool may have set the menu anew since."""
    return bool(_window())


def _window():
    """The hub that opens the app now, '' for none: ours, or the one of AB Tools' "AB Cinema Home"."""
    if xbmc.getSkinDir() != SKIN:
        return ''
    hubs = read(HUBS)[0] or []
    if is_home():
        hub = next((h for h in hubs if isinstance(h, dict) and not off(h) and c.ID in str(h.get('path'))), None)
        return str(hub.get('window')) if hub else ''
    state = c.read_json(STATE, {})
    hub = _hub(hubs, state.get('window')) if state.get('window') and state.get('opens') == 'app' else None
    return state['window'] if hub and not off(hub) and c.ID in str(hub.get('path')) else ''


def install():
    if not _ready():
        return
    if is_home():                           # AB Tools has the menu: nothing of it is changed from here
        return _tell('af3_home')
    hubs, own = read(HUBS)
    if not hubs:
        xbmcgui.Dialog().ok(c.NAME, c.T('af3_nomenu'))
        return
    state = c.read_json(STATE, {})
    window = state.get('window')
    if not window:
        free = [w for w in PREFER if _hub(hubs, w) and off(_hub(hubs, w))]
        window = free[0] if free else None
    if not window:                          # every tab is in use: let the user say which one goes
        used = [w for w in PREFER if _hub(hubs, w)]
        names = [xbmc.getInfoLabel(_hub(hubs, w)['label']) if _hub(hubs, w).get('label', '').startswith('$') else _hub(hubs, w).get('label', w) for w in used]
        pick = xbmcgui.Dialog().select(c.T('af3_which'), names)
        if pick < 0:
            return
        window = used[pick]
    widgets_file, submenu_file = _file(window, 'widgets'), _file(window, 'submenu')

    if not state.get('window'):
        saved = {'window': window, 'at': int(time.time()), 'hub': dict(_hub(hubs, window)), 'hubs_own': own,
                 'type': _skin_string('HomeSwitcher.%s.Type' % window), 'mode': _skin_string('HomeSwitcher.%s.Mode' % window)}
        for what, name in (('widgets', widgets_file), ('submenu', submenu_file)):
            data, mine = read(name)
            saved[what] = data if mine else None
        c.write_json(STATE, saved)

    _to_app(hubs, window, name=c.ID not in str(_hub(hubs, window).get('path')))
    c.log('AF3 tab on hub %s opens the app' % window)
    _tell('af3_done')


def _tell(text):
    c.notify(c.T('af3_later' if c.home().getProperty('ABCinema.App') else text), ms=6000)


def _to_app(hubs, window, name):
    """The hub opens the app and holds nothing else. Rows you put there yourself are left alone."""
    for what in ('widgets', 'submenu'):
        there, _own = read(_file(window, what))
        yours = [w for w in there or [] if isinstance(w, dict) and w.get('path') and c.ID not in str(w['path'])] if not name else []
        _write(_file(window, what), yours)
    hub = _hub(hubs, window)
    if name:
        hub.update(label=c.NAME, icon='special://home/addons/%s/resources/media/tab.png' % c.ID)
    hub.update(disabled='', path=LAUNCH, target='')
    hub.setdefault('guid', _guid())
    _write(HUBS, hubs)
    _set('HomeSwitcher.%s.Type' % window, 'Custom')     # 1106 and 1107 are pages of the skin's own unless told otherwise
    _set('HomeSwitcher.%s.Mode' % window, 'Standard')
    state = c.read_json(STATE, {})
    state['opens'] = 'app'
    c.write_json(STATE, state)
    _rebuild()


def remove():
    state = c.read_json(STATE, {})
    if is_home():
        return _tell('af3_home')
    window = state.get('window')
    if not window or not _ready():
        return
    hubs, _own = read(HUBS)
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
    _tell('af3_gone')


# ---- arriving at the tab opens the app ---------------------------------------

HOME = 10000
TABS = tuple(range(11101, 11110)) + (11975, 11976)      # AF3's hubs, and the two that AB Tools adds


class Tab(threading.Thread):
    """Looks at which window is open. It opens the app once per arrival, and never because of its own return."""

    def __init__(self, monitor):
        super().__init__(daemon=True)
        self.monitor = monitor
        self.ours, self.read_at, self.wait = 0, 0, 1
        self.last, self.back = HOME, HOME
        self.since, self.away, self.opened = 0, 0, False

    def run(self):
        while not self.monitor.waitForAbort(.15 if self.ours else 1):
            try:
                self.look(time.time())
            except Exception as e:
                c.warn('AF3 tab: %r' % e)

    def look(self, now):
        if now - self.read_at > 2:
            self.read_at = now
            state = c.read_json(STATE, {}) if xbmc.getSkinDir() == SKIN else {}
            if state.get('rebuild') and not c.home().getProperty('ABCinema.App') and not self.opened and not xbmc.getCondVisibility(
                    'System.HasModalDialog | Window.IsActive(fullscreenvideo)'):
                state.pop('rebuild')
                c.write_json(STATE, state)
                c.log('AF3 tab: the app is closed, the skin builds its menus now')
                _rebuild()
            self.wait = c.prefs()['wait']
            window = _window()
            self.ours = HOME + int(window) if window else 0
        if not self.ours:
            return
        here, app = xbmcgui.getCurrentWindowId(), c.home().getProperty('ABCinema.App')
        python = 13000 <= here < 13100
        if here == self.ours:
            quiet = not xbmc.getCondVisibility('System.HasModalDialog | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)') and not loading()
            if self.opened:
                if app or not quiet:
                    self.away = 0
                elif not self.away:
                    self.away = now
                elif now - self.away > .3:      # the app is closed for good: nothing to see here, go back
                    self.opened, self.away = False, 0
                    back = 'Home' if self.back == HOME else str(self.back - HOME)
                    xbmc.executebuiltin('ReplaceWindow(%s)' % back)
            elif self.last != here and not 13000 <= self.last < 13100:
                self.since = now
            elif self.since and now - self.since >= self.wait and quiet:
                self.since = 0
                xbmc.executebuiltin(LAUNCH)
            elif app == 'app' and not self.since:       # OK on the tab got there first
                self.opened = True
        else:
            self.since = self.away = 0
            if python and app == 'app':
                self.opened = True
            elif here == HOME or here in TABS:
                self.back, self.opened = here, False
        self.last = here
