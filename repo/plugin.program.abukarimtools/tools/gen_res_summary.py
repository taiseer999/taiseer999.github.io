# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""5.2.1: Search All's resolution summary (under the plot) - one colour per
resolution, so 4K / 1080p / 720p / SD tell apart at a glance (the Lucent
flags have 4K filled green and the others all the same outlined green).
Made from resources/lucent/media/lucent/flags/<RES>.png: the label stays,
the pill is filled with the resolution's colour.

    python3 tools/gen_res_summary.py      (needs Pillow)
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'resources', 'lucent', 'media', 'lucent', 'flags')
OUT = os.path.join(ROOT, 'resources', 'lucent', 'media', 'lucent', 'flags_sum')
COLOURS = {'4K': (16, 185, 129),      # green
           '1080P': (59, 130, 246),   # blue
           '720P': (234, 88, 12),     # orange
           'SD': (100, 116, 139)}     # slate
GREEN_R = 16                          # red channel of the flags' green


def make(name):
    shape = Image.open(os.path.join(SRC, '4K.png')).convert('RGBA')        # the filled pill
    src = Image.open(os.path.join(SRC, name + '.png')).convert('RGBA')
    w, h = src.size
    col = COLOURS[name]
    out = Image.new('RGBA', (w, h))
    sp, pp, op = src.load(), shape.load(), out.load()
    for y in range(h):
        for x in range(w):
            a = pp[x, y][3]
            r, g, b = col
            if 14 < x < w - 15 and 8 < y < h - 9:        # inside: the label
                sr, _sg, _sb, sa = sp[x, y]
                t = max(0.0, min(1.0, (sr - GREEN_R) / (235.0 - GREEN_R))) * (sa / 255.0 if name == '4K' else
                                                                               min(1.0, sa / 160.0))
                r = int(r + (255 - r) * t)
                g = int(g + (255 - g) * t)
                b = int(b + (255 - b) * t)
            op[x, y] = (r, g, b, a)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    for n in COLOURS:
        make(n).save(os.path.join(OUT, n + '.png'))
    print('resolution summary:', len(COLOURS))


if __name__ == '__main__':
    main()
