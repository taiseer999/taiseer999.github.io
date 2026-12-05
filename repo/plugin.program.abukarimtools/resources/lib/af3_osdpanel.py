# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_osdpanel.py - ABUKARIM TOOLS (4.12.105)

Toggles entry "AF3: OSD Panel Background". A see-through rounded box behind
the player's popups, sized to what they show:

  Panels      the audio / subtitle / video lists of the AF3 OSD (one box per
              row count, moving with the list) and AB Tools' Subtitle look
              panel (sub_quick.py sizes its box to its rows)
  Speed bar   the playback speed ruler (1149) and the offset rulers
              (DialogSlider: audio / subtitle delay)

Each has its own on/off and opacity (10-90 %); one colour for both. The
Lucent Player flags row (WEB / 4K / DOLBY VISION ...) under the OSD sits in
the band the speed ruler draws in, so it hides while a ruler is open - an
option here keeps it.

All of it is AF3 skin settings, read live (no skin reload):
    abk.osdpanel / abk.osdspeedbg            bools
    abk.osdpanel.colour / abk.osdspeed.colour AARRGGBB strings
    abk.osdpanel.pct / abk.osdspeed.pct / abk.osdpanel.tint  the choices
    abk.speedflags                            bool: keep the flags
    abk.osdbutton.pct / abk.osdbutton.colour  4.12.109: the round OSD buttons'
                                              background (white, AARRGGBB);
                                              empty = the look's own
The always-on patches in patcher.py ("AF3 OSD panel background") draw the
boxes; the first use applies them and reloads the skin once.
"""
import xbmc
import xbmcgui

from resources.lib.i18n import T

SKIN_ID = 'skin.arctic.fuse.3'
TITLE = 'ABUKARIM TOOLS'
PANEL = 'abk.osdpanel'
SPEED = 'abk.osdspeedbg'
FLAGS = 'abk.speedflags'
PANEL_COLOUR = 'abk.osdpanel.colour'
SPEED_COLOUR = 'abk.osdspeed.colour'
PANEL_PCT = 'abk.osdpanel.pct'
SPEED_PCT = 'abk.osdspeed.pct'
TINT = 'abk.osdpanel.tint'
BUTTON_PCT = 'abk.osdbutton.pct'
BUTTON_COLOUR = 'abk.osdbutton.colour'
BUTTON_PCTS = (0, 10, 15, 20, 30, 40, 50, 60, 80)
DEFAULT_PCT = 60
PCTS = (10, 20, 30, 40, 50, 60, 70, 80, 90)
TINTS = (('black', '000000', 32451), ('grey', '1C1C1E', 32452),
         ('navy', '0B1A33', 32453), ('purple', '2B1B3F', 32454))
_RGB = {k: rgb for k, rgb, _l in TINTS}
_TINT_LABEL = {k: l for k, _rgb, l in TINTS}
MARK = '<include name="ABK_OSD_StreamPanelBg">'


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools OSDPanel] %s' % msg, level)


def _do(builtin):
    xbmc.executebuiltin(builtin, True)               # waited: the menu reads it back


def _has(name):
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % name))


def _str(name):
    return xbmc.getInfoLabel('Skin.String(%s)' % name)


def _pct(name):
    try:
        v = int(_str(name))
        return v if v in PCTS else DEFAULT_PCT
    except (TypeError, ValueError):
        return DEFAULT_PCT


def _tint():
    t = _str(TINT)
    return t if t in _RGB else 'black'


def colour(pct, tint):
    """AARRGGBB of a box: the opacity in the alpha byte."""
    return '%02X%s' % (int(round(pct * 2.55)), _RGB.get(tint, '000000'))


def panel_on():
    return _has(PANEL)


def speed_on():
    return _has(SPEED)


def panel_colour():
    """The panel colour, or '' while the panel background is off (sub_quick.py)."""
    if xbmc.getSkinDir() != SKIN_ID or not panel_on():
        return ''
    return colour(_pct(PANEL_PCT), _tint())


def _write_colours():
    tint = _tint()
    _do('Skin.SetString(%s,%s)' % (PANEL_COLOUR, colour(_pct(PANEL_PCT), tint)))
    _do('Skin.SetString(%s,%s)' % (SPEED_COLOUR, colour(_pct(SPEED_PCT), tint)))


def _button_pct():
    """The buttons' opacity in %, or None for the look's own."""
    try:
        v = int(_str(BUTTON_PCT))
        return v if v in BUTTON_PCTS else None
    except (TypeError, ValueError):
        return None


def _button_label():
    v = _button_pct()
    return T(32461) if v is None else '%d%%' % v


def _pick_button_pct():
    cur = _button_pct()
    labels = [T(32461)] + ['%d%%' % p for p in BUTTON_PCTS]
    pre = 0 if cur is None else BUTTON_PCTS.index(cur) + 1
    pick = xbmcgui.Dialog().select(T(32460), labels, preselect=pre)
    if pick < 0:
        return False
    if pick == 0:
        _do('Skin.Reset(%s)' % BUTTON_PCT)
        _do('Skin.Reset(%s)' % BUTTON_COLOUR)
    else:
        p = BUTTON_PCTS[pick - 1]
        _do('Skin.SetString(%s,%d)' % (BUTTON_PCT, p))
        _do('Skin.SetString(%s,%02XFFFFFF)' % (BUTTON_COLOUR, int(round(p * 2.55))))
    return True


def mode_label():
    parts = []
    if panel_on():
        parts.append('%s %d%%' % (T(32457), _pct(PANEL_PCT)))
    if speed_on():
        parts.append('%s %d%%' % (T(32458), _pct(SPEED_PCT)))
    return ' · '.join(parts) if parts else T(30857)       # Off


def _skin_has_patch():
    try:
        import os
        from resources.lib import patcher
        d = patcher._resolve_addon_dir(SKIN_ID)
        with open(os.path.join(d, '1080i', 'Includes_u3k.xml'), 'r', encoding='utf-8') as f:
            return MARK in f.read()
    except Exception:
        return False


def _ensure_patch():
    """Apply the AF3 patches now; True when a skin file changed."""
    try:
        from resources.lib import patcher
        _ok, _failed, changed, _r = patcher.apply_set(addon_ids=[SKIN_ID])
        return changed > 0
    except Exception as exc:
        _log('skin patch failed: %s' % exc, xbmc.LOGWARNING)
        return False


def _onoff(on):
    return T(32449) if on else T(30857)


def _pick_pct(header, current):
    labels = ['%d%%' % p for p in PCTS]
    pick = xbmcgui.Dialog().select(header, labels, preselect=PCTS.index(current) if current in PCTS else 0)
    return PCTS[pick] if pick >= 0 else None


def run():
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))          # switch to AF3 first
        return
    reload_needed = _ensure_patch()
    if not _skin_has_patch():
        xbmcgui.Dialog().ok(TITLE, T(32459))          # the AF3 files could not be changed
        return
    changed = False
    pos = 0
    while True:
        rows = [
            ('panel', '%s: %s' % (T(32443), _onoff(panel_on()))),
            ('panel_pct', '%s: %d%%' % (T(32444), _pct(PANEL_PCT))),
            ('speed', '%s: %s' % (T(32445), _onoff(speed_on()))),
            ('speed_pct', '%s: %d%%' % (T(32446), _pct(SPEED_PCT))),
            ('tint', '%s: %s' % (T(32447), T(_TINT_LABEL[_tint()]))),
            ('flags', '%s: %s' % (T(32448), _onoff(not _has(FLAGS)))),
            ('buttons', '%s: %s' % (T(32460), _button_label())),
        ]
        pick = xbmcgui.Dialog().select(T(32441), [label for _k, label in rows], preselect=pos)
        if pick < 0:
            break
        pos = pick
        key = rows[pick][0]
        if key == 'panel':
            _do('Skin.ToggleSetting(%s)' % PANEL)
        elif key == 'speed':
            _do('Skin.ToggleSetting(%s)' % SPEED)
        elif key == 'flags':
            _do('Skin.ToggleSetting(%s)' % FLAGS)
        elif key == 'buttons':
            if not _pick_button_pct():
                continue
        elif key in ('panel_pct', 'speed_pct'):
            name = PANEL_PCT if key == 'panel_pct' else SPEED_PCT
            value = _pick_pct(rows[pick][1].split(':')[0], _pct(name))
            if value is None:
                continue
            _do('Skin.SetString(%s,%d)' % (name, value))
            # choosing an opacity turns that background on
            _do('Skin.SetBool(%s)' % (PANEL if key == 'panel_pct' else SPEED))
        elif key == 'tint':
            keys = [k for k, _rgb, _l in TINTS]
            sel = xbmcgui.Dialog().select(T(32447), [T(l) for _k, _rgb, l in TINTS],
                                          preselect=keys.index(_tint()))
            if sel < 0:
                continue
            _do('Skin.SetString(%s,%s)' % (TINT, keys[sel]))
        _write_colours()
        changed = True
    if changed:
        _write_colours()
        _log('panels: %s %d%%, speed bar: %s %d%%, colour %s, flags under the ruler: %s, buttons %s'
             % ('on' if panel_on() else 'off', _pct(PANEL_PCT), 'on' if speed_on() else 'off',
                _pct(SPEED_PCT), _tint(), 'kept' if _has(FLAGS) else 'hidden', _button_label()))
        xbmcgui.Dialog().notification(TITLE, '%s: %s' % (T(32441), mode_label()),
                                      xbmcgui.NOTIFICATION_INFO, 3000)
    if reload_needed:
        xbmc.sleep(300)
        from resources.lib.settings_engine import safe_reload_skin   # never under the page
        safe_reload_skin()
    else:
        xbmc.executebuiltin('Container.Refresh')
