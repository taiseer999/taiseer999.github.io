# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
patch_watchdog.py – ABUKARIM TOOLS

Keeps the patcher's work alive automatically.

A Kodi add-on update replaces the add-on folder wholesale, so every patch we
applied to that add-on is gone the moment it updates — until now the user had
to remember to open ABUKARIM TOOLS → Apply Patches by hand.

Kodi exposes no Python-visible "add-on was updated" event (xbmc.Monitor only
forwards the JSON-RPC notification set, which has no add-on install/update
member), so this is a cheap poller instead:

    * every POLL_SECONDS, stat() addon.xml of each add-on that PATCHES targets
      and read its version — that is 6 stat() calls, no file reads at all
    * when a signature changes, wait for the folder to stop changing (an
      update is still unpacking for a second or two), then re-run ONLY that
      add-on's patch entries, silently
    * every FULL_VERIFY_SECONDS, run the whole default patch set anyway as a
      belt-and-braces sweep — every entry is idempotent (already_patched_check)
      so a verify pass that finds nothing wrong writes nothing

State lives in addon_data/plugin.program.abukarimtools/patch_state.json. If it
is missing or unreadable the first pass simply treats everything as changed,
which is harmless: patching is idempotent.

Only the DEFAULT (ungrouped) patch set is auto-applied. Optional groups such
as 'redlight' stay manual by design — they are a user choice, not a fix, and
silently re-applying an opt-in patch after an update would be a surprise.
"""

import json
import os
import re
import time

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib.i18n import T
import xbmcvfs

from resources.lib import patcher

from resources.lib import paths as _paths
ADDON_NAME  = 'ABUKARIM TOOLS'
ADDON_ICON  = _paths.ICON
PROFILE     = _paths.PROFILE
STATE_FILE  = os.path.join(PROFILE, 'patch_state.json')
ADDONS_DIR  = os.path.join(xbmcvfs.translatePath('special://home/'), 'addons')

POLL_SECONDS        = 5       # signature check — stat() only (4.12.101: was 15)
SETTLE_SECONDS      = 2       # gap between stability probes after a change (4.12.101: was 5)
SETTLE_MAX_SECONDS  = 120     # give up waiting for a folder to go quiet
WATCHDOG_PROP       = 'abukarimtools.watchdog.alive'
FULL_VERIFY_SECONDS = 1800    # 30 min belt-and-braces sweep
BOOT_DELAY_SECONDS  = 8       # let Kodi's own startup add-on updates finish (4.12.101: was 20)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AutoPatch] %s' % msg, level)


def _notify_after_update(changed, failed):
    """4.12.104: after an AB Tools update, one notice that the patches were
    checked - also when every patch was already in place (no notice came, so
    an update looked like it had done nothing; kodi.log 2026-12-01 06:39:13)."""
    stamp = os.path.join(PROFILE, 'patch_notice.version')
    try:
        cur = _paths.version() or ''
    except Exception:
        return
    try:
        with open(stamp, 'r', encoding='utf-8') as f:
            last = f.read().strip()
    except OSError:
        last = ''
    if not cur or cur == last:
        return
    try:
        os.makedirs(PROFILE, exist_ok=True)
        with open(stamp, 'w', encoding='utf-8') as f:
            f.write(cur)
    except OSError:
        return
    if not last:
        return                          # first run of this feature / fresh install: stamp only
    if changed:
        return                          # _run_pass already said "re-applied"
    _notify(T(32440) % (cur, failed) if failed else T(32439) % cur)


def _notify(message, seconds=6000):
    try:
        xbmcgui.Dialog().notification(ADDON_NAME, message, ADDON_ICON, seconds)
    except Exception:
        pass


# ---------------------------------------------------------------------------
_MISSING_ADDONS = set()   # ids Kodi has already told us it does not know


def _addon_path(addon_id):
    """Resolve an add-on's folder, preferring Kodi's own registry.

    Ordering matters for the log, not just for speed.  xbmcaddon.Addon('plugin.program.abukarimtools') on an
    id Kodi does not know writes "EXCEPTION: Unknown addon id '<x>'" into
    kodi.log from the C++ side *before* the Python exception reaches our
    except: clause, so catching it is not enough to keep the log clean.  With a
    30s poll and two uninstalled targets that was ~2 lines every sweep, which
    buries real errors.

    So: try the standard folder first (cheap, silent, and the answer in almost
    every case), and only consult the registry when it is absent - that still
    covers portable installs and non-default addon directories.  Once Kodi has
    disowned an id, remember it and stop asking, so a genuinely missing add-on
    costs one log line per session instead of one per sweep.
    """
    local = os.path.join(ADDONS_DIR, addon_id)
    if os.path.isdir(local):
        return local
    if addon_id in _MISSING_ADDONS:
        return None
    # 3.1.0.30: System.HasAddon is a silent GUI-condition check. Without it the
    # registry call below logged "EXCEPTION: Unknown addon id" on every menu
    # open, because the miss cache only lives for one plugin invocation.
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % addon_id):
        _MISSING_ADDONS.add(addon_id)
        return None
    try:
        path = xbmcaddon.Addon(addon_id).getAddonInfo('path')
        path = xbmcvfs.translatePath(path)
        if path and os.path.isdir(path):
            return path
    except Exception:
        pass
    _MISSING_ADDONS.add(addon_id)
    return None


def _signature(addon_id):
    """Cheap fingerprint of an installed add-on.

    version + addon.xml size/mtime. An update, a downgrade and a same-version
    reinstall all rewrite addon.xml, so all three are caught; nothing else
    touches it, so idle boxes never trigger a pass.

    Returns None when the add-on is not installed (or is mid-uninstall) — a
    missing target is not an error, the patch entry for it just no-ops.
    """
    path = _addon_path(addon_id)
    if not path:
        return None

    # Version straight from addon.xml - no xbmcaddon.Addon(<other id>) call on
    # every poll (see patcher._resolve_addon_dir for why that is avoided).
    xml_path = os.path.join(path, 'addon.xml')
    try:
        st = os.stat(xml_path)
        with open(xml_path, 'rb') as f:
            head = f.read(4096).decode('utf-8', 'replace')
    except OSError:
        return None
    m = re.search(r'<addon\b[^>]*?\bversion="([^"]+)"', head, re.S)
    version = m.group(1) if m else ''

    return '%s|%d|%d' % (version, st.st_size, st.st_mtime_ns)


def _signatures(addon_ids):
    return {a: _signature(a) for a in addon_ids}


def _load_state():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_state(state):
    try:
        os.makedirs(PROFILE, exist_ok=True)
        tmp = STATE_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, sort_keys=True)
        os.replace(tmp, STATE_FILE)          # atomic: never a half-written state
    except Exception as e:
        _log('Could not write state file: %s' % e, xbmc.LOGWARNING)


def _wait_until_settled(monitor, addon_ids):
    """Block until the given add-ons' signatures stop moving.

    Kodi unpacks an update into the live folder, so the instant we notice a
    change the files may still be arriving. Patching mid-unpack would either
    fail to find the target string or be overwritten a second later.
    """
    waited = 0
    previous = _signatures(addon_ids)
    while waited < SETTLE_MAX_SECONDS:
        if monitor.waitForAbort(SETTLE_SECONDS):
            return None
        waited += SETTLE_SECONDS
        current = _signatures(addon_ids)
        if current == previous:
            return current
        previous = current
    _log('Folder still changing after %ds — patching anyway.' % SETTLE_MAX_SECONDS,
         xbmc.LOGWARNING)
    return previous


# ---------------------------------------------------------------------------
def _installed(addon_ids):
    """Filter to the add-ons actually present — an absent target is not a
    failure, and reporting it as one every sweep would bury real ones."""
    return [a for a in addon_ids if _addon_path(a)]


_FIRST_RUN_LOCK = os.path.join(
    xbmcvfs.translatePath('special://profile/addon_data/'
                          'plugin.program.abukarimtools/'), 'first_run.lock')


def first_run_active():
    """True while a first-run sequence holds its lock (and the lock is fresh:
    a lock older than 2 h is an abandoned one from a crash). Sweeps and their
    toasts must not run under the setup dialogs."""
    try:
        return patcher.first_run_lock_active()      # 5.2.26: this session only
    except Exception:
        return False


def _run_pass(addon_ids=None, reason=''):
    """Apply the default patch set (optionally narrowed) and report."""
    addon_ids = _installed(addon_ids or patcher.target_addon_ids())
    if not addon_ids:
        return 0, 0
    try:
        ok, failed, changed, _results = patcher.apply_set(addon_ids=addon_ids)
    except Exception as e:
        _log('Patch pass crashed (%s): %s' % (reason, e), xbmc.LOGERROR)
        return 0, 0

    # A write into the active skin only shows after ReloadSkin (Kodi reads the
    # skin XML once at load). Deferred automatically if unsafe right now.
    patcher.reload_skin_if_pending()

    if changed:
        _log('%s: re-applied %d patch(es), %d failed.' % (reason, changed, failed))
        _notify(T(30290))
    elif failed:
        _log('%s: %d patch(es) FAILED, %d OK.' % (reason, failed, ok),
             xbmc.LOGWARNING)
    return changed, failed


def _newlook_after_af3_update():
    """5.0.4/5.0.5: put back what an AF3 update removed from the Look page
    (af3_look_keep decides: ask / apply automatically / nothing). Returns True
    while it still has to be asked again (playback, a dialog open)."""
    try:
        from resources.lib import af3_look_keep
        return af3_look_keep.check() is None
    except Exception as e:
        _log('Look check after AF3 update failed (ignored): %s' % e, xbmc.LOGWARNING)
        return False


def _release_af3_build(reason):
    """5.2.62: the patches for the installed AF3 are in - let its single menu
    build run (af3_build_hold). Never raises."""
    linked = 0
    if reason:
        # 5.2.63: New Look for good - the menus read their icons from the
        # resource add-on, so an AF3 update has none to take away
        try:
            from resources.lib import af3_icon_link
            linked = af3_icon_link.link_nodes()
        except Exception as e:
            _log('icon link failed (ignored): %s' % e, xbmc.LOGWARNING)
    try:
        from resources.lib import af3_build_hold
        started = False
        if reason or af3_build_hold.held():
            started = af3_build_hold.release(reason)
        if linked and not started:
            from resources.lib import skin_rebuild
            skin_rebuild.force('skin.arctic.fuse.3')
    except Exception as e:
        _log('AF3 build release failed (ignored): %s' % e, xbmc.LOGWARNING)


def patch_after_install(reason='post-install'):
    """Silent default-set sweep right after the Skin Portal / Add-on Portal
    installs something, so a freshly installed skin/add-on is patched at once
    instead of waiting for the watchdog poll (or for the menu self-heal when
    the service is not running). Idempotent; never raises."""
    try:
        return _run_pass(reason=reason)
    except Exception as e:
        _log('post-install sweep failed (%s): %s' % (reason, e), xbmc.LOGWARNING)
        return 0, 0


def watch(monitor):
    """Main loop. Returns when Kodi asks the service to abort."""
    # Log immediately, BEFORE the boot delay, so the log proves the watchdog
    # is alive even if the log is captured in the first minute. (Previously the
    # first line appeared only after BOOT_DELAY_SECONDS, so a short boot log
    # looked identical to a watchdog that never started.)
    targets = patcher.target_addon_ids()
    _log('Watchdog started. Watching %d add-on(s): %s. Boot delay %ds before '
         'first sweep.' % (len(targets), ', '.join(targets), BOOT_DELAY_SECONDS))

    # 4.12.37: tell the menu self-heal that a live watchdog owns patching
    # this session (the menu then skips its own full sweep at boot).
    # (one PID for every interpreter in kodi.bin, so a per-copy token: an
    # older copy stopping after an update must not clear the new copy's flag)
    token = 'wd-%d' % int(time.time() * 1000)
    try:
        xbmcgui.Window(10000).setProperty(WATCHDOG_PROP, token)
    except Exception:
        pass
    try:
        _watch(monitor, targets)
    finally:
        try:
            if xbmcgui.Window(10000).getProperty(WATCHDOG_PROP) == token:
                xbmcgui.Window(10000).clearProperty(WATCHDOG_PROP)
        except Exception:
            pass


def watchdog_alive():
    """True while a watchdog loop is running in this Kodi session."""
    try:
        return bool(xbmcgui.Window(10000).getProperty(WATCHDOG_PROP))
    except Exception:
        return False


def _watch(monitor, targets):
    if monitor.waitForAbort(BOOT_DELAY_SECONDS):
        return

    # Never sweep underneath a running first-run: wait it out.
    if first_run_active():
        _log('First-run in progress — boot sweep deferred until it finishes.')
    while first_run_active():
        if monitor.waitForAbort(5):
            return

    state       = _load_state()
    last_verify = 0.0

    # Boot sweep: catches updates that happened while Kodi was closed, and
    # any patch that went missing for a reason we never saw. Always runs —
    # auto-patching has no kill switch (it is a fix, not a user option).
    # 4.12.37: a full run that finished moments ago (menu opened during the
    # boot delay) already did this pass - do not repeat it.
    _age = patcher.last_run_age()
    skipped = _age is not None and _age < 120
    if skipped:
        _log('Boot sweep: a patch run finished %ds ago - skipped.' % _age)
        changed = failed = 0
    else:
        changed, failed = _run_pass(reason='boot sweep')
        if not changed and not failed:
            _log('Boot sweep: all patches already in place (nothing to do).')
    _notify_after_update(changed, failed)
    if skipped:
        # 5.2.62: keep the last saved signatures. AB Tools and AF3 updated
        # together (kodi.log 2026-12-22 15:09): the run 27 s earlier patched
        # the old AF3, the new one landed after it, and a fresh baseline here
        # hid that update until the 30-min verify. An add-on that moved since
        # the saved state is now caught by the first poll below.
        cur = _signatures(targets)
        for a in targets:
            if a not in state:
                state[a] = cur.get(a)
    else:
        state = _signatures(targets)
    _save_state(state)
    last_verify = time.time()
    # 5.0.4: AF3 may have updated while Kodi was closed
    newlook_pending = _newlook_after_af3_update()
    # 5.2.64: New Look is AF3's own from 55.60.0 - its menus go in once
    try:
        from resources.lib import af3_newlook
        if not newlook_pending and af3_newlook.once_pending() \
                and xbmc.getSkinDir() == 'skin.arctic.fuse.3':
            _log('New Look built into AF3 - putting its menus in once')
            af3_newlook.apply(silent=True, auto=True)
    except Exception as e:
        _log('New Look once failed (ignored): %s' % e, xbmc.LOGWARNING)
    _release_af3_build('boot sweep')

    from resources.lib import svc_state
    while not monitor.abortRequested():
        if monitor.waitForAbort(POLL_SECONDS):
            break
        # 3.2.18: a newer service copy took over after an update - stop here
        if not svc_state.still_mine():
            _log('Newer service copy is live (%s) - this watchdog stops.'
                 % svc_state.current())
            break

        # Hold off while first-run is on screen; state is not updated, so any
        # change that happened meanwhile is still detected afterwards.
        if first_run_active():
            continue

        # 4.12.22: a menu rebuild rewrites the AF3 generated includes mid-
        # session; put the static widget targets back before they can hang Kodi.
        try:
            from resources.lib import af3_static_targets
            if af3_static_targets.poll() and patcher._is_active_skin('skin.arctic.fuse.3'):
                patcher._mark_skin_reload()
        except Exception as e:
            _log('static-target poll failed (ignored): %s' % e, xbmc.LOGWARNING)

        # 5.2.29: a rebuild of ours that finished owes its skin reload
        try:
            from resources.lib import skin_rebuild as _sr
            _sr.reload_owed()
        except Exception as e:
            _log('owed reload check failed (ignored): %s' % e, xbmc.LOGWARNING)

        # Retry a skin reload that was deferred (playback / modal dialog).
        patcher.reload_skin_if_pending()

        # 5.0.7: a skin rebuild held while another build was running
        try:
            from resources.lib import skin_rebuild
            skin_rebuild.run_pending()
        except Exception as e:
            _log('held rebuild check failed (ignored): %s' % e, xbmc.LOGWARNING)

        # 5.0.4: a New Look re-apply that waited for playback to stop
        if newlook_pending:
            newlook_pending = _newlook_after_af3_update()

        try:
            current = _signatures(targets)
        except Exception as e:
            _log('Signature scan failed (ignored): %s' % e, xbmc.LOGWARNING)
            continue

        changed_ids = [a for a in targets if current.get(a) != state.get(a)]

        if changed_ids:
            _log('Change detected: %s' % ', '.join(changed_ids))
            settled = _wait_until_settled(monitor, changed_ids)
            if settled is None:
                break                       # aborting
            # Re-patch only the add-ons that moved.
            _run_pass(addon_ids=changed_ids, reason='update of %s'
                      % ', '.join(changed_ids))
            if 'skin.arctic.fuse.3' in changed_ids:          # 5.0.4
                newlook_pending = _newlook_after_af3_update()
            state.update(_signatures(targets))
            _save_state(state)
            last_verify = time.time()
            if 'skin.arctic.fuse.3' in changed_ids:          # 5.2.62
                _release_af3_build('update')
            continue

        # 5.2.62: AF3 became the active skin with a build still held
        _release_af3_build('')

        if time.time() - last_verify >= FULL_VERIFY_SECONDS:
            _run_pass(reason='periodic verify')
            state = _signatures(targets)
            _save_state(state)
            last_verify = time.time()

    _log('Watchdog stopped.')
