# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""resource.images.af3.frbadges 1.0.20 / 1.0.21: the "Retro Logos" style (retro/).

  python3 -I make_retro.py FLAGS-dir frbadges-resources-dir ab-tools-dir

FLAGS-dir is the classic Kodi media-flags pack (audiocodec/ audiochannels/
aspectratio/ extras/ language/ mediatype/ resolution/ videocodec/): the old
glossy brand logos (Dolby, dts, DivX, Blu-ray, HD DVD ...).

Folder layout = the existing glass/ layout (every file the skin reads).
The logos keep the visual weight they have in their own pack: each source
canvas size has one shared vertical band (where the logos of that size sit),
that band is scaled to the 110 px badge height and only the width is
trimmed, so a thin "HDR" word stays smaller than a round Dolby Vision disc.
Wide logos are capped at MAXW and centred on the 110 px height.
Files the pack has no logo for stay the classic fallback copies every style
carries (glass/); lucent_player/ pills it has no logo for are the Lucent
pills, like the other styles. Aspect ratios the pack lacks (1.00 1.19 1.90
2.02) are drawn on its own screen icon in its own text colours.

1.0.21: no more borrowed badges in the player row - what the pack has no
logo for (TS, MKV, AVI, MULTI, AV1, VP9, OPUS, ISO, IMAX, REMUX, CAM ...)
and every language badge (audio + subtitle) are drawn in the pack's own
look (retro_chrome.py: heavy chrome word, small blue second line)."""
import os, sys, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retro_chrome as RC
from babel import Locale
from PIL import Image, ImageDraw, ImageFont

FL, RES, AB = sys.argv[1], sys.argv[2], sys.argv[3]
STYLE = 'retro'
GLASS = os.path.join(RES, 'glass')
LUCENT = os.path.join(AB, 'resources', 'lucent', 'media', 'lucent', 'flags')
OUT = os.path.join(RES, STYLE)
H, MAXW = 110, 440                     # badge height, widest badge
CW, CH = 176, 68                       # Lucent Player box
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
# vertical band (top, bottom) the logos of each canvas size sit in
BAND = {(322, 218): (50, 180), (328, 224): (49, 173), (161, 109): (25, 84), (164, 109): (25, 84),
        (240, 160): (43, 124), (161, 71): (30, 41)}

# ------------------------------------------------------------------ mapping
M = {}


def m(src, *targets):
    for t in targets:
        M[t] = src


AC = lambda n: 'audiocodec/' + n
# audio: same names where the pack has them
for f in os.listdir(os.path.join(FL, 'audiocodec')):
    M['audio/' + f[:-4]] = AC(f[:-4])
m(AC('aac'), *['audio/' + x for x in 'aac_latm aac_lc aac_ltp aac_ssr he_aac he_aac_v2 m4a'.split()])
m(AC('atmos'), 'audio/eac3_ddp_atmos', 'audio/truehd_atmos')
m(AC('dolbytruehd'), 'audio/truehd', 'audio/dolbytruehd', 'audio/mlp')
m(AC('dtsx'), 'audio/dtshd_ma_x', 'audio/dtsx-imax', 'audio/dtshd_ma_x_imax')
m(AC('mp3'), 'audio/mp3float')
m(AC('vorbis'), 'audio/ogg')
m(AC('pcm'), *['audio/' + x for x in 'wav aif aifc aiff cdda'.split()])
# channels: Kodi's channel count
for n in ('0', '1', '2', '3', '4', '5', '6', '7', '8', '10'):
    m('audiochannels/' + n, 'channels/' + n)
# resolution
for n in ('1080', '480', '4k', '540', '576', '720', '8k'):
    m('resolution/' + n, 'resolution/' + n)
m('resolution/4k', 'resolution/2160', 'other/4k')
m('resolution/1080', 'other/1080')
m('resolution/480', 'other/sdtv')
# source: video codecs + media types
for f in os.listdir(os.path.join(FL, 'videocodec')):
    M['source/' + f[:-4]] = 'videocodec/' + f[:-4]
for n in ('3dbd', 'bluray', 'default', 'dvd', 'hddvd', 'hdtv', 'set', 'webtv'):
    m('mediatype/' + n, 'source/' + n)
m('mediatype/4k', 'source/4k')
m('mediatype/3dbd', 'source/bluray3d', 'other/3d')
m('mediatype/bluray', 'source/bluray_flat', 'other/bluray', 'other/bluray_flat', 'other/4k_bluray')
m('mediatype/hdtv', 'source/hdtv_old', 'other/hdtv')
m('mediatype/dvd', 'other/dvd')
m('mediatype/webtv', 'other/web-dl', 'other/4k_web-dl')
m('videocodec/hevc', *['source/' + x for x in 'h265 hev1 hvc1 x265'.split()])
m('videocodec/h264', 'source/avc')
m('videocodec/mpeg2', 'source/h262')
# HDR / extras
m('extras/dv', 'other/dolbyvision')
for n in ('hdr', 'hdr10', 'hdr10plus', 'hlg', 'sdr'):
    m('extras/' + n, 'other/' + n)
m('extras/flag_audio', 'other/soun')
m('extras/flag_subtitle', 'other/subt', 'other/subtd')
# languages: the pack has 20 country flags and no Arabic - a row mixing flags and text pills
# reads as broken, so every language keeps the uniform text pill (glass/)

# Lucent Player pills (AF3 OSD, pause card, footer, Search All, source windows)
LP = {'4K': 'resolution/4k', '8K': 'resolution/8k', '1080P': 'resolution/1080', '720P': 'resolution/720',
      'SD': 'resolution/480', 'DV': 'extras/dv', 'DV2': 'extras/dv', 'HDR10': 'extras/hdr10',
      'HDR10+': 'extras/hdr10plus', 'HLG': 'extras/hlg', 'HDR': 'extras/hdr', 'SDR': 'extras/sdr',
      'HEVC': 'videocodec/hevc', 'AVC': 'videocodec/h264', 'ATMOS': AC('atmos'), 'TRUEHD': AC('dolbytruehd'),
      'DTS-X': AC('dtsx'), 'DTS-HDMA': AC('dtshd_ma'), 'DTS-HDHR': AC('dtshd_hra'), 'DTS-HD': AC('dtshd_ma'),
      'DTS': AC('dts'), 'DD+': AC('eac3'), 'DD': AC('ac3'), 'AAC': AC('aac'), 'FLAC': AC('flac'),
      'PCM': AC('pcm'), 'MP3': AC('mp3'), 'WMA': AC('wma'), '7.1': 'audiochannels/8', '6.1': 'audiochannels/7',
      '5.1': 'audiochannels/6', '2.0': 'audiochannels/2', '1.0': 'audiochannels/1', '3D': 'mediatype/3dbd',
      'BLURAY': 'mediatype/bluray', 'WEB': 'mediatype/webtv',
      'HDTV': 'mediatype/hdtv', 'PDTV': 'mediatype/hdtv', 'DVDRIP': 'mediatype/dvd', 'DIVX': 'videocodec/divx',
      'XVID': 'videocodec/xvid', 'MPEG': 'videocodec/mpeg2video', 'MP4': 'videocodec/mp4v',
      'WMV': 'videocodec/wmv3', '8-BIT': 'extras/8bit', '10-BIT': 'extras/10bit', '12-BIT': 'extras/12bit'}


# 1.0.21: drawn in the pack's look (main word, blue second line or None)
CHROME_LP = {'TS': ('TS', 'MPEG-TS'), 'MKV': ('MKV', 'MATROSKA'), 'AVI': ('AVI', 'VIDEO'),
             'MULTI': ('MULTI', 'AUDIO'), 'AV1': ('AV1', 'VIDEO'), 'VP9': ('VP9', 'WebM'),
             'OPUS': ('OPUS', 'AUDIO'), 'ISO': ('ISO', 'DISC IMAGE'), 'IMAX': ('IMAX', None),
             'REMUX': ('REMUX', 'BLU-RAY'), 'CAM': ('CAM', None), 'SCR': ('SCR', 'SCREENER'),
             'HC': ('HC', 'HARDCODED SUBS'), 'HD-RIP': ('HDRIP', None), 'HYBRID': ('HYBRID', None)}
CHROME_MAIN = {'audio/opus': ('OPUS', 'AUDIO'), 'source/av1': ('AV1', 'VIDEO'), 'source/webm': ('VP9', 'WebM'),
               'channels/5.1.4': ('5.1.4', 'HEIGHT'), 'channels/7.1.4': ('7.1.4', 'HEIGHT'),
               'other/fps': ('HFR', 'HIGH FRAME RATE'), 'other/vhs': ('VHS', None)}
_EN = Locale('en').languages
TO2 = {'alb': 'sq', 'sqi': 'sq', 'ara': 'ar', 'arm': 'hy', 'hye': 'hy', 'baq': 'eu', 'bos': 'bs', 'bul': 'bg',
       'cat': 'ca', 'chi': 'zh', 'zho': 'zh', 'cro': 'hr', 'hrv': 'hr', 'cze': 'cs', 'dan': 'da', 'deu': 'de',
       'ger': 'de', 'dut': 'nl', 'nld': 'nl', 'ell': 'el', 'gre': 'el', 'eng': 'en', 'est': 'et', 'fas': 'fa',
       'per': 'fa', 'fin': 'fi', 'fra': 'fr', 'fre': 'fr', 'heb': 'he', 'hin': 'hi', 'hun': 'hu', 'ice': 'is',
       'isl': 'is', 'ind': 'id', 'ita': 'it', 'jap': 'ja', 'jpn': 'ja', 'kaz': 'kk', 'kor': 'ko', 'lav': 'lv',
       'lit': 'lt', 'ltz': 'lb', 'mac': 'mk', 'mkd': 'mk', 'mal': 'ml', 'may': 'ms', 'msa': 'ms', 'nob': 'no',
       'nor': 'no', 'pol': 'pl', 'por': 'pt', 'rom': 'ro', 'ron': 'ro', 'rum': 'ro', 'rus': 'ru', 'scc': 'sr',
       'ser': 'sr', 'srp': 'sr', 'slk': 'sk', 'slo': 'sk', 'slv': 'sl', 'spa': 'es', 'swe': 'sv', 'tam': 'ta',
       'tel': 'te', 'tha': 'th', 'thai': 'th', 'tur': 'tr', 'ukr': 'uk', 'vie': 'vi', 'foa': 'fo'}
TAG3 = {}                                           # 2-letter -> the usual 3-letter tag
for k, v in TO2.items():
    if len(k) == 3 and v not in TAG3 and k not in ('rom', 'scc', 'ser', 'jap', 'nob', 'slo', 'cro', 'foa'):
        TAG3[v] = k


def lang_label(code):
    if code in ('fallback', 'und', 'unk'):
        return ('???', 'LANGUAGE')
    if code in ('pb', 'pt-br'):
        return ('POR', 'BRAZIL')
    two = TO2.get(code, code)
    name = {'no': 'Norwegian'}.get(two) or _EN.get(two) or code
    tag = code if len(code) == 3 and code != 'thai' else TAG3.get(two, code)
    return (tag.upper()[:3], name.upper())


# ------------------------------------------------------------------ drawing
def alpha_bbox(im, t=12):
    return im.getchannel('A').point(lambda v: 255 if v > t else 0).getbbox()


def band_crop(im):
    """Trim the width; keep the canvas size's shared band (widened when the logo sticks out)."""
    bb = alpha_bbox(im)
    if not bb:
        return im
    top, bot = BAND.get(im.size, (bb[1], bb[3]))
    return im.crop((bb[0], min(top, bb[1]), bb[2], max(bot, bb[3])))


def fit(im, h, maxw):
    s = h / im.height
    if im.width * s > maxw:
        s = maxw / im.width
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def badge(rel):
    """Main set: 110 px high, trimmed width."""
    im = Image.open(os.path.join(FL, rel + '.png')).convert('RGBA')
    im = band_crop(im)
    im = fit(im, H, MAXW)
    if im.height == H:
        return im
    c = Image.new('RGBA', (im.width, H)); c.alpha_composite(im, (0, (H - im.height) // 2))
    return c


def pill(rel):
    """Lucent Player box: 176x68, logo centred."""
    im = fit(band_crop(Image.open(os.path.join(FL, rel + '.png')).convert('RGBA')), CH, CW)
    c = Image.new('RGBA', (CW, CH)); c.alpha_composite(im, ((CW - im.width) // 2, (CH - im.height) // 2))
    return c


def chrome_main(main, sub):
    im = RC.badge(main, sub)
    im = fit(im, H if sub else int(H * 0.66), MAXW)
    c = Image.new('RGBA', (im.width, H)); c.alpha_composite(im, (0, (H - im.height) // 2))
    return c


def chrome_pill(main, sub):
    im = fit(RC.badge(main, sub), 60 if sub else 40, CW - 6)
    c = Image.new('RGBA', (CW, CH)); c.alpha_composite(im, ((CW - im.width) // 2, (CH - im.height) // 2))
    return c


def aspect(ratio):
    """The pack's aspect badge (screen icon over N.NN:1) for a ratio it does not ship."""
    ref = Image.open(os.path.join(FL, 'aspectratio', '1.85.png')).convert('RGBA')
    a = np.array(ref)
    txt_top, txt_bot = 126, 178                  # rows of the "1.85:1" text in the pack
    out = Image.new('RGBA', ref.size); out.paste(ref.crop((0, 0, ref.width, 121)), (0, 0))
    label = ratio + ':1'
    size = 40
    f = ImageFont.truetype(FONT, size)
    while f.getbbox('1')[3] - f.getbbox('1')[1] < (txt_bot - txt_top) and size < 120:
        size += 1; f = ImageFont.truetype(FONT, size)
    bb = f.getbbox(label)
    mask = Image.new('L', ref.size)
    ImageDraw.Draw(mask).text(((ref.width - (bb[2] - bb[0])) / 2 - bb[0], txt_top - f.getbbox('1')[1]),
                              label, font=f, fill=255)
    # the pack's own vertical colour ramp, row by row
    col = np.zeros((ref.height, 3), np.float32)
    for y in range(ref.height):
        yy = min(max(y, txt_top), txt_bot - 1)
        px = a[yy][a[yy, :, 3] > 200][:, :3]
        col[y] = px.mean(0) if len(px) else (220, 220, 225)
    rgb = np.repeat(col[:, None, :], ref.width, 1).astype(np.uint8)
    t = Image.fromarray(rgb).convert('RGBA'); t.putalpha(mask)
    out.alpha_composite(t)
    return out


# ------------------------------------------------------------------ build
shutil.rmtree(OUT, ignore_errors=True)
made = fb = 0
missing = []
for root, _d, files in os.walk(GLASS):
    for fn in files:
        rel = os.path.relpath(os.path.join(root, fn), GLASS).replace(os.sep, '/')
        if not fn.endswith('.png') or rel.startswith(('lucent_player/', 'aspectratio/')):
            continue
        key = rel[:-4]
        dst = os.path.join(OUT, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
        if key in CHROME_MAIN:
            chrome_main(*CHROME_MAIN[key]).save(dst); made += 1; continue
        if key.startswith('other/language/') and fn != 'diffuse.png':
            chrome_main(*lang_label(fn[:-4])).save(dst); made += 1; continue
        src = M.get(key)
        if src and os.path.isfile(os.path.join(FL, src + '.png')):
            badge(src).save(dst); made += 1
        else:
            shutil.copyfile(os.path.join(GLASS, rel), dst); fb += 1; missing.append(key)

ar = os.path.join(OUT, 'aspectratio'); os.makedirs(ar)
for f in ('fallback.png', '0.00.png'):
    shutil.copyfile(os.path.join(GLASS, 'aspectratio', f), os.path.join(ar, f))
drawn = []
for f in sorted(os.listdir(os.path.join(GLASS, 'aspectratio'))):
    r = f[:-4]
    if f in ('fallback.png', '0.00.png'):
        continue
    p = os.path.join(FL, 'aspectratio', f)
    if os.path.isfile(p):
        badge('aspectratio/' + r).save(os.path.join(ar, f))
    else:
        tmp = aspect(r)
        im = fit(band_crop(tmp), H, MAXW)
        c = Image.new('RGBA', (im.width, H)); c.alpha_composite(im, (0, (H - im.height) // 2))
        c.save(os.path.join(ar, f)); drawn.append(r)

lp = os.path.join(OUT, 'lucent_player'); os.makedirs(lp)
lpfb = []
for f in sorted(os.listdir(os.path.join(GLASS, 'lucent_player'))):
    n = f[:-4]
    if n in CHROME_LP:
        chrome_pill(*CHROME_LP[n]).save(os.path.join(lp, f))
    elif n in LP:
        pill(LP[n]).save(os.path.join(lp, f))
    else:
        src = os.path.join(LUCENT, f)
        shutil.copyfile(src if os.path.isfile(src) else os.path.join(GLASS, 'lucent_player', f), os.path.join(lp, f))
        lpfb.append(n)
print('retro: mapped', made, 'fallback', fb, 'aspect drawn', drawn)
print('fallback files:', ' '.join(sorted(missing)))
print('lucent_player Lucent pills:', ' '.join(lpfb))
