# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""AB Tools 5.2.84: the outline side menu icons and the rounded plates of the custom layout of the YouTube TV
window (resources/youtube_tv/media). White on transparent; icons 96 px on a 24-unit grid, named rail_<the YouTube
add-on's icon name>. Run from the add-on root:  python3 tools/gen_tizentube_rail.py"""
import math
import os
import sys

import cairocffi as cairo

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join('resources', 'youtube_tv', 'media')
S = 96
LINE = 1.9


def surface(w=S, h=S, units=24.0):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    if units:
        ctx.scale(w / units, w / units)
    ctx.set_source_rgba(1, 1, 1, 1)
    ctx.set_line_width(LINE)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, ctx


def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


def line(c, *points):
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.stroke()


def poly(c, *points):
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.close_path()


def circle(c, x, y, r, fill=False):
    c.new_sub_path()
    c.arc(x, y, r, 0, 2 * math.pi)
    c.fill() if fill else c.stroke()


def play(c, x, y, r):
    poly(c, (x - r * .6, y - r), (x + r, y), (x - r * .6, y + r))
    c.fill()


def search(c):
    circle(c, 10.5, 10.5, 6.5)
    line(c, (15.4, 15.4), (20.5, 20.5))


def home(c):
    poly(c, (3.8, 10.2), (12, 3.6), (20.2, 10.2), (20.2, 20.2), (14.6, 20.2), (14.6, 14), (9.4, 14), (9.4, 20.2),
         (3.8, 20.2))
    c.stroke()


def shorts(c):
    rrect(c, 6.2, 2.8, 11.6, 18.4, 3.4)
    c.stroke()
    play(c, 12, 12, 3)


def subscriptions(c):
    line(c, (7, 3), (17, 3))
    line(c, (5, 6.2), (19, 6.2))
    rrect(c, 3, 9.4, 18, 11.6, 2)
    c.stroke()
    play(c, 12, 15.2, 2.9)


def library(c):
    rrect(c, 6.4, 3, 14.6, 14.6, 2)
    c.stroke()
    line(c, (3, 7), (3, 19.4), (4.6, 21), (17, 21))
    play(c, 13.7, 10.3, 3.1)


def history(c):
    circle(c, 12, 12, 9)
    line(c, (12, 6.8), (12, 12.2), (15.8, 14.6))


def account(c):
    circle(c, 12, 12, 9.2)
    circle(c, 12, 9.4, 3.2)
    c.arc(12, 20, 6.2, math.pi * 1.13, math.pi * 1.87)
    c.stroke()


def gaming(c):
    rrect(c, 2.6, 6.8, 18.8, 10.8, 5.2)
    c.stroke()
    line(c, (6, 12.2), (10, 12.2))
    line(c, (8, 10.2), (8, 14.2))
    circle(c, 14.8, 13.6, 1.15, True)
    circle(c, 17.4, 10.8, 1.15, True)


def movies(c):
    rrect(c, 3, 4.4, 18, 15.6, 2)
    c.stroke()
    line(c, (3.4, 9.6), (20.6, 9.6))
    for x in (6.4, 11.4, 16.4):
        line(c, (x, 4.8), (x + 1.6, 9.4))


def music(c):
    line(c, (9, 17.4), (9, 5.4), (19.4, 3.2), (19.4, 15.2))
    circle(c, 6.5, 17.6, 2.6)
    circle(c, 16.9, 15.4, 2.6)


def news(c):
    rrect(c, 3, 4, 18, 16, 2)
    c.stroke()
    rrect(c, 6.2, 7.4, 4.8, 4.8, .5)
    c.stroke()
    line(c, (14, 8), (17.8, 8))
    line(c, (14, 11.6), (17.8, 11.6))
    line(c, (6.4, 16), (17.8, 16))


def podcasts(c):
    rrect(c, 9, 2.8, 6, 11.4, 3)
    c.stroke()
    c.arc(12, 11.2, 6.6, 0, math.pi)
    c.stroke()
    line(c, (12, 17.8), (12, 21.2))
    line(c, (8.6, 21.2), (15.4, 21.2))


def live(c):
    circle(c, 12, 12, 2, True)
    for r in (5.4, 9.2):
        for a in (0, math.pi):
            c.new_sub_path()
            c.arc(12, 12, r, a - .82, a + .82)
            c.stroke()


def sports(c):
    c.move_to(7, 3.4)
    c.line_to(17, 3.4)
    c.line_to(17, 9)
    c.arc(12, 9, 5, 0, math.pi)
    c.close_path()
    c.stroke()
    line(c, (7, 5.4), (3.6, 5.4), (3.6, 7.4), (7, 10.6))
    line(c, (17, 5.4), (20.4, 5.4), (20.4, 7.4), (17, 10.6))
    line(c, (12, 14.2), (12, 20.4))
    line(c, (8, 20.4), (16, 20.4))


def topic(c):
    for x in (3.6, 13.6):
        for y in (3.6, 13.6):
            rrect(c, x, y, 6.8, 6.8, 1.4)
            c.stroke()


def settings(c):
    teeth, outer, inner = 8, 9.6, 7.3
    points = []
    for i in range(teeth):
        mid = 2 * math.pi * i / teeth
        for r, d in ((inner, -.27), (outer, -.17), (outer, .17), (inner, .27)):
            points.append((12 + r * math.cos(mid + d), 12 + r * math.sin(mid + d)))
    poly(c, *points)
    c.stroke()
    circle(c, 12, 12, 3.1)


def plate(name, w, h, r):
    """A white rounded plate (or a picture's mask)."""
    surf, c = surface(w, h, None)
    rrect(c, 0, 0, w, h, r)
    c.fill()
    surf.write_to_png(os.path.join(OUT, name + '.png'))


def frame():
    """The focused tile's frame: 8 px, right around the picture's rounded corners."""
    surf, c = surface(96, 96, None)
    rrect(c, 0, 0, 96, 96, 24)
    rrect(c, 8, 8, 80, 80, 16)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.fill()
    surf.write_to_png(os.path.join(OUT, 'frame.png'))


def bookmark(c):
    poly(c, (5.4, 3.4), (18.6, 3.4), (18.6, 20.6), (12, 16.2), (5.4, 20.6))
    c.stroke()


def people(c):
    circle(c, 9, 8, 3.6)
    c.arc(9, 20, 6.4, math.pi, 2 * math.pi)
    c.close_path()
    c.stroke()
    c.arc(15.6, 8, 3.6, -math.pi * .5, math.pi * .5)
    c.stroke()
    c.move_to(17.4, 14.2)
    c.curve_to(20, 15, 21.6, 17.4, 21.6, 20)
    c.stroke()


def small(name, draw):
    surf, c = surface(64, 64)
    c.set_line_width(2.4)
    draw(c)
    surf.write_to_png(os.path.join(OUT, name + '.png'))


def box_on(c):
    rrect(c, 2, 2, 20, 20, 3)
    c.fill()
    c.set_operator(cairo.OPERATOR_CLEAR)
    c.set_line_width(2.8)
    line(c, (6.8, 12.4), (10.4, 16), (17.4, 8.4))


def box_off(c):
    rrect(c, 3.2, 3.2, 17.6, 17.6, 2.4)
    c.stroke()


if __name__ == '__main__':
    for fn in (search, home, shorts, subscriptions, library, history, account, gaming, movies, music, news, podcasts,
               live, sports, topic, settings, bookmark, people):
        surface_, ctx_ = surface()
        fn(ctx_)
        surface_.write_to_png(os.path.join(OUT, 'rail_%s.png' % fn.__name__))
    frame()
    plate('pill', 72, 72, 36)
    plate('card', 32, 32, 13)
    plate('badge', 20, 20, 7)
    plate('sheet', 72, 72, 30)
    plate('round_mask', 128, 128, 26)
    plate('tile_mask', 528, 297, 16)
    small('chev_right', lambda c: line(c, (9, 5), (16, 12), (9, 19)))
    small('chev_left', lambda c: line(c, (15, 5), (8, 12), (15, 19)))
    small('box_on', box_on)
    small('box_off', box_off)
