# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_statsstyle.py - ABUKARIM TOOLS (5.2.75)

Player page entry "Statistics Window": what the Statistics button of the
player opens on Arctic Fuse 3 -

  player  each player's own, as before: TinyPPI (AF3 / Light Player) or the
          Glass Player's statistics card
  aeon    the panel of the skin Aeon MQ 9 (aeon_stats.py, ABK_AeonStats.xml)

A skin bool read live by the buttons (no skin reload), kept over AF3 updates
by lucent_keep. Kodi's own "player process info" action follows it too.
"""
import os

import xbmc
import xbmcgui

from resources.lib.i18n import T

SKIN_ID = 'skin.arctic.fuse.3'
TITLE = 'ABUKARIM TOOLS'
BOOL = 'abk.stats.aeon'
STYLES = (('player', 32870, 32871), ('aeon', 32866, 32872))


def aeon_on():
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % BOOL))


def mode_label():
    return T(STYLES[1 if aeon_on() else 0][1])


def _in_skin():
    from resources.lib import af3_lucentplayer_toggle as lpt
    return os.path.isfile(os.path.join(lpt._skin_dir(), '1080i', 'ABK_AeonStats.xml'))


def run():
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))              # switch to AF3 first
        return
    cur = 1 if aeon_on() else 0
    items = []
    for _key, name, desc in STYLES:
        li = xbmcgui.ListItem(T(name), T(desc))
        items.append(li)
    pick = xbmcgui.Dialog().select(T(32868), items, preselect=cur, useDetails=True)
    if pick < 0 or pick == cur:
        return
    if pick == 1 and not _in_skin():
        try:
            from resources.lib import patcher
            patcher.apply_set(addon_ids=[SKIN_ID])
        except Exception as e:
            xbmc.log('[AbukarimTools StatsStyle] skin patch failed: %s' % e, xbmc.LOGWARNING)
        if not _in_skin():
            xbmcgui.Dialog().ok(TITLE, T(32586))          # run Apply Patches first
            return
    xbmc.executebuiltin(('Skin.SetBool(%s)' if pick else 'Skin.Reset(%s)') % BOOL, True)
    try:
        from resources.lib import lucent_keep
        lucent_keep.remember(abk_stats_aeon=bool(pick))
    except Exception:
        pass
    xbmcgui.Dialog().notification(TITLE, '%s: %s' % (T(32868), T(STYLES[pick][1])), xbmcgui.NOTIFICATION_INFO, 2500)
    xbmc.executebuiltin('Container.Refresh')
