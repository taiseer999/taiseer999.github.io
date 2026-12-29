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
  spatial Spatial Vision (service.spatialvision, 5.2.87): its view selector
          (3D sound scene, heat map, playback info ...). CoreELEC 22 only,
          installed from repository.taiseerKODI22 when it is chosen

The skin's buttons know one bool: abk.stats.aeon = "aeon_stats.py opens it".
With abk.stats.spatial set as well, that script opens Spatial Vision instead.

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
SPATIAL = 'abk.stats.spatial'
SPATIAL_ID = 'service.spatialvision'
STYLES = (('player', 32870, 32871), ('aeon', 32866, 32872), ('spatial', 32888, 32889))


def aeon_on():
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % BOOL))


def spatial_on():
    return aeon_on() and bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % SPATIAL))


def _current():
    return 2 if spatial_on() else 1 if aeon_on() else 0


def mode_label():
    return T(STYLES[_current()][1])


def open_spatial():
    """The Statistics button with Spatial Vision chosen. False when it is not
    chosen or not there: the caller then opens the Aeon MQ 9 panel."""
    if not spatial_on():
        return False
    if not xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % SPATIAL_ID):
        xbmc.log('[AbukarimTools StatsStyle] Spatial Vision is chosen but not installed or '
                 'disabled - Aeon MQ 9 instead', xbmc.LOGWARNING)
        return False
    if xbmc.getCondVisibility('Player.HasVideo'):         # without a video it would open its settings
        xbmc.executebuiltin('RunScript(%s)' % SPATIAL_ID)
    return True


def _get_spatial():
    """Installed and ready, else the user is told why and the choice stays as it was."""
    from resources.lib import addon_portal
    if not addon_portal._upstream_local_ok(SPATIAL_ID):
        xbmcgui.Dialog().ok(TITLE, T(32890))              # CoreELEC 22 only
        return False
    try:
        if addon_portal.ensure_spatial():
            return True
    except Exception as e:
        xbmc.log('[AbukarimTools StatsStyle] Spatial Vision install: %s' % e, xbmc.LOGWARNING)
    xbmcgui.Dialog().ok(TITLE, T(32891))
    return False


def _in_skin():
    from resources.lib import af3_lucentplayer_toggle as lpt
    return os.path.isfile(os.path.join(lpt._skin_dir(), '1080i', 'ABK_AeonStats.xml'))


def run():
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))              # switch to AF3 first
        return
    cur = _current()
    items = []
    for _key, name, desc in STYLES:
        li = xbmcgui.ListItem(T(name), T(desc))
        items.append(li)
    pick = xbmcgui.Dialog().select(T(32868), items, preselect=cur, useDetails=True)
    if pick < 0 or (pick == cur and pick != 2):           # Spatial Vision again: put back if it was removed
        return
    if pick and not _in_skin():
        try:
            from resources.lib import patcher
            patcher.apply_set(addon_ids=[SKIN_ID])
        except Exception as e:
            xbmc.log('[AbukarimTools StatsStyle] skin patch failed: %s' % e, xbmc.LOGWARNING)
        if not _in_skin():
            xbmcgui.Dialog().ok(TITLE, T(32586))          # run Apply Patches first
            return
    if pick == 2 and not _get_spatial():
        return
    xbmc.executebuiltin(('Skin.SetBool(%s)' if pick else 'Skin.Reset(%s)') % BOOL, True)
    xbmc.executebuiltin(('Skin.SetBool(%s)' if pick == 2 else 'Skin.Reset(%s)') % SPATIAL, True)
    try:
        from resources.lib import lucent_keep
        lucent_keep.remember(abk_stats_aeon=bool(pick), abk_stats_spatial=pick == 2)
    except Exception:
        pass
    xbmcgui.Dialog().notification(TITLE, '%s: %s' % (T(32868), T(STYLES[pick][1])), xbmcgui.NOTIFICATION_INFO, 2500)
    xbmc.executebuiltin('Container.Refresh')
