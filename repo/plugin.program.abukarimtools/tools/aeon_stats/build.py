# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Builds resources/aeon_stats/: the statistics panel of the skin Aeon MQ 9 for AF3 (5.2.75;
5.2.76: HDR Live of Aeon MQ 9 Mod 1.9.0 - hdrlive/ holds that mod's script.dmd61.hdrlive/img).

  python3 build.py aeonmq9-textures-dir

ABK_AeonStats.xml and the pictures are adapted from Aeon MQ 9 / Aeon MQ 9 Mod by MarcosQui and are under
CC BY-SA 4.0 (resources/aeon_stats/README.txt). Positions: Aeon's 3840x2160 halved."""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); TEX = sys.argv[1]
OUT = os.path.join(ROOT, 'resources', 'aeon_stats'); MED = os.path.join(OUT, 'media'); os.makedirs(MED, exist_ok=True)
P = lambda k: '$INFO[Window(Home).Property(abk.aq.%s)]' % k
HAS = lambda k: '!String.IsEmpty(Window(Home).Property(abk.aq.%s))' % k
TEAL, WHITE, PITCH = 'FF13BFBF', 'FFFFFAFA', 28
F, FB = 'abk_lp_font10', 'abk_lp_font12_bold'
x = []


def image(l, t, w, h, tex, diffuse='', vis='', extra=''):
    x.append('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s<texture%s>%s</texture>%s</control>'
             % (l, t, w, h, extra, ' colordiffuse="%s"' % diffuse if diffuse else '', tex, '<visible>%s</visible>' % vis if vis else ''))


def label(l, t, w, h, text, font=F, colour=WHITE, align='left', scroll=True, vis=''):
    x.append('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><align>%s</align><aligny>center</aligny>'
             '<font>%s</font><textcolor>%s</textcolor><shadowcolor>80000000</shadowcolor><scroll>%s</scroll><label>%s</label>%s</control>'
             % (l, t, w, h, align, font, colour, 'true' if scroll else 'false', text, '<visible>%s</visible>' % vis if vis else ''))


def number(n):
    """A bare number in <label> is a string id to Kodi (10000 = "Home"): the tag keeps it a number."""
    return '[COLOR FF9A9A9A]%d[/COLOR]' % n


def section(key, icon, left, top, rows, lw, vw, bars=False):
    x.append('<control type="group"><visible>%s</visible>' % HAS(key))
    image(left, top + 1, 26, 26, 'abk_aeon/%s.png' % icon, TEAL)
    label(left + 36, top - 3, lw + vw - 36, 34, '[B]%s[/B]' % P('h.' + key), FB, scroll=False)
    for n in range(1, rows + 1):
        y, k = top + 5 + n * PITCH, '%s.%d.' % (key, n)
        label(left, y, lw - 10, PITCH, P(k + 'l'), colour=TEAL, scroll=False)
        if bars:
            label(left + lw, y, vw, PITCH, P(k + 'v'), vis='String.IsEmpty(Window(Home).Property(abk.aq.%sb))' % k)
            label(left + lw, y, 70, PITCH, P(k + 'v'), scroll=False, vis=HAS(k + 'b'))
            image(left + lw + 78, y + 10, 160, 8, 'abk_aeon/bar/%s.png' % P(k + 'b'), vis=HAS(k + 'b'))
        else:
            label(left + lw, y, vw, PITCH, P(k + 'v'))
    x.append('</control>')


image(0, 0, 1920, 1020, 'abk_aeon/white.png', 'D91B1B18')
image(0, 0, 1920, 1020, 'abk_aeon/white.png', 'D91B1B18', vis='Player.Paused')   # the skin's pause screen (plot, logo) lies behind
image(0, 1020, 1920, 60, 'abk_aeon/white.png', 'F2141412'); image(0, 1019, 1920, 2, 'abk_aeon/white.png', TEAL)
# the two logos in their frame, as in Aeon
image(30, 34, 170, 190, 'abk_aeon/white.png', '66000000'); image(30, 34, 170, 190, 'abk_aeon/frame.png', TEAL, extra='<bordersize>0</bordersize>')
image(48, 128, 134, 2, 'abk_aeon/white.png', '40FFFFFF')
FLAG = 'resource://resource.images.af3.frbadges/aeonmq/%s.png'
KEEP = '<aspectratio align="center" aligny="center">keep</aspectratio>'
image(44, 46, 142, 70, FLAG % P('img.hdr'), vis=HAS('img.hdr'), extra=KEEP); image(44, 142, 142, 70, FLAG % P('img.audio'), vis=HAS('img.audio'), extra=KEEP)
NOLIVE = 'String.IsEmpty(Window(Home).Property(abk.aq.live))'
for w, v in ((1080, NOLIVE), (440, HAS('live'))):          # beside the graph a long title scrolls
    label(236, 40, w, 48, '[B]%s[/B]' % P('title'), 'abk_lp_font_pi_title', vis=v); label(236, 86, w, 34, P('sub'), colour='B3FFFFFF', vis=v)
x.append('<control type="grouplist"><left>236</left><top>142</top><width>1080</width><height>70</height><orientation>horizontal</orientation><itemgap>34</itemgap>')
for k, w in (('img.res', 118), ('img.codec', 118), ('img.channels', 118)):
    image(0, 0, w, 66, FLAG % P(k), vis=HAS(k), extra=KEEP)
x.append('</control>')
# HDR Live: between the title and the speaker room, only while the film carries Dolby Vision L1
GX, GY, GW, GH, CW = 764, 102, 540, 250, 9
x.append('<control type="group"><visible>%s</visible><animation effect="fade" start="0" end="100" time="300">Visible</animation>' % HAS('live'))
label(GX, 30, 150, 34, '[B]%s[/B]' % P('h.live'), FB, scroll=False); label(GX + 150, 31, GW - 150, 34, P('live.note'), 'abk_lp_font_pi_m', 'FF9A9A9A', scroll=False)
for dx, w, k, c in ((0, 205, 'live.max', 'FF7C9BFF'), (205, 195, 'live.avg', 'FFB08CF0'), (400, 140, 'live.mdl', 'FFE06060')):
    label(GX + dx, 62, w, 28, P(k), 'abk_lp_font_pi_mb', c, scroll=False)
for nits, code in ((1, 153), (10, 307), (100, 520), (400, 668), (1000, 769), (4000, 923), (10000, 1023)):   # nits left, PQ 10-bit code right
    y = GY + round(GH * (1 - code / 1023.0))
    image(GX, y, GW, 1, 'abk_aeon/white.png', '30FFFFFF')
    label(GX - 76, y - 12, 68, 24, number(nits), 'abk_lp_font_pi_sub', 'FF9A9A9A', 'right', False); label(GX + GW + 8, y - 12, 56, 24, number(code), 'abk_lp_font_pi_sub', 'FF9A9A9A', scroll=False)
for n in range(60):
    for k in 'ma':
        image(GX + n * CW, GY, CW, GH, P('g.%s.%d' % (k, n)))
image(GX, GY + GH, GW, 1, 'abk_aeon/white.png', '60FFFFFF')
x.append('</control>')
x.append('<control type="group"><left>1390</left><top>34</top>')
image(0, 0, 500, 333, 'abk_aeon/room.jpg')
for s in 'TML TMR FC FL FR SW SL SR BL BR'.split():
    image(0, 0, 500, 333, 'abk_aeon/spk_%s.png' % s.lower(), vis=HAS('sp.' + s))
x.append('</control>')
A, B, C3, UP, LOW = 30, 545, 1090, 375, 672
section('video', 'video', A, UP, 9, 185, 300); section('proc', 'proc', A, LOW, 9, 185, 300)
section('sys', 'sys', B, UP, 9, 205, 310, bars=True); section('audio', 'audio', B, LOW, 9, 205, 310)
section('dv', 'dv', C3, UP, 9, 230, 570); section('meta', 'meta', C3, LOW, 9, 230, 570)
label(360, 966, 1200, 40, P('file'), colour='99FFFFFF', align='center')
x.append('<control type="button" id="101"><left>810</left><top>1026</top><width>300</width><height>48</height><align>center</align><aligny>center</aligny>'
         '<font>%s</font><textcolor>%s</textcolor><focusedcolor>FFFFFFFF</focusedcolor><texturefocus colordiffuse="%s" border="8">abk_aeon/round.png</texturefocus>'
         '<texturenofocus /><label>%s</label></control>' % (F, WHITE, TEAL, P('h.close')))
SL = '<animation effect="slide" start="%s" end="%s" time="400" easing="%s" tween="sine">%s</animation>'
xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog">\n'
       '    <!-- AB Tools statistics panel: the player process info of Aeon MQ 9 / Aeon MQ 9 Mod by MarcosQui, adapted for\n'
       '         Arctic Fuse 3. CC BY-SA 4.0. Built by tools/aeon_stats/build.py; filled by resources/lib/aeon_stats.py -->\n'
       '    <defaultcontrol always="true">101</defaultcontrol>\n    <controls>\n<control type="group">\n'
       + SL % ('0,1080', '0,0', 'out', 'WindowOpen') + '\n' + SL % ('0,0', '0,1080', 'in', 'WindowClose') + '\n'
       + '\n'.join(x) + '\n</control>\n    </controls>\n</window>\n')
import re
assert not re.search(r'<label>\s*\d+\s*</label>', xml), 'a bare number is a string id'
open(os.path.join(OUT, 'ABK_AeonStats.xml'), 'w', encoding='utf-8').write(xml)

# ---- pictures
from PIL import ImageFont
os.makedirs(os.path.join(MED, 'bar'), exist_ok=True)
Image.open(os.path.join(TEX, 'codecs/spk_room.jpg')).convert('RGB').resize((1000, 666), 3).save(os.path.join(MED, 'room.jpg'), quality=88)
for s in 'tml tmr fc fl fr sw sl sr bl br'.split():
    Image.open(os.path.join(TEX, 'codecs/spk_%s.png' % s)).convert('RGBA').resize((1000, 666), 3).save(os.path.join(MED, 'spk_%s.png' % s))
Image.new('RGBA', (8, 8), (255,) * 4).save(os.path.join(MED, 'white.png'))
k = 4; im = Image.new('RGBA', (340, 380)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 339, 379), outline=(255,) * 4, width=3); im.save(os.path.join(MED, 'frame.png'))
im = Image.new('L', (32 * k, 32 * k)); ImageDraw.Draw(im).rounded_rectangle((0, 0, 32 * k - 1, 32 * k - 1), 8 * k, fill=255)
r = Image.new('RGBA', (32, 32), (255, 255, 255, 0)); r.putalpha(im.resize((32, 32), 3)); r.save(os.path.join(MED, 'round.png'))
for n in range(21):
    im = Image.new('RGBA', (320 * k, 16 * k)); d = ImageDraw.Draw(im); d.rounded_rectangle((0, 0, 320 * k - 1, 16 * k - 1), 8 * k, fill=(58, 58, 58, 255))
    if n:
        d.rounded_rectangle((0, 0, max(16 * k, 320 * k * n // 20) - 1, 16 * k - 1), 8 * k, fill=(19, 191, 191, 255))
    im.resize((320, 16), 3).save(os.path.join(MED, 'bar', '%02d.png' % n))


def icon(name, draw):
    """section signs, drawn here (white, 26 px shown)"""
    m = Image.new('L', (52 * k, 52 * k)); draw(ImageDraw.Draw(m), k); i = Image.new('RGBA', (52, 52), (255, 255, 255, 0)); i.putalpha(m.resize((52, 52), 3)); i.save(os.path.join(MED, name + '.png'))


sc = lambda k, *v: tuple(q * k for q in v)
def _video(d, k): d.rounded_rectangle(sc(k, 2, 10, 34, 42), 6 * k, fill=255); d.polygon(sc(k, 37, 22, 50, 13, 50, 39, 37, 30), fill=255)
def _proc(d, k):
    for q in (15, 26, 37):
        d.rectangle(sc(k, q - 2, 2, q + 2, 50), fill=255); d.rectangle(sc(k, 2, q - 2, 50, q + 2), fill=255)
    d.rounded_rectangle(sc(k, 8, 8, 44, 44), 5 * k, fill=255); d.rectangle(sc(k, 17, 17, 35, 35), fill=0); d.rectangle(sc(k, 21, 21, 31, 31), fill=255)
def _sys(d, k):
    for t in (5, 21, 37):
        d.rounded_rectangle(sc(k, 3, t, 49, t + 12), 3 * k, fill=255); d.ellipse(sc(k, 39, t + 4, 43, t + 8), fill=0); d.rectangle(sc(k, 8, t + 5, 22, t + 7), fill=0)
def _audio(d, k):
    d.polygon(sc(k, 3, 18, 13, 18, 27, 6, 27, 46, 13, 34, 3, 34), fill=255)
    for q in (9, 18): d.arc(sc(k, 27 - q, 26 - q, 27 + q + 3, 26 + q), -50, 50, fill=255, width=4 * k)
def _dv(d, k): d.pieslice(sc(k, -14, 8, 22, 44), -90, 90, fill=255); d.pieslice(sc(k, 30, 8, 66, 44), 90, 270, fill=255)
def _meta(d, k):
    for t in (30, 20, 10):
        d.polygon(sc(k, 26, t - 6, 50, t + 6, 26, t + 18, 2, t + 6), fill=0); d.polygon(sc(k, 26, t - 4, 48, t + 6, 26, t + 16, 4, t + 6), fill=255)
for n, f in (('video', _video), ('proc', _proc), ('sys', _sys), ('audio', _audio), ('dv', _dv), ('meta', _meta)):
    icon(n, f)
print('ok', len(xml))
