# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
moonrise_colours.py - ABUKARIM TOOLS (4.12.138)

Colours of the AF3 Moonrise Player (af3_playerstyle.py):

  poster   the OSD takes the playing film's colour: one hue read from its
           poster (else fanart, else thumb) and laid over the Day or Night
           palette (by the clock), written to Window(Home) abk.mr.art.*,
           which Includes_ABK_MoonrisePlayer.xml reads while the skin bool
           abk.mr.noartcolour is off
  auto     Day palette 06:00-22:00, Night palette after
  evening  always the Day (evening) palette
  night    always the Night palette
  amoled   true black panel, white text and accent (4.12.159)
  lucent   Lucent glass: see-through dark panel, frosted white chips (4.12.159)

AB Tools' own code. The VideoOSD runs it on open:
    RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/moonrise_colours.py,player)
A film is measured once (cached by artwork path in abk.mr.art.key).
"""
import colorsys
import os
import sys

import xbmc
import xbmcgui
import xbmcvfs

PREFIX = 'abk.mr.art.'
KEY = PREFIX + 'key'
MODES = ('poster', 'auto', 'evening', 'night', 'amoled', 'lucent')

# 4.12.159: fixed looks, written to the same abk.mr.art.* properties
FIXED = {
    # true black for OLED screens: black panel and chips, white text and accent
    'amoled': {'ground': 'ff000000', 'surface': 'ff0a0a0a', 'raised': 'ff161616', 'ink': 'ffffffff',
               'body': 'ffe6e6e6', 'ink2': 'ffbdbdbd', 'ink3': 'ff8f8f8f', 'disabled': 'ff5e5e5e',
               'line': 'ff262626', 'line2': 'ff363636', 'accent': 'ffffffff', 'accenttext': 'ffffffff',
               'onaccent': 'ff000000', 'scrimtrack': 'e6000000', 'dimdialog': 'e6000000',
               'shadow': 'b3000000', 'halo': '40ffffff', 'panel': 'fa000000'},
    # Lucent glass: a see-through dark panel, frosted white chips, white focus
    'lucent': {'ground': 'cc0b0b0d', 'surface': '26ffffff', 'raised': '33ffffff', 'ink': 'ffffffff',
               'body': 'f2ffffff', 'ink2': 'bfffffff', 'ink3': '99ffffff', 'disabled': '66ffffff',
               'line': '26ffffff', 'line2': '40ffffff', 'accent': 'ffffffff', 'accenttext': 'ffffffff',
               'onaccent': 'ff111114', 'scrimtrack': '99000000', 'dimdialog': 'b3000000',
               'shadow': '59000000', 'halo': '33ffffff', 'panel': 'a6121216'},
}
MODE_STR = 'abk.mr.colours'          # skin string; empty = poster
NOART = 'abk.mr.noartcolour'         # skin bool read by the skin
MOOD = 'abk.mr.mood'                 # skin string read by the skin

# Moonrise's palettes (colors/defaults.xml), the tokens the player uses
DAY = {'ground': 'ff2a2220', 'surface': 'ff423530', 'raised': 'ff524139', 'ink': 'fff6e9df',
       'body': 'ffe2d3c7', 'ink2': 'ffc5b6ac', 'ink3': 'ffa49183', 'disabled': 'ff8a7469',
       'line': 'ff5c4940', 'line2': 'ff715b4f', 'accent': 'fff2a65a', 'accenttext': 'fff2a65a',
       'onaccent': 'ff2a2220', 'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615',
       'shadow': '73120a08', 'halo': '59f2a65a', 'panel': 'f0423530'}
NIGHT = {'ground': 'ff0e1424', 'surface': 'ff1d2843', 'raised': 'ff27355a', 'ink': 'ffb9c3d6',
         'body': 'ffa7b2c7', 'ink2': 'ff9ca6ba', 'ink3': 'ff78849e', 'disabled': 'ff596991',
         'line': 'ff2e3d6d', 'line2': 'ff3f4f81', 'accent': 'ff7a9cff', 'accenttext': 'ff7a9cff',
         'onaccent': 'ff0e1424', 'scrimtrack': 'cc0e1424', 'dimdialog': 'cc070a14',
         'shadow': '8c02040a', 'halo': '4d7a9cff', 'panel': 'f01d2843'}
TEXT = ('ink', 'body', 'ink2', 'ink3', 'disabled')
ACCENT = ('accent', 'accenttext', 'halo')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools MoonriseColours] %s' % msg, level)


# ---------- settings ----------
def mode():
    m = xbmc.getInfoLabel('Skin.String(%s)' % MODE_STR)
    return m if m in MODES else 'poster'


def set_mode(m):
    """Live: only skin strings / bools, no reload."""
    if m not in MODES:
        m = 'poster'
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (MODE_STR, m))
    if m in FIXED:
        xbmc.executebuiltin('Skin.Reset(%s)' % NOART)
        xbmc.executebuiltin('Skin.SetString(%s,night)' % MOOD)
        _write_fixed(m)
    elif m == 'poster':
        xbmc.executebuiltin('Skin.Reset(%s)' % NOART)
        xbmc.executebuiltin('Skin.SetString(%s,auto)' % MOOD)
    else:
        xbmc.executebuiltin('Skin.SetBool(%s)' % NOART)
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (MOOD, m))
        clear()


def _write_fixed(m):
    w = xbmcgui.Window(10000)
    for tok, argb in FIXED[m].items():
        w.setProperty(PREFIX + tok, argb)
    w.setProperty(KEY, 'fixed|' + m)


def clear():
    w = xbmcgui.Window(10000)
    for t in DAY:
        w.clearProperty(PREFIX + t)
    w.clearProperty(KEY)


# ---------- colour maths ----------
def _split(argb):
    v = int(argb, 16)
    return (v >> 24) & 255, ((v >> 16) & 255) / 255.0, ((v >> 8) & 255) / 255.0, (v & 255) / 255.0


def _join(a, r, g, b):
    return '%02x%02x%02x%02x' % (a, round(r * 255), round(g * 255), round(b * 255))


def palette(hue, sat, night):
    """The mood's palette in the film's hue: lightness and alpha stay the
    mood's own; backgrounds take some of the film's saturation, text a hint,
    the accent the mood accent's saturation."""
    base = NIGHT if night else DAY
    out = {}
    for tok, argb in base.items():
        a, r, g, b = _split(argb)
        _h, l, s = colorsys.rgb_to_hls(r, g, b)
        if tok in ACCENT:
            s2 = max(s, 0.55)
            l2 = min(max(l, 0.55), 0.70)
        elif tok in TEXT:
            s2 = min(0.12, s)
            l2 = l
        else:
            s2 = min(0.42, 0.25 + sat * 0.3)
            l2 = l
        out[tok] = _join(a, *colorsys.hls_to_rgb(hue, l2, s2))
    return out


# ---------- the film's colour ----------
def _art_path():
    for label in ('Player.Art(poster)', 'Player.Art(tvshow.poster)', 'VideoPlayer.Art(poster)',
                  'Player.Art(fanart)', 'Player.Art(thumb)'):
        p = xbmc.getInfoLabel(label)
        if p:
            return p
    return ''


def _local_file(url):
    """The image as a local file: Kodi's own thumbnail cache first."""
    try:
        name = xbmc.getCacheThumbName(url)               # e.g. 1a2b3c4d.tbn
        base = os.path.splitext(name)[0]
        for ext in ('.jpg', '.png'):
            p = xbmcvfs.translatePath('special://profile/Thumbnails/%s/%s%s' % (base[0], base, ext))
            if os.path.isfile(p):
                return p
    except Exception:
        pass
    path = url[len('image://'):].rstrip('/') if url.startswith('image://') else url
    try:
        from urllib.parse import unquote
        path = unquote(path)
    except Exception:
        pass
    if path.startswith(('http://', 'https://')):
        try:
            import urllib.request
            tmp = xbmcvfs.translatePath('special://temp/abk_mr_art.img')
            req = urllib.request.Request(path, headers={'User-Agent': 'Kodi'})
            with urllib.request.urlopen(req, timeout=8) as r, open(tmp, 'wb') as f:
                f.write(r.read())
            return tmp
        except Exception as e:
            _log('download failed: %s' % e, xbmc.LOGWARNING)
            return ''
    local = xbmcvfs.translatePath(path)
    return local if os.path.isfile(local) else ''


def film_colour(path):
    """(hue, saturation) of the image's main colour, or None for a grey one."""
    from PIL import Image
    im = Image.open(path).convert('RGB')
    im.thumbnail((64, 64))
    bins = [0.0] * 36
    sats = [0.0] * 36
    for r, g, b in (im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata()):
        h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if s < 0.18 or l < 0.12 or l > 0.92:
            continue
        w = s * (1.0 - abs(l - 0.5) * 1.6)
        i = int(h * 36) % 36
        bins[i] += w
        sats[i] += s * w
    total = sum(bins)
    if total < max(6.0, 0.004 * im.width * im.height):   # nearly grey: the mood's own colours
        return None
    i = max(range(36), key=lambda n: bins[n] + 0.5 * (bins[n - 1] + bins[(n + 1) % 36]))
    return (i + 0.5) / 36.0, sats[i] / bins[i]


def _is_night():
    m = xbmc.getInfoLabel('Skin.String(%s)' % MOOD)
    if m == 'night':
        return True
    if m == 'evening':
        return False
    return bool(xbmc.getCondVisibility('System.Time(22:00,06:00)'))


def player():
    m = mode()
    if m in FIXED:                      # AMOLED / Lucent: re-assert (cheap, survives a restart)
        if xbmcgui.Window(10000).getProperty(KEY) != 'fixed|' + m:
            _write_fixed(m)
        return
    if m != 'poster' or not xbmc.getCondVisibility('Player.HasVideo'):
        return
    url = _art_path()
    night = _is_night()
    w = xbmcgui.Window(10000)
    key = '%s|%d' % (url, night)
    if not url or w.getProperty(KEY) == key:
        return
    try:
        local = _local_file(url)
        col = film_colour(local) if local else None
    except Exception as e:
        _log('cannot read %s: %s' % (url, e), xbmc.LOGWARNING)
        col = None
    if col is None:
        clear()
        w.setProperty(KEY, key)
        return
    for tok, argb in palette(col[0], col[1], night).items():
        w.setProperty(PREFIX + tok, argb)
    w.setProperty(KEY, key)
    _log('OSD colour from %s: hue %.2f sat %.2f' % (url, col[0], col[1]))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'player':
        player()
