# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_playerstyle.py - ABUKARIM TOOLS (4.12.136)

Toggles entry "Player Style" (was "Lucent Player"): which player screen
Arctic Fuse 3 shows -

  af3       Arctic Fuse 3's own player
  lucent    the Lucent player (abk.lucentplayer, af3_lucentplayer_toggle)
  moonrise  the Moonrise player (abk.moonriseplayer): jamal2362's Moonrise
            Video OSD and seek bar / pause screen, ported by
            tools/moonrise_player/port.py and installed by the always-on AF3
            patches in patcher.py ("AF3 Moonrise Player")

The two skin bools are never on together. The OSD hooks are conditional
includes, so the skin is reloaded after every change. Live TV keeps the AF3
player in all three.
"""
import os

import xbmc
import xbmcgui

from resources.lib.i18n import T

SKIN_ID = 'skin.arctic.fuse.3'
MOONRISE = 'abk.moonriseplayer'
TITLE = 'ABUKARIM TOOLS'
STYLES = ('af3', 'lucent', 'moonrise')
_LABEL = {'af3': 32582, 'lucent': 32583, 'moonrise': 32584}
_MR_FILES = ('Includes_ABK_MoonrisePlayer.xml', 'Custom_1187_ABK_MR_SleepAfter.xml')


def _log(msg):
    xbmc.log('[AbukarimTools PlayerStyle] %s' % msg, xbmc.LOGINFO)


def moonrise_on():
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % MOONRISE))


def current():
    if moonrise_on():
        return 'moonrise'
    from resources.lib import af3_lucentplayer_toggle
    return 'lucent' if af3_lucentplayer_toggle.player_on() else 'af3'


def mode_label():
    return T(_LABEL[current()])


def moonrise_files_present():
    from resources.lib import af3_lucentplayer_toggle
    d = os.path.join(af3_lucentplayer_toggle._skin_dir(), '1080i')
    return all(os.path.isfile(os.path.join(d, f)) for f in _MR_FILES)


def _set_moonrise(on):
    if on and not moonrise_files_present():
        raise RuntimeError('Moonrise Player files are not in the skin')
    xbmc.executebuiltin(('Skin.SetBool(%s)' if on else 'Skin.Reset(%s)') % MOONRISE)
    try:                                    # restored after AF3 updates
        from resources.lib import lucent_keep
        lucent_keep.remember(abk_moonriseplayer=bool(on))
    except Exception as exc:
        _log('lucent_keep: %s' % exc)


def set_style(style):
    """Silent switch (no dialogs, no reload). The caller reloads the skin."""
    from resources.lib import af3_lucentplayer_toggle as lp
    if style == 'moonrise':
        _set_moonrise(True)                 # raises first when the files are missing
        lp.set_on(False)
    elif style == 'lucent':
        lp.set_on(True)
        _set_moonrise(False)
    else:
        lp.set_on(False)
        _set_moonrise(False)
    _log('player style: %s' % style)
    return 'player style %s' % style


def _ensure_patch():
    try:
        from resources.lib import patcher
        patcher.apply_set(addon_ids=[SKIN_ID])
    except Exception as exc:
        _log('skin patch failed: %s' % exc)


RATINGS = 'abk.mr.ratings.color'
# 4.12.158: the film's clear logo in place of the title (Moonrise's own
# "Title in the player: Clearlogo"; films without a logo keep the text)
LOGO = 'abk.mr.osd.logo'
_COLOUR_LABEL = {'poster': 32588, 'auto': 32589, 'evening': 32590, 'night': 32591,
                 'amoled': 32616, 'lucent': 32617}


def _pick_style(cur):
    pick = xbmcgui.Dialog().select(T(32581), [T(_LABEL[s]) for s in STYLES],
                                   preselect=STYLES.index(cur))
    if pick < 0 or STYLES[pick] == cur:
        return False
    style = STYLES[pick]
    from resources.lib import af3_lucentplayer_toggle as lp
    if (style == 'lucent' and not lp._files_present()) or \
            (style == 'moonrise' and not moonrise_files_present()):
        xbmcgui.Dialog().ok(TITLE, T(32586))          # run Apply Patches first
        return False
    set_style(style)
    xbmcgui.Dialog().notification(TITLE, T(32585) % T(_LABEL[style]),
                                  xbmcgui.NOTIFICATION_INFO, 3000)
    return True


def _pick_colours():
    from resources.lib import moonrise_colours as mc
    cur = mc.mode()
    pick = xbmcgui.Dialog().select(T(32587), [T(_COLOUR_LABEL[m]) for m in mc.MODES],
                                   preselect=mc.MODES.index(cur))
    if pick >= 0:
        mc.set_mode(mc.MODES[pick])


def run():
    """4.12.140: one page - the three player styles as rows (the active one
    marked), then Moonrise's colours and coloured ratings (live, no reload).
    4.12.138 showed only a single "Player Style" row, which read as if the
    choices were missing."""
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))          # switch to AF3 first
        return
    _ensure_patch()
    from resources.lib import af3_lucentplayer_toggle as lp
    from resources.lib import moonrise_colours as mc
    reload_needed = False
    pos = None
    while True:
        cur = current()
        rows = [(s_, '[B]%s  (%s)[/B]' % (T(_LABEL[s_]), T(32593)) if s_ == cur else T(_LABEL[s_]))
                for s_ in STYLES]
        on = bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % RATINGS))
        rows.append(('colours', '%s: %s' % (T(32587), T(_COLOUR_LABEL[mc.mode()]))))
        rows.append(('ratings', '%s: %s' % (T(32592), T(32449) if on else T(30857))))
        logo = bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % LOGO))
        rows.append(('logo', '%s: %s' % (T(32615), T(32449) if logo else T(30857))))
        if pos is None:
            pos = STYLES.index(cur)
        pick = xbmcgui.Dialog().select(T(32581), [r[1] for r in rows], preselect=pos)
        if pick < 0:
            break
        pos = pick
        what = rows[pick][0]
        if what in STYLES:
            if what == cur:
                continue
            if (what == 'lucent' and not lp._files_present()) or \
                    (what == 'moonrise' and not moonrise_files_present()):
                xbmcgui.Dialog().ok(TITLE, T(32586))  # run Apply Patches first
                continue
            set_style(what)
            reload_needed = True
            xbmc.sleep(250)                     # let the skin bools settle before re-reading
            xbmcgui.Dialog().notification(TITLE, T(32585) % T(_LABEL[what]),
                                          xbmcgui.NOTIFICATION_INFO, 2500)
        elif what == 'colours':
            _pick_colours()
        elif what == 'ratings':
            xbmc.executebuiltin('Skin.ToggleSetting(%s)' % RATINGS, True)
        elif what == 'logo':
            xbmc.executebuiltin('Skin.ToggleSetting(%s)' % LOGO, True)
    if reload_needed:
        xbmc.sleep(300)
        from resources.lib.settings_engine import safe_reload_skin
        safe_reload_skin()
