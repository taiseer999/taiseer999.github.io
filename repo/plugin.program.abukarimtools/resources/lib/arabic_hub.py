# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""arabic_hub.py - ABUKARIM TOOLS (4.12.135, ArabLite 4.12.152)

Customizations > Home screen > "Arabic Section Tab": the Arctic Fuse 3 hub
1109 (slot 09, the right-hand custom hub), named "القسم العربي" ("Arabic
Section" on an English Kodi). Three modes:

  widgets   the hub with its Arabic lists (Shahid VIP, Arabic movies and
            series) - as before 4.12.152
  arablite  4.12.152: the hub opens plugin.video.arablite's home interface.
            Standing on the tab opens it after the same delay as the YouTube /
            Dex Hub tabs (addon_tabs "delay", quick 0.35 s / wait 4 s); Back
            from ArabLite returns to the previous tab. The engine is
            addon_tabs' (HUB_APPS['arablite']); clicking the tab opens it too
            (the hub's path). The hub's widgets would only load under the
            add-on, so they are set aside in addon_data/.../arabic_hub_stash.json
            and the hub is left empty; they come back with "widgets".
  hidden    the hub's "disabled" flag (widgets kept, as before)

The hub stays in the user's hubs menu (skinvariables nodes,
skinvariables-shortcut-hubs.json). Written with addon_tabs' helpers
(compared as data, so nothing is rewritten when nothing changed), then AF3
is rebuilt (skin_rebuild.force) the same way the YouTube / Dex Hub tabs do.
"""
import json
import os

import xbmc
import xbmcgui

from resources.lib import addon_tabs
from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
WINDOW = '1109'
LABEL = ('Arabic Section', 'القسم العربي')
DEFAULT = {'icon': 'special://skin/extras/icons/world.png', 'path': '', 'target': '',
           'window': WINDOW, 'slot': '09'}
APP = 'arablite'
WIDGETS_FILE = os.path.join(addon_tabs.NODES, 'skinvariables-shortcut-%swidgets.json' % WINDOW)
STASH = os.path.join(addon_tabs.PROFILE, 'arabic_hub_stash.json')
MODES = ('widgets', 'arablite', 'hidden')

S_TITLE = 32539          # "Arabic Section Tab"


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools ArabicHub] %s' % msg, level)


def label():
    return LABEL[1] if addon_tabs._arabic() else LABEL[0]


def _hub(data):
    for it in data or []:
        if isinstance(it, dict) and str(it.get('window')) == WINDOW:
            return it
    return None


def is_on():
    """True / False; None when AF3's hubs menu cannot be read."""
    try:
        data, _before = addon_tabs._hubs_data()
    except Exception:
        return None
    if data is None:
        return None
    it = _hub(data)
    return bool(it) and str(it.get('disabled', '')).strip().lower() != 'true'


def mode():
    """'widgets' / 'arablite' / 'hidden'; None when AF3's hubs menu cannot be read."""
    on = is_on()
    if on is None:
        return None
    if not on:
        return 'hidden'
    return 'arablite' if addon_tabs.load_config().get(APP) else 'widgets'


# ---- the hub's widgets, set aside while ArabLite has the hub ----------------

def _load_stash():
    try:
        with open(STASH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _save_stash(stash):
    os.makedirs(addon_tabs.PROFILE, exist_ok=True)
    tmp = STASH + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(stash, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STASH)


def _stash_hub(it):
    """Widgets + the hub's own click action aside; the hub opens ArabLite. True when written."""
    wrote = False
    stash = _load_stash()
    if stash is None:      # first switch: keep what the user had (never overwrite an older stash)
        widgets, _ = addon_tabs._read_list(WIDGETS_FILE)
        stash = {'widgets': widgets, 'had_file': os.path.exists(WIDGETS_FILE),
                 'path': it.get('path', ''), 'target': it.get('target', '')}
        _save_stash(stash)
        _log('widgets set aside (%d)' % len(widgets or []))
    data, before = addon_tabs._read_list(WIDGETS_FILE)
    if data != []:
        wrote = addon_tabs._write_list(WIDGETS_FILE, [], before) or wrote
    return wrote


def _restore_hub(it):
    """The set-aside widgets and click action back. True when written."""
    stash = _load_stash()
    if stash is None:
        return False
    wrote = False
    if stash.get('had_file') and isinstance(stash.get('widgets'), list):
        _data, before = addon_tabs._read_list(WIDGETS_FILE)
        wrote = addon_tabs._write_list(WIDGETS_FILE, stash['widgets'], before) or wrote
    elif os.path.exists(WIDGETS_FILE):  # never edited before: AF3's own defaults come back
        os.remove(WIDGETS_FILE)
        wrote = True
    it['path'], it['target'] = stash.get('path', ''), stash.get('target', '')
    try:
        os.remove(STASH)
    except OSError:
        pass
    _log('widgets restored (%d)' % len(stash.get('widgets') or []))
    return wrote


def set_mode(want):
    """want: 'widgets' / 'arablite' / 'hidden'. Returns (ok, wrote)."""
    data, before = addon_tabs._hubs_data()
    if data is None:
        return False, False
    it = _hub(data)
    if it is None:
        if want == 'hidden':
            return True, False
        it = dict(DEFAULT)
        data.append(it)
    cfg = addon_tabs.load_config()
    wrote = False
    if want == 'arablite':
        wrote = _stash_hub(it) or wrote
        it['path'], it['target'] = HUB_LAUNCH, ''
    elif cfg.get(APP) or _load_stash() is not None:
        wrote = _restore_hub(it) or wrote
    it['disabled'] = 'True' if want == 'hidden' else ''
    if want != 'hidden':
        it['label'] = label()
    wrote = addon_tabs._write_list(addon_tabs.HUBS_FILE, data, before) or wrote
    if bool(cfg.get(APP)) != (want == 'arablite'):
        cfg[APP] = want == 'arablite'
        addon_tabs._save_config(cfg)
    if wrote:
        addon_tabs._rebuild()
    return True, wrote


HUB_LAUNCH = addon_tabs.HUB_APPS[APP]['launch']


def set_on(want):
    """4.12.135 API (setup / presets): show keeps the current content, hide hides."""
    if not want:
        return set_mode('hidden')
    return set_mode('arablite' if addon_tabs.load_config().get(APP) else 'widgets')


def run():
    dialog = xbmcgui.Dialog()
    if not addon_tabs._skin_root():
        dialog.ok(TITLE, T(32406))
        return
    name = label()
    cur = mode()
    cfg = addon_tabs.load_config()
    wait = cfg['delay'] == 'wait'
    from resources.lib import toggle_ui
    rows = [toggle_ui.item(T(32611), cur == 'widgets', T(32540)),
            toggle_ui.item(T(32612), cur == 'arablite', T(32613)),
            toggle_ui.item(T(32408) % name, cur == 'hidden', ''),
            toggle_ui.item(T(32418), not wait, T(32420)),
            toggle_ui.item(T(32419), wait, T(32420))]
    choice = dialog.select(T(S_TITLE), rows, preselect=max(0, MODES.index(cur)) if cur in MODES else 0,
                           useDetails=True)
    if choice < 0:
        return
    if choice >= 3:        # the open delay, shared with the YouTube / Dex Hub tabs
        cfg['delay'] = addon_tabs.DELAYS[choice - 3]
        addon_tabs._save_config(cfg)
        _log('tabs open: %s (%.2fs)' % (cfg['delay'], addon_tabs.settle_time(cfg)))
        dialog.notification(TITLE, T(32418 if cfg['delay'] == 'quick' else 32419),
                            xbmcgui.NOTIFICATION_INFO, 2500)
        return
    want = MODES[choice]
    if want == 'arablite' and not addon_tabs.installed(APP):
        dialog.ok(TITLE, T(32405) % ('ArabLite', addon_tabs.HUB_APPS[APP]['addon']))
        return
    try:
        ok, wrote = set_mode(want)
    except Exception as e:
        ok, wrote = False, False
        _log('failed: %s' % e, xbmc.LOGWARNING)
    _log('%s: %s' % (want, 'written' if wrote else ('unchanged' if ok else 'failed')),
         xbmc.LOGINFO if ok else xbmc.LOGWARNING)
    if not ok:
        dialog.ok(TITLE, T(32409) % 'skinvariables-shortcut-hubs.json')
        return
    if want == 'arablite':   # the service's engine reads addon_tabs.json every second
        dialog.notification(TITLE, T(32614), xbmcgui.NOTIFICATION_INFO, 3000)
    elif wrote:
        dialog.notification(TITLE, (T(32410) if want == 'widgets' else T(32412)) % name,
                            xbmcgui.NOTIFICATION_INFO, 3000)
