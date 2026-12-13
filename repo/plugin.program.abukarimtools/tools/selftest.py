# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Pre-package self-test for plugin.program.abukarimtools.

Run from the addon root BEFORE zipping:   python3 tools/selftest.py
Exit code 0 = OK to ship, 1 = at least one FAIL.

Catches the regressions that have shipped before:
  * xbmc.service extension commented out (v1.9.1, v2.3, 3.1.0.27, 3.1.7, 3.3.3)
  * a .py / .xml that does not parse
  * en_gb / ar_sa strings.po out of step, or a T(id) with no string
  * a patch sentinel that is not a substring of what the patch writes
    (the RedLight busy-player bug: it re-runs and fails on every sweep)
  * a patch pointing at a toggle id that is not in TOGGLE_GROUPS
  * addon.xml version missing from changelog.txt, oversized <news>
"""
import ast
import os
import re
import sys
import types
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NEWS_LIMIT = 1500
SKIP_DIRS = {'vendor', '__pycache__', '.git'}

fails, warns = [], []


def fail(msg):
    fails.append(msg)


def warn(msg):
    warns.append(msg)


def walk(ext):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if f.endswith(ext):
                yield os.path.join(d, f)


def rel(p):
    return os.path.relpath(p, ROOT)


# ── addon.xml ────────────────────────────────────────────────────────────────
addon_xml = os.path.join(ROOT, 'addon.xml')
try:
    tree = ET.parse(addon_xml)            # comments are dropped by the parser
    root = tree.getroot()
    version = root.get('version')
    points = [e.get('point') for e in root.findall('extension')]
    if 'xbmc.service' not in points:
        fail('addon.xml: xbmc.service extension is missing or commented out '
             '(no boot sweep / watchdog / repo linking)')
    if 'xbmc.python.pluginsource' not in points:
        fail('addon.xml: xbmc.python.pluginsource extension missing')
    news = root.find('extension/news')
    if news is not None and news.text and len(news.text) > NEWS_LIMIT:
        fail('addon.xml: <news> is %d chars (limit %d) - move history to '
             'changelog.txt' % (len(news.text), NEWS_LIMIT))
    with open(os.path.join(ROOT, 'changelog.txt'), encoding='utf-8') as f:
        cl = f.read()
    if not re.search(r'^v%s\b' % re.escape(version), cl, re.M):
        fail('changelog.txt has no "v%s" entry' % version)
except Exception as e:
    fail('addon.xml / changelog.txt: %s' % e)
    version = '?'

# ── What's New (4.8.61): every release covered, Arabic beside English ───────
try:
    import json as _json
    with open(os.path.join(ROOT, 'resources', 'whats_new.json'), encoding='utf-8') as f:
        _wn = _json.load(f).get('entries', [])
    _vt = lambda v: tuple(int(x) for x in v.split('.'))
    if not _wn or _vt(_wn[0]['v']) != _vt(version):
        fail('whats_new.json: newest entry is %s, addon.xml is %s - write the '
             'final result of this release there' % (_wn[0]['v'] if _wn else '-', version))
    for _e in _wn:
        if not _e.get('en') or not _e.get('ar') or len(_e['en']) != len(_e['ar']):
            fail('whats_new.json: %s needs matching "en" and "ar" lines' % _e.get('v'))
except Exception as e:
    fail('whats_new.json: %s' % e)

# ── Python syntax ────────────────────────────────────────────────────────────
py_files = list(walk('.py'))
for p in py_files:
    try:
        with open(p, encoding='utf-8') as f:
            ast.parse(f.read(), p)
    except Exception as e:
        fail('python: %s: %s' % (rel(p), e))

# ── XML well-formedness ──────────────────────────────────────────────────────
for p in walk('.xml'):
    try:
        ET.parse(p)
    except Exception as e:
        # Kodi's TinyXML accepts a bare '&' (upstream AF3 files have them);
        # only warn when that is the sole problem.
        try:
            with open(p, encoding='utf-8') as f:
                ET.fromstring(re.sub(r'&(?!#?\w+;)', '&amp;', f.read()))
            warn('xml: %s: bare "&" (Kodi tolerates it)' % rel(p))
        except Exception:
            fail('xml: %s: %s' % (rel(p), e))

# ── strings.po parity + T(id) coverage ───────────────────────────────────────
po_ids = {}
for lang in ('en_gb', 'ar_sa'):
    p = os.path.join(ROOT, 'resources', 'language',
                     'resource.language.%s' % lang, 'strings.po')
    try:
        with open(p, encoding='utf-8') as f:
            txt = f.read()
        ids = re.findall(r'msgctxt "#(\d+)"', txt)
        if len(ids) != len(set(ids)):
            fail('%s strings.po has duplicate msgctxt ids' % lang)
        po_ids[lang] = set(int(i) for i in ids)
        if lang == 'ar_sa':
            empty = re.findall(r'msgctxt "#(\d+)"\nmsgid "[^"\n]+"\nmsgstr ""\n', txt)
            if empty:
                fail('ar_sa strings.po: %d empty msgstr (%s...)'
                     % (len(empty), ', '.join(empty[:5])))
    except Exception as e:
        fail('%s strings.po: %s' % (lang, e))
if len(po_ids) == 2 and po_ids['en_gb'] != po_ids['ar_sa']:
    fail('strings.po en_gb / ar_sa ids differ: %s'
         % sorted(po_ids['en_gb'] ^ po_ids['ar_sa'])[:10])
used = set()
for p in py_files:
    with open(p, encoding='utf-8') as f:
        used |= set(int(i) for i in re.findall(r'\bT\((3\d{4})\)', f.read()))
missing = sorted(used - po_ids.get('en_gb', used))
if missing:
    fail('T(id) used in code but not in strings.po: %s' % missing)

# ── patcher: sentinels + toggles (mocked Kodi) ───────────────────────────────
def _mock_kodi():
    xbmc = types.ModuleType('xbmc')
    xbmc.LOGDEBUG, xbmc.LOGINFO, xbmc.LOGWARNING, xbmc.LOGERROR = 0, 1, 2, 3
    xbmc.log = lambda *a, **k: None
    xbmc.executebuiltin = lambda *a, **k: None
    xbmc.getCondVisibility = lambda *a, **k: False
    xbmc.getInfoLabel = lambda *a, **k: ''
    xbmc.sleep = lambda *a, **k: None
    xbmc.Monitor = type('Monitor', (), {'abortRequested': lambda s: False,
                                        'waitForAbort': lambda s, t=0: False})
    xbmcvfs = types.ModuleType('xbmcvfs')
    xbmcvfs.translatePath = lambda p: '/tmp/abk_selftest/' + p.split('://', 1)[-1]
    xbmcvfs.exists = lambda p: os.path.exists(p)
    xbmcgui = types.ModuleType('xbmcgui')
    xbmcgui.Dialog = type('Dialog', (), {})
    xbmcgui.Window = lambda *a, **k: types.SimpleNamespace(
        getProperty=lambda *a: '', setProperty=lambda *a: None,
        clearProperty=lambda *a: None)
    xbmcaddon = types.ModuleType('xbmcaddon')

    class _Addon(object):
        def __init__(self, *a, **k):
            pass

        def getAddonInfo(self, k):
            return {'id': 'plugin.program.abukarimtools', 'path': ROOT,
                    'version': version, 'profile': '/tmp/abk_selftest/'}.get(k, '')

        def getLocalizedString(self, i):
            return 'S%d' % i

        def getSetting(self, *a):
            return ''

    xbmcaddon.Addon = _Addon
    for m in (xbmc, xbmcvfs, xbmcgui, xbmcaddon):
        sys.modules[m.__name__] = m


try:
    _mock_kodi()
    sys.path.insert(0, ROOT)
    from resources.lib import patcher
    known = {t for t, _l in patcher.TOGGLE_GROUPS}
    if len(known) != len(patcher.TOGGLE_GROUPS):
        fail('patcher: duplicate toggle id in TOGGLE_GROUPS')
    always_on = 0
    for e in patcher.PATCHES:
        name = '%s/%s' % (e['addon_id'], e.get('rel_path'))
        tid = patcher._toggle_of(e)
        if tid is None:
            always_on += 1
        elif tid not in known and not e.get('feature'):
            fail('patcher: %s uses toggle "%s" not in TOGGLE_GROUPS' % (name, tid))
        s = e.get('already_patched_check')
        written = e.get('new') or ''
        if not written and isinstance(e.get('fallback_repl'), str):
            written = e['fallback_repl']
        if s and written and s not in written and '\\g<' not in s:
            fail('patcher: sentinel not in output for %s' % name)
        pair = e.get('revert_when_off')
        if pair and (len(pair) != 2 or pair[0] not in written):
            fail('patcher: revert_when_off[0] is not what %s writes' % name)
    print('patcher: %d entries, %d toggles, %d always-on'
          % (len(patcher.PATCHES), len(known), always_on))
except Exception as e:
    fail('patcher import under mocked Kodi failed: %r' % e)

# ── Search All window: tools/gen_lucent.py must still build the shipped one ──
# (4.7.16) The window was hand-edited for 4.6.32-4.7.13 while the generator
# stayed behind; running it would have dropped AIOStreams and Dex Hub. Now
# the generator is the source: its output must equal ab_search.xml, and its
# add-on keys must be ab_search.ADDONS' keys in the same order.
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'abk_gen_lucent', os.path.join(ROOT, 'tools', 'gen_lucent.py'))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    shipped_path = os.path.join(ROOT, 'resources', 'skins', 'Default', '1080i', 'ab_search.xml')
    with open(shipped_path, 'r', encoding='utf-8') as f:
        shipped = f.read()
    if gen.ab_search_window() != shipped:
        fail('ab_search.xml differs from tools/gen_lucent.py ab_search_window() - '
             'edit the generator, then run it (never hand-edit the window)')
    with open(os.path.join(ROOT, 'resources', 'lib', 'ab_search.py'), 'r', encoding='utf-8') as f:
        tree = ast.parse(f.read())
    keys = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == 'ADDONS' for t in node.targets):
            keys = [el.elts[0].value for el in node.value.elts]
    gen_keys = [k for k, _c in gen.AB_ADDONS]
    if keys != gen_keys:
        fail('Search All add-ons: ab_search.ADDONS %s != gen_lucent.AB_ADDONS %s' % (keys, gen_keys))
    else:
        print('Search All window: generator == shipped, %d add-ons (%s)' % (len(keys), ', '.join(keys)))
except Exception as e:
    fail('Search All generator check failed: %r' % e)

# 4.8.23: settings window - both abk_settings.xml copies come from
# tools/gen_settings_window.py and must equal its output.
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'abk_gen_settings', os.path.join(ROOT, 'tools', 'gen_settings_window.py'))
    gen_sw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen_sw)
    for path, xml in gen_sw.outputs().items():
        try:
            with open(path, 'r', encoding='utf-8') as f:
                same = f.read() == xml
        except Exception:
            same = False
        if not same:
            fail('%s differs from tools/gen_settings_window.py - run the generator '
                 '(never hand-edit the window)' % os.path.relpath(path, ROOT))
    print('Settings window: generator == shipped (%d files)' % len(gen_sw.outputs()))
    # 4.12.174: the picture view, same rule
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    spec = importlib.util.spec_from_file_location(
        'abk_gen_tiles', os.path.join(ROOT, 'tools', 'gen_tiles_window.py'))
    gen_tw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen_tw)
    for path, xml in gen_tw.outputs().items():
        try:
            with open(path, 'r', encoding='utf-8') as f:
                same = f.read() == xml
        except Exception:
            same = False
        if not same:
            fail('%s differs from tools/gen_tiles_window.py - run the generator'
                 % os.path.relpath(path, ROOT))
    print('Picture view: generator == shipped (%d files)' % len(gen_tw.outputs()))
    # 5.2.0: the Arctic Fuse 3 page (picture cards), same rule
    spec = importlib.util.spec_from_file_location(
        'abk_gen_af3', os.path.join(ROOT, 'tools', 'gen_af3_page.py'))
    gen_af = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen_af)
    for path, xml in gen_af.outputs().items():
        try:
            with open(path, 'r', encoding='utf-8') as f:
                same = f.read() == xml
        except Exception:
            same = False
        if not same:
            fail('%s differs from tools/gen_af3_page.py - run the generator'
                 % os.path.relpath(path, ROOT))
    print('AF3 page: generator == shipped (%d files)' % len(gen_af.outputs()))
    # every section of menu_model.SECTIONS has its strings and its icon
    sys.modules.setdefault('xbmc', types.ModuleType('xbmc'))
    sys.path.insert(0, ROOT)
    from resources.lib import menu_model as _mm
    from resources.lib.strings_map import STRINGS as _S
    for _k, _lid, _ik, _did, _items in _mm.SECTIONS:
        for _sid in (_lid, _did):
            if _sid not in _S:
                fail('menu_model.SECTIONS %s: string %s missing' % (_k, _sid))
        if not os.path.exists(os.path.join(ROOT, _mm.ICON_FILES.get(_ik, '-'))):
            fail('menu_model.SECTIONS %s: no icon' % _k)
        for _m, _l in (_items or []):
            if _l not in _S:
                fail('menu_model.SECTIONS %s: string %s missing' % (_k, _l))
            if not os.path.exists(os.path.join(ROOT, _mm.ICON_FILES.get(_m, '-'))):
                fail('menu_model.SECTIONS %s: %s has no icon' % (_k, _m))
    print('AF3 page: %d sections' % len(_mm.SECTIONS))
except Exception as e:
    fail('settings window generator check: %s' % e)

# ── report ───────────────────────────────────────────────────────────────────
print('abukarimtools %s: %d .py checked' % (version, len(py_files)))
for w in warns:
    print('WARN  ' + w)
for f_ in fails:
    print('FAIL  ' + f_)
print('RESULT: %s' % ('FAIL (%d)' % len(fails) if fails else 'OK'))
sys.exit(1 if fails else 0)
