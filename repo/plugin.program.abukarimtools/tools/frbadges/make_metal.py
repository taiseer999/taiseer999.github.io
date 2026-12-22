# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""resource.images.af3.frbadges 1.0.23: metal/ - the badges the Badges-Nuvio
style has no picture for (MKV, aspect ratio, languages, FLAC, CAM, Arabic ...),
drawn here as metallic lettering with blue icons and no frame, so they sit
beside its chrome logos. Not a style of its own in the picker: it is the base
flagstyle_remote.py builds "vincent" on.

  python3 make_metal.py frbadges-resources-dir

Pictures are drawn on the shape of the slot they are shown in (lucent_player
176x68, languages 128:41, aspect ratio 88:41), so the row keeps even gaps."""
import math, os, shutil, sys
import cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__)); RES = sys.argv[1]
sys.argv = [sys.argv[0], RES, '']
ns = {'__file__': os.path.join(HERE, 'make_122.py')}
src = open(ns['__file__'], encoding='utf-8').read()
exec(compile(src[:src.index("SRC = os.path.join(RES, 'glass')")], 'make_122', 'exec'), ns)
LP, C, rr, save = ns['LP'], ns['C'], ns['rr'], ns['save']
# metal: top, above the middle, below it (the dark band), bottom
METAL = {'info': ((255, 255, 255), (205, 208, 214), (150, 154, 162), (236, 238, 242)),
         'gold': ((255, 240, 190), (232, 188, 92), (176, 126, 40), (250, 214, 128)),
         'blue': ((205, 232, 255), (84, 164, 240), (30, 98, 190), (120, 190, 255)),
         'green': ((214, 255, 190), (112, 204, 74), (48, 138, 34), (150, 230, 110)),
         'orange': ((255, 226, 190), (250, 156, 60), (206, 96, 14), (255, 180, 96)),
         'red': ((255, 210, 205), (240, 92, 84), (176, 30, 30), (255, 130, 120))}
CODEC = {'AV1', 'VP9', 'XviD', 'DivX', 'MPEG', 'WMV', 'MPEG-2', 'MPEG-4', 'MPEG-1', 'VC-1', 'WMV HD', 'ProRes', 'Theora'}


def path(x, t, size, slant=0.0):
    x.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    x.set_font_matrix(cairo.Matrix(size, 0, -slant * size, size, 0, 0))
    x.new_path(); x.move_to(0, 0); x.text_path(t); return x.path_extents()


def paint(x, y0, y1, tier):
    """fill the current path with the metal, thin dark edge under it"""
    p = x.copy_path()
    x.set_line_join(cairo.LINE_JOIN_ROUND); x.set_line_width((y1 - y0) * .10); x.set_source_rgba(0, 0, 0, .55); x.stroke()
    g = cairo.LinearGradient(0, y0, 0, y1); a, b, c, d = METAL[tier]
    for o, col in ((0, a), (.46, b), (.54, c), (1, d)):
        g.add_color_stop_rgb(o, *[v / 255 for v in col])
    x.append_path(p); x.set_source(g); x.fill()


def word(x, t, size, maxw, cx, mid, tier, slant=0.0):
    e = path(x, t, size, slant)
    if e[2] - e[0] > maxw:
        size *= maxw / (e[2] - e[0]); e = path(x, t, size, slant)
    c = path(x, 'H', size); cap = -c[1]
    e = path(x, t, size, slant)
    x.save(); x.translate(cx - (e[0] + e[2]) / 2, mid + cap / 2)
    path(x, t, size, slant); paint(x, -cap, 0, tier); x.restore()


def icon(x, kind, cx, cy, k):
    x.new_path(); x.save(); x.translate(cx, cy); x.scale(k, k)
    g = cairo.LinearGradient(0, -18, 0, 18)
    for o, col in ((0, (.52, .80, 1)), (1, (.05, .36, .74))):
        g.add_color_stop_rgb(o, *col)
    x.set_source(g); x.set_line_cap(cairo.LINE_CAP_ROUND); x.set_line_join(cairo.LINE_JOIN_ROUND); x.set_line_width(4)
    if kind == 'AUD-AR':
        x.arc(0, 1, 14.5, math.pi, 0); x.stroke()
        for s in (-1, 1):
            rr(x, s * 13.5 - 5, 0, 10, 16, 4); x.fill()
    elif kind == 'SUB-AR':
        rr(x, -18, -15, 36, 26, 7); x.stroke()
        x.move_to(-9, 11); x.line_to(-9, 19); x.line_to(0, 11); x.close_path(); x.fill()
        x.set_line_width(3.4)
        for y, a, b in ((-6, -10, 10), (2, -10, 4)):
            x.move_to(a, y); x.line_to(b, y); x.stroke()
    else:                                                  # globe: a language
        x.set_line_width(3)
        x.arc(0, 0, 16, 0, 2 * math.pi); x.stroke()
        x.save(); x.scale(.46, 1); x.arc(0, 0, 16, 0, 2 * math.pi); x.restore(); x.stroke()
        for y, w in ((-6.5, 14.3), (6.5, 14.3)):
            x.move_to(-w, y); x.line_to(w, y); x.stroke()
    x.restore()


def new(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h)); return s, cairo.Context(s)


def badge(spec, h, w=None):
    slant = .20 if spec[-1] in CODEC else 0.0
    if w is None:
        _s, x = new(1, 1); e = path(x, spec[-1], h * (.80 if len(spec) == 2 else .60), slant); w = max(h * 1.3, e[2] - e[0] + h * .16)
    s, x = new(w, h)
    if len(spec) == 2:
        word(x, spec[1], h * .80, w - h * .14, w / 2, h / 2, spec[0], slant)
    else:
        word(x, spec[1], h * .33, w - h * .2, w / 2, h * .20, 'info'); word(x, spec[2], h * .60, w - h * .14, w / 2, h * .66, spec[0])
    return s


def with_icon(kind, t, w, h):
    s, x = new(w, h); size = h * .74; e = path(x, t, size); tw = e[2] - e[0]; iw, gap = h * .60, h * .16
    left = (w - iw - gap - tw) / 2
    icon(x, kind, left + iw / 2, h / 2, h / 64); word(x, t, size, tw + 1, left + iw + gap + tw / 2, h / 2, 'info')
    return s


SRC = os.path.join(RES, 'tinted'); OUT = os.path.join(RES, 'metal'); shutil.rmtree(OUT, ignore_errors=True)
for d, _s, files in os.walk(SRC):
    for f in sorted(files):
        r = os.path.relpath(os.path.join(d, f), SRC).replace(os.sep, '/')[:-4]; dst = os.path.join(OUT, r + '.png')
        n = r[14:] if r.startswith('lucent_player/') else ''
        if n in ('AUD-AR', 'SUB-AR'):
            save(with_icon(n, 'AR', 176, 68), dst)
        elif n:
            save(badge(LP[n], 68, 176), dst)
        elif r.startswith('other/language/') and r in C:
            save(with_icon('globe', C[r][2], 343, 110), dst)
        elif r.startswith('aspectratio/') and r in C:
            s, x = new(236, 110); word(x, C[r][1], 72, 186, 118, 55, 'info'); save(s, dst)
        elif r in C:
            save(badge(C[r], 110), dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(os.path.join(SRC, r + '.png'), dst)
print('ok')
