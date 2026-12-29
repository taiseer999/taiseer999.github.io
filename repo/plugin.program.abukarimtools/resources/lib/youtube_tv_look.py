# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
youtube_tv_look.py - ABUKARIM TOOLS (5.2.4, 5.2.18, 5.2.22, 5.2.45)

"YouTube: TV look" - the settings of abk_tvlook.py, the file AB Tools injects
into plugin.video.youtube (resources/youtube_tv/abk_tvlook.py): TizenTube's
page and side-menu colours, tiles per row and focused-tile growth, video
previews, and (5.2.18) its clock, screen dimming and DeArrow titles/thumbnails.
(5.2.22) 'audio_ar': the audio-language hooks AB Tools appends to YouTube's
mpd.py / sabr.py read it at every playback - on: Arabic audio, else English,
else the original; off: YouTube's own Audio track setting.
(5.2.91) 'subs_ar': subtitles by the video's language, the hooks AB Tools appends to
YouTube's router.py / playback.py / service.py - on: none in an Arabic video, else
Arabic, else English; off: YouTube's own Subtitles settings.
(5.2.45) 'tt_layout': TizenTube's own layout, side menu, search keyboard, channel
page and in-window settings (abk_tvtt.py, injected beside abk_tvlook.py).
Stored as one JSON file in AB Tools' addon_data, which the YouTube
TV window reads each time it is laid out, so nothing inside YouTube's settings
changes and a YouTube update loses nothing.
"""
import json
import os

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
PATH = xbmcvfs.translatePath('special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json')
DEFAULTS = {'bg': '', 'rail': '', 'columns': 0, 'zoom': 100, 'previews': True, 'delay': 3, 'length': 40,
            'sound': True, 'fullscreen': True, 'autoplay': True,
            'clock': 0, 'clock_secs': False, 'dim': 0, 'dim_level': 80, 'dearrow': 0,
            'audio_ar': True, 'subs_ar': True, 'tt_layout': True}
# (colour, label id): '' = YouTube's own; None = type one
PRESETS = (('', 32709), ('#0F0F0F', 32710), ('#000000', 32711), ('#181818', 32712),
           ('#0B1A2A', 32713), ('#1A0F24', 32714), ('#0E1F17', 32715), (None, 32716))
COLUMNS = (0, 3, 4, 5, 6)
ZOOMS = (100, 105, 110, 115)
DELAYS = (1, 2, 3, 5, 8, 10)
LENGTHS = (20, 40, 60, 120, 0)
CLOCKS = ((0, 32725), (1, 32735), (2, 32736), (3, 32737))
DIMS = (0, 1, 2, 5, 10, 15, 30)
DIM_LEVELS = (50, 70, 80, 90)
DEARROWS = ((0, 32725), (1, 32744), (2, 32745))


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(PATH, encoding='utf-8') as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            cfg.update({k: data[k] for k in DEFAULTS if k in data})
    except Exception:
        pass
    return cfg


def save(cfg):
    # 5.2.34: keep the keys this page does not own (the TizenTube player's tt_*)
    data = {}
    try:
        with open(PATH, encoding='utf-8') as handle:
            data = json.load(handle) or {}
    except Exception:
        pass
    if not isinstance(data, dict):
        data = {}
    data.update(cfg)
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=1)
    xbmc.log('[AbukarimTools YouTubeTVLook] saved: %s' % json.dumps(cfg), xbmc.LOGINFO)


def _color_label(value):
    for color, label in PRESETS:
        if color is not None and color.upper() == (value or '').upper():
            return T(label)
    return (value or '').upper()


def _tt_on():
    try:
        from resources.lib import tt_player
        return tt_player.load()['tt_on']
    except Exception:
        return False


def _on(flag):
    return T(32724) if flag else T(32725)


def mode_label(cfg=None):
    """Value text on the menu entry."""
    cfg = cfg or load()
    return '%s  |  %s' % (_color_label(cfg['bg']), T(32706) + ': ' + _on(cfg['previews']))


def _pick_color(current):
    labels = [T(label) + ('  (%s)' % color if color else '') for color, label in PRESETS]
    pre = next((i for i, (c, _l) in enumerate(PRESETS) if c is not None and c.upper() == (current or '').upper()),
               len(PRESETS) - 1 if current else 0)
    pick = xbmcgui.Dialog().select(T(32716), labels, preselect=pre)
    if pick < 0:
        return None
    color = PRESETS[pick][0]
    if color is not None:
        return color
    typed = xbmcgui.Dialog().input(T(32717), current or '#0F0F0F')
    text = (typed or '').strip().lstrip('#').upper()
    if len(text) in (6, 8) and all(ch in '0123456789ABCDEF' for ch in text):
        return '#' + text
    if typed:
        xbmcgui.Dialog().ok(TITLE, T(32718))
    return None


def _choose(heading, values, labels, current):
    pre = values.index(current) if current in values else 0
    pick = xbmcgui.Dialog().select(heading, labels, preselect=pre)
    return values[pick] if pick >= 0 else None


def run():
    if not xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)'):
        xbmcgui.Dialog().ok(TITLE, T(32719))
        return
    cfg = load()
    changed = False
    while True:
        secs = T(32726)
        standard = 32884 if cfg['tt_layout'] else 32720   # 5.2.84: the custom layout's own
        rows = [
            ('tt_layout', '%s: %s' % (T(32859), _on(cfg['tt_layout']))),   # 5.2.45: abk_tvtt.py
            ('bg', '%s: %s' % (T(32703), _color_label(cfg['bg']))),
            ('rail', '%s: %s' % (T(32704), _color_label(cfg['rail']))),
            ('columns', '%s: %s' % (T(32705), cfg['columns'] or T(standard))),
            ('zoom', '%s: %d%%' % (T(32721), cfg['zoom'])),
            ('previews', '%s: %s' % (T(32706), _on(cfg['previews']))),
            ('delay', '%s: %d %s' % (T(32707), cfg['delay'], secs)),
            ('length', '%s: %s' % (T(32708), ('%d %s' % (cfg['length'], secs)) if cfg['length'] else T(32722))),
            ('sound', '%s: %s' % (T(32723), _on(cfg['sound']))),
            ('fullscreen', '%s: %s' % (T(32730), _on(cfg['fullscreen']))),
            ('autoplay', '%s: %s' % (T(32731), _on(cfg['autoplay']))),
            ('clock', '%s: %s' % (T(32734), T(dict(CLOCKS).get(cfg['clock'], 32725)))),
        ]
        if cfg['clock'] in (2, 3):
            rows.append(('clock_secs', '%s: %s' % (T(32738), _on(cfg['clock_secs']))))
        rows += [
            ('dim', '%s: %s' % (T(32739), ('%d %s' % (cfg['dim'], T(32741))) if cfg['dim'] else T(32740))),
        ]
        if cfg['dim']:
            rows.append(('dim_level', '%s: %d%%' % (T(32742), cfg['dim_level'])))
        rows += [
            ('dearrow', '%s: %s' % (T(32743), T(dict(DEARROWS).get(cfg['dearrow'], 32725)))),
            ('audio_ar', '%s: %s' % (T(32746), _on(cfg['audio_ar']))),
            ('subs_ar', '%s: %s' % (T(32899), _on(cfg['subs_ar']))),   # 5.2.91
            ('tt', '%s: %s' % (T(32755), _on(_tt_on()))),   # 5.2.34: TizenTube player (tt_player.py)
            ('reset', T(32727)),
        ]
        pick = xbmcgui.Dialog().select(T(32702), [r[1] for r in rows])
        if pick < 0:
            break
        key = rows[pick][0]
        value = None
        if key == 'tt':
            from resources.lib import tt_player
            tt_player.settings_page()
            cfg = load()          # the TizenTube page writes the same file
            continue
        if key in ('bg', 'rail'):
            value = _pick_color(cfg[key])
        elif key == 'columns':
            value = _choose(T(32705), COLUMNS, [T(standard) if c == 0 else str(c) for c in COLUMNS], cfg['columns'])
        elif key == 'zoom':
            value = _choose(T(32721), ZOOMS, ['%d%%' % z for z in ZOOMS], cfg['zoom'])
        elif key in ('clock', 'dearrow'):
            pairs = CLOCKS if key == 'clock' else DEARROWS
            value = _choose(T(32734 if key == 'clock' else 32743), [v for v, _l in pairs],
                            [T(l) for _v, l in pairs], cfg[key])
        elif key == 'dim':
            value = _choose(T(32739), DIMS, ['%d %s' % (d, T(32741)) if d else T(32740) for d in DIMS], cfg['dim'])
        elif key == 'dim_level':
            value = _choose(T(32742), DIM_LEVELS, ['%d%%' % d for d in DIM_LEVELS], cfg['dim_level'])
        elif key in ('previews', 'sound', 'fullscreen', 'autoplay', 'clock_secs', 'audio_ar', 'subs_ar',
                     'tt_layout'):
            value = not cfg[key]
        elif key == 'delay':
            value = _choose(T(32707), DELAYS, ['%d %s' % (d, secs) for d in DELAYS], cfg['delay'])
        elif key == 'length':
            value = _choose(T(32708), LENGTHS, ['%d %s' % (n, secs) if n else T(32722) for n in LENGTHS],
                            cfg['length'])
        elif key == 'reset':
            cfg, changed = dict(DEFAULTS), True
            save(cfg)
            continue
        if value is None or value == cfg[key]:
            continue
        cfg[key] = value
        changed = True
        save(cfg)
    if changed:
        xbmcgui.Dialog().notification(TITLE, T(32728), xbmcgui.NOTIFICATION_INFO, 4000)


if __name__ == '__main__':
    run()
