# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The screens, drawn for the skin in use. Sizes, colours and arrangement follow the Modern Interface of
Nuvio + IPTV 1.2.0 for Android TV (GPL-3.0): its design is 1200 wide, so one of its units is 1.6 pixels here.

Kodi only gives add-on windows the fonts of the running skin, so the files are written once per skin, into the
add-on's own data folder, with that skin's font names in them."""
import glob
import hashlib
import os
import re
from xml.sax.saxutils import escape

import xbmc
import xbmcvfs

from resources.lib import common as c

UI = 'special://home/addons/%s/resources/ui/' % c.ID

# ---- the guide's measures, shared with app.py
MARGIN = 45
NAME_W, NAME_X = 480, 45
GRID_X, GRID_W = 535, 1385
RULER_Y, ROW_Y, ROW_H, ROWS = 414, 456, 88, 7
CELLS = 10
PX_MIN = 10.0
GROUPS_W = 416
SHIFT = GROUPS_W + 16
CH_X, CH_W, CH_Y, CH_H, CH_ROWS = 480, 736, 146, 86, 10
SPORT_ROWS, VOD_ROWS = 16, 14
CARD, POSTER = (338, 300), (222, 372)

TINTS = {'arctic': '2B5FB0', 'violet': '6A4FD0', 'emerald': '1FA58B', 'rose': 'B05A9A', 'copper': 'C8773A', 'graphite': '59606E', 'flat': ''}


def _mix(a, b, k):
    a, b = [[int(x[i:i + 2], 16) for i in (0, 2, 4)] for x in (a, b)]
    return ''.join('%02X' % int(p + (q - p) * k + .5) for p, q in zip(a, b))


def theme():
    tint = TINTS.get(c.setting('ui_back', 'arctic'), TINTS['arctic'])
    t = {'white': 'FFFFFFFF', 'text': 'FFFFFFFF', 'soft': 'D1FFFFFF', 'dim': 'FF8E8E93', 'live': 'FFFF5A5F', 'livebg': 'FF3F2427',
         'star': 'FFF5B041', 'accent': 'FFFFFFFF', 'on': 'FF000000', 'tint': tint, 'track': 'FF444444'}
    if tint:
        t.update(bg='FF' + _mix(tint, '000000', .95), card='FF' + _mix('16161A', tint, .13), raised='FF' + _mix('1E1E23', tint, .17),
                 focus='FF' + _mix(_mix('3C3C3C', 'FFFFFF', .10), tint, .22), line='FF' + _mix('2E2E2E', tint, .15), logo='FF' + _mix('303036', tint, .15),
                 now='FF' + _mix(_mix('16161A', tint, .13), 'FFFFFF', .13))
    else:
        t.update(bg='FF0D0D0D', card='FF242424', raised='FF2D2D2D', focus='FF505050', line='FF2E2E2E', logo='FF3A3A3A', now='FF404040')
    return t


# ---- the skin's fonts -------------------------------------------------------

AF3 = {'xs': 'font_hint_bold', 's': 'font_tiny', 'sb': 'font_tiny_bold', 'm': 'font_mini', 'mb': 'font_mini_bold', 'l': 'font_main', 'lb': 'font_main_bold',
       'xl': 'font_midi_bold', 'xxl': 'font_huge_bold'}
SIZES = {'xs': (18, 1), 's': (21, 0), 'sb': (21, 1), 'm': (25, 0), 'mb': (25, 1), 'l': (30, 0), 'lb': (30, 1), 'xl': (36, 1), 'xxl': (43, 1)}


def fonts():
    """{role: font name}: the nearest the running skin has to each size the design uses."""
    skin = xbmc.getSkinDir()
    files = glob.glob(os.path.join(xbmcvfs.translatePath('special://skin/'), '*', '*Font*.xml'))
    text = ''
    for f in sorted(files, key=lambda x: os.path.basename(x) != 'Font.xml'):
        with open(f, encoding='utf-8', errors='replace') as h:
            text += h.read()
    names = set(re.findall(r'<name>\s*([^<]+?)\s*</name>', text))
    if skin.startswith('skin.arctic.fuse') or {'font_mini_bold', 'font_tiny'} <= names:
        out = dict(AF3)
        if names and 'font_huge_bold' not in names:
            out['xxl'] = 'font_huge'
        return out
    have = []
    first = re.search(r'<fontset.*?</fontset>', text, re.S)
    for block in re.findall(r'<font>.*?</font>', first.group(0) if first else '', re.S):
        name, size, file_ = (re.search(r'<%s>\s*([^<]*?)\s*</%s>' % (k, k), block) for k in ('name', 'size', 'filename'))
        if not (name and size and file_) or not size.group(1).isdigit() or re.search(r'mono|icon|clock|weather', block, re.I):
            continue
        have.append((int(size.group(1)), 1 if re.search(r'bold|black', block, re.I) else 0, name.group(1)))
    if not have:
        return {k: 'font13' for k in SIZES}
    return {k: min(have, key=lambda h: abs(h[0] - size) + (h[1] != bold) * 3)[2] for k, (size, bold) in SIZES.items()}


# ---- small pieces -----------------------------------------------------------

class Page:
    def __init__(self, t, f):
        self.t, self.f, self.out = t, f, []

    def col(self, name):
        return self.t.get(name, name)

    def raw(self, text):
        self.out.append(text)

    @staticmethod
    def _pos(x, y, w, h, id_, vis):
        s = ' id="%s"' % id_ if id_ else ''
        body = '<left>%s</left><top>%s</top><width>%s</width><height>%s</height>' % (x, y, w, h)
        return s, body + ('<visible>%s</visible>' % escape(vis) if vis else '')

    def img(self, x, y, w, h, tex, color='', id_='', vis='', border='', diffuse='', aspect='', align='', extra='', fallback=''):
        s, body = self._pos(x, y, w, h, id_, vis)
        plain = '/' not in tex and not tex.startswith('$') and tex
        attrs = ''.join(' %s="%s"' % kv for kv in (('border', border), ('diffuse', UI + diffuse + '.png' if diffuse else ''), ('fallback', fallback),
                                                   ('colordiffuse', self.col(color) if color else ''), ('background', 'true' if tex.startswith('$') else '')) if kv[1])
        self.raw('<control type="image"%s>%s<texture%s>%s</texture>%s%s</control>' % (
            s, body, attrs, UI + tex + '.png' if plain else escape(tex),
            '<aspectratio%s>%s</aspectratio>' % (' align="%s"' % align if align else '', aspect) if aspect else '', extra))

    def lab(self, x, y, w, h, text, font='m', color='text', id_='', vis='', align='left', scroll='', extra='', shadow=False, valign='center'):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="label"%s>%s<label>%s</label><font>%s</font><textcolor>%s</textcolor><align>%s</align><aligny>%s</aligny>%s%s%s</control>' % (
            s, body, escape(text), self.f[font], self.col(color), align, valign, '<scroll>true</scroll><scrollspeed>50</scrollspeed>' if scroll else '',
            '<shadowcolor>FF000000</shadowcolor>' if shadow else '', extra))

    def text(self, x, y, w, h, text, font='s', color='dim', id_='', vis='', scroll=True):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="textbox"%s>%s<label>%s</label><font>%s</font><textcolor>%s</textcolor>%s</control>' % (
            s, body, escape(text), self.f[font], self.col(color), '<autoscroll time="3500" delay="4000" repeat="4000">true</autoscroll>' if scroll else ''))

    def btn(self, x, y, w, h, id_, focus='', border='', color='accent', nav='', vis='', extra=''):
        """A control that only takes the highlight: what it looks like is drawn under it."""
        s, body = self._pos(x, y, w, h, id_, vis)
        tex = '<texturefocus%s%s>%s</texturefocus>' % (' border="%s"' % border if border else '', ' colordiffuse="%s"' % self.col(color), UI + focus + '.png') if focus \
            else '<texturefocus/>'
        self.raw('<control type="button"%s>%s%s<texturenofocus/><label></label><font>%s</font>%s%s</control>' % (s, body, tex, self.f['m'], nav, extra))

    def open(self, x=0, y=0, w=1920, h=1080, id_='', vis='', extra='', kind='group'):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="%s"%s>%s%s' % (kind, s, body, extra))

    def close(self):
        self.raw('</control>')

    def list(self, x, y, w, h, id_, item, size, kind='list', orient='vertical', nav='', vis='', fixed='', scroll=180, preload=2):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="%s"%s>%s<orientation>%s</orientation><scrolltime tween="cubic" easing="out">%d</scrolltime><preloaditems>%d</preloaditems>%s%s' % (
            kind, s, body, orient, scroll, preload, '<focusposition>%s</focusposition>' % fixed if fixed != '' else '', nav))
        for focused in (False, True):
            tag = 'focusedlayout' if focused else 'itemlayout'
            self.raw('<%s width="%s" height="%s">' % (tag, size[0], size[1]))
            item(focused)
            self.raw('</%s>' % tag)
        self.raw('</control>')

    def background(self, plain=False):
        self.img(0, 0, 1920, 1080, 'white', 'bg')
        if self.t['tint'] and not plain:
            self.img(0, 0, 1920, 1080, 'glow_tl', 'FF' + self.t['tint'])
            self.img(0, 0, 1920, 1080, 'glow_br', 'FF' + self.t['tint'])

    def window(self, focus, kind='window', extra=''):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<%s><defaultcontrol always="false">%s</defaultcontrol><coordinates><left>0</left><top>0</top></coordinates>%s'
                '<controls>\n%s\n</controls></%s>\n') % (kind, focus, extra, '\n'.join(self.out), kind)


def nav(**kw):
    return ''.join('<on%s>%s</on%s>' % (k, v, k) for k, v in kw.items())


def prop(name):
    return '$INFO[Window.Property(%s)]' % name


def item(name):
    return '$INFO[ListItem.Property(%s)]' % name


FADE = '<animation effect="fade" start="0" end="100" time="180">Visible</animation>'


# ---- the main window --------------------------------------------------------

TABS = ((101, 'guide', 30400), (102, 'channels', 30401), (103, 'sports', 30402), (104, 'vod', 30403))


def _top(p):
    x = MARGIN
    for id_, name, sid in TABS:
        on = 'String.IsEqual(Window.Property(tab),%s)' % name
        w = 224 if name == 'vod' else 198
        p.open(x, 43, w, 70)
        p.img(0, 0, w, 70, 'pill', 'card', border='34', vis='!%s' % on)
        p.img(0, 0, w, 70, 'pill', 'accent', border='34', vis=on)
        for vis, color in (('!%s' % on, 'text'), (on, 'on')):
            p.img(24, 20, 30, 30, 'i_' + name, color, vis=vis)
            p.lab(64, 0, w - 74, 70, c.T(sid), 'mb', color, vis=vis)
        p.close()
        p.btn(x - 6, 37, w + 12, 82, id_, 'ring_pill', '42', nav=nav(left=id_ - 1 if id_ > 101 else 101, right=id_ + 1))
        x += w + 12
    for id_, icon in ((105, 'i_search'), (106, 'i_tune')):
        p.img(x, 43, 70, 70, 'circle', 'card')
        p.img(x + 20, 63, 30, 30, icon, 'text')
        p.btn(x - 6, 37, 82, 82, id_, 'ring_pill', '40', nav=nav(left=id_ - 1, right=id_ + 1 if id_ < 106 else 106))
        x += 82
    p.lab(1080, 43, 150, 70, prop('clock'), 'm', 'text', vis='String.IsEqual(Window.Property(tab),guide)')
    p.lab(1300, 43, 575, 70, prop('clockday'), 'm', 'text', align='right', vis='!String.IsEqual(Window.Property(tab),guide)')


def _category(p, id_, w):
    """A row of the group list: an icon, the name, how many channels."""
    def draw(focused):
        h = 80
        here = 'Control.HasFocus(%d)' % id_
        if focused:
            p.img(0, 3, w, h - 6, 'r22', 'focus', border='22', vis=here)
            p.img(0, 20, 6, h - 40, 'bar', 'accent', vis=here)
            p.img(0, 3, w, h - 6, 'r22', '24FFFFFF', border='22', vis='!' + here)
        p.img(20, 24, 32, 32, '$INFO[ListItem.Art(icon)]', 'text' if focused else 'dim', vis='String.IsEmpty(ListItem.Property(star)) + String.IsEmpty(ListItem.Property(flag))', aspect='keep')
        p.img(16, 25, 40, 30, '$INFO[ListItem.Art(icon)]', vis='!String.IsEmpty(ListItem.Property(flag))', aspect='keep')
        p.img(20, 24, 32, 32, 'i_star', 'star', vis='!String.IsEmpty(ListItem.Property(star))')
        p.lab(68, 0, w - 150, h, '$INFO[ListItem.Label]', 'mb' if focused else 'm', 'text' if focused else 'FFB4B4BA', scroll=focused)
        p.lab(w - 82, 0, 66, h, '$INFO[ListItem.Label2]', 's', 'dim', align='right')
    return draw


def _logo(p, x, y, w, h, id_bg='', id_='', tex='', pad=6, color='logo'):
    p.img(x, y, w, h, 'r10', color, border='10', id_=id_bg)
    p.img(x + pad, y + pad, w - 2 * pad, h - 2 * pad, tex, aspect='keep', id_=id_, extra='<fadetime>0</fadetime>')


def _guide(p):
    p.open(vis='String.IsEqual(Window.Property(tab),guide)', extra=FADE)
    # what the highlight is on
    p.open(MARGIN, 134, 1180, 262, vis='!String.IsEmpty(Window.Property(i_channel))')
    p.img(0, 0, 171, 256, 'r22', 'raised', border='22')
    p.img(30, 70, 111, 116, prop('i_logo'), aspect='keep', vis='String.IsEmpty(Window.Property(i_poster))')
    p.img(0, 0, 171, 256, prop('i_poster'), diffuse='mask_poster', aspect='scale', vis='!String.IsEmpty(Window.Property(i_poster))', extra='<fadetime>150</fadetime>')
    p.lab(196, 0, 960, 34, prop('i_channel'), 'sb', 'dim')
    p.lab(196, 34, 960, 50, prop('i_title'), 'xl', 'text', scroll=1)
    p.open(196, 90, 960, 30, kind='grouplist', extra='<orientation>horizontal</orientation><itemgap>10</itemgap><usecontrolcoords>true</usecontrolcoords>')
    for n in range(1, 5):
        vis = '!String.IsEmpty(Window.Property(i_tag%d))' % n
        p.raw('<control type="button" id="%d"><width max="300">auto</width><height>28</height><texturefocus/><texturenofocus border="10" colordiffuse="%s">%s</texturenofocus>'
              '<label>%s</label><font>%s</font><textcolor>%s</textcolor><textoffsetx>12</textoffsetx><align>center</align><aligny>center</aligny><visible>%s</visible><enable>false</enable><disabledcolor>%s</disabledcolor></control>' % (
                  1290 + n, p.col('livebg' if n == 1 else 'raised'), UI + 'r10.png', prop('i_tag%d' % n), p.f['xs'], p.col('live' if n == 1 else 'text'), escape(vis), p.col('live' if n == 1 else 'text')))
    p.close()
    p.lab(196, 124, 960, 32, prop('i_meta'), 's', 'soft')
    p.img(196, 163, 480, 6, 'white', 'track', vis='!String.IsEmpty(Window.Property(i_live))')
    p.img(196, 163, 1, 6, 'white', 'accent', id_=1201, vis='!String.IsEmpty(Window.Property(i_live))')
    p.text(196, 178, 960, 82, prop('i_plot'), 's', 'dim')
    p.close()
    # the picture
    p.img(1235, 43, 640, 360, 'white', 'FF000000')
    p.img(1505, 173, 100, 100, 'i_live', '40FFFFFF', vis='!Player.HasVideo')
    p.lab(1255, 285, 600, 40, c.T(30404), 's', 'dim', align='center', vis='!Player.HasVideo')
    p.raw('<control type="videowindow" id="1250"><left>1235</left><top>43</top><width>640</width><height>360</height><visible>Player.HasVideo</visible></control>')
    p.img(1235, 343, 640, 60, 'fade_down', 'CC000000', vis='Player.HasVideo')
    p.lab(1252, 362, 606, 36, prop('playing'), 'sb', 'text', vis='Player.HasVideo', shadow=True)

    # the group list, and the guide that makes room for it
    p.open(MARGIN, RULER_Y, GROUPS_W, 666, id_=1300, vis='!String.IsEmpty(Window.Property(groups))',
           extra='<animation effect="slide" start="-%d,0" end="0,0" time="200" tween="cubic" easing="out">Visible</animation>' % SHIFT)
    p.img(0, 0, GROUPS_W, 660, 'r22', 'card', border='22')
    p.list(10, 10, GROUPS_W - 20, 640, 600, _category(p, 600, GROUPS_W - 20), (GROUPS_W - 20, 80), kind='fixedlist', fixed=3, nav=nav(up=600, down=600, left=600, right=600))
    p.close()

    p.open(id_=1100, extra='<animation effect="slide" start="0,0" end="%d,0" time="200" tween="cubic" easing="out" condition="!String.IsEmpty(Window.Property(groups))">Conditional</animation>' % SHIFT)
    p.lab(NAME_X + 8, RULER_Y, 330, 38, prop('group'), 'sb', 'dim')
    p.lab(NAME_X + 300, RULER_Y, 180, 38, prop('guideday'), 'sb', 'text', align='right')
    for n in range(8):
        p.lab(-3000, RULER_Y, 200, 38, '', 'sb', 'dim', id_=1120 + n)
    p.lab(NAME_X, 640, 1700, 120, prop('guidenote'), 'l', 'dim', align='center')
    for r in range(ROWS):
        b = 2000 + 100 * r
        p.open(0, ROW_Y + r * ROW_H, 1920, ROW_H, id_=b)
        p.img(NAME_X, 3, NAME_W, ROW_H - 6, 'r22', 'card', border='22', id_=b + 1)
        p.lab(NAME_X + 3, 0, 62, ROW_H, '', 'xs', 'dim', id_=b + 5, align='center')
        _logo(p, NAME_X + 66, 11, 96, 66, b + 2, b + 3)
        p.lab(NAME_X + 178, 0, 236, ROW_H, '', 'mb', 'soft', id_=b + 4)
        p.img(NAME_X + 422, 32, 24, 24, 'i_star', 'star', id_=b + 6)
        p.img(NAME_X + 450, 32, 24, 24, 'i_history', 'dim', id_=b + 7)
        for k in range(CELLS):
            p.img(GRID_X, 3, 10, ROW_H - 6, 'r22', 'card', border='22', id_=b + 10 + k)
            p.img(GRID_X, ROW_H - 8, 10, 4, 'white', 'accent', id_=b + 70 + k)
            p.lab(GRID_X, 10, 10, 38, '', 'mb', 'text', id_=b + 30 + k)
            p.lab(GRID_X, 46, 10, 30, '', 's', 'dim', id_=b + 50 + k)
        p.close()
    p.img(-50, ROW_Y, 3, ROWS * ROW_H - 4, 'white', 'live', id_=1110)
    p.img(-50, RULER_Y + 30, 13, 13, 'circle', 'live', id_=1111)
    p.open(0, ROW_Y, 1920, ROW_H, id_=1150)
    p.img(GRID_X, 3, 10, ROW_H - 6, 'r22', 'focus', border='22', id_=1151)
    p.img(GRID_X, 22, 6, ROW_H - 44, 'bar', 'accent', id_=1152)
    p.lab(GRID_X, 10, 10, 38, '', 'mb', 'text', id_=1153, scroll=1)
    p.lab(GRID_X, 46, 10, 30, '', 's', 'soft', id_=1154)
    p.img(GRID_X, ROW_H - 8, 10, 4, 'white', 'accent', id_=1155)
    p.close()
    p.close()
    p.btn(1, 1070, 1, 1, 1001)
    p.close()


def _channels(p):
    p.open(vis='String.IsEqual(Window.Property(tab),channels)', extra=FADE)
    h = 889
    p.img(MARGIN, CH_Y, 418, h, 'r22', 'card', border='22')
    p.list(MARGIN + 13, CH_Y + 12, 392, 864, 700, _category(p, 700, 392), (392, 80), kind='fixedlist', fixed=4, nav=nav(up=700, down=700, left=700, right=3001))
    p.img(CH_X, CH_Y, CH_W, h, 'r22', 'card', border='22')
    p.lab(CH_X + 30, CH_Y + 300, CH_W - 60, 200, prop('guidenote'), 'l', 'dim', align='center')
    p.open(CH_X + 13, CH_Y + 14, CH_W - 26, h, id_=3009)
    p.img(0, 2, CH_W - 26, CH_H - 4, 'r22', 'focus', border='22', id_=3010, vis='Control.HasFocus(3001)')
    p.img(0, 18, 8, CH_H - 36, 'bar', 'accent', id_=3011, vis='Control.HasFocus(3001)')
    w = CH_W - 26
    for r in range(CH_ROWS):
        b = 4000 + 50 * r
        p.open(0, r * CH_H, w, CH_H, id_=b)
        p.img(0, 2, w, CH_H - 4, 'r22', '29FFFFFF', border='22', id_=b + 1)
        p.lab(11, 0, 72, CH_H, '', 'xs', 'dim', id_=b + 2, align='center')
        _logo(p, 90, 10, 92, 66, b + 3, b + 4)
        p.lab(200, 8, w - 340, 38, '', 'mb', 'text', id_=b + 5)
        p.lab(200, 44, w - 340, 32, '', 's', 'dim', id_=b + 6)
        p.lab(200, 0, w - 340, CH_H, '', 'mb', 'text', id_=b + 12)
        p.img(w - 124, 30, 26, 26, 'i_star', 'star', id_=b + 7)
        p.img(w - 156, 30, 26, 26, 'i_history', 'dim', id_=b + 8)
        p.img(w - 88, 26, 72, 34, 'r10', '22FFFFFF', border='10', id_=b + 9)
        p.lab(w - 88, 26, 72, 34, '', 'xs', 'soft', id_=b + 10, align='center')
        p.close()
    p.close()
    p.btn(1, 1070, 1, 1, 3001)
    # the picture and what is on
    x = 1243
    p.img(x, CH_Y, 632, h, 'r22', 'card', border='22')
    p.img(x + 19, CH_Y + 19, 594, 334, 'white', 'FF000000')
    p.img(x + 266, CH_Y + 130, 100, 100, 'i_live', '40FFFFFF', vis='!Player.HasVideo')
    p.raw('<control type="videowindow" id="3050"><left>%d</left><top>%d</top><width>594</width><height>334</height><visible>Player.HasVideo</visible></control>' % (x + 19, CH_Y + 19))
    y = CH_Y + 372
    p.lab(x + 26, y, 580, 40, '$INFO[Window.Property(c_name)]', 'lb', 'text', scroll=1)
    p.lab(x + 26, y + 42, 580, 34, prop('c_group'), 's', 'dim')
    now = '!String.IsEmpty(Window.Property(c_title))'
    p.open(x, y + 92, 632, 330, vis=now)
    p.lab(26, 0, 100, 36, prop('c_time'), 'sb', 'text')
    p.img(26, 42, 84, 30, 'r10', 'livebg', border='10')
    p.lab(26, 42, 84, 30, c.T(30127), 'xs', 'live', align='center')
    p.lab(134, 0, 470, 38, prop('c_title'), 'mb', 'text', scroll=1)
    p.lab(134, 38, 470, 32, prop('c_left'), 's', 'dim')
    p.img(134, 82, 470, 6, 'white', 'track')
    p.img(134, 82, 1, 6, 'white', 'accent', id_=3060)
    p.text(134, 100, 470, 92, prop('c_plot'), 's', 'dim')
    p.img(134, 206, 470, 2, 'white', 'line', vis='!String.IsEmpty(Window.Property(c_next))')
    p.lab(26, 222, 100, 36, prop('c_ntime'), 'sb', 'dim')
    p.lab(134, 222, 470, 36, prop('c_next'), 'mb', 'dim')
    p.close()
    p.lab(x + 26, y + 92, 580, 40, c.T(30405), 's', 'dim', vis='String.IsEmpty(Window.Property(c_title)) + !String.IsEmpty(Window.Property(c_name))')
    p.lab(x + 26, CH_Y + h - 54, 580, 40, c.T(30406), 's', 'dim')
    p.close()


def _chips(p, id_, up, down, w=202):
    def draw(focused):
        on = '!String.IsEmpty(ListItem.Property(on))'
        p.img(6, 10, w - 22, 50, 'pill50', 'card', border='24', vis='String.IsEmpty(ListItem.Property(on))')
        p.img(6, 10, w - 22, 50, 'pill50', 'accent', border='24', vis=on)
        p.lab(16, 10, w - 42, 50, '$INFO[ListItem.Label]', 'sb', 'text', align='center', vis='String.IsEmpty(ListItem.Property(on))')
        p.lab(16, 10, w - 42, 50, '$INFO[ListItem.Label]', 'sb', 'on', align='center', vis=on)
        if focused:
            p.img(0, 4, w - 10, 62, 'ring62', 'accent', border='30', vis='Control.HasFocus(%d)' % id_)
    p.list(MARGIN - 4, 122, 1840, 70, id_, draw, (w, 70), orient='horizontal', nav=nav(up=up, down=down, left=id_, right=id_))


def _match(p, id_):
    """A game: two colours, two crests, when or LIVE; the teams, the day and your channel under it."""
    def draw(focused):
        w, h = 320, 176
        p.open(9, 9, w, 300)
        p.img(0, 0, w, h, 'r22', item('c2'), border='22')
        p.img(0, 0, w, h, 'card_l', item('c1'))
        p.img(0, 0, w, h, 'card_shade', '66000000')
        two = '!String.IsEmpty(ListItem.Property(home))'
        for prop_, x in (('hlogo', 78), ('alogo', 242)):
            p.img(x - 48, 50, 96, 96, item(prop_), '66000000', aspect='keep', vis=two, extra='<bordersize>0</bordersize>')
            p.img(x - 50, 46, 96, 96, item(prop_), aspect='keep', vis=two)
        p.lab(20, 60, w - 40, 80, '$INFO[ListItem.Label]', 'mb', 'text', align='center', vis='String.IsEmpty(ListItem.Property(home))')
        live = '!String.IsEmpty(ListItem.Property(live))'
        p.img(12, 12, 104, 32, 'pill_s', 'live', border='16', vis=live)
        p.lab(12, 12, 104, 32, c.T(30127), 'xs', 'text', align='center', vis=live)
        p.img(12, 12, 132, 32, 'pill_s', 'AD000000', border='16', vis='String.IsEmpty(ListItem.Property(live))')
        p.lab(12, 12, 132, 32, item('when'), 'xs', 'text', align='center', vis='String.IsEmpty(ListItem.Property(live))')
        p.lab(110, 70, 100, 50, item('score'), 'lb', 'text', align='center', shadow=True, vis='!String.IsEmpty(ListItem.Property(score))')
        p.img(w - 44, 12, 28, 28, 'i_star', 'star', vis='!String.IsEmpty(ListItem.Property(mine))')
        p.lab(0, h + 8, w, 36, '$INFO[ListItem.Label]', 'mb' if focused else 'm', 'text', align='center', scroll=focused)
        p.lab(0, h + 42, w, 30, item('sub'), 's', 'dim', align='center')
        if focused:
            p.img(-6, -6, w + 12, h + 12, 'ring_card', 'accent', border='30', vis='Control.HasFocus(%d)' % id_)
        p.close()
    return draw


def _sports(p):
    p.open(vis='String.IsEqual(Window.Property(tab),sports)', extra=FADE)
    _chips(p, 5001, 103, 5210)
    # the game the highlight is on
    p.open(MARGIN, 204, 1830, 226, vis='!String.IsEmpty(Window.Property(g_title))')
    p.img(0, 0, 1830, 226, 'r22', prop('g_c2'), border='22')
    p.img(0, 0, 1830, 226, 'hero_l', prop('g_c1'))
    p.img(0, 0, 1830, 226, 'r22', '40000000', border='22')
    two = '!String.IsEmpty(Window.Property(g_home))'
    for logo, name, x, tx, al in (('g_hlogo', 'g_home', 60, 230, 'left'), ('g_alogo', 'g_away', 1630, 1190, 'right')):
        p.img(x, 43, 140, 140, prop(logo), aspect='keep', vis=two)
        p.lab(tx, 80, 410, 64, prop(name), 'xl', 'text', align=al, vis=two)
    p.lab(300, 24, 1230, 40, prop('g_league'), 'sb', 'soft', align='center')
    p.lab(640, 66, 550, 74, prop('g_big'), 'xxl', 'text', align='center', vis=two)
    p.lab(200, 66, 1430, 74, prop('g_title'), 'xl', 'text', align='center', vis='String.IsEmpty(Window.Property(g_home))')
    p.lab(500, 136, 830, 34, prop('g_status'), 'sb', 'text', align='center')
    p.lab(400, 176, 1030, 36, prop('g_channel'), 's', 'soft', align='center')
    p.close()
    p.lab(MARGIN, 420, 1830, 200, prop('sportsnote'), 'l', 'dim', align='center')
    p.open(0, 444, 1920, 636, id_=5200, kind='grouplist', extra='<orientation>vertical</orientation><itemgap>-294</itemgap><scrolltime tween="cubic" easing="out">220</scrolltime><usecontrolcoords>false</usecontrolcoords>')
    for r in range(SPORT_ROWS):
        _row(p, 5210 + r, SPORT_ROWS, r, 636, 5001, _match(p, 5210 + r), CARD, 42)
    p.close()
    p.close()


def _row(p, id_, total, r, area, up, draw, size, head):
    """One heading and the cards under it. The row is as tall as the whole area and the gap takes that back, so the
    row with the highlight always goes to the top and is never cut in half."""
    p.open(0, 0, 1920, area, id_=id_ + 50, vis='!String.IsEmpty(Window.Property(row%d))' % id_)
    p.lab(MARGIN, 0, 1500, head, prop('row%d' % id_), 'lb', 'text')
    p.list(MARGIN - 9, head, 1884, size[1], id_, draw, size, orient='horizontal', nav=nav(
        up=up if r == 0 else id_ - 1, down=id_ + 1 if r < total - 1 else id_, left=id_, right=id_), preload=3)
    p.close()


def _poster(p, id_):
    def draw(focused):
        w, h = 204, 306
        p.open(9, 9, w, 372)
        p.img(0, 0, w, h, 'r22', 'raised', border='22')
        p.lab(12, 90, w - 24, 120, '$INFO[ListItem.Label]', 's', 'dim', align='center', vis='String.IsEmpty(ListItem.Art(poster))')
        p.img(0, 0, w, h, '$INFO[ListItem.Art(poster)]', diffuse='mask_poster', aspect='scale', extra='<fadetime>150</fadetime>')
        rated = '!String.IsEmpty(ListItem.Property(rating))'
        p.img(w - 66, 10, 56, 30, 'r10', 'CC000000', border='10', vis=rated)
        p.lab(w - 66, 10, 56, 30, item('rating'), 'xs', 'star', align='center', vis=rated)
        p.lab(0, h + 6, w, 36, '$INFO[ListItem.Label]', 's', 'text' if focused else 'dim', align='center', scroll=focused)
        if focused:
            p.img(-6, -6, w + 12, h + 12, 'ring_poster', 'accent', border='24', vis='Control.HasFocus(%d)' % id_)
        p.close()
    return draw


def _vod(p):
    p.open(vis='String.IsEqual(Window.Property(tab),vod)', extra=FADE)
    _chips(p, 6001, 104, 6100)
    p.btn(1, 1070, 1, 1, 6100)
    p.open(MARGIN, 206, 1830, 210, vis='!String.IsEmpty(Window.Property(v_title))')
    p.lab(0, 0, 1500, 56, prop('v_title'), 'xxl', 'text')
    p.lab(0, 60, 1500, 36, prop('v_meta'), 'sb', 'soft')
    p.text(0, 102, 1300, 96, prop('v_plot'), 's', 'dim')
    p.close()
    p.lab(MARGIN, 420, 1830, 200, prop('vodnote'), 'l', 'dim', align='center')
    p.open(0, 420, 1920, 660, id_=6200, kind='grouplist', vis='String.IsEmpty(Window.Property(grid))',
           extra='<orientation>vertical</orientation><itemgap>-246</itemgap><scrolltime tween="cubic" easing="out">220</scrolltime>')
    for r in range(VOD_ROWS):
        _row(p, 6210 + r, VOD_ROWS, r, 660, 6001, _poster(p, 6210 + r), POSTER, 42)
    p.close()
    p.open(0, 420, 1920, 660, vis='!String.IsEmpty(Window.Property(grid))')
    p.lab(MARGIN, 0, 1500, 42, prop('grid'), 'lb', 'text')
    p.list(MARGIN - 9, 42, 1800, 618, 6501, _poster(p, 6501), POSTER, kind='panel', nav=nav(up=6001, down=6501, left=6501, right=6501))
    p.close()
    p.close()


def main_window(p):
    # Somewhere the picture is always drawn, or Kodi's player waits for it and the sound stutters: behind the background
    p.raw('<control type="videowindow" id="991"><left>0</left><top>0</top><width>64</width><height>36</height><visible>Player.HasVideo + '
          '[String.IsEqual(Window.Property(tab),sports) | String.IsEqual(Window.Property(tab),vod)]</visible></control>')
    # one row that is there for as long as this window is the same one (app.onInit looks at it)
    p.raw('<control type="list" id="990"><left>-50</left><top>0</top><width>10</width><height>10</height><itemlayout width="10" height="10"/><focusedlayout width="10" height="10"/></control>')
    p.background()
    _top(p)
    _guide(p)
    _channels(p)
    _sports(p)
    _vod(p)
    # a channel number being typed, and what the add-on is busy with
    num = '!String.IsEmpty(Window.Property(number))'
    p.img(840, 110, 240, 100, 'r22', 'focus', border='22', vis=num)
    p.lab(840, 110, 240, 100, prop('number'), 'xxl', 'text', align='center', vis=num)
    busy = '!String.IsEmpty(Window.Property(busy))'
    p.img(660, 985, 600, 64, 'pill', 'focus', border='31', vis=busy)
    p.lab(680, 985, 560, 64, prop('busy'), 'mb', 'text', align='center', vis=busy)
    return p.window(1001)


# ---- over the picture -------------------------------------------------------

BAR = ((201, 'pause', 30420), (202, 'guide', 30400), (203, 'channels', 30401), (204, 'copies', 30421), (205, 'star_o', 30100), (206, 'audio', 30422), (207, 'subs', 30423), (208, 'more', 30424))


def _slim_channel(p, id_, w, h=86):
    def draw(focused):
        here = 'Control.HasFocus(%d)' % id_
        if focused:
            p.img(0, 2, w, h - 4, 'r22', 'focus', border='22', vis=here)
            p.img(0, 18, 8, h - 36, 'bar', 'accent', vis=here)
            p.img(0, 2, w, h - 4, 'r22', '22FFFFFF', border='22', vis='!' + here)
        p.lab(9, 0, 66, h, item('num'), 'xs', 'dim', align='center')
        _logo(p, 78, 10, 92, h - 20, tex='$INFO[ListItem.Art(icon)]')
        on, off = '!String.IsEmpty(ListItem.Property(now))', 'String.IsEmpty(ListItem.Property(now))'
        p.lab(186, 8, w - 250, 38, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused, vis=on)
        p.lab(186, 44, w - 250, 32, item('now'), 's', 'dim', vis=on)
        p.lab(186, 0, w - 250, h, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused, vis=off)
        p.img(w - 50, 30, 26, 26, 'i_play', 'accent', vis='!String.IsEmpty(ListItem.Property(playing))')
    return draw


def player_window(p):
    # the play bar
    bar = '[String.IsEqual(Window.Property(mode),bar) | String.IsEqual(Window.Property(mode),quick) | String.IsEqual(Window.Property(mode),toast)]'
    up = 'String.IsEqual(Window.Property(mode),quick)'
    p.open(id_=100, vis=bar, extra='<animation effect="fade" time="180">VisibleChange</animation>'
           '<animation effect="slide" start="0,0" end="0,-170" time="200" tween="cubic" easing="out" condition="%s">Conditional</animation>'
           '<animation effect="slide" start="0,0" end="0,86" time="200" condition="String.IsEqual(Window.Property(mode),toast)">Conditional</animation>' % up)
    p.img(0, 560, 1920, 690, 'fade_down', 'F2000000')
    p.img(77, 792, 1766, 330, 'r22', 'F2' + p.t['card'][2:], border='22', vis='!String.IsEmpty(Window.Property(never))')
    _logo(p, 77, 790, 132, 96, tex=prop('logo'), pad=10)
    p.lab(232, 790, 460, 52, prop('name'), 'xl', 'text', scroll=1)
    p.lab(232, 842, 460, 36, prop('group'), 's', 'dim')
    for y, t, title, dim, tag, tc, tb in ((792, 'time', 'title', 'text', 30127, 'live', 'livebg'), (842, 'ntime', 'next', 'dim', 30123, 'dim', 'raised')):
        vis = '!String.IsEmpty(Window.Property(%s))' % title
        p.lab(710, y, 110, 40, prop(t), 'mb', dim, align='right')
        p.img(836, y + 5, 88, 30, 'r10', tb, border='10', vis=vis)
        p.lab(836, y + 5, 88, 30, c.T(tag), 'xs', tc, align='center', vis=vis)
        p.lab(942, y, 640, 40, prop(title), 'mb', dim, scroll='1' if title == 'title' else '')
    p.lab(1593, 792, 250, 40, prop('span'), 'mb', 'text', align='right')
    p.lab(1593, 842, 250, 40, prop('left'), 's', 'dim', align='right')
    p.img(77, 908, 1766, 8, 'white', '66FFFFFF')
    p.img(77, 908, 1, 8, 'white', 'accent', id_=110)
    x = 77
    p.open(0, 0, 1920, 1300, vis='!String.IsEqual(Window.Property(mode),toast)')
    for id_, icon, sid in BAR:
        w = 208
        on = 'Control.HasFocus(%d)' % id_
        p.img(x, 940, w, 76, 'pill', 'raised', border='34', vis='!' + on)
        p.img(x, 940, w, 76, 'pill', 'accent', border='34', vis=on)
        icons = [('i_' + icon, '')]
        if id_ == 201:
            icons = [('i_pause', '!Player.Paused'), ('i_play', 'Player.Paused')]
        if id_ == 205:
            icons = [('i_star_o', 'String.IsEmpty(Window.Property(fav))'), ('i_star', '!String.IsEmpty(Window.Property(fav))')]
        for tex, cond in icons:
            for vis, color in (('!' + on, 'text'), (on, 'on')):
                p.img(x + 20, 962, 32, 32, tex, color if color == 'on' or tex != 'i_star' else 'star', vis=vis + (' + ' + cond if cond else ''))
        for vis, color in (('!' + on, 'text'), (on, 'on')):
            p.lab(x + 62, 940, w - 72, 76, c.T(sid), 'mb', color, vis=vis)
        p.btn(x, 940, w, 76, id_, nav=nav(left=id_ - 1 if id_ > 201 else 201, right=id_ + 1 if id_ < 208 else 208, up=id_, down=300))
        x += w + 14.5 if id_ < 208 else 0
    # Quick Channels, under the bar
    p.open(0, 1046, 1920, 200, vis=up)

    def quick(focused):
        p.img(6, 6, 288, 150, 'r22', 'raised', border='22')
        if focused:
            p.img(6, 6, 288, 150, 'r22', 'focus', border='22')
            p.img(0, 0, 300, 162, 'ring22', 'accent', border='26', vis='Control.HasFocus(300)')
        _logo(p, 22, 20, 84, 60, tex='$INFO[ListItem.Art(icon)]')
        p.lab(116, 20, 166, 60, '$INFO[ListItem.Label]', 'sb', 'text')
        p.lab(22, 92, 256, 34, item('now'), 's', 'dim', scroll=focused)
    p.list(71, 0, 1849, 170, 300, quick, (306, 170), kind='fixedlist', fixed=2, orient='horizontal', nav=nav(up=201, down=300, left=300, right=300))
    p.close()
    p.close()
    p.close()
    # the channel list over the picture
    side = 'String.IsEqual(Window.Property(mode),side)'
    p.open(vis=side, extra='<animation effect="slide" start="-900,0" end="0,0" time="220" tween="cubic" easing="out">Visible</animation>')
    p.img(0, 0, 1500, 1080, 'fade_left', 'E6000000')
    p.img(30, 30, 380, 1020, 'r22', 'F0' + p.t['card'][2:], border='22')
    p.list(42, 44, 356, 992, 410, _category(p, 410, 356), (356, 80), kind='fixedlist', fixed=4, nav=nav(up=410, down=410, left=410, right=400))
    p.img(426, 30, 720, 1020, 'r22', 'F0' + p.t['card'][2:], border='22')
    p.list(438, 50, 696, 980, 400, _slim_channel(p, 400, 696), (696, 86), kind='fixedlist', fixed=4, nav=nav(up=400, down=400, left=410, right=400))
    p.lab(1190, 70, 680, 60, '$INFO[Container(400).ListItem.Label]', 'xl', 'text', shadow=True)
    p.lab(1190, 134, 680, 40, '$INFO[Container(400).ListItem.Property(now)]', 'mb', 'text', shadow=True)
    p.lab(1190, 176, 680, 36, '$INFO[Container(400).ListItem.Property(meta)]', 's', 'soft', shadow=True)
    p.text(1190, 222, 680, 200, '$INFO[Container(400).ListItem.Property(plot)]', 's', 'soft')
    p.close()
    # while a channel opens
    wait = '!String.IsEmpty(Window.Property(wait))'
    p.open(vis=wait, extra='<animation effect="fade" start="0" end="100" delay="500" time="200">Visible</animation>')
    p.img(810, 480, 300, 120, 'r22', 'CC000000', border='22')
    p.lab(820, 480, 280, 120, c.T(30425), 'mb', 'text', align='center')
    p.close()
    num = '!String.IsEmpty(Window.Property(number))'
    p.img(1640, 60, 220, 100, 'r22', 'CC000000', border='22', vis=num)
    p.lab(1640, 60, 220, 100, prop('number'), 'xxl', 'text', align='center', vis=num)
    p.btn(1, 1, 1, 1, 200)
    return p.window(200)


# ---- menus, a game, a title -------------------------------------------------

def menu_window(p):
    p.img(0, 0, 1920, 1080, 'white', '8C000000', extra='<animation effect="fade" time="150">WindowOpen</animation>')
    p.open(1240, 30, 650, 1020, extra='<animation effect="slide" start="700,0" end="0,0" time="200" tween="cubic" easing="out">WindowOpen</animation>')
    p.img(0, 0, 650, 1020, 'r22', 'card', border='22')
    p.lab(36, 28, 578, 50, prop('title'), 'xl', 'text', scroll=1)
    p.lab(36, 78, 578, 36, prop('sub'), 's', 'dim')
    p.text(36, 122, 578, 116, prop('plot'), 's', 'dim', vis='!String.IsEmpty(Window.Property(plot))')

    def row(focused):
        w = 614
        if focused:
            p.img(0, 3, w, 78, 'r22', 'focus', border='22')
            p.img(0, 21, 6, 42, 'bar', 'accent')
        pic = '!String.IsEmpty(ListItem.Property(logo))'
        p.img(24, 25, 34, 34, '$INFO[ListItem.Art(icon)]', 'text' if focused else 'dim', aspect='keep', vis='String.IsEmpty(ListItem.Property(logo))')
        p.img(16, 14, 80, 56, 'r10', 'logo', border='10', vis=pic)
        p.img(21, 19, 70, 46, item('logo'), aspect='keep', vis=pic)
        for vis, x in (('String.IsEmpty(ListItem.Property(logo))', 78), (pic, 112)):
            p.lab(x, 0, w - x - 16, 84, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused, vis='String.IsEmpty(ListItem.Label2) + ' + vis)
            p.lab(x, 8, w - x - 16, 38, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused, vis='!String.IsEmpty(ListItem.Label2) + ' + vis)
            p.lab(x, 44, w - x - 16, 32, '$INFO[ListItem.Label2]', 's', 'dim', vis=vis)
    for id_, y, h, vis in ((50, 122, 880, 'String.IsEmpty(Window.Property(plot))'), (51, 250, 756, '!String.IsEmpty(Window.Property(plot))')):
        p.list(18, y, 614, h, id_, row, (614, 84), nav=nav(up=id_, down=id_, left=id_, right=id_), vis=vis)
    p.close()
    return p.window(0)


def phone_window(p):
    p.img(0, 0, 1920, 1080, 'white', 'B3000000', extra='<animation effect="fade" time="150">WindowOpen</animation>')
    p.open(460, 140, 1000, 800)
    p.img(0, 0, 1000, 800, 'r22', 'card', border='22')
    p.lab(50, 36, 900, 56, c.T(30488), 'xl', 'text', align='center')
    p.lab(50, 100, 900, 40, c.T(30489), 'm', 'soft', align='center')
    p.img(260, 166, 480, 480, prop('qr'), aspect='keep')
    p.lab(50, 664, 900, 40, prop('link'), 'mb', 'text', align='center')
    p.lab(50, 716, 900, 40, c.T(30490), 's', 'dim', align='center')
    p.close()
    return p.window(0)


def game_window(p):
    p.background()
    two = '!String.IsEmpty(Window.Property(home))'
    p.open(MARGIN, 40, 1830, 260)
    p.img(0, 0, 1830, 260, 'r22', prop('c2'), border='22')
    p.img(0, 0, 1830, 260, 'hero_l', prop('c1'))
    p.img(0, 0, 1830, 260, 'r22', '33000000', border='22')
    for logo, name, form, x, tx, al in (('hlogo', 'home', 'hform', 60, 250, 'left'), ('alogo', 'away', 'aform', 1610, 1170, 'right')):
        p.img(x, 50, 160, 160, prop(logo), aspect='keep', vis=two)
        p.lab(tx, 76, 410, 60, prop(name), 'xl', 'text', align=al, vis=two)
        p.lab(tx, 136, 410, 40, prop(form), 's', 'soft', align=al, vis=two)
    p.lab(600, 26, 630, 40, prop('league'), 'sb', 'soft', align='center')
    p.lab(600, 74, 630, 84, prop('big'), 'xxl', 'text', align='center')
    p.lab(600, 156, 630, 40, prop('status'), 'mb', 'text', align='center')
    p.lab(600, 200, 630, 34, prop('venue'), 's', 'soft', align='center')
    p.close()
    _chips_at(p, 60, 318, 70)

    def row(focused):
        here = 'Control.HasFocus(70)'
        w = 1090
        p.img(0, 4, w, 88, 'r22', 'card', border='22')
        if focused:
            p.img(0, 4, w, 88, 'r22', 'focus', border='22', vis=here)
            p.img(0, 24, 6, 48, 'bar', 'accent', vis=here)
        ch = '!String.IsEmpty(ListItem.Property(channel))'
        _logo(p, 22, 16, 92, 64, tex='$INFO[ListItem.Art(icon)]')
        p.lab(134, 12, w - 330, 40, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused)
        p.lab(134, 50, w - 330, 32, '$INFO[ListItem.Label2]', 's', 'dim')
        p.img(w - 180, 32, 160, 34, 'r10', 'raised', border='10', vis=ch)
        p.lab(w - 180, 32, 160, 34, item('tag'), 'xs', 'text', align='center', vis=ch)
    p.list(MARGIN, 400, 1090, 672, 70, row, (1090, 96), nav=nav(up=60, down=70, left=70, right=72), vis='String.IsEqual(Window.Property(page),channels)')

    def fact(focused):
        w = 1090
        head = '!String.IsEmpty(ListItem.Property(head))'
        norm = 'String.IsEmpty(ListItem.Property(head))'
        p.lab(8, 6, w, 58, '$INFO[ListItem.Label]', 'lb', 'text', vis=head)
        p.img(0, 2, w, 60, 'r22', 'card', border='22', vis=norm)
        p.img(0, 2, w, 60, 'r22', '2EFFFFFF', border='22', vis='!String.IsEmpty(ListItem.Property(mine))')
        if focused:
            p.img(0, 14, 6, 36, 'bar', 'accent', vis='Control.HasFocus(71) + ' + norm)
        three = norm + ' + !String.IsEmpty(ListItem.Property(mid))'
        p.lab(24, 2, 260, 60, item('l'), 'mb', 'text', vis=three)
        p.lab(w - 284, 2, 260, 60, item('r'), 'mb', 'text', align='right', vis=three)
        p.lab(290, 2, w - 580, 60, item('mid'), 's', 'soft', align='center', vis=three)
        line = norm + ' + String.IsEmpty(ListItem.Property(mid))'
        p.lab(24, 2, 70, 60, item('pos'), 'sb', 'dim', vis=line)
        p.lab(100, 2, 700, 60, '$INFO[ListItem.Label]', 'm', 'text', vis=line, scroll=focused)
        p.lab(w - 300, 2, 276, 60, '$INFO[ListItem.Label2]', 'mb', 'text', align='right', vis=line)
    p.list(MARGIN, 400, 1090, 672, 71, fact, (1090, 64), nav=nav(up=60, down=71, left=71, right=72), vis='!String.IsEqual(Window.Property(page),channels)')
    p.lab(MARGIN, 480, 1090, 100, prop('note'), 'm', 'dim', align='center')
    # beside it: this game in short
    p.img(1165, 404, 710, 640, 'r22', 'card', border='22')
    p.lab(1195, 420, 650, 56, c.T(30430), 'lb', 'text')

    def moment(_focused):
        p.lab(0, 0, 90, 60, item('t'), 'sb', 'dim')
        p.img(94, 18, 24, 24, item('ic'), aspect='keep')
        p.lab(134, 0, 510, 60, '$INFO[ListItem.Label]', 'm', 'text')
    p.list(1195, 484, 650, 540, 72, moment, (650, 60), nav=nav(up=60, down=72, left=70, right=72))
    p.lab(1195, 640, 650, 100, prop('moments'), 's', 'dim', align='center')
    p.btn(1, 1070, 1, 1, 59, nav=nav(up=60, down=70, left=70, right=70))        # holds the highlight until the lists have filled
    return p.window(59)


def _chips_at(p, id_, y, down, w=212):
    def draw(focused):
        on = '!String.IsEmpty(ListItem.Property(on))'
        off = 'String.IsEmpty(ListItem.Property(on))'
        p.img(6, 10, w - 22, 50, 'pill50', 'card', border='24', vis=off)
        p.img(6, 10, w - 22, 50, 'pill50', 'accent', border='24', vis=on)
        p.lab(16, 10, w - 42, 50, '$INFO[ListItem.Label]', 'sb', 'text', align='center', vis=off)
        p.lab(16, 10, w - 42, 50, '$INFO[ListItem.Label]', 'sb', 'on', align='center', vis=on)
        if focused:
            p.img(0, 4, w - 10, 62, 'ring62', 'accent', border='30', vis='Control.HasFocus(%d)' % id_)
    p.list(MARGIN - 4, y, 1840, 70, id_, draw, (w, 70), orient='horizontal', nav=nav(up=id_, down=down, left=id_, right=id_))


def title_window(p):
    p.background(True)
    p.img(700, 0, 1220, 686, prop('fanart'), '99FFFFFF', aspect='scale', extra='<fadetime>300</fadetime>')
    p.img(700, 0, 700, 690, 'fade_left', 'bg')
    p.img(0, 380, 1920, 310, 'fade_down', 'bg')
    p.img(MARGIN + 20, 70, 340, 510, 'r22', 'raised', border='22')
    p.img(MARGIN + 20, 70, 340, 510, prop('poster'), diffuse='mask_poster', aspect='scale')
    p.lab(450, 78, 1300, 64, prop('name'), 'xxl', 'text', scroll=1)
    p.lab(450, 148, 1300, 40, prop('meta'), 'mb', 'soft')
    p.text(450, 204, 1020, 206, prop('plot'), 'm', 'soft')
    x = 450
    for id_, icon, sid, vis in ((80, 'i_play', 30440, '!String.IsEmpty(Window.Property(movie))'), (81, 'i_star_o', 30100, '')):
        on = 'Control.HasFocus(%d)' % id_
        w = 240
        p.open(x, 440, w, 80, vis=vis, extra='' if id_ == 80 else '<animation effect="slide" end="-256,0" time="0" condition="String.IsEmpty(Window.Property(movie))">Conditional</animation>')
        p.img(0, 0, w, 76, 'pill', 'raised', border='34', vis='!' + on)
        p.img(0, 0, w, 76, 'pill', 'accent', border='34', vis=on)
        if id_ == 81:
            p.img(24, 22, 32, 32, 'i_star', 'star', vis='!String.IsEmpty(Window.Property(fav))')
        for v, color in (('!' + on, 'text'), (on, 'on')):
            p.img(24, 22, 32, 32, icon, color, vis=v + (' + String.IsEmpty(Window.Property(fav))' if id_ == 81 else ''))
            p.lab(70, 0, w - 84, 76, c.T(sid), 'mb', color, vis=v)
        p.btn(0, 0, w, 76, id_, nav=nav(left=80, right=81, up=id_, down=60))
        p.close()
        x += w + 16
    p.lab(MARGIN, 640, 1830, 100, prop('note'), 'm', 'dim', align='center')
    p.open(0, 600, 1920, 480, vis='String.IsEmpty(Window.Property(movie))')
    _chips_at(p, 60, 0, 90)

    def ep(focused):
        p.open(9, 9, 400, 330)
        p.img(0, 0, 400, 225, 'r22', 'raised', border='22')
        p.img(160, 72, 80, 80, 'i_play', '40FFFFFF', vis='String.IsEmpty(ListItem.Art(thumb))')
        p.img(0, 0, 400, 225, '$INFO[ListItem.Art(thumb)]', diffuse='mask_wide', aspect='scale')
        p.lab(4, 232, 392, 38, '$INFO[ListItem.Label]', 'mb', 'text', scroll=focused)
        p.lab(4, 270, 392, 64, item('plot'), 's', 'dim')
        if focused:
            p.img(-6, -6, 412, 237, 'ring_card', 'accent', border='30', vis='Control.HasFocus(90)')
        p.close()
    p.list(MARGIN - 9, 84, 1884, 350, 90, ep, (418, 350), orient='horizontal', nav=nav(up=60, down=90, left=90, right=90))
    p.close()
    return p.window(81)


SCREENS = {'main': main_window, 'player': player_window, 'menu': menu_window, 'phone': phone_window, 'game': game_window, 'title': title_window}


def ready():
    """The folder to hand to xbmcgui.WindowXML, with the files in it up to date."""
    t, f = theme(), fonts()
    stamp = hashlib.md5(repr((os.path.getsize(__file__), int(os.path.getmtime(__file__)), c.addon().getAddonInfo('version'), xbmc.getLanguage(), sorted(t.items()), sorted(f.items()))).encode()).hexdigest()[:12]
    root = c.profile('ui')
    folder = os.path.join(root, 'resources', 'skins', 'Default', '1080i')
    mark = os.path.join(root, 'stamp')
    try:
        with open(mark, encoding='utf-8') as h:
            if h.read() == stamp:
                return root
    except OSError:
        pass
    os.makedirs(folder, exist_ok=True)
    os.makedirs(os.path.join(root, 'resources', 'skins', 'Default', 'media'), exist_ok=True)
    for name, build in SCREENS.items():
        with open(os.path.join(folder, 'ablive-%s.xml' % name), 'w', encoding='utf-8') as h:
            h.write(build(Page(t, f)))
    with open(mark, 'w', encoding='utf-8') as h:
        h.write(stamp)
    return root
