# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
betterpov_setup.py - ABUKARIM TOOLS 4.12.124

4.12.129: whenever BetterPOV (plugin.video.betterpov) is missing at boot, the
user is asked first (yes/no). Yes runs the setup below; No is remembered for
DECLINE_DAYS, then the question comes back. Nothing is asked while
repository.betterpov is not published anywhere.

The setup:

  1. repository.betterpov from repository.taiseer's mirror, then BetterPOV
     from repository.betterpov (Add-on Portal install: pinned repo, its
     dependencies, enabled, origin = repository.betterpov so it keeps
     updating from there).
  2. Runs BetterPOV's own "Import your settings from POV" and answers it
     (the same import as OK on its first-run question) - only when POV is
     installed. Its "Imported N settings" note is closed, and import.offered
     is set so BetterPOV does not ask again on its home screen.
  3. Patching > Update TMDb Helper Players, without its dialogs. BetterPOV's
     own players (resources/players/betterpov*.json) are added if the pack
     does not carry them.
  4. Restarts Kodi (ABUKARIM Wizard force close).

State in addon_data/plugin.program.abukarimtools/betterpov_setup.json:
declined_until (the No), last result. A failed install is asked again at the
next boot.
"""
import json
import os
import shutil
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

ADDON_ID = 'plugin.program.abukarimtools'
BP_ID = 'plugin.video.betterpov'
BP_NAME = 'BetterPOV'
BP_REPO = 'repository.betterpov'
POV_ID = 'plugin.video.pov'
DECLINE_DAYS = 7

_ADDONS = xbmcvfs.translatePath('special://home/addons/')
_DATA = xbmcvfs.translatePath('special://profile/addon_data/%s/' % ADDON_ID)
STATE_FILE = os.path.join(_DATA, 'betterpov_setup.json')
_SELF = xbmcvfs.translatePath('special://home/addons/%s/' % ADDON_ID)
_PLAYERS_SRC = os.path.join(_SELF, 'resources', 'players')
_PLAYER_FILES = ('betterpov.json', 'betterpov_auto.json')
# 4.12.126: where repository.betterpov's zip is looked for - every ABUKARIM
# repo listing (taiseer, Piers / KODI22, CE), then a copy shipped in AB Tools
# (resources/repos/repository.betterpov-<ver>.zip), if there is one.
_REPO_BASES = ('https://raw.githubusercontent.com/taiseer999/taiseer999.github.io/main/repo/zips/',
               'https://raw.githubusercontent.com/taiseer999/taiseer999Piers.github.io/main/repo/zips/',
               'https://raw.githubusercontent.com/taiseer999/taiseer999ce.github.io/master/repo/zips/')
_BUNDLED_REPOS = os.path.join(_SELF, 'resources', 'repos')

_RUNNING = []          # one run per session (boot thread + any manual call)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools BetterPOV] %s' % msg, level)


def _load():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f) or {}
    except Exception:
        return {}


def _save(state):
    try:
        os.makedirs(_DATA, exist_ok=True)
        tmp = STATE_FILE + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(state, f)
        os.replace(tmp, STATE_FILE)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def installed():
    return os.path.isdir(os.path.join(_ADDONS, BP_ID)) or \
        xbmc.getCondVisibility('System.HasAddon(%s)' % BP_ID)


def pending(log=True):
    """True when BetterPOV is missing and the user has not said No lately."""
    if installed():
        return False
    state = _load()
    if state.get('declined_until') and 'declined_after' not in state:
        # 4.12.130: a 4.12.129 "No" was not timed - it may be the 59 ms one
        # (a stray key), so it does not count; ask again
        state.pop('declined_until', None)
        _save(state)
        if log:
            _log('4.12.129 decline dropped (untimed, maybe a stray key) - asking again')
    left = state.get('declined_until', 0) - time.time()
    if left > 0:
        if log:
            _log('BetterPOV missing - install declined, asking again in %.1f day(s)'
                 % (left / 86400.0))
        return False
    return True


def _repo_available():
    """repository.betterpov on the box, published, or shipped in AB Tools."""
    return _repo_local() or bool(_repo_url()) or bool(_bundled_repo())


QUICK_S = 1.5         # an answer faster than this was not read - a key left over
MAX_ASKS = 3          # quick answers re-ask this many times per session


def _ask(monitor=None):
    """Yes / No. A real No (or Back) is remembered for DECLINE_DAYS.
    4.12.130: kodi.log 07:57:04.118 dialog loaded, .177 "declined" - 59 ms,
    no one reads that fast: the key that closed What's New landed on it.
    An answer under QUICK_S is not taken: wait for a quiet screen, ask again."""
    monitor = monitor or xbmc.Monitor()
    for n in range(1, MAX_ASKS + 1):
        t0 = time.monotonic()
        try:
            yes = xbmcgui.Dialog().yesno(BP_NAME, T(32514))
        except Exception as e:
            _log('question failed: %s' % e, xbmc.LOGWARNING)
            return False
        took = time.monotonic() - t0
        if took >= QUICK_S:
            break
        _log('question closed after %d ms (%s) - not read, asking again (%d/%d)'
             % (int(took * 1000), 'Yes' if yes else 'No/Back', n, MAX_ASKS), xbmc.LOGWARNING)
        if n == MAX_ASKS or monitor.waitForAbort(3) or not _wait_quiet(monitor):
            _log('no real answer - asking at the next boot')
            return False
    if not yes:
        state = _load()
        state['declined_until'] = int(time.time() + DECLINE_DAYS * 86400)
        state['declined_after'] = round(took, 1)
        _save(state)
        _log('install declined after %.1fs - asking again in %d days' % (took, DECLINE_DAYS))
    return yes


def _notify(text, ms=4000):
    try:
        xbmc.executebuiltin('Notification(%s, %s, %d)' % (BP_NAME, text.replace(',', '‚'), ms))
    except Exception:
        pass


# ───────────────────────── waits ─────────────────────────

def _first_run_lock():
    try:
        from resources.lib import patcher
        return patcher._FIRST_RUN_LOCK_FILE
    except Exception:
        return ''


def _whats_new_due():
    """What's New is shown after an update first; this question comes after it."""
    try:
        from resources.lib import whats_new
        return bool(whats_new.pending()) or xbmc.getCondVisibility(
            '!String.IsEmpty(Window(Home).Property(%s))' % whats_new._OPEN)
    except Exception:
        return False


def _wait_quiet(monitor, timeout=3600):
    """No setup running, nothing playing, no dialog up - on any screen.
    4.12.125: was "Home visible": AF3's hubs (Custom_1101_Hub...) are windows
    of their own, so a box browsing a hub waited the whole hour."""
    lock = _first_run_lock()
    waited, stable, last = 0, 0, None
    while waited < timeout:
        if lock and os.path.exists(lock):
            why = 'first-run setup'
        elif xbmc.getCondVisibility('Player.HasMedia'):
            why = 'playback'
        elif xbmc.getCondVisibility('System.HasModalDialog | System.HasActiveModalDialog | Window.IsActive(busydialog) | '
                                    'Window.IsActive(busydialognocancel) | Window.IsActive(progressdialog) | '
                                    'Window.IsActive(extendedprogressdialog)'):
            why = 'a dialog on screen'
        elif xbmc.getCondVisibility('Window.IsActive(startup) | Window.IsActive(splash)'):
            why = 'start-up screen'
        elif _whats_new_due():
            why = "What's New first"
        else:
            why = None
        if why != last:
            _log('waiting: %s' % why if why else 'screen quiet')
            last = why
        stable = 0 if why else stable + 1
        if stable >= 6:                  # 4.12.130: 6 s calm, not one key-press away
            return True
        if monitor.waitForAbort(1):
            return False
        waited += 1
    return False


def _wait_enabled(monitor, timeout=30):
    for _ in range(timeout * 2):
        if xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % BP_ID):
            return True
        if monitor.waitForAbort(0.5):
            return False
    return False


# ───────────────────────── steps ─────────────────────────

def _repo_local():
    return os.path.isdir(os.path.join(_ADDONS, BP_REPO)) or \
        xbmc.getCondVisibility('System.HasAddon(%s)' % BP_REPO)


def _repo_url():
    """repository.betterpov's zip URL: portal.json override, else the newest
    version in any ABUKARIM repo listing."""
    from resources.lib import addon_portal as ap
    override = (ap._remote_portal().get('repo_zips') or {}).get(BP_REPO)
    if override:
        return override
    for base in _REPO_BASES:
        try:
            ver = ap._addons_xml_version(ap._http_get(base + 'addons.xml'), BP_REPO)
        except Exception as e:
            _log('listing %s: %s' % (base, e), xbmc.LOGWARNING)
            continue
        if ver:
            return '%s%s/%s-%s.zip' % (base, BP_REPO, BP_REPO, ver)
    return None


def _bundled_repo():
    try:
        names = sorted(n for n in os.listdir(_BUNDLED_REPOS)
                       if n.startswith(BP_REPO + '-') and n.endswith('.zip'))
        return os.path.join(_BUNDLED_REPOS, names[-1]) if names else None
    except Exception:
        return None


def _ensure_repo():
    """repository.betterpov on the box. Returns True / False, or None when no
    copy exists anywhere (not published yet: not an attempt)."""
    if _repo_local():
        return True
    from resources.lib import addon_portal as ap
    url = _repo_url()
    if url:
        _log('repository.betterpov <- %s' % url)
        ok = ap._install_zip(url, BP_REPO)
    else:
        zpath = _bundled_repo()
        if not zpath:
            return None
        _log('repository.betterpov <- bundled %s' % os.path.basename(zpath))
        tmp = os.path.join(xbmcvfs.translatePath('special://temp/'), os.path.basename(zpath))
        try:
            shutil.copyfile(zpath, tmp)
            ok = ap._si()._extract_zip_silent(tmp)
            if ok:
                ap._wait_registered(BP_REPO)
        except Exception as e:
            _log('bundled repo failed: %s' % e, xbmc.LOGWARNING)
            ok = False
    if ok:
        ap._enable(BP_REPO)
        ap._force_origin(BP_REPO, BP_REPO)
        xbmc.executebuiltin('UpdateAddonRepos')
        ap._wait_repo_listings([BP_REPO])
    return bool(ok) and _repo_local()


def _install():
    from resources.lib import addon_portal
    try:
        results = addon_portal._install_selection([(BP_ID, BP_NAME, BP_REPO)])
        _log('install: %s' % results)
    except Exception as e:
        _log('install failed: %s' % e, xbmc.LOGERROR)
    return installed()


class _Answer(object):
    """While BetterPOV's import runs: Yes on its yes/no, OK on its result
    note. Kodi's own yes/no (11 = Yes) and OK (10) dialogs."""

    def __init__(self):
        self.stop = threading.Event()
        self.ok_seen = threading.Event()
        self.t = threading.Thread(target=self._run, name='abk-betterpov-answer', daemon=True)

    def _run(self):
        while not self.stop.is_set():
            if xbmc.getCondVisibility('Window.IsActive(yesnodialog)'):
                xbmc.executebuiltin('SendClick(yesnodialog, 11)')
                _log('import: answered Yes')
                xbmc.sleep(600)
            elif xbmc.getCondVisibility('Window.IsActive(okdialog)'):
                self.ok_seen.set()
                xbmc.sleep(1200)                       # let the note show for a moment
                xbmc.executebuiltin('SendClick(okdialog, 10)')
                xbmc.sleep(600)
                if xbmc.getCondVisibility('Window.IsActive(okdialog)'):
                    xbmc.executebuiltin('Dialog.Close(okdialog, true)')
                _log('import: result note closed')
            xbmc.sleep(150)


def _import_pov(monitor):
    if not xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % POV_ID):
        _log('POV not installed - no settings to import')
        return False
    if not _wait_enabled(monitor):
        _log('BetterPOV not enabled - import skipped', xbmc.LOGWARNING)
        return False
    _notify(T(32511))
    ans = _Answer()
    ans.t.start()
    try:
        # BetterPOV's own route: modules.pov_import.import_settings()
        xbmc.executebuiltin('RunPlugin(plugin://%s/?mode=import_pov_settings)' % BP_ID)
        waited = 0
        while waited < 120:
            if monitor.waitForAbort(0.5):
                break
            waited += 0.5
            if ans.ok_seen.is_set() and not xbmc.getCondVisibility('Window.IsActive(okdialog)'):
                break
        done = ans.ok_seen.is_set()
    finally:
        ans.stop.set()
        ans.t.join(3)
    # never ask again on BetterPOV's home screen (offer_import)
    try:
        xbmcaddon.Addon(BP_ID).setSetting('import.offered', 'true')
    except Exception as e:
        _log('import.offered not set: %s' % e, xbmc.LOGWARNING)
    _log('POV settings import %s' % ('done' if done else 'not confirmed (timed out)'))
    return done


def _players():
    _notify(T(32512))
    from resources.lib import players_update
    res = players_update.update_silent()
    # BetterPOV's own players, when the pack does not carry them
    added = []
    if os.path.isdir(os.path.join(_ADDONS, players_update.TMDBH_ID)):
        try:
            os.makedirs(players_update.PLAYERS_DIR, exist_ok=True)
            for name in _PLAYER_FILES:
                dst = os.path.join(players_update.PLAYERS_DIR, name)
                if not os.path.isfile(dst):
                    shutil.copyfile(os.path.join(_PLAYERS_SRC, name), dst)
                    added.append(name)
        except Exception as e:
            _log('BetterPOV players not written: %s' % e, xbmc.LOGWARNING)
    _log('players: pack %s, BetterPOV players added %s' % ('updated' if res else 'not updated', added))
    return res is not None or bool(added)


def ensure(monitor=None):
    """The whole run. Returns True when BetterPOV is on the box afterwards."""
    if _RUNNING:
        return False
    _RUNNING.append(True)
    monitor = monitor or xbmc.Monitor()
    try:
        if not pending(log=False):
            return installed()
        if not _repo_available():
            # 4.12.126: kodi.log 07:24 - not in any ABUKARIM repo, so the
            # Portal fell back to InstallAddon and waited 90 s for nothing.
            # 4.12.129: and nothing is asked while there is nothing to install.
            _log('repository.betterpov is not published in repository.taiseer / Piers / CE '
                 'and not shipped in AB Tools - not asking, next boot', xbmc.LOGWARNING)
            return False
        if not _ask(monitor):
            return False
        _log('install accepted')
        if not _ensure_repo():
            _log('repository.betterpov did not install - asking again at the next boot',
                 xbmc.LOGWARNING)
            return False
        _notify(T(32510))
        if not _install():
            _log('BetterPOV not installed - asking again at the next boot', xbmc.LOGWARNING)
            return False
        imported = _import_pov(monitor)
        # 4.12.128: no BetterPOV auto-start (its service switched it on when
        # it started just now) - the restart below opens the skin, not BetterPOV
        try:
            from resources.lib import patcher
            for _ok, msg, _w in patcher.force_betterpov_settings():
                _log(msg)
        except Exception as e:
            _log('auto-start not switched off: %s' % e, xbmc.LOGWARNING)
        players = _players()
        _save({'last': 'installed', 'imported': imported, 'players': players,
               'at': int(time.time())})
        _notify(T(32513), 3000)
        if monitor.waitForAbort(3):
            return True
        from resources.lib import origin_fix
        origin_fix.force_restart('BetterPOV installed')
        return True
    finally:
        del _RUNNING[:]


def start_boot_ensure(monitor, delay=40):
    """Service: background thread, after first-run setup, playback and dialogs."""
    if not pending():
        return
    _log('BetterPOV missing - asking in %ds, once the screen is quiet' % delay)

    def _run():
        if monitor.waitForAbort(delay):
            return
        if not _wait_quiet(monitor):
            _log('box never quiet - next boot')
            return
        try:
            ensure(monitor)
        except Exception as e:
            _log('setup failed: %s' % e, xbmc.LOGERROR)

    threading.Thread(target=_run, name='abk-betterpov-setup', daemon=True).start()
