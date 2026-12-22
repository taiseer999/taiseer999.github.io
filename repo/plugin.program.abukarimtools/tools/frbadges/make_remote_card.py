# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Picker card of the downloaded Badges-Nuvio style: its name and author only -
none of the set's own pictures are shipped.   make_remote_card.py OUT.png"""
import os, sys
OUT = sys.argv[1]; sys.argv = [sys.argv[0], '', '']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_previews as mp
from PIL import Image, ImageDraw, ImageFont
F = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
im = mp.backdrop('default'); d = ImageDraw.Draw(im); c = mp.W // 2
d.line((c, 96, c, 190), fill='white', width=14)
d.line((c - 38, 154, c, 194, c + 38, 154), fill='white', width=14, joint='curve')
d.line((c - 66, 230, c + 66, 230), fill='white', width=14)
d.text((c, 318), 'Badges-Nuvio', font=ImageFont.truetype(F % 'Bold', 76), fill='white', anchor='mm')
d.text((c, 392), 'Vincent Grimond  ·  GitHub', font=ImageFont.truetype(F % 'Medium', 38), fill=(200, 208, 226), anchor='mm')
mp.player_bar(im, False)
mp.round_top(im).quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG).save(OUT, optimize=True)
