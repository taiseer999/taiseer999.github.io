# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""AB Tools 5.2.45: icons for the TizenTube layout of the YouTube TV window (resources/youtube_tv/media).
White on transparent, 96 px, 24-unit grid. Run from the add-on root:  python3 tools/gen_tizentube_icons.py"""
import math
import os
import sys

import cairocffi as cairo

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join('resources', 'youtube_tv', 'media')
S = 96
K = S / 24.0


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
    surf.write_to_png(os.path.join(OUT, name + '.png'))


def tune():
    """Three sliders: TizenTube's settings."""
    surf, ctx = surface()
    for y, knob in ((6, 15), (12, 8), (18, 13)):
        ctx.move_to(3.5, y)
        ctx.line_to(20.5, y)
        ctx.stroke()
        ctx.arc(knob, y, 2.6, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.set_operator(cairo.OPERATOR_CLEAR)
        ctx.fill_preserve()
        ctx.set_operator(cairo.OPERATOR_OVER)
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.stroke()
    save(surf, 'tt_tune')


def logo():
    """The settings window's mark: the sliders on a red rounded square."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surf)
    ctx.scale(K, K)
    ctx.set_source_rgba(1.0, 0.0, 0.2, 1)
    rrect(ctx, 1, 1, 22, 22, 6)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 1)
    ctx.set_line_width(1.8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for y, knob in ((7.5, 14.5), (12, 9), (16.5, 13)):
        ctx.move_to(6, y)
        ctx.line_to(18, y)
        ctx.stroke()
        ctx.arc(knob, y, 2.0, 0, 2 * math.pi)
        ctx.fill()
    save(surf, 'tt_logo')


def space():
    surf, ctx = surface()
    ctx.move_to(3.5, 10)
    ctx.line_to(3.5, 15.5)
    ctx.line_to(20.5, 15.5)
    ctx.line_to(20.5, 10)
    ctx.stroke()
    save(surf, 'kb_space')


def backspace():
    surf, ctx = surface()
    ctx.move_to(8, 5)
    ctx.line_to(20, 5)
    ctx.curve_to(21, 5, 21.5, 5.5, 21.5, 6.5)
    ctx.line_to(21.5, 17.5)
    ctx.curve_to(21.5, 18.5, 21, 19, 20, 19)
    ctx.line_to(8, 19)
    ctx.line_to(2.5, 12)
    ctx.close_path()
    ctx.stroke()
    for a, b in (((11, 9), (17, 15)), ((17, 9), (11, 15))):
        ctx.move_to(*a)
        ctx.line_to(*b)
    ctx.stroke()
    save(surf, 'kb_backspace')


def sec_look():
    """A palette."""
    surf, ctx = surface()
    ctx.move_to(12, 3)
    ctx.curve_to(6.5, 3, 3, 7, 3, 12)
    ctx.curve_to(3, 17, 7, 21, 11.5, 21)
    ctx.curve_to(13.2, 21, 13.6, 19.8, 12.8, 18.6)
    ctx.curve_to(12, 17.4, 12.6, 15.8, 14.4, 15.8)
    ctx.line_to(16.5, 15.8)
    ctx.curve_to(19.4, 15.8, 21, 14, 21, 11.4)
    ctx.curve_to(21, 6.6, 17, 3, 12, 3)
    ctx.close_path()
    ctx.stroke()
    for x, y in ((7.5, 11), (10, 7), (14.5, 7), (17, 10.5)):
        ctx.arc(x, y, 1.4, 0, 2 * math.pi)
        ctx.fill()
    save(surf, 'sec_look')


def sec_previews():
    """A screen with a play triangle."""
    surf, ctx = surface()
    rrect(ctx, 2.5, 4.5, 19, 13, 2)
    ctx.stroke()
    ctx.move_to(10, 8)
    ctx.line_to(15, 11)
    ctx.line_to(10, 14)
    ctx.close_path()
    ctx.fill()
    ctx.move_to(8, 20.5)
    ctx.line_to(16, 20.5)
    ctx.stroke()
    save(surf, 'sec_previews')


def sec_player():
    """A play button in a circle."""
    surf, ctx = surface()
    ctx.arc(12, 12, 9.5, 0, 2 * math.pi)
    ctx.stroke()
    ctx.move_to(10, 8)
    ctx.line_to(16, 12)
    ctx.line_to(10, 16)
    ctx.close_path()
    ctx.fill()
    save(surf, 'sec_player')


def sec_sb():
    """A shield with a tick (SponsorBlock)."""
    surf, ctx = surface()
    ctx.move_to(12, 2.5)
    ctx.line_to(20, 5.5)
    ctx.line_to(20, 11)
    ctx.curve_to(20, 16, 16.5, 19.5, 12, 21.5)
    ctx.curve_to(7.5, 19.5, 4, 16, 4, 11)
    ctx.line_to(4, 5.5)
    ctx.close_path()
    ctx.stroke()
    ctx.move_to(8.5, 12)
    ctx.line_to(11, 14.5)
    ctx.line_to(15.5, 9.5)
    ctx.stroke()
    save(surf, 'sec_sb')


def sec_more():
    """A box with an arrow going out (settings elsewhere)."""
    surf, ctx = surface()
    ctx.move_to(11, 4)
    ctx.line_to(5.5, 4)
    ctx.curve_to(4.5, 4, 4, 4.5, 4, 5.5)
    ctx.line_to(4, 18.5)
    ctx.curve_to(4, 19.5, 4.5, 20, 5.5, 20)
    ctx.line_to(18.5, 20)
    ctx.curve_to(19.5, 20, 20, 19.5, 20, 18.5)
    ctx.line_to(20, 13)
    ctx.stroke()
    ctx.move_to(14, 4)
    ctx.line_to(20, 4)
    ctx.line_to(20, 10)
    ctx.move_to(20, 4)
    ctx.line_to(11, 13)
    ctx.stroke()
    save(surf, 'sec_more')


def kodi_keyboard():
    """A keyboard (5.2.52): Kodi's own keyboard for Search."""
    surf, ctx = surface()
    rrect(ctx, 2.5, 5.5, 19, 13, 2)
    ctx.stroke()
    for y in (9, 12):
        for x in (6, 9, 12, 15, 18):
            ctx.rectangle(x - 0.9, y - 0.9, 1.8, 1.8)
    ctx.fill()
    ctx.move_to(8, 15.3)
    ctx.line_to(16, 15.3)
    ctx.stroke()
    save(surf, 'kb_kodi')


os.makedirs(OUT, exist_ok=True)
kodi_keyboard(); tune(); logo(); space(); backspace(); sec_look(); sec_previews(); sec_player(); sec_sb(); sec_more()
