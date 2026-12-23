# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""af3_look_keep.py - ABUKARIM TOOLS (5.0.5)

Look page entry "After an Arctic Fuse 3 update": Ask (default) / Apply
automatically / Do nothing.

An AF3 update replaces addons/skin.arctic.fuse.3/ wholesale. Of the Look
page, most already comes back by itself: Font & Size (font_face / font_scale
reconcile) and the Glass look (lucent_keep) are put back by the patch run the
watchdog starts after the update, the loading waves are a skin bool plus an
always-on patch, and AB Tools' glass look lives in AB Tools, not in AF3.
What an update loses for good:

    New Look        the landscape section icons it copied into extras/icons
                    (its nodes, menus and hub settings live in addon_data and
                    the skin settings, but they are put back with it)
    Section icons   the black and white set copied over extras/icons
                    (icons_toggle; skin string NodeIcons.Mode = mono)

With New Look applied its icons replace the section icons, so only New Look
is applied again then; otherwise the black and white set when it is chosen.

The patch watchdog calls check() at boot and whenever AF3's addon.xml moves.
It acts once per AF3 copy (af3_look_keep.json 'af3_stamp': version + addon.xml
size/mtime, the watchdog's fingerprint, so a same-version reinstall counts),
and only when the files really are gone (New Look's icons, or the black and
white set, compared byte for byte with what is in AF3 now). Never while
something plays or a dialog is open - check() returns None and is asked again
on the next poll. "Ask" shows one yes/no naming what was removed; a "no" is
not asked again for that copy.

Replaces 5.0.4's New Look-only switch (af3_newlook.json 'auto': a box that
had it off starts with "Do nothing").
"""

import json
import os
import threading

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

AF3_ID = 'skin.arctic.fuse.3'
PROFILE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                       'plugin.program.abukarimtools')
STATE_FILE = os.path.join(PROFILE, 'af3_look_keep.json')

MODES = [('ask', 32667), ('auto', 32668), ('off', 32669)]
DEFAULT = 'ask'

_LOCK = threading.Lock()


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AF3LookKeep] %s' % msg, level)


def _load():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(**kw):
    try:
        d = _load()
        d.update(kw)
        os.makedirs(PROFILE, exist_ok=True)
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(d, f)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


# ---------------------------------------------------------------------------
# the setting
# ---------------------------------------------------------------------------

def get_mode():
    return 'auto'                           # 5.2.73: no setting any more - always put back
    m = _load().get('mode')
    if m in dict(MODES):
        return m
    try:                                    # 5.0.4's New Look switch, if it was off
        from resources.lib import af3_newlook
        if af3_newlook._load_state().get('auto') is False:
            return 'off'
    except Exception:
        pass
    return DEFAULT


def mode_label(mode=None):
    return T(dict(MODES)[mode or get_mode()])


def run():
    """Look -> After an Arctic Fuse 3 update."""
    cur = get_mode()
    keys = [m for m, _l in MODES]
    pick = xbmcgui.Dialog().select(T(32664), [T(l) for _m, l in MODES],
                                   preselect=keys.index(cur))
    if pick < 0 or keys[pick] == cur:
        return
    _save(mode=keys[pick])
    _log('after an AF3 update: %s' % keys[pick])
    xbmc.executebuiltin('Container.Refresh')


# ---------------------------------------------------------------------------
# what an update removed
# ---------------------------------------------------------------------------

def _stamp():
    """AF3's version + addon.xml size/mtime - the patch watchdog's own
    fingerprint, so a same-version reinstall counts as an update too."""
    try:
        from resources.lib import af3_newlook
        af3 = af3_newlook._af3_dir()
        if not af3:
            return ''
        st = os.stat(os.path.join(af3, 'addon.xml'))
        return '%s|%d|%d' % (af3_newlook._af3_version(), st.st_size,
                             st.st_mtime_ns)
    except Exception:
        return ''


def _newlook_lost():
    """New Look applied and at least one of its icons missing or different
    in AF3's extras/icons."""
    from resources.lib import af3_newlook
    if not af3_newlook.is_applied():
        return False
    af3, res = af3_newlook._af3_dir(), af3_newlook._res_dir()
    if not (af3 and res):
        return False
    pairs = af3_newlook._pairs(res, os.path.join(af3, 'extras', 'icons'))
    return any(not af3_newlook._same(src, dest) for src, dest, _r in pairs)


def _icons_lost():
    """Black and white section icons chosen, and AF3's live set is not them."""
    if xbmc.getSkinDir() != AF3_ID or \
            xbmc.getInfoLabel('Skin.String(NodeIcons.Mode)') != 'mono':
        return False
    from resources.lib import icons_toggle
    from resources.lib.af3_newlook import _same
    extras = icons_toggle._extras(AF3_ID)
    live, bw = os.path.join(extras, 'icons'), os.path.join(extras, 'icons_bw')
    for n in icons_toggle.NAMES:
        src = os.path.join(bw, n)
        if os.path.isfile(src) and not _same(src, os.path.join(live, n)):
            return True
    return False


def _todo():
    """['newlook'] or ['icons'] or [] - what this AF3 copy is missing.
    With New Look applied its icons replace the section icons."""
    try:
        from resources.lib import af3_newlook
        if af3_newlook.is_applied():
            return []      # 5.2.65: New Look is never applied automatically - only by hand
    except Exception as e:
        _log('New Look state not read: %s' % e, xbmc.LOGWARNING)
    try:
        return ['icons'] if _icons_lost() else []
    except Exception as e:
        _log('section icons not read: %s' % e, xbmc.LOGWARNING)
        return []


def _kept():
    """Name of the look this AF3 copy still has whole after an update, or ''."""
    try:
        from resources.lib import af3_newlook
        if af3_newlook.is_applied():
            return T(32494)
        if xbmc.getSkinDir() == AF3_ID and \
                xbmc.getInfoLabel('Skin.String(NodeIcons.Mode)') == 'mono':
            return T(32671)
    except Exception:
        pass
    return ''


def _names(todo):
    return T(32494) if todo == ['newlook'] else T(32671)


def _apply_icons():
    from resources.lib import icons_toggle
    extras = icons_toggle._extras(AF3_ID)
    live, bw = os.path.join(extras, 'icons'), os.path.join(extras, 'icons_bw')
    if not (os.path.isdir(live) and os.path.isdir(bw)):
        return False
    n = icons_toggle._apply(bw, live)
    _log('black and white section icons: %d copied' % n)
    icons_toggle._bust_texture_cache(live)
    from resources.lib.settings_engine import safe_reload_skin
    safe_reload_skin(reopen=False)
    return n > 0


def _apply(todo):
    if todo == ['newlook']:
        from resources.lib import af3_newlook
        return af3_newlook.apply(silent=True, auto=True)
    return _apply_icons()


def _busy(mode):
    """Playback; for "Ask" also a dialog / text entry the user is in (the
    automatic re-apply needs no dialog of its own, its skin reload waits by
    itself)."""
    cond = 'Player.HasMedia | Window.IsActive(fullscreenvideo)'
    if mode == 'ask':
        cond += ' | System.HasActiveModalDialog | Window.IsActive(virtualkeyboard)'
    if xbmc.getCondVisibility(cond):
        return True
    # 5.0.7: not while the skin is still rebuilding its menus after the update
    # (New Look starts a rebuild of its own; two at once made AF3 reload in a
    # loop on a slow box)
    try:
        from resources.lib import skin_rebuild
        return bool(skin_rebuild.busy() or skin_rebuild.pending())
    except Exception:
        return False


def check():
    """Called by the patch watchdog. True = applied again, False = nothing to
    do, None = ask again on the next poll. Never raises."""
    try:
        from resources.lib import af3_newlook
        stamp = _stamp()
        if not stamp:
            return False
        ver = stamp.split('|', 1)[0]
        st = _load()
        last = st.get('af3_stamp')
        if last is None:
            # first run of 5.0.5: no copy known yet - still put back what this
            # one is missing (it may have come in with this very start)
            last = ''
        elif stamp == last:
            return False
        mode = get_mode()
        todo = _todo() if mode != 'off' else []
        if not todo:
            _save(af3_stamp=stamp)
            # 5.1.1: an update that left the look whole was silent, which read
            # as "the question no longer shows" (the AF3 zip already carries
            # New Look's icons). Say so once per update.
            if last and mode != 'off':
                kept = _kept()
                if kept:
                    _log('Arctic Fuse 3 %s (%s): %s still applied, nothing to put back'
                         % (ver, 'reinstalled' if last.split('|', 1)[0] == ver else 'updated', kept))
                    xbmcgui.Dialog().notification('Arctic Fuse 3', T(32673) % (kept, ver),
                                                  xbmcgui.NOTIFICATION_INFO, 5000)
            return False
        if _busy(mode):
            return None
        if not _LOCK.acquire(False):
            return None
        try:
            _log('Arctic Fuse 3 %s (%s) lost: %s; mode %s'
                 % (ver, 'reinstalled' if last.split('|', 1)[0] == ver else 'updated',
                    ', '.join(todo), mode))
            if mode == 'ask' and not xbmcgui.Dialog().yesno(
                    'Arctic Fuse 3', T(32670) % (ver, _names(todo))):
                _log('not applied again (answered no)')
                _save(af3_stamp=stamp)
                return False
            ok = _apply(todo)
            _save(af3_stamp=stamp)
            _log('applied again: %s' % ok)
            if ok and todo != ['newlook']:      # New Look shows its own toast
                xbmcgui.Dialog().notification('Arctic Fuse 3', T(32666),
                                              xbmcgui.NOTIFICATION_INFO, 4000)
            return bool(ok)
        finally:
            _LOCK.release()
    except Exception as e:
        _log('check failed: %s' % e, xbmc.LOGWARNING)
        return False
