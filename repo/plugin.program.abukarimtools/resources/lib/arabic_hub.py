# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""arabic_hub.py - ABUKARIM TOOLS (4.12.135)

Customizations > Home screen > "Arabic Section Tab": shows or hides the
Arctic Fuse 3 hub 1109 (slot 09, the right-hand custom hub with the Arabic
lists - Shahid VIP, Arabic movies and series) and names it "القسم العربي"
("Arabic Section" on an English Kodi).

The hub stays in the user's hubs menu (skinvariables nodes,
skinvariables-shortcut-hubs.json); only its "disabled" flag and its name
change, so its widgets and submenu are kept while it is hidden. Written
with addon_tabs' helpers (compared as data, so nothing is rewritten when
nothing changed), then AF3 is rebuilt (skin_rebuild.force) the same way the
YouTube / Dex Hub tabs do.
"""
import xbmc
import xbmcgui

from resources.lib import addon_tabs
from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
WINDOW = '1109'
LABEL = ('Arabic Section', 'القسم العربي')
DEFAULT = {'icon': 'special://skin/extras/icons/world.png', 'path': '', 'target': '',
           'window': WINDOW, 'slot': '09'}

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


def set_on(want):
    """Show (named) or hide the hub. Returns (ok, wrote)."""
    data, before = addon_tabs._hubs_data()
    if data is None:
        return False, False
    it = _hub(data)
    if it is None:
        if not want:
            return True, False
        it = dict(DEFAULT)
        data.append(it)
    it['disabled'] = '' if want else 'True'
    if want:
        it['label'] = label()
    wrote = addon_tabs._write_list(addon_tabs.HUBS_FILE, data, before)
    if wrote:
        addon_tabs._rebuild()
    return True, wrote


def run():
    dialog = xbmcgui.Dialog()
    if not addon_tabs._skin_root():
        dialog.ok(TITLE, T(32406))
        return
    name = label()
    state = is_on()
    from resources.lib import toggle_ui
    rows = [toggle_ui.item(T(32407) % name, True, ''), toggle_ui.item(T(32408) % name, False, '')]
    choice = dialog.select(T(S_TITLE), rows, preselect=1 if state else 0, useDetails=True)
    if choice < 0:
        return
    want = choice == 0
    try:
        ok, wrote = set_on(want)
    except Exception as e:
        ok, wrote = False, False
        _log('failed: %s' % e, xbmc.LOGWARNING)
    _log('%s: %s' % ('on' if want else 'off', 'written' if wrote else ('unchanged' if ok else 'failed')),
         xbmc.LOGINFO if ok else xbmc.LOGWARNING)
    if not ok:
        dialog.ok(TITLE, T(32409) % 'skinvariables-shortcut-hubs.json')
        return
    if wrote:
        dialog.notification(TITLE, (T(32410) if want else T(32412)) % name, xbmcgui.NOTIFICATION_INFO, 3000)
