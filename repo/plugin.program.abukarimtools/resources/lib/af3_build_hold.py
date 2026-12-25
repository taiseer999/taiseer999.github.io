# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_build_hold.py - 5.2.62: one menu build after an Arctic Fuse 3 update, not two.

kodi.log 2026-12-22 15:09-15:13: AF3 updated, Kodi reloaded it and Home's
onload started the skin's own menu build 4 s later (123 s), from templates AB
Tools had not patched yet (add-on tab hubs, hub positions). The patch came 9 s
into that build, so a second full build had to follow - about 4-5 minutes of
"skin variables" with two skin reloads.

The fork's build list (shortcuts/skinvariables-build-templates.json, AF3
55.12.79 / 55.12.59 and later) carries one more rule:

    Skin.String(ABK.PatchedFor,<token>) | String.IsEmpty(Skin.String(ABK.HoldsBuild))
        | !System.AddonIsEnabled(plugin.program.abukarimtools)

so a freshly updated skin does not build until AB Tools says its patches for
this release are in. release() is that signal: once the patch pass for the
installed AF3 is done it writes the token, marks that it holds builds, and
starts the single build itself. The token is read from the skin's own file,
so a skin without the rule (or an older AB Tools, which never sets
ABK.HoldsBuild) builds exactly as before.
"""

import json
import os
import re

import xbmc
import xbmcvfs

SKIN_ID = 'skin.arctic.fuse.3'
PATCHED = 'ABK.PatchedFor'
HOLDS = 'ABK.HoldsBuild'
_TOKEN_RE = re.compile(r'Skin\.String\(ABK\.PatchedFor,([^)\s]+)\)')
_CACHE = {'mtime': None, 'token': ''}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools BuildHold] %s' % msg, level)


def token():
    """The hold token in the installed AF3's build list ('' = no hold rule)."""
    path = xbmcvfs.translatePath('special://home/addons/%s/shortcuts/'
                                 'skinvariables-build-templates.json' % SKIN_ID)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return ''
    if _CACHE['mtime'] != mtime:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                text = f.read()
            json.loads(text)
            m = _TOKEN_RE.search(text)
            _CACHE['token'] = m.group(1) if m else ''
        except Exception:
            _CACHE['token'] = ''
        _CACHE['mtime'] = mtime
    return _CACHE['token']


def held():
    """True while the installed AF3 waits for release()."""
    t = token()
    return bool(t) and xbmc.getInfoLabel('Skin.String(%s)' % PATCHED) != t


def mark_patched():
    """5.2.79: setup has patched the installed AF3 and starts the build itself
    (skin_rebuild.build_once) - release() then has nothing left to build."""
    t = token()
    if t:
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (PATCHED, t), True)
    xbmc.executebuiltin('Skin.SetString(%s,1)' % HOLDS, True)


def release(reason=''):
    """Call after a patch pass that covered the installed AF3. Lets its menu
    build run and starts it (active skin only). True when a build was started
    or joined. Never raises."""
    try:
        if xbmc.getSkinDir() != SKIN_ID:
            return False                     # Skin.String belongs to the active skin
        t = token()
        if not t:
            # an AF3 without the rule: say AB Tools holds builds already, so
            # the first AF3 that has the rule is held on its very first load
            if not xbmc.getInfoLabel('Skin.String(%s)' % HOLDS):
                xbmc.executebuiltin('Skin.SetString(%s,1)' % HOLDS)
            return False
        if xbmc.getInfoLabel('Skin.String(%s)' % PATCHED) == t:
            if not xbmc.getInfoLabel('Skin.String(%s)' % HOLDS):
                xbmc.executebuiltin('Skin.SetString(%s,1)' % HOLDS)
            return False
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (PATCHED, t))
        if not xbmc.getInfoLabel('Skin.String(%s)' % HOLDS):
            # first time: the hold was not on, so the skin built by itself
            xbmc.executebuiltin('Skin.SetString(%s,1)' % HOLDS)
            _log('AF3 %s: build hold on from now (this build was the skin\'s own)' % t)
            return False
        _log('AF3 %s patched%s - its menu build may run now' % (t, (' (%s)' % reason) if reason else ''))
        from resources.lib import skin_rebuild
        return bool(skin_rebuild.force(SKIN_ID))
    except Exception as e:
        _log('release failed: %s' % e, xbmc.LOGWARNING)
        return False
