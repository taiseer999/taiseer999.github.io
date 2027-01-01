# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
lucent_keep.py - ABUKARIM TOOLS (4.12.70)

Keeps the Lucent interface on Arctic Fuse 3 after every AF3 update, like a
patch. The patcher already puts the Lucent FILES back after an update (colour
themes, textures, includes); this module puts the Lucent STATE back:

  abk.lucent              Lucent Look on/off            (skin bool)
  abk.lucentplayer        Lucent Player on/off          (skin bool + Back keymap)
  abk.lucent.glass        glass transparency            (skin string)
  abk.lucent.ownfocus     own focus colour              (skin bool)
  lookandfeel.skincolors  the colour theme, e.g. "Lucent Glass"

An AF3 update deletes colors/Lucent Glass.xml for a moment; Kodi then drops
lookandfeel.skincolors back to SKINDEFAULT and never returns to it, so the
Lucent Look came back half-done (glass frames, stock colours).

How it decides (no fighting the user):
  * a snapshot of the five values is kept with AF3's signature (version +
    addon.xml size/mtime) in addon_data/.../lucent_keep.json;
  * same signature as the snapshot -> nothing was updated: whatever is set now
    is the user's choice and becomes the snapshot;
  * signature changed (update / reinstall) -> every value that differs from
    the snapshot is put back (the colour theme only when Kodi reset it to
    SKINDEFAULT and our theme file is back in the skin), then the new
    signature is stored once everything matches again.
  * the AB Tools toggles call remember() so a switch made just before an
    update is never undone by it.

reconcile() runs inside every patch pass that covers AF3 (boot sweep, the
watchdog's post-update pass, the 30-min verify, Apply Patches). A colour
change makes Kodi reload the skin by itself, so it is not done here: it is
queued and patcher.reload_skin_if_pending() applies it in place of its own
ReloadSkin(), with the same safety checks (no OSD / dialog / page / first-run).
"""
import json
import os
import re

import xbmc
import xbmcvfs

SKIN_ID = 'skin.arctic.fuse.3'
COLORS_KEY = 'lookandfeel.skincolors'
BOOLS = ('abk.lucent', 'abk.lucentplayer', 'abk.lucent.ownfocus', 'abk.moonriseplayer',  # 4.12.136
         'abk.stats.aeon',                                                             # 5.2.75
         'abk.stats.spatial',                                                          # 5.2.87
         'abk.stats.hades')                                                            # 5.3.5
STRINGS = ('abk.lucent.glass',)
COLORS = 'colors'
LUCENT_THEMES = ('Lucent Glass', 'Lucent Glass AMOLED')
_DEFAULT = 'SKINDEFAULT'
_STATE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                      'plugin.program.abukarimtools', 'lucent_keep.json')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools LucentKeep] %s' % msg, level)


def _load():
    try:
        with open(_STATE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save(data):
    try:
        os.makedirs(os.path.dirname(_STATE), exist_ok=True)
        tmp = _STATE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=1, sort_keys=True)
        os.replace(tmp, _STATE)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def _skin_dir():
    try:
        from resources.lib import patcher
        d = patcher._resolve_addon_dir(SKIN_ID)
        if d:
            return d
    except Exception:
        pass
    return xbmcvfs.translatePath('special://home/addons/%s/' % SKIN_ID)


def _signature():
    """version|size|mtime of AF3's addon.xml ('' when unreadable)."""
    path = os.path.join(_skin_dir(), 'addon.xml')
    try:
        st = os.stat(path)
        with open(path, 'rb') as f:
            head = f.read(4096).decode('utf-8', 'replace')
    except OSError:
        return ''
    m = re.search(r'<addon\b[^>]*?\bversion="([^"]+)"', head, re.S)
    return '%s|%d|%d' % (m.group(1) if m else '', st.st_size, st.st_mtime_ns)


def _active():
    try:
        return xbmc.getSkinDir() == SKIN_ID
    except Exception:
        return False


def _colors():
    from resources.lib.af3_lucent_toggle import _rpc
    res = _rpc('Settings.GetSettingValue', {'setting': COLORS_KEY})
    return (res or {}).get('value') or _DEFAULT


def _theme_present(name):
    if not name or name == _DEFAULT:
        return True
    return os.path.isfile(os.path.join(_skin_dir(), 'colors', name + '.xml'))


def current():
    """The five values as the active AF3 has them now."""
    snap = {b: bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % b)) for b in BOOLS}
    for s in STRINGS:
        snap[s] = xbmc.getInfoLabel('Skin.String(%s)' % s) or ''
    snap[COLORS] = _colors()
    return snap


def remember(**values):
    """Called by the AB Tools toggles right after a switch (keys use '_' for
    '.', e.g. remember(abk_lucent=True, colors='Lucent Glass'))."""
    if not _active():
        return
    try:
        state = _load()
        snap = state.get('snap') or current()
        for k, v in values.items():
            snap[k.replace('_', '.') if k != COLORS else k] = v
        state['snap'] = snap
        state.setdefault('sig', _signature())
        _save(state)
    except Exception as e:
        _log('remember failed: %s' % e, xbmc.LOGWARNING)


def take_pending_colors():
    """The colour theme queued by reconcile(), or None. Cleared on read."""
    state = _load()
    want = state.pop('pending_colors', None)
    if want is not None:
        _save(state)
    if not want or not _active() or not _theme_present(want):
        return None
    return want


def apply_colors(value):
    """Set the colour theme (Kodi reloads the skin itself). True on success."""
    from resources.lib.af3_lucent_toggle import _rpc
    ok = _rpc('Settings.SetSettingValue', {'setting': COLORS_KEY, 'value': value}) is not None
    _log('colour theme restored -> %s%s' % (value, '' if ok else ' (FAILED)'),
         xbmc.LOGINFO if ok else xbmc.LOGWARNING)
    return ok


def reconcile():
    """Returns (ok, msg, wrote). Never raises."""
    tag = '[%s]' % SKIN_ID
    try:
        if not _active():
            return True, '%s Lucent keep: AF3 not the active skin - skipping.' % tag, False
        sig = _signature()
        now = current()
        state = _load()
        # 4.12.109: the Lucent Player is on by default - turned on once on
        # every box (the user's later choice in Toggles stays: one time only)
        if not state.get('lp_default'):
            state['lp_default'] = 1
            done = False
            if not now['abk.lucentplayer']:
                try:
                    from resources.lib import af3_lucentplayer_toggle
                    if af3_lucentplayer_toggle._files_present():
                        xbmc.executebuiltin('Skin.SetBool(abk.lucentplayer)')
                        from resources.lib import lucent_back
                        lucent_back.sync_keymap(True)
                        if state.get('snap'):
                            state['snap']['abk.lucentplayer'] = True
                        done = True
                except Exception as e:
                    _log('Lucent Player default: %s' % e, xbmc.LOGWARNING)
            _save(state)
            if done:
                from resources.lib import patcher
                patcher._mark_skin_reload()
                return True, '%s Patched OK: Lucent Player turned on (the default from 4.12.109)' % tag, True
        snap = state.get('snap')
        if not snap:
            # First run: take the box as it is. One repair: the Lucent Look
            # is on but the colours are stock = an earlier update already
            # dropped them (the bug this module fixes).
            snap = dict(now)
            if now['abk.lucent'] and now[COLORS] == _DEFAULT:
                snap[COLORS] = 'Lucent Glass'
                state['sig'] = ''       # treat as "after an update" right now
            else:
                state['sig'] = sig
            state['snap'] = snap
            _save(state)
            if state['sig'] == sig:
                return True, '%s Lucent keep: state recorded.' % tag, False
        if state.get('sig') == sig:
            if now != snap:             # the user changed something: adopt it
                state['snap'] = now
                _save(state)
            return True, '%s Lucent keep: already in place - skipping.' % tag, False

        # AF3 changed since the snapshot: put the Lucent state back.
        fixed = []
        for b in BOOLS:
            want = bool(snap.get(b, now[b]))
            if want != now[b]:
                xbmc.executebuiltin(('Skin.SetBool(%s)' if want else 'Skin.Reset(%s)') % b)
                fixed.append('%s=%s' % (b, 'on' if want else 'off'))
                if b == 'abk.lucentplayer':
                    try:
                        from resources.lib import lucent_back
                        lucent_back.sync_keymap(want)
                    except Exception as e:
                        _log('Back keymap sync failed: %s' % e, xbmc.LOGWARNING)
        for s in STRINGS:
            want = snap.get(s, now[s]) or ''
            if want != now[s]:
                xbmc.executebuiltin('Skin.SetString(%s,%s)' % (s, want) if want
                                    else 'Skin.Reset(%s)' % s)
                fixed.append('%s=%s' % (s, want or 'default'))
        want_c = snap.get(COLORS) or _DEFAULT
        colors_waiting = False
        if want_c != now[COLORS]:
            if now[COLORS] == _DEFAULT and _theme_present(want_c):
                state['pending_colors'] = want_c        # applied by reload_skin_if_pending
                fixed.append('colours=%s' % want_c)
                colors_waiting = True
            elif now[COLORS] == _DEFAULT:
                # theme file not back yet (patch failed?) - retry next pass
                _log('colour theme %s missing in the skin - retry later' % want_c,
                     xbmc.LOGWARNING)
                colors_waiting = True
            else:
                snap[COLORS] = now[COLORS]              # a real theme picked: keep it
        if fixed and snap.get('abk.lucent'):
            try:                        # TinyPPI glass panels follow the restored look
                from resources.lib import af3_lucent_toggle
                mode = 'amoled' if want_c == 'Lucent Glass AMOLED' else 'glass'
                af3_lucent_toggle.sync_ppi_glass(mode)
            except Exception:
                pass
        if not colors_waiting:
            state['sig'] = sig          # everything matches: settle on this version
        state['snap'] = snap
        _save(state)
        if fixed:
            # one reload for everything; a queued colour theme is set in its
            # place (Kodi reloads the skin itself on a colour change)
            from resources.lib import patcher
            patcher._mark_skin_reload()
            return True, ('%s Patched OK: Lucent interface restored after AF3 update (%s)'
                          % (tag, ', '.join(fixed))), True
        return True, '%s Lucent keep: AF3 updated, Lucent state already intact.' % tag, False
    except Exception as e:
        return False, '%s Lucent keep failed: %s' % (tag, e), False
