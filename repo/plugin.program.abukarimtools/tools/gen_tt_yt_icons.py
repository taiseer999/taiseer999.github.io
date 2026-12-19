# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""AB Tools 5.2.41: icons for the YouTube TV style player bar (white on transparent, 96 px, 24-unit grid)."""
import math
import sys

import cairocffi as cairo

OUT = sys.argv[1] if len(sys.argv) > 1 else "resources/skins/Default/media"   # run from the add-on root
S = 96
K = S / 24.0          # one grid unit
LW = 2.0 * K          # YouTube TV's outline weight


def surface():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surf)
    ctx.scale(K, K)
    ctx.set_source_rgba(1, 1, 1, 1)
    ctx.set_line_width(2.0)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, ctx


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def save(surf, name):
    surf.write_to_png('%s/abk_tt_%s.png' % (OUT, name))


def gear():
    surf, ctx = surface()
    cx = cy = 12
    teeth, r_out, r_in = 8, 10.2, 7.9
    ctx.new_path()
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        half = math.pi / teeth
        for da, r in ((-half * 0.95, r_in), (-half * 0.5, r_out), (half * 0.5, r_out), (half * 0.95, r_in)):
            ctx.line_to(cx + r * math.cos(a + da), cy + r * math.sin(a + da))
    ctx.close_path()
    ctx.stroke()
    ctx.arc(cx, cy, 3.2, 0, 2 * math.pi)
    ctx.stroke()
    save(surf, 'yt_settings')


def cc():
    surf, ctx = surface()
    rrect(ctx, 2.5, 4.5, 19, 15, 2.5)
    ctx.stroke()
    ctx.set_line_width(1.9)
    for x0 in (9.3, 16.6):         # two "C"
        ctx.new_sub_path()
        ctx.arc(x0 - 2.0, 12, 2.6, math.radians(40), math.radians(320))
        ctx.stroke()
    save(surf, 'yt_cc')


def heart_path(ctx):
    ctx.move_to(12, 20.5)
    ctx.curve_to(5.5, 15.5, 2.5, 12.5, 2.5, 8.6)
    ctx.curve_to(2.5, 5.6, 4.8, 3.6, 7.4, 3.6)
    ctx.curve_to(9.3, 3.6, 11.0, 4.6, 12, 6.2)
    ctx.curve_to(13.0, 4.6, 14.7, 3.6, 16.6, 3.6)
    ctx.curve_to(19.2, 3.6, 21.5, 5.6, 21.5, 8.6)
    ctx.curve_to(21.5, 12.5, 18.5, 15.5, 12, 20.5)
    ctx.close_path()


def thanks():
    surf, ctx = surface()
    heart_path(ctx)
    ctx.stroke()
    # a small "$" inside the heart (Super Thanks)
    ctx.set_line_width(1.6)
    ctx.move_to(14.0, 9.0)
    ctx.curve_to(13.6, 8.2, 12.8, 7.9, 12.0, 7.9)
    ctx.curve_to(10.8, 7.9, 10.0, 8.6, 10.0, 9.5)
    ctx.curve_to(10.0, 11.5, 14.1, 10.6, 14.1, 12.7)
    ctx.curve_to(14.1, 13.6, 13.2, 14.3, 12.0, 14.3)
    ctx.curve_to(11.0, 14.3, 10.2, 13.9, 9.9, 13.1)
    ctx.stroke()
    ctx.move_to(12, 6.6)
    ctx.line_to(12, 7.9)
    ctx.move_to(12, 14.3)
    ctx.line_to(12, 15.6)
    ctx.stroke()
    save(surf, 'yt_thanks')


def bookmark(filled=False):
    surf, ctx = surface()
    ctx.move_to(5.5, 3.5)
    ctx.line_to(18.5, 3.5)
    ctx.line_to(18.5, 20.8)
    ctx.line_to(12, 16.3)
    ctx.line_to(5.5, 20.8)
    ctx.close_path()
    ctx.fill() if filled else ctx.stroke()
    save(surf, 'yt_saved' if filled else 'yt_save')


def sparkle():
    surf, ctx = surface()

    def star(cx, cy, r):
        ctx.move_to(cx, cy - r)
        ctx.curve_to(cx + r * 0.12, cy - r * 0.12, cx + r * 0.12, cy - r * 0.12, cx + r, cy)
        ctx.curve_to(cx + r * 0.12, cy + r * 0.12, cx + r * 0.12, cy + r * 0.12, cx, cy + r)
        ctx.curve_to(cx - r * 0.12, cy + r * 0.12, cx - r * 0.12, cy + r * 0.12, cx - r, cy)
        ctx.curve_to(cx - r * 0.12, cy - r * 0.12, cx - r * 0.12, cy - r * 0.12, cx, cy - r)
        ctx.close_path()
        ctx.fill()
    star(12, 12, 10)
    save(surf, 'yt_ask')


def comments():
    surf, ctx = surface()
    ctx.move_to(5, 3.5)
    ctx.line_to(19, 3.5)
    ctx.curve_to(20.4, 3.5, 21, 4.1, 21, 5.5)
    ctx.line_to(21, 15)
    ctx.curve_to(21, 16.4, 20.4, 17, 19, 17)
    ctx.line_to(9.5, 17)
    ctx.line_to(5.5, 20.6)
    ctx.line_to(5.5, 17)
    ctx.line_to(5, 17)
    ctx.curve_to(3.6, 17, 3, 16.4, 3, 15)
    ctx.line_to(3, 5.5)
    ctx.curve_to(3, 4.1, 3.6, 3.5, 5, 3.5)
    ctx.close_path()
    ctx.stroke()
    for y, x1 in ((8, 17), (12.2, 14)):
        ctx.move_to(7, y)
        ctx.line_to(x1, y)
    ctx.stroke()
    save(surf, 'yt_comments')


def thumb(down=False, filled=False):
    surf, ctx = surface()
    if down:                         # the like thumb turned upside down
        ctx.translate(0, 24)
        ctx.scale(1, -1)
    # cuff
    rrect(ctx, 2.5, 10, 4, 10.5, 1.0)
    ctx.fill() if filled else ctx.stroke()
    # hand
    ctx.move_to(8.5, 10.2)
    ctx.line_to(12.3, 3.6)
    ctx.curve_to(13.8, 3.2, 15.2, 4.2, 14.9, 6.0)
    ctx.line_to(14.2, 9.6)
    ctx.line_to(19.2, 9.6)
    ctx.curve_to(20.6, 9.6, 21.6, 10.9, 21.3, 12.2)
    ctx.line_to(19.7, 19.0)
    ctx.curve_to(19.4, 20.0, 18.6, 20.5, 17.6, 20.5)
    ctx.line_to(8.5, 20.5)
    ctx.close_path()
    ctx.fill() if filled else ctx.stroke()
    name = 'yt_dislike' if down else 'yt_like'
    save(surf, name + ('_on' if filled else ''))


def transport():
    # play
    surf, ctx = surface()
    ctx.move_to(7.5, 4.5)
    ctx.line_to(19.5, 12)
    ctx.line_to(7.5, 19.5)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_line_width(1.6)
    ctx.stroke()
    save(surf, 'yt_play')
    # pause
    surf, ctx = surface()
    rrect(ctx, 6.2, 4.5, 3.8, 15, 1.0)
    rrect(ctx, 14.0, 4.5, 3.8, 15, 1.0)
    ctx.fill()
    save(surf, 'yt_pause')
    # previous / next: a bar and a triangle
    for name, flip in (('yt_prev', False), ('yt_next', True)):
        surf, ctx = surface()
        if flip:
            ctx.translate(24, 0)
            ctx.scale(-1, 1)
        rrect(ctx, 5.0, 5.0, 2.6, 14, 0.8)
        ctx.fill()
        ctx.move_to(19.0, 5.2)
        ctx.line_to(9.6, 12)
        ctx.line_to(19.0, 18.8)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_line_width(1.4)
        ctx.stroke()
        save(surf, name)
    # stop (5.2.42): a rounded square
    surf, ctx = surface()
    rrect(ctx, 5.5, 5.5, 13, 13, 1.6)
    ctx.fill()
    save(surf, 'yt_stop')


def pill():
    """White capsule, 136 x 68: border 34 in Kodi keeps the ends round at any width."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 136, 68)
    ctx = cairo.Context(surf)
    ctx.set_source_rgba(1, 1, 1, 1)
    rrect(ctx, 0, 0, 136, 68, 34)
    ctx.fill()
    surf.write_to_png('%s/abk_tt_capsule.png' % OUT)
    # the seek bar's knob
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
    ctx = cairo.Context(surf)
    ctx.set_source_rgba(1, 1, 1, 1)
    ctx.arc(32, 32, 31, 0, 2 * math.pi)
    ctx.fill()
    surf.write_to_png('%s/abk_tt_dot.png' % OUT)


def gradient_top():
    """Shade behind the title at the top: dark at the top edge, clear by 300 px."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 512)
    ctx = cairo.Context(surf)
    grad = cairo.LinearGradient(0, 0, 0, 512)
    grad.add_color_stop_rgba(0, 0, 0, 0, 0.62)
    grad.add_color_stop_rgba(0.45, 0, 0, 0, 0.28)
    grad.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(grad)
    ctx.paint()
    surf.write_to_png('%s/abk_tt_gradtop.png' % OUT)


gear(); cc(); thanks(); bookmark(); bookmark(True); sparkle(); comments()
thumb(); thumb(filled=True); thumb(True); thumb(True, True); transport(); pill(); gradient_top()
