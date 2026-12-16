# -*- coding: utf-8 -*-
"""One-time move from the retired stand-alone add-ons into AB Wizard.

script.module.acctmgr (Account Manager) and script.module.acctvwr (Account
Viewer) now live inside plugin.program.ABUKARIMwizard.  On the first start of
this version the wizard:

  1. copies every saved Account Manager setting (tokens, usernames, sync
     switches ...) into its own settings, once;
  2. copies the other files of the old data folder (trakt_sync_list.json,
     seren_keys_origin.txt ...) that the wizard does not have yet;
  3. disables the two old add-ons when nothing else installed needs them, so
     their service can never push old tokens over the ones the wizard holds.
"""
import os
import json
import shutil
import xml.etree.ElementTree as ElementTree

import xbmc
import xbmcaddon
import xbmcvfs

WIZARD_ID = 'plugin.program.ABUKARIMwizard'
OLD_AM = 'script.module.acctmgr'
OLD_AV = 'script.module.acctvwr'
FLAG = 'am.migrated'

# Old AM settings that must not be copied (AM's own update check is gone).
_SKIP = {'check_for_update'}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AB Wizard] Account Manager migration: %s' % msg, level)


def _wizard_ids():
    """Ids that belong to the wizard itself - never overwritten by old AM data."""
    try:
        path = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(WIZARD_ID).getAddonInfo('path')),
                            'resources', 'settings.xml')
        root = ElementTree.parse(path).getroot()
        ids = set()
        for cat in root.findall('category'):
            if (cat.get('label') or '').startswith('Accounts'):
                continue
            ids.update(s.get('id') for s in cat.iter('setting') if s.get('id'))
        return ids
    except Exception as e:
        _log('could not read own settings definition: %s' % e, xbmc.LOGWARNING)
        return set()


def _read_old_settings(path):
    """Both Kodi settings formats: v2 (<setting id="x">value</setting>) and v1 (value="...")."""
    values = {}
    root = ElementTree.parse(path).getroot()
    for s in root.iter('setting'):
        sid = s.get('id')
        if not sid:
            continue
        val = s.get('value')
        if val is None:
            val = s.text or ''
        values[sid] = val
    return values


def _copy_files(old_dir, new_dir):
    copied = 0
    for name in os.listdir(old_dir):
        if name == 'settings.xml':
            continue
        src, dst = os.path.join(old_dir, name), os.path.join(new_dir, name)
        if os.path.exists(dst):
            continue
        try:
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
            copied += 1
        except Exception as e:
            _log('copy %s failed: %s' % (name, e), xbmc.LOGWARNING)
    return copied


def _migrate_data():
    wiz = xbmcaddon.Addon(WIZARD_ID)
    if wiz.getSetting(FLAG) == 'true':
        return False
    old_dir = xbmcvfs.translatePath('special://profile/addon_data/%s/' % OLD_AM)
    new_dir = xbmcvfs.translatePath('special://profile/addon_data/%s/' % WIZARD_ID)
    moved = 0
    if os.path.isdir(old_dir):
        os.makedirs(new_dir, exist_ok=True)
        old_settings = os.path.join(old_dir, 'settings.xml')
        if os.path.isfile(old_settings):
            try:
                own = _wizard_ids()
                for sid, val in _read_old_settings(old_settings).items():
                    if sid in own or sid in _SKIP or sid == FLAG:
                        continue
                    wiz.setSetting(sid, val)
                    moved += 1
            except Exception as e:
                _log('reading old settings failed: %s' % e, xbmc.LOGERROR)
        moved += _copy_files(old_dir, new_dir)
        _log('%d item(s) moved from %s' % (moved, OLD_AM))
    else:
        _log('nothing to move (no %s data)' % OLD_AM)
    wiz.setSetting(FLAG, 'true')
    return moved > 0


def _rpc(method, params):
    req = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(req)))
    except Exception:
        return {}


def _enabled(addon_id):
    res = _rpc('Addons.GetAddonDetails', {'addonid': addon_id, 'properties': ['enabled']})
    try:
        return bool(res['result']['addon']['enabled'])
    except Exception:
        return False


def _dependents(addon_id):
    """Installed add-ons (other than the two retired ones) that import addon_id."""
    root = xbmcvfs.translatePath('special://home/addons/')
    needle = 'addon="%s"' % addon_id
    out = []
    try:
        names = os.listdir(root)
    except Exception:
        return out
    for name in names:
        if name in (OLD_AM, OLD_AV, 'packages', 'temp'):
            continue
        xml = os.path.join(root, name, 'addon.xml')
        try:
            with open(xml, 'r', encoding='utf-8', errors='ignore') as f:
                if needle in f.read().replace("'", '"'):
                    out.append(name)
        except Exception:
            continue
    return out


def _retire_old_addons():
    for addon_id in (OLD_AM, OLD_AV):
        if not xbmc.getCondVisibility('System.HasAddon(%s)' % addon_id) or not _enabled(addon_id):
            continue
        deps = _dependents(addon_id)
        if deps:
            _log('%s left enabled - still needed by %s' % (addon_id, ', '.join(deps)), xbmc.LOGWARNING)
            if addon_id == OLD_AM:
                return                  # the old AM imports the Viewer: keep both enabled
            continue
        _rpc('Addons.SetAddonEnabled', {'addonid': addon_id, 'enabled': False})
        _log('%s disabled - now built into AB Wizard' % addon_id)


def _import_usenet():
    """4.3.5: once - the Usenet login AB Tools (Search All: Usenet) already has
    becomes the wizard's, so the Accounts > Usenet section starts filled."""
    wiz = xbmcaddon.Addon(WIZARD_ID)
    if wiz.getSetting('usenet.imported') == 'true':
        return
    try:
        from acctmgr.modules.auth import usenet
        n = usenet.import_abtools()
        if n:
            wiz.setSetting('sync.nzb.service', 'true')
            _log('Usenet: %d entr%s imported from AB Tools' % (n, 'y' if n == 1 else 'ies'))
    finally:
        wiz.setSetting('usenet.imported', 'true')


def run():
    try:
        _migrate_data()
    except Exception as e:
        _log('failed: %s' % e, xbmc.LOGERROR)
    try:
        _import_usenet()
    except Exception as e:
        _log('Usenet import failed: %s' % e, xbmc.LOGERROR)
    try:
        _retire_old_addons()
    except Exception as e:
        _log('retire failed: %s' % e, xbmc.LOGERROR)


def ensure():
    """Cheap call for UI entry points: only the one-time data move."""
    try:
        _migrate_data()
    except Exception as e:
        _log('failed: %s' % e, xbmc.LOGERROR)
