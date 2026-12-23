# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_icon_link.py - 5.2.63: New Look kept for good.

AF3 55.12.80 / 55.12.60 ship the New Look menus as the skin's own defaults.
The New Look icons came from resource.images.abk.landscape and were copied
into the skin's extras/icons, which every AF3 update replaces. Here the menus
point at the resource add-on itself instead
(special://home/addons/resource.images.abk.landscape/resources/<name>), so an
update has nothing to take away. Only icons the resource really has are
pointed there; every other path, the order and everything else in the files
stay exactly as they are.
"""

import json
import os
import re
from urllib.parse import unquote

import xbmc
import xbmcvfs

AF3_ID = 'skin.arctic.fuse.3'
RES_ID = 'resource.images.abk.landscape'
_ADDONS = xbmcvfs.translatePath('special://home/addons/')
NODES = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                     'script.skinvariables', 'nodes', AF3_ID)

_SKIN_PLAIN = 'special://skin/extras/icons/'
_SKIN_ENC = 'special%3a%2f%2fskin%2fextras%2ficons%2f'
_RES_PLAIN = 'special://home/addons/%s/resources/' % RES_ID
_RES_ENC = 'special%%3a%%2f%%2fhome%%2faddons%%2f%s%%2fresources%%2f' % RES_ID
_PLAIN_RE = re.compile(re.escape(_SKIN_PLAIN) + r'([^"\\]+?\.(?:png|jpg|jpeg|gif))', re.I)
_ENC_RE = re.compile(re.escape(_SKIN_ENC) + r'([^"\\/]+?\.(?:png|jpg|jpeg|gif))', re.I)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools IconLink] %s' % msg, level)


def resource_icons():
    """Relative names of the icons the resource add-on has (empty set if none)."""
    root = os.path.join(_ADDONS, RES_ID, 'resources')
    have = set()
    if not os.path.isdir(root):
        return have
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != '__MACOSX']
        for f in files:
            if not f.startswith('.'):
                have.add(os.path.relpath(os.path.join(base, f), root).replace(os.sep, '/'))
    return have


def link_text(text, have):
    """text with the skin icon paths the resource has pointed at the resource."""
    if not have:
        return text
    text = _PLAIN_RE.sub(lambda m: (_RES_PLAIN + m.group(1)) if m.group(1) in have else m.group(0), text)
    return _ENC_RE.sub(lambda m: (_RES_ENC + m.group(1)) if unquote(m.group(1)) in have else m.group(0), text)


def link_nodes(seed_names=()):
    """Point the user's AF3 menus at the resource icons. seed_names: menu files
    that, when the user has none yet, start from the skin's own default (the
    New Look) so they can be linked too. Returns the number of files written.
    Never raises."""
    try:
        have = resource_icons()
        if not have:
            return 0
        skin_sc = os.path.join(_ADDONS, AF3_ID, 'shortcuts')
        names = set(seed_names)
        if os.path.isdir(NODES):
            names.update(f for f in os.listdir(NODES) if f.endswith('.json') and not f.startswith('.'))   # 5.2.73: no macOS ._ files
        n = 0
        for name in sorted(names):
            dest = os.path.join(NODES, name)
            src = dest if os.path.isfile(dest) else os.path.join(skin_sc, name)
            if not os.path.isfile(src):
                continue
            try:
                with open(src, 'rb') as f:
                    text = f.read().decode('utf-8')
            except Exception as e:                  # 5.2.64: one bad file no longer stops the rest
                _log('%s skipped: %s' % (name, e), xbmc.LOGWARNING)
                continue
            new = link_text(text, have)
            if new == text:
                continue
            try:
                json.loads(new)
            except Exception:
                _log('%s: not linked (would not be valid JSON)' % name, xbmc.LOGWARNING)
                continue
            os.makedirs(NODES, exist_ok=True)
            tmp = dest + '.abk.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(new)
            os.replace(tmp, dest)
            n += 1
        if n:
            _log('menus pointed at %s icons: %d file(s)' % (RES_ID, n))
        return n
    except Exception as e:
        _log('link failed: %s' % e, xbmc.LOGWARNING)
        return 0


def seed_names():
    """The New Look menu files (shipped in AB Tools)."""
    try:
        from resources.lib.af3_newlook import _addon_path
        d = os.path.join(_addon_path(), 'resources', 'af3_newlook', 'skinvariables', AF3_ID)
        return [f for f in os.listdir(d) if f.endswith('.json') and not f.startswith('.')]
    except Exception:
        return []
