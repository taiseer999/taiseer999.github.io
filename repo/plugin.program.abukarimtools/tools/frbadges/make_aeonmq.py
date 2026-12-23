# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""resource.images.af3.frbadges 1.0.26: aeonmq/ - the media flags of the skin
Aeon MQ 9 by MarcosQui (CC BY-SA 4.0 / GPL-2.0), fitted to AF3's badge slots.
The pictures this makes stay under CC BY-SA 4.0 (LICENSE.Aeon-MQ-9.txt).

  python3 make_aeonmq.py frbadges-resources-dir aeonmq9-textures-dir flag-icons-4x3-dir

What Aeon has no flag for (REMUX, MKV, CAM, Dolby Vision 2, 7.1.2 ...) is drawn
in its own manner: a slanted wide word over a silver plate, chrome words, its
coloured rings. Languages: Aeon's country flag + the code; the few countries it
lacks come from flag-icons (MIT). Needs cairocffi, Michroma (OFL), Inter,
DejaVu Sans and rsvg-convert."""
import io, math, os, shutil, subprocess, sys
import cairocffi as cairo
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); RES, TEX, FI = sys.argv[1:4]
sys.argv = [sys.argv[0], RES, '']
ns = {'__file__': os.path.join(HERE, 'make_122.py')}
_src = open(ns['__file__'], encoding='utf-8').read()
exec(compile(_src[:_src.index("SRC = os.path.join(RES, 'glass')")], 'make_122', 'exec'), ns)
LP, C, rr = ns['LP'], ns['C'], ns['rr']
A = os.path.join(TEX, 'flags')
RED = ((255, 60, 50), (238, 0, 0), (170, 0, 0)); GOLD = ((255, 236, 150), (240, 184, 40), (176, 116, 10))
BLUE = ((130, 224, 255), (24, 160, 220), (8, 92, 160)); CHROME = ((255, 255, 255), (244, 244, 246), (176, 178, 184))
SILVER = ((236, 236, 236), (206, 206, 206), (172, 172, 172))


def crop(im, thr=24):
    b = im.getchannel('A').point(lambda v: 255 * (v > thr)).getbbox(); return im.crop(b) if b else im


def art(p, box=None):
    im = Image.open(os.path.join(A, p + '.png')).convert('RGBA'); return crop(im.crop(box) if box else im)


def surf(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h)); return s, cairo.Context(s)


def pil(s):
    b = io.BytesIO(); s.write_to_png(b); return Image.open(io.BytesIO(b.getvalue())).convert('RGBA')


def grad(x, y0, y1, cols):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, col in zip((0, .5, 1), cols):
        g.add_color_stop_rgb(o, *[v / 255 for v in col])
    x.set_source(g)


def glyphs(x, t, size, slant, font='Michroma', bold=False):
    x.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    x.set_font_matrix(cairo.Matrix(size, 0, -slant * size, size, 0, 0)); x.new_path(); x.move_to(0, 0); x.text_path(t)
    return x.path_extents()


def word(t, cols, slant=0.0, h=64, wide=1.0):
    """a wide heavy word, cap height h, soft dark edge like Aeon's own. Only the
    upright strokes are thickened (S stays open, not an 8), letters spaced for it"""
    lw, fat, gap = h * .06, h * .055, h * .07
    _s, x = surf(1, 1); e = glyphs(x, 'H', 100, 0); size = (h - lw) / (e[3] - e[1]) * 100
    pos, at = [], 0.0
    for ch in t:
        glyphs(x, ch, size, 0); pos.append((ch, at)); at += x.text_extents(ch)[4] + gap
    m = h * .5; s, x = surf(at + 2 * m + h * slant, h * 1.5 + 2 * m); x.translate(m, m + h)
    x.set_line_join(cairo.LINE_JOIN_MITER); x.set_miter_limit(3)

    def run(dy, width):
        for k in (-1, -.5, 0, .5, 1):
            for ch, px in pos:
                x.save(); x.translate(px + k * fat, dy); glyphs(x, ch, size, slant); x.restore()
                x.set_line_width(width); x.stroke_preserve(); x.fill()
    x.set_source_rgba(0, 0, 0, 1); x.push_group(); run(h * .03, lw + h * .09); x.pop_group_to_source(); x.paint_with_alpha(.6)
    grad(x, -h, 0, cols); run(0, lw)
    im = crop(pil(s), 8)
    return im if wide == 1 else im.resize((round(im.width * wide), im.height), Image.LANCZOS)


def plate(t, w, h=46, slant=.22):
    """the silver plate under Aeon's HD / SD: slanted left edge, round right"""
    s, x = surf(w, h); r = h * .24
    x.move_to(h * slant, 1); x.line_to(w - 1 - r, 1); x.arc(w - 1 - r, 1 + r, r, -math.pi / 2, 0)
    x.line_to(w - 1, h - 1 - r); x.arc(w - 1 - r, h - 1 - r, r, 0, math.pi / 2); x.line_to(1, h - 1); x.close_path()
    grad(x, 0, h, SILVER); x.fill()
    e = glyphs(x, t, h * .74, 0, 'Inter', True); k = min(1, (w - h * .7) / (e[2] - e[0]))
    e = glyphs(x, t, h * .74 * k, 0, 'Inter', True); x.new_path()
    x.translate((w + h * .1) / 2 - (e[0] + e[2]) / 2, h / 2 - (e[1] + e[3]) / 2)
    glyphs(x, t, h * .74 * k, 0, 'Inter', True); x.set_source_rgb(.07, .07, .08); x.fill()
    return pil(s)


def over(top, under, gap):
    w = max(top.width, under.width); im = Image.new('RGBA', (w, top.height + gap + under.height))
    im.alpha_composite(top, ((w - top.width) // 2, 0)); im.alpha_composite(under, ((w - under.width) // 2, top.height + gap)); return im


def beside(a, b, gap):
    h = max(a.height, b.height); im = Image.new('RGBA', (a.width + gap + b.width, h))
    im.alpha_composite(a, (0, (h - a.height) // 2)); im.alpha_composite(b, (a.width + gap, (h - b.height) // 2)); return im


def scale(im, h=None, w=None):
    k = h / im.height if h else w / im.width
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def plated(top, label, cols, slant=.22):
    t = word(top, cols, slant); w = max(t.width + 14, 150)
    return over(t, plate(label, w), 5)


def disc(p, *lines):
    """Aeon's Dolby disc is unreadable at 41 px: the disc, and its word beside it"""
    ls = [word(t, CHROME, h=54 if len(lines) == 1 else 44) for t in lines]
    t = ls[0]
    for l in ls[1:]:
        t = over(t, l, 14)
    return beside(scale(art(p), h=150), t, 14)


def rings(t):
    """Aeon's channel flag with a number it does not have: its rings, front halves over"""
    base = Image.open(os.path.join(A, 'audiochannels/1.png')).convert('RGBA'); r = crop(base); w, h = r.size
    s, x = surf(w, h); y = 95 - 2
    for rx, ry, lw, col in ((116, 21, 6, (214, 78, 50)), (84, 15, 6, (222, 206, 50)), (54, 9, 6, (70, 140, 66))):
        x.save(); x.translate(w / 2, y - (116 - rx) * .11); x.scale(rx, ry); x.new_path(); x.arc(0, 0, 1, 0, 2 * math.pi); x.restore()
        x.set_source_rgb(*[v / 255 for v in col]); x.set_line_width(lw); x.stroke()
    im = pil(s); n = word(t, CHROME, h=68, wide=.82)
    if n.width > w - 6:
        n = scale(n, w=w - 6)
    im.alpha_composite(n, ((w - n.width) // 2, 72 - n.height)); return im


def lighten_vp9():
    """VP is drawn almost black: chrome it, the player is dark"""
    im = art('videocodec/vp9'); px = im.load()
    for yy in range(im.height):
        for xx in range(im.width):
            r, g, b, a = px[xx, yy]
            if a and max(r, g, b) - min(r, g, b) < 24:
                v = int(250 - 74 * yy / im.height); px[xx, yy] = (v, v, v, a)
    return im


def aspect(v):
    p = 'aspectratio/' + v
    if os.path.isfile(os.path.join(A, p + '.png')):
        return art(p)
    r = float(v); h = 60 if r < 1.6 else 58 - (r - 1.6) * 8; w = h * r; s, x = surf(w + 8, h + 8)
    x.rectangle(6, 6, w - 4, h - 4); x.set_source_rgb(.96, .96, .97); x.set_line_width(6); x.stroke_preserve()
    grad(x, 0, h, ((112, 128, 160), (74, 92, 136), (44, 60, 104))); x.fill()
    return over(pil(s), scale(word(v + ':1', CHROME, h=50, wide=.80), h=52), 6)


# language file -> Aeon's flag; two letters: flag-icons
FLAG = {'ALB': 'al', 'ARM': 'am', 'BAQ': 'es-pv', 'BUL': 'language/bul', 'BOS': 'ba', 'CAT': 'es-ct', 'CHI': 'language/chi', 'CRO': 'language/hrv',
        'CZE': 'language/cze', 'DAN': 'language/dan', 'GER': 'language/ger', 'DUT': 'language/dut', 'GRE': 'language/gre', 'ENG': 'language/eng',
        'SPA': 'language/spa', 'EST': 'language/est', 'PER': 'language/per', 'FIN': 'language/fin', 'FIL': 'countries/philippines', 'FAO': 'fo',
        'FRE': 'language/fre', 'HEB': 'language/heb', 'HIN': 'countries/india', 'HUN': 'language/hun', 'ICE': 'language/iceland',
        'IND': 'countries/indonesia', 'ITA': 'language/ita', 'JPN': 'language/jpn', 'KAZ': 'countries/kazakhstan', 'KOR': 'language/kor',
        'LAV': 'lv', 'LTZ': 'countries/luxembourg', 'LIT': 'countries/lithuania', 'MKD': 'mk', 'MAL': 'countries/india', 'MAY': 'countries/malaysia',
        'NOR': 'language/nor', 'POL': 'language/pol', 'POR': 'language/por', 'RUM': 'countries/romania', 'RUS': 'language/rus',
        'SRP': 'countries/serbia', 'SLO': 'countries/slovakia', 'SLV': 'countries/slovenia', 'SWE': 'language/swe', 'TAM': 'countries/india',
        'TEL': 'countries/india', 'THA': 'countries/thailand', 'TUR': 'countries/turkey', 'UKR': 'ua', 'URD': 'pk', 'VIE': 'vn'}
FW, FH = 126, 86


def cloth(code, name):
    if code == 'ARA':                                      # no one country's flag: the letter Ain on green
        s, x = surf(FW, FH); grad(x, 0, FH, ((20, 150, 80), (0, 118, 58), (0, 92, 44))); x.paint()
        x.select_font_face('DejaVu Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); x.set_font_size(76); e = x.text_extents('ع')
        x.move_to(FW / 2 - e[0] - e[2] / 2, FH / 2 - e[1] - e[3] / 2); x.set_source_rgb(1, 1, 1); x.show_text('ع'); im = pil(s)
    else:
        src = 'language/pob' if name == 'BRAZILIAN' else FLAG[code]
        if '/' in src:
            im = Image.open(os.path.join(A, src + '.png')).convert('RGBA')
        else:
            im = Image.open(io.BytesIO(subprocess.check_output(['rsvg-convert', '-w', '504', os.path.join(FI, src + '.svg')]))).convert('RGBA')
            im = im.crop((0, 18, 504, 362))
        im = im.resize((FW, FH), Image.LANCZOS)
    k = 4; m = Image.new('L', (FW * k, FH * k)); ImageDraw.Draw(m).rounded_rectangle((0, 0, FW * k - 1, FH * k - 1), 9 * k, fill=255)
    e = Image.new('L', m.size); ImageDraw.Draw(e).rounded_rectangle((0, 0, FW * k - 1, FH * k - 1), 9 * k, outline=150, width=2 * k)
    im.putalpha(m.resize(im.size, Image.LANCZOS)); w = Image.new('RGBA', im.size, (255, 255, 255, 0)); w.putalpha(e.resize(im.size, Image.LANCZOS))
    im.alpha_composite(w); return im


def language(code, name):
    im = Image.new('RGBA', (343, 110)); t = scale(word(code, CHROME, h=48), h=56)
    if t.width > 190:
        t = t.resize((190, t.height), Image.LANCZOS)
    f = cloth(code, name); x = (343 - FW - 20 - t.width) // 2
    im.alpha_composite(f, (x, (110 - FH) // 2)); im.alpha_composite(t, (x + FW + 20, (110 - t.height) // 2)); return im


def fit(im, w, h, mx, my):
    k = min((w - 2 * mx) / im.width, (h - 2 * my) / im.height); im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    out = Image.new('RGBA', (w, h)); out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2)); return out


HD = (0, 0, 322, 124)                                      # the red word above the plate
def sd288():
    top = art('resolution/480', HD); return over(top, plate('288p', 172, 50), 3)


V, U, M, R, T = 'videocodec/', 'audiocodec/', 'musiccodec/', 'resolution/', 'mediatype/'
uhd = lambda: art(T + '4kuhd')
hdr10p = lambda: crop(Image.open(os.path.join(TEX, 'codecs/hdr10plus.png')).convert('RGBA'))
hlg = lambda: crop(Image.open(os.path.join(TEX, 'codecs/hlg.png')).convert('RGBA'))
# badge -> Aeon's picture, or how to draw it
P = {'8K': R + '8k', '4K': R + '4k', '1080P': R + '1080', '720P': R + '720', 'SD': lambda: art(R + '480', HD),
     'DV': lambda: disc('extras/dv', 'VISION'), 'DV2': lambda: disc('extras/dv', 'VISION', '2'),
     'HDR10+': hdr10p, 'HDR10': 'extras/hdr10', 'HDR': 'extras/hdr', 'HLG': hlg, 'SDR': 'extras/sdr',
     'ATMOS': lambda: disc(U + 'atmos', 'ATMOS'), 'TRUEHD': U + 'truehd', 'DTS-X': U + 'dtsx', 'DTS-HDMA': U + 'dtshd_ma', 'DTS-HDHR': U + 'dtshd_hra',
     'DTS-HD': lambda: art(U + 'dtshd_ma', (0, 0, 322, 146)), 'DTS': U + 'dts', 'DD+': U + 'eac3', 'DD': U + 'ac3', 'FLAC': U + 'flac', 'PCM': U + 'pcm',
     'OPUS': U + 'opus', 'AAC': U + 'aac', 'MP3': U + 'mp3', 'WMA': U + 'wma',
     '7.1': 'audiochannels/8', '6.1': 'audiochannels/7', '5.1': 'audiochannels/6', '2.0': 'audiochannels/2', '1.0': 'audiochannels/1',
     'REMUX': lambda: word('REMUX', GOLD, .22), 'HYBRID': lambda: word('HYBRID', BLUE, .22), 'MULTI': lambda: word('MULTI', CHROME, .22),
     'ISO': lambda: plated('ISO', 'DISC IMAGE', GOLD), 'BLURAY': T + 'bluray', 'WEB': T + 'webdl', 'HDTV': T + 'hdtv',
     'PDTV': lambda: plated('PDTV', 'DIGITAL TV', BLUE), 'HD-RIP': lambda: plated('HD', 'RIP', RED), 'DVDRIP': T + 'dvd',
     'HC': lambda: plated('HC', 'HARDSUB', RED), 'SCR': lambda: plated('SCR', 'SCREENER', RED), 'CAM': lambda: plated('CAM', 'CAMERA', RED),
     'IMAX': R + 'imax', 'AV1': V + 'av1', 'HEVC': V + 'hevc', 'VP9': lighten_vp9, 'AVC': V + 'h264', 'MPEG': V + 'mpeg video', 'XVID': V + 'xvid',
     'DIVX': V + 'divx', 'WMV': V + 'wmv3', '12-BIT': 'extras/12bit', '10-BIT': 'extras/10bit', '8-BIT': 'extras/8bit',
     '3D': lambda: art(T + '3dbd', (0, 97, 322, 218)), 'MKV': lambda: plated('MKV', 'VIDEO', BLUE), 'MP4': U + 'mp4v',
     'TS': lambda: plated('TS', 'VIDEO', BLUE), 'AVI': lambda: plated('AVI', 'VIDEO', BLUE)}
# OSD / footer files whose picture is not the one of the same-named Aeon file
F = {'resolution/2160': P['4K'], 'resolution/288': sd288, 'other/1080': P['1080P'], 'other/4k': P['4K'], 'source/4k': P['4K'], 'other/sdtv': T + 'sdtv',
     'other/dolbyvision': P['DV'], 'other/hdr10plus': hdr10p, 'other/hlg': hlg, 'other/3d': P['3D'], 'source/bluray3d': T + '3dbd',
     'other/4k_bluray': lambda: over(uhd(), scale(word('BLU-RAY', BLUE, .22), h=58), 14), 'other/4k_web-dl': lambda: over(uhd(), scale(art(T + 'webdl'), h=62), 14),
     'other/web-dl': T + 'webdl', 'other/bluray_flat': T + 'bluray', 'source/bluray_flat': T + 'bluray', 'source/hdtv_old': T + 'hdtv',
     'other/fps': lambda: plated('HFR', 'HIGH FPS', BLUE), 'other/soun': lambda: plated('DUAL', 'AUDIO', CHROME),
     'other/subt': lambda: plated('MULTI', 'SUBTITLES', CHROME), 'other/subtd': lambda: plated('MULTI', 'SUBTITLES', CHROME),
     'audio/atmos': P['ATMOS'], 'audio/eac3_ddp_atmos': lambda: disc(U + 'atmos', 'ATMOS', 'DD+'), 'audio/truehd_atmos': lambda: disc(U + 'atmos', 'ATMOS', 'TrueHD'),
     'audio/dtsx-imax': lambda: over(art(U + 'dtsx'), scale(art(R + 'imax'), w=104), 8), 'audio/mlp': M + 'mlp', 'audio/m4a': M + 'm4a',
     'audio/he_aac_v2': U + 'aac', 'audio/aac_latm': U + 'aac', 'audio/aac_ltp': U + 'aac', 'audio/aac_ssr': U + 'aac',
     'channels/10': lambda: rings('7.1.2'), 'channels/5.1.4': lambda: rings('5.1.4'), 'channels/7.1.4': lambda: rings('7.1.4'),
     'source/webm': lighten_vp9, 'source/vp9': lighten_vp9, 'source/avc': P['AVC'], 'source/avc1': P['AVC'], 'source/x264-2': V + 'x264',
     'source/h263': lambda: plated('H.263', 'VIDEO', BLUE), 'source/h262': V + 'mpeg2video', 'source/mpeg2': V + 'mpeg2video', 'source/v_mpeg2': V + 'mpeg2video'}
F['audio/dtshd_ma_x_imax'] = F['audio/dtsx-imax']; F['audio/dtshd_ma_x'] = U + 'dtsx'
for n in 'h265 hev1 hvc1 x265'.split():
    F['source/' + n] = V + 'hevc'
CLASSIC = {'resolution': [R], 'other': [T, 'extras/', R], 'source': [V, T, U], 'audio': [U, M], 'channels': ['audiochannels/']}


def picture(v):
    return v() if callable(v) else art(v)


def classic(r):
    if r in F:
        return picture(F[r])
    d, n = r.split('/', 1)
    for g in CLASSIC[d]:
        if os.path.isfile(os.path.join(A, g + n + '.png')):
            return art(g + n)
    raise SystemExit('no picture for ' + r)


def stream(kind):
    """Arabic sound / Arabic subtitles: Aeon's speaker / subtitle sign + AR"""
    i = art('extras/flag_audio2' if kind == 'AUD-AR' else 'extras/flag_subtitle')
    return beside(scale(i, h=70 if kind == 'AUD-AR' else 60), word('AR', CHROME, h=62), 16)


if __name__ == '__main__':
    SRC = os.path.join(RES, 'tinted'); OUT = os.path.join(RES, 'aeonmq'); done = copied = 0
    for d, _s, files in os.walk(SRC):
        for f in sorted(files):
            r = os.path.relpath(os.path.join(d, f), SRC).replace(os.sep, '/')[:-4]; dst = os.path.join(OUT, r + '.png'); os.makedirs(os.path.dirname(dst), exist_ok=True)
            if r.startswith('lucent_player/'):
                n = r[14:]; im = fit(stream(n) if n in ('AUD-AR', 'SUB-AR') else picture(P[n]), 176, 68, 6, 2)
            elif r not in C:
                copied += 1; print('kept', r); shutil.copyfile(os.path.join(SRC, r + '.png'), dst); continue
            elif r.startswith('other/language/'):
                im = language(C[r][2], C[r][1])
            elif r.startswith('aspectratio/'):
                im = fit(aspect(r[12:]), 236, 110, 8, 4)
            else:
                p = classic(r); k = min(104 / p.height, 272 / p.width); w = max(150, round(p.width * k) + 12); im = fit(p, w, 110, 6, 3)
            im.save(dst); done += 1
    print('made', done, 'kept', copied)
