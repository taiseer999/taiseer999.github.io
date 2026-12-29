# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
# Injected into plugin.video.youtube (resources/lib/youtube/tv/abk_tvtt.py) by AB Tools.
# AB Tools puts it back after every YouTube update; editing it here is pointless.
"""ABK TizenTube layout: the YouTube TV window laid out and run as TizenTube (YouTube's TV app) does it.

Loaded by abk_tvlook (itself loaded by abk_tvfix's hook) and applied at run time; nothing in YouTube's own files is
edited. On while "TizenTube layout" is on in AB Tools (youtube_tv_look.json, 'tt_layout'), and only while AB Tools'
template (resources/youtube_tv/abk_tizentube.xml in AB Tools) has every control id and property this YouTube
version's own template has: a version that needs something new opens with its own layout, and says so in the log.

  layout    no details panel: three rows from the top, YouTube's tile (title, then channel - views - age, on every
            row), a red progress bar, the preview playing inside the focused tile
  menu      the account on top, then Search, Home, Shorts, Subscriptions, You, History ... TizenTube, Settings;
            grey icons, the page shown in white, the open menu's entry a white pill
  channel   its banner, picture, name and subscribers, a Subscribe button, and its tabs as YouTube's tab strip
  search    YouTube's keyboard (Arabic / English letters, numbers), Space / Delete / Clear, and suggestions as you
            type (YouTube's own, your past searches until then); its keyboard key (5.2.52) makes Kodi's own keyboard
            Search's keyboard (remembered: 'tt_kodi_kb') and opens it
  settings  TizenTube's settings in the window (side menu > TizenTube): look, previews, player, SponsorBlock
  names     (5.2.54) shown as "Custom settings" / «الإعداد الخاص» (the side menu entry, the settings window) and
            "Custom layout" / «التخطيط الخاص» - the word TizenTube is no longer shown
  account   (5.2.54) the account's own picture (Appearance > Account picture: a picture file, copied into AB Tools'
            data) on the side menu's account entry, round
  Arabic    (5.2.52) right to left, as TizenTube in Arabic: the side menu on the right, the header, channel page and
            search mirrored, and the rows starting on the right - each row is handed to Kodi in reverse with the
            focused tile in the last slot (YouTube's window code still sees its own order through RTLList), Left
            and Right swapped on the rows. Off in TizenTube > Appearance ('tt_rtl').
  measures  (5.2.84) TizenTube Cobalt's own, measured on its home screen at 1920x1080: three tiles to a row, two larger
            ones to the focused row (5.2.85), unless the viewer chose a number (tt_measures), its text sizes (ROLES), the header going with the first
            row, a side menu of outline icons that pushes the page aside, Settings at its foot (list 110), and the
            settings as TizenTube's panel at the side"""
import json
import math
import os
import re
import xml.etree.ElementTree as ET
import threading
import time
import urllib.parse
import urllib.request

import xbmc
import xbmcgui
import xbmcvfs

VERSION = '6'
CONFIG = 'special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json'
AB = 'special://home/addons/plugin.program.abukarimtools/resources/youtube_tv/'
TEMPLATE = 'abk_tizentube.xml'
SETTINGS_TEMPLATE = 'abk_tizentube_settings.xml'
SETTINGS_XML = 'abk-tt-settings.xml'
MARK = '<!-- abk-tt -->'
ROWS3 = (200, 201, 202)
TABS, SUBSCRIBE = 210, 211
HEADER_SEARCH = 220
FOOT = 110  # the side menu's foot: the custom settings, Settings
KEYS, SUGGEST, KEYROW = 300, 301, 302
RAIL_ENTRY = 'abk_tt'

# Window and list item properties YouTube's own template uses that this layout leaves out on purpose:
# the details panel (plot, plot.scroll) and the rail's tint.
DROPPED = {'plot', 'plot.scroll', 'tint'}

# TizenTube Cobalt's measures at 1920x1080
STD_COLUMNS = 3       # tiles to a row ('columns' 0 in the settings: standard)
BIG_W = 720           # and a tile of the focused row, at standard
LEFT, RIGHT = 156, 1811  # the first tile's left edge and the last whole tile's right edge
TILE_GAP = 36
PAD = 20              # a tile's picture in its slot
ROW0_TITLE = 173      # under the header (its search box: 68-140)
TITLE_TO_ROW = 56
ROW_GAP = 48
CHANNEL_SHIFT = 202   # the rows' drop on a channel (no header there), under its banner, Subscribe and tabs
TOP_SHIFT = -112      # the rows' rise once the header is gone (the second row and on)
FRAME = 8             # the focus frame's reach outside the picture
LINE_H = 38           # a tile's channel, then its views - age
# tiles to a row -> (title's box, the channel's line under it, how far that rises under a one-line title,
#                    the title's font role, the lines' font role)
TEXT = {3: (112, 98, -46, 'name', 'line'), 4: (92, 86, -40, 'name4', 'line'), 5: (80, 74, -34, 'name5', 'line5'),
        6: (80, 74, -34, 'name5', 'line5')}
# This layout's font roles: (size, bold). AB Tools registers abk_yt_<role> in the skin (patcher._YT_FONTS, same sizes)
ROLES = {'name': (34, True), 'name4': (26, True), 'name5': (23, True), 'line': (24, False), 'line5': (19, False),
         'shelf': (27, True), 'head': (31, True)}
FALLBACKS = {'name': 'row_title', 'name4': 'tile_title', 'name5': 'tile_title', 'line': 'tile_meta',
             'line5': 'tile_meta', 'shelf': 'row_title', 'head': 'row_title'}
BADGES = (66, 80, 108, 166)  # a badge's width by its text (abk.bw 1-4)

# YouTube's app's side menu, top to bottom (YouTube's guide ids); anything else keeps its place after these
RAIL_ORDER = ('accounts', 'search', 'FEwhat_to_watch', 'FEtopics', 'shorts', 'FEsubscriptions',
              'subscribed_channels', 'local_subscriptions', 'all_subscriptions', 'FEmy_youtube', 'FElibrary',
              'FEhistory', 'favourites')
# then the topics, by their icon: the order of YouTube's 2026 side menu
TOPIC_ORDER = ('news', 'live', 'podcasts', 'music', 'gaming', 'sports', 'movies')

KB_COLUMNS = 6  # keys to a row (abk_tizentube.xml panel 300: 6 x 107)
KB_AR = list('ابتثجحخدذرزسشصضطظعغفقكلمنهويءةىأإآؤئ')
KB_EN = list('abcdefghijklmnopqrstuvwxyz') + ["'", '-']
KB_NUM = list('1234567890') + list('.,?!&-\'"():/@#+')
SUGGEST_URL = ('https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&ie=utf-8&oe=utf-8'
               '&hl=%s&q=%s')
SUGGEST_WAIT = 0.35  # seconds after the last key before suggestions are asked for
SUGGEST_TIMEOUT = 4
SUGGEST_MAX = 12

_state = {'applied': False, 'active': False, 'reason': ''}
_TEXT = {
    'tt': ('Custom settings', 'الإعداد الخاص'),
    'search_hint': ('Search YouTube', 'ابحث في يوتيوب'),
    'space': ('Space', 'مسافة'),
    'tt_kodi_kb': ("Kodi's keyboard for Search", 'لوحة مفاتيح Kodi للبحث'),
    'tt_rtl': ('Right to left in Arabic', 'من اليمين إلى اليسار بالعربية'),
    'kodi_kb_on': ("Search opens Kodi's keyboard - its key here switches back", 'يفتح البحث لوحة مفاتيح Kodi، ومفتاحها هنا يعيد اللوحة الخاصة'),
    'kodi_kb_off': ("Search uses its own keyboard", 'يستخدم البحث لوحة المفاتيح الخاصة'),
    'clear_history': ('Clear search history', 'مسح سجلّ البحث'),
    'subscribe': ('Subscribe', 'اشتراك'),
    'subscribed': ('Subscribed', 'مشترك'),
    'sec_look': ('Appearance', 'المظهر'),
    'sec_previews': ('Previews', 'المعاينات'),
    'sec_player': ('Player', 'المشغّل'),
    'sec_sb': ('SponsorBlock', 'SponsorBlock'),
    'sec_more': ('AB Tools', 'AB Tools'),
    'hint': ('Changes to the look show when you close this', 'تظهر تغييرات المظهر عند الإغلاق'),
    'tt_layout': ('Custom layout', 'التخطيط الخاص'),
    'tt_avatar': ('Account picture', 'صورة الحساب'),
    'avatar_none': ('None', 'لا توجد'),
    'avatar_pick': ('Choose a picture…', 'اختيار صورة…'),
    'avatar_remove': ('Remove the picture', 'إزالة الصورة'),
    'avatar_bad': ("Couldn't use that picture", 'تعذّر استخدام تلك الصورة'),
    'bg': ('Page colour', 'لون الصفحة'),
    'rail': ('Side menu colour', 'لون القائمة الجانبية'),
    'columns': ('Tiles per row', 'عدد البطاقات في الصف'),
    'zoom': ('Focused tile grows', 'تكبير البطاقة المحدَّدة'),
    'clock': ('Clock', 'الساعة'),
    'clock_secs': ('Clock seconds', 'ثواني الساعة'),
    'dim': ('Screen dimming', 'تعتيم الشاشة'),
    'dim_level': ('Dimming strength', 'شدّة التعتيم'),
    'dearrow': ('DeArrow', 'DeArrow'),
    'previews': ('Video previews', 'معاينات الفيديو'),
    'delay': ('Preview starts after', 'تبدأ المعاينة بعد'),
    'length': ('Preview length', 'مدّة المعاينة'),
    'sound': ('Preview sound', 'صوت المعاينة'),
    'fullscreen': ('Full preview goes full screen', 'المعاينة الكاملة تنتقل إلى ملء الشاشة'),
    'autoplay': ('Autoplay', 'التشغيل التلقائي'),
    'tt_speed': ('Playback speed', 'سرعة التشغيل'),
    'tt_back': ('Back button closes the video', 'زر الرجوع يغلق الفيديو'),
    'back_once': ('One press', 'ضغطة واحدة'),
    'back_twice': ('Two presses', 'ضغطتان'),
    'tt_hide': ('Player bar hides after', 'يختفي شريط المشغّل بعد'),
    'tt_toasts': ('Skip notices', 'إشعارات التخطّي'),
    'audio_ar': ('Arabic audio first', 'الصوت العربي أولاً'),
    'subs_ar': ('Automatic subtitles', 'الترجمة التلقائية'),
    'more': ('All of these settings in AB Tools', 'كل هذه الإعدادات في AB Tools'),
    'youtube_settings': ("YouTube add-on's settings", 'إعدادات إضافة يوتيوب'),
    'default': ("YouTube's", 'افتراضي يوتيوب'),
    'standard': ('Standard', 'قياسي'),
    'off': ('Off', 'إيقاف'),
    'never': ('Never', 'أبداً'),
    'whole': ('Whole video', 'الفيديو كاملاً'),
    'secs': ('s', 'ث'),
    'mins': ('min', 'د'),
    'kodi_fmt': ("Kodi's", 'تنسيق Kodi'),
    'h24': ('24-hour', '24 ساعة'),
    'h12': ('12-hour', '12 ساعة'),
    'titles': ('Titles', 'العناوين'),
    'titles_thumbs': ('Titles and pictures', 'العناوين والصور'),
    'sb_off': ('Off', 'إيقاف'),
    'sb_ask': ('Ask', 'اسأل'),
    'sb_auto': ('Skip', 'تخطٍّ'),
    'sponsor': ('Sponsor', 'الراعي'),
    'selfpromo': ('Self promotion', 'الترويج الذاتي'),
    'interaction': ('Interaction reminder', 'تذكير التفاعل'),
    'intro': ('Intro', 'المقدّمة'),
    'outro': ('Outro / end cards', 'الخاتمة وبطاقات النهاية'),
    'preview': ('Preview / recap', 'المعاينة والملخّص'),
    'hook': ('Hook / greetings', 'الافتتاحية والتحية'),
    'filler': ('Filler', 'الحشو'),
    'music_offtopic': ('Non-music section', 'المقاطع غير الموسيقية'),
    'poi_highlight': ('Highlight', 'أبرز لقطة'),
}
COLOURS = (('', 'default'), ('#0F0F0F', None), ('#000000', None), ('#181818', None), ('#0B1A2A', None),
           ('#1A0F24', None), ('#0E1F17', None))


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[plugin.video.youtube] ABK TizenTube layout: %s' % msg, level)


def _arabic():
    try:
        return (xbmc.getLanguage(xbmc.ISO_639_1) or '').lower()[:2] == 'ar'
    except Exception:
        return False


def _t(key):
    pair = _TEXT.get(key, (key, key))
    return pair[1] if _arabic() else pair[0]


def _path(name):
    return os.path.join(xbmcvfs.translatePath(AB), name)


def _media(name):
    return os.path.join(xbmcvfs.translatePath(AB), 'media', name)


# ---- settings ---------------------------------------------------------------------------------------

def read_config():
    try:
        with open(xbmcvfs.translatePath(CONFIG), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_config(changes):
    data = read_config()
    data.update(changes)
    path = xbmcvfs.translatePath(CONFIG)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = '%s.%d.tmp' % (path, threading.get_ident())
    with open(temp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=1)
    os.replace(temp, path)


def enabled():
    return bool(read_config().get('tt_layout', True))


# ---- the template -----------------------------------------------------------------------------------

_CONTROL_ID = re.compile(r'<control type="\w+" id="(\d+)"')
_WIN_PROP = re.compile(r'Window\.Property\(([\w.]+)\)')
_ITEM_PROP = re.compile(r'ListItem\.Property\(([\w.]+)\)')


def needs(template):
    """What a window template relies on: its control ids, window properties and list item properties."""
    return (set(_CONTROL_ID.findall(template)), set(_WIN_PROP.findall(template)) - DROPPED,
            set(_ITEM_PROP.findall(template)) - DROPPED)


def missing(youtube_template, ours):
    """What YouTube's template has that ours lacks ('' when nothing): a newer YouTube may need it."""
    theirs, have = needs(youtube_template), needs(ours)
    gaps = []
    for label, want, got in zip(('controls', 'window properties', 'item properties'), theirs, have):
        lack = sorted(want - got)
        if lack:
            gaps.append('%s %s' % (label, ', '.join(lack)))
    return '; '.join(gaps)


def is_main_template(template):
    return (isinstance(template, str) and MARK not in template and 'id="200"' in template
            and 'id="201"' in template and 'id="100"' in template)


def columns_of(cfg=None):
    """Tiles to a row: the viewer's choice, else TizenTube's three."""
    chosen = (read_config() if cfg is None else cfg).get('columns')
    return chosen if chosen in TEXT else STD_COLUMNS


def tt_fonts(skin, fonts, columns):
    """The window's fonts with this layout's own roles: abk_yt_<role> where the skin has it (AB Tools registers them),
    else the skin's closest, else the font of the YouTube role next to it."""
    fonts = dict(fonts or {})
    found = {}
    try:
        path, height = skin._skin_font_xml()
        listed = skin.read_fonts(path, skin._fontset(), height)
        names = {font[0] for font in listed}
        found = skin.pick_fonts(listed, ROLES)
        found.update({role: 'abk_yt_' + role for role in ROLES if 'abk_yt_' + role in names})
    except Exception as exc:
        _log('fonts: %s' % exc, xbmc.LOGWARNING)
    for role in ROLES:
        fonts[role] = found.get(role) or fonts.get(FALLBACKS[role]) or 'font13'
    fonts['name'], fonts['line'] = fonts[TEXT[columns][3]], fonts[TEXT[columns][4]]
    return fonts


def tile_measures(w, columns, zoom):
    """A slot with a picture `w` wide and its text. The focused tile grows from its outer edge (the side menu's side)
    into the page, so the menu never covers it."""
    g = {}
    title_h, to_channel, rise = TEXT[columns][:3]
    h = int(round(w * 9 / 16.0))
    top = 2 * FRAME
    centre = top + h / 2.0
    title = top + h + 26
    title_focused = max(title, int(centre + (h / 2.0 + FRAME) * zoom / 100.0 + 8.5))
    icon = int(h * 0.36)
    g.update({
        'w': w, 'h': h, 'pad': PAD, 'top': top, 'slot_w': w + TILE_GAP,
        'title': title, 'title_focused': title_focused,
        'zoom_x': PAD - FRAME, 'zoom_y': int(centre),
        'frame_left': PAD - FRAME, 'frame_top': top - FRAME, 'frame_w': w + 2 * FRAME, 'frame_h': h + 2 * FRAME,
        'round_left': PAD + (w - h) // 2, 'rframe_left': PAD + (w - h) // 2 - FRAME,
        'icon': icon, 'icon_left': PAD + (w - icon) // 2, 'icon_top': top + (h - icon) // 2,
        'text_left': PAD + 24, 'text_w': w - 48,
        'cpic_left': PAD + 20, 'cpic_top': top + 20,
        'ctext_left': PAD + 92, 'ctext_top': top + 16, 'ctext_w': w - 112, 'ctext_h': h - 29,
        'cfade_top': top + h - 83,
        'prog_left': PAD, 'prog_top': top + h - 6, 'prog_w': w,
        'badge_left': PAD + w - 130, 'badge_top': top + h - 47,
        'title_h': title_h, 'one_line': rise,
    })
    for n, width in enumerate(BADGES, 1):
        g['badge%d_left' % n] = PAD + w - width - 10
    # under the picture: the title on two lines, the channel, then views - age
    g['ch'], g['ch_focused'] = title + to_channel, title_focused + to_channel
    g['meta2'], g['meta2_focused'] = g['ch'] + LINE_H, g['ch_focused'] + LINE_H
    g['meta'], g['meta_focused'] = g['ch'], g['ch_focused']
    g['slot_h'] = g['meta2_focused'] + 36
    return g


def tt_measures(g, columns=STD_COLUMNS, big=False, zoom=100):
    """TizenTube's measures for rows of `columns` tiles, over YouTube's own (whatever else a version has stays):
    the rows from the top and the preview inside the focused tile. The focused row's have names of their own (b_...):
    with `big` its tiles are TizenTube's larger ones."""
    g = dict(g)
    w = int(round(float(RIGHT + TILE_GAP - LEFT) / columns)) - TILE_GAP
    g.update(tile_measures(w, columns, 100))
    first = tile_measures(BIG_W if big else w, columns, zoom)
    g.update({'b_' + name: value for name, value in first.items()})
    g['list_left'] = LEFT - PAD
    g['list_w'] = SCREEN_W - g['list_left']
    g['row0_title'] = ROW0_TITLE
    g['row0_list'] = ROW0_TITLE + TITLE_TO_ROW
    for row in (1, 2):
        g['row%d_title' % row] = g['row%d_list' % (row - 1)] + (first if row == 1 else g)['slot_h'] + ROW_GAP
        g['row%d_list' % row] = g['row%d_title' % row] + TITLE_TO_ROW
    g['ch_shift'], g['top_shift'] = CHANNEL_SHIFT, TOP_SHIFT
    g['pv_left'] = g['list_left'] + PAD
    g['pv_top'] = g['row0_list'] + first['top']
    g['pv_w'], g['pv_h'] = first['w'], first['h']
    g['pv_cx'] = g['list_left'] + first['zoom_x']
    g['pv_cy'] = g['row0_list'] + first['zoom_y']
    return g


SCREEN_W = 1920
RAIL_W = 466      # the open side menu
RAIL_PUSH = 336   # how far it moves the page (closed, it is 130 wide)
_OPEN = 'Control.HasFocus(100) | Control.HasFocus(%d)' % FOOT


def fill_in(template):
    """The template's own marks: the side menu open / shut, the page's move aside, AB Tools' pictures."""
    push = ('<animation effect="slide" end="%d,0" time="180" tween="cubic" easing="out" condition="%s">Conditional'
            '</animation>' % (RAIL_PUSH, _OPEN))
    # the focused row (list 200) is drawn with measures of its own (b_...), its snippets too
    def own(text):
        return re.sub(r'@g:(\w+)@', r'@g:b_\1@', text).replace('Property(abk.one)', 'Property(abk.one.big)')

    copies = ''.join('<include name="%s_big">%s</include>\n' % (name, own(body)) for name, body in
                     re.findall(r'<include name="(tile\w*)">(.*?)</include>', template, flags=re.S))
    start = template.index('<control type="fixedlist" id="200">')
    end = template.index('</focusedlayout>', start)
    inside = template.index('<itemlayout', start)
    row = re.sub(r'@include:(\w+)@', r'@include:\1_big@', own(template[inside:end]))
    head = template[start:inside].replace('@g:slot_h@', '@g:b_slot_h@')
    template = template[:start] + head + row + template[end:]
    template = template.replace('</window>', copies + '</window>')
    return (template.replace('@push@', push).replace('@open@', '[%s]' % _OPEN).replace('@shut@', '![%s]' % _OPEN))


# ---- right to left -----------------------------------------------------------------------------------

# the rows end here, the slot of the focused tile: its picture ends 156 from the right, as it starts left to right
RTL_EDGE = SCREEN_W - LEFT + TILE_GAP - PAD
ROW_IDS = ('200', '201', '202')
MIRROR_INSIDE = ('100', '110', '301', '10', '20')  # lists whose items are mirrored too (the side menu and its foot,
# the suggestions, the settings panel's)
_ALIGN = {None: 'right', 'left': 'right', 'right': 'left'}


def rtl_wanted():
    return _arabic() and bool(read_config().get('tt_rtl', True))


def rtl_measures(g):
    """The rows from the right: the focused tile in the last slot, ending beside the side menu, the slots before
    it running off the left edge (a part of the next tile shows, as in YouTube's app). Badges at the left, and the
    focused tile grows leftwards."""
    g = dict(g)
    for own in ('', 'b_'):
        slot_w = int(g[own + 'slot_w'])
        slots = max(1, int(math.ceil(float(RTL_EDGE) / slot_w)))
        g[own + 'rtl_list_left'] = RTL_EDGE - slots * slot_w
        g[own + 'rtl_list_w'] = slots * slot_w
        g[own + 'rtl_focus'] = slots - 1
        g[own + 'zoom_x'] = PAD + int(g[own + 'w']) + FRAME
        for n in range(1, len(BADGES) + 1):
            g['%sbadge%d_left' % (own, n)] = PAD + 10
    g['rtl_title_w'] = SCREEN_W - LEFT - 40
    g['rtl_pv_left'] = RTL_EDGE - int(g['b_slot_w']) + PAD
    g['rtl_pv_cx'] = RTL_EDGE - int(g['b_slot_w']) + int(g['b_zoom_x'])
    return g


def _num(el, tag):
    node = el.find(tag)
    if node is None or node.text is None:
        return None
    try:
        return int(node.text.strip())
    except ValueError:
        return None


def _set(el, tag, value):
    node = el.find(tag)
    if node is None:
        node = ET.SubElement(el, tag)
    node.text = str(value)


def _swap_nav(el):
    left, right = el.find('onleft'), el.find('onright')
    if left is not None and right is not None:
        left.text, right.text = right.text, left.text


def _flip_slides(el):
    for anim in el.findall('animation'):
        if anim.get('effect') != 'slide':
            continue
        for key in ('start', 'end'):
            value = anim.get(key)
            if value and ',' in value:
                x, _sep, y = value.partition(',')
                if x.strip().lstrip('-').isdigit() and x.strip() != '0':
                    anim.set(key, '%d,%s' % (-int(x), y))


def _mirror_control(el, width):
    """A control mirrored in a box `width` wide: its left edge, text alignment, Left / Right and slides."""
    left, w = _num(el, 'left'), _num(el, 'width')
    if left is not None and w is not None:
        _set(el, 'left', width - left - w)
    elif left is None and w is not None and w < width and el.get('type') not in ('group',):
        _set(el, 'left', width - w)  # placed at 0 by default: now at the right
    if el.get('type') in ('label', 'button', 'textbox', 'edit'):
        align = el.find('align')
        current = align.text.strip() if align is not None and align.text else None
        if current != 'center':
            _set(el, 'align', _ALIGN.get(current, 'right'))
    _swap_nav(el)
    _flip_slides(el)


def _mirror_layout(layout, width):
    for el in layout.iter('control'):
        _mirror_control(el, width)


def _walk(parent, width):
    for el in list(parent):
        if el.tag != 'control':
            continue
        kind, cid = el.get('type'), el.get('id')
        if cid in ROW_IDS:
            own = 'b_' if cid == ROW_IDS[0] else ''
            _set(el, 'left', '@g:%srtl_list_left@' % own)
            _set(el, 'width', '@g:%srtl_list_w@' % own)
            _set(el, 'focusposition', '@g:%srtl_focus@' % own)
            _swap_nav(el)
            continue
        if kind == 'videowindow' and (el.findtext('left') or '').strip() == '@g:pv_left@':
            _set(el, 'left', '@g:rtl_pv_left@')
            for anim in el.findall('animation'):
                anim.set('center', (anim.get('center') or '').replace('@g:pv_cx@', '@g:rtl_pv_cx@'))
            continue
        label = el.findtext('label') or ''
        if kind == 'label' and re.search(r'Window\.Property\(row\d\.title\)', label):
            _set(el, 'left', 40)
            _set(el, 'width', '@g:rtl_title_w@')
            _set(el, 'align', 'right')
            continue
        _mirror_control(el, width)
        if kind == 'group':
            _walk(el, width)
        elif kind in ('list', 'panel', 'fixedlist', 'wraplist') and cid in MIRROR_INSIDE:
            for tag in ('itemlayout', 'focusedlayout'):
                for layout in el.findall(tag):
                    _mirror_layout(layout, int(layout.get('width') or width))


def rtl_transform(template):
    """AB Tools' TizenTube template mirrored for Arabic (comments kept: abk_tvlook looks for the abk-tt mark)."""
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(template.split('?>', 1)[1] if template.lstrip().startswith('<?xml') else template, parser)
    controls = root.find('controls')
    if controls is None:
        raise ValueError('no controls')
    _walk(controls, SCREEN_W)
    # the side menu's "now playing" bars (an include, pasted in later) where its icons now are
    for include in root.findall('include'):
        if include.get('name') == 'rail_wave':
            for group in include.findall('control'):
                left = _num(group, 'left')
                if left is not None:
                    _set(group, 'left', RAIL_W - left - 48)
    # the mark sits before the root element, which the parser leaves out: abk_tvlook needs it
    return '<?xml version="1.0" encoding="UTF-8"?>\n%s\n%s' % (MARK, ET.tostring(root, encoding='unicode'))


_CLOCK = re.compile(r'(<control type="label"><left>)1380(</left><top>)22(</top><width>500</width><height>60</height>'
                    r'<align>)right(</align>)')


def place_clock(xml, right_to_left):
    """What abk_tvlook adds at the top right (its clock) goes where the logo was: in line with the search box and the
    tiles' far edge, at the left when the page reads from the right."""
    left, align = (SCREEN_W - RIGHT, 'left') if right_to_left else (RIGHT - 500, 'right')
    return _CLOCK.sub(r'\g<1>%d\g<2>74\g<3>%s\g<4>' % (left, align), xml)


class RTLList(object):
    """A row list handed to Kodi in reverse, as YouTube's window code's own list: positions, items and selection
    in YouTube's order. Kodi shows the last item first, so the row reads from the right."""

    def __init__(self, control):
        self._control = control
        self._items = []

    def __getattr__(self, name):
        return getattr(self._control, name)

    def _flip(self, position):
        return len(self._items) - 1 - position

    def reset(self):
        self._items = []
        self._control.reset()

    def addItems(self, items):  # noqa: N802 (Kodi API)
        keep = self.getSelectedPosition()
        self._items.extend(items)
        self._control.reset()
        self._control.addItems(list(reversed(self._items)))
        if keep >= 0:
            self.selectItem(keep)

    def addItem(self, item):  # noqa: N802
        self.addItems([item])

    def size(self):
        return len(self._items)

    def getSelectedPosition(self):  # noqa: N802
        if not self._items:
            return -1
        return self._flip(self._control.getSelectedPosition())

    def selectItem(self, position):  # noqa: N802
        if self._items:
            self._control.selectItem(self._flip(max(0, min(position, len(self._items) - 1))))

    def getSelectedItem(self):  # noqa: N802
        return self._control.getSelectedItem()

    def getListItem(self, position):  # noqa: N802
        return self._items[position]


def _patch_skin(skin, window_mod):
    render = skin.render
    rows2 = tuple(getattr(window_mod, 'ROWS', (200, 201)))
    columns_setting = skin.columns_setting

    def columns():
        if enabled() and not _state['reason']:
            return columns_of()
        return columns_setting()

    skin.columns_setting = columns

    def rendered(template, *args, **kwargs):
        _state['active'] = False
        if is_main_template(template) and enabled():
            try:
                with open(_path(TEMPLATE), encoding='utf-8') as handle:
                    ours = fill_in(handle.read())
                gap = missing(template, ours)
                if gap:
                    _state['reason'] = gap
                    _log('this YouTube version needs %s - its own layout is used' % gap, xbmc.LOGWARNING)
                else:
                    args = list(args)
                    cfg = read_config()
                    count = columns_of(cfg)
                    zoom = cfg.get('zoom') if cfg.get('zoom') in (100, 105, 110, 115) else SETTING_DEFAULTS['zoom']
                    big = cfg.get('columns') not in TEXT
                    if len(args) >= 4:
                        args[3] = tt_measures(args[3] or skin.geometry(), count, big, zoom)
                    else:
                        kwargs['measures'] = tt_measures(kwargs.get('measures') or skin.geometry(), count, big,
                                                         zoom)
                    args[0] = tt_fonts(skin, args[0], count)
                    _state['name_px'] = ROLES[TEXT[count][3]][0]
                    laid = args[3] if len(args) >= 4 else kwargs['measures']
                    _state['tile_w'], _state['big_w'] = laid['w'], laid['b_w']
                    if cfg.get('clock'):  # abk_tvlook's clock takes that corner
                        ours = re.sub(r'<!--abk-logo-->.*?<!--/abk-logo-->', '', ours, flags=re.S)
                    ours = re.sub(r'end="105" center="@g:(pv_cx|b_zoom_x)@', r'end="%d" center="@g:\1@' % zoom, ours)
                    _state['rtl'] = False
                    if rtl_wanted():
                        try:
                            ours = rtl_transform(ours)
                            if len(args) >= 4:
                                args[3] = rtl_measures(args[3])
                            else:
                                kwargs['measures'] = rtl_measures(kwargs['measures'])
                            _state['rtl'] = True
                        except Exception as exc:
                            _log('right to left: %s - left to right' % exc, xbmc.LOGWARNING)
                    template = ours.replace('@abk@', _media('').rstrip('/\\').replace('\\', '/'))
                    _state['active'] = True
            except Exception as exc:
                _log('template: %s - YouTube\'s own layout is used' % exc, xbmc.LOGWARNING)
        window_mod.ROWS = ROWS3 if _state['active'] else rows2
        if 'model' in _NS:  # a grid (search results, uploads) as wide as a row; YouTube's own layout: its own
            _NS['model'].GRID_COLUMNS = count if _state['active'] else _NS['grid']
        _log('laid out: %s' % ((('TizenTube, right to left' if _state.get('rtl') else 'TizenTube')
                                 if _state['active'] else "YouTube's own")))
        xml = render(template, *args, **kwargs)
        if _state['active'] and isinstance(xml, str):
            xml = place_clock(xml, bool(_state.get('rtl')))
        return xml

    skin.render = rendered


def active():
    return _state['active']


def rtl():
    return _state['active'] and bool(_state.get('rtl'))


# ---- the window -------------------------------------------------------------------------------------

def _patch_window(window_mod, skin, items):
    cls = window_mod.TVWindow
    for name in ('_load_rail', '_fill_rail', '_open_entry', '_show_rows', '_move', '_push', '_back', '_search',
                 '_run_action', '_open_browse', '_load_page', '_subscription_choice', 'onAction', 'onClick'):
        if not hasattr(cls, name):
            raise AttributeError('TVWindow.%s missing' % name)
    base = {name: getattr(cls, name) for name in ('_load_rail', '_fill_rail', '_open_entry', '_show_rows', '_move', '_push',
                                                    '_back', '_load_page', 'onAction', 'onClick', '_init', '_tile')}
    rail_ids = window_mod.RAIL
    action_back = getattr(window_mod, 'ACTION_BACK', (9, 10, 92))

    def st(self):
        """This window's TizenTube state (a window laid out again takes it over)."""
        found = self.__dict__.get('_abk_tt')
        if found is None:
            found = self.__dict__['_abk_tt'] = {'tabs': {}, 'q': '', 'kb': 'ar' if _arabic() else 'en',
                                               'kb_letters': 'ar' if _arabic() else 'en', 'timer': None,
                                               'skip_tabs': False, 'subscribed': None, 'channel': ''}
        return found

    # -- the side menu
    def _load_rail(self):
        base['_load_rail'](self)

    def _fill_rail(self):
        s = st(self)
        if not active():
            if s.get('foot') and not any(e.get('id') == 'settings' for e in self.entries):
                self.entries = list(self.entries) + [e for e in s['foot'] if e.get('id') != RAIL_ENTRY]
            s['foot'] = []
            return base['_fill_rail'](self)
        try:
            _arrange(self, s)
        except Exception as exc:
            _log('side menu: %s' % exc, xbmc.LOGWARNING)
        base['_fill_rail'](self)
        rail = self.getControl(rail_ids)
        picture = avatar_path()
        for index, entry_id in enumerate(self.rail_ids):
            try:
                li = rail.getListItem(index)
                if entry_id == 'accounts' and picture:
                    li.setArt({'icon': picture, 'thumb': picture})
                    li.setProperty('round', '1')
                elif li.getProperty('round') != '1':
                    _outline(li, entry_id)
                if entry_id in s.get('seps', ()):
                    li.setProperty('sep', '1')
            except (RuntimeError, AttributeError):
                pass
        try:
            foot = self.getControl(FOOT)
            keep = foot.getSelectedPosition() if foot.size() else 0
            foot.reset()
            for entry in s['foot']:
                li = items.rail_item(entry)
                _outline(li)
                foot.addItem(li)
            foot.selectItem(max(0, min(keep, len(s['foot']) - 1)))
        except (RuntimeError, AttributeError) as exc:
            _log("side menu's foot: %s" % exc, xbmc.LOGWARNING)

    def _open_entry(self, entry):
        if entry.get('id') == RAIL_ENTRY:
            open_settings(self, skin)
            return
        base['_open_entry'](self, entry)
        if active() and entry.get('id') == 'search' and self.getFocusId() not in (rail_ids, FOOT):
            self.setFocusId(KEYS)
            if kodi_keyboard():
                _kodi_input(self)

    # -- what the page shows
    def _show_rows(self):
        if not active():
            return base['_show_rows'](self)
        s = st(self)
        screen = self.screen
        searching = bool(screen is not None and self.current_entry == 'search' and len(self.stack) == 1)
        header = getattr(screen, 'header', None) if screen is not None else None
        desc = getattr(screen, 'desc', None) or {}
        channel = bool(header and header.get('kind') == 'channel' and (desc.get('id') or '').startswith('UC'))
        rows = getattr(screen, 'rows', None) or []
        s['skip_tabs'] = bool(channel and len(rows) > 1 and rows[0].items and not rows[0].avatars
                              and all(i.get('kind') == 'tab' for i in rows[0].items))
        if s['skip_tabs'] and self.top == 0:
            self.top = 1  # the channel's tabs are in its header
        base['_show_rows'](self)
        self.setProperty('abk.q.hint', _t('search_hint'))
        self.setProperty('abk.sub', '1' if len(self.stack) > 1 else '')
        self.setProperty('abk.top', '1' if self.top > (1 if s['skip_tabs'] else 0) and not searching else '')
        self.setProperty('abk.search', '1' if searching else '')
        if searching:
            _show_search(self)
        if channel:
            _show_channel(self, screen, header, desc)
        else:
            self.setProperty('abk.channel', '')
            s['channel'] = ''

    def _move(self, step):
        if active() and self.getFocusId() == ROWS3[0]:
            s = st(self)
            index = self.top + step
            if self.getProperty('abk.channel') and index < (1 if s['skip_tabs'] else 0):
                if s['skip_tabs'] or self.getControl(TABS).size():
                    self.setFocusId(TABS)
                else:
                    self.setFocusId(SUBSCRIBE)
                return
            if index < 0 and not self.getProperty('abk.channel'):
                self.setFocusId(HEADER_SEARCH)  # the header's search box, above the first row
                return
        base['_move'](self, step)

    def _push(self, screen, replace=False, entry=None):
        base['_push'](self, screen, replace, entry)
        if active() and self.getProperty('abk.search'):
            self.setFocusId(KEYS)

    def _back(self, focus):
        base['_back'](self, rail_ids if focus == FOOT else focus)
        if active() and self.getProperty('abk.search') and self.getFocusId() != rail_ids:
            self.setFocusId(SUGGEST)

    def _load_page(self, desc):
        page = base['_load_page'](self, desc)
        try:
            if desc.get('ep') == 'browse' and not desc.get('ctoken') and page.get('tabs'):
                st(self)['tabs'][(desc.get('id'), desc.get('params'))] = list(page['tabs'])
        except Exception:
            pass
        return page

    def _init(self):
        st(self)
        return base['_init'](self)

    def _tile(self, row, item):
        li = base['_tile'](self, row, item)
        if active():
            _split_meta(li, item)
            li.setProperty('abk.bw', _badge_width(li.getProperty('badge')))
            for name, width in (('abk.one', _state.get('tile_w')), ('abk.one.big', _state.get('big_w'))):
                if _one_line(li.getLabel(), width):
                    li.setProperty(name, '1')
        return li

    # -- right to left: the rows in reverse for Kodi, in YouTube's order for its code
    def getControl(self, control_id):  # noqa: N802 (Kodi API)
        control = cls.getControl(self, control_id)
        if control_id in ROWS3 and rtl():
            lists = self.__dict__.get('_abk_rtl_lists')
            if not isinstance(lists, dict):
                lists = self.__dict__['_abk_rtl_lists'] = {}
            proxy = lists.get(control_id)
            if proxy is None:
                proxy = lists[control_id] = RTLList(control)
            else:
                proxy._control = control
            return proxy
        return control

    # -- keys
    def onAction(self, action):  # noqa: N802 (Kodi API)
        if active():
            focus = self.getFocusId()
            aid = action.getId()
            if focus in (KEYS, SUGGEST, KEYROW, TABS, SUBSCRIBE, HEADER_SEARCH) and aid in action_back:
                self.setFocusId(rail_ids)
                return
            if rtl() and focus == ROWS3[0] and aid in (1, 2):
                action = _Swapped(action)  # Left on a right-to-left row goes on, as Right does left to right
        base['onAction'](self, action)

    def onClick(self, control_id):  # noqa: N802
        if active():
            try:
                if control_id == FOOT:
                    foot = st(self).get('foot') or []
                    position = self.getControl(FOOT).getSelectedPosition()
                    if 0 <= position < len(foot):
                        self._guarded(self._open_entry, foot[position])
                    return None
                if control_id == KEYS:
                    return _type_key(self)
                if control_id == KEYROW:
                    return _special_key(self)
                if control_id == SUGGEST:
                    return _pick_suggestion(self)
                if control_id == TABS:
                    return _pick_tab(self)
                if control_id == SUBSCRIBE:
                    return _subscribe(self)
                if control_id == HEADER_SEARCH:
                    entry = next((e for e in self.entries if e.get('id') == 'search'), None)
                    if entry:
                        return self._open_entry(entry)
                    return None
            except RuntimeError as exc:
                _log('click %d: %s' % (control_id, exc), xbmc.LOGWARNING)
                return None
        return base['onClick'](self, control_id)

    members = {'_abk_tt': None, '_abk_rtl_lists': None, 'getControl': getControl, '_tile': _tile, '_load_rail': _load_rail,
               '_fill_rail': _fill_rail, '_open_entry': _open_entry, '_show_rows': _show_rows, '_move': _move,
               '_push': _push, '_back': _back, '_load_page': _load_page, '_init': _init,
               'onAction': onAction, 'onClick': onClick,
               '__module__': cls.__module__, '__doc__': cls.__doc__}
    if hasattr(cls, 'HANDED_OVER'):
        members['HANDED_OVER'] = tuple(cls.HANDED_OVER) + ('_abk_tt',)
    # A subclass (Kodi 23 refuses assignments on the window class); open_window imports window.TVWindow when it
    # opens the window, so it gets this one.
    window_mod.TVWindow = type('TVWindow', (cls,), members)
    _NS.update(items=items)


_NS = {}


def _arrange(window, s):
    """The side menu's entries in YouTube's order: search, home and Shorts; subscriptions and the library; topics, a
    line between the three; the custom settings and Settings apart, for its foot."""
    entries = list(window.entries)
    settings = [e for e in entries if e.get('id') == 'settings']
    if settings or not s.get('foot'):
        tt = {'id': RAIL_ENTRY, 'title': _t('tt'), 'target': {'type': RAIL_ENTRY}, 'thumb': '',
              'art': _media('tt_tune.png')}
        s['foot'] = [tt] + settings
    rest = [e for e in entries if e.get('id') not in ('settings', RAIL_ENTRY)]
    rank = {entry_id: i for i, entry_id in enumerate(RAIL_ORDER)}
    topics = {name: i for i, name in enumerate(TOPIC_ORDER)}

    def topic(entry):
        name = os.path.basename(_NS['items'].rail_icon(entry)).replace('icon_', '').replace('.png', '')
        return topics.get(name, len(topics))

    known = sorted((e for e in rest if e.get('id') in rank), key=lambda e: rank[e['id']])
    others = [e for e in rest if e.get('id') not in rank]
    channels = [e for e in others if e.get('thumb') and (e.get('pinned') or e.get('channel'))]
    plain = sorted((e for e in others if e not in channels), key=topic)  # stable: YouTube's order within a kind
    middle = rank['FEsubscriptions']
    groups = [[e for e in known if rank[e['id']] < middle], [e for e in known if rank[e['id']] >= middle] + channels,
              plain]
    groups = [g for g in groups if g]
    s['seps'] = [g[0]['id'] for g in groups[1:]]
    window.entries = [e for g in groups for e in g]


OWN_ICONS = {'favourites': 'rail_bookmark.png', 'subscribed_channels': 'rail_people.png',
             'local_subscriptions': 'rail_people.png'}  # YouTube's icons say the same for these as for others


def _outline(li, entry_id=''):
    """A side menu entry's icon as an outline, and YouTube's own filled one for the page shown."""
    path = li.getArt('icon') or ''
    name = os.path.basename(path)
    if entry_id in OWN_ICONS and os.path.exists(_media(OWN_ICONS[entry_id])):
        path = _media(OWN_ICONS[entry_id])
        li.setArt({'icon': path, 'fill': path})
        return
    ours = _media(name.replace('icon_', 'rail_')) if name.startswith('icon_') else ''
    li.setArt({'icon': ours if ours and os.path.exists(ours) else path, 'fill': path})


def _patch_grid(model):
    """Rows of a single list cut for another number of tiles are cut again before it grows."""
    add = model.Screen._add_grid_items

    def _add_grid_items(self, items, token):
        rows, count = self.rows[self.grid['start']:], model.GRID_COLUMNS
        if any(len(r.items) != count for r in rows[:-1]) or (rows and len(rows[-1].items) > count):
            del self.rows[self.grid['start']:]
        return add(self, items, token)

    model.Screen._add_grid_items = _add_grid_items


def _one_line(title, width):
    """Whether a title surely fits one line `width` wide (its channel then sits right under it): letters counted a
    little wider than the skins' bold fonts draw them."""
    size, total = _state.get('name_px') or 34, 0.0
    for ch in title or '':
        if ch == ' ':
            total += 0.32
        elif '\u0600' <= ch <= '\u06ff':
            total += 0.0 if '\u064b' <= ch <= '\u0652' else 0.56
        else:
            total += 0.85 if ch.isupper() or ch in 'mwMW@%' or ord(ch) > 0x2e80 else 0.64
    return bool(title) and total * size <= (width or 528)


def _badge_width(text):
    n = len(text or '')
    return '1' if n <= 4 else '2' if n == 5 else '3' if n <= 8 else '4'


class _Swapped(object):
    """A Left as a Right and the other way round (right-to-left rows)."""

    def __init__(self, action):
        self._action = action

    def getId(self):  # noqa: N802
        return {1: 2, 2: 1}.get(self._action.getId(), self._action.getId())

    def __getattr__(self, name):
        return getattr(self._action, name)


# ---- a tile's lines -----------------------------------------------------------------------------------

def _split_meta(li, item):
    """YouTube's second line (channel - views - age) as YouTube's app writes it under a video: the channel on a line,
    views - age under it, in the tile's own direction (an Arabic tile reads right to left). Other tiles keep their
    line as it is."""
    try:
        line = li.getLabel2() or ''
        sep = ' • '
        if item.get('kind') != 'video' or sep not in line:
            li.setProperty('abk.ch', line)
            li.setProperty('abk.meta', '')
            return
        parts = [p.strip('\u200e\u200f ') for p in line.split(sep)]
        rtl = li.getProperty('rtl') == '1'
        try:
            from . import abk_tvfix
            channel, rest = abk_tvfix.join(parts[:1], rtl), abk_tvfix.join(parts[1:], rtl)
        except Exception:
            channel, rest = parts[0], sep.join(parts[1:])
        li.setProperty('abk.ch', channel)
        li.setProperty('abk.meta', rest)
    except Exception:
        pass


# ---- the channel header -----------------------------------------------------------------------------

def _facts(line):
    try:
        from . import abk_tvfix
        return abk_tvfix.fix_facts(line)
    except Exception:
        return line


def _show_channel(window, screen, header, desc):
    s = window.__dict__['_abk_tt']
    channel_id = desc.get('id') or ''
    lines = [line for line in header.get('plot_lines') or [] if line]
    window.setProperty('abk.channel', '1')
    window.setProperty('abk.ch.name', header.get('title') or screen.title or '')
    window.setProperty('abk.ch.line', _facts(lines[0]) if lines else (header.get('subscribers') or ''))
    window.setProperty('abk.ch.avatar', header.get('thumb') or '')
    banner = header.get('fanart') or ''
    if not banner:
        try:
            banner = window.banners.get(channel_id) or ''
        except Exception:
            banner = ''
    window.setProperty('abk.ch.banner', banner)
    if s['channel'] != channel_id:
        s['channel'], s['subscribed'] = channel_id, None
        threading.Thread(target=_read_subscribed, args=(window, channel_id), daemon=True).start()
    _subscribe_look(window)
    tabs = s['tabs'].get((channel_id, desc.get('params'))) or []
    if not tabs:  # a tab opened from another: the channel's tabs as its first page had them
        tabs = next((t for (cid, _p), t in s['tabs'].items() if cid == channel_id), [])
    control = window.getControl(TABS)
    control.reset()
    chosen = 0
    if rtl():  # the strip from the right: the first tab rightmost
        tabs = list(reversed(tabs))
        try:
            width = min(1760, 236 * len(tabs))
            control.setPosition(RTL_EDGE - width, control.getY())
        except Exception:
            pass
    for index, tab in enumerate(tabs):
        li = xbmcgui.ListItem(tab.get('title') or '')
        target = tab.get('target') or {}
        mine = target.get('params') == desc.get('params') if desc.get('params') else bool(tab.get('selected'))
        if mine:
            li.setProperty('selected', '1')
            chosen = index
        control.addItem(li)
    if tabs:
        control.selectItem(chosen)
    window.__dict__['_abk_tt_tabs'] = tabs
    try:
        window.getControl(SUBSCRIBE).controlDown(control if tabs else window.getControl(ROWS3[0]))
    except Exception:
        pass


def _read_subscribed(window, channel_id):
    try:
        subscribed = channel_id in window.pages.subscribed()
    except Exception as exc:
        _log('subscriptions: %s' % exc, xbmc.LOGDEBUG)
        return
    s = window.__dict__.get('_abk_tt') or {}
    if s.get('channel') == channel_id:
        s['subscribed'] = subscribed
        try:
            _subscribe_look(window)
        except RuntimeError:
            pass


def _subscribe_look(window):
    subscribed = window.__dict__['_abk_tt'].get('subscribed')
    window.setProperty('abk.ch.sublabel', _t('subscribed' if subscribed else 'subscribe'))
    window.setProperty('abk.ch.subcolor', 'FF272727' if subscribed else 'FFFFFFFF')
    window.setProperty('abk.ch.subtext', 'FFF1F1F1' if subscribed else 'FF0F0F0F')


def _subscribe(window):
    s = window.__dict__['_abk_tt']
    channel_id = s.get('channel')
    if not channel_id:
        return
    name = window.getProperty('abk.ch.name')
    _label, run = window._subscription_choice(channel_id, name)
    run()  # YouTube's own route: it asks, does it and drops its cached subscriptions

    def again():
        xbmc.Monitor().waitForAbort(4)
        s['channel'] = channel_id
        _read_subscribed(window, channel_id)
    threading.Thread(target=again, daemon=True).start()


def _pick_tab(window):
    tabs = window.__dict__.get('_abk_tt_tabs') or []
    position = window.getControl(TABS).getSelectedPosition()
    if not 0 <= position < len(tabs):
        return
    tab = tabs[position]
    target = tab.get('target') or {}
    desc = getattr(window.screen, 'desc', None) or {}
    if (target.get('params') == desc.get('params') and desc.get('params')) or not target.get('browse_id'):
        window.setFocusId(ROWS3[0])
        return
    # In place of the tab shown, as YouTube's tab strip does (Back then leaves the channel)
    title = window.screen.title
    if window.stack:
        window.stack.pop()
        window.top = getattr(window.stack[-1], 'top', 0) if window.stack else 0
    window._open_browse(target['browse_id'], target.get('params'), title)
    if window.getControl(TABS).size():
        window.setFocusId(TABS)


# ---- search -----------------------------------------------------------------------------------------

def _keys(window):
    """The keyboard's keys, in the panel's order (left to right, KB_COLUMNS to a row): Arabic letters run right to
    left in each row, as on YouTube's Arabic keyboard."""
    s = window.__dict__['_abk_tt']
    if s['kb'] == 'num':
        return KB_NUM
    if s['kb'] != 'ar':
        return KB_EN
    rows = [KB_AR[i:i + KB_COLUMNS] for i in range(0, len(KB_AR), KB_COLUMNS)]
    return [k for row in rows for k in reversed(row)]


def _show_search(window):
    s = window.__dict__['_abk_tt']
    window.setProperty('abk.q', s['q'])
    window.setProperty('abk.q.hint', _t('search_hint'))
    panel = window.getControl(KEYS)
    keep = panel.getSelectedPosition() if panel.size() else 0
    panel.reset()
    panel.addItems([xbmcgui.ListItem(k) for k in _keys(window)])
    panel.selectItem(max(0, min(keep, panel.size() - 1)))
    row = window.getControl(KEYROW)
    keep = row.getSelectedPosition() if row.size() else 0
    row.reset()
    letters = s['kb_letters']
    labels = [('lang', 'EN' if letters == 'ar' else 'ع', ''),
              ('num', ('أبج' if letters == 'ar' else 'ABC') if s['kb'] == 'num' else '123', ''),
              ('space', _t('space'), _media('kb_space.png')),
              ('del', '', _media('kb_backspace.png')),
              ('clear', '', os.path.join(_NS.get('ytmedia', ''), 'icon_clear.png')),
              ('kodi', '', _media('kb_kodi.png'))]
    kodi_on = kodi_keyboard()
    for key, label, icon in labels:
        li = xbmcgui.ListItem(label)
        li.setProperty('key', key)
        if key == 'kodi' and kodi_on:
            li.setProperty('active', '1')
        if icon:
            li.setArt({'icon': icon})
        row.addItem(li)
    row.selectItem(max(0, min(keep, row.size() - 1)))
    _set_query(window, s['q'])  # back from results: the suggestions for what was typed, asked again


def _set_query(window, query):
    s = window.__dict__['_abk_tt']
    s['q'] = query
    window.setProperty('abk.q', query)
    if s.get('timer'):
        s['timer'].cancel()
    if not query.strip():
        _fill_suggestions(window, None)
        return
    timer = threading.Timer(SUGGEST_WAIT, _suggest, (window, query))
    timer.daemon = True
    s['timer'] = timer
    timer.start()


def _type_key(window):
    keys = _keys(window)
    position = window.getControl(KEYS).getSelectedPosition()
    if 0 <= position < len(keys):
        _set_query(window, window.__dict__['_abk_tt']['q'] + keys[position])


def _special_key(window):
    s = window.__dict__['_abk_tt']
    item = window.getControl(KEYROW).getSelectedItem()
    key = item.getProperty('key') if item else ''
    if key == 'lang':
        s['kb_letters'] = 'en' if s['kb_letters'] == 'ar' else 'ar'
        s['kb'] = s['kb_letters']
    elif key == 'num':
        s['kb'] = s['kb_letters'] if s['kb'] == 'num' else 'num'
    elif key == 'space':
        if s['q'] and not s['q'].endswith(' '):
            _set_query(window, s['q'] + ' ')
        return
    elif key == 'del':
        _set_query(window, s['q'][:-1])
        return
    elif key == 'clear':
        _set_query(window, '')
        return
    elif key == 'kodi':  # Kodi's own keyboard as Search's keyboard, or back to this one
        on = not kodi_keyboard()
        write_config({'tt_kodi_kb': on})
        xbmcgui.Dialog().notification(_t('tt'), _t('kodi_kb_on' if on else 'kodi_kb_off'),
                                      _media('kb_kodi.png'), 2500, False)
        _show_search(window)
        if on:
            _kodi_input(window)
        return
    _show_search(window)


def kodi_keyboard():
    return bool(read_config().get('tt_kodi_kb', False))


def _kodi_input(window):
    """Kodi's own keyboard; what is typed there is searched (empty or cancelled: back to the search page)."""
    s = window.__dict__['_abk_tt']
    query = xbmcgui.Dialog().input(_t('search_hint'), s.get('q') or '')
    query = (query or '').strip()
    if query:
        s['q'] = query
        window.setProperty('abk.q', query)
        window._search(query)


def _suggest(window, query):
    """YouTube's suggestions for what is typed; past searches that contain it when they can't be had."""
    found = []
    try:
        lang = (xbmc.getLanguage(xbmc.ISO_639_1) or 'en')[:2]
        url = SUGGEST_URL % (lang, urllib.parse.quote(query))
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=SUGGEST_TIMEOUT) as reply:
            data = json.loads(reply.read().decode('utf-8', 'replace'))
        found = [str(x) for x in (data[1] if isinstance(data, list) and len(data) > 1 else [])]
    except Exception as exc:
        _log('suggestions: %s' % exc, xbmc.LOGDEBUG)
        try:
            found = [q for q in window.pages._searches() if query.lower() in q.lower()]
        except Exception:
            found = []
    s = window.__dict__.get('_abk_tt') or {}
    if s.get('q') != query:
        return  # typed on meanwhile
    try:
        _fill_suggestions(window, found[:SUGGEST_MAX])
    except RuntimeError:
        pass


def _fill_suggestions(window, found):
    s = window.__dict__['_abk_tt']
    control = window.getControl(SUGGEST)
    keep = control.getSelectedPosition() if control.size() else 0
    control.reset()
    ytmedia = _NS.get('ytmedia', '')
    query = s['q'].strip()
    rows = []
    if query:
        rows.append(('search', query, 'icon_search.png'))
        rows += [('search', q, 'icon_search.png') for q in (found or []) if q.strip() and q.strip() != query]
    else:
        try:
            past = list(window.pages._searches())
        except Exception:
            past = []
        rows += [('search', q, 'icon_history.png') for q in past]
        if past:
            rows.append(('clear', _t('clear_history'), 'icon_clear.png'))
    for act, label, icon in rows:
        li = xbmcgui.ListItem(label)
        li.setProperty('act', act)
        li.setProperty('q', label)
        li.setArt({'icon': os.path.join(ytmedia, icon)})
        control.addItem(li)
    if rows:
        control.selectItem(max(0, min(keep, len(rows) - 1)) if not found else 0)


def _pick_suggestion(window):
    item = window.getControl(SUGGEST).getSelectedItem()
    if not item:
        return
    if item.getProperty('act') == 'clear':
        window._run_action('clear_searches')
        return
    query = item.getProperty('q')
    if query:
        window.__dict__['_abk_tt']['q'] = query
        window._search(query)


# ---- TizenTube's settings ---------------------------------------------------------------------------

def _secs(n):
    return '%d %s' % (n, _t('secs'))


def _sections():
    """(key, label, icon, [(setting, type, values, labels)])"""
    off, default = _t('off'), _t('default')
    colours = [c for c, _l in COLOURS]
    colour_labels = [default if c == '' else c for c in colours]
    cats = ('sponsor', 'selfpromo', 'interaction', 'intro', 'outro', 'preview', 'hook', 'filler', 'music_offtopic',
            'poi_highlight')
    return [
        ('look', _t('sec_look'), 'sec_look.png', [
            ('tt_layout', 'bool', None, None),
            ('bg', 'choice', colours, colour_labels),
            ('rail', 'choice', colours, colour_labels),
            ('columns', 'choice', [0, 3, 4, 5, 6], [_t('standard'), '3', '4', '5', '6']),
            ('zoom', 'choice', [100, 105, 110, 115], ['100%', '105%', '110%', '115%']),
            ('clock', 'choice', [0, 1, 2, 3], [off, _t('kodi_fmt'), _t('h24'), _t('h12')]),
            ('clock_secs', 'bool', None, None),
            ('dim', 'choice', [0, 1, 2, 5, 10, 15, 30],
             [_t('never')] + ['%d %s' % (d, _t('mins')) for d in (1, 2, 5, 10, 15, 30)]),
            ('dim_level', 'choice', [50, 70, 80, 90], ['50%', '70%', '80%', '90%']),
            ('dearrow', 'choice', [0, 1, 2], [off, _t('titles'), _t('titles_thumbs')]),
            ('tt_avatar', 'image', None, None),
            ('tt_kodi_kb', 'bool', None, None),
            ('tt_rtl', 'bool', None, None),
        ]),
        ('previews', _t('sec_previews'), 'sec_previews.png', [
            ('previews', 'bool', None, None),
            ('delay', 'choice', [1, 2, 3, 5, 8, 10], [_secs(d) for d in (1, 2, 3, 5, 8, 10)]),
            ('length', 'choice', [20, 40, 60, 120, 0], [_secs(n) for n in (20, 40, 60, 120)] + [_t('whole')]),
            ('sound', 'bool', None, None),
            ('fullscreen', 'bool', None, None),
            ('autoplay', 'bool', None, None),
        ]),
        ('player', _t('sec_player'), 'sec_player.png', [
            ('tt_speed', 'choice', [0.8, 0.9, 1.0, 1.1, 1.2, 1.25, 1.3, 1.4, 1.5],
             ['%sx' % ('%g' % v) for v in (0.8, 0.9, 1.0, 1.1, 1.2, 1.25, 1.3, 1.4, 1.5)]),
            ('tt_back', 'choice', [1, 2, 0], [_t('back_once'), _t('back_twice'), off]),
            ('tt_hide', 'choice', [4, 6, 8, 12], [_secs(n) for n in (4, 6, 8, 12)]),
            ('tt_toasts', 'bool', None, None),
            ('audio_ar', 'bool', None, None),
            ('subs_ar', 'bool', None, None),
        ]),
        # tt_player.py's codes: OFF, AUTO (skip), ASK = 0, 1, 2
        ('sb', _t('sec_sb'), 'sec_sb.png', [('sb:' + c, 'choice', [0, 2, 1],
                                             [_t('sb_off'), _t('sb_ask'), _t('sb_auto')]) for c in cats]),
        ('more', _t('sec_more'), 'sec_more.png', [('more', 'link', None, None),
                                                  ('youtube_settings', 'link', None, None)]),
    ]


# what each setting is when youtube_tv_look.json doesn't have it (as AB Tools' pages)
SETTING_DEFAULTS = {'tt_layout': True, 'bg': '', 'rail': '', 'columns': 0, 'zoom': 100, 'clock': 0,
                    'clock_secs': False, 'dim': 0, 'dim_level': 80, 'dearrow': 0, 'previews': True, 'delay': 3,
                    'length': 40, 'sound': True, 'fullscreen': True, 'autoplay': True, 'tt_speed': 1.0,
                    'tt_back': 1, 'tt_hide': 6, 'tt_toasts': True, 'audio_ar': True, 'subs_ar': True,
                    'tt_kodi_kb': False, 'tt_rtl': True}
SB_DEFAULTS = {'sponsor': 1, 'selfpromo': 1, 'interaction': 1, 'intro': 2, 'outro': 2, 'preview': 1, 'hook': 0,
               'filler': 0, 'music_offtopic': 1, 'poi_highlight': 2}  # tt_player.DEFAULT_CATS
LOOK_KEYS = ('tt_avatar', 'tt_rtl', 'tt_layout', 'bg', 'rail', 'columns', 'zoom', 'clock', 'clock_secs', 'dim', 'dim_level', 'previews')


def _value(cfg, key):
    if key.startswith('sb:'):
        cats = cfg.get('tt_sb_cats') if isinstance(cfg.get('tt_sb_cats'), dict) else {}
        return int(cats.get(key[3:], SB_DEFAULTS.get(key[3:], 0)))
    return cfg.get(key, SETTING_DEFAULTS.get(key))


class TTSettings(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.sections = _sections()
        self.section = 0
        self.open = False  # a section's settings are shown, not the sections
        self.changed = set()
        self.after = None  # what to do once closed ('more', 'youtube_settings')

    def onInit(self):  # noqa: N802 (Kodi API)
        side = self.getControl(10)
        side.reset()
        for _key, label, icon, _opts in self.sections:
            li = xbmcgui.ListItem(label)
            li.setArt({'icon': _media(icon)})
            side.addItem(li)
        self._show(None)

    def _show(self, section):
        """The panel's sections (None), or a section's settings in their place, as TizenTube's panels open."""
        self.open = section is not None
        self.setProperty('title', self.sections[section][1] if self.open else _t('tt'))
        self.setProperty('hint', _t('tt') if self.open else _t('hint'))
        self.setProperty('sec', '1' if self.open else '')
        if self.open:
            self.section = section
            self._fill()
            self.setFocusId(20)
        else:
            self.getControl(10).selectItem(self.section)
            self.setFocusId(10)

    def _fill(self, keep=0):
        cfg = read_config()
        control = self.getControl(20)
        control.reset()
        for key, kind, values, labels in self.sections[self.section][3]:
            name = key[3:] if key.startswith('sb:') else key
            li = xbmcgui.ListItem(_t(name))
            if kind == 'bool':
                li.setProperty('switch', 'on' if _value(cfg, key) else 'off')
            elif kind == 'image':
                path = avatar_path(cfg)
                li.setLabel2(os.path.basename(cfg.get('tt_avatar_name') or '') or _t('avatar_none') if path
                             else _t('avatar_none'))
            elif kind == 'choice':
                value = _value(cfg, key)
                if isinstance(value, str) and key in ('bg', 'rail'):
                    shown = next((l for v, l in zip(values, labels) if v.upper() == value.upper()), value.upper())
                else:
                    shown = next((l for v, l in zip(values, labels) if v == value), str(value))
                li.setLabel2(shown)
            control.addItem(li)
        control.selectItem(max(0, min(keep, control.size() - 1)))

    def onAction(self, action):  # noqa: N802
        if action.getId() in (9, 92) and self.open:
            self._show(None)
        elif action.getId() in (9, 10, 92):
            self.close()

    def onClick(self, control_id):  # noqa: N802
        if control_id == 10:
            position = self.getControl(10).getSelectedPosition()
            if 0 <= position < len(self.sections):
                self._show(position)
            return
        if control_id != 20:
            return
        position = self.getControl(20).getSelectedPosition()
        options = self.sections[self.section][3]
        if not 0 <= position < len(options):
            return
        key, kind, values, labels = options[position]
        cfg = read_config()
        if kind == 'link':
            self.after = key
            self.close()
            return
        if kind == 'image':
            if choose_avatar(cfg):
                self.changed.add(key)
            self._fill(position)
            return
        if kind == 'bool':
            new = not _value(cfg, key)
        else:
            current = _value(cfg, key)
            index = next((i for i, v in enumerate(values) if v == current
                          or (isinstance(v, str) and isinstance(current, str) and v.upper() == current.upper())), -1)
            if len(values) > 4:
                pick = xbmcgui.Dialog().select(_t(key[3:] if key.startswith('sb:') else key), labels,
                                               preselect=max(index, 0))
                if pick < 0:
                    return
                new = values[pick]
            else:
                new = values[(index + 1) % len(values)]
        if key.startswith('sb:'):
            cats = dict(SB_DEFAULTS)
            if isinstance(cfg.get('tt_sb_cats'), dict):
                cats.update(cfg['tt_sb_cats'])
            cats[key[3:]] = new
            write_config({'tt_sb_cats': cats})
        else:
            write_config({key: new})
        self.changed.add(key)
        self._fill(position)


AVATAR_DIR = 'special://profile/addon_data/plugin.program.abukarimtools/'
AVATAR_TYPES = '.jpg|.jpeg|.png|.webp|.gif|.bmp'


def avatar_path(cfg=None):
    """The account picture AB Tools keeps (a copy in its data folder), if it is still there."""
    cfg = read_config() if cfg is None else cfg
    path = cfg.get('tt_avatar') or ''
    return path if path and xbmcvfs.exists(path) else ''


def choose_avatar(cfg):
    """Pick a picture for the account (or take it away). A copy goes into AB Tools' data folder under a new name each
    time, so Kodi's picture cache shows the new one at once. True when it changed."""
    old = avatar_path(cfg)
    if old:
        pick = xbmcgui.Dialog().select(_t('tt_avatar'), [_t('avatar_pick'), _t('avatar_remove')])
        if pick < 0:
            return False
        if pick == 1:
            xbmcvfs.delete(old)
            write_config({'tt_avatar': '', 'tt_avatar_name': ''})
            return True
    source = xbmcgui.Dialog().browse(2, _t('tt_avatar'), 'files', AVATAR_TYPES)
    if not source or source.endswith(('/', '\\')):
        return False
    ext = os.path.splitext(source)[1].lower() or '.jpg'
    target = '%stt_avatar_%d%s' % (AVATAR_DIR, int(time.time()), ext)
    if not xbmcvfs.copy(source, target):
        xbmcgui.Dialog().notification(_t('tt'), _t('avatar_bad'), xbmcgui.NOTIFICATION_WARNING, 3000, False)
        return False
    if old and old != target:
        xbmcvfs.delete(old)
    write_config({'tt_avatar': target, 'tt_avatar_name': os.path.basename(source.rstrip('/\\'))})
    return True


def _render_settings(skin):
    """The settings window for the current skin's fonts, beside YouTube's window."""
    with open(_path(SETTINGS_TEMPLATE), encoding='utf-8') as handle:
        xml = handle.read()
    right = rtl_wanted()
    if right:
        try:
            xml = rtl_transform(xml)
        except Exception as exc:
            right = False
            _log('settings, right to left: %s' % exc, xbmc.LOGWARNING)
    xml = xml.replace('@chev@', 'chev_left' if right else 'chev_right')
    fonts = skin.current_fonts()
    fallback = getattr(skin, 'FALLBACK', 'font13')
    xml = re.sub(r'@font:(\w+)@', lambda m: fonts.get(m.group(1), fallback), xml)
    xml = xml.replace('@media@', skin.MEDIA.replace('\\', '/'))
    xml = xml.replace('@abk@', _media('').rstrip('/\\').replace('\\', '/'))
    target = os.path.join(skin.WINDOW_DIR, 'resources', 'skins', 'Default', '1080i')
    os.makedirs(target, exist_ok=True)
    temp = os.path.join(target, '.%s.%d.tmp' % (SETTINGS_XML, threading.get_ident()))
    with open(temp, 'w', encoding='utf-8') as handle:
        handle.write(xml)
    os.replace(temp, os.path.join(target, SETTINGS_XML))
    return skin.WINDOW_DIR


def open_settings(window, skin):
    try:
        folder = _render_settings(skin)
        dialog = TTSettings(SETTINGS_XML, folder, 'Default', '1080i')
        dialog.doModal()
        changed, after = dialog.changed, dialog.after
        del dialog
    except Exception as exc:
        _log('settings: %s' % exc, xbmc.LOGWARNING)
        return
    if after == 'more':
        xbmc.executebuiltin('RunPlugin(plugin://plugin.program.abukarimtools/?mode=yt_look)')
    elif after == 'youtube_settings':
        window._open_entry({'id': 'settings', 'title': '', 'target': {'type': 'settings'}})
        return
    if changed & set(LOOK_KEYS) and hasattr(window, '_lay_out_again'):
        _log('settings changed (%s): laying the window out again' % ', '.join(sorted(changed)))
        window._lay_out_again()


def _go_standard():
    """Once, after the update to 5.2.84: the standard tile size in place of a number chosen for the layout before (kept
    as 'columns_before'). A number chosen after that stays."""
    try:
        cfg = read_config()
        done = cfg.get('tt_std') or 0
        if done >= 2 or not cfg.get('tt_layout', True):
            return
        changes = {'tt_std': 2}
        if done < 1 and cfg.get('columns'):
            changes.update({'columns': 0, 'columns_before': cfg['columns']})
        if cfg.get('zoom', 100) != 100:  # 5.2.85: a frame around the focused tile, which keeps its size
            changes.update({'zoom': 100, 'zoom_before': cfg['zoom']})
        write_config(changes)
        _log('standard sizes (before: %s tiles per row, zoom %s)' % (cfg.get('columns') or 0, cfg.get('zoom')))
    except Exception as exc:
        _log('standard sizes: %s' % exc, xbmc.LOGWARNING)


# ---- wiring -----------------------------------------------------------------------------------------

def apply():
    if _state['applied']:
        return
    _state['applied'] = True
    import importlib
    tv = __name__.rpartition('.')[0]
    try:
        skin = importlib.import_module(tv + '.skin')
        window_mod = importlib.import_module(tv + '.window')
        items = importlib.import_module(tv + '.items')
        model = importlib.import_module(tv + '.model')
    except Exception as exc:
        _log('no TV window (%s) - nothing done' % exc, xbmc.LOGWARNING)
        return
    _NS['ytmedia'] = getattr(skin, 'MEDIA', '')
    # The window's TizenTube parts first: the layout without them would be a page no key could use.
    try:
        _patch_window(window_mod, skin, items)
        _patch_skin(skin, window_mod)
    except Exception as exc:
        _log('skipped (%s) - YouTube\'s own layout' % exc, xbmc.LOGWARNING)
        return
    _NS.update(model=model, grid=getattr(model, 'GRID_COLUMNS', 4))
    try:
        _patch_grid(model)
    except Exception as exc:
        _log('grids: %s' % exc, xbmc.LOGWARNING)
    _go_standard()
    _log('v%s applied' % VERSION)
