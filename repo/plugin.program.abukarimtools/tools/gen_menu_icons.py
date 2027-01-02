# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""5.2.0: icons of their own for the AB Tools entries that shared one
(six Player rows had the player icon, four Home tabs the tabs icon, three
Search All rows the link icon). Same look as resources/icons: a dark square,
thick rounded blue strokes, white accents.

    python3 tools/gen_menu_icons.py        (needs cairocffi + Pillow)

Writes resources/icons/<name>.png (512 px) and the glass copy
resources/icons_glass/<name>.png (tools/gen_glass_icons.convert).
"""
import math
import os
import sys

import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
OUT = os.path.join(ROOT, 'resources', 'icons')
FONT = os.path.join(ROOT, 'resources', 'fonts', 'Noto-Bold.ttf')
S = 512
BG = (12 / 255., 16 / 255., 21 / 255.)
BLUE = (48 / 255., 184 / 255., 245 / 255.)
WHITE = (232 / 255., 236 / 255., 242 / 255.)
W = 30                                  # stroke width (the set uses ~6 % of the side)


def _rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


def _stroke(c, col=BLUE, w=W):
    c.set_source_rgb(*col)
    c.set_line_width(w)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def _fill(c, col=BLUE, a=1.0):
    c.set_source_rgba(col[0], col[1], col[2], a)
    c.fill()


def _screen(c):
    _rrect(c, 70, 110, 372, 250, 36)
    _stroke(c)


def _play(c, cx, cy, r, col=WHITE):
    c.move_to(cx - r * 0.6, cy - r)
    c.line_to(cx + r, cy)
    c.line_to(cx - r * 0.6, cy + r)
    c.close_path()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgb(*col)
    c.fill_preserve()
    c.set_line_width(14)
    c.stroke()


def _star(c, cx, cy, ro, ri):
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = ro if i % 2 == 0 else ri
        (c.move_to if i == 0 else c.line_to)(cx + r * math.cos(a), cy + r * math.sin(a))
    c.close_path()


# ── the icons ───────────────────────────────────────────────────────────────
def defaultosd(c):                      # screen + the info line at its foot
    _screen(c)
    _rrect(c, 110, 280, 292, 44, 22)
    _fill(c, WHITE)
    c.move_to(110, 400)
    c.line_to(402, 400)
    _stroke(c)


def osdpanel(c):                        # screen with a filled panel at the bottom
    _screen(c)
    _rrect(c, 100, 250, 312, 80, 18)
    _fill(c, BLUE, 0.45)
    c.move_to(140, 290)
    c.line_to(300, 290)
    _stroke(c, WHITE, 22)
    c.move_to(200, 410)
    c.line_to(312, 410)
    _stroke(c)


def colours(c):                         # three overlapping colour dots
    for (x, y, col, a) in ((206, 210, BLUE, 1.0), (306, 210, WHITE, 1.0), (256, 300, BLUE, 0.55)):
        c.arc(x, y, 92, 0, 2 * math.pi)
        _fill(c, col, a)
    c.arc(256, 256, 190, 0, 2 * math.pi)
    _stroke(c, BLUE, 18)


def ratings(c):                         # a star with a small white one
    _star(c, 236, 270, 170, 74)
    c.set_line_width(W)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgb(*BLUE)
    c.stroke()
    _star(c, 380, 140, 62, 27)
    _fill(c, WHITE)


def autonext(c):                        # play, then a skip-to-next mark
    _play(c, 190, 256, 110, BLUE)
    c.move_to(330, 160)
    c.line_to(420, 256)
    c.line_to(330, 352)
    _stroke(c, WHITE)
    c.move_to(440, 150)
    c.line_to(440, 362)
    _stroke(c, WHITE)


def folders(c):                         # a folder
    _rrect(c, 70, 160, 372, 240, 34)
    _stroke(c)
    c.move_to(80, 175)
    c.line_to(80, 140)
    c.line_to(200, 140)
    c.line_to(236, 178)
    _stroke(c)
    c.move_to(130, 250)
    c.line_to(382, 250)
    _stroke(c, WHITE, 24)


def youtube(c):                         # a red-less "YouTube" button
    _rrect(c, 76, 136, 360, 240, 70)
    _fill(c, BLUE)
    _play(c, 268, 256, 70, BG)


def lookkeep(c):                        # circular arrows around a tick
    c.arc(256, 256, 160, math.radians(200), math.radians(500))
    _stroke(c)
    a = math.radians(500)
    x, y = 256 + 160 * math.cos(a), 256 + 160 * math.sin(a)
    c.move_to(x - 70, y - 10)
    c.line_to(x, y)
    c.line_to(x + 10, y - 72)
    _stroke(c)
    c.move_to(190, 262)
    c.line_to(240, 312)
    c.line_to(330, 210)
    _stroke(c, WHITE, 34)


def glass(c):                           # two glass panes
    _rrect(c, 70, 90, 260, 260, 40)
    _fill(c, BLUE, 0.35)
    _rrect(c, 70, 90, 260, 260, 40)
    _stroke(c)
    _rrect(c, 180, 170, 260, 260, 40)
    _fill(c, WHITE, 0.18)
    _rrect(c, 180, 170, 260, 260, 40)
    _stroke(c, WHITE)


def home(c):                            # a house
    c.move_to(80, 250)
    c.line_to(256, 96)
    c.line_to(432, 250)
    _stroke(c)
    c.move_to(130, 216)
    c.line_to(130, 410)
    c.line_to(382, 410)
    c.line_to(382, 216)
    _stroke(c)
    _rrect(c, 214, 300, 84, 110, 16)
    _fill(c, WHITE)


def percent(c):                         # a watched ring
    c.arc(256, 256, 168, 0, 2 * math.pi)
    _stroke(c, (0.16, 0.22, 0.28), W)
    c.arc(256, 256, 168, -math.pi / 2, math.pi)
    _stroke(c)


def badge_box(c):                       # outline box for a text badge
    _rrect(c, 64, 150, 384, 212, 40)
    _stroke(c)


def tab_box(c):                         # a tab: a box with a tab at its top left
    p = math.pi
    c.move_to(64, 360)
    c.line_to(64, 150)
    c.arc(94, 150, 30, p, 1.5 * p)
    c.line_to(200, 120)
    c.arc(200, 150, 30, 1.5 * p, 2 * p)
    c.line_to(230, 180)
    c.line_to(418, 180)
    c.arc(418, 210, 30, 1.5 * p, 2 * p)
    c.line_to(448, 360)
    c.arc(418, 360, 30, 0, 0.5 * p)
    c.line_to(94, 390)
    c.arc(94, 360, 30, 0.5 * p, p)
    c.close_path()
    _stroke(c)


def globe_tab(c):                       # DexWorld: a globe in a tab
    tab_box(c)
    c.arc(256, 285, 78, 0, 2 * math.pi)
    _stroke(c, WHITE, 18)
    c.save()
    c.translate(256, 285)
    c.scale(0.45, 1)
    c.arc(0, 0, 78, 0, 2 * math.pi)
    c.restore()
    _stroke(c, WHITE, 14)
    c.move_to(178, 285)
    c.line_to(334, 285)
    _stroke(c, WHITE, 14)


# name -> (cairo painter, text overlay or None, text size, text y-centre)
def moon_rows(c):                       # 5.2.2: a crescent moon over three rows
    import math as _m
    c.arc(236, 180, 100, 0, 2 * _m.pi)
    _fill(c)
    c.arc(290, 146, 88, 0, 2 * _m.pi)
    _fill(c, BG)
    for i, y in enumerate((338, 392, 446)):
        c.move_to(126, y)
        c.line_to(386 - i * 70, y)
        _stroke(c, BLUE if i == 0 else WHITE, 28)


def yt_look(c):                         # 5.2.4: YouTube TV look - a hero playing over a row of tiles
    _rrect(c, 70, 80, 372, 210, 34)
    _fill(c, BLUE)
    _play(c, 268, 185, 54, BG)
    for i, x in enumerate((70, 201, 332)):
        if i == 0:
            _rrect(c, x, 330, 110, 72, 16)
            _fill(c, WHITE)
        else:
            _rrect(c, x + 8, 338, 94, 56, 10)
            _stroke(c, WHITE, 16)


def stats(c):                           # 5.2.75: Statistics Window - bars on a screen
    _screen(c)
    for x, top in ((170, 250), (256, 190), (342, 225)):
        c.move_to(x, 310)
        c.line_to(x, top)
        _stroke(c, WHITE if x == 256 else BLUE, 36)
    c.move_to(200, 410)
    c.line_to(312, 410)
    _stroke(c)


def ready_libs(c):                      # 5.2.95: a stack of three layers
    for y, col in ((330, BLUE), (256, BLUE), (182, WHITE)):
        c.move_to(256, y - 84)
        c.line_to(424, y)
        c.line_to(256, y + 84)
        c.line_to(88, y)
        c.close_path()
        c.set_source_rgb(*BG)
        c.fill_preserve()
        _stroke(c, col)


def hide_shortcuts(c):                  # 5.2.96: an eye, struck out
    c.move_to(70, 256)
    c.curve_to(150, 130, 362, 130, 442, 256)
    c.curve_to(362, 382, 150, 382, 70, 256)
    c.close_path()
    _stroke(c)
    c.arc(256, 256, 44, 0, 2 * math.pi)
    _stroke(c)
    c.move_to(112, 408)
    c.line_to(400, 104)
    _stroke(c, BG, 74)
    c.move_to(112, 408)
    c.line_to(400, 104)
    _stroke(c, WHITE)



def cinema_home(c):                     # 5.4.0: a house with a play sign
    c.move_to(84, 260)
    c.line_to(256, 96)
    c.line_to(428, 260)
    _stroke(c)
    c.move_to(128, 236)
    c.line_to(128, 424)
    c.line_to(384, 424)
    c.line_to(384, 236)
    _stroke(c)
    c.move_to(222, 262)
    c.line_to(222, 372)
    c.line_to(312, 317)
    c.close_path()
    c.set_source_rgb(1, 1, 1)
    c.fill()


def widget_keep(c):                     # 5.3.0: a shield with a tick
    c.move_to(256, 84)
    c.line_to(404, 140)
    c.line_to(404, 260)
    c.curve_to(404, 346, 340, 404, 256, 436)
    c.curve_to(172, 404, 108, 346, 108, 260)
    c.line_to(108, 140)
    c.close_path()
    _stroke(c)
    c.move_to(188, 260)
    c.line_to(240, 312)
    c.line_to(330, 208)
    _stroke(c, WHITE)


ICONS = {
    'cinema_home': (cinema_home, None, 0, 0),
    'widget_keep': (widget_keep, None, 0, 0),
    'hide_shortcuts': (hide_shortcuts, None, 0, 0),
    'ready_libs': (ready_libs, None, 0, 0),
    'af3_stats': (stats, '', 0, 0),
    'af3_defaultosd': (defaultosd, None, 0, 0),
    'af3_osdpanel':   (osdpanel, None, 0, 0),
    'mr_colours':     (colours, None, 0, 0),
    'mr_ratings':     (ratings, None, 0, 0),
    'mr_logo':        (badge_box, 'LOGO', 104, 256),
    'af3_percent':    (percent, '%', 150, 248),
    'af3_hubcodecs':  (badge_box, 'HDR', 120, 256),
    'youtube_tab':    (youtube, None, 0, 0),
    'dexhub_tab':     (tab_box, 'DEX', 116, 285),
    'dexhub_dexworld': (globe_tab, None, 0, 0),
    'arabic_hub':     (tab_box, 'ع', 170, 270),
    'search_autonext': (autonext, None, 0, 0),
    'search_usenet':  (badge_box, 'NZB', 120, 256),
    'search_folders': (folders, None, 0, 0),
    'af3_lookkeep':   (lookkeep, None, 0, 0),
    'ab_glass':       (glass, None, 0, 0),
    'sec_home':       (home, None, 0, 0),
    'mr_from_af3':    (moon_rows, None, 0, 0),
    'yt_look':        (yt_look, None, 0, 0),
}


def render(name):
    paint, text, size, cy = ICONS[name]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    c = cairo.Context(surf)
    c.set_source_rgb(*BG)
    c.paint()
    paint(c)
    c.new_path()
    buf = bytes(surf.get_data())
    im = Image.frombuffer('RGBA', (S, S), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
    if text:
        d = ImageDraw.Draw(im)
        f = ImageFont.truetype(FONT, size)
        d.text((S // 2, cy), text, font=f, fill=tuple(int(v * 255) for v in WHITE), anchor='mm')
    return im


def main():
    from gen_glass_icons import convert
    names = sys.argv[1:] or sorted(ICONS)
    for n in names:
        p = os.path.join(OUT, n + '.png')
        render(n).save(p)
        convert(p).save(os.path.join(ROOT, 'resources', 'icons_glass', n + '.png'))
    print('menu icons:', len(names))


if __name__ == '__main__':
    main()
