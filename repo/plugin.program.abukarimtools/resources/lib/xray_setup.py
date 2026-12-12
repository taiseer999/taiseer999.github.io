# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""xray_setup.py - ABUKARIM TOOLS (5.1.2)

Player -> Kodi X-Ray: the whole set-up of Kodi X-Ray (script.kodi.xray,
TheGed's fork of Zewkin/kodi-xray: who is on screen, faces recognised on the
box itself) in one entry, in the order it was done by hand on the AM9
(kodi.log 2026-12-12 08:11-11:00):

    1. repository.kodi-xray   from the repository.taiseer mirror (its zip;
                              the repo itself points at theged.github.io)
    2. script.kodi.xray       from that repository, enabled, origin set
    3. settings               face engine on this device, engine updates on
    4. face engine            the add-on's own "Download face engine"
                              (RunScript(script.kodi.xray,download_engine):
                              its progress dialog, release from GitHub,
                              installed into addon_data/.../engine)
    5. X-Ray button           the add-on's own chooser (keymap.assign_key:
                              writes userdata/keymaps/xray.xml). Its service
                              already maps F4 + the remote's blue button on
                              first start; the current one is offered to keep
    6. restart                Reboot, after a yes

A step already done is skipped, so the entry also repairs a half-done set-up.
Needs a 64-bit userland (CoreELEC Amlogic-no, LibreELEC 12+, x86-64): the
engine has no build for 32-bit ARM.
"""
import importlib.util
import os
import platform
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

REPO = 'repository.kodi-xray'
ADDON = 'script.kodi.xray'
MIRROR_REPO = 'repository.taiseer'
TITLE = 'Kodi X-Ray'

_ADDONS = xbmcvfs.translatePath('special://home/addons/')
_ENGINE_VERSION = xbmcvfs.translatePath(
    'special://profile/addon_data/%s/engine/version.txt' % ADDON)
_BUSY = 'abk.xray_setup.busy'
_HOME = xbmcgui.Window(10000)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools XRaySetup] %s' % msg, level)


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------

def supported():
    """A face-engine build exists for this device (engine.engine_asset())."""
    machine = platform.machine().lower()
    if xbmc.getCondVisibility('System.Platform.Android'):
        return False
    if machine in ('x86_64', 'amd64'):
        return True
    return machine in ('aarch64', 'arm64') and \
        bool(xbmc.getCondVisibility('System.Platform.Linux'))


def _has(addon_id):
    return bool(xbmc.getCondVisibility('System.HasAddon(%s)' % addon_id))


def engine_version():
    try:
        with open(_ENGINE_VERSION, encoding='utf-8') as f:
            return f.read().strip() or None
    except OSError:
        return None


def _addon_version():
    try:
        return xbmcaddon.Addon(ADDON).getAddonInfo('version')
    except Exception:
        return ''


def mode_label():
    """Value of the entry: the add-on's version (+ engine), or Not installed."""
    if not _has(ADDON):
        return T(32687)
    ver = _addon_version()
    eng = engine_version()
    return '%s · %s' % (ver, eng) if eng else ver


# ---------------------------------------------------------------------------
# steps
# ---------------------------------------------------------------------------

def _install_repo(ap):
    if _has(REPO):
        return True
    url = ap._resolve_repo_zip(REPO)
    _log('%s <- %s' % (REPO, url))
    ok = bool(url) and ap._install_zip(url, REPO)
    if not ok:
        return False
    ap._enable(REPO)
    try:
        ap._force_origin(REPO, MIRROR_REPO)
    except Exception:
        pass
    return _has(REPO) or ap._is_local(REPO)


def _install_addon(ap):
    if not _has(ADDON):
        xbmc.executebuiltin('UpdateAddonRepos')
        try:
            ap._wait_repo_listings([REPO], timeout_ms=30000)
        except Exception:
            xbmc.sleep(3000)
        ok = False
        try:
            zip_url, ver = ap._resolve_zip_in_repo(REPO, ADDON)
        except Exception as e:
            _log('listing failed: %s' % e, xbmc.LOGWARNING)
            zip_url, ver = None, ''
        if zip_url:
            _log('%s %s <- %s' % (ADDON, ver, zip_url))
            ok = ap._install_zip(zip_url, ADDON)
        if not ok:
            _log('%s: falling back to InstallAddon' % ADDON, xbmc.LOGWARNING)
            ok = ap._kodi_install(ADDON)
        if not ok and not ap._is_local(ADDON):
            return False
    ap._enable(ADDON)
    try:
        ap._force_origin(ADDON, REPO)
    except Exception:
        pass
    return _has(ADDON)


def _configure():
    """The face engine on this device (the add-on's default) and its updates."""
    try:
        a = xbmcaddon.Addon(ADDON)
        if a.getSetting('engine_mode') not in ('internal', 'external'):
            a.setSetting('engine_mode', 'internal')
        if a.getSetting('engine_mode') == 'internal' and \
                a.getSetting('auto_update_engine') != 'true':
            a.setSetting('auto_update_engine', 'true')
    except Exception as e:
        _log('settings not written: %s' % e, xbmc.LOGWARNING)


def _download_engine():
    """The add-on's own download (its progress dialog). Waits for it to end."""
    if engine_version():
        return True
    try:
        if xbmcaddon.Addon(ADDON).getSetting('engine_mode') == 'external':
            return True                     # a server of their own: no engine here
    except Exception:
        pass
    xbmc.executebuiltin('RunScript(%s,download_engine)' % ADDON)
    mon = xbmc.Monitor()
    start = time.monotonic()
    seen = False
    while not mon.abortRequested():
        busy = bool(_HOME.getProperty('XRay.Downloading'))
        seen = seen or busy
        if engine_version():
            xbmc.sleep(1500)                # let its dialog close
            return True
        waited = time.monotonic() - start
        if (seen and not busy) or (not seen and waited > 30) or waited > 1200:
            break
        mon.waitForAbort(0.5)
    ok = bool(engine_version())
    _log('face engine: %s' % (engine_version() or 'not installed'))
    return ok


def _keymap_module():
    """The add-on's own keymap.py, loaded on its own (no package imports)."""
    path = os.path.join(_ADDONS, ADDON, 'resources', 'lib', 'keymap.py')
    spec = importlib.util.spec_from_file_location('abk_xray_keymap', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _choose_key():
    try:
        km = _keymap_module()
    except Exception as e:
        _log('keymap.py not loaded: %s' % e, xbmc.LOGWARNING)
        xbmc.executebuiltin('RunScript(%s,assign_key)' % ADDON)
        return
    cur = None
    for _ in range(20):                     # its service maps F4 + blue on first start
        cur = km.current_key()
        if cur:
            break
        xbmc.sleep(250)
    if cur:
        pick = xbmcgui.Dialog().select('%s - %s' % (TITLE, T(32682) % cur),
                                       [T(32683) % cur, T(32684)])
        if pick != 1:
            return
    km.assign_key()
    try:
        km.sync_key_name()
    except Exception:
        pass
    _log('X-Ray button: %s' % (km.current_key() or '-'))


# ---------------------------------------------------------------------------
# the entry
# ---------------------------------------------------------------------------

def run():
    if _HOME.getProperty(_BUSY):
        return
    if not supported():
        xbmcgui.Dialog().ok(TITLE, T(32676))
        return
    _HOME.setProperty(_BUSY, '1')
    try:
        _run()
    finally:
        _HOME.clearProperty(_BUSY)


def _run():
    from resources.lib import addon_portal as ap
    bg = xbmcgui.DialogProgressBG()
    bg.create(TITLE, T(32677))
    try:
        if not _install_repo(ap):
            bg.close()
            xbmcgui.Dialog().ok(TITLE, T(32680) % REPO)
            return
        bg.update(40, TITLE, T(32678))
        if not _install_addon(ap):
            bg.close()
            xbmcgui.Dialog().ok(TITLE, T(32680) % ADDON)
            return
        bg.update(80, TITLE, T(32678))
        _configure()
        bg.update(100, TITLE, T(32678))
    finally:
        try:
            bg.close()
        except Exception:
            pass
    if not _download_engine():
        xbmcgui.Dialog().notification(TITLE, T(32681), xbmcgui.NOTIFICATION_WARNING, 6000)
    _choose_key()
    _log('ready: %s' % mode_label())
    if xbmcgui.Dialog().yesno(TITLE, T(32685)):
        xbmc.executebuiltin('Reboot')
    else:
        xbmc.executebuiltin('Container.Refresh')
