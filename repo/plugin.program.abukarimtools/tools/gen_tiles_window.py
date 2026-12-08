# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Generate the AB Tools picture view (4.12.174):

  resources/skins/Default/1080i/abk_tiles.xml   - every skin
  resources/af3_settings/abk_tiles.xml          - Arctic Fuse 3 (theme colours)

The same page as abk_settings.xml (settings_engine.Page, same control ids),
drawn as pictures: the sections are a row of picture tabs at the top, the
entries of the chosen section are picture cards under it - the icon, a short
name and On / Off or the current value. No long text on the cards; the
focused card's description is one dim line at the foot.

Run from the add-on root:  python3 tools/gen_tiles_window.py
tools/selftest.py checks that the shipped files equal this output.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_settings_window import (ROOT, ADDON, TEX, PALETTES, GL, W, H,   # noqa: E402
                                 image, label, mx, al)

OUT_GENERIC = os.path.join(ROOT, 'resources', 'skins', 'Default', '1080i', 'abk_tiles.xml')
OUT_AF3 = os.path.join(ROOT, 'resources', 'af3_settings', 'abk_tiles.xml')

MEDIA = ADDON + 'resources/skins/Default/media/'
OUTLINE = MEDIA + 'abk_sq_outline.png'
GREEN = 'FF2FD07A'
S_ON = '$ADDON[plugin.program.abukarimtools 32449]'
S_OFF = '$ADDON[plugin.program.abukarimtools 30857]'

# geometry inside the 1560-wide centred group
TABS = dict(y=150, h=176)          # section tabs row
TAB_W = 222                        # 7 tabs fill the 1560 row
CARDS = dict(y=346, h=664)         # entry cards panel (2 rows)
CARD_W, CARD_H = 260, 332
FOOT_Y = 1018


def tab_layout(p, focused, list_id):
    w, h = TAB_W, TABS['h']
    has = 'Control.HasFocus(%d)' % list_id
    out = []
    # card
    out.append(image(8, 6, w - 16, h - 12, TEX['card'], p['FG06'], w, False, border=24))
    if focused:
        out.append(image(8, 6, w - 16, h - 12, TEX['card'], p['FG12'], w, False, border=24))
        out.append(image(4, 2, w - 8, h - 4, OUTLINE, p['FG100'], w, False, border=22, visible=has))
        out.append(image(4, 2, w - 8, h - 4, OUTLINE, p['FG30'], w, False, border=22, visible='!' + has))
    out.append(image((w - 84) // 2, 16, 84, 84, '$INFO[ListItem.Icon]', 'FFFFFFFF', w, False,
                     extra='<aspectratio>keep</aspectratio>'))
    # the name, up to two lines
    out.append('<control type="textbox"><left>14</left><top>104</top><width>%d</width><height>64</height>'
               '<font>abk_set_s</font><textcolor>%s</textcolor><align>center</align>'
               '<label>%s</label></control>'
               % (w - 28, p['FG100'] if focused else p['FG70'],
                  '[B]$INFO[ListItem.Label][/B]' if focused else '$INFO[ListItem.Label]'))
    body = '\n'.join(out)
    if focused:
        body = ('<control type="group"><animation effect="zoom" start="100" end="105" center="%d,%d" '
                'time="160" tween="cubic" easing="out" reversible="false">Focus</animation>\n%s\n</control>'
                % (w // 2, h // 2, body))
    return body


def card_layout(p, focused, list_id):
    w, h = CARD_W, CARD_H
    has = 'Control.HasFocus(%d)' % list_id
    out = []
    out.append(image(10, 10, w - 20, h - 20, TEX['card'], p['FG06'], w, False, border=24))
    if focused:
        out.append(image(10, 10, w - 20, h - 20, TEX['card'], p['FG12'], w, False, border=24))
        out.append(image(6, 6, w - 12, h - 12, OUTLINE, p['FG100'], w, False, border=22, visible=has))
    # the picture
    out.append(image((w - 156) // 2, 26, 156, 156, '$INFO[ListItem.Icon]', 'FFFFFFFF', w, False,
                     extra='<aspectratio>keep</aspectratio>'))
    # short name, up to two lines
    out.append('<control type="textbox"><left>22</left><top>188</top><width>%d</width><height>84</height>'
               '<font>abk_set_s</font><textcolor>%s</textcolor><align>center</align>'
               '<label>%s</label></control>'
               % (w - 44, p['FG100'] if focused else p['FG70'],
                  '[B]$INFO[ListItem.Label][/B]' if focused else '$INFO[ListItem.Label]'))
    # state: On (green) / Off (dim) pill, or the value as one short line
    on = 'String.IsEqual(ListItem.Property(switch),on)'
    off = 'String.IsEqual(ListItem.Property(switch),off)'
    pw, py, ph = 132, 272, 40
    px = (w - pw) // 2
    out.append(image(px, py, pw, ph, TEX['pill'], GREEN, w, False, border=20, visible=on))
    out.append(label(px, py, pw, ph, '[B]%s[/B]' % S_ON, 'abk_set_s', 'FF0B1119', 'center', w, False, visible=on))
    out.append(image(px, py, pw, ph, TEX['pill'], p['FG12'], w, False, border=20, visible=off))
    out.append(label(px, py, pw, ph, S_OFF, 'abk_set_s', p['FG70'], 'center', w, False, visible=off))
    val = 'String.IsEmpty(ListItem.Property(switch)) + !String.IsEmpty(ListItem.Label2)'
    out.append(label(22, py, w - 44, ph, '$INFO[ListItem.Label2]', 'abk_set_s',
                     p['FG100'] if focused else p['FG50'], 'center', w, False, visible=val, scroll=focused))
    body = '\n'.join(out)
    if focused:
        body = ('<control type="group"><animation effect="zoom" start="100" end="104" center="%d,%d" '
                'time="160" tween="cubic" easing="out" reversible="false">Focus</animation>\n%s\n</control>'
                % (w // 2, h // 2, body))
    return body


def side(p, rtl):
    cat_id, item_id = (9100, 9101) if rtl else (9000, 9001)
    vis = 'String.IsEqual(Window.Property(dir),rtl)' if rtl else '!String.IsEqual(Window.Property(dir),rtl)'
    c = ['<control type="group">',
         '<centerleft>50%%</centerleft><top>0</top><width>%d</width><height>%d</height>' % (W, H),
         '<visible>%s</visible>' % vis]
    # header: title, where you are, version
    c.append(label(16, 40, 1000, 60, '[B]$INFO[Window.Property(title)][/B]', 'abk_set_xl', p['FG100'], 'left', W, rtl))
    c.append(label(16, 96, 1100, 44, '$INFO[Window.Property(cat.title)]', 'abk_set_m', p['FG70'], 'left', W, rtl))
    c.append(label(W - 16 - 400, 48, 400, 50, '$INFO[Window.Property(version),v]', 'abk_set_s', p['FG50'], 'right', W, rtl))
    c.append(label(W - 16 - 400, 96, 400, 44,
                   '$INFO[Container(%d).CurrentItem]$INFO[Container(%d).NumItems, / ]' % (item_id, item_id),
                   'abk_set_s', p['FG50'], 'right', W, rtl, visible='Control.HasFocus(%d)' % item_id))
    # section tabs
    c.append('<control type="list" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height>'
             '<ondown>%d</ondown><onup>%d</onup><onleft>%d</onleft><onright>%d</onright>'
             '<scrolltime tween="cubic" easing="out">220</scrolltime><orientation>horizontal</orientation>'
             '<itemlayout width="%d" height="%d">%s</itemlayout>'
             '<focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (cat_id, TABS['y'], W, TABS['h'], item_id, cat_id, cat_id, cat_id,
                TAB_W, TABS['h'], tab_layout(p, False, cat_id),
                TAB_W, TABS['h'], tab_layout(p, True, cat_id)))
    # thin line between the tabs and the cards
    c.append(image(16, CARDS['y'] - 8, W - 32, 2, TEX['white'], p['FG12'], W, rtl))
    # entry cards
    c.append('<control type="panel" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height>'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
             '<scrolltime tween="cubic" easing="out">220</scrolltime><orientation>vertical</orientation>'
             '<itemlayout width="%d" height="%d">%s</itemlayout>'
             '<focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (item_id, CARDS['y'], W, CARDS['h'], cat_id, item_id, item_id, item_id,
                CARD_W, CARD_H, card_layout(p, False, item_id),
                CARD_W, CARD_H, card_layout(p, True, item_id)))
    # one dim line: what the focused card does
    for has, src in (('Control.HasFocus(%d)' % item_id, item_id), ('!Control.HasFocus(%d)' % item_id, cat_id)):
        c.append(label(16, FOOT_Y, W - 32, 44, '$INFO[Container(%d).ListItem.Property(desc)]' % src,
                       'abk_set_s', p['FG50'], 'center', W, rtl, visible=has, scroll=True))
    c.append('</control>')
    return '\n'.join(c)


def build(p, header):
    full = ('<control type="image"><left>0</left><top>%s</top><width>100%%</width><height>%s</height>'
            '<texture colordiffuse="%s">%s</texture></control>')
    solid = ('<control type="group"><visible>!%s</visible>\n' % GL
             + full % (0, '100%', p['BG'], TEX['white']) + '\n'
             + full % ('40%', '60%', p['BG'], TEX['grad_bottom']) + '\n</control>')
    glass = ('<control type="group"><visible>%s</visible>\n' % GL
             + full % (0, '100%', p['BG_GLASS'], TEX['white']) + '\n</control>')
    bg = [solid, glass, full % (0, '100%', '99000000', TEX['vignette'])]
    body = '\n'.join(bg) + '\n' + side(p, False) + '\n' + side(p, True)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!-- %s -->\n'
            '<window>\n'
            '<animation effect="fade" start="0" end="100" time="250">WindowOpen</animation>\n'
            '<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>\n'
            '<controls>\n%s\n</controls>\n</window>\n' % (header, body))


def outputs():
    hdr = ('AB Tools picture view (4.12.174). Generated by tools/gen_tiles_window.py - '
           'edit the generator, not this file.')
    return {OUT_GENERIC: build(PALETTES['generic'], hdr + ' Copy for every skin.'),
            OUT_AF3: build(PALETTES['af3'], hdr + ' Arctic Fuse 3 copy (theme colours).')}


def main():
    for path, xml in outputs().items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(xml)
        print('wrote', path)


if __name__ == '__main__':
    main()
