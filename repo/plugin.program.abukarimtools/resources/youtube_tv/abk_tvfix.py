# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
# Injected into plugin.video.youtube (resources/lib/youtube/tv/abk_tvfix.py) by AB Tools.
# AB Tools puts it back after every YouTube update; editing it here is pointless.
"""ABK TV fix: the YouTube TV window, readable in Arabic, on any YouTube 8.x version.

Applied at run time (no edits inside YouTube's own code, only a hook line at the end of tv/__init__.py),
so a new YouTube version needs nothing from us. Every part is optional: when a version has changed
what a part relies on, that part is skipped and logged, and the window still opens.

  fonts     the window's font roles use abk_yt_<role> (registered in the skin by AB Tools: IBM Plex
            Sans Arabic, Arabic + Latin with real weights) instead of the skin's Latin-only fonts
  emoji     removed from titles, plots and headings - no skin font has them (they showed as boxes)
  bidi      facts lines ("Channel • 116K subscribers • 4 weeks ago • 172 likes") fenced with
            direction marks, so Arabic and Latin parts keep their own order
  layout    titles on two lines (Kodi cuts a right-to-left line at its start) and aligned right when
            they read right to left; the plot too
  counts    "views" / "watching" / "likes" in Arabic when Kodi is in Arabic ("43 ألف مشاهدة", not "43K مشاهدة")
  strings   (5.2.54) YouTube's own words in Arabic when Kodi is in Arabic - menus, context menus, dialogs, its
            settings: AB Tools' table (resources/youtube_tv/abk_yt_ar.json), each line used only while the installed
            YouTube still has that English text for that number; the same lines written as YouTube's Arabic
            strings.po (resource.language.ar_sa), which Kodi reads for YouTube's settings from the next start
  parser    (5.2.51) YouTube's tiles in Arabic ("43 ألف مشاهدة", "قبل 16 ساعة", "2.4 مليون مشترك") read as views,
            age and subscribers: YouTube's parser knew those words in English, German, French and Spanish only, so
            an Arabic tile lost its views and age

A YouTube version that has these fixes itself (tv/skin.py defines OWN_PREFIX) is left alone."""
import copy
import json
import os
import re
import types
import unicodedata
import xml.etree.ElementTree as ET

import xbmc
import xbmcgui
import xbmcvfs

VERSION = '7'
OWN_PREFIX = 'abk_yt_'
LRM = '‎'
RLM = '‏'
SEP = ' • '

_PICTO = re.compile('[\U0001F000-\U0001FAFF\U0001FC00-\U0001FFFF☀-➿⬀-⯿'
                    '︎️‍⃣\U000E0000-\U000E007F]')
_SPACES = re.compile(r'[ \t ]{2,}')
_COUNT = re.compile(r'^([0-9][0-9.,]*\s*[KMB]?)\s+(views|watching|likes)$', re.I)
_AR_COUNTS = {'views': '%s مشاهدة', 'watching': '%s يشاهدون الآن', 'likes': '%s إعجاب'}
_RTL_LANGS = ('ar', 'he', 'fa', 'ur')
_state = {'applied': False, 'ui_rtl': None}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[plugin.video.youtube] ABK TV fix: %s' % msg, level)


# ---- text -------------------------------------------------------------------------------------------

def clean(value):
    """`value` without emoji; spaces left behind are collapsed."""
    if not value or not isinstance(value, str):
        return value or ''
    text = _PICTO.sub('', value)
    if text == value:
        return value
    return '\n'.join(_SPACES.sub(' ', line).strip() for line in text.split('\n'))


def has_rtl(value):
    return any(unicodedata.bidirectional(ch) in ('R', 'AL') for ch in value or '')


def is_rtl(value):
    """True when the first letter with a direction is Arabic/Hebrew (how Kodi picks a line's direction)."""
    for ch in value or '':
        kind = unicodedata.bidirectional(ch)
        if kind in ('R', 'AL'):
            return True
        if kind == 'L':
            return False
    return False


def ui_rtl():
    if _state['ui_rtl'] is None:
        try:
            _state['ui_rtl'] = (xbmc.getLanguage(xbmc.ISO_639_1) or '').lower()[:2] in _RTL_LANGS
        except Exception:
            _state['ui_rtl'] = False
    return _state['ui_rtl']


_AR_UNITS = {'K': ' ألف', 'M': ' مليون', 'B': ' مليار'}


def _localize(part):
    if not ui_rtl():
        return part
    m = _COUNT.match(part.strip())
    if not m:
        return part
    number = m.group(1).strip()
    if number[-1:].upper() in _AR_UNITS:  # 43K -> 43 ألف, as YouTube's Arabic app writes it
        number = number[:-1].strip() + _AR_UNITS[number[-1:].upper()]
    return _AR_COUNTS[m.group(2).lower()] % number


def join(parts, rtl=None):
    """Facts joined with bullets, each kept in its own order (direction marks are never drawn)."""
    parts = [clean(p).strip() for p in parts if p]
    parts = [p for p in parts if p]
    if not any(has_rtl(p) for p in parts):
        return SEP.join(parts)
    if rtl is None:
        rtl = ui_rtl()
    fenced = [(RLM if has_rtl(p) else LRM) + p + (RLM if has_rtl(p) else LRM) for p in parts]
    return (RLM if rtl else LRM) + SEP.join(fenced)


def fix_facts(line, rtl=None):
    """One line of facts. A line already fenced (or with no bullets) is only cleaned."""
    if not line or LRM in line or RLM in line or SEP not in line:
        return clean(_localize(line) if line else line)
    return join([_localize(p) for p in line.split(SEP)], rtl)


def fix_plot(plot):
    """The info panel's text: its facts lines fenced, its description without emoji."""
    if not plot or not isinstance(plot, str):
        return plot or ''
    head, sep, body = plot.partition('\n\n')
    head = '\n'.join(fix_facts(line) for line in head.split('\n'))
    return head + sep + clean(body)


def plot_rtl(plot):
    head, sep, body = (plot or '').partition('\n\n')
    return is_rtl(body if sep and body.strip() else head)


# ---- list items -------------------------------------------------------------------------------------

_ITEM = None


def _item_class():
    """A ListItem that fixes its second line and plot whenever YouTube's code sets them - also when the
    window fills in a description later. None when this Kodi does not allow a ListItem subclass."""
    base = xbmcgui.ListItem

    class ABKItem(base):
        def setLabel2(self, label):  # noqa: N802 (Kodi API)
            base.setLabel2(self, fix_facts(label or '', rtl=False))

        def setProperty(self, key, value):  # noqa: N802 (Kodi API)
            if key == 'plot':
                value = fix_plot(value)
                base.setProperty(self, 'plot_rtl', '1' if plot_rtl(value) else '')
            base.setProperty(self, key, value)

    try:
        probe = ABKItem('x', '', '', True)
        probe.setProperty('plot', 'a')
        probe.setLabel2('b')
        return ABKItem
    except Exception as exc:
        _log('ListItem subclass not available (%s) - plots fixed when built only' % exc, xbmc.LOGWARNING)
        return None


def list_item(label='', label2='', path='', offscreen=False, **kwargs):
    label = clean(label)
    cls = _ITEM or xbmcgui.ListItem
    offscreen = kwargs.get('offscreen', offscreen)
    li = cls(label, '', path or kwargs.get('path', ''), offscreen)
    label2 = label2 or kwargs.get('label2', '')
    if label2:
        li.setLabel2(label2 if _ITEM else fix_facts(label2, rtl=False))
    if is_rtl(label):
        li.setProperty('rtl', '1')
    return li


def _fix_built(li):
    """For a Kodi without the subclass: fix what a tile builder set, once, right after it."""
    try:
        li.setLabel2(fix_facts(li.getLabel2() or '', rtl=False))
        plot = li.getProperty('plot')
        if plot:
            plot = fix_plot(plot)
            li.setProperty('plot', plot)
            li.setProperty('plot_rtl', '1' if plot_rtl(plot) else '')
    except Exception:
        pass
    return li


# ---- fonts ------------------------------------------------------------------------------------------

def _font_xml():
    skin_path = xbmcvfs.translatePath('special://skin/')
    root = ET.parse(os.path.join(skin_path, 'addon.xml')).getroot()
    for res in root.iter('res'):
        path = os.path.join(skin_path, res.get('folder', ''), 'Font.xml')
        if os.path.exists(path):
            return path
    return None


def own_font_names():
    path = _font_xml()
    if not path:
        return set()
    with open(path, 'rb') as handle:
        text = handle.read().decode('utf-8', 'replace')
    return set(re.findall(r'<name>\s*(%s\w+)\s*</name>' % OWN_PREFIX, text))


def _patch_fonts(skin):
    original = skin.current_fonts

    def current_fonts():
        picked = original()
        try:
            names = own_font_names()
            picked = dict(picked)
            for role in list(picked):
                if OWN_PREFIX + role in names:
                    picked[role] = OWN_PREFIX + role
        except Exception as exc:
            _log('fonts: %s' % exc, xbmc.LOGWARNING)
        return picked

    skin.current_fonts = current_fonts


# ---- layout -----------------------------------------------------------------------------------------

_LABEL_INFO = re.compile(r'^\$INFO\[(Container\(\d+\)\.)?ListItem\.Label\]$')
_PLOT_INFO = re.compile(r'^\$INFO\[(Container\(\d+\)\.)?ListItem\.Property\(plot\)\]$')


def _num(el, tag, default=None):
    node = el.find(tag)
    try:
        return int(float(node.text)) if node is not None and node.text else default
    except ValueError:
        return default


def _set(el, tag, value):
    node = el.find(tag)
    if node is None:
        node = ET.SubElement(el, tag)
    node.text = str(value)


def _and_visible(el, cond):
    node = el.find('visible')
    if node is None:
        ET.SubElement(el, 'visible').text = cond
    else:
        node.text = '[%s] + %s' % (node.text.strip(), cond)


def _twin(parent, el, prop):
    """`el` shown for left-to-right text; a copy aligned right shown for right-to-left text."""
    rtl = copy.deepcopy(el)
    _set(rtl, 'align', 'right')
    _and_visible(el, '!' + prop)
    _and_visible(rtl, prop)
    parent.insert(list(parent).index(el) + 1, rtl)


def transform(xml):
    """The rendered window XML with two-line, direction-aware titles and plot."""
    if 'Property(rtl)' in xml:  # the template does it itself
        return xml
    root = ET.fromstring(xml)
    parents = {child: parent for parent in root.iter() for child in parent}

    def ancestors(el):
        while el in parents:
            el = parents[el]
            yield el

    done = 0
    for el in list(root.iter('control')):
        label = (el.findtext('label') or '').strip()
        kind = el.get('type')
        if kind == 'label' and _LABEL_INFO.match(label):
            container = _LABEL_INFO.match(label).group(1) or ''
            layout = next((a for a in ancestors(el) if a.tag in ('itemlayout', 'focusedlayout')), None)
            if layout is not None:
                owner = next((a for a in ancestors(layout) if a.tag == 'control'), None)
                if owner is None or (owner.findtext('orientation') or '').strip() != 'horizontal':
                    continue  # the rail and other vertical lists keep one line
            if (el.findtext('align') or '').strip() == 'center':
                continue  # text tiles: centred and wrapped already
            for node in el.findall('scroll'):
                el.remove(node)
            _set(el, 'wrapmultiline', 'true')
            if layout is not None:
                top, height = _num(el, 'top', 0), _num(el, 'height', 36)
                meta = next((c for c in layout.iter('control')
                             if 'ListItem.Label2' in (c.findtext('label') or '')), None)
                layout_h = int(float(layout.get('height') or 0)) or None
                new_h = height * 2 - 6
                if meta is not None and layout_h:
                    meta_h = _num(meta, 'height', 32)
                    new_top = min(top - 8, layout_h - meta_h - new_h)
                    if new_top > _num(meta, 'top', 0) - new_h - 40:  # room under the picture
                        _set(el, 'top', new_top)
                        _set(el, 'height', new_h)
                        _set(el, 'aligny', 'top')
                        _set(meta, 'top', max(_num(meta, 'top', 0), new_top + new_h))
            _twin(parents[el], el, 'String.IsEqual(%sListItem.Property(rtl),1)' % container)
            done += 1
        elif kind == 'textbox' and _PLOT_INFO.match(label):
            container = _PLOT_INFO.match(label).group(1) or ''
            _twin(parents[el], el, 'String.IsEqual(%sListItem.Property(plot_rtl),1)' % container)
            done += 1
    if not done:
        return xml
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')


def _patch_layout(skin):
    original = skin.render

    def render(*args, **kwargs):
        xml = original(*args, **kwargs)
        try:
            return transform(xml)
        except Exception as exc:
            _log('layout: %s' % exc, xbmc.LOGWARNING)
            return xml

    skin.render = render


# ---- YouTube's words in Arabic ----------------------------------------------------------------------

AR_TABLE = 'special://home/addons/plugin.program.abukarimtools/resources/youtube_tv/abk_yt_ar.json'
AR_PO = os.path.join('resources', 'language', 'resource.language.ar_sa', 'strings.po')
EN_PO = os.path.join('resources', 'language', 'resource.language.en_gb', 'strings.po')
_PO_ENTRY = re.compile(r'msgctxt "#(\d+)"\s*\nmsgid "((?:[^"\\]|\\.)*)"')


def _kodi_arabic():
    try:
        return (xbmc.getLanguage(xbmc.ISO_639_1) or '').lower()[:2] == 'ar'
    except Exception:
        return False


def _po_text(value):
    return value.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def _patch_strings(kodi):
    """YouTube's strings in Arabic, checked against the English this YouTube has (a number reused for another text
    keeps its English); the checked lines also written as its Arabic strings.po for the screens Kodi draws itself."""
    if not _kodi_arabic():
        return 0
    with open(xbmcvfs.translatePath(AR_TABLE), encoding='utf-8') as handle:
        table = json.load(handle)['strings']
    root = xbmcvfs.translatePath(kodi.ADDON.getAddonInfo('path'))
    with open(os.path.join(root, EN_PO), encoding='utf-8') as handle:
        installed = dict(_PO_ENTRY.findall(handle.read()))
    good = {}
    for sid, pair in table.items():
        if installed.get(sid) == pair.get('en') and pair.get('ar'):
            good[int(sid)] = pair['ar']
    if not good:
        return 0
    original = kodi.string

    def string(string_id):
        return good.get(string_id) or original(string_id)
    kodi.string = string  # kodi.formatted and every page call kodi.string: they get the Arabic

    lines = ['# Kodi Media Center language file', '# Addon Name: YouTube', '# Addon id: plugin.video.youtube',
             '# Written by AB Tools (abk_tvfix) from its Arabic table, for the English of this YouTube version.',
             'msgid ""', 'msgstr ""', '"Project-Id-Version: plugin.video.youtube\\n"',
             '"MIME-Version: 1.0\\n"', '"Content-Type: text/plain; charset=UTF-8\\n"',
             '"Content-Transfer-Encoding: 8bit\\n"', '"Language: ar_SA\\n"',
             '"Plural-Forms: nplurals=6; plural=n==0 ? 0 : n==1 ? 1 : n==2 ? 2 : n%100>=3 && n%100<=10 ? 3 : '
             'n%100>=11 ? 4 : 5;\\n"', '']
    for sid in sorted(good):
        lines += ['msgctxt "#%d"' % sid, 'msgid "%s"' % installed[str(sid)], 'msgstr "%s"' % _po_text(good[sid]), '']
    text = '\n'.join(lines)
    target = os.path.join(root, AR_PO)
    try:
        with open(target, encoding='utf-8') as handle:
            same = handle.read() == text
    except OSError:
        same = False
    if not same:
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            temp = '%s.%d.tmp' % (target, os.getpid())
            with open(temp, 'w', encoding='utf-8') as handle:
                handle.write(text)
            os.replace(temp, target)
            _log('strings: Arabic strings.po written (%d lines) - Kodi reads it from its next start' % len(good))
        except OSError as exc:
            _log('strings: strings.po not written: %s' % exc, xbmc.LOGWARNING)
    return len(good)


# ---- Arabic counts in YouTube's parser ------------------------------------------------------------------

_AR_NUM = r'\d[\d.,]*\s*(?:ألف|آلاف|مليون|ملايين|مليار)?\s*'
_AR_VIEWS = _AR_NUM + r'(?:مشاهدة|مشاهدات|يشاهدون)|مشاهدة واحدة|لا توجد مشاهدات'
_AR_AGO = r'(?:^|\s)قبل\s+\S'
_AR_SUBS = _AR_NUM + r'مشترك'
_AR_WATCHING = r'يشاهدون'
_AR_COUNT_UNITS = {'ألف': 1e3, 'آلاف': 1e3, 'مليون': 1e6, 'ملايين': 1e6, 'مليار': 1e9}


def _patch_parser(parser):
    """Arabic alternatives added to YouTube's tile patterns (module globals, read at each call), and Arabic units to
    its counts. A version whose patterns already know Arabic is left alone."""
    names = ('_VIEWS', '_AGO', '_SUBS', '_WATCHING', '_COUNT', '_UNITS')
    if not all(hasattr(parser, n) for n in names):
        raise AttributeError('parser patterns not found')
    if parser._VIEWS.search('43 ألف مشاهدة'):
        return
    flags = re.I

    def widen(pattern, extra):
        return re.compile('(?:%s)|(?:%s)' % (pattern.pattern, extra), flags)

    parser._VIEWS = widen(parser._VIEWS, _AR_VIEWS)
    parser._AGO = widen(parser._AGO, _AR_AGO)
    parser._SUBS = widen(parser._SUBS, _AR_SUBS)
    parser._WATCHING = widen(parser._WATCHING, _AR_WATCHING)
    count = parser._COUNT.pattern
    if count.endswith(')?'):  # (\d[\d.,]*)\s*(units)? - add the Arabic units to the group of units
        units = '|'.join(_AR_COUNT_UNITS)
        parser._COUNT = re.compile(count[:count.rindex(')?')] + '|' + units + ')?', flags)
        parser._UNITS = dict(parser._UNITS, **_AR_COUNT_UNITS)


# ---- wiring -----------------------------------------------------------------------------------------

def _patch_items(items, router):
    global _ITEM
    _ITEM = _item_class()
    proxy = types.ModuleType('xbmcgui')
    proxy.__dict__.update(xbmcgui.__dict__)
    proxy.ListItem = list_item
    items.xbmcgui = proxy
    if _ITEM is None:
        for name in ('tile', 'rail_item'):
            fn = getattr(items, name, None)
            if fn:
                setattr(items, name, (lambda f: lambda *a, **k: _fix_built(f(*a, **k)))(fn))
        if hasattr(router, 'video_plot'):
            vp = router.video_plot
            router.video_plot = lambda *a, **k: fix_plot(vp(*a, **k))


def _patch_titles(window):
    # A subclass, not an assignment on TVWindow: Kodi 23 (Python 3.15) refuses that ("cannot modify read-only
    # attribute"). open_window imports window.TVWindow when it opens the window, so it gets this one.
    cls = window.TVWindow
    base = cls.setProperty

    def setProperty(self, key, value):  # noqa: N802 (Kodi API)
        if isinstance(key, str) and key.endswith('title'):
            value = clean(value)
        return base(self, key, value)

    modal = cls.doModal

    def doModal(self):  # noqa: N802 (Kodi API)
        # 5.2.70: every TV window stayed in Kodi's memory after it closed, with its tiles' list items and
        # their pictures (kodi.log 2026-12-23, AM9: "left several classes in memory" - WindowXML, Player,
        # up to 55 ListItems - each time; ReloadSkin cannot free them, only a restart). The window keeps
        # its PlayerWatcher, which keeps self._show_now_playing, i.e. the window: a cycle through Kodi's
        # own objects that Python cannot collect. Once the window is shut the watcher is no longer needed.
        try:
            return modal(self)
        finally:
            _release(self)

    window.TVWindow = type('TVWindow', (cls,), {'setProperty': setProperty, 'doModal': doModal,
                                                '__module__': cls.__module__, '__doc__': cls.__doc__})


def _release(win):
    """Break the window's references to itself once it is closed, so `del window` frees it."""
    try:
        watcher = win.__dict__.get('watcher')
        if watcher is not None:
            for name in ('changed',):
                if name in watcher.__dict__:
                    watcher.__dict__[name] = _noop
        lists = win.__dict__.get('_abk_rtl_lists')
        if isinstance(lists, dict):
            lists.clear()
    except Exception as exc:
        _log('release: %s' % exc, xbmc.LOGDEBUG)


def _noop(*_args, **_kwargs):
    return None


def _patch_save_json(kodi):
    """kodi.save_json wrote every file through one fixed '<name>.tmp': two threads saving the same
    file at once (the TV window's describe threads with descriptions.json) shared it, and the second
    os.replace() failed with FileNotFoundError. Same behaviour, but a temp name per process + thread
    and one lock per process, so a save can never lose its temp file to another."""
    if getattr(kodi.save_json, '_abk', False):
        return
    import json
    import threading
    profile, ensure_dir = kodi.PROFILE, kodi._ensure_dir   # missing in a changed version -> part skipped
    lock = threading.Lock()

    def save_json(name, data):
        ensure_dir(profile)
        path = os.path.join(profile, name)
        tmp = '%s.%d.%d.tmp' % (path, os.getpid(), threading.get_ident())
        with lock:
            try:
                with open(tmp, 'w', encoding='utf-8') as handle:
                    json.dump(data, handle)
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass

    save_json._abk = True
    save_json.__doc__ = kodi.save_json.__doc__
    kodi.save_json = save_json


def apply():
    if _state['applied']:
        return
    _state['applied'] = True
    import importlib
    tv = __name__.rpartition('.')[0]
    yt = tv.rpartition('.')[0]
    # 5.2.19: independent of the window fixes below (runs even on a YouTube that has those itself)
    try:
        _patch_save_json(importlib.import_module(yt + '.kodi'))
        _log('jsonsave: safe temp files')
    except Exception as exc:
        _log('jsonsave skipped: %s' % exc, xbmc.LOGWARNING)
    # 5.2.54: YouTube's own words in Arabic
    try:
        count = _patch_strings(importlib.import_module(yt + '.kodi'))
        if count:
            _log('strings: %d in Arabic' % count)
    except Exception as exc:
        _log('strings skipped: %s' % exc, xbmc.LOGWARNING)
    # 5.2.51: Arabic views, age and subscribers on YouTube's tiles
    try:
        _patch_parser(importlib.import_module(yt + '.parser'))
        _log('parser: Arabic counts')
    except Exception as exc:
        _log('parser skipped: %s' % exc, xbmc.LOGWARNING)
    try:
        skin = importlib.import_module(tv + '.skin')
    except Exception as exc:
        _log('no tv.skin (%s) - nothing done' % exc, xbmc.LOGWARNING)
        return
    if hasattr(skin, 'OWN_PREFIX'):
        _log('this YouTube version has the fixes itself - nothing done')
        return
    parts = []
    for name, fn, mods in (('fonts', _patch_fonts, ('.skin',)),
                           ('layout', _patch_layout, ('.skin',)),
                           ('items', _patch_items, ('.items', '..router')),
                           ('titles', _patch_titles, ('.window',))):
        try:
            args = [importlib.import_module((yt + m[1:]) if m.startswith('..') else (tv + m)) for m in mods]
            fn(*args)
            parts.append(name)
        except Exception as exc:
            _log('%s skipped: %s' % (name, exc), xbmc.LOGWARNING)
    _log('v%s applied: %s' % (VERSION, ', '.join(parts) or 'nothing'))


def wrap(open_window):
    """tv.open_window with the fixes applied first (once)."""
    def opened(*args, **kwargs):
        try:
            apply()
        except Exception as exc:
            _log('not applied: %s' % exc, xbmc.LOGWARNING)
        # 5.2.4: AB Tools' YouTube TV look (colours, tiles, previews), injected beside this file
        try:
            from . import abk_tvlook
            abk_tvlook.apply()
        except ImportError:
            pass
        except Exception as exc:
            _log('TV look not applied: %s' % exc, xbmc.LOGWARNING)
        try:
            return open_window(*args, **kwargs)
        finally:
            # 5.2.70: what the closed windows still left in cycles, while this interpreter is alive
            import gc
            freed = gc.collect()
            if freed:
                _log('memory: %d objects freed after the TV window' % freed, xbmc.LOGDEBUG)
    opened.__doc__ = open_window.__doc__
    return opened
