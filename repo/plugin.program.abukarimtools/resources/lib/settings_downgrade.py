# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
settings_downgrade.py - Maintenance > "Fix Add-on Settings Version".

4.6.31: a settings.xml in addon_data that was saved by a newer Kodi carries
<settings version="5">. A Kodi whose settings manager is at version 4
(e.g. 22.0-RC1 21.90.901) rejects the WHOLE file:

    CSettingsManager: unable to read setting values from version 5 (current version: 4)
    CAddon[script.module.acctmgr]: failed to load user settings

so the add-on runs on defaults (Account Manager / POV / Umbrella / ResolveURL
look unauthorised) and the next setSetting() can overwrite the stored tokens.

4.12.146: also AUTOMATIC on Kodi 21 - auto_fix() runs first thing at every
boot (service.py): newer files are converted, then Kodi restarts once. A
restart is skipped during first-run setup (it ends in a restart of its own)
and when the last automatic restart was under 10 minutes ago (no loop).
The Maintenance entry stays for a manual run.
4.12.145: Kodi 21 only (Omega reads settings version 2; Kodi 22 writes 3-5,
whose migration steps rename Kodi core settings only - an add-on's
settings.xml is the same format, so only the root version changes). The
entry is ALWAYS listed on Kodi 21 (a box frozen at Home by these files must
still find it) and hidden on every other Kodi. Was 4.6.31-4.12.144: listed
only when Kodi had logged the error and a newer file was left, the version
read from the log (first 8 MB) - a Kodi 21.3 box with the files did not
show it. Only the version number in the root tag is changed - values are left
as they are - and each file is backed up once as settings.xml.v<M>.bak.
Kodi is restarted straight away (force close, nothing flushed) so no add-on
can write its in-memory defaults over the converted file.
"""

import os
import re

import xbmc
import xbmcgui
import xbmcvfs

_ERR_RE = re.compile(r'unable to read setting values from version (\d+) '
                     r'\(current version: (\d+)\)')
_HDR_RE = re.compile(r'(<settings\b[^>]*?\bversion\s*=\s*["\'])(\d+)(["\'])')
_LOG_SCAN_LIMIT = 8 * 1024 * 1024     # bytes; the error is logged at boot


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools SettingsVersion] %s' % msg, level)


KODI21_VERSION = 2          # CSettingsManager::Version in Omega (21.x)


def _kodi_major():
    try:
        return int(re.match(r'\d+', xbmc.getInfoLabel('System.BuildVersion') or '').group(0))
    except Exception:
        return 0


def is_kodi21():
    return _kodi_major() == 21


def supported_version():
    """4.12.145: the settings version Kodi 21 reads (2); None on any other
    Kodi - this tool is for Kodi 21 only."""
    return KODI21_VERSION if is_kodi21() else None


def _version_from_log():
    """The settings version from Kodi's own error line (kept for diagnosis)."""
    logdir = xbmcvfs.translatePath('special://logpath/')
    for name in ('kodi.log', 'kodi.old.log'):
        path = os.path.join(logdir, name)
        current = None
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
                read = 0
                for line in fh:
                    read += len(line)
                    if 'unable to read setting values' in line:
                        m = _ERR_RE.search(line)
                        if m:
                            current = int(m.group(2))
                            break
                    if read > _LOG_SCAN_LIMIT:
                        break
        except OSError:
            continue
        if current is not None:
            return current
    return None


def _addon_data():
    return xbmcvfs.translatePath('special://profile/addon_data/')


def _file_version(path):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
            head = fh.read(512)
    except OSError:
        return None
    m = _HDR_RE.search(head)
    return int(m.group(2)) if m else None


def affected(target):
    """[(addon_id, version)] whose settings.xml is newer than target."""
    out = []
    root = _addon_data()
    try:
        ids = sorted(os.listdir(root))
    except OSError:
        return out
    for addon_id in ids:
        path = os.path.join(root, addon_id, 'settings.xml')
        if not os.path.isfile(path):
            continue
        ver = _file_version(path)
        if ver is not None and ver > target:
            out.append((addon_id, ver))
    return out


def applicable():
    """4.12.145: the Maintenance entry is listed on every Kodi 21 box."""
    try:
        return is_kodi21()
    except Exception as e:
        _log('applicable() failed: %s' % e, xbmc.LOGWARNING)
        return False


def _convert(path, target):
    with open(path, 'r', encoding='utf-8') as fh:
        data = fh.read()
    m = _HDR_RE.search(data[:512])
    if not m or int(m.group(2)) <= target:
        return False
    ver = int(m.group(2))
    bak = '%s.v%d.bak' % (path, ver)
    if not os.path.exists(bak):
        with open(bak, 'w', encoding='utf-8') as fh:
            fh.write(data)
    new = data[:m.start()] + m.group(1) + str(target) + m.group(3) + data[m.end():]
    tmp = path + '.abk.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(new)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return True


def run():
    from resources.lib.i18n import T
    dlg = xbmcgui.Dialog()
    target = supported_version()
    items = affected(target) if target is not None else []
    if not items:
        dlg.ok('ABUKARIM TOOLS', T(30902))
        return
    newest = max(v for _a, v in items)
    names = ', '.join(a for a, _v in items)
    if not dlg.yesno('ABUKARIM TOOLS', T(30901) % (len(items), newest, target, names)):
        return
    done, failed = [], []
    root = _addon_data()
    for addon_id, ver in items:
        path = os.path.join(root, addon_id, 'settings.xml')
        try:
            if _convert(path, target):
                done.append(addon_id)
                _log('%s: settings version %d -> %d' % (addon_id, ver, target))
        except Exception as e:
            failed.append(addon_id)
            _log('%s: convert failed: %s' % (addon_id, e), xbmc.LOGERROR)
    _log('target %d: converted %d, failed %d' % (target, len(done), len(failed)))
    if failed:
        dlg.ok('ABUKARIM TOOLS', T(30904) % (len(done), len(failed), ', '.join(failed)))
    else:
        dlg.ok('ABUKARIM TOOLS', T(30903) % len(done))
    if done:
        from resources.lib import origin_fix
        origin_fix.force_restart('add-on settings version')


# ---------------------------------------------------------------- 4.12.146
_AUTO_STATE = 'settings_v4_auto.json'
_LOOP_S = 600                 # no second automatic restart within 10 min


def _state_path():
    return os.path.join(xbmcvfs.translatePath(
        'special://profile/addon_data/plugin.program.abukarimtools/'), _AUTO_STATE)


def _load_state():
    import json
    try:
        with open(_state_path(), 'r', encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def _save_state(state):
    import json
    try:
        os.makedirs(os.path.dirname(_state_path()), exist_ok=True)
        with open(_state_path(), 'w', encoding='utf-8') as fh:
            json.dump(state, fh)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def _first_run_active():
    try:
        from resources.lib import patcher
        return patcher.first_run_lock_active()      # 5.2.26
    except Exception:
        return False


def auto_fix():
    """Boot check (Kodi 21 only): convert every addon_data settings.xml newer
    than version 2, then force-restart Kodi so no add-on keeps (or writes
    back) the defaults it loaded. Returns the converted add-on ids."""
    import time
    if not is_kodi21():
        return []
    target = KODI21_VERSION
    items = affected(target)
    if not items:
        return []
    root = _addon_data()
    done = []
    for addon_id, ver in items:
        try:
            if _convert(os.path.join(root, addon_id, 'settings.xml'), target):
                done.append(addon_id)
                _log('auto: %s settings version %d -> %d' % (addon_id, ver, target))
        except Exception as e:
            _log('auto: %s convert failed: %s' % (addon_id, e), xbmc.LOGERROR)
    if not done:
        return done
    state = _load_state()
    now = time.time()
    if _first_run_active():
        _log('auto: %d converted - first-run setup running, its own restart applies them' % len(done))
        return done
    if now - float(state.get('restart_at', 0)) < _LOOP_S:
        _log('auto: %d converted - restarted %d s ago, not restarting again'
             % (len(done), int(now - float(state.get('restart_at', 0)))), xbmc.LOGWARNING)
        return done
    state['restart_at'] = now
    state['last'] = done
    _save_state(state)
    try:
        from resources.lib.i18n import T
        xbmc.executebuiltin('Notification(ABUKARIM TOOLS, %s, 6000)'
                            % (T(30905) % len(done)).replace(',', '\u201a'))
    except Exception:
        pass
    from resources.lib import origin_fix
    origin_fix.force_restart('add-on settings version (automatic, %d files)' % len(done))
    return done
