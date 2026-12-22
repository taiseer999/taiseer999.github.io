# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""resource.images.af3.frbadges 1.0.22: the Tinted style + the Arabic stream badges.

  python3 make_122.py frbadges-resources-dir ab-tools-dir

- tinted/      drawn here from scratch (text + simple shapes, Inter font): a dark
               pill whose colour tells the QUALITY - gold > blue > green >
               orange > red; light grey = information only
- AUD-AR.png / SUB-AR.png in every style's lucent_player/ and in AB Tools'
  lucent/flags: Arabic audio / Arabic subtitles (Search All + source windows)
Files with no wording of their own (counters, unknown marks) stay the
fallback copies every style carries. Needs cairocffi and the Inter font."""
import math, os, shutil, sys
import cairocffi as cairo
HERE = os.path.dirname(os.path.abspath(__file__))
RES, AB = sys.argv[1], sys.argv[2]
TIER = {'gold': (255, 205, 72), 'blue': (92, 170, 255), 'green': (84, 214, 140),
        'orange': (255, 158, 74), 'red': (255, 104, 104), 'info': (190, 210, 240)}
G, B, N, O, X, I = 'gold', 'blue', 'green', 'orange', 'red', 'info'
# lucent_player pills: (tier, label) or (tier, small top line, big line)
LP = {'8K': (G, '8K'), '4K': (G, '4K'), '1080P': (B, '1080p'), '720P': (N, '720p'), 'SD': (X, 'SD'),
      'DV': (G, 'DOLBY', 'VISION'), 'DV2': (G, 'DOLBY', 'VISION 2'), 'HDR10+': (G, 'HDR10+'), 'HDR10': (B, 'HDR10'),
      'HDR': (N, 'HDR'), 'HLG': (O, 'HLG'), 'SDR': (I, 'SDR'),
      'ATMOS': (G, 'DOLBY', 'ATMOS'), 'TRUEHD': (B, 'TrueHD'), 'DTS-X': (G, 'DTS:X'), 'DTS-HDMA': (B, 'DTS-HD', 'MASTER'),
      'DTS-HDHR': (N, 'DTS-HD', 'HI-RES'), 'DTS-HD': (N, 'DTS-HD'), 'DTS': (O, 'DTS'), 'DD+': (N, 'DD+'), 'DD': (O, 'DD'),
      'FLAC': (B, 'FLAC'), 'PCM': (B, 'PCM'), 'OPUS': (N, 'OPUS'), 'AAC': (O, 'AAC'), 'MP3': (X, 'MP3'), 'WMA': (X, 'WMA'),
      '7.1': (G, '7.1'), '6.1': (B, '6.1'), '5.1': (N, '5.1'), '2.0': (O, '2.0'), '1.0': (X, '1.0'),
      'REMUX': (G, 'REMUX'), 'ISO': (G, 'ISO'), 'BLURAY': (B, 'BluRay'), 'WEB': (N, 'WEB'), 'HYBRID': (B, 'HYBRID'),
      'HDTV': (O, 'HDTV'), 'PDTV': (O, 'PDTV'), 'HD-RIP': (O, 'HDRip'), 'DVDRIP': (O, 'DVD'),
      'HC': (X, 'HC'), 'SCR': (X, 'SCR'), 'CAM': (X, 'CAM'), 'IMAX': (G, 'IMAX'),
      'AV1': (G, 'AV1'), 'HEVC': (B, 'HEVC'), 'VP9': (B, 'VP9'), 'AVC': (N, 'AVC'), 'MPEG': (O, 'MPEG'),
      'XVID': (X, 'XviD'), 'DIVX': (X, 'DivX'), 'WMV': (X, 'WMV'),
      '12-BIT': (G, '12-bit'), '10-BIT': (B, '10-bit'), '8-BIT': (I, '8-bit'),
      '3D': (I, '3D'), 'MULTI': (I, 'MULTI'), 'MKV': (I, 'MKV'), 'MP4': (I, 'MP4'), 'TS': (I, 'TS'), 'AVI': (I, 'AVI')}
# OSD / footer files: label -> the files that show it
C = {}


def c(spec, folder, names):
    for n in names.split(','):
        C['%s/%s' % (folder, n)] = LP[spec] if isinstance(spec, str) else spec


c('1080P', 'resolution', '1080'); c('4K', 'resolution', '2160,4k'); c('8K', 'resolution', '8k'); c('720P', 'resolution', '720')
for r in ('576', '540', '480', '288'):
    c((X, r + 'p'), 'resolution', r)
c('1080P', 'other', '1080'); c('4K', 'other', '4k'); c('4K', 'source', '4k'); c('SD', 'other', 'sdtv')
c('DV', 'other', 'dolbyvision'); c('HDR', 'other', 'hdr'); c('HDR10', 'other', 'hdr10'); c('HDR10+', 'other', 'hdr10plus')
c('HLG', 'other', 'hlg'); c('SDR', 'other', 'sdr'); c('3D', 'other', '3d'); c('3D', 'source', '3dbd,bluray3d')
c((G, '4K BluRay'), 'other', '4k_bluray'); c((G, '4K WEB'), 'other', '4k_web-dl'); c('WEB', 'other', 'web-dl'); c('WEB', 'source', 'webtv')
c('BLURAY', 'other', 'bluray,bluray_flat'); c('BLURAY', 'source', 'bluray,bluray_flat'); c('DVDRIP', 'other', 'dvd'); c('DVDRIP', 'source', 'dvd')
c('HDTV', 'other', 'hdtv'); c('HDTV', 'source', 'hdtv,hdtv_old'); c((O, 'HD DVD'), 'source', 'hddvd'); c((X, 'VHS'), 'other', 'vhs')
c((I, 'HFR'), 'other', 'fps'); c((I, 'DUAL'), 'other', 'soun'); c((I, 'MULTI SUB'), 'other', 'subt,subtd')
c('AAC', 'audio', 'aac,aac_latm,aac_lc,aac_ltp,aac_ssr,he_aac,he_aac_v2,m4a'); c('DD', 'audio', 'ac3,dolbydigital'); c('DD+', 'audio', 'eac3')
c('ATMOS', 'audio', 'atmos'); c((G, 'DD+', 'ATMOS'), 'audio', 'eac3_ddp_atmos'); c((G, 'TrueHD', 'ATMOS'), 'audio', 'truehd_atmos')
c('TRUEHD', 'audio', 'truehd,dolbytruehd,mlp'); c((O, 'DOLBY', 'PRO LOGIC'), 'audio', 'dolbypro,dolbyprologic')
c('DTS', 'audio', 'dts,dca'); c('DTS-HDMA', 'audio', 'dtshd_ma,dtshdma,dtsma'); c('DTS-HDHR', 'audio', 'dtshd_hra')
c('DTS-X', 'audio', 'dtsx,dts_x,dtshd_ma_x'); c((G, 'DTS:X', 'IMAX'), 'audio', 'dtsx-imax,dtshd_ma_x_imax')
c('FLAC', 'audio', 'flac'); c('OPUS', 'audio', 'opus'); c('PCM', 'audio', 'pcm,pcm_s16be,pcm_s16le,pcm_s24le,pcm_u8')
c('MP3', 'audio', 'mp3,mp3float'); c('WMA', 'audio', 'wma,wma2,wma3,wmapro,wmav2'); c('WMA', 'source', 'wmapro,wmav2')
for t, names in ((B, 'alac:ALAC,ape:APE,shn:SHN,wv:WavPack,wav:WAV,aif:AIFF,aifc:AIFF,aiff:AIFF,cdda:CD'),
                 (N, 'vorbis:Vorbis,ogg:OGG'), (O, 'mpc:MPC,mp1:MP1,mp2:MP2,mpeg audio:MPEG,mp42:MP4,mp43:MP4,mp4v:MP4'),
                 (X, 'avs:AVS,cook:COOK,ra:RealAudio'), (B, 'vc-1:VC-1')):
    for p in names.split(','):
        f, lab = p.split(':'); c((t, lab), 'audio', f)
for f, t, lab in (('1', X, '1.0'), ('2', O, '2.0'), ('3', O, '2.1'), ('4', O, '4.0'), ('5', O, '4.1'), ('6', N, '5.1'), ('7', B, '6.1'),
                  ('8', G, '7.1'), ('10', G, '7.1.2'), ('5.1.4', G, '5.1.4'), ('7.1.4', G, '7.1.4')):
    c((t, lab), 'channels', f)
c('HEVC', 'source', 'hevc,h265,hev1,hvc1,x265'); c('AVC', 'source', 'avc,avc1,h264,x264,x264-2,avchd'); c('AV1', 'source', 'av1')
c((N, 'VC-1'), 'source', 'vc1,vc-1,wvc1'); c((O, 'MPEG-2'), 'source', 'mpeg2,mpeg2video,v_mpeg2,h262'); c((X, 'MPEG-1'), 'source', 'mpeg1video')
c((O, 'MPEG'), 'source', 'mpeg video'); c((O, 'MPEG-4'), 'source', 'mpeg4,mp4v,fmp4,mpg4,mpeg-4 visual,mp42,mp43,msmpeg4v1,msmpeg4v2')
c('DIVX', 'source', 'divx,divx 4,div2,div3,div3_bak,div4,dx50'); c('XVID', 'source', 'xvid,xvid2'); c('WMV', 'source', 'wmv2,wmv3')
c((O, 'WMV HD'), 'source', 'wmvhd,wmahd'); c((X, 'FLV'), 'source', 'flv'); c((X, 'H.263'), 'source', 'h263'); c((X, 'Theora'), 'source', 'theora')
c((X, 'RealVideo'), 'source', 'rv30,rv40'); c((X, 'VP6'), 'source', 'vp6f'); c((B, 'VP9'), 'source', 'webm'); c((B, 'ProRes'), 'source', 'quicktime')
c((N, 'Vorbis'), 'source', 'vorbis')
for r in '1.00 1.19 1.33 1.37 1.43 1.50 1.66 1.78 1.85 1.90 2.00 2.02 2.20 2.35 2.39 2.40 2.55 2.76'.split():
    c((I, r + ':1'), 'aspectratio', r)
# languages: one entry per language, every code the skin may ask for
for row in '''alb,sq,sqi:ALB:Albanian|ar,ara:ARA:Arabic|arm,hy,hye:ARM:Armenian|baq:BAQ:Basque|bg,bul:BUL:Bulgarian|bos,bs:BOS:Bosnian
cat:CAT:Catalan|chi,zh,zho:CHI:Chinese|cro,hr,hrv:CRO:Croatian|cs,cze:CZE:Czech|da,dan:DAN:Danish|de,deu,ger:GER:German|dut,nl,nld:DUT:Dutch
el,ell,gre:GRE:Greek|en,eng:ENG:English|es,spa:SPA:Spanish|est,et:EST:Estonian|fa,fas,per:PER:Persian|fi,fin:FIN:Finnish|fil:FIL:Filipino
fo,foa:FAO:Faroese|fr,fra,fre:FRE:French|he,heb:HEB:Hebrew|hi,hin:HIN:Hindi|hu,hun:HUN:Hungarian|ice,is,isl:ICE:Icelandic|id,ind:IND:Indonesian
it,ita:ITA:Italian|ja,jap,jpn:JPN:Japanese|kaz,kk:KAZ:Kazakh|ko,kor:KOR:Korean|lav,lv:LAV:Latvian|lb,ltz:LTZ:Luxembourgish|lit,lt:LIT:Lithuanian
mac,mk,mkd:MKD:Macedonian|mal:MAL:Malayalam|may,ms,msa:MAY:Malay|no,nob,nor:NOR:Norwegian|pb,pt-br:POR:Brazilian|pl,pol:POL:Polish|por,pt:POR:Portuguese
ro,rom,ron,rum:RUM:Romanian|ru,rus:RUS:Russian|scc,ser,sr,srp:SRP:Serbian|sk,slk,slo:SLO:Slovak|sl,slv:SLV:Slovenian|sv,swe:SWE:Swedish
tam:TAM:Tamil|tel:TEL:Telugu|th,tha,thai:THA:Thai|tr,tur:TUR:Turkish|uk,ukr:UKR:Ukrainian|ur:URD:Urdu|vi,vie:VIE:Vietnamese'''.replace('\n', '|').split('|'):
    codes, short, name = row.split(':')
    c((I, name.upper(), short), 'other/language', codes)


def rr(x, px, py, w, h, r):
    x.new_sub_path()
    for cx, cy, a in ((px + w - r, py + r, -90), (px + w - r, py + h - r, 0), (px + r, py + h - r, 90), (px + r, py + r, 180)):
        x.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
    x.close_path()


def ext(x, t, size):
    x.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); x.set_font_size(size)
    return x.text_extents(t)


def text(x, t, size, maxw, cx, mid):
    e = ext(x, t, size)
    if e[2] > maxw:
        size *= maxw / e[2]; e = ext(x, t, size)
    cap = -x.text_extents('H')[1]
    x.move_to(cx - e[2] / 2 - e[0], mid + cap / 2); x.show_text(t)


def icon(x, kind, cx, cy, k):
    x.save(); x.translate(cx, cy); x.scale(k, k)
    x.set_line_width(4); x.set_line_cap(cairo.LINE_CAP_ROUND); x.set_line_join(cairo.LINE_JOIN_ROUND)
    if kind == 'AUD-AR':                              # headphones
        x.arc(0, 1, 14, math.pi, 0); x.stroke()
        for s in (-1, 1):
            rr(x, s * 13 - 4.5, 0, 9, 15, 4); x.fill()
    else:                                             # speech bubble with two subtitle lines
        rr(x, -17, -14, 34, 24, 7); x.stroke()
        x.move_to(-8, 10); x.line_to(-8, 17); x.line_to(0, 10); x.close_path(); x.fill()
        x.set_line_width(3)
        for y, a, b in ((-5, -9, 9), (2, -9, 3)):
            x.move_to(a, y); x.line_to(b, y); x.stroke()
    x.restore()


def pill(w, h, col, fill=None, edge=True):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h)); x = cairo.Context(s)
    m = h * 0.042
    rr(x, m / 2 + .5, m / 2 + .5, int(w) - m - 1, int(h) - m - 1, h * 0.26)
    x.set_source_rgba(*(fill or [.07 + .17 * v for v in col] + [.86])); x.fill_preserve()
    if edge:
        x.set_source_rgb(*col); x.set_line_width(m); x.stroke()
    x.new_path(); x.set_source_rgb(*col)
    return s, x


def badge(spec, h, w=None):
    """w None: as wide as the words (OSD files); else the fixed player / stream slot"""
    col = [v / 255 for v in TIER[spec[0]]]
    big = h * (0.57 if len(spec) == 2 else 0.44)
    if w is None:
        x = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))
        need = max(ext(x, spec[-1], big)[2], ext(x, spec[1], h * 0.27)[2] if len(spec) == 3 else 0)
        w = max(h * 1.55, need + h * 0.56)
    s, x = pill(w, h, col)
    if len(spec) == 2:
        text(x, spec[1], big, w - h * .3, w / 2, h / 2)
    else:
        text(x, spec[1], h * 0.27, w - h * .36, w / 2, h * .265); text(x, spec[2], big, w - h * .3, w / 2, h * .655)
    return s


def save(s, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); s.write_to_png(path)


SRC = os.path.join(RES, 'glass'); OUT = os.path.join(RES, 'tinted')
shutil.rmtree(OUT, ignore_errors=True)
kept = []
for d, _s, files in os.walk(SRC):
    for f in sorted(files):
        r = os.path.relpath(os.path.join(d, f), SRC).replace(os.sep, '/')[:-4]
        dst = os.path.join(OUT, r + '.png')
        if r.startswith('lucent_player/'):
            if r[14:] in ('AUD-AR', 'SUB-AR'):
                continue
            save(badge(LP[r[14:]], 68, 176), dst)
        elif r in C:
            save(badge(C[r], 110), dst)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(os.path.join(SRC, r + '.png'), dst); kept.append(r)
print('tinted: kept fallback copies:', ', '.join(sorted(kept)))

# the two Arabic badges, in the manner of each style
INFO = [v / 255 for v in TIER['info']]
LOOK = {'light': ((.06, .10, .19), (.90, .93, .98, 1), False), 'bare_w': ((1, 1, 1), (0, 0, 0, 0), False),
        'bare_b': ((0, 0, 0), (0, 0, 0, 0), False), 'dark': ((.97, .98, 1), (.13, .15, .20, 1), False),
        'glass': ((1, 1, 1), (.27, .30, .36, .85), False), 'tinted': (INFO, None, True)}
OF = {'light': 'light', 'iconlight': 'light', 'pastel': 'light', 'whiteblack': 'light', 'textwhite': 'bare_w', 'neonicon': 'bare_w',
      'glowbar': 'bare_w', 'textblack': 'bare_b', 'blackwhite': 'dark', 'minimal': 'dark', 'split': 'dark', 'icondark': 'dark',
      'pixel': 'dark', 'colorful': 'glass', 'lucent': 'glass', 'retro': 'glass', 'frost': 'glass', 'glass': 'glass',
      'glassvibrant': 'glass', 'solid': 'glass', 'tinted': 'tinted'}


def arabic(kind, look):
    col, fill, edge = LOOK[look]
    s, x = pill(176, 68, col, fill, edge)
    icon(x, kind, 54, 33, 1.15); text(x, 'AR', 39, 76, 116, 34)
    return s


for style in sorted(os.listdir(RES)):
    for kind in ('AUD-AR', 'SUB-AR'):
        save(arabic(kind, OF[style]), os.path.join(RES, style, 'lucent_player', kind + '.png'))
for kind in ('AUD-AR', 'SUB-AR'):
    save(arabic(kind, 'glass'), os.path.join(AB, 'resources', 'lucent', 'media', 'lucent', 'flags', kind + '.png'))
