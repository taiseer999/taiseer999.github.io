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


_PREVIEWS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         'resources', 'playerstyle_previews')
_DESC = {'af3': 32579, 'lucent': 32618, 'moonrise': 32619}


def _grid(cur):
    """4.12.162: the three players as picture cards (grid_ui, as the flag
    style picker); returns the picked style or None."""
    from resources.lib import grid_ui
    items = [{'label': T(_LABEL[s_]), 'desc': T(_DESC[s_]),
              'art': os.path.join(_PREVIEWS, '%s.png' % s_), 'current': s_ == cur} for s_ in STYLES]
    pick = grid_ui.pick(T(32581), items, STYLES.index(cur))
    return STYLES[pick] if 0 <= pick < len(STYLES) else None


def _moonrise_options():
    """Moonrise's own settings: colours, coloured ratings, title as logo (live)."""
    from resources.lib import moonrise_colours as mc
    pos = 0
    while True:
        on = bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % RATINGS))
        logo = bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % LOGO))
        rows = [('colours', '%s: %s' % (T(32587), T(_COLOUR_LABEL[mc.mode()]))),
                ('ratings', '%s: %s' % (T(32592), T(32449) if on else T(30857))),
                ('logo', '%s: %s' % (T(32615), T(32449) if logo else T(30857)))]
        pick = xbmcgui.Dialog().select(T(32584), [r[1] for r in rows], preselect=pos)
        if pick < 0:
            return
        pos = pick
        what = rows[pick][0]
        if what == 'colours':
            _pick_colours()
        elif what == 'ratings':
            xbmc.executebuiltin('Skin.ToggleSetting(%s)' % RATINGS, True)
        elif what == 'logo':
            xbmc.executebuiltin('Skin.ToggleSetting(%s)' % LOGO, True)


def colours_label():
    """4.12.165: value of the Player page's "Moonrise: Colours" row."""
    from resources.lib import moonrise_colours as mc
    return T(_COLOUR_LABEL.get(mc.mode(), 32588))


def run_option(mode):
    """4.12.165: the Moonrise rows of the Player page (live, no reload)."""
    if mode == 'mr_colours':
        _pick_colours()
    elif mode == 'mr_ratings':
        xbmc.executebuiltin('Skin.ToggleSetting(%s)' % RATINGS, True)
    elif mode == 'mr_logo':
        xbmc.executebuiltin('Skin.ToggleSetting(%s)' % LOGO, True)


def run():
    """4.12.162: the players as picture cards. 4.12.165: one pick and done -
    each player's own options are rows of the Player page now (shown for
    the chosen style only), so the picker no longer opens Moonrise's.
    The skin reloads when the style changed."""
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))          # switch to AF3 first
        return
    _ensure_patch()
    from resources.lib import af3_lucentplayer_toggle as lp
    cur = current()
    what = _grid(cur)
    if what is None or what == cur:
        return
    if (what == 'lucent' and not lp._files_present()) or \
            (what == 'moonrise' and not moonrise_files_present()):
        xbmcgui.Dialog().ok(TITLE, T(32586))          # run Apply Patches first
        return
    set_style(what)
    xbmcgui.Dialog().notification(TITLE, T(32585) % T(_LABEL[what]),
                                  xbmcgui.NOTIFICATION_INFO, 2500)
    xbmc.sleep(550)                         # let the skin bools settle
    from resources.lib.settings_engine import safe_reload_skin
    safe_reload_skin()
