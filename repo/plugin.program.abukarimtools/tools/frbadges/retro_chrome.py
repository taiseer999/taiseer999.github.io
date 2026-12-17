# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Retro Logos (1.0.21): badges the classic media-flags pack has no logo for,
drawn in its own look - a heavy chrome word (the pack's "HEVC" / "MPEG4")
with an optional small blue second line (its "H.265" / "VIDEO")."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'
S = 4                                               # supersampling

# (stop, rgb): bright top, dark horizon just under the middle, light floor
CHROME = ((0.00, (255, 255, 255)), (0.40, (226, 228, 234)), (0.52, (150, 154, 166)),
          (0.58, (118, 122, 136)), (0.80, (204, 208, 218)), (1.00, (250, 250, 252)))
BLUE = ((0.00, (120, 200, 255)), (0.50, (40, 140, 235)), (1.00, (18, 82, 190)))
GOLD = ((0.00, (255, 238, 150)), (0.45, (250, 190, 40)), (0.60, (205, 120, 10)), (1.00, (255, 214, 90)))
RED = ((0.00, (255, 150, 140)), (0.45, (235, 40, 30)), (0.60, (170, 10, 10)), (1.00, (240, 80, 60)))


def _ramp(stops, h):
    ys = np.linspace(0, 1, h)
    out = np.zeros((h, 3), np.float32)
    for i in range(3):
        out[:, i] = np.interp(ys, [s for s, _ in stops], [c[i] for _, c in stops])
    return out


def _word(text, px, stops, track=0.0):
    """One line: gradient fill, dark rim, soft shadow. px = cap height in pixels."""
    f = ImageFont.truetype(FONT, 100 * S)
    cap = f.getbbox('H')
    f = ImageFont.truetype(FONT, int(100 * S * px * S / (cap[3] - cap[1])))
    cap = f.getbbox('H')
    sp = track * px * S
    widths = [f.getlength(ch) for ch in text]
    w = int(sum(widths) + sp * (len(text) - 1)) + 1
    pad = int(px * S * 0.18)
    ch_h = cap[3] - cap[1]
    W, H = w + 2 * pad, ch_h + 2 * pad
    mask = Image.new('L', (W, H))
    d = ImageDraw.Draw(mask)
    x = pad
    for ch, cw in zip(text, widths):
        d.text((x, pad - cap[1]), ch, font=f, fill=255)
        x += cw + sp
    ramp = _ramp(stops, ch_h)
    rgb = np.zeros((H, W, 3), np.uint8)
    rgb[pad:pad + ch_h] = ramp[:, None, :].astype(np.uint8)
    rgb[:pad] = ramp[0]; rgb[pad + ch_h:] = ramp[-1]
    fill = Image.fromarray(rgb).convert('RGBA'); fill.putalpha(mask)
    rim_w = max(3, int(px * S * 0.07)) | 1
    rim_mask = mask.filter(ImageFilter.MaxFilter(rim_w))
    rim = Image.new('RGBA', (W, H), (22, 24, 34, 255)); rim.putalpha(rim_mask)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    sh.putalpha(rim_mask.filter(ImageFilter.GaussianBlur(px * S * 0.06)).point(lambda v: v * 150 // 255))
    out = Image.new('RGBA', (W, H + int(px * S * 0.06)))
    out.alpha_composite(sh, (0, int(px * S * 0.06)))
    out.alpha_composite(rim)
    # a thin highlight on the upper edge, like the pack's polished letters
    hi = Image.new('RGBA', (W, H), (255, 255, 255, 0))
    edge = Image.fromarray(np.clip(np.array(mask, np.int16) - np.roll(np.array(mask, np.int16), 2 * S, 0), 0, 255).astype(np.uint8))
    hi.putalpha(edge.point(lambda v: v * 120 // 255))
    out.alpha_composite(fill); out.alpha_composite(hi)
    return out


def badge(main, sub=None, colour='chrome'):
    """The badge at 4x scale, trimmed; caller resizes."""
    stops = {'chrome': CHROME, 'gold': GOLD, 'red': RED, 'blue': BLUE}[colour]
    top = _word(main, 60, stops, 0.04)
    if not sub:
        return _trim(top)
    bot = _word(sub, 24, BLUE, 0.16)
    if bot.width > top.width * 1.05:              # keep the second line under the word
        s = top.width * 1.05 / bot.width
        bot = bot.resize((int(bot.width * s), int(bot.height * s)), Image.LANCZOS)
    W = max(top.width, bot.width)
    gap = -int(top.height * 0.10)
    out = Image.new('RGBA', (W, top.height + bot.height + gap))
    out.alpha_composite(top, ((W - top.width) // 2, 0))
    out.alpha_composite(bot, ((W - bot.width) // 2, top.height + gap))
    return _trim(out)


def _trim(im):
    bb = im.getchannel('A').point(lambda v: 255 if v > 6 else 0).getbbox()
    im = im.crop(bb)
    return im.resize((max(1, im.width // S), max(1, im.height // S)), Image.LANCZOS)
