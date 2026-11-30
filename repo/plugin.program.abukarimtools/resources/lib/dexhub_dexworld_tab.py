# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
dexhub_dexworld_tab.py - ABUKARIM TOOLS (4.12.83)

Mods > Tabs: "Dex Hub: DexWorld Tab" - the DexWorld tab of skin.dexhub's
bar, inside the Dex Hub interface on other skins (Arctic Fuse 3 / 2,
Estuary...). That interface's top bar (homeui, dexhub_browse.xml) has seven
tabs - home, movies, series, servers, IPTV, library, add-ons - and no
DexWorld, though its DexWorld page is there (homeui/dexworld_page.py,
skins/<skin>/1080i/dexhub_dexworld.xml).

What goes in (plugin.video.dexhub, re-applied by the patcher after every
Dex Hub update while the switch is on):
  resources/skins/{Default,skin.arctic.fuse.2,skin.arctic.fuse.3}/1080i/
      dexhub_browse.xml, _l, _xl
          the Add-ons tab's four controls (icon 9076, focus button 9016,
          line 9036, name button 9056) copied for DexWorld as 9077 / 9017 /
          9037 / 9057, after it in the bar (ids free in every variant)
  resources/lib/homeui/window.py
          'dexworld' in NAV_KEYS / NAV_BUTTONS / NAV_NAME_BUTTONS, its name
          in _setup_nav, and in _nav_click the page: open_dexworld(app)
  resources/media/homeui/nav/dexworld.png, dexworld_on.png, f_dexworld.png
          skin.dexhub's DexWorld icons (resources/dexhub_dexworld/)
Every text piece sits between abk-dw markers and comes out byte-exact; the
icons carry no marker and are only removed when they are ours (same bytes).
"""
import os
import re

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
DEX_ID = 'plugin.video.dexhub'
TAG = '[AbukarimTools DexWorldTab]'

BEGIN_X = '<!--abk-dw:begin-->'
END_X = '<!--abk-dw:end-->'
BEGIN_P = '# abk-dw:begin (AB Tools: DexWorld tab)\n'
END_P = '# abk-dw:end\n'
_CHUNK_X = re.compile(re.escape(BEGIN_X) + '.*?' + re.escape(END_X), re.S)
_CHUNK_P = re.compile(re.escape(BEGIN_P) + '.*?' + re.escape(END_P), re.S)

SKINS = ('Default', 'skin.arctic.fuse.2', 'skin.arctic.fuse.3')
XMLS = ('dexhub_browse.xml', 'dexhub_browse_l.xml', 'dexhub_browse_xl.xml')
WINDOW_PY = 'resources/lib/homeui/window.py'
NAV_DIR = 'resources/media/homeui/nav'
ICONS = (('dexworld.png', 'dexworld.png'), ('dexworld.png', 'dexworld_on.png'),
         ('f_dexworld.png', 'f_dexworld.png'))

# the Add-ons tab: its icon ... the end of its name button (no nested controls)
_ADDONS_BLOCK = re.compile(r'<control type="image" id="9076">.*?<control type="button" id="9056">.*?</control>', re.S)
_IDS = (('9076', '9077'), ('9016', '9017'), ('9036', '9037'), ('9056', '9057'))

# window.py anchors -> text put after them
_PY = (
    ('NAV_KEY_NAME_BUTTONS = dict(zip(NAV_KEYS, NAV_NAME_BUTTONS))\n',
     "NAV_KEYS = NAV_KEYS + ('dexworld',)\n"
     "NAV_BUTTONS = NAV_BUTTONS + (9017,)\n"
     "NAV_NAME_BUTTONS = NAV_NAME_BUTTONS + (9057,)\n"
     "NAV_BUTTON_KEYS = dict(list(zip(NAV_BUTTONS, NAV_KEYS)) + list(zip(NAV_NAME_BUTTONS, NAV_KEYS)))\n"
     "NAV_KEY_BUTTONS = dict(zip(NAV_KEYS, NAV_BUTTONS))\n"
     "NAV_KEY_NAME_BUTTONS = dict(zip(NAV_KEYS, NAV_NAME_BUTTONS))\n"),
    ('    def _setup_nav(self):\n        hide_servers = self._servers_hidden()\n',
     "        self.prop('dh.nav.dexworld', 'DexWorld')\n"),
    ('    def _nav_click(self, control_id=NAV):\n'
     '        key = NAV_BUTTON_KEYS.get(control_id) or self._selected_key(control_id)\n'
     '        if not key:\n            return\n',
     "        if key == 'dexworld':\n"
     "            self.stop_trailer(wait=False)\n"
     "            from .dexworld_page import open_dexworld\n"
     "            open_dexworld(self.app)\n"
     "            if not self._closing:\n"
     "                self.go('nav')\n"
     "            return\n"),
)


class PatchError(Exception):
    pass


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('%s %s' % (TAG, msg), level)


def _root():
    p = xbmcvfs.translatePath('special://home/addons/%s/' % DEX_ID)
    return p if os.path.isdir(p) else None


def _src_dir():
    from resources.lib import paths
    return os.path.join(paths.ADDON_PATH, 'resources', 'dexhub_dexworld')


def _read(path, mode='r'):
    with open(path, mode, **({} if 'b' in mode else {'encoding': 'utf-8'})) as f:
        return f.read()


def _write(path, data):
    tmp = path + '.abk_tmp'
    with open(tmp, 'wb' if isinstance(data, bytes) else 'w', **({} if isinstance(data, bytes) else {'encoding': 'utf-8'})) as f:
        f.write(data)
    os.replace(tmp, path)


# ───────────────────────── the edits ─────────────────────────

def _xml_new(text):
    found = _ADDONS_BLOCK.search(text)
    if not found or text.count('id="9056"') != 1:
        raise PatchError('the Add-ons tab is not as expected')
    block = found.group(0)
    for old, new in _IDS:
        block = block.replace('id="%s"' % old, 'id="%s"' % new).replace('(%s)' % old, '(%s)' % new) \
                     .replace('>%s<' % old, '>%s<' % new)
    block = re.sub(r'(dh\.nav\.(?:[a-z]+\.)?)addons\b', r'\1dexworld', block)
    block = block.replace('nav/f_addons.png', 'nav/f_dexworld.png')
    rest = block.replace('special://home/addons/', '')
    if 'addons' in rest or '9016' in rest or '9056' in rest or '9076' in rest or '9036' in rest:
        raise PatchError('the Add-ons tab copy kept a part of the original')
    return text[:found.end()] + BEGIN_X + block + END_X + text[found.end():]


def _xml_old(text):
    return _CHUNK_X.sub('', text)


def _py_new(text):
    for anchor, piece in _PY:
        if text.count(anchor) != 1:
            raise PatchError('window.py is not as expected (%s)' % anchor.strip().splitlines()[0][:50])
        text = text.replace(anchor, anchor + BEGIN_P + piece + END_P, 1)
    return text


def _py_old(text):
    return _CHUNK_P.sub('', text)


def _files(root):
    out = []
    for skin in SKINS:
        for name in XMLS:
            rel = 'resources/skins/%s/1080i/%s' % (skin, name)
            if os.path.exists(os.path.join(root, *rel.split('/'))):
                out.append(rel)
    return out


def _check_xml(rel, text):
    import xml.etree.ElementTree as ET
    try:
        ET.fromstring(text.encode('utf-8'))
    except Exception as e:
        raise PatchError('%s would not be valid XML (%s)' % (rel, e))


def _plan(root):
    """{rel: new text} for the files that still need it. PatchError when
    Dex Hub's files are not as expected (nothing is written then)."""
    todo = {}
    rels = _files(root)
    if not rels:
        raise PatchError('no dexhub_browse.xml found')
    for rel in rels:
        old = _read(os.path.join(root, *rel.split('/')))
        if BEGIN_X in old:
            continue
        new = _xml_new(old)
        if _xml_old(new) != old:
            raise PatchError('%s: the tab would not come out exactly' % rel)
        _check_xml(rel, new)
        todo[rel] = new
    path = os.path.join(root, *WINDOW_PY.split('/'))
    try:
        old = _read(path)
    except Exception:
        raise PatchError('%s is missing' % WINDOW_PY)
    if BEGIN_P not in old:
        new = _py_new(old)
        if _py_old(new) != old:
            raise PatchError('window.py: the tab would not come out exactly')
        compile(new, WINDOW_PY, 'exec')
        todo[WINDOW_PY] = new
    return todo


def status():
    root = _root()
    if not root:
        return 'none'
    try:
        py = _read(os.path.join(root, *WINDOW_PY.split('/')))
    except Exception:
        return 'no:window.py missing'
    if BEGIN_P in py and all(BEGIN_X in _read(os.path.join(root, *r.split('/'))) for r in _files(root)):
        return 'in'
    try:
        _plan(root)
        return 'ready'
    except PatchError as e:
        return 'no:%s' % e


def apply():
    """(ok, msg, wrote); never raises."""
    try:
        root = _root()
        if not root:
            return True, '[%s] not installed - DexWorld tab skipped.' % DEX_ID, False
        todo = _plan(root)
        wrote = []
        src = _src_dir()
        for name, dest in ICONS:
            target = os.path.join(root, *NAV_DIR.split('/')) + os.sep + dest
            data = _read(os.path.join(src, name), 'rb')
            if not os.path.exists(target):
                _write(target, data)
                wrote.append(dest)
        for rel, text in todo.items():
            _write(os.path.join(root, *rel.split('/')), text)
            wrote.append(rel)
        if not wrote:
            return True, '[%s] DexWorld tab already in place.' % DEX_ID, False
        msg = '[%s] Patched OK: DexWorld tab (%s)' % (DEX_ID, ', '.join(wrote))
        _log(msg)
        return True, msg, True
    except PatchError as e:
        return False, '[%s] DexWorld tab not added: %s' % (DEX_ID, e), False
    except Exception as e:
        return False, '[%s] DexWorld tab failed: %s' % (DEX_ID, e), False


def revert():
    """Take the tab out again. Returns files changed."""
    root = _root()
    if not root:
        return 0
    n = 0
    for rel in _files(root) + [WINDOW_PY]:
        path = os.path.join(root, *rel.split('/'))
        try:
            text = _read(path)
        except Exception:
            continue
        new = _py_old(text) if rel == WINDOW_PY else _xml_old(text)
        if new != text:
            _write(path, new)
            n += 1
    src = _src_dir()
    for name, dest in ICONS:
        target = os.path.join(root, *NAV_DIR.split('/')) + os.sep + dest
        try:
            if os.path.exists(target) and _read(target, 'rb') == _read(os.path.join(src, name), 'rb'):
                os.remove(target)
                n += 1
        except Exception:
            pass
    _log('DexWorld tab taken out of Dex Hub (%d file(s))' % n)
    return n


# ───────────────────────── switch ─────────────────────────

_CFG = 'dexhub_dexworld_tab'


def _profile_file():
    return xbmcvfs.translatePath('special://profile/addon_data/plugin.program.abukarimtools/%s.on' % _CFG)


def is_on():
    return os.path.exists(_profile_file())


def _set_on(on):
    p = _profile_file()
    try:
        if on:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w').close()
        elif os.path.exists(p):
            os.remove(p)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def patcher_entry():
    """For patcher.apply_set: after a Dex Hub update, the tab back in
    (only while the switch is on). (ok, msg, wrote)."""
    if not is_on():
        return True, '[%s] DexWorld tab off - nothing to do.' % DEX_ID, False
    return apply()


def run():
    dialog = xbmcgui.Dialog()
    if not _root():
        dialog.ok(TITLE, T(32405) % ('Dex Hub', DEX_ID))
        return
    on = is_on()
    from resources.lib import toggle_ui
    rows = [toggle_ui.item(T(32407) % 'DexWorld', True, ''), toggle_ui.item(T(32408) % 'DexWorld', False, '')]
    choice = dialog.select(T(32414), rows, preselect=1 if on else 0, useDetails=True)
    if choice < 0:
        return
    want = choice == 0
    if want:
        ok, msg, _w = apply()
        _log(msg, xbmc.LOGINFO if ok else xbmc.LOGWARNING)
        if not ok:
            dialog.ok(TITLE, T(32416) % msg)
            return
        _set_on(True)
        dialog.notification(TITLE, T(32417), xbmcgui.NOTIFICATION_INFO, 4000)
    else:
        _set_on(False)
        revert()
        dialog.notification(TITLE, T(32412) % 'DexWorld', xbmcgui.NOTIFICATION_INFO, 3000)
