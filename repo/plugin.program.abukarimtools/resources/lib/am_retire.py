# -*- coding: utf-8 -*-
"""am_retire.py - AB Tools 5.2.21

The Account Manager (script.module.acctmgr) and the Account Viewer
(script.module.acctvwr) live inside AB Wizard since 4.3.0. The wizard moves
their data over on its first start (setting am.migrated = true) and disables
them; this removes them for good:

  * only when AB Wizard 4.3.0+ is installed AND says the move is done,
  * only when no other installed add-on still imports either of them,
  * their add-on folders, their addon_data and their cached zips in
    addons/packages go; Kodi drops them from Addons33.db on the next local
    scan (UpdateLocalAddons, as najd_subs.remove does).

Runs in a background thread at boot, after first-run setup and playback.
Nothing is left to do once both are gone, so later boots return at once.
"""
import os
import re
import json
import glob
import shutil
import threading

import xbmc
import xbmcaddon
import xbmcvfs

WIZARD_ID = 'plugin.program.ABUKARIMwizard'
OLD = ('script.module.acctmgr', 'script.module.acctvwr')

_ADDONS = xbmcvfs.translatePath('special://home/addons/')
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
_PACKAGES = os.path.join(_ADDONS, 'packages')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AM Retire] %s' % msg, level)


def _rpc(method, params=None):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})))
    except Exception:
        return {}


def _present():
    return [a for a in OLD if os.path.isdir(os.path.join(_ADDONS, a))]


def _wizard_ready():
    """AB Wizard with the built-in Account Manager, and its data move done."""
    if not os.path.isfile(os.path.join(_ADDONS, WIZARD_ID, 'resources', 'lib', 'acctmgr', 'migrate.py')):
        return False, 'AB Wizard 4.3.0+ not installed'
    try:
        done = xbmcaddon.Addon(WIZARD_ID).getSetting('am.migrated') == 'true'
    except Exception as e:
        return False, 'AB Wizard settings not readable (%s)' % e
    return (True, '') if done else (False, 'AB Wizard has not moved the accounts yet')


def _dependents():
    """Installed add-ons, other than the two old ones, that still import them."""
    rx = re.compile(r'''<import\s+[^>]*addon\s*=\s*["'](%s)["']''' % '|'.join(re.escape(a) for a in OLD))
    found = []
    try:
        names = os.listdir(_ADDONS)
    except Exception:
        return found
    for name in names:
        if name in OLD or name in ('packages', 'temp'):
            continue
        xml = os.path.join(_ADDONS, name, 'addon.xml')
        try:
            with open(xml, 'r', encoding='utf-8', errors='ignore') as f:
                if rx.search(f.read()):
                    found.append(name)
        except Exception:
            continue
    return found


def run():
    present = _present()
    if not present:
        return False
    ok, why = _wizard_ready()
    if not ok:
        _log('kept %s: %s' % (', '.join(present), why))
        return False
    deps = _dependents()
    if deps:
        _log('kept %s: still imported by %s' % (', '.join(present), ', '.join(deps)), xbmc.LOGWARNING)
        return False
    for aid in present:                       # stop their services before the files go
        _rpc('Addons.SetAddonEnabled', {'addonid': aid, 'enabled': False})
    xbmc.sleep(2000)
    for aid in present:
        shutil.rmtree(os.path.join(_ADDONS, aid), ignore_errors=True)
        shutil.rmtree(os.path.join(_DATA, aid), ignore_errors=True)
        for z in glob.glob(os.path.join(_PACKAGES, '%s-*.zip' % aid)):
            try:
                os.remove(z)
            except OSError:
                pass
    xbmc.executebuiltin('UpdateLocalAddons')
    left = _present()
    _log('removed %s%s' % (', '.join(a for a in present if a not in left),
                           ('; could not remove %s' % ', '.join(left)) if left else ''))
    return not left


def start_boot(monitor, delay=60):
    """Background thread: waits out first-run setup and playback, then run()."""
    if not _present():
        return

    def _run():
        if monitor.waitForAbort(delay):
            return
        try:
            from resources.lib import patcher
            lock = patcher._FIRST_RUN_LOCK_FILE
        except Exception:
            lock = ''
        for _ in range(120):                  # up to ~1 h
            busy = (lock and patcher.first_run_lock_active()) or xbmc.getCondVisibility('Player.HasMedia')
            if not busy:
                break
            if monitor.waitForAbort(30):
                return
        try:
            run()
        except Exception as e:
            _log('failed: %s' % e, xbmc.LOGWARNING)

    t = threading.Thread(target=_run, name='abk-am-retire')
    t.daemon = True
    t.start()
