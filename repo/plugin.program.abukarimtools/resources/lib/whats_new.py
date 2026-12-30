# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""whats_new.py - ABUKARIM TOOLS (4.8.61)

"What's New" screen: after AB Tools updates, the first time the user opens
the add-on (a tap on it - not a widget, a service run or a RunPlugin from
somewhere else) it shows what changed in the last 10 versions, then the
add-on opens as usual. Shown once per update.

The text is resources/whats_new.json - the final result of each release
(or run of releases), not the in-between fixes that changelog.txt keeps.
English or Arabic follows Kodi's language. The text scrolls by itself;
Up / Down scroll it by hand, OK or Back closes it.

A fresh install (no addon_data yet) does not show it, it only records the
version; a box updated from a version before 4.8.61 has addon_data but no
record, so it sees the screen.

4.12.105: it also comes up by itself right after an update (the service,
auto_show) - no need to open the add-on. It waits for a quiet screen: nothing
playing, no dialog or busy spinner up, no screensaver, the patch run of the
update and its skin reload done. After an update it shows only the versions
that are new since the one last seen (the menu entry still shows the last 10).
"""
import json
import os

import xbmc
import xbmcgui

from resources.lib import paths
from resources.lib.i18n import T

SEEN = os.path.join(paths.PROFILE, 'whats_new_seen.txt')
DATA = os.path.join(paths.ADDON_PATH, 'resources', 'whats_new.json')
XML = 'abk_whatsnew.xml'
LAST = 10                       # versions shown
S_TITLE, S_HINT = 32218, 32219
_OPEN = 'abk.whatsnew.open'      # Home window: the screen is up (service and plugin share it)


def _log(msg):
    xbmc.log('[AB Tools What\'s New] %s' % msg, xbmc.LOGINFO)


def _version():
    import xbmcaddon
    return xbmcaddon.Addon(paths.ADDON_ID).getAddonInfo('version')


def _vt(v):
    out = []
    for part in str(v or '0').split('.'):
        digits = ''.join(c for c in part if c.isdigit())
        out.append(int(digits or 0))
    return tuple(out)


def _read_seen():
    try:
        with open(SEEN, 'r') as f:
            return f.read().strip() or None
    except Exception:
        return None


def _write_seen(v):
    try:
        os.makedirs(paths.PROFILE, exist_ok=True)
        with open(SEEN, 'w') as f:
            f.write(v)
    except Exception as e:
        _log('cannot record %s: %s' % (v, e))


def _fresh_install():
    """No addon_data besides what this run may have made."""
    try:
        names = [n for n in os.listdir(paths.PROFILE) if n != os.path.basename(SEEN)]
    except Exception:
        return True
    return not names


def _arabic():
    try:
        return (xbmc.getLanguage(xbmc.ISO_639_1) or '').lower() == 'ar'
    except Exception:
        return False


def _span(entry):
    a, b = _vt(entry.get('from') or entry['v']), _vt(entry['v'])
    if a[:-1] == b[:-1] and len(a) == len(b):
        return max(1, b[-1] - a[-1] + 1)
    return 1


def entries(current=None, last=LAST):
    """The entries for the newest `last` versions up to `current`."""
    try:
        with open(DATA, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        _log('no data: %s' % e)
        return []
    cur = _vt(current) if current else None
    out, count = [], 0
    for e in data.get('entries', []):
        if cur and _vt(e.get('from') or e['v']) > cur:
            continue                    # newer than this build (never happens)
        out.append(e)
        count += _span(e)
        if count >= last:
            break
    return out


def entries_since(seen, current):
    """4.12.105: the entries that are new after version `seen` (a run whose
    last version is newer counts), the newest one when there are none."""
    items = entries(current)
    if not seen:
        return items
    newer = [e for e in items if _vt(e['v']) > _vt(seen)]
    return newer or items[:1]


def text(items, arabic):
    key = 'ar' if arabic else 'en'
    blocks = []
    for e in items:
        v = e['v'] if (e.get('from') or e['v']) == e['v'] else '%s - %s' % (e['from'], e['v'])
        lines = e.get(key) or e.get('en') or []
        blocks.append('[B][COLOR FF7FD1FF]v%s[/COLOR][/B]\n%s' % (v, '\n'.join('•  ' + l for l in lines)))
    return '\n\n'.join(blocks)


class _Window(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.props = kwargs.pop('props', {})
        super().__init__(*args, **kwargs)

    def onInit(self):
        for k, v in self.props.items():
            self.setProperty(k, v)
        self.line = 0
        self.box = None
        try:
            self.box = self.getControl(101 if self.props.get('dir') == 'rtl' else 100)
        except Exception:
            pass

    def onAction(self, action):
        aid = action.getId()
        if aid in (xbmcgui.ACTION_MOVE_UP, xbmcgui.ACTION_MOVE_DOWN,
                   xbmcgui.ACTION_PAGE_UP, xbmcgui.ACTION_PAGE_DOWN) and self.box:
            step = {xbmcgui.ACTION_MOVE_UP: -2, xbmcgui.ACTION_MOVE_DOWN: 2,
                    xbmcgui.ACTION_PAGE_UP: -10, xbmcgui.ACTION_PAGE_DOWN: 10}[aid]
            self.line = max(0, self.line + step)
            try:
                self.box.scroll(self.line)
            except Exception:
                pass
            return
        if aid in (xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_NAV_BACK,
                              xbmcgui.ACTION_SELECT_ITEM, xbmcgui.ACTION_STOP):
            self.close()

    def onClick(self, control_id):
        self.close()


def _skin_loaded():
    """5.2.94: False while Kodi has no skin (it unloads the skin for as long as
    a skin update is being installed). A window made then has nothing behind it
    and doModal() crashes Kodi (crashlog 2026-12-23 18:49). The label is empty
    only without a skin; the window id is no use, Kodi keeps the last one."""
    try:
        return bool(xbmc.getInfoLabel('Skin.AspectRatio'))
    except Exception:
        return False


def show(version=None, since=None):
    if not _skin_loaded():
        return False
    version = version or _version()
    items = entries_since(since, version) if since else entries(version)
    if not items:
        return False
    home = xbmcgui.Window(10000)
    if home.getProperty(_OPEN):
        return False                    # already up (service and plugin at once)
    home.setProperty(_OPEN, '1')
    arabic = _arabic()
    props = {'title': T(S_TITLE), 'version': 'v' + version, 'hint': T(S_HINT),
             'text': text(items, arabic), 'dir': 'rtl' if arabic else 'ltr'}
    try:
        dlg = _Window(XML, paths.ADDON_PATH, 'Default', '1080i', props=props)
        dlg.doModal()
        del dlg
    finally:
        home.clearProperty(_OPEN)
    return True


def maybe_show():
    """Call when the user opened the add-on. Shows the screen once after an
    update; never raises."""
    try:
        if not _skin_loaded():
            return False                # not recorded: it is told later
        cur = _version()
        seen = _read_seen()
        if seen == cur:
            return False
        if seen is None and _fresh_install():
            _write_seen(cur)
            return False
        if seen and _vt(seen) > _vt(cur):
            _write_seen(cur)            # downgrade: nothing new to tell
            return False
        _write_seen(cur)                # recorded first: a crash in the window never repeats it
        _log('updated %s -> %s' % (seen or '?', cur))
        return show(cur, since=seen)
    except Exception as e:
        _log('failed: %s' % e)
        return False


def pending():
    """True when this version has not been shown yet (an update to tell)."""
    try:
        cur = _version()
        seen = _read_seen()
        if seen == cur:
            return False
        if seen is None and _fresh_install():
            return False
        return not (seen and _vt(seen) > _vt(cur))
    except Exception:
        return False


# a dialog, busy spinner, screensaver, playback or the start-up screen keeps it waiting
_BUSY = ('Player.HasMedia | System.HasActiveModalDialog | System.ScreenSaverActive'
         ' | Window.IsVisible(busydialog) | Window.IsVisible(busydialognocancel)'
         ' | Window.IsVisible(extendedprogressdialog) | Window.IsActive(startup)'
         ' | Window.IsActive(fullscreenvideo) | Window.IsActive(visualisation)'
         ' | Window.IsActive(slideshow) | Window.IsActive(screencalibration)'
         ' | !String.IsEmpty(Window(Home).Property(%s))' % _OPEN)
QUIET_SECONDS = 4               # the screen must stay quiet this long
FIRST_LOOK = 15                 # after boot: the update's patch pass goes first
PATCH_WAIT = 120                # longest wait for the patch run / skin reload


def _quiet(waited=0):
    if not _skin_loaded():
        return False            # a skin update is being installed
    if xbmc.getCondVisibility(_BUSY):
        return False
    if waited >= PATCH_WAIT:
        return True             # a reload marker left behind never blocks it
    try:
        from resources.lib import patcher
        if patcher.patch_run_active() or os.path.exists(patcher._SKIN_RELOAD_MARKER):
            return False        # the update's patches / skin reload would close the screen
    except Exception:
        pass
    return True


def auto_show(monitor):
    """Service, 4.12.105: show What's New by itself after an update, once the
    screen is quiet. Waits as long as the session lasts; a restart before
    then shows it on the next start (it is recorded only when shown)."""
    if not pending():
        return
    _log('update to tell - waiting for a quiet screen')
    if monitor.waitForAbort(FIRST_LOOK):
        return
    calm, waited = 0, 0
    while not monitor.abortRequested():
        if not pending():
            return              # opened from the add-on meanwhile
        calm = calm + 1 if _quiet(waited) else 0
        waited += 1
        if calm >= QUIET_SECONDS:
            maybe_show()
            return
        if monitor.waitForAbort(1):
            return
