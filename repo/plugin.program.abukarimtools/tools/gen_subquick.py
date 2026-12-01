# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
# Generates resources/skins/Default/1080i/abk_subquick.xml (AB Tools 4.6.27)
import sys
out = sys.argv[1]
W, H = 576, 76          # 4.12.80: rows 84 -> 76 (a little tighter)
HS = 96                 # 4.12.80: colour rows taller, their circles 8 px lower
SH = '<shadowcolor>FF000000</shadowcolor>'
PILL = 'FFD2D2D2'       # 4.12.80: focused row = light pill, dark text (as AF3's OSD popups)
DARK = 'FF141414'

def swatch(i, focused):
    x = 22 + i * 48
    ring, gap, faint = (DARK, PILL, '40000000') if focused else ('FFFFFFFF', 'FF101418', '40FFFFFF')
    return f'''
                <control type="group">
                    <visible>!String.IsEmpty(ListItem.Property(c{i}))</visible>
                    <control type="image"><left>{x-5}</left><top>45</top><width>44</width><height>44</height><texture colordiffuse="{ring}">abk_sq_circle.png</texture><visible>String.IsEqual(ListItem.Property(sel),{i})</visible></control>
                    <control type="image"><left>{x-2}</left><top>48</top><width>38</width><height>38</height><texture colordiffuse="{gap}">abk_sq_circle.png</texture><visible>String.IsEqual(ListItem.Property(sel),{i})</visible></control>
                    <control type="image"><left>{x-1}</left><top>49</top><width>36</width><height>36</height><texture colordiffuse="{faint}">abk_sq_circle.png</texture><visible>!String.IsEqual(ListItem.Property(sel),{i})</visible></control>
                    <control type="image"><left>{x}</left><top>50</top><width>34</width><height>34</height><texture colordiffuse="$INFO[ListItem.Property(c{i})]">abk_sq_circle.png</texture></control>
                </control>'''


def rows(focused, h, swatches):
    """One layout. swatches: the colour-row layout (label on top, circles below)."""
    sh = '' if focused else SH
    fg, val, chev = (DARK, 'CC141414', 'B3141414') if focused else ('F2FFFFFF', 'B3FFFFFF', '66FFFFFF')
    bg = ''
    if focused:
        bg = f'''
                <control type="image"><left>0</left><top>2</top><width>{W}</width><height>{h-4}</height><texture border="36" colordiffuse="{PILL}">abk_sq_pill.png</texture><visible>Control.HasFocus(100)</visible></control>'''
    mid = (h - 26) // 2
    if swatches:
        body = f'''
                <control type="label"><left>22</left><top>6</top><width>294</width><height>34</height><font>font_mini</font><textcolor>{fg}</textcolor><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label]</label></control>
                <control type="label"><left>312</left><top>6</top><width>220</width><height>34</height><font>font_mini</font><textcolor>{val}</textcolor><align>right</align><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label2]</label></control>{''.join(swatch(i, focused) for i in range(10))}
                <control type="image"><left>542</left><top>{(h-22)//2}</top><width>22</width><height>22</height><texture colordiffuse="{chev}">abk_sq_chevron.png</texture><visible>!String.IsEmpty(ListItem.Property(opens)) | !String.IsEmpty(ListItem.Property(adjust))</visible></control>'''
    else:
        body = f'''
                <!-- back row: chevron left -->
                <control type="image"><left>22</left><top>{mid}</top><width>26</width><height>26</height><texture colordiffuse="{fg}" flipx="true">abk_sq_chevron.png</texture><visible>String.IsEqual(ListItem.Property(id),close)</visible></control>
                <control type="label"><left>66</left><top>0</top><width>470</width><height>{h}</height><font>font_main</font><textcolor>{fg}</textcolor><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label]</label><visible>String.IsEqual(ListItem.Property(id),close)</visible></control>
                <!-- plain row -->
                <control type="label"><left>22</left><top>0</top><width>284</width><height>{h}</height><font>font_main</font><textcolor>{fg}</textcolor><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label]</label><visible>!String.IsEqual(ListItem.Property(id),close)</visible></control>
                <!-- value -->
                <control type="label"><left>306</left><top>0</top><width>230</width><height>{h}</height><font>font_mini</font><textcolor>{val}</textcolor><align>right</align><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label2]</label><visible>String.IsEmpty(ListItem.Property(pct))</visible></control>
                <control type="label"><left>306</left><top>4</top><width>230</width><height>40</height><font>font_mini</font><textcolor>{val}</textcolor><align>right</align><aligny>center</aligny>{sh}<label>$INFO[ListItem.Label2]</label><visible>!String.IsEmpty(ListItem.Property(pct))</visible></control>
                <control type="progress"><left>366</left><top>{h-26}</top><width>170</width><height>6</height><texturebg border="4" colordiffuse="{'33000000' if focused else '26FFFFFF'}">abk_sq_bar.png</texturebg><lefttexture /><midtexture border="4" colordiffuse="{fg}">abk_sq_bar.png</midtexture><righttexture /><info>ListItem.PercentPlayed</info><visible>!String.IsEmpty(ListItem.Property(pct))</visible></control>
                <!-- colour dot beside the label (single colour rows) -->
                <control type="image"><left>266</left><top>{(h-28)//2}</top><width>28</width><height>28</height><texture colordiffuse="FF000000">abk_sq_circle.png</texture><visible>!String.IsEmpty(ListItem.Property(swatch))</visible></control>
                <control type="image"><left>269</left><top>{(h-22)//2}</top><width>22</width><height>22</height><texture colordiffuse="$INFO[ListItem.Property(swatch)]">abk_sq_circle.png</texture><visible>!String.IsEmpty(ListItem.Property(swatch))</visible></control>
                <!-- chevron -->
                <control type="image"><left>542</left><top>{(h-22)//2}</top><width>22</width><height>22</height><texture colordiffuse="{chev}">abk_sq_chevron.png</texture><visible>!String.IsEmpty(ListItem.Property(opens)) | !String.IsEmpty(ListItem.Property(adjust))</visible></control>'''
    return bg + body


def layout(focused):
    tag = 'focusedlayout' if focused else 'itemlayout'
    out = ''
    # colour rows (ListItem.Property(n) set) get their own, taller layout
    for cond, h, sw in (('!String.IsEmpty(ListItem.Property(n))', HS, True),
                        ('String.IsEmpty(ListItem.Property(n))', H, False)):
        out += f'''
        <{tag} height="{h}" width="{W}" condition="{cond}">
            <control type="group">
                <left>0</left><top>0</top><width>{W}</width><height>{h}</height>{rows(focused, h, sw)}
            </control>
        </{tag}>'''
    return out

xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- AB Tools 4.6.27: Subtitle look panel (AF3 OSD "Aa" button), the rows of
     Dex Hub's subtitle look (skin.dexhub / Dex Hub 5.10.451 subwindow.py):
     show, delay, auto sync, height, font, size, colour, position (4.12.57). sub_quick.py fills list 100 and changes a row
     with Left / Right. Generated by tools/gen_subquick.py: edit that. -->
<window type="dialog">
    <defaultcontrol always="true">100</defaultcontrol>
    <coordinates><left>0</left><top>0</top><width>1920</width><height>1080</height></coordinates>
    <controls>
        <!-- 4.12.64: the screen dims behind the panel, as behind AF3's OSD popups -->
        <control type="image">
            <left>0</left><top>0</top><width>1920</width><height>1080</height>
            <texture colordiffuse="99000000">white.png</texture>
            <animation type="WindowOpen" reversible="false"><effect type="fade" start="0" end="100" time="200"/></animation>
            <animation type="WindowClose" reversible="false"><effect type="fade" start="100" end="0" time="160"/></animation>
        </control>
        <control type="group">
            <left>1254</left><top>110</top><width>600</width><height>880</height>
            <animation type="WindowOpen" reversible="false"><effect type="fade" start="0" end="100" time="180"/><effect type="slide" start="240,0" end="0,0" tween="cubic" easing="out" time="220"/></animation>
            <animation type="WindowClose" reversible="false"><effect type="fade" start="100" end="0" time="160"/><effect type="slide" start="0,0" end="240,0" tween="cubic" easing="in" time="180"/></animation>
            <!-- 4.12.55: no panel background (as AF3's OSD popups) - 4.12.105: unless
                 "AF3: OSD Panel Background" is on: sub_quick.py sets the colour (sq.bg)
                 and sizes image 90 to the title + the rows -->
            <control type="image" id="90"><left>0</left><top>0</top><width>600</width><height>880</height><texture border="28" colordiffuse="$INFO[Window.Property(sq.bg)]">abk_sq_panelbg.png</texture><visible>!String.IsEmpty(Window.Property(sq.bg))</visible></control>
            <control type="label"><left>34</left><top>16</top><width>532</width><height>44</height><font>font_mini_bold</font><textcolor>8CFFFFFF</textcolor><aligny>center</aligny><shadowcolor>FF000000</shadowcolor><label>[UPPERCASE]$INFO[Window.Property(sq.title)][/UPPERCASE]</label></control>
            <control type="image"><left>24</left><top>68</top><width>552</width><height>1</height><texture colordiffuse="1AFFFFFF">white.png</texture></control>
            <control type="list" id="100">
                <left>12</left><top>80</top><width>{W}</width><height>780</height>
                <orientation>vertical</orientation>
                <scrolltime tween="cubic" easing="out">160</scrolltime>
                <onup>noop</onup><ondown>noop</ondown><onleft>noop</onleft><onright>noop</onright>
                {layout(False)}
                {layout(True)}
            </control>
        </control>
    </controls>
</window>
'''
open(out, 'w', encoding='utf-8').write(xml)
