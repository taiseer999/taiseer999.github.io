# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""5.2.0: writes resources/af3_settings/abk_af3.xml - the AB Tools page on
Arctic Fuse 3, opened from Settings > Customisation.

AF3's own settings frame (Settings_Dialog / Settings_Main_Group: the header,
the sections column on the left, the box on the right) with PICTURE CARDS in
the box: four a row, the entry's icon, its name and its state (an On pill,
Off, or its value). "Start" holds a card per section. The description of
the focused card (or section) sits at the foot of the box (Part_InfoText).
Every include used here is checked against AF3 by tools/selftest.py.

    python3 tools/gen_af3_page.py
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resources', 'af3_settings', 'abk_af3.xml')
ADDON = 'special://home/addons/plugin.program.abukarimtools/'
PILL = ADDON + 'resources/lucent/media/lucent/pill48.png'
ON, OFF = 32449, 30857                 # "On" / "Off"

TW, TH = 335, 250                      # tile (item layout) - 4 a row in the 1340 px box
PAD = 10
BW, BH = TW - 2 * PAD, TH - 2 * PAD    # the card itself
ICON = 104

GLASS = 'String.IsEqual(Window.Property(glass),1)'
SECTION = 'String.IsEqual(ListItem.Property(kind),section)'
SW_ON = 'String.IsEqual(ListItem.Property(switch),on)'
SW_OFF = 'String.IsEqual(ListItem.Property(switch),off)'
VALUE = '!%s + String.IsEmpty(ListItem.Property(switch)) + !String.IsEmpty(ListItem.Property(SettingLabel2))' % SECTION


def card(focused):
    fg = '$VAR[ColorSelected]' if focused else 'main_fg_70'
    sub = '$VAR[ColorSelected]' if focused else 'main_fg_50'
    hf = 'Control.HasFocus(9001)'
    x = []
    a = x.append
    a('<control type="group">')
    a('<left>%d</left><top>%d</top><width>%d</width><height>%d</height>' % (PAD, PAD, BW, BH))
    if focused:
        a('<animation effect="zoom" start="100" end="104" center="%d,%d" time="160" tween="cubic" '
          'easing="out" reversible="false">Focus</animation>' % (BW // 2, BH // 2))
    # the card: the skin's focus style while the cards have focus; a little
    # brighter than the others while the sections column has it (AF3's fake focus)
    a('<control type="image"><texture border="40" colordiffuse="main_fg_06">common/menu.png</texture></control>')
    if focused:
        a('<control type="image"><visible>%s</visible><include content="Texture_FocusStyle" /></control>' % hf)
        a('<control type="image"><visible>!%s</visible>'
          '<texture border="40" colordiffuse="main_fg_12">common/menu.png</texture></control>' % hf)
    # the picture: the colour icon; the white glyph (glass look) takes the text colour
    a('<control type="image"><centerleft>50%%</centerleft><top>18</top><width>%d</width><height>%d</height>'
      '<aspectratio>keep</aspectratio><texture background="true">$INFO[ListItem.Icon]</texture>'
      '<visible>!%s</visible></control>' % (ICON, ICON, GLASS))
    if focused:
        a('<control type="image"><centerleft>50%%</centerleft><top>18</top><width>%d</width><height>%d</height>'
          '<aspectratio>keep</aspectratio><texture background="true">$INFO[ListItem.Icon]</texture>'
          '<colordiffuse>$VAR[ColorSelected]</colordiffuse><visible>%s + %s</visible></control>'
          % (ICON, ICON, GLASS, hf))
        a('<control type="image"><centerleft>50%%</centerleft><top>18</top><width>%d</width><height>%d</height>'
          '<aspectratio>keep</aspectratio><texture background="true" colordiffuse="main_fg_90">$INFO[ListItem.Icon]</texture>'
          '<visible>%s + !%s</visible></control>' % (ICON, ICON, GLASS, hf))
    else:
        a('<control type="image"><centerleft>50%%</centerleft><top>18</top><width>%d</width><height>%d</height>'
          '<aspectratio>keep</aspectratio><texture background="true" colordiffuse="main_fg_70">$INFO[ListItem.Icon]</texture>'
          '<visible>%s</visible></control>' % (ICON, ICON, GLASS))
    # the name
    a('<control type="label"><left>16</left><right>16</right><top>128</top><height>40</height>'
      '<font>%s</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>%s'
      '<label>$INFO[ListItem.Label]</label></control>'
      % ('font_main_bold' if focused else 'font_main', fg if focused else 'main_fg_90',
         '<scroll>true</scroll>' if focused else ''))
    # its state: On (a green pill), Off, its value - or, on a section card, what is inside
    top = 176
    a('<control type="image"><centerleft>50%%</centerleft><top>%d</top><width>130</width><height>38</height>'
      '<texture border="19" colordiffuse="FF2FD07A">%s</texture><visible>%s</visible></control>' % (top, PILL, SW_ON))
    a('<control type="label"><centerleft>50%%</centerleft><top>%d</top><width>130</width><height>38</height>'
      '<font>font_tiny_bold</font><textcolor>FF0B1119</textcolor><align>center</align><aligny>center</aligny>'
      '<label>$ADDON[plugin.program.abukarimtools %d]</label><visible>%s</visible></control>' % (top, ON, SW_ON))
    a('<control type="image"><centerleft>50%%</centerleft><top>%d</top><width>130</width><height>38</height>'
      '<texture border="19" colordiffuse="%s">%s</texture><visible>%s</visible></control>'
      % (top, 'main_fg_30' if not focused else '33000000', PILL, SW_OFF))
    a('<control type="label"><centerleft>50%%</centerleft><top>%d</top><width>130</width><height>38</height>'
      '<font>font_tiny</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>'
      '<label>$ADDON[plugin.program.abukarimtools %d]</label><visible>%s</visible></control>'
      % (top, sub if focused else 'main_fg_70', OFF, SW_OFF))
    a('<control type="label"><left>16</left><right>16</right><top>%d</top><height>38</height>'
      '<font>font_tiny</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>%s'
      '<label>$INFO[ListItem.Property(SettingLabel2)]</label><visible>%s</visible></control>'
      % (top, sub, '<scroll>true</scroll>' if focused else '', VALUE))
    a('<control type="label"><left>16</left><right>16</right><top>%d</top><height>38</height>'
      '<font>font_tiny</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>%s'
      '<label>$INFO[ListItem.Label2]</label><visible>%s</visible></control>'
      % (top, sub, '<scroll>true</scroll>' if focused else '', SECTION))
    a('</control>')
    return '\n'.join('                            ' + l for l in x)


def info(cond, label, pid):
    return '''                    <control type="group">
                        <visible>%s</visible>
                        <include content="Part_InfoText">
                            <param name="id">%d</param>
                            <param name="label">%s</param>
                            <param name="colordiffuse">main_fg_70</param>
                            <param name="centerbottom">55</param>
                            <param name="height">80</param>
                        </include>
                    </control>''' % (cond, pid, label)


def build():
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- AB Tools 5.2.0: the AB Tools page on Arctic Fuse 3 (Settings > Customisation > ABUKARIM TOOLS).
     Generated by tools/gen_af3_page.py - edit the generator, not this file.
     AF3's own settings frame: the sections on the left (list 9000), picture cards of the section on the
     right (panel 9001, four a row: icon, name, On / Off or the value), the description of the focused card
     at the foot. "Start" has a card per section. Lives in AF3's 1080i only (patcher);
     resources/lib/settings_engine.py fills the two lists. -->
<window>
    <defaultcontrol always="true">9000</defaultcontrol>
    <onload>ClearProperty(Background.ShowOverlay,Home)</onload>
    <include>Action_BlurImage_SimpleBackground_Onload</include>
    <menucontrol>9000</menucontrol>

    <controls>

        <include>Background</include>

        <include content="Settings_Dialog">
            <include content="Settings_Main_Group">
                <param name="label">$INFO[Window.Property(title)]</param>
                <include content="Settings_Left_Group">
                    <include content="Settings_Left_Content">
                        <control type="list" id="9000">
                            <orientation>vertical</orientation>
                            <onup>9000</onup>
                            <ondown>9000</ondown>
                            <onright>9001</onright>
                            <right>40</right>
                            <scrolltime tween="quadratic">200</scrolltime>
                            <itemlayout height="85" width="400">
                                <control type="label">
                                    <left>40</left>
                                    <right>20</right>
                                    <height>80</height>
                                    <aligny>center</aligny>
                                    <font>font_main</font>
                                    <textcolor>main_fg_70</textcolor>
                                    <label>$INFO[ListItem.Label]</label>
                                </control>
                            </itemlayout>
                            <focusedlayout height="85" width="400">
                                <control type="image">
                                    <width>400</width>
                                    <height>80</height>
                                    <include content="Texture_FocusStyle" />
                                    <visible>Control.HasFocus(9000)</visible>
                                </control>
                                <control type="image">
                                    <width>400</width>
                                    <height>80</height>
                                    <include content="Texture_FocusStyle">
                                        <param name="diffuse">diffuse/alpha_50.png</param>
                                    </include>
                                    <visible>!Control.HasFocus(9000)</visible>
                                </control>
                                <control type="label">
                                    <left>40</left>
                                    <right>20</right>
                                    <height>80</height>
                                    <aligny>center</aligny>
                                    <font>font_main</font>
                                    <textcolor>$VAR[ColorSelected]</textcolor>
                                    <scroll>true</scroll>
                                    <label>$INFO[ListItem.Label]</label>
                                </control>
                            </focusedlayout>
                        </control>
                    </include>
                </include>
                <include content="Settings_Right_Group">
                    <param name="header">$INFO[Window.Property(cat.title)]</param>

                    <control type="label">
                        <centertop>60</centertop>
                        <height>40</height>
                        <right>40</right>
                        <width>300</width>
                        <align>right</align>
                        <font>font_tiny</font>
                        <textcolor>main_fg_50</textcolor>
                        <label>$INFO[Container(9001).CurrentItem]$INFO[Container(9001).NumItems, / ]</label>
                        <visible>Control.HasFocus(9001)</visible>
                    </control>

                    <control type="panel" id="9001">
                        <top>140</top>
                        <left>20</left>
                        <right>20</right>
                        <bottom>120</bottom>
                        <orientation>vertical</orientation>
                        <onleft>9000</onleft>
                        <onup>9001</onup>
                        <ondown>9001</ondown>
                        <scrolltime tween="quadratic">200</scrolltime>
                        <itemlayout width="%(tw)d" height="%(th)d">
%(item)s
                        </itemlayout>
                        <focusedlayout width="%(tw)d" height="%(th)d">
%(focus)s
                        </focusedlayout>
                    </control>

%(info1)s
%(info2)s
                </include>
            </include>
        </include>

    </controls>

</window>
''' % {'tw': TW, 'th': TH, 'item': card(False), 'focus': card(True),
       'info1': info('Control.HasFocus(9001)', '$INFO[Container(9001).ListItem.Property(desc)]', 61),
       'info2': info('!Control.HasFocus(9001)', '$INFO[Container(9000).ListItem.Property(desc)]', 62)}


def outputs():
    return {OUT: build()}


if __name__ == '__main__':
    for p, t in outputs().items():
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t)
        print('wrote', os.path.relpath(p, ROOT))
