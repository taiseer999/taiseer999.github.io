# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The screen, drawn for the skin in use. Measures, colours and arrangement are those of Nuvio KE's "Marquee" design
(ui/theme/MarqueeTokens.kt, GPL-3.0). It is 960 units wide, so one of its units is 2 pixels here.

Kodi only gives add-on windows the fonts of the running skin, so the file is written once per skin, into the add-on's
own data folder, with that skin's font names in it."""
import glob
import hashlib
import os
import re
from xml.sax.saxutils import escape

import xbmcvfs

from resources.lib import common as c

UI = 'special://home/addons/%s/resources/ui/' % c.ID

# ---- measures shared with app.py
SAFE = 96                                   # tvSafeHorizontal
GAP = 28                                    # between cards
P = 36                                      # room around a card for its glow and the larger size of the focused one
WIDE, POSTER, EPISODE, GRID = (456, 256), (224, 336), (416, 234), (414, 232)
FOLDER = (512, 288)                         # a folder's card in a row as high as posters
HOME_ROWS, FIND_ROWS, LIB_ROWS, DAYS = 30, 3, 8, 24        # Home gets as many as there are widgets, see room()
HOME, FIND, LIB, CAL = 5000, 5600, 5700, 5800        # first list of each page's rows
GRID_ID, FOUND_ID = 6501, 6502
TABS = ('home', 'library', 'calendar', 'live', 'youtube', 'search', 'settings')
OUT_TABS = ('live', 'youtube')               # these open another add-on, they have no page here
SLOTS = 13                                   # room for ratings in a line
TAB, LIB_TAB, SEC_TAB = 101, 301, 7301      # 50 more for the one that is selected
LIB_TABS = ('all', 'movies', 'tvshows', 'history')
SECTIONS = ('cast', 'related', 'trailers', 'set')
SEC = 7400                                  # lists of the sections, 10 apart
BARS = {'h': (4101, 4102, 4103, 4104), 'b': (4105,)}        # the bars of the hero blocks; Python sets their length
BAR = 320

COL = {'white': 'FFFFFFFF', 'black': 'FF000000', 'im2': 'B8FFFFFF', 'im3': '80FFFFFF', 'body': 'D9FFFFFF', 'glass': '24FFFFFF', 'row': '0FFFFFFF',
       'track': '40FFFFFF', 'chip': '99000000', 'backing': 'FF1A1A1A', 'panel': 'F70E0E0E', 'skel': '0FFFFFFF', 'accent': '$INFO[Window.Property(accent)]', 'dark55': '8C000000'}

# ---- the skin's fonts: the design's sizes, doubled -------------------------------

AF3 = {'hero': 'font_title_huge', 'title': 'font_title_midi', 'head': 'font_title_main', 'row': 'font_main_bold', 'tab': 'font_main', 'body': 'font_main',
       'meta': 'font_mini', 'card': 'font_mini_bold', 'button': 'font_main_bold', 'small': 'font_mini', 'eyebrow': 'font_tiny_bold', 'chip': 'font_tiny_bold', 'mark': 'font_main_bold'}
SIZES = {'hero': (96, 1), 'title': (68, 1), 'head': (56, 1), 'row': (30, 1), 'tab': (28, 0), 'body': (28, 0), 'meta': (26, 0), 'card': (26, 1), 'button': (28, 1),
         'small': (24, 0), 'eyebrow': (22, 1), 'chip': (20, 1), 'mark': (30, 1)}


def fonts():
    """{role: font name}: the nearest the running skin has to each size the design uses."""
    files = glob.glob(os.path.join(xbmcvfs.translatePath('special://skin/'), '*', '*Font*.xml'))
    text = ''
    for f in sorted(files, key=lambda x: os.path.basename(x) != 'Font.xml'):
        with open(f, encoding='utf-8', errors='replace') as h:
            text += h.read()
    names = set(re.findall(r'<name>\s*([^<]+?)\s*</name>', text))
    if set(AF3.values()) <= names:
        return dict(AF3)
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


# ---- small pieces -----------------------------------------------------------------

def prop(name):
    return '$INFO[Window.Property(%s)]' % name


def it(name):
    return '$INFO[ListItem.Property(%s)]' % name


def on(name, value=None):
    return 'String.IsEqual(Window.Property(%s),%s)' % (name, value) if value is not None else '!String.IsEmpty(Window.Property(%s))' % name


def no(name):
    return 'String.IsEmpty(Window.Property(%s))' % name


def has(name):
    return '!String.IsEmpty(ListItem.Property(%s))' % name


def hasnt(name):
    return 'String.IsEmpty(ListItem.Property(%s))' % name


def focus(id_):
    return 'Control.HasFocus(%s)' % id_


def nav(**kw):
    return ''.join('<on%s>%s</on%s>' % (k, v, k) for k, v in kw.items())


def moves(*rows):
    """Conditional animations: (condition, effect, end, milliseconds)."""
    return ''.join('<animation effect="%s" end="%s" time="%d"%s condition="%s" reversible="true">Conditional</animation>' % (
        effect, end, ms, ' tween="cubic" easing="out"' if effect != 'fade' else '', escape(cond, {'"': '&quot;'})) for cond, effect, end, ms in rows)


RISE = '<animation type="Visible"><effect type="fade" start="0" end="100" time="250"/><effect type="slide" start="0,24" end="0,0" time="250" tween="cubic" easing="out"/></animation>'
FADE = '<animation effect="fade" start="0" end="100" time="200">Visible</animation>'
OUT = '<animation effect="fade" start="100" end="0" time="120">Hidden</animation>'


# hidden while <prefix>_in is empty, then it comes up into its place; with the motion off it is never emptied
ENTER = ('<animation effect="fade" start="100" end="0" time="0" condition="String.IsEqual(Window.Property(%(in)s),0)" reversible="false">Conditional</animation>'
         '<animation effect="fade" start="0" end="100" time="360" condition="String.IsEqual(Window.Property(%(in)s),1)" reversible="false">Conditional</animation>'
         '<animation effect="slide" start="0,22" end="0,0" time="460" tween="cubic" easing="out" condition="String.IsEqual(Window.Property(%(in)s),1)" reversible="false">Conditional</animation>')
# a slow camera move over the picture
CAMERA = '<animation effect="zoom" start="100" end="110" center="1150,380" time="22000" tween="sine" easing="inout" pulse="true" condition="!String.IsEmpty(Window.Property(motion))">Conditional</animation>'


class Page:
    def __init__(self, f):
        self.f, self.out = f, []

    def raw(self, text):
        self.out.append(text)

    @staticmethod
    def _pos(x, y, w, h, id_, vis):
        return ' id="%s"' % id_ if id_ else '', '<left>%s</left><top>%s</top><width>%s</width><height>%s</height>%s' % (
            x, y, w, h, '<visible>%s</visible>' % escape(vis) if vis else '')

    def img(self, x, y, w, h, tex, color='', id_='', vis='', border='', diffuse='', aspect='', align='', extra='', valign=''):
        s, body = self._pos(x, y, w, h, id_, vis)
        plain = '/' not in tex and not tex.startswith('$') and tex
        attrs = ''.join(' %s="%s"' % kv for kv in (('border', border), ('diffuse', UI + diffuse + '.png' if diffuse else ''), ('colordiffuse', COL.get(color, color)),
                                                   ('background', 'true' if tex.startswith('$') else '')) if kv[1])
        self.raw('<control type="image"%s>%s<texture%s>%s</texture>%s%s</control>' % (
            s, body, attrs, UI + tex + '.png' if plain else escape(tex),
            '<aspectratio%s%s%s>%s</aspectratio>' % (' scalediffuse="false"' if diffuse else '', ' align="%s"' % align if align else '', ' aligny="%s"' % valign if valign else '', aspect) if aspect else '', extra))

    def lab(self, x, y, w, h, text, font='body', color='white', id_='', vis='', align='left', scroll=False, extra='', valign='center', wrap=False):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="label"%s>%s<label>%s</label><font>%s</font><textcolor>%s</textcolor><align>%s</align><aligny>%s</aligny>%s%s%s</control>' % (
            s, body, escape(text), self.f[font], COL.get(color, color), align, valign, '<scroll>true</scroll><scrollspeed>45</scrollspeed><pauseatend>1500</pauseatend>' if scroll else '',
            '<wrapmultiline>true</wrapmultiline>' if wrap else '', extra))

    def text(self, x, y, w, h, text, font='body', color='body', id_='', vis='', scroll=False, extra=''):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="textbox"%s>%s<label>%s</label><font>%s</font><textcolor>%s</textcolor>%s%s</control>' % (
            s, body, escape(text), self.f[font], COL.get(color, color), '<autoscroll delay="6000" time="2600" repeat="6000">true</autoscroll>' if scroll else '', extra))

    def open(self, x=0, y=0, w=1920, h=1080, id_='', vis='', extra='', kind='group'):
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="%s"%s>%s%s' % (kind, s, body, extra))

    def close(self):
        self.raw('</control>')

    def stack(self, x, y, w, h, gap, bottom=False, id_='', vis='', extra='', across=False, right=False):
        """Things one after another, whatever of them is there."""
        self.open(x, y, w, h, id_, vis, '<orientation>%s</orientation><itemgap>%s</itemgap><usecontrolcoords>true</usecontrolcoords><align>%s</align>%s' % (
            'horizontal' if across else 'vertical', gap, 'bottom' if bottom else 'right' if right else 'left', extra), 'grouplist')

    def list(self, x, y, w, h, id_, draw, size, kind='list', across=True, move='', vis='', fixed=None, preload=2, scroll=200, extra='', other=None):
        """other: (condition, draw, size) of the items while that condition holds."""
        s, body = self._pos(x, y, w, h, id_, vis)
        self.raw('<control type="%s"%s>%s<orientation>%s</orientation><scrolltime tween="cubic" easing="out">%d</scrolltime><preloaditems>%d</preloaditems>%s%s%s' % (
            kind, s, body, 'horizontal' if across else 'vertical', scroll, preload, '<focusposition>%s</focusposition>' % fixed if fixed is not None else '', move, extra))
        for cond, one, (iw, ih) in ([other] if other else []) + [('', draw, size)]:
            for focused in (False, True):
                tag = 'focusedlayout' if focused else 'itemlayout'
                self.raw('<%s width="%s" height="%s"%s>' % (tag, iw, ih, ' condition="%s"' % cond if cond else ''))
                one(focused)
                self.raw('</%s>' % tag)
        self.raw('</control>')

    def button(self, id_, x, y, w, h, tex_on='', tex_off='', border='', color_on='', color_off='', label='', font='tab', ink='white', ink_on='black', pad=28, move='', vis='', least=0, most=900):
        """A button as wide as its text when w is 'auto'."""
        s = '<left>%s</left><top>%s</top>%s<height>%s</height>' % (x, y, '<width min="%d" max="%d">auto</width>' % (least, most) if w == 'auto' else '<width>%s</width>' % w, h)

        def tex(tag, name, color):
            return '<%s%s%s>%s</%s>' % (tag, ' border="%s"' % border if border else '', ' colordiffuse="%s"' % COL.get(color, color) if color else '', UI + name + '.png', tag) if name else '<%s/>' % tag
        self.raw('<control type="button" id="%s">%s%s%s%s<label>%s</label><font>%s</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>%s</align><aligny>center</aligny>'
                 '<textoffsetx>%d</textoffsetx>%s</control>' % (id_, s, '<visible>%s</visible>' % escape(vis) if vis else '', tex('texturefocus', tex_on, color_on), tex('texturenofocus', tex_off, color_off),
                                                                 escape(label), self.f[font], COL.get(ink, ink), COL.get(ink_on, ink_on), 'center' if w != 'auto' else 'left', pad, move))

    def window(self, first):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="false">%s</defaultcontrol><coordinates><left>0</left><top>0</top></coordinates>'
                '<controls>\n%s\n</controls></window>\n') % (first, '\n'.join(self.out))


# ---- a card ------------------------------------------------------------------------

def chip(p, x, y, name='chip'):
    """A small dark pill whose width goes by the length of its text."""
    for size, w in (('a', 58), ('b', 92), ('c', 128), ('d', 190)):
        vis = 'String.IsEqual(ListItem.Property(%sw),%s)' % (name, size)
        p.img(x, y, w, 34, 'r8', 'chip', border='8', vis=vis)
        p.lab(x, y, w, 34, it(name), 'chip', 'white', align='center', vis=vis)


def card(p, id_, w, h, mask='wide', dim=False):
    """Picture to the edges, the title over its lower part, a bar for what was watched; white ring and a glow in the title's colour."""
    def draw(focused):
        here = focus(id_)
        big = ''
        if focused:
            big = '<animation effect="zoom" start="100" end="106" center="%d,%d" time="180" tween="cubic" easing="out" condition="%s" reversible="true">Conditional</animation>' % (P + w // 2, P + h // 2, here)
        p.open(0, 0, w + 2 * P, h + 2 * P, extra=big)
        if focused:
            p.img(P - 40, P - 40, w + 80, h + 80, 'glow', it('acc'), border='80', vis=here)
        p.img(P, P, w, h, 'r24', 'backing', border='24')
        p.img(P + w // 2 - 62, P + h // 2 - 86, 124, 124, it('icon'), aspect='keep', vis=has('icon'))
        p.img(P, P, w, h, '$INFO[ListItem.Art(thumb)]', diffuse='mask_' + mask, aspect='scale', extra='<fadetime>150</fadetime>')
        if dim:
            p.img(P, P, w, h, 'mask_' + mask, '8C000000', vis=has('past'))
        p.img(P, P, w, h, 'edge_' + mask, vis='!' + here if focused else '')

        p.img(P, P, w, h, 'shade_' + mask, vis=hasnt('bare'))
        chip(p, P + 20, P + 20)
        p.img(P + w - 60, P + 20, 40, 40, 'circle', 'white', vis=has('seen'))
        p.img(P + w - 54, P + 26, 28, 28, 'i_check', 'black', vis=has('seen'))
        two = has('sub')
        for vis, top in ((hasnt('sub') + ' + ' + hasnt('bare'), h - 64), (two, h - 92)):
            p.lab(P + 24, P + top, w - 48, 36, '$INFO[ListItem.Label]', 'card', 'white', vis=vis, scroll=focused)
        p.lab(P + 24, P + h - 58, w - 48, 34, it('sub'), 'small', 'im2', vis=two)
        p.img(P + 24, P + h - 20, w - 48, 6, 'bar', 'track', border='3', vis=has('bar'))
        p.img(P + 24, P + h - 20, w - 48, 6, it('bar'), it('acc'), vis=has('bar'))
        if not focused:
            p.img(P, P, w, h, 'mask_' + mask, '66000000', vis=here, extra=FADE + OUT)
        if focused:
            p.img(P - 4, P - 4, w + 8, h + 8, 'ring', 'white', border='32', vis=here)
        p.close()
    return draw


def band(p, first, n, top, size, up, mask, pinned=1, heading=True):
    """Rows of cards, one below the other. The row with the highlight stands at the top of the band, with the card
    before it looking in from the left; the next row's title shows under it. Each row is as tall as the whole band and
    the gap takes that back, so the grouplist always puts the focused one first."""
    w, h = size
    area, head = 1080 - top, 64 if heading else 0
    pitch = head + h + 44
    room = 1920 + (FOLDER[0] - w if first == HOME and mask == 'poster' else 0)      # what is moved to the left is cut off by this width first
    p.open(0, top, room, area, first + (590 if first == HOME else 90), extra='<orientation>vertical</orientation><itemgap>%d</itemgap><scrolltime tween="cubic" easing="out">260</scrolltime>' % (pitch - area), kind='grouplist')
    for r in range(n):
        id_ = first + r
        p.open(0, 0, room, area, id_=first + 1000 * 20 + r, vis=on('row%d' % id_))
        p.lab(SAFE, 0, 1600, 40, prop('row%d' % id_), 'row', 'white', vis=focus(id_))
        p.lab(SAFE, 0, 1600, 40, prop('row%d' % id_), 'row', 'im2', vis='!' + focus(id_))
        more = {}
        if first == HOME and mask == 'poster':      # folders are wide cards there too; the whole list moves, for its second place is the one in sight
            tw, th = FOLDER
            wide = on('wide%d' % id_)
            more = {'other': (wide, card(p, id_, tw, th), (tw + GAP, h + 2 * P)),
                    'extra': '<animation effect="slide" start="0,0" end="%d,0" time="0" condition="%s">Conditional</animation>' % (w - tw, wide)}
        p.list(SAFE - P - pinned * (w + GAP), head - P, 1920 + P + pinned * (w + GAP) + (FOLDER[0] - w if more else 0), h + 2 * P, id_, card(p, id_, w, h, mask), (w + GAP, h + 2 * P), kind='fixedlist', fixed=pinned,
               move=nav(up=up if r == 0 else id_ - 1, down=id_ + 1 if r < n - 1 else id_), preload=3, **more)
        p.close()
    p.close()


def skeleton(p, top, size, vis):
    w, h = size
    p.open(0, 0, 1920, 1080, vis=vis, extra=FADE)
    p.img(SAFE, top + 8, 300, 24, 'r8', 'skel', border='8')
    x = SAFE
    while x < 1920:
        p.img(x, top + 64, w, h, 'r24', 'skel', border='24')
        x += w + GAP
    p.img(SAFE, top - 330, 180, 22, 'r8', 'skel', border='8')
    p.img(SAFE, top - 284, 620, 90, 'r16', 'skel', border='16')
    p.img(SAFE, top - 168, 520, 24, 'r8', 'skel', border='8')
    p.img(SAFE, top - 124, 800, 24, 'r8', 'skel', border='8')
    p.close()


def bar(p, id_, w):
    """A bar in the title's colour; Python sets how long its second part is."""
    p.img(0, 12, w, 6, 'bar', '38FFFFFF', border='3')
    p.img(0, 12, 6, 6, 'bar', 'accent', id_=id_, border='3')


def story(p, x, w, lines, name):
    """So many lines of a text and no more. Kodi shows as many as it takes to fill the label's height, by a line height
    that differs from font to font and screen to screen: the label is low, and a group around it holds the room."""
    p.open(x, 0, w, 38 * lines + 4, vis=on(name))
    p.lab(0, 0, w, {1: 18, 2: 44, 3: 78}[lines], prop(name), color='body', wrap=True, valign='top')
    p.close()


def ratings(p, x, prefix):
    """The ratings as Arctic Fuse 3 shows them: its own small pictures, each with its value."""
    p.stack(x, 0, 1720, 44, 0, across=True, vis=on(prefix + '_r0'))
    for i in range(SLOTS):
        n = '%s_r%d' % (prefix, i)
        # a pill in two parts: the left one holds the picture, the right one is a button because only that grows with its text
        for wide, w in ((no(n + 'w'), 52), (on(n + 'w'), 72)):
            p.open(0, 0, w, 44, vis=on(n + 'i') + ' + ' + wide)
            p.img(0, 0, w, 44, 'g_l', border='22,0,1,0')
            p.img(14, 7, w - 20, 30, prop(n + 'i'), aspect='keep')
            p.close()
        p.open(0, 0, 22, 44, vis=on(n) + ' + ' + no(n + 'i'))
        p.img(0, 0, 22, 44, 'g_l', border='21,0,1,0')
        p.close()
        p.button(0, 0, 0, 'auto', 44, '', 'g_r', '2,0,22,0', label=prop(n), font='meta', pad=0, vis=on(n), move='<enable>false</enable><disabledcolor>E6FFFFFF</disabledcolor>')
        p.open(0, 0, 10, 44, vis=on(n))
        p.close()
    p.close()


def hero(p, bottom, vis, title='hero', width=920, top=130, prefix='h', lines=2, bar_id=4101, logo=190, credits=True):
    """Small heading, logo or name, facts, what is left, two lines of the story; it stands on the row below it."""
    p.open(vis=vis, extra=ENTER % {'in': prefix + '_in'})
    p.stack(SAFE, top, 1724, bottom - top + 10, 14, bottom=True, vis=on(prefix + '_name'), extra='<scrolltime>0</scrolltime>')
    p.lab(0, 0, width, 30, prop(prefix + '_eye'), 'eyebrow', 'accent', vis=on(prefix + '_eye'))
    p.img(0, 0, 600, logo, prop(prefix + '_logo'), aspect='keep', align='left', valign='bottom', vis=on(prefix + '_logo'), extra='<fadetime>200</fadetime>')
    p.lab(0, 0, width, 104, prop(prefix + '_name'), title, vis=no(prefix + '_logo'), scroll=True)
    p.lab(0, 0, width, 36, prop(prefix + '_meta'), 'meta', 'im2', vis=on(prefix + '_meta'), scroll=True)
    ratings(p, 0, prefix)
    p.open(0, 0, width, 30, vis=on(prefix + '_left'))
    bar(p, bar_id, BAR)
    p.lab(342, 0, 500, 30, prop(prefix + '_left'), 'small', 'im2')
    p.close()
    story(p, 0, width - 80, lines, prefix + '_plot')
    if credits:
        p.lab(0, 0, width - 80, 36, prop(prefix + '_credit'), 'meta', 'im3', vis=on(prefix + '_credit'))
    p.close()
    p.close()


def message(p, vis, name='n'):
    """What a page says when it has nothing to show."""
    p.open(SAFE, 352, 1040, 420, vis=vis + ' + ' + on(name + '_title'), extra=RISE)
    p.lab(0, 0, 1040, 84, prop(name + '_title'), 'title')
    p.text(0, 100, 880, 150, prop(name + '_body'), 'body', 'im2')
    p.button(4001, 0, 280, 'auto', 72, 'tab_on', 'chip_sel', '30,0,30,0', label=c.T('retry'), vis=on(name + '_retry'), move=nav(up=TAB, down=4001))
    p.close()


# ---- the parts of the window ---------------------------------------------------------

WHITE_ICONS = 'resource.images.weathericons.white'


def top_bar(p):
    main = '[' + ' | '.join(on('page', x) for x in TABS) + ']'
    p.open(0, 0, 1920, 200, vis=main, extra=FADE)
    p.img(0, 0, 1920, 192, 's_top')
    p.img(60, 36, 1800, 88, 'g_bar', border='46,0,46,0')
    p.img(SAFE, 57, 86, 46, 'logo', aspect='keep', align='left')
    p.stack(206, 44, 1270, 72, -6, across=True, id_=100, extra=nav(down=199))
    for i, name in enumerate(TABS):
        show = on('t_' + name) + ' + ' if name in ('live', 'youtube', 'calendar') else ''
        # while the highlight is in the bar it alone says where you are; the line comes back when it has gone down
        here = on('page', name) + ' + ' + no('bar')
        p.button(TAB + i, 0, 0, 'auto', 72, 'tab_on', '', '30,0,30,0', label=c.T(name), ink='im3', vis=show + '![' + here + ']')
        p.button(TAB + 50 + i, 0, 0, 'auto', 72, 'tab_line', 'tab_line', '30,0,30,0', label=c.T(name), ink_on='white', vis=show + here)
    p.close()
    # the weather stands right before the clock, however wide that is; Weather.IsFetched also makes Kodi fetch it
    p.stack(1336, 50, 400, 60, 12, across=True, right=True)
    there = on('weather') + ' + Weather.IsFetched + !String.IsEmpty(Weather.Temperature)'
    p.img(0, 8, 44, 44, '$INFO[Weather.FanartCode,resource://%s/,.png]' % WHITE_ICONS if c.has(WHITE_ICONS) else '$INFO[Weather.ConditionsIcon]', aspect='keep', vis=there)
    p.lab(0, 0, 'auto', 60, '$INFO[Weather.Temperature]', 'tab', 'im2', vis=there)
    p.img(0, 18, 2, 24, 'white', 'im3', vis=there)
    p.lab(0, 0, 'auto', 60, '$INFO[System.Time]', 'tab', 'im2')
    p.close()
    p.img(1764, 50, 60, 60, 'circle', 'glass')
    p.img(1776, 62, 36, 36, 'i_person', 'im2')
    p.img(1764, 50, 60, 60, '$INFO[System.ProfileThumb]', diffuse='circle', aspect='scale')
    p.close()


def backdrop(p):
    # the trailer is the lowest thing there is: on some boxes the video lies under Kodi's picture and needs a clear view
    p.raw('<control type="videowindow"><left>0</left><top>0</top><width>1920</width><height>1080</height><visible>%s</visible></control>' % on('trailer'))
    away = '<animation effect="fade" start="100" end="0" time="700" condition="!String.IsEmpty(Window.Property(trailer))" reversible="true">Conditional</animation>'
    p.img(0, 0, 1920, 1080, 'white', 'black', extra=away)
    lit = '[%s]' % ' | '.join(on('page', x) for x in ('home', 'search', 'library', 'grid', 'detail'))
    p.open(vis=lit)
    p.open(extra=away)
    p.img(0, 0, 1920, 1080, prop('bg'), aspect='scale', valign='top', extra='<fadetime>500</fadetime>' + CAMERA)
    p.close()
    for vis, suffix in (('!' + on('page', 'detail'), ''), (on('page', 'detail'), '_d')):
        p.img(0, 0, 1920, 1080, 's_left' + suffix, vis=vis)
        p.img(0, 0, 1920, 1080, 's_bottom' + suffix, vis=vis)
    p.close()
    # light of the title's own colour, from below on the left and above on the right
    p.img(-760, 420, 1900, 1300, 'wash', 'accent', extra='<fadetime>600</fadetime>')
    p.img(1180, -620, 1500, 1100, 'wash', 'accent', vis='!' + lit)


def home_page(p, shape):
    size, mask = (WIDE, 'wide') if shape == 'wide' else (POSTER, 'poster')
    top = 1080 - 92 - size[1] - 64
    here = on('page', 'home')
    p.open(vis=here, extra=FADE)
    hero(p, top - 46, no('h_wait'), top=146, logo=190 if shape == 'wide' else 108)
    band(p, HOME, HOME_ROWS, top, size, 195, mask)
    skeleton(p, top, size, on('h_wait'))
    message(p, here)
    p.close()


def search_page(p, shape):
    size, mask = (WIDE, 'wide') if shape == 'wide' else (POSTER, 'poster')
    here = on('page', 'search')
    p.open(vis=here, extra=FADE)
    down = 199
    for id_, x, icon in ((201, SAFE, 'explore'), (202, 208, 'history')):
        p.img(x, 144, 88, 88, 'circle', 'glass', vis='!' + focus(id_))
        p.img(x, 144, 88, 88, 'circle', 'white', vis=focus(id_))
        for vis, ink in (('!' + focus(id_), 'white'), (focus(id_), 'black')):
            p.img(x + 26, 170, 36, 36, 'i_' + icon, ink, vis=vis)
        p.button(id_, x, 144, 88, 88, move=nav(up=195, down=down, left=id_ - 1 if id_ > 201 else 201, right=id_ + 1))
    p.img(320, 144, 1504, 88, 'pill88', '14FFFFFF', border='44,0,44,0', vis='!' + focus(203))
    p.img(320, 144, 1504, 88, 'pill88', '24FFFFFF', border='44,0,44,0', vis=focus(203))
    p.img(320, 144, 1504, 88, 'edge44', '29FFFFFF', border='44', vis='!' + focus(203))
    p.img(320, 144, 1504, 88, 'edge44', 'white', border='44', vis=focus(203))
    p.img(352, 170, 36, 36, 'i_search', 'im2')
    p.lab(408, 144, 1380, 88, prop('q'), 'row', 'white', vis=on('q'))
    p.lab(408, 144, 1380, 88, c.T('search_hint'), 'row', 'im3', vis=no('q'))
    p.button(203, 320, 144, 1504, 88, move=nav(up=195, down=down, left=202, right=203))
    hero(p, 622, no('s_wait') + ' + ' + no('n_title'), 'title', 1120, 252, lines=1, bar_id=4102, logo=116)
    # what was found, or a grid to look around in
    p.open(vis=on('q'))
    band(p, FIND, FIND_ROWS, 1080 - 92 - size[1] - 64 if shape == 'wide' else 660, size, 203, mask)
    p.close()
    p.open(vis=no('q'))
    p.lab(SAFE, 690, 1700, 40, prop('g_disc'), 'row')
    grid(p, GRID_ID, 756, 203)
    p.close()
    p.open(SAFE, 756, 1800, 232, vis=on('s_wait'))
    for k in range(4):
        p.img(k * 438, 0, 414, 232, 'r24', 'skel', border='24')
    p.close()
    message(p, here)
    p.close()


def grid(p, id_, y, up):
    w, h = GRID
    p.list(SAFE - P, y - P, 438 * 4 + P, 1080 - y + P, id_, card(p, id_, w, h), (438, 256), kind='panel', across=False, move=nav(up=up, down=id_, left=id_, right=id_), preload=1)


def library_page(p, shape):
    size, mask = (WIDE, 'wide') if shape == 'wide' else (POSTER, 'poster')
    here = on('page', 'library')
    top = 1080 - 92 - size[1] - 64
    p.open(vis=here, extra=FADE)
    p.stack(SAFE - 28, 152, 1500, 72, -6, across=True, id_=300, extra=nav(up=195, down=199))
    for i, name in enumerate(LIB_TABS):
        here = on('ltab', name) + ' + ' + no('lbar')
        for base, vis, ink, tex in ((LIB_TAB, '![' + here + ']', 'im3', ''), (LIB_TAB + 50, here, 'white', 'chip_sel')):
            p.button(base + i, 0, 0, 'auto', 72, 'chip_on', tex, '32,0,32,0', label=c.T(name), ink=ink, vis=vis)
    p.close()
    hero(p, top - 46, no('l_wait') + ' + ' + no('n_title'), 'title', top=254 if shape == 'wide' else 246, credits=False, bar_id=4103, logo=124 if shape == 'wide' else 84, lines=2 if shape == 'wide' else 1)
    band(p, LIB, LIB_ROWS, top, size, 194, mask)
    skeleton(p, top, size, on('l_wait'))
    message(p, here)
    p.close()


def calendar_page(p):
    here = on('page', 'calendar')
    w, h = WIDE
    p.open(vis=here, extra=FADE)
    p.open(0, 130, 1920, 950, CAL + 90, extra='<orientation>vertical</orientation><itemgap>0</itemgap><scrolltime tween="cubic" easing="out">260</scrolltime>', kind='grouplist')
    for r in range(DAYS):
        id_ = CAL + r
        p.open(0, 0, 1920, 316, id_=25800 + r, vis=on('row%d' % id_))
        p.lab(SAFE, 22, 250, 36, prop('wd%d' % id_), 'card', 'EBFFFFFF', vis=no('now%d' % id_))
        p.lab(SAFE, 22, 250, 36, prop('wd%d' % id_), 'card', 'accent', vis=on('now%d' % id_))
        p.lab(SAFE, 66, 250, 64, prop('row%d' % id_), 'head')
        p.lab(SAFE, 130, 250, 36, prop('mo%d' % id_), 'meta', 'im2')
        p.list(400 - P, 14 - P + 6, 1920 - 400 + P, h + 2 * P - 6, id_, card(p, id_, w, h, dim=True), (w + GAP, h + 2 * P - 6),
               move=nav(up=195 if r == 0 else id_ - 1, down=id_ + 1 if r < DAYS - 1 else id_, left=id_, right=id_))
        p.close()
    p.close()
    p.open(vis=on('c_wait'), extra=FADE)
    for r, n in ((0, 3), (1, 2), (2, 1)):
        p.img(SAFE, 150 + r * 316, 116, 30, 'r8', 'skel', border='8')
        p.img(SAFE, 200 + r * 316, 152, 56, 'r8', 'skel', border='8')
        for k in range(n):
            p.img(400 + k * (w + GAP), 150 + r * 316, w, h, 'r24', 'skel', border='24')
    p.close()
    message(p, here)
    p.close()


def settings_page(p):
    here = on('page', 'settings')
    p.open(vis=here, extra=FADE)

    def rail(focused):
        sel = has('on')
        mine = focus(8000)
        if focused:
            p.img(SAFE - 96, 0, 408, 76, 'r24', 'white', border='24', vis=mine)
        p.img(0, 22, 6, 32, 'bar', 'white', border='3', vis=sel + (' + !' + mine if focused else ''))
        for vis, ink in (((mine, 'black'), ('!' + mine + ' + ' + sel, 'white'), ('!' + mine + ' + ' + hasnt('on'), 'im3')) if focused else ((sel, 'white'), (hasnt('on'), 'im3'))):
            p.img(28, 20, 36, 36, it('icon'), ink, vis=vis)
            p.lab(88, 0, 310, 76, '$INFO[ListItem.Label]', 'tab', ink, vis=vis)
    p.list(SAFE, 168, 408, 800, 8000, rail, (408, 80), across=False, move=nav(up=195, down=8000, left=8000, right=8100))
    p.lab(568, 160, 1256, 76, prop('s_title'), 'head')
    p.lab(568, 234, 1256, 36, prop('s_sub'), 'meta', 'im3')

    def row(focused):
        mine = focus(8100)
        p.img(0, 0, 1256, 96, 'r24', 'row', border='24')
        if focused:
            p.img(0, 0, 1256, 96, 'r24', '1FFFFFFF', border='24', vis=mine)
            p.img(0, 0, 1256, 96, 'ring_s', 'white', border='24', vis=mine)
        p.lab(28, 12, 800, 38, '$INFO[ListItem.Label]', 'tab', 'white', vis=has('sub'), scroll=focused)
        p.lab(28, 50, 860, 34, it('sub'), 'small', 'im3', vis=has('sub'), scroll=focused)
        p.lab(28, 0, 800, 96, '$INFO[ListItem.Label]', 'tab', 'white', vis=hasnt('sub'), scroll=focused)
        for state, tex, ink, x in (('on', 'white', 'black', 1194), ('off', '38FFFFFF', 'BFFFFFFF', 1166)):
            vis = 'String.IsEqual(ListItem.Property(switch),%s)' % state
            p.img(1160, 28, 68, 40, 'sw', tex, vis=vis)
            p.img(x, 34, 28, 28, 'knob', ink, vis=vis)
        p.lab(700, 0, 480, 96, it('value'), 'body', 'im2', align='right', vis=has('value') + ' + ' + has('go'))
        p.lab(700, 0, 528, 96, it('value'), 'body', 'im2', align='right', vis=has('value') + ' + ' + hasnt('go'))
        p.img(1196, 30, 36, 36, 'i_chevron_right', 'im3', vis=has('go'))
    p.list(568, 296, 1256, 756, 8100, row, (1256, 108), across=False, move=nav(up=195, down=8100, left=8000, right=8100))
    p.close()


def grid_page(p):
    """See all, a folder of the build, or what a person was in."""
    p.open(vis=on('page', 'grid'), extra=FADE)
    p.lab(SAFE, 50, 1700, 60, prop('crumb'), 'tab')
    hero(p, 690, no('g_wait') + ' + ' + no('n_title'), 'title', 1120, 130, bar_id=4104)
    grid(p, FOUND_ID, 756, FOUND_ID)
    p.open(SAFE, 756, 1800, 232, vis=on('g_wait'))
    for k in range(4):
        p.img(k * 438, 0, 414, 232, 'r24', 'skel', border='24')
    p.close()
    message(p, on('page', 'grid'))
    p.close()


ACTIONS = ((7102, 'playlist_add'), (7103, 'movie'), (7104, 'info'), (7105, 'tune'))


def detail_page(p):
    """Three places: the title itself, its episodes, and the rest (cast, more like this, trailers)."""
    info, sec = no('dz'), on('dz', 'sec')
    tv = on('d_tv')
    p.open(vis=on('page', 'detail'), extra=FADE)
    p.open(vis=info, extra=RISE + OUT)
    p.stack(SAFE - 30, 120, 1758, 760, 20, id_=7000, extra='<scrolltime>0</scrolltime>')
    p.lab(30, 0, 1000, 30, prop('d_eye'), 'eyebrow', 'accent')
    p.img(30, 0, 720, 196, prop('d_logo'), aspect='keep', align='left', valign='center', vis=on('d_logo'), extra='<fadetime>200</fadetime>')
    p.lab(30, 0, 1400, 120, prop('d_name'), 'hero', vis=no('d_logo'), scroll=True)
    p.lab(30, 0, 1100, 36, prop('d_meta'), 'meta', 'im2', vis=on('d_meta'))
    ratings(p, 30, 'd')
    story(p, 30, 940, 3, 'd_plot')
    p.lab(30, 0, 1000, 36, prop('d_credit'), 'meta', 'im3', vis=on('d_credit'))
    p.open(0, 0, 1758, 124)
    p.stack(12, 0, 1746, 124, 10, across=True, id_=7100, extra=nav(up=7100, down=199))
    p.button(7101, 0, 8, 'auto', 108, 'pill96f', 'pill96f', '54,0,54,0', color_off='', label=prop('d_play'), font='button', ink='black', pad=54, move=nav(up=7101, right=7102), least=220)
    for id_, icon in ACTIONS:
        vis = {7103: on('d_trailer')}.get(id_, '')
        p.open(0, 18, 100, 88, id_ + 50, vis=vis)       # the row sends the highlight to this number, it hands it to its button
        p.img(0, 0, 88, 88, 'circle', 'glass', vis='!' + focus(id_))
        p.img(0, 0, 88, 88, 'circle', 'white', vis=focus(id_))
        for v, ink in (('!' + focus(id_), 'white'), (focus(id_), 'black')):
            p.img(26, 26, 36, 36, 'i_' + icon, ink, vis=v)
        p.button(id_, 0, 0, 88, 88, move=nav(up=id_, down=199, left=id_ - 1, right=min(7105, id_ + 1)))
        p.close()
    p.lab(0, 18, 420, 88, prop('d_hint'), 'small', 'im2')
    p.close()
    p.img(54, 44, 36, 36, 'i_play_arrow', 'black')
    p.close()
    p.close()
    p.close()
    # a line at the top once the page has moved on
    p.lab(SAFE, 52, 1700, 60, prop('d_line'), 'tab', vis='!' + info, extra=FADE)
    hero(p, 626, '!' + info, 'title', 960, 120, 'b', bar_id=4105)
    # seasons and episodes
    w, h = EPISODE
    p.open(vis=tv + ' + !' + sec, extra=moves((info, 'slide', '0,200', 260)) + FADE + OUT)

    def season(focused):
        mine = focus(7200)
        if focused:
            p.img(0, 0, 212, 72, 'chip_on', 'white', border='32,0,32,0', vis=mine)
            p.lab(0, 0, 212, 72, '$INFO[ListItem.Label]', 'tab', 'black', align='center', vis=mine)
            p.img(0, 0, 212, 72, 'chip_sel', border='32,0,32,0', vis='!' + mine)
            p.lab(0, 0, 212, 72, '$INFO[ListItem.Label]', 'tab', 'white', align='center', vis='!' + mine)
        else:
            p.lab(0, 0, 212, 72, '$INFO[ListItem.Label]', 'tab', 'im3', align='center')
    p.list(SAFE, 668, 1800, 72, 7200, season, (220, 72), move=nav(up=192, down=7210))
    p.list(SAFE - P - w - GAP, 760 - P, 1920 + P + w + GAP, h + 2 * P, 7210, card(p, 7210, w, h), (w + GAP, h + 2 * P), kind='fixedlist', fixed=1,
           move=nav(up=7200, down=193), preload=3)
    p.close()
    # the rest
    p.open(extra=moves((info + ' + ' + tv, 'slide', '0,200', 260), (info + ' + ' + no('d_tv'), 'slide', '0,-144', 260), (sec, 'slide', '0,-358', 260)))
    p.stack(SAFE - 28, 1016, 1700, 72, -6, across=True, id_=7300, extra=nav(up=198, down=197))
    for i, name in enumerate(SECTIONS):
        for base, vis, ink in ((SEC_TAB, '!' + on('sec', name), 'im3'), (SEC_TAB + 50, on('sec', name), 'white')):
            p.button(base + i, 0, 0, 'auto', 72, 'tab_on', '', '30,0,30,0', label=c.T(name), ink=ink, vis=on('has_' + name) + ' + ' + vis)
    p.close()

    def person(focused):
        mine = focus(SEC)
        if focused:
            p.img(P - 4, P - 4, 168, 168, 'ring_c', 'white', vis=mine)
        p.img(P, P, 160, 160, 'circle', 'backing')
        p.img(P + 52, P + 52, 56, 56, 'i_person', 'im3', vis='String.IsEmpty(ListItem.Art(thumb))')
        p.img(P, P, 160, 160, '$INFO[ListItem.Art(thumb)]', diffuse='circle', aspect='scale', valign='top')
        p.lab(P - 22, P + 170, 204, 34, '$INFO[ListItem.Label]', 'small', 'white', align='center', scroll=focused)
        p.lab(P - 22, P + 202, 204, 32, it('sub'), 'chip', 'im3', align='center', scroll=focused)
    p.list(SAFE - P, 1108 - P, 1920 - SAFE + P, 244 + 2 * P, SEC, person, (228, 244 + 2 * P), move=nav(up=193, down=SEC, left=SEC, right=SEC), vis=on('sec', 'cast'))
    for i, name in enumerate(SECTIONS[1:], 1):
        id_ = SEC + 10 * i
        p.list(SAFE - P, 1108 - P, 1920 - SAFE + P, h + 2 * P, id_, card(p, id_, w, h), (w + GAP, h + 2 * P), move=nav(up=193, down=id_, left=id_, right=id_), vis=on('sec', name))
    p.close()
    p.close()


def about_sheet(p):
    p.open(vis=on('about'), extra=FADE)
    p.img(0, 0, 1920, 1080, 'white', 'F2000000')
    p.lab(SAFE, 88, 840, 30, prop('a_eye'), 'eyebrow', 'accent')
    p.lab(SAFE, 126, 840, 84, prop('d_name'), 'title', scroll=True)
    p.lab(SAFE, 212, 840, 36, prop('a_orig'), 'meta', 'im3')
    p.text(SAFE, 272, 840, 720, prop('d_plot'), 'body', 'body', scroll=True)

    def fact(_focused):
        p.img(0, 0, 800, 2, 'white', '12FFFFFF')
        p.lab(0, 8, 230, 40, '$INFO[ListItem.Label]', 'meta', 'im3', valign='top')
        p.text(244, 8, 556, 76, it('v'), 'meta', 'white')
    p.list(1024, 120, 800, 900, 7600, fact, (800, 92), across=False, move=nav(up=7600, down=7600, left=7600, right=7600))
    p.close()


def panel(p):
    """Choices beside the page, which goes dark behind it."""
    p.open(vis=on('panel'), extra=FADE)
    p.img(0, 0, 1920, 1080, 'white', '8C000000')
    p.close()
    p.open(1268, 48, 604, 984, vis=on('panel'), extra='<animation type="Visible"><effect type="fade" start="0" end="100" time="180"/><effect type="slide" start="60,0" end="0,0" time="220" tween="cubic" easing="out"/></animation>')
    p.img(0, 0, 604, 984, 'r40', 'panel', border='40')
    p.lab(40, 34, 524, 30, prop('p_eye'), 'eyebrow', 'accent')
    p.lab(40, 66, 524, 46, prop('panel'), 'row', scroll=True)

    def choice(focused):
        mine = focus(900)
        if focused:
            p.img(0, 4, 540, 84, 'r24', 'white', border='24', vis=mine)
        for vis, ink, dim in (((mine, 'black', 'dark55'), ('!' + mine, 'white', 'im3')) if focused else (('', 'white', 'im3'),)):
            p.img(26, 28, 36, 36, it('icon'), ink, vis=vis)
            p.lab(84, 0, 400, 92, '$INFO[ListItem.Label]', 'tab', ink, vis=vis, scroll=focused)
            p.img(490, 30, 32, 32, 'i_check', ink, vis=(vis + ' + ' if vis else '') + has('on'))
    p.list(32, 132, 540, 828, 900, choice, (540, 92), across=False, move=nav(up=900, down=900, left=900, right=900))
    p.close()


def main_window(p, shape):
    # one row that is there for as long as this window is the same one (app.onInit looks at it)
    p.raw('<control type="list" id="990"><left>-50</left><top>0</top><width>10</width><height>10</height><itemlayout width="10" height="10"/><focusedlayout width="10" height="10"/></control>')
    backdrop(p)
    home_page(p, shape)
    search_page(p, shape)
    library_page(p, shape)
    calendar_page(p)
    settings_page(p)
    top_bar(p)
    grid_page(p)
    detail_page(p)
    about_sheet(p)
    panel(p)
    # places the highlight is sent to, for app.onFocus to send on to where it belongs at that moment
    for id_ in range(192, 200):
        p.raw('<control type="button" id="%d"><left>-20</left><top>-20</top><width>4</width><height>4</height><texturefocus/><texturenofocus/><label></label></control>' % id_)
    p.img(900, 980, 120, 6, 'bar', 'accent', border='3', vis=on('busy'), extra='<animation effect="fade" start="25" end="100" time="500" pulse="true" condition="true">Conditional</animation>')
    intro(p)
    return p.window(196)


def intro(p):
    """The mark, for the second in which the first lists are read."""
    p.open(vis=no('ready'), extra='<animation effect="fade" start="100" end="0" time="450" tween="cubic" easing="inout">Hidden</animation>')
    p.img(0, 0, 1920, 1080, 'white', 'FF050507')
    p.open(extra='<animation effect="fade" start="0" end="100" time="700" condition="true">Conditional</animation><animation effect="zoom" start="80" end="112" center="960,520" time="1700" tween="cubic" easing="out" condition="true">Conditional</animation>')
    p.img(160, -60, 1600, 1160, 'wash', 'FFDDA84E')
    p.close()
    p.open(extra='<animation effect="fade" start="0" end="100" time="500" condition="true">Conditional</animation><animation effect="zoom" start="88" end="100" center="960,540" time="1100" tween="cubic" easing="out" condition="true">Conditional</animation>')
    p.img(660, 390, 600, 300, 'logo_big', aspect='keep')
    p.close()
    p.close()


def room(rows):
    """As many rows in Home as the widgets need, hidden ones too, and no more: each one makes the window slower to open."""
    global HOME_ROWS
    need = 2 + sum(1 + r['below'] for r in rows)
    HOME_ROWS = min(200, max(30, (need + 9) // 10 * 10))


def ready():
    """The folder to hand to xbmcgui.WindowXML, with the file in it up to date."""
    f, shape = fonts(), c.prefs()['shape']
    stamp = hashlib.md5(repr((os.path.getsize(__file__), int(os.path.getmtime(__file__)), c.version(), c.arabic(), c.has(WHITE_ICONS), shape, HOME_ROWS, sorted(f.items()))).encode()).hexdigest()[:12]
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
    with open(os.path.join(folder, 'abcinema-main.xml'), 'w', encoding='utf-8') as h:
        h.write(main_window(Page(f), shape))
    with open(mark, 'w', encoding='utf-8') as h:
        h.write(stamp)
    return root
