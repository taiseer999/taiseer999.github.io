# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
addon_tabs.py - ABUKARIM TOOLS (4.12.81)

Mods > Tabs: "AF3: YouTube Tab" and "AF3: Dex Hub Tab" - an Arctic Fuse 3
top-menu tab of its OWN that shows an add-on's full interface:

  youtube  plugin.video.youtube 8.x TV interface   RunScript(plugin.video.youtube)
  dexhub   plugin.video.dexhub Home windows         RunPlugin(...?action=home_ui)

Both interfaces are windows (WindowXML doModal), not listings, so they can
never be a hub widget. Set as one (plugin://plugin.video.youtube/tv) the tab
stayed empty and each widget load ended in ReplaceWindow(Home) - kodi.log
2026-11-30 "GetDirectory - Error getting plugin://plugin.video.youtube/tv".

1. AF3 accepts new hubs (skin patch, re-applied by the patcher after every
   AF3 update). AF3 3.5.x builds its top menu from skinvariables'
   "hubs" menu, but only knows the windows 1101-1109 in a few files. Two
   hub windows are added next to 1109:
       1975  YouTube   slot 75
       1976  Dex Hub   slot 76
   (slots 75/76: the control ids 7075/8075/6175/3175 are free in AF3)
     1080i/Custom_197x_Hub.xml          copy of Custom_1109_Hub.xml
     1080i/Includes_Hubs.xml            Hub_Onload_Window for each
     1080i/Includes_Overlay.xml         Overlay_WidgetContainer values
     1080i/Home.xml                     TMDbHelper.UseLocalWindowIDs
     1080i/Custom_1181/1182/1198_*.xml  "a hub is on show" conditions
     shortcuts/generator/data/base/home_widgets.xml / home_submenu.xml
                                        the 197xwidgets / 197xsubmenu lists
     shortcuts/generator/data/base/home_hubs.xml
                                        menu positions 8 and 9 (AF3 shows
                                        hubs at positions 0-7 only)
   Every piece sits between <!--abk-tabs:begin--> / :end comments or is the
   exact condition text INS, so it comes out exactly; the originals are kept
   in addon_data/plugin.program.abukarimtools/abk_tabs_backup/.
2. The tab itself: an entry in the user's hubs menu (skinvariables nodes,
   skinvariables-shortcut-hubs.json) with the add-on's name, icon and
   click action; HomeSwitcher.197x.Type Custom,
   Mode Standard.
3. The engine thread (started by the service): reaching the tab opens the
   add-on's interface; leaving it with Back returns to the tab you came from.
   Edge-triggered - it opens once per arrival, never on its own return.

Saved to addon_data addon_tabs.json {"youtube": true, "dexhub": false,
"arablite": false, "delay": "quick" | "wait"} - quick opens after 0.35 s on
the tab, wait after 4 s (so passing over a tab to the next one opens
nothing); the same for every tab.

4.12.152: HUB_APPS - an add-on that takes over one of AF3's OWN hubs instead
of a new 197x window. "arablite": the Arabic Section (1109, arabic_hub.py)
opens plugin.video.arablite's home interface. No skin patch (1109 exists);
only the engine (3.) and the hub's menu entry / widgets (arabic_hub).
ArabLite's interface lives in the Videos window: its root listing opens the
home WindowXML over it, and its lists open in Videos too, so "open" is the
python window OR Videos showing an ArabLite path.
"""
import hashlib
import json
import os
import re
import shutil
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
AF3_ID = 'skin.arctic.fuse.3'
TAG = '[AbukarimTools AddonTabs]'

APPS = {
    'youtube': {
        'addon': 'plugin.video.youtube',
        'window': '1975', 'slot': '75',
        'label': ('YouTube', 'يوتيوب'),
        'icon': 'special://skin/extras/icons/youtube.png',
        'launch': 'RunScript(plugin.video.youtube)',
        'open_wait': 10.0,
        # hub widgets that can only fail (a window, not a listing)
        'dead_widget': re.compile(r'^plugin://plugin\.video\.youtube/tv/?(?:\?.*)?$', re.I),
        'label_id': 32403,
    },
    'dexhub': {
        'addon': 'plugin.video.dexhub',
        'window': '1976', 'slot': '76',
        'label': ('Dex Hub', 'Dex Hub'),
        'icon': 'special://home/addons/plugin.video.dexhub/resources/media/af3/dexhub_section.png',
        'launch': 'RunPlugin(plugin://plugin.video.dexhub/?action=home_ui)',
        'open_wait': 20.0,      # Dex Hub may show its first-run setup first
        'dead_widget': re.compile(r'^plugin://plugin\.video\.dexhub/?\?(?:.*&)?action=home_ui(?:&.*)?$', re.I),
        'label_id': 32411,
    },
}
ORDER = ('youtube', 'dexhub')

# 4.12.152: add-ons opened from one of AF3's own hubs (no 197x window, no skin
# patch) - same engine, same open delay as the tabs above
HUB_APPS = {
    'arablite': {
        'addon': 'plugin.video.arablite',
        'window': '1109', 'slot': '09',
        'label': ('ArabLite', 'ArabLite'),
        'launch': 'ActivateWindow(Videos,plugin://plugin.video.arablite/,return)',
        'open_wait': 25.0,      # first run fetches the source manifests
    },
}
# 5.4.0: cinema_home.py - only while AB Cinema is the home: its Skin settings tab
HUB_APPS['skinset'] = {
    'addon': AF3_ID, 'window': '1103', 'slot': '03', 'label': ('Skin settings', 'إعدادات السكن'),
    'launch': 'ActivateWindow(skinsettings)', 'open_wait': 10.0, 'grace': 0.3,
}
HUB_ORDER = ('arablite', 'skinset')
WINDOWS = tuple(APPS[a]['window'] for a in ORDER)
APP_OF = dict((APPS[a]['window'], a) for a in ORDER)

_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
PROFILE = os.path.join(_DATA, 'plugin.program.abukarimtools')
CONFIG = os.path.join(PROFILE, 'addon_tabs.json')
OLD_CONFIG = os.path.join(PROFILE, 'youtube_tab.json')       # 4.12.81 test build
BACKUP = os.path.join(PROFILE, 'abk_tabs_backup')
NODES = os.path.join(_DATA, 'script.skinvariables', 'nodes', AF3_ID)
HUBS_FILE = os.path.join(NODES, 'skinvariables-shortcut-hubs.json')

# skin patch markers
BEGIN = '<!--abk-tabs:begin-->'
END = '<!--abk-tabs:end-->'
MARK = '<!-- abk-tabs hub window -->'
_CHUNK = re.compile(re.escape(BEGIN) + '.*?' + re.escape(END), re.S)
INS = ''.join(' | Window.IsVisible(%s)' % w for w in WINDOWS)
TMDBH_INS = ''.join('|1%s' % w for w in WINDOWS)
POS_EXTRA = '89'
THE_HUB = '1109'

WINDOW_HOME = 10000
WINDOW_VIDEOS = 10025
PY_FIRST, PY_LAST = 13000, 13099          # Kodi's python window ids
POLL = 0.15
CLOSE_GRACE = 2.5      # 5.2.59: seconds an opened add-on must stay closed before the tab goes back
SETTLE = 0.35                              # "quick": on the tab this long, then open
SETTLE_WAIT = 4.0                          # "wait": 4.12.85, both tabs (2 s until 4.12.144)
DELAYS = ('quick', 'wait')

_WORKER = {'thread': None}
_LOCK = threading.Lock()


class PatchError(Exception):
    pass


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('%s %s' % (TAG, msg), level)


def _arabic():
    try:
        return xbmc.getLanguage(xbmc.ISO_639_1) == 'ar'
    except Exception:
        return False


def _app(app):
    return APPS.get(app) or HUB_APPS[app]


def label(app):
    en, ar = _app(app)['label']
    return ar if _arabic() else en


# ───────────────────────── config ─────────────────────────

def load_config():
    cfg = dict((a, False) for a in ORDER + HUB_ORDER)
    try:
        with open(CONFIG, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            for a in ORDER + HUB_ORDER:
                cfg[a] = bool(data.get(a))
            if data.get('delay') in DELAYS:
                cfg['delay'] = data['delay']
    except Exception:
        pass
    cfg.setdefault('delay', 'quick')
    return cfg


def _engine_config():
    """What the engine watches. While AB Cinema is the home the tabs of this page are not in the menu."""
    cfg = load_config()
    try:
        from resources.lib import cinema_home
        on = cinema_home.is_on()
    except Exception:
        on = False
    if on:
        cfg.update({a: False for a in ORDER + HUB_ORDER})
    cfg['skinset'] = on
    return cfg


def _any_on(cfg):
    """A 197x tab is on: the AF3 skin patch is needed."""
    return any(cfg.get(a) for a in ORDER)


def _engine_on(cfg):
    """Anything for the engine to watch: a 197x tab or a hub add-on."""
    return _any_on(cfg) or any(cfg.get(a) for a in HUB_ORDER)


def _tab_of(cur, cfg):
    """The enabled add-on whose tab window is cur, or None."""
    w = str(cur - WINDOW_HOME)
    app = APP_OF.get(w)
    if app:
        return app if cfg.get(app) else None
    for a in HUB_ORDER:
        if cfg.get(a) and HUB_APPS[a]['window'] == w:
            return a
    return None


def settle_time(cfg):
    return SETTLE_WAIT if cfg.get('delay') == 'wait' else SETTLE


def _save_config(cfg):
    try:
        os.makedirs(PROFILE, exist_ok=True)
        tmp = CONFIG + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=1)
        os.replace(tmp, CONFIG)
        return True
    except Exception as e:
        _log('config not saved: %s' % e, xbmc.LOGWARNING)
        return False


def installed(app):
    try:
        xbmcaddon.Addon(_app(app)['addon'])
        return True
    except Exception:
        return False


# ───────────────────────── 1. the AF3 patch ─────────────────────────

def _skin_root():
    p = xbmcvfs.translatePath('special://home/addons/%s/' % AF3_ID)
    return p if os.path.isdir(p) else None


def _read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def _write(path, text):
    tmp = path + '.abk_tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def _sha(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def _after(text, pattern, make, need=None):
    """`text` with BEGIN + make(block) + END after every block matching
    `pattern`. PatchError when nothing matched and `need` names it."""
    out, pos, count = [], 0, 0
    for found in re.finditer(pattern, text, re.S):
        block = found.group(0)
        line = text.rfind('\n', 0, found.start())
        indent = text[line + 1:found.start()] if line >= 0 else ''
        if indent.strip():
            indent = ''
        out.append(text[pos:found.end()])
        out.append(BEGIN + ''.join('\n' + indent + piece for piece in make(block)) + END)
        pos = found.end()
        count += 1
    out.append(text[pos:])
    if need and not count:
        raise PatchError('%s is not as expected' % need)
    return ''.join(out)


def _each(block):
    return [block.replace(THE_HUB, w) for w in WINDOWS]


def _ins_after_1109(text, need=None):
    """' | Window.IsVisible(1975) | ...' after every Window.IsVisible(1109)."""
    new, n = re.subn(r'Window\.IsVisible\(1109\)', 'Window.IsVisible(1109)' + INS, text)
    if need and not n:
        raise PatchError('%s is not as expected' % need)
    return new


def _e_hubs(text):
    return _after(text, r'<include content="Hub_Onload_Window">\s*<param name="window">1109</param>\s*</include>',
                  _each, "the hubs' onload")


def _e_overlay(text):
    return _after(text, r'<value condition="Window\.IsVisible\(11109\)">[^\n]*?</value>',
                  lambda b: [b.replace('11109', '1' + w) for w in WINDOWS])


def _e_home(text):
    new, n = re.subn(r'(UseLocalWindowIDs,[0-9|]*\b11109)', r'\g<1>' + TMDBH_INS, text)
    if not n:
        raise PatchError("TMDb Helper's window list is not as expected")
    return new


def _e_submenu(text):
    text = _after(text, r'<onload condition="Window\.IsVisible\(1109\)">SetFocus\(7009\)</onload>',
                  lambda b: ['<onload condition="Window.IsVisible(%s)">SetFocus(70%s)</onload>'
                             % (APPS[a]['window'], APPS[a]['slot']) for a in ORDER])
    return _ins_after_1109(text, 'the submenu dialog')


def _e_visible(text):
    return _ins_after_1109(text, 'a hub condition')


def _e_lists(name):
    def edit(text):
        return _after(text, r'<list name="1109%s">\s*<value name="window_id">1109</value>\s*</list>' % name,
                      _each, 'the %s lists' % name)
    return edit


def _e_positions(text):
    """AF3 shows hubs at menu positions 0-7 only: add 8 and 9 (the new tabs
    go at the end of the hubs menu) to the right side and to "all"."""
    def fix(m):
        if '8' in m.group(2) or '9' in m.group(2):
            return m.group(0)
        return m.group(1) + m.group(2) + POS_EXTRA + m.group(3)
    new, n = re.subn(r'(<list name="(?:right|all)">\s*<value name="positions">)([0-9]+)(</value>)', fix, text)
    if n != 2:
        raise PatchError('the hub positions are not as expected')
    return new


# (file, required, edit). home_hubs.xml has no markers (skinvariables reads the
# value text); it is put back from the backup / by its own undo.
EDITS = (
    ('1080i/Includes_Hubs.xml', True, _e_hubs),
    ('shortcuts/generator/data/base/home_widgets.xml', True, _e_lists('widgets')),
    ('shortcuts/generator/data/base/home_submenu.xml', False, _e_lists('submenu')),
    ('shortcuts/generator/data/base/home_hubs.xml', True, _e_positions),
    ('1080i/Home.xml', False, _e_home),
    ('1080i/Includes_Overlay.xml', False, _e_overlay),
    ('1080i/Custom_1181_Dialog_Submenu.xml', False, _e_submenu),
    ('1080i/Custom_1182_Dialog_Topmenu_Overlay.xml', False, _e_visible),
    ('1080i/Custom_1198_Dialog_Startup.xml', False, _e_visible),
)
SOURCE_WINDOW = '1080i/Custom_1109_Hub.xml'


def _window_rel(window):
    return '1080i/Custom_%s_Hub.xml' % window


def _patched(rel, text):
    if rel.endswith('home_hubs.xml'):
        return bool(re.search(r'<list name="right">\s*<value name="positions">[0-9]*89</value>', text))
    return BEGIN in text or INS in text or TMDBH_INS in text


def _unpatch(rel, text):
    if rel.endswith('home_hubs.xml'):
        return re.sub(r'(<list name="(?:right|all)">\s*<value name="positions">[0-9]*?)89(</value>)',
                      r'\1\2', text)
    return _CHUNK.sub('', text).replace(INS, '').replace(TMDBH_INS, '')


def _check_xml(rel, old, new):
    import xml.etree.ElementTree as ET
    try:
        ET.fromstring(old.encode('utf-8'))
    except Exception:
        return
    try:
        ET.fromstring(new.encode('utf-8'))
    except Exception as e:
        raise PatchError('%s would not be valid XML (%s)' % (rel, e))


def skin_status():
    """'in' / 'ready' / 'no:<why>' / 'none' (AF3 not installed)."""
    root = _skin_root()
    if not root:
        return 'none'
    try:
        if _patched(EDITS[0][0], _read(os.path.join(root, *EDITS[0][0].split('/')))) and all(
                os.path.exists(os.path.join(root, *_window_rel(w).split('/'))) for w in WINDOWS):
            return 'in'
        _plan(root)
        return 'ready'
    except PatchError as e:
        return 'no:%s' % e
    except Exception as e:
        return 'no:%s' % e


def _plan(root):
    texts, skipped = {}, []
    for rel, required, edit in EDITS:
        path = os.path.join(root, *rel.split('/'))
        try:
            old = _read(path)
        except Exception:
            if required:
                raise PatchError('%s is missing' % rel)
            skipped.append('%s: missing' % rel)
            continue
        if _patched(rel, old):
            continue
        try:
            new = edit(old)
            _check_xml(rel, old, new)
            if _unpatch(rel, new) != old:
                raise PatchError('%s: the change would not come out exactly' % rel)
        except PatchError as e:
            if required:
                raise
            skipped.append('%s: %s' % (rel, e))
            continue
        if new != old:
            texts[rel] = (old, new)
    try:
        source = _read(os.path.join(root, *SOURCE_WINDOW.split('/')))
    except Exception:
        raise PatchError('%s is missing' % SOURCE_WINDOW)
    if 'Hub_Configurable_Window' not in source or 'id="1109"' not in source:
        raise PatchError("the skin's hub window 1109 is not as expected")
    windows = {}
    for w in WINDOWS:
        rel = _window_rel(w)
        dest = os.path.join(root, *rel.split('/'))
        text = source.replace(THE_HUB, w)
        head = text.find('?>')
        text = (text[:head + 2] + '\n' + MARK + text[head + 2:]) if head >= 0 else MARK + '\n' + text
        if os.path.exists(dest):
            cur = _read(dest)
            if MARK not in cur:
                raise PatchError('the skin has a %s of its own' % rel)
            if cur == text:
                continue
        _check_xml(rel, source, text)
        windows[rel] = text
    return texts, windows, skipped


def skin_apply():
    """Put the new hubs into AF3. (ok, msg, wrote) like the patcher's other
    entries; never raises."""
    with _LOCK:
        try:
            root = _skin_root()
            if not root:
                return True, '[%s] not installed - add-on tabs skipped.' % AF3_ID, False
            texts, windows, skipped = _plan(root)
            if not texts and not windows:
                return True, '[%s] Add-on tab hubs %s already in place.' % (AF3_ID, '/'.join(WINDOWS)), False
            for rel, text in windows.items():
                _write(os.path.join(root, *rel.split('/')), text)
            for rel, (old, new) in texts.items():
                keep = os.path.join(BACKUP, *rel.split('/'))
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                _write(keep, old)
                _write(os.path.join(root, *rel.split('/')), new)
            msg = '[%s] Patched OK: add-on tab hubs %s (%s)%s' % (
                AF3_ID, '/'.join(WINDOWS), ', '.join(sorted(list(texts) + list(windows))),
                ('; skipped: %s' % '; '.join(skipped)) if skipped else '')
            _log(msg)
            return True, msg, True
        except PatchError as e:
            return False, '[%s] add-on tab hubs not added: %s' % (AF3_ID, e), False
        except Exception as e:
            return False, '[%s] add-on tab hubs failed: %s' % (AF3_ID, e), False


def skin_revert():
    """Take the hubs out of AF3 again. Returns files changed."""
    with _LOCK:
        root = _skin_root()
        if not root:
            return 0
        n = 0
        for rel, _req, _edit in EDITS:
            path = os.path.join(root, *rel.split('/'))
            try:
                text = _read(path)
            except Exception:
                continue
            if not _patched(rel, text):
                continue
            _write(path, _unpatch(rel, text))
            n += 1
        for w in WINDOWS:
            path = os.path.join(root, *_window_rel(w).split('/'))
            try:
                if os.path.exists(path) and MARK in _read(path):
                    os.remove(path)
                    n += 1
            except Exception as e:
                _log('%s not removed: %s' % (path, e), xbmc.LOGWARNING)
        shutil.rmtree(BACKUP, ignore_errors=True)
        _log('add-on tab hubs taken out of AF3 (%d file(s))' % n)
        return n


# ───────────────────────── 2. the tab in the hubs menu ─────────────────────────

def _read_list(path):
    try:
        text = _read(path)
        data = json.loads(text)
        return (data, text) if isinstance(data, list) else (None, text)
    except Exception:
        return None, None


def _write_list(path, data, before):
    # compared as data, not text: skinvariables saves the menus in its own
    # layout, so a text compare rewrote (and rebuilt AF3) on every boot
    # (kodi.log 2026-11-30 08:33:44 "boot: written")
    try:
        if before is not None and json.loads(before) == data:
            return False
    except Exception:
        pass
    text = json.dumps(data, ensure_ascii=False, indent=4)
    if text == before:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write(path, text)
    return True


def _hubs_data():
    data, before = _read_list(HUBS_FILE)
    if data is None:
        # never edited: start from the skin's own menu
        root = _skin_root()
        if root:
            data, _ = _read_list(os.path.join(root, 'shortcuts', 'skinvariables-shortcut-hubs.json'))
        before = None
    return data, before


def _entry(app):
    a = APPS[app]
    return {'label': label(app), 'icon': a['icon'], 'path': a['launch'], 'target': '',
            'window': a['window'], 'slot': a['slot'], 'disabled': ''}


def _sync_menu(cfg):
    """Hubs menu = the user's hubs + one entry per enabled tab. A tab already
    in the menu stays where it is (5.2.10: New Look has Dex Hub before
    Add-ons - the boot sync moved it back to the end); a new one goes at the
    end. True when written."""
    data, before = _hubs_data()
    if data is None:
        raise PatchError('the AF3 hubs menu was not found')
    others = [it for it in data if not (isinstance(it, dict) and str(it.get('window')) in WINDOWS)]
    want = [a for a in ORDER if cfg.get(a)]
    if len(others) + len(want) > 10:
        raise PatchError('the hubs menu has %d entries - no room for a new tab' % len(others))

    def _fixed(a, prev):
        e = _entry(a)
        if prev:
            # kept as the user / AF3's editor left it (name, icon, extra keys);
            # only what the tab needs to work is put back
            e = dict(prev, path=e['path'], target=e['target'], window=e['window'],
                     slot=e['slot'], disabled='')
            e.pop('guid', None)
        return e

    keep, placed = [], set()
    for it in data:
        w = str(it.get('window')) if isinstance(it, dict) else None
        if w in WINDOWS:
            a = APP_OF[w]
            if a in want and a not in placed:
                keep.append(_fixed(a, it))
                placed.add(a)
            continue
        keep.append(it)
    for a in want:
        if a not in placed:
            keep.append(_fixed(a, None))
    return _write_list(HUBS_FILE, keep, before)


def _drop_dead_widgets():
    """Remove hub widgets that open an interface instead of listing (they
    only ever failed and sent Kodi to Home). Returns how many went."""
    total = 0
    try:
        names = [n for n in os.listdir(NODES) if n.endswith('widgets.json')]
    except Exception:
        return 0
    for name in names:
        path = os.path.join(NODES, name)
        data, before = _read_list(path)
        if not data:
            continue
        gone = [0]

        def walk(lst):
            out = []
            for it in lst:
                p = str(it.get('path') or '').strip() if isinstance(it, dict) else ''
                if p and any(APPS[a]['dead_widget'].match(p) for a in ORDER):
                    gone[0] += 1
                    continue
                if isinstance(it, dict) and isinstance(it.get('widgets'), list):
                    it['widgets'] = walk(it['widgets'])
                out.append(it)
            return out

        data = walk(data)
        if gone[0]:
            _write_list(path, data, before)
            _log('%s: removed %d widget(s) that open an add-on window' % (name, gone[0]))
            total += gone[0]
    return total


def _skin_strings(cfg):
    if xbmc.getSkinDir() != AF3_ID:
        return
    for a in ORDER:
        if cfg.get(a):
            w = APPS[a]['window']
            if not xbmc.getInfoLabel('Skin.String(HomeSwitcher.%s.Type)' % w):
                xbmc.executebuiltin('Skin.SetString(HomeSwitcher.%s.Type,Custom)' % w)
            if not xbmc.getInfoLabel('Skin.String(HomeSwitcher.%s.Mode)' % w):
                xbmc.executebuiltin('Skin.SetString(HomeSwitcher.%s.Mode,Standard)' % w)


def _migrate_old():
    """4.12.81 test build: YouTube took one of the user's hubs. Give that hub
    back (skin default name / icon / action; hidden when it has no widgets)
    and turn the YouTube tab on instead."""
    try:
        with open(OLD_CONFIG, 'r', encoding='utf-8') as f:
            old = json.load(f)
    except Exception:
        return None
    try:
        os.remove(OLD_CONFIG)
    except Exception:
        pass
    if not isinstance(old, dict) or not old.get('enabled'):
        return None
    win = str(old.get('window') or '')
    data, before = _read_list(HUBS_FILE)
    root = _skin_root()
    default, _ = _read_list(os.path.join(root, 'shortcuts', 'skinvariables-shortcut-hubs.json')) if root else (None, None)
    dflt = next((d for d in default or [] if isinstance(d, dict) and str(d.get('window')) == win), {})
    for it in data or []:
        if isinstance(it, dict) and str(it.get('window')) == win and 'plugin.video.youtube' in str(it.get('path')):
            it['label'] = dflt.get('label', it.get('label'))
            it['icon'] = dflt.get('icon', it.get('icon'))
            it['path'], it['target'] = dflt.get('path', ''), dflt.get('target', '')
            wdata, _ = _read_list(os.path.join(NODES, 'skinvariables-shortcut-%swidgets.json' % win))
            if not wdata:
                it['disabled'] = 'True'
            _write_list(HUBS_FILE, data, before)
            _log('hub %s given back (YouTube moves to its own tab %s)' % (win, APPS['youtube']['window']))
            break
    return 'youtube'


def _rebuild():
    try:
        from resources.lib import skin_rebuild
        skin_rebuild.force(AF3_ID)
    except Exception as e:
        _log('AF3 rebuild failed: %s' % e, xbmc.LOGWARNING)


def sync(cfg=None, rebuild=True):
    """Make skin + menu match the config. Returns (ok, message)."""
    cfg = cfg or load_config()
    wrote = False
    if _any_on(cfg):
        ok, msg, w = skin_apply()
        if not ok:
            return False, msg
        wrote = wrote or w
    try:
        wrote = _sync_menu(cfg) or wrote
    except PatchError as e:
        return False, str(e)
    wrote = bool(_drop_dead_widgets()) or wrote
    if not _any_on(cfg) and skin_status() == 'in':
        wrote = bool(skin_revert()) or wrote
    _skin_strings(cfg)
    if wrote and rebuild:
        _rebuild()
    return True, 'written' if wrote else 'unchanged'


def ensure():
    """Boot: old test config, then skin + menu back in line. No dialogs."""
    try:
        app = _migrate_old()
        cfg = load_config()
        if app and not cfg.get(app):
            cfg[app] = True
            _save_config(cfg)
        if not _any_on(cfg):
            return False
        ok, msg = sync(cfg)
        _log('boot: %s' % msg, xbmc.LOGINFO if ok else xbmc.LOGWARNING)
        return ok
    except Exception as e:
        _log('ensure failed: %s' % e, xbmc.LOGWARNING)
        return False


def patcher_entry():
    """For patcher.apply_set: after an AF3 update, the hubs back in the skin
    (only while a tab is on). (ok, msg, wrote)."""
    cfg = load_config()
    if not _any_on(cfg):
        return True, '[%s] add-on tabs off - nothing to do.' % AF3_ID, False
    return skin_apply()


# ───────────────────────── Mods entries ─────────────────────────

def is_on(app):
    return bool(load_config().get(app))


def run(app):
    dialog = xbmcgui.Dialog()
    a = APPS[app]
    name = label(app)
    if not installed(app):
        dialog.ok(TITLE, T(32405) % (name, a['addon']))
        return
    if not _skin_root():
        dialog.ok(TITLE, T(32406))
        return
    cfg = load_config()
    from resources.lib import toggle_ui
    # 4.12.85: rows 2/3 - how the tab opens; one setting for both tabs
    wait = cfg['delay'] == 'wait'
    rows = [toggle_ui.item(T(32407) % name, True, ''), toggle_ui.item(T(32408) % name, False, ''),
            toggle_ui.item(T(32418), not wait, T(32420)), toggle_ui.item(T(32419), wait, T(32420))]
    choice = dialog.select(T(a['label_id']), rows, preselect=1 if cfg[app] else 0, useDetails=True)
    if choice < 0:
        return
    if choice >= 2:
        cfg['delay'] = DELAYS[choice - 2]
        _save_config(cfg)
        _log('tabs open: %s (%.2fs)' % (cfg['delay'], settle_time(cfg)))
        dialog.notification(TITLE, T(32418 if cfg['delay'] == 'quick' else 32419),
                            xbmcgui.NOTIFICATION_INFO, 2500)
        return
    want = choice == 0
    if want == cfg[app] and not want:
        return
    if want and skin_status().startswith('no:'):
        why = skin_status()[3:]
        _log('AF3 cannot take the new hub: %s' % why, xbmc.LOGWARNING)
        dialog.ok(TITLE, T(32409) % why)
        return
    cfg[app] = want
    _save_config(cfg)
    ok, msg = sync(cfg)
    _log('%s %s: %s' % (app, 'on' if want else 'off', msg), xbmc.LOGINFO if ok else xbmc.LOGWARNING)
    if not ok:
        dialog.ok(TITLE, T(32409) % msg)
        return
    dialog.notification(TITLE, (T(32410) if want else T(32412)) % name, xbmcgui.NOTIFICATION_INFO, 3000)


# ───────────────────────── 3. the engine ─────────────────────────

def _cur():
    try:
        return xbmcgui.getCurrentWindowId()
    except Exception:
        return 0


def _modal():
    return xbmc.getCondVisibility('System.HasModalDialog | Window.IsActive(busydialog) | '
                                  'Window.IsActive(busydialognocancel)')


_last_play = [0.0]


def _player_busy():
    """5.2.59: a video is playing, or ended in the last few seconds (its add-on is putting its own window
    back then)."""
    try:
        if xbmc.Player().isPlaying():
            _last_play[0] = time.time()
            return True
    except Exception:
        pass
    return time.time() - _last_play[0] < 4.0


def _is_open(app, cur):
    if PY_FIRST <= cur <= PY_LAST:
        return True
    if xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(visualisation)'):
        return True
    if app == 'skinset':
        return not _is_tabwin(cur)
    if app == 'youtube':
        return xbmc.getCondVisibility('Window.IsActive(youtube-tv.xml)')
    if app == 'dexhub':
        try:
            alive = float(xbmc.getInfoLabel('Window(Home).Property(dexhub.homeui.alive)') or 0)
        except ValueError:
            alive = 0
        return alive and time.time() - alive < 5.0
    if app == 'arablite':
        if xbmc.getInfoLabel('Window(Home).Property(arablite.home.open)') == 'true':
            return True
        if cur == WINDOW_VIDEOS:  # its root (loading, under the home window) or one of its lists
            return 'plugin.video.arablite' in xbmc.getInfoLabel('Container.FolderPath') or \
                xbmc.getInfoLabel('Container.PluginName') == 'plugin.video.arablite' or \
                xbmc.getCondVisibility('Container.IsUpdating')
    return False


def _is_tabwin(cur):
    return cur == WINDOW_HOME or WINDOW_HOME + 1101 <= cur <= WINDOW_HOME + 1109 or \
        str(cur - WINDOW_HOME) in APP_OF


def _back_target(prev):
    if prev == WINDOW_HOME or not _is_tabwin(prev):
        return 'Home'
    return str(prev - WINDOW_HOME)


def _run(monitor):
    cfg, cfg_at = _engine_config(), 0.0
    state, since, app, target = 'idle', 0.0, None, 0
    gone_since = 0.0
    prev = WINDOW_HOME
    last = _cur()
    while not monitor.abortRequested():
        now = time.time()
        if now - cfg_at > 1.0:
            cfg, cfg_at = _engine_config(), now
        if not _engine_on(cfg) or xbmc.getSkinDir() != AF3_ID:
            state = 'idle'
            if monitor.waitForAbort(1.0):
                break
            continue
        cur = _cur()
        here = _tab_of(cur, cfg)

        # arriving from another tab or window; coming back from a python
        # window (the add-on itself, a script dialog) is not an arrival
        arrived = bool(here) and cur != last and not (PY_FIRST <= last <= PY_LAST)

        if state == 'settle':
            if cur != target:
                state = 'idle'
            elif now - since >= settle_time(cfg) and not _modal():
                if installed(app):
                    _log('tab %s reached - opening %s' % (_app(app)['window'], _app(app)['addon']))
                    xbmc.executebuiltin(_app(app)['launch'])
                    state, since = 'launching', now
                else:
                    _log('%s not installed or disabled' % _app(app)['addon'], xbmc.LOGWARNING)
                    state = 'done'
        elif state == 'launching':
            if cur != target and _is_open(app, cur):
                state = 'open'
            elif cur != target and not _modal():
                state = 'idle'
            elif now - since > _app(app)['open_wait']:
                state = 'done'
        elif state == 'open':
            gone = cur == target and not _is_open(app, cur)
            if not gone or _player_busy():
                gone_since = 0.0
            elif not gone_since:
                gone_since = now
            # 5.2.59: only when it stays closed for CLOSE_GRACE. When a video started from the
            # add-on ends, the tab shows for a moment while the add-on puts its own window back
            # (YouTube's TV window); a ReplaceWindow then raced that window's doModal and Kodi
            # hung for good (kodi.log 2026-12-22 14:31:46, every GUI thread on the GUI lock).
            if gone and gone_since and now - gone_since >= _app(app).get('grace', CLOSE_GRACE):
                back = _back_target(prev)
                _log('%s closed - back to %s' % (_app(app)['addon'], back))
                xbmc.executebuiltin('ReplaceWindow(%s)' % back)
                if _app(app)['addon'] == 'plugin.video.youtube':
                    # 5.0.9: stale YouTube items in the video playlist fail in
                    # inputstream.adaptive when played again
                    from resources.lib import yt_playlist
                    yt_playlist.clear()
                state = 'done'
            elif cur != target and not _is_open(app, cur) and _is_tabwin(cur):
                state = 'idle'          # left some other way (Home key ...)
        elif state == 'done':
            if cur != target:
                state = 'idle'
        # checked after the states above, in the same look: moving straight
        # from one add-on tab to the next (done -> idle) is an arrival too
        # (kodi.log 2026-11-30 08:33:56: 1975 -> 1976 never opened Dex Hub)
        if state == 'idle' and arrived:
            state, since, app, target = 'settle', now, here, cur
        if state != 'open':
            gone_since = 0.0

        if cur != target and _is_tabwin(cur) and not _tab_of(cur, cfg) and \
                not APP_OF.get(str(cur - WINDOW_HOME)):
            prev = cur
        last = cur
        if monitor.waitForAbort(POLL):
            break


def start(monitor):
    """Called once by the AB Tools service. Idles while every tab is off."""
    th = _WORKER['thread']
    if th is not None and th.is_alive():
        return
    th = threading.Thread(target=_run, args=(monitor,), name='abk-addontabs')
    th.daemon = True
    _WORKER['thread'] = th
    th.start()
    cfg = _engine_config()
    _log('engine started (%s)' % (', '.join(a for a in ORDER + HUB_ORDER if cfg[a]) or 'off'))

    def _boot():
        if monitor.waitForAbort(25):
            return
        from resources.lib import cinema_home
        with cinema_home.lifted():
            ensure()
    threading.Thread(target=_boot, name='abk-addontabs-ensure', daemon=True).start()
