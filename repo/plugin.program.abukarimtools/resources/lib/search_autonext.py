# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""search_autonext.py - ABUKARIM TOOLS (4.12.115)

"Search All: next stream on failure" switch. Kept apart from ab_search.py so
the settings page reads the switch without loading Search All. Stored in
Search All's view file as 'auto_next_off' (missing = on).
"""
import json
import os

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

ADDON_ID = 'plugin.program.abukarimtools'
_VIEW_FILE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'), ADDON_ID,
                          'ab_search_view.json')
KEY = 'auto_next_off'


def _read():
    try:
        with open(_VIEW_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def is_on():
    return not _read().get(KEY)


def toggle():
    data = _read()
    on = bool(data.get(KEY))            # off now -> on after the switch
    data[KEY] = not on
    try:
        os.makedirs(os.path.dirname(_VIEW_FILE), exist_ok=True)
        with open(_VIEW_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except Exception as e:
        xbmc.log('[AbukarimTools Search All] switch not saved: %s' % e, xbmc.LOGWARNING)
        return
    xbmc.log('[AbukarimTools Search All] next stream when a pick does not play: %s'
             % ('on' if on else 'off'), xbmc.LOGINFO)
    xbmcgui.Dialog().notification('AB Search All', T(32491) if on else T(32492),
                                  xbmcgui.NOTIFICATION_INFO, 3000)
