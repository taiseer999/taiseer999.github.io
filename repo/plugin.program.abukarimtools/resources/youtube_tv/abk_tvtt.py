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
            type (YouTube's own, your past searches until then)
  settings  TizenTube's settings in the window (side menu > TizenTube): look, previews, player, SponsorBlock"""
import json
import os
import re
import threading
import urllib.parse
import urllib.request

import xbmc
import xbmcgui
import xbmcvfs

VERSION = '2'
CONFIG = 'special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json'
AB = 'special://home/addons/plugin.program.abukarimtools/resources/youtube_tv/'
TEMPLATE = 'abk_tizentube.xml'
SETTINGS_TEMPLATE = 'abk_tizentube_settings.xml'
SETTINGS_XML = 'abk-tt-settings.xml'
MARK = '<!-- abk-tt -->'
ROWS3 = (200, 201, 202)
TABS, SUBSCRIBE = 210, 211
HEADER_SEARCH = 220
KEYS, SUGGEST, KEYROW = 300, 301, 302
RAIL_ENTRY = 'abk_tt'

# Window and list item properties YouTube's own template uses that this layout leaves out on purpose:
# the details panel (plot, plot.scroll) and the rail's tint.
DROPPED = {'plot', 'plot.scroll', 'tint'}

# TizenTube's measures, from YouTube's (tv/skin.py geometry): rows from the top of the page
ROW0_TITLE = 170     # under the header (its search box: 52-128)
TITLE_TO_ROW = 56
ROW_GAP = 20
CHANNEL_SHIFT = 242  # the rows' drop on a channel (no header there), under its banner, Subscribe and tabs
TITLE_H = 70         # a tile's title: two lines
LINE_H = 32          # its channel, then its views - age

# YouTube's app's side menu, top to bottom (YouTube's guide ids); anything else keeps its place after these
RAIL_ORDER = ('accounts', 'search', 'FEwhat_to_watch', 'FEtopics', 'shorts', 'FEsubscriptions',
              'subscribed_channels', 'local_subscriptions', 'all_subscriptions', 'FEmy_youtube', 'FElibrary',
              'FEhistory', 'favourites')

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
    'tt': ('TizenTube', 'TizenTube'),
    'search_hint': ('Search YouTube', 'ابحث في يوتيوب'),
    'space': ('Space', 'مسافة'),
    'clear_history': ('Clear search history', 'مسح سجلّ البحث'),
    'subscribe': ('Subscribe', 'اشتراك'),
    'subscribed': ('Subscribed', 'مشترك'),
    'sec_look': ('Appearance', 'المظهر'),
    'sec_previews': ('Previews', 'المعاينات'),
    'sec_player': ('Player', 'المشغّل'),
    'sec_sb': ('SponsorBlock', 'SponsorBlock'),
    'sec_more': ('AB Tools', 'AB Tools'),
    'hint': ('OK changes a setting. The window is laid out again when you close this.',
             'يغيّر زرّ موافق الإعداد، وتُعاد تهيئة النافذة عند الإغلاق.'),
    'tt_layout': ('TizenTube layout', 'تخطيط TizenTube'),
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
    'tt_hide': ('Player bar hides after', 'يختفي شريط المشغّل بعد'),
    'tt_toasts': ('Skip notices', 'إشعارات التخطّي'),
    'audio_ar': ('Arabic audio first', 'الصوت العربي أولاً'),
    'more': ('All TizenTube settings in AB Tools', 'كل إعدادات TizenTube في AB Tools'),
    'youtube_settings': ("YouTube add-on's settings", 'إعدادات إضافة يوتيوب'),
    'default': ("YouTube's", 'افتراضي يوتيوب'),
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


def tt_measures(g):
    """YouTube's measures with TizenTube's rows (three, from the top) and the preview inside the focused tile."""
    g = dict(g)
    # under the picture: the title on two lines, the channel, then views - age (YouTube's app)
    g['ch'] = int(g['title']) + TITLE_H - 2
    g['meta2'] = g['ch'] + LINE_H
    g['ch_focused'] = int(g['title_focused']) + TITLE_H - 2
    g['meta2_focused'] = g['ch_focused'] + LINE_H
    g['slot_h'] = g['meta2_focused'] + LINE_H + 10
    slot_h = int(g['slot_h'])
    g['row0_title'] = ROW0_TITLE
    g['row0_list'] = ROW0_TITLE + TITLE_TO_ROW
    g['row1_title'] = g['row0_list'] + slot_h + ROW_GAP
    g['row1_list'] = g['row1_title'] + TITLE_TO_ROW
    g['row2_title'] = g['row1_list'] + slot_h + ROW_GAP
    g['row2_list'] = g['row2_title'] + TITLE_TO_ROW
    g['ch_shift'] = CHANNEL_SHIFT
    g['pv_left'] = 160 + int(g['pad'])
    g['pv_top'] = g['row0_list'] + int(g['top'])
    g['pv_cx'] = 160 + int(g['zoom_x'])
    g['pv_cy'] = g['row0_list'] + int(g['zoom_y'])
    return g


def _patch_skin(skin, window_mod):
    render = skin.render
    rows2 = tuple(getattr(window_mod, 'ROWS', (200, 201)))

    def rendered(template, *args, **kwargs):
        _state['active'] = False
        if is_main_template(template) and enabled():
            try:
                with open(_path(TEMPLATE), encoding='utf-8') as handle:
                    ours = handle.read()
                gap = missing(template, ours)
                if gap:
                    _state['reason'] = gap
                    _log('this YouTube version needs %s - its own layout is used' % gap, xbmc.LOGWARNING)
                else:
                    args = list(args)
                    if len(args) >= 4:
                        args[3] = tt_measures(args[3] or skin.geometry())
                    else:
                        kwargs['measures'] = tt_measures(kwargs.get('measures') or skin.geometry())
                    cfg = read_config()
                    zoom = cfg.get('zoom', 105)
                    if cfg.get('clock'):  # abk_tvlook's clock takes that corner
                        ours = re.sub(r'<!--abk-logo-->.*?<!--/abk-logo-->', '', ours, flags=re.S)
                    ours = ours.replace('end="105" center="@g:pv_cx@', 'end="%d" center="@g:pv_cx@' % int(zoom))
                    template = ours.replace('@abk@', _media('').rstrip('/\\').replace('\\', '/'))
                    _state['active'] = True
            except Exception as exc:
                _log('template: %s - YouTube\'s own layout is used' % exc, xbmc.LOGWARNING)
        window_mod.ROWS = ROWS3 if _state['active'] else rows2
        _log('laid out: %s' % ('TizenTube' if _state['active'] else "YouTube's own"))
        return render(template, *args, **kwargs)

    skin.render = rendered


def active():
    return _state['active']


# ---- the window -------------------------------------------------------------------------------------

def _patch_window(window_mod, skin, items):
    cls = window_mod.TVWindow
    for name in ('_load_rail', '_fill_rail', '_open_entry', '_show_rows', '_move', '_push', '_back', '_search',
                 '_run_action', '_open_browse', '_load_page', '_subscription_choice', 'onAction', 'onClick'):
        if not hasattr(cls, name):
            raise AttributeError('TVWindow.%s missing' % name)
    base = {name: getattr(cls, name) for name in ('_load_rail', '_open_entry', '_show_rows', '_move', '_push',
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
        if not active():
            return
        try:
            entries = list(self.entries)
            settings = [e for e in entries if e.get('id') == 'settings']
            rest = [e for e in entries if e.get('id') != 'settings']
            rank = {entry_id: i for i, entry_id in enumerate(RAIL_ORDER)}
            first = sorted((e for e in rest if e.get('id') in rank), key=lambda e: rank[e['id']])
            others = [e for e in rest if e.get('id') not in rank]
            tt = {'id': RAIL_ENTRY, 'title': _t('tt'), 'target': {'type': RAIL_ENTRY}, 'thumb': '',
                  'art': _media('tt_tune.png')}
            self.entries = first + others + [tt] + settings
            self._fill_rail()
        except Exception as exc:
            _log('side menu: %s' % exc, xbmc.LOGWARNING)

    def _open_entry(self, entry):
        if entry.get('id') == RAIL_ENTRY:
            open_settings(self, skin)
            return
        base['_open_entry'](self, entry)
        if active() and entry.get('id') == 'search' and self.getFocusId() != rail_ids:
            self.setFocusId(KEYS)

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
        base['_back'](self, focus)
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
        return li

    # -- keys
    def onAction(self, action):  # noqa: N802 (Kodi API)
        if active():
            focus = self.getFocusId()
            aid = action.getId()
            if focus in (KEYS, SUGGEST, KEYROW, TABS, SUBSCRIBE, HEADER_SEARCH) and aid in action_back:
                self.setFocusId(rail_ids)
                return
        base['onAction'](self, action)

    def onClick(self, control_id):  # noqa: N802
        if active():
            try:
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

    members = {'_abk_tt': None, '_tile': _tile, '_load_rail': _load_rail, '_open_entry': _open_entry, '_show_rows': _show_rows, '_move': _move,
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
              ('clear', '', os.path.join(_NS.get('ytmedia', ''), 'icon_clear.png'))]
    for key, label, icon in labels:
        li = xbmcgui.ListItem(label)
        li.setProperty('key', key)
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
    _show_search(window)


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
            ('columns', 'choice', [0, 3, 4, 5, 6], [default, '3', '4', '5', '6']),
            ('zoom', 'choice', [100, 105, 110, 115], ['100%', '105%', '110%', '115%']),
            ('clock', 'choice', [0, 1, 2, 3], [off, _t('kodi_fmt'), _t('h24'), _t('h12')]),
            ('clock_secs', 'bool', None, None),
            ('dim', 'choice', [0, 1, 2, 5, 10, 15, 30],
             [_t('never')] + ['%d %s' % (d, _t('mins')) for d in (1, 2, 5, 10, 15, 30)]),
            ('dim_level', 'choice', [50, 70, 80, 90], ['50%', '70%', '80%', '90%']),
            ('dearrow', 'choice', [0, 1, 2], [off, _t('titles'), _t('titles_thumbs')]),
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
            ('tt_hide', 'choice', [4, 6, 8, 12], [_secs(n) for n in (4, 6, 8, 12)]),
            ('tt_toasts', 'bool', None, None),
            ('audio_ar', 'bool', None, None),
        ]),
        # tt_player.py's codes: OFF, AUTO (skip), ASK = 0, 1, 2
        ('sb', _t('sec_sb'), 'sec_sb.png', [('sb:' + c, 'choice', [0, 2, 1],
                                             [_t('sb_off'), _t('sb_ask'), _t('sb_auto')]) for c in cats]),
        ('more', _t('sec_more'), 'sec_more.png', [('more', 'link', None, None),
                                                  ('youtube_settings', 'link', None, None)]),
    ]


# what each setting is when youtube_tv_look.json doesn't have it (as AB Tools' pages)
SETTING_DEFAULTS = {'tt_layout': True, 'bg': '', 'rail': '', 'columns': 0, 'zoom': 105, 'clock': 0,
                    'clock_secs': False, 'dim': 0, 'dim_level': 80, 'dearrow': 0, 'previews': True, 'delay': 3,
                    'length': 40, 'sound': True, 'fullscreen': True, 'autoplay': True, 'tt_speed': 1.0,
                    'tt_hide': 6, 'tt_toasts': True, 'audio_ar': True}
SB_DEFAULTS = {'sponsor': 1, 'selfpromo': 1, 'interaction': 1, 'intro': 2, 'outro': 2, 'preview': 1, 'hook': 0,
               'filler': 0, 'music_offtopic': 1, 'poi_highlight': 2}  # tt_player.DEFAULT_CATS
LOOK_KEYS = ('tt_layout', 'bg', 'rail', 'columns', 'zoom', 'clock', 'clock_secs', 'dim', 'dim_level', 'previews')


def _value(cfg, key):
    if key.startswith('sb:'):
        cats = cfg.get('tt_sb_cats') if isinstance(cfg.get('tt_sb_cats'), dict) else {}
        return int(cats.get(key[3:], SB_DEFAULTS.get(key[3:], 0)))
    return cfg.get(key, SETTING_DEFAULTS.get(key))


class TTSettings(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.sections = _sections()
        self.section = 0
        self.changed = set()
        self.after = None  # what to do once closed ('more', 'youtube_settings')

    def onInit(self):  # noqa: N802 (Kodi API)
        self.setProperty('title', _t('tt'))
        self.setProperty('hint', _t('hint'))
        side = self.getControl(10)
        side.reset()
        for _key, label, icon, _opts in self.sections:
            li = xbmcgui.ListItem(label)
            li.setArt({'icon': _media(icon)})
            side.addItem(li)
        side.selectItem(self.section)
        self._fill()
        self.setFocusId(20)

    def _fill(self, keep=0):
        cfg = read_config()
        control = self.getControl(20)
        control.reset()
        for key, kind, values, labels in self.sections[self.section][3]:
            name = key[3:] if key.startswith('sb:') else key
            li = xbmcgui.ListItem(_t(name))
            if kind == 'bool':
                li.setProperty('switch', 'on' if _value(cfg, key) else 'off')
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
        if action.getId() in (9, 10, 92):
            self.close()
            return
        if self.getFocusId() == 10:
            position = self.getControl(10).getSelectedPosition()
            if position != self.section and 0 <= position < len(self.sections):
                self.section = position
                self._fill()

    def onClick(self, control_id):  # noqa: N802
        if control_id == 10:
            self.setFocusId(20)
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


def _render_settings(skin):
    """The settings window for the current skin's fonts, beside YouTube's window."""
    with open(_path(SETTINGS_TEMPLATE), encoding='utf-8') as handle:
        xml = handle.read()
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
    _log('v%s applied' % VERSION)
