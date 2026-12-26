# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_mwhubs.py - 5.2.81: "Hub icons from MasterWork".

Arctic Fuse 3's top menu takes the icons and names its hubs have in the
MasterWork skin (skin.master.work): each AF3 hub is matched to the MasterWork
tab of the same name (Home, Movies, TV Shows, Korean, Arabic Section, Custom,
Live TV, YouTube, Add-ons, Power) and gets that tab's icon and name. The menu
shows like MasterWork's: icons only, and the open hub as a pill with its icon
and its name (AF3's "Icons" + "Show the name of the open hub").

The icons are copied out of the installed MasterWork into AB Tools' own data
folder, so an AF3 or MasterWork update takes nothing away; nothing of
MasterWork ships with AB Tools. Off puts back the icons, names and the two
menu settings the hubs had before - the order of the hubs is not touched
either way.
"""

import hashlib
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

AF3_ID = 'skin.arctic.fuse.3'
MW_ID = 'skin.master.work'
TITLE = 'ABUKARIM TOOLS'

_ADDONS = xbmcvfs.translatePath('special://home/addons/')
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
PROFILE = os.path.join(_DATA, 'plugin.program.abukarimtools')
ICON_DIR = os.path.join(PROFILE, 'mw_hub_icons')
ICON_URL = 'special://profile/addon_data/plugin.program.abukarimtools/mw_hub_icons/'
STATE = os.path.join(PROFILE, 'af3_mwhubs.json')
HUBS = os.path.join(_DATA, 'script.skinvariables', 'nodes', AF3_ID,
                    'skinvariables-shortcut-hubs.json')
SKIN_HUBS = os.path.join(_ADDONS, AF3_ID, 'shortcuts', 'skinvariables-shortcut-hubs.json')

# skin settings the option turns on, put back as they were when it goes off
BOOLS = ('HomeSwitcher.EnableIcons', 'HomeSwitcher.ExpandHubLabel')
STRINGS = ('HomeSwitcher.Home.Icon', 'HomeSwitcher.Home.Name', 'HomeSwitcher.Power.Icon')

# MasterWork tab names an AF3 hub may carry under another name (window -> names)
_ALIASES = {
    '1107': ('البث المباشر', 'live tv', 'pvr'),
    '1975': ('يوتيوب', 'youtube'),
    '1108': ('الإضافات', 'add-ons', 'addons'),
}
_HOME = ('الرئيسية', 'home')
_POWER = ('الطاقة', 'power')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools MWHubs] %s' % msg, level)


def _norm(s):
    s = re.sub(r'\[/?[A-Za-z][^\]]*\]', '', s or '')          # [B] [COLOR ..]
    s = re.sub(r'[\u064B-\u065F\u0670\u0640]', '', s)          # tashkeel, tatweel
    s = s.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ة', 'ه').replace('ى', 'ي')
    s = re.sub(r'\s*/\s*pvr\b', '', s, flags=re.I)
    return re.sub(r'\s+', ' ', s).strip().lower()


# ---------------------------------------------------------------------------
# MasterWork side
# ---------------------------------------------------------------------------

def mw_installed():
    return os.path.isfile(os.path.join(_ADDONS, MW_ID, 'addon.xml'))


def _mw_settings():
    path = os.path.join(_DATA, MW_ID, 'settings.xml')
    out = {}
    try:
        for el in ET.parse(path).getroot().iter('setting'):
            if el.get('id', '').startswith('masterwork.tab'):
                out[el.get('id')] = (el.text or '').strip()
    except Exception:
        pass
    return out


def mw_tabs():
    """[(label, icon path on disk)] of MasterWork's tabs - from its settings,
    else from the menu it ships (extras/abukarim_menu.json)."""
    tabs = []
    st = _mw_settings()
    for n in range(1, 31):
        label = st.get('masterwork.tab%d.label' % n, '')
        icon = st.get('masterwork.tab%d.icon' % n, '')
        if label and icon:
            tabs.append((label, icon))
    if not tabs:
        try:
            with open(os.path.join(_ADDONS, MW_ID, 'extras', 'abukarim_menu.json'), encoding='utf-8') as f:
                tabs = [(t.get('label', ''), t.get('icon', '')) for t in json.load(f).get('tabs', [])]
        except Exception:
            tabs = []
    out = []
    for label, icon in tabs:
        p = _resolve(icon)
        if label and p and os.path.isfile(p):
            out.append((label, p))
    return out


def _resolve(icon):
    """MasterWork's icon value as a file on disk: 'icons/x.png' is relative
    to its media folder, special://skin/ means MasterWork itself there."""
    if not icon:
        return ''
    if icon.startswith('special://skin/'):
        return os.path.join(_ADDONS, MW_ID, icon[len('special://skin/'):])
    if '://' in icon:
        return xbmcvfs.translatePath(icon) if icon.startswith('special://') else ''
    if os.path.isabs(icon):
        return icon
    return os.path.join(_ADDONS, MW_ID, 'media', icon)


def _copy_icon(src):
    """The icon copied into AB Tools' data folder; its special:// path."""
    os.makedirs(ICON_DIR, exist_ok=True)
    ext = os.path.splitext(src)[1].lower() or '.png'
    name = '%s_%s%s' % (re.sub(r'[^A-Za-z0-9_-]+', '_', os.path.splitext(os.path.basename(src))[0])[:40],
                        hashlib.md5(src.encode('utf-8')).hexdigest()[:8], ext)
    dest = os.path.join(ICON_DIR, name)
    if not os.path.isfile(dest) or os.path.getsize(dest) != os.path.getsize(src):
        shutil.copyfile(src, dest)
    return ICON_URL + name


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------

def _load():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _save(d):
    os.makedirs(PROFILE, exist_ok=True)
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def is_on():
    return bool(_load().get('on'))


def _read_hubs():
    for p in (HUBS, SKIN_HUBS):
        try:
            with open(p, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            continue
    return None


def _write_hubs(items):
    os.makedirs(os.path.dirname(HUBS), exist_ok=True)
    tmp = HUBS + '.abk.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False, indent=4)
    os.replace(tmp, HUBS)


def _key(item):
    return str(item.get('window') or item.get('guid') or item.get('label'))


def _skin_bool(name):
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % name))


def _skin_string(name):
    return xbmc.getInfoLabel('Skin.String(%s)' % name)


# ---------------------------------------------------------------------------
# on / off
# ---------------------------------------------------------------------------

def apply():
    """Turn it on (or refresh it after MasterWork's tabs changed). Returns
    the number of hubs changed, or None when it could not run."""
    if xbmc.getSkinDir() != AF3_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))              # switch to AF3 first
        return None
    if not mw_installed():
        xbmcgui.Dialog().ok(TITLE, T(32875))
        return None
    tabs = mw_tabs()
    items = _read_hubs()
    if not tabs or items is None:
        xbmcgui.Dialog().ok(TITLE, T(32878))
        return None
    by_name = {}
    for label, path in tabs:
        by_name.setdefault(_norm(label), (label, path))

    def find(names):
        for n in names:
            hit = by_name.get(_norm(n))
            if hit:
                return hit
        return None

    st = _load()
    first = not st.get('on')
    backup = st.get('backup') if not first else {'items': {}, 'bools': {}, 'strings': {}}
    if first:
        backup['bools'] = {b: _skin_bool(b) for b in BOOLS}
        backup['strings'] = {s: _skin_string(s) for s in STRINGS}

    changed = 0
    for it in items:
        hit = find((it.get('label', ''),) + _ALIASES.get(str(it.get('window', '')), ()))
        if not hit:
            continue
        k = _key(it)
        if k not in backup['items']:
            backup['items'][k] = {'icon': it.get('icon', ''), 'label': it.get('label', '')}
        label, path = hit
        icon = _copy_icon(path)
        if it.get('icon') != icon or it.get('label') != label:
            it['icon'] = icon
            it['label'] = label
            changed += 1

    home = find(_HOME)
    power = find(_POWER)
    if not changed and not home and not power and first:
        xbmcgui.Dialog().ok(TITLE, T(32878))
        return None
    if home:
        xbmc.executebuiltin('Skin.SetString(HomeSwitcher.Home.Icon,%s)' % _copy_icon(home[1]))
        xbmc.executebuiltin('Skin.SetString(HomeSwitcher.Home.Name,%s)' % home[0])
    if power:
        xbmc.executebuiltin('Skin.SetString(HomeSwitcher.Power.Icon,%s)' % _copy_icon(power[1]))
    for b in BOOLS:
        xbmc.executebuiltin('Skin.SetBool(%s)' % b)

    if changed:
        _write_hubs(items)
    _save({'on': True, 'backup': backup})
    _log('on: %d hub(s) from MasterWork, home %s, power %s' % (changed, bool(home), bool(power)))
    if changed:
        from resources.lib import skin_rebuild
        skin_rebuild.force(AF3_ID)
    return changed


def remove():
    """Turn it off: the hubs get back the icons and names they had, the two
    menu settings and the Home / Power icons go back as they were."""
    st = _load()
    if not st.get('on'):
        return 0
    backup = st.get('backup') or {}
    items = _read_hubs()
    changed = 0
    if items is not None:
        for it in items:
            old = (backup.get('items') or {}).get(_key(it))
            if not old:
                continue
            if it.get('icon') != old.get('icon') or it.get('label') != old.get('label'):
                it['icon'] = old.get('icon', '')
                it['label'] = old.get('label', '')
                changed += 1
        if changed:
            _write_hubs(items)
    for s, v in (backup.get('strings') or {}).items():
        if v:
            xbmc.executebuiltin('Skin.SetString(%s,%s)' % (s, v))
        else:
            xbmc.executebuiltin('Skin.Reset(%s)' % s)
    for b, v in (backup.get('bools') or {}).items():
        if not v:
            xbmc.executebuiltin('Skin.Reset(%s)' % b)
    _save({'on': False})
    _log('off: %d hub(s) back to their own icons' % changed)
    if changed and xbmc.getSkinDir() == AF3_ID:
        from resources.lib import skin_rebuild
        skin_rebuild.force(AF3_ID)
    return changed


def run():
    """Menu entry: on/off switch."""
    if is_on():
        remove()
        xbmcgui.Dialog().notification(TITLE, T(32877), xbmcgui.NOTIFICATION_INFO, 4000)
    else:
        n = apply()
        if n is not None:
            xbmcgui.Dialog().notification(TITLE, T(32876), xbmcgui.NOTIFICATION_INFO, 4000)
