# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""One colour for a title, out of its picture: the most lively one, made light enough to read as small text on black.
The rule (hue kept, saturation at least 0.60, lightness 0.64) is Nuvio KE's AmbientAccent."""
import colorsys
import io
import re
import urllib.request

import xbmcvfs

from resources.lib import common as c

GOLD = 'FFDDB45F'
_MADE = {}
# what can be chosen in place of the title's own colour
READY = (('gold', GOLD), ('blue', 'FF6FB1FF'), ('turquoise', 'FF55D0CE'), ('green', 'FF62D28F'), ('orange', 'FFFFA25C'), ('red', 'FFFF6B70'), ('pink', 'FFFF8CC6'), ('purple', 'FFB58CFF'), ('silver', 'FFD5DBE6'))
fixed = ''                                  # the colour that was chosen, '' for the title's own


def choose(name):
    global fixed
    fixed = dict(READY).get(name, '')
    return fixed or GOLD


def _bytes(link):
    if 'image.tmdb.org' in link:
        link = re.sub(r'(/t/p/)[^/]+/', r'\g<1>w300/', link)
        with urllib.request.urlopen(urllib.request.Request(link, headers={'User-Agent': 'Kodi'}), timeout=8) as r:
            return r.read(2000000)
    f = xbmcvfs.File(link)
    try:
        return bytes(f.readBytes(12000000))
    finally:
        f.close()


def accent(link):
    """'FFRRGGBB' for a picture, gold when it has no colour to speak of or cannot be read."""
    if fixed or not link:
        return fixed or GOLD
    if link in _MADE:
        return _MADE[link]
    color = GOLD
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(_bytes(link)))
        im.draft('RGB', (160, 90))
        im = im.convert('RGB').resize((96, 54)).quantize(24).convert('RGB')
        best = 0
        for n, rgb in im.getcolors(96 * 54):
            h, light, s = colorsys.rgb_to_hls(*[v / 255 for v in rgb])
            if s < .28 or not .14 < light < .88:
                continue
            score = s * (1 - abs(light - .5)) * n ** .35
            if score > best:
                best = score
                color = 'FF%02X%02X%02X' % tuple(int(v * 255 + .5) for v in colorsys.hls_to_rgb(h, .64, max(s, .60)))
    except ImportError:
        pass
    except Exception as e:                          # a picture that is no picture, a server that does not answer
        c.log('no colour from a picture: %r' % e)
    if len(_MADE) > 400:
        _MADE.clear()
    _MADE[link] = color
    return color


def known(link):
    return fixed or _MADE.get(link, GOLD)
