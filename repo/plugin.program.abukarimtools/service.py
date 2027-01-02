# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
service.py – ABUKARIM TOOLS first-run automation.

NOTE: the AUTOMATIC first-run at boot is currently DISABLED via the
AUTO_FIRST_RUN switch below (it caused problems in the field). The service
still runs on every boot for its other duties (post-update restart, autostart
cleanup, Arabic fallback font, and the auto-patch watchdog), but it no longer
arms or runs setup on its own. Setup is now manual only — the Tools menu item
or RunScript(plugin.program.abukarimtools, firstrun). The description below
documents the behaviour that AUTO_FIRST_RUN=True would restore.

Runs as a Kodi service on every start. It only does something when the
one-shot flag file (shipped inside the build's userdata) is present:

    special://profile/addon_data/plugin.program.abukarimtools/first_run.flag

The flag is extracted together with the build, so it exists exactly once:
on the first Kodi start after a fresh build install. The service then:

    1. Waits for Kodi's home window and for the ABUKARIM wizard to finish
       its own first-run work (enable_addons / backup_gui_skin).
    2. Deletes the flag (guarantees the sequence never repeats).
    3. Runs the Binary Installer silently (resources/lib/binary_installer.py).
    4. Shows a popup: Restore Backup / Skip.
         - Restore -> backup_manager.py restore flow
    5. Opens the Add-on Portal (resources/lib/addon_portal.py) so the user
       can tick the video add-ons they want (Back = skip).
    5b. Asks which AF3 shortcuts to use (resources/lib/af3_shortcuts.py):
        Light = keep addon_data/script.skinvariables, Moderate / Full =
        replace it from ABUKARIM Wizard No Wipe Option 1 / Option 2.
    (3.2.64: the Skin Installer runs FIRST, before step 1, and setup then
    continues in Arabic in that skin.)
    5c. Trakt Lists (resources/lib/trakt_hubs.py): Original = hubs as
        shipped, Custom = the user's Trakt likes + picked best lists in the
        AF3 Movies / TV / Korean hubs (Home page untouched).
    6. Applies patches (so freshly installed add-ons get patched too).
    7. Opens the Skin Installer last (resources/lib/skin_installer.py).
"""

import os
import sys
import threading
import time
import traceback

import xbmc
xbmc.log('[AbukarimTools Service] process started', xbmc.LOGINFO)   # 3.2.15: before any add-on-manager call
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

from resources.lib import paths as _paths
_paths.ensure_tempdir()      # 4.12.122: Android has no /tmp


class _LazyAddon(object):
    """xbmcaddon.Addon only when really needed (never at import)."""
    _a = None

    def __getattr__(self, name):
        if _LazyAddon._a is None:
            _LazyAddon._a = xbmcaddon.Addon('plugin.program.abukarimtools')
        return getattr(_LazyAddon._a, name)


ADDON       = _LazyAddon()
ADDON_NAME  = 'ABUKARIM TOOLS'
ADDON_PATH  = _paths.ADDON_PATH
PROFILE     = _paths.PROFILE
FLAG_FILE   = os.path.join(PROFILE, 'first_run.flag')


# Marker written once first-run has completed, so it can never repeat (this is
# what stops the skin's startup from re-triggering the whole sequence in a
# loop). A separate lock guards against two launches overlapping.
DONE_FILE = os.path.join(PROFILE, 'first_run.done')
LOCK_FILE = os.path.join(PROFILE, 'first_run.lock')

# Self-trigger: a new build apply replaces the addons/ folder wholesale, so a
# version string shipped INSIDE the addon is always fresh after an install.
# We compare it against a copy stored in addon_data; if they differ (or the
# addon_data copy is missing — e.g. wiped by the build's restore), a new build
# was applied and we (re)create the first-run flag. The wipe can only REMOVE
# LAST_BUILD_FILE, which makes first-run more likely to fire, never less, so the
# trigger is immune to the addon_data wipe.
BUILD_ID_FILE   = os.path.join(ADDON_PATH, 'resources', 'build.id')   # shipped
LAST_BUILD_FILE = os.path.join(PROFILE, 'last_build.id')              # addon_data

WIZARD_ID   = 'plugin.program.ABUKARIMwizard'

# --------------------------------------------------------------------------
# Master switch for the AUTOMATIC first-run at boot.
#
# When False (current setting) the service NEVER arms or runs the first-run
# sequence by itself on startup, and never force-switches the UI language on
# boot. It caused too many problems in the field: the build.id self-trigger
# below re-armed on any build.id/done-marker mismatch (fresh apply, wiped
# addon_data, or a run interrupted by a crash/power-cycle), so setup could
# fire unexpectedly or loop, and the CoreELEC path auto-reboots at the end.
#
# Manual setup is UNAFFECTED — the menu item (default.py -> first_run) and
# RunScript(plugin.program.abukarimtools, firstrun) both call run_now()
# directly and still work exactly as before. Flip this back to True only if
# you deliberately want boot-time auto setup again.
AUTO_FIRST_RUN = False

# How long (seconds) to wait for Kodi/wizard to settle before starting.
STARTUP_TIMEOUT = 180
# If the Home window still isn't visible after this many seconds (e.g. the
# CoreELEC first-boot wizard is on screen), start anyway instead of waiting
# the full STARTUP_TIMEOUT. macOS/normal boots start the moment Home appears,
# so this only affects the *ELEC 'takes forever' case.
STARTUP_GRACE = 30

# A LOCK_FILE older than this is treated as abandoned rather than "another
# run in progress". Nothing in _run_steps legitimately runs anywhere close to
# this long even counting the _wait_no_modal(timeout=600) worst case, so a
# lock still present past this ceiling means the process that wrote it died
# without reaching the finally block that clears it — a Kodi crash, kernel
# panic, or hard power-cycle mid-sequence, all of which this box is prone to.
# Without this, one interrupted run wedges every future automatic AND manual
# attempt forever, silently (see [AbukarimTools FirstRun] "lock present"
# repeating in the log with no user-visible symptom at all).
STALE_LOCK_SECONDS = 1800  # 30 minutes


def _lock_is_stale():
    """True if LOCK_FILE exists but is old enough to be an abandoned lock
    from an interrupted run rather than one that's genuinely still active."""
    try:
        age = time.time() - os.path.getmtime(LOCK_FILE)
    except OSError:
        return False  # doesn't exist -> not stale, just absent
    if _lock_owner() != _LOCK_OWNER:
        return True   # 5.2.26: written by an earlier Kodi session
    return age > STALE_LOCK_SECONDS


def _clear_stale_lock(context):
    """If LOCK_FILE is stale, remove it and log why. Returns True if a lock
    remains (still fresh, a run is genuinely in progress)."""
    if not os.path.exists(LOCK_FILE):
        return False
    if _lock_is_stale():
        age = time.time() - os.path.getmtime(LOCK_FILE)
        _log('%s: stale lock (%.0fs old) found — a previous run was likely '
             'interrupted (crash/reboot) before it could finish. Clearing '
             'it and proceeding.' % (context, age), xbmc.LOGWARNING)
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
        return False
    return True


# 5.2.26: the lock names the Kodi process that wrote it. Every add-on's Python
# runs inside kodi.bin, so os.getpid() is the same for the whole session and
# changes on every Kodi start. No first-run survives a Kodi restart, so a lock
# from another process is always abandoned - fresh install log 2026-12-17
# 09:01: the build booted with a leftover lock ("TinyPPI check: setup running"
# with no run started), which parked the auto-patch watchdog for 2 h and held
# back TinyPPI / flags / Najd / settings checks. The 30-min age rule alone
# could not catch it: the lock was minutes old.
_LOCK_OWNER = 'pid:%d' % os.getpid()


def _lock_owner():
    try:
        with open(LOCK_FILE, 'r') as f:
            return f.read().strip()
    except OSError:
        return None


def _clear_foreign_lock():
    """Boot: drop a first-run lock left by an earlier Kodi session."""
    owner = _lock_owner()
    if owner is None or owner == _LOCK_OWNER:
        return
    _log('Leftover first-run lock from an earlier session (%s) - removed.'
         % (owner or 'no owner'), xbmc.LOGWARNING)
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools FirstRun] %s' % msg, level)


# --------------------------------------------------------------------------
# Readiness helpers
# --------------------------------------------------------------------------
def _wizard_first_run_done():
    """
    True when the ABUKARIM wizard has finished (or will not run) its own
    first-run routine, so our dialogs won't fight with its dialogs.
    """
    try:
        wiz = xbmcaddon.Addon(WIZARD_ID)
        return wiz.getSetting('firstrun') != 'true'
    except Exception:
        # Wizard not installed / not enabled -> nothing to wait for
        return True


def _wait_until_ready(monitor):
    """Decide when it's safe to start the first-run sequence.

    Fast path (macOS / normal boot): start as soon as the Home window is
    visible and the ABUKARIM wizard has finished — usually only a few seconds.

    CoreELEC/LibreELEC: on a fresh box the *ELEC first-boot wizard owns the
    screen, so Home never reports visible for a long time and the old code sat
    here for the full STARTUP_TIMEOUT (that's the 'takes forever to start').
    To avoid that, we also start after a short GRACE period even if Home isn't
    detected — the sequence's own per-step modal waits keep it from colliding
    with anything still on screen.
    """
    waited = 0
    _log('Waiting for system to settle before first-run (grace=%ss, '
         'max=%ss)…' % (STARTUP_GRACE, STARTUP_TIMEOUT))
    while not monitor.abortRequested() and waited < STARTUP_TIMEOUT:
        home_visible = xbmc.getCondVisibility('Window.IsVisible(home)')
        if home_visible and _wizard_first_run_done():
            # Fast path (macOS / normal boot): wizard already done and we're on
            # the home screen — start right away after a short settle.
            _log('Home screen ready — starting first-run now.')
            if monitor.waitForAbort(5):
                return False
            return True
        # Fallback for CoreELEC/LibreELEC: the ABUKARIM build wizard can run a
        # long first-boot routine, and Home stays hidden behind it, so neither
        # condition above becomes true for a long time. After the grace period,
        # start anyway. We no longer require the wizard to report 'done' here —
        # the sequence's own per-step modal waits keep it from colliding with
        # any wizard dialog still on screen, and it stops the skin step from
        # being blocked indefinitely.
        if waited >= STARTUP_GRACE:
            _log('Grace period (%ss) elapsed without a clear home screen — '
                 'starting the first-run sequence anyway.' % STARTUP_GRACE)
            if monitor.waitForAbort(2):
                return False
            return True
        if monitor.waitForAbort(2):
            return False
        waited += 2
    # Timeout: continue anyway unless Kodi is shutting down
    return not monitor.abortRequested()


# --------------------------------------------------------------------------
# Sequence steps
# --------------------------------------------------------------------------
def _step_patcher(monitor):
    try:
        from resources.lib import patcher
        _log('Applying patches…')
        patcher.run()
        return True
    except Exception:
        _log('Patcher failed:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().notification(
            ADDON_NAME, T(30053),
            xbmcgui.NOTIFICATION_ERROR, 6000)
        return False


def _step_guarded(name, fn):
    """Run one optional 3.2 step; a crash is logged and setup continues."""
    try:
        return fn()
    except Exception:
        _log('Step %s crashed (ignored):\n%s' % (name, traceback.format_exc()),
             xbmc.LOGERROR)
        return None


def _confirm_skip(step_name):
    """3.4.21: "Skip this step?" - True = skip, False = show the step again.
    A crash here must never block setup, so it falls back to skipping."""
    try:
        from resources.lib import skip_guard
        return skip_guard.confirm(step_name)
    except Exception:
        _log('Skip confirmation crashed (skipping):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)
        return True


def _step_addon_portal():
    try:
        from resources.lib import addon_portal
        # One question first: the preset decides what the portal pre-ticks.
        preselect = set()
        try:
            from resources.lib import presets
            while True:
                preset = presets.choose()
                # 3.4.21: Back on the preset list asks before skipping it.
                if preset is not None or _confirm_skip(T(30764)):
                    break
            preselect = presets.addon_selection(preset)
        except Exception:
            _log('Preset step failed (portal opens unticked):\n%s'
                 % traceback.format_exc(), xbmc.LOGWARNING)
        _log('Opening Add-on Portal… (preselect=%s)' % sorted(preselect))
        # first_run=True: no restart recommendation at the end (the sequence
        # still has steps to run; the caller handles the final reboot).
        # confirm_skip: closing the portal without installing asks first.
        addon_portal.run(first_run=True, preselect=preselect,
                         confirm_skip=lambda: _confirm_skip(T(30021)))
        return True
    except Exception:
        _log('Add-on Portal failed:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().notification(ADDON_NAME, T(30060),
                                      xbmcgui.NOTIFICATION_ERROR, 6000)
        return False


def _step_phone(monitor):
    """3.3.7: offer to finish the setup from the phone (QR + local page).
    Returns the set of sections done there; the TV steps for those are
    skipped. Back / On the TV / any failure = empty set (TV flow as before)."""
    try:
        yes = False
        for attempt in range(1, 4):
            _wait_no_modal(monitor)
            started = time.time()
            yes = xbmcgui.Dialog().yesno(T(30730), T(30734),
                                         yeslabel=T(30735), nolabel=T(30736))
            if yes or time.time() - started > 1.5:
                break
            _log('Phone question dismissed instantly (attempt %d)' % attempt)
            _settle(monitor, 2)
        if not yes:
            _log('Setup continues on the TV.')
            return set()
        _overlay('pause', 'phone setup applies changes')
        from resources.lib import phone_setup
        done = phone_setup.run(first_run=True)
        _settle(monitor, 2)
        return done
    except Exception:
        _log('Phone setup failed (TV flow continues):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)
        return set()


def _step_af3_shortcuts(monitor):
    """Widgets Layout / ترتيب الودجات: Light / Moderate / Full."""
    try:
        from resources.lib import af3_shortcuts
        af3_shortcuts.run_step(wait_clear=lambda: _wait_no_modal(monitor),
                               settle=lambda s: _settle(monitor, s))
        return True
    except Exception:
        _log('AF3 shortcuts step failed:\n%s' % traceback.format_exc(),
             xbmc.LOGERROR)
        return False


def _step_trakt_hubs(monitor):
    """Trakt Lists / قوائم تراكت: Original / Custom (Movies, TV, Korean hubs)."""
    try:
        from resources.lib import trakt_hubs
        trakt_hubs.run_step(wait_clear=lambda: _wait_no_modal(monitor),
                            settle=lambda s: _settle(monitor, s))
        return True
    except Exception:
        _log('Trakt Lists step failed:\n%s' % traceback.format_exc(),
             xbmc.LOGERROR)
        return False


def _step_skin_installer():
    try:
        from resources.lib import skin_installer
        _log('Opening Skin Installer…')
        # first_run=True: the portal closes itself after a successful
        # install and the skin is applied after the modal is gone, so the
        # sequence continues automatically instead of waiting for the user
        # to press Back.
        skin_installer.run(first_run=True)
        return True
    except Exception:
        _log('Skin Installer failed:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().ok(ADDON_NAME, T(30054))
        return False


def _wait_skin_settle(monitor, seconds=8):
    """Give ReloadSkin time to finish before opening the next dialog."""
    waited = 0
    while waited < seconds:
        if monitor.waitForAbort(1):
            return False
        waited += 1
        if not xbmc.getCondVisibility('Window.IsActive(busydialog)') and waited >= 4:
            break
    return True


def _wait_no_modal(monitor, timeout=600, stable=2):
    """
    Wait until NO modal dialog is on screen for `stable` consecutive
    seconds. After a skin is applied, other addons (e.g. TMDb Helper)
    may pop their own dialogs; opening ours on top of theirs gets ours
    instantly dismissed. So we politely wait for the screen to be clear
    (up to `timeout` seconds — the user may need time to answer them).
    """
    waited = 0
    clear = 0
    while not monitor.abortRequested() and waited < timeout:
        if xbmc.getCondVisibility('System.HasModalDialog'):
            if clear:
                _log('Waiting for foreign dialog to close before continuing…')
            clear = 0
        else:
            clear += 1
            if clear >= stable:
                return True
        if monitor.waitForAbort(1):
            return False
        waited += 1
    return not monitor.abortRequested()


def _wait_skin_build(monitor, timeout=120):
    """Wait while script.skinvariables is (re)building the active skin."""
    try:
        from resources.lib import skin_rebuild
    except Exception:
        return True
    waited = 0
    logged = False
    while waited < timeout and not monitor.abortRequested():
        reason = skin_rebuild.busy()
        if not reason:
            if logged:
                _log('Skin build finished - continuing.')
            return True
        if not logged:
            _log('Waiting for the skin build to finish (%s)…' % reason)
            logged = True
        if monitor.waitForAbort(1):
            return False
        waited += 1
    _log('Skin build still busy after %ds - continuing.' % timeout,
         xbmc.LOGWARNING)
    return False


def _wait_skin_quiet(monitor, quiet=8, timeout=240):
    """4.12.150: before the wizard asks anything. A freshly installed AF3 runs
    its own skinvariables builds (two at once, ~65 s each on the AM9) and each
    ends in a ReloadSkin. A question open at that moment is torn down by the
    reload while Kodi still counts it as an open modal (kodi.log 2026-12-05
    10:26:09 "Activate of window ... refused because there are active modal
    dialogs") - nothing on screen, the wizard waits for ever under the pill.
    Wait until no build has been seen for `quiet` seconds in a row, then
    for the reload to settle."""
    try:
        from resources.lib import skin_rebuild
    except Exception:
        return True
    waited = calm = 0
    logged = False
    while waited < timeout and not monitor.abortRequested():
        reason = skin_rebuild.busy()
        if reason:
            calm = 0
            if not logged:
                _log('Questions wait for the skin build (%s)...' % reason)
                logged = True
        else:
            calm += 1
            if calm >= quiet:
                break
        if monitor.waitForAbort(1):
            return False
        waited += 1
    if waited >= timeout:
        _log('Skin build still busy after %ds - asking anyway.' % timeout, xbmc.LOGWARNING)
    elif logged:
        _log('Skin build finished - asking the questions.')
        _wait_skin_settle(monitor)
    _wait_no_modal(monitor)
    return True


def _step_binary_installer(monitor):
    try:
        from resources.lib import binary_installer
        _log('Running Binary Installer (auto, no prompt)…')
        # auto=True: installs inputstream.adaptive / vfs.libarchive silently —
        # progress bar + finishing notification only, no confirmation dialog.
        binary_installer.run(auto=True)
        return True
    except Exception:
        _log('Binary Installer failed:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().notification(ADDON_NAME, T(30055),
                                      xbmcgui.NOTIFICATION_ERROR, 6000)
        return False


def _step_restore():
    try:
        from resources.lib import backup_manager
        _log('Opening Backup Manager (restore)…')
        bm     = backup_manager.BackupManager()
        dialog = xbmcgui.Dialog()
        # 3.2.9: no customisations question - menus/widgets always restored
        bm._do_restore(dialog, set(backup_manager.SKIN_ADDONS))
    except Exception:
        _log('Restore failed:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().ok(ADDON_NAME, T(30056))


def _settle(monitor, seconds):
    """Plain wait that still honours Kodi shutdown."""
    return not monitor.waitForAbort(seconds)


def _final_choice(monitor):
    """Popup: Restore Backup / Skip.

    A select dialog instead of yes/no: yes/no returns False both for "Skip"
    and for "dismissed by something else", so a swallowed popup used to be
    read as the user skipping (3.1.0.19 log: dismissed 3x in 2 s, then
    "User skipped the restore step" without the user ever seeing it).
    select() returns -1 only on Back/dismiss, so:
      0  -> restore        1 -> skip (explicit)
     -1 fast (<1.5 s)     -> swallowed: wait for a clear screen, ask again
     -1 slow              -> user pressed Back: treat as skip
    """
    choice = None
    attempt = 0
    while attempt < 6 and not monitor.abortRequested():
        _wait_no_modal(monitor)
        started = time.time()
        idx = xbmcgui.Dialog().select(T(30057).replace('[CR]', ' '),
                                      [T(30058), T(30059)])
        if idx >= 0 or time.time() - started > 1.5:
            choice = (idx == 0)
            # 3.4.21: Skip / Back asks first; "Back to the step" re-asks.
            if choice or _confirm_skip(T(30058)):
                break
            choice = None
            continue
        attempt += 1
        _log('Restore popup was dismissed instantly (attempt %d) — waiting '
             'and asking again.' % attempt)
        if not _settle(monitor, 2):
            return
    if choice:
        _overlay('pause', 'restore can switch the skin')
        _step_restore()
    else:
        _log('User skipped the restore step.')


# --------------------------------------------------------------------------
def run_first_run_sequence(monitor):
    if not _wait_until_ready(monitor):
        _log('Kodi shutting down before sequence could start — flag kept '
             'so it will run on next boot.')
        return

    # Already completed (e.g. skin reload re-fired the service) → stop.
    if os.path.exists(DONE_FILE):
        _log('First-run already completed (done marker present) — skipping.')
        try:
            os.remove(FLAG_FILE)
        except OSError:
            pass
        return
    if _clear_stale_lock('Automatic first-run'):
        _log('First-run already running (lock present) — skipping duplicate.')
        return

    try:
        with open(LOCK_FILE, 'w') as f:
            f.write(_LOCK_OWNER)
    except OSError:
        pass

    # Remove the flag *before* running so the sequence is strictly one-shot
    # even if the user aborts Kodi half-way through.
    try:
        os.remove(FLAG_FILE)
    except OSError:
        pass

    completed = False
    try:
        completed = _run_steps(monitor)
    finally:
        if completed:
            _mark_done()
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
    if not completed:
        return

    # Reboot prompt LAST — only after the done marker is safely on disk, so a
    # user-approved reboot can never cut the completion record short and
    # re-trigger the sequence on the next boot.
    _finish_and_restart(monitor)


def run_now(monitor=None, remove_flag=True, force=False, mode=None):
    """Run the first-run steps immediately, skipping the boot-time wait.

    Guards against the loop where the skin's startup re-launches first-run on
    every skin load:
      • If first-run already completed (DONE_FILE exists) we refuse to run
        again unless force=True (the menu item passes force=True so the user
        can deliberately re-run setup).
      • A LOCK_FILE prevents two launches from overlapping.
    """
    if monitor is None:
        monitor = xbmc.Monitor()

    # 5.2.80: started from the menu while the wizard is updating AB Tools
    if mode is None and _wait_core_update(monitor):
        _log('AB Tools was just updated - setup starts with the new version.')
        xbmc.executebuiltin('RunScript(plugin.program.abukarimtools,firstrun)')
        return

    # Already completed → do nothing (this breaks the skin-startup loop).
    if not force and os.path.exists(DONE_FILE):
        _log('First-run already completed (done marker present) — skipping.')
        return

    # Another run in progress → do nothing, unless the caller is explicitly
    # forcing a retry (the menu item passes force=True) — in that case a
    # stuck lock is exactly the thing the user is trying to override, so
    # clear it unconditionally instead of deferring to it. Without force,
    # still honor a genuinely fresh lock but drop a stale/abandoned one.
    if force:
        if os.path.exists(LOCK_FILE):
            _log('Manual run forced — clearing existing lock '
                 '(stale or not) before proceeding.', xbmc.LOGWARNING)
            try:
                os.remove(LOCK_FILE)
            except OSError:
                pass
    elif _clear_stale_lock('Manual first-run'):
        _log('First-run already running (lock present) — skipping duplicate.')
        return

    try:
        with open(LOCK_FILE, 'w') as f:
            f.write(_LOCK_OWNER)
    except OSError:
        pass

    if remove_flag:
        try:
            os.remove(FLAG_FILE)
        except OSError:
            pass

    _log('Manual run requested (%s).' % (mode or 'menu'))
    completed = False
    try:
        completed = _run_steps(monitor, mode)
    finally:
        # A restore during _run_steps (Step 2) can re-create first_run.flag from
        # the backup; drop it again so no stale flag survives this completed run.
        try:
            os.remove(FLAG_FILE)
        except OSError:
            pass
        # Mark complete (with the shipped build id) and release the lock.
        if completed:
            _mark_done()
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass

    # Same ordering rule as the automatic path: done marker first, reboot
    # prompt second.
    if not completed:
        _log('Setup not completed - no restart (setup_state.json resumes it).')
        return
    _finish_and_restart(monitor)


def _overlay(fn, *args):
    """3.4.22: setup backdrop calls - never allowed to break setup."""
    try:
        from resources.lib import setup_overlay
        getattr(setup_overlay, fn)(*args)
    except Exception:
        _log('Setup backdrop %s failed (ignored):\n%s'
             % (fn, traceback.format_exc()), xbmc.LOGWARNING)


def _run_steps(monitor, mode=None):
    """3.4.22: the blurred "setup in progress" backdrop. It is started after
    the Skin Installer (3.4.23) and hidden around every step that reloads the
    skin (see setup_overlay). Removed here on a crash; on success it stays
    until the final restart.

    4.7.0: returns True only when every step has finished (ok, skipped or
    failed). False = cancelled at the checks / entry choice, or Kodi stopped
    mid-way: no done marker, no restart - setup_state.json resumes it."""
    try:
        completed = bool(_run_steps_inner(monitor, mode))
    except BaseException:
        _overlay('stop')
        raise
    if not completed:
        _overlay('stop')
        try:
            from resources.lib import setup_flow, tmdbh_sync
            setup_flow.banner_off()
            tmdbh_sync.release_prompts()
        except Exception:
            pass
    return completed


def _hold_tmdbh_prompts():
    """4.7.4: TMDb Helper's own "Later" for its sync-provider prompts, so
    none lands on the wizard; the tmdbh_sync step sets Trakt up instead."""
    try:
        from resources.lib import tmdbh_sync
        tmdbh_sync.hold_prompts()
    except Exception:
        _log('Could not hold TMDb Helper prompts (ignored).', xbmc.LOGWARNING)


def _run_steps_inner(monitor, mode=None):
    """4.7.0 Installation Wizard (resources/lib/setup_flow.py):

      checks -> Skin Installer -> phone offer -> ALL questions + summary
             -> apply every step with no questions (resumable)

    mode: None = ask (menu: resume / retry failed / start again when a
    setup_state.json says so), 'resume' = boot auto-resume, never asks."""
    from resources.lib import setup_flow
    choice = mode or setup_flow.entry_choice()
    if choice is None:
        _log('Setup cancelled at the entry choice.')
        return False

    if choice in (setup_flow.RESUME, setup_flow.RETRY):
        st = setup_flow.load()
        if not st and mode:
            _log('Resume requested but there is no saved setup - nothing to do.')
            return False
        if not st:
            choice = setup_flow.FRESH
        else:
            if choice == setup_flow.RETRY:
                st = setup_flow.prepare_retry(st)
                _log('Retrying failed steps: %s' % ', '.join(
                    k for k in setup_flow.STEP_KEYS
                    if (st['steps'].get(k) or {}).get('status') == setup_flow.PENDING))
            elif not setup_flow.unfinished(st) or st.get('phase') != 'apply':
                _log('Resume requested but nothing is left to run.')
                return False
            else:
                st['resumes'] = st.get('resumes', 0) + 1
                _log('Resuming setup at %s (resume %d).'
                     % (setup_flow.unfinished(st), st['resumes']))
                setup_flow.save(st)
            _hold_tmdbh_prompts()
            _wait_no_modal(monitor)
            _overlay('step', 30958)
            _overlay('start')
            st = setup_flow.apply_all(sys.modules[__name__], monitor, st)
            return not setup_flow.unfinished(st)

    _log('Starting first-run sequence.')
    _hold_tmdbh_prompts()

    # Make Kodi's core dialogs readable before we show any: force the UI
    # language to English when the box is on Arabic (skin fonts have no Arabic
    # glyphs, so core dialog text would otherwise be tofu). No-op if already
    # English or on a deliberately-chosen non-Arabic language.
    try:
        from resources.lib import set_language
        set_language.force_english(only_if_arabic=True)
    except Exception:
        _log('UI language switch crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)
    _wait_skin_settle(monitor)
    _wait_no_modal(monitor)

    # 4.7.0: checks first - clock (waits for time sync), internet to the
    # repo, free space, Kodi version. Silent when all is well.
    _log('Step 0a - checks.')
    if not setup_flow.preflight(monitor):
        return False

    # 3.2.64: the skin comes FIRST, so every later step is shown in the
    # Arabic-capable skin, in Arabic. Estuary has no Arabic glyphs.
    # 3.4.23: no backdrop yet - the Skin Installer is full screen and its
    # ReloadSkin must not happen under an add-on window (3.4.22 froze here).
    _log('Step 0 - Skin Installer (first).')
    _step_skin_installer()
    _wait_skin_settle(monitor)
    _wait_no_modal(monitor)
    arabic = xbmc.getSkinDir() != 'skin.estuary'
    # 4.7.4: the progress pill (AF3 skin dialog) - its files go in now; Kodi
    # only knows a new skin window after a reload, which the Arabic switch
    # below does anyway - otherwise one ReloadSkin here.
    pill_written = arabic and setup_flow.install_banner()
    reloaded = False
    if arabic:
        try:
            from resources.lib import set_language
            if set_language.force_arabic():
                reloaded = True
                _wait_skin_settle(monitor)     # the language switch reloads the skin
        except Exception:
            _log('Switch to Arabic after the skin crashed (ignored):\n%s'
                 % traceback.format_exc(), xbmc.LOGERROR)
        _wait_no_modal(monitor)
    else:
        _log('Skin Installer left Estuary active - setup stays in English.')
    if pill_written and not reloaded:
        _log('Reloading the skin once for the setup progress pill.')
        try:
            from resources.lib.settings_engine import safe_reload_skin   # 4.12.67: never under a page
            safe_reload_skin(reopen=False)
        except Exception:
            xbmc.executebuiltin('ReloadSkin()')
        _wait_skin_settle(monitor)
        _wait_no_modal(monitor)
    setup_flow.banner(T(30770), T(30961), 0)

    # From here until the summary nothing reloads the skin: questions only.
    _overlay('step', 30730)
    _overlay('start')                  # waits until the new skin is calm
    _wait_skin_quiet(monitor)          # 4.12.150: AF3's first build reloads the skin
    _log('Step 1 - Setup from the phone (optional).')
    phone = _step_phone(monitor)
    if phone:
        _log('Done from the phone: %s' % ', '.join(sorted(phone)))
    _overlay('ensure')

    _wait_skin_quiet(monitor)
    _log('Step 2 - questions (nothing is applied yet).')
    answers = setup_flow.ask_all(sys.modules[__name__], monitor, phone)
    answers['arabic'] = arabic
    if monitor.abortRequested():
        return False

    st = setup_flow.new_state(answers, _read_text(BUILD_ID_FILE))
    setup_flow.save(st)
    _log('Step 3 - applying (no questions; resumable).')
    st = setup_flow.apply_all(sys.modules[__name__], monitor, st)
    done = not setup_flow.unfinished(st)
    _log('First-run sequence %s.' % ('finished' if done else 'stopped early'))
    # NOTE: the restart is issued by the callers AFTER the done marker is
    # written (the Reboot builtin races the finally block).
    return done


def _is_coreelec():
    """True on a CoreELEC installation (same check the binary installer uses)."""
    if os.path.isdir('/etc/coreelec'):
        return True
    try:
        with open('/etc/os-release') as f:
            return any('coreelec' in line.lower() for line in f)
    except OSError:
        return False


def _finish_and_restart(monitor):
    """3.4.22: setup always ends with a FORCED restart, no question asked:
    CoreELEC -> reboot the box, any other system -> restart Kodi.
    The backdrop switches to "Setup complete - rebooting / restarting" first.
    Called only after the done marker is on disk (see the callers)."""
    coreelec = _is_coreelec()
    # Let the freshly-loaded skin / Arabic switch settle first.
    if monitor.waitForAbort(4):
        return
    _wait_no_modal(monitor, timeout=60)
    _overlay('finish', 30774 if coreelec else 30773)
    try:
        from resources.lib import setup_flow
        setup_flow.banner(T(30770), T(30774 if coreelec else 30773), 100)
    except Exception:
        pass
    _overlay('ensure')                 # back up after the Arabic switch
    try:
        from resources.lib import setup_overlay
        backdrop = setup_overlay.shown()
    except Exception:
        backdrop = False
    if not backdrop:
        # No backdrop on this Kodi: say it with a notification instead.
        try:
            xbmcgui.Dialog().notification(
                ADDON_NAME, 'Setup complete — %s / %s' % (
                    'rebooting' if coreelec else 'restarting Kodi',
                    'اكتمل الإعداد، جارٍ إعادة التشغيل'),
                xbmcgui.NOTIFICATION_INFO, 5000)
        except Exception:
            pass
    if monitor.waitForAbort(5):
        _overlay('stop')
        return
    # The backdrop goes before the shutdown starts: an open add-on window
    # must not be what Kodi waits on while stopping.
    _overlay('stop')

    if coreelec:
        _log('First-run complete — rebooting the box (forced).')
        xbmc.executebuiltin('Reboot')
        if monitor.waitForAbort(60):
            return
        _log('Reboot builtin did not act within 60 s — systemctl reboot.',
             xbmc.LOGWARNING)
        try:
            import subprocess
            subprocess.Popen(['systemctl', 'reboot'])
        except Exception:
            os.system('reboot')
        return

    if xbmc.getCondVisibility('System.Platform.OSX'):
        # 4.7.2: RestartApp does nothing on macOS Kodi 22 (kodi.log
        # 2026-11-01 16:58:44 -> forced 25 s later). Go straight to the
        # forced restart; on macOS Kodi closes and is reopened by hand.
        _log('First-run complete - macOS: forced restart (RestartApp is a no-op here).')
        try:
            from resources.lib import origin_fix
            origin_fix.force_restart('first-run complete')
        except Exception:
            os._exit(1)
        return
    _log('First-run complete — restarting Kodi (forced).')
    xbmc.executebuiltin('RestartApp')
    if monitor.waitForAbort(25):
        return
    # RestartApp not supported (Android) or ignored: the add-on's one hard
    # restart path (ABUKARIM Wizard Force Close / os._exit).
    _log('RestartApp did not act within 25 s — forcing the restart.',
         xbmc.LOGWARNING)
    try:
        from resources.lib import origin_fix
        origin_fix.force_restart('first-run complete')
    except Exception:
        os._exit(1)


def _read_text(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except Exception:
        return ''


def _first_run_pending():
    """True if first-run has NOT completed for the currently shipped build.

    Returns (pending: bool, build_id: str). If no build.id ships with the
    addon we return (False, '') so behaviour is unchanged for builds that
    don't use this mechanism.

    The check is keyed off DONE_FILE, which stores the build id of the last
    COMPLETED first-run (written only after _run_steps finishes). This is what
    makes the trigger crash-resilient: the old code compared build.id against
    LAST_BUILD_FILE, which was recorded at ARM time — so a kernel panic /
    power-cycle mid-sequence (FLAG already consumed, DONE never written) left
    changed=False on every subsequent boot and first-run silently never ran
    again. Now an interrupted run simply re-arms on the next boot until a run
    actually completes.

    Legacy migration: pre-1.7.3.2 installs wrote the literal string 'done'
    into DONE_FILE and the build id into LAST_BUILD_FILE. If both match the
    old completed state, migrate DONE_FILE to the new format instead of
    re-running first-run on devices that already finished it.
    """
    build_id = _read_text(BUILD_ID_FILE)
    if not build_id:
        return False, ''
    done = _read_text(DONE_FILE)
    if done == build_id:
        return False, build_id
    if done == 'done' and _read_text(LAST_BUILD_FILE) == build_id:
        # Old-format completion for this same build — migrate, don't re-run.
        _mark_done(build_id)
        _log('Migrated legacy done marker for build %s.' % build_id)
        return False, build_id
    return True, build_id


def _mark_done(build_id=None):
    """Write DONE_FILE with the completed build id (repeat guard)."""
    if build_id is None:
        build_id = _read_text(BUILD_ID_FILE) or 'done'
    try:
        os.makedirs(PROFILE, exist_ok=True)
        with open(DONE_FILE, 'w', encoding='utf-8') as f:
            f.write(build_id)
    except OSError as e:
        _log('Could not write done marker (%s) — first-run may re-arm on '
             'next boot.' % e, xbmc.LOGWARNING)


def _record_build(build_id):
    try:
        os.makedirs(PROFILE, exist_ok=True)
        with open(LAST_BUILD_FILE, 'w', encoding='utf-8') as f:
            f.write(build_id)
        _log('Recorded build id: %s' % build_id)
    except Exception as e:
        _log('Could not record build id: %s' % e)



# autostart.sh restore cleanup:
#
# backup_manager.py writes a one-shot block into /storage/.config/autostart.sh
# to restore guisettings.xml/oe_settings.xml on the next boot (Kodi can't
# write those itself mid-session — Kodi and CoreELEC's settings service both
# hold their own copies in memory and flush them back over any external edit).
#
# autostart.sh used to try to remove that block from itself via `sed -i`
# once it had run. That is unsafe: autostart.sh runs as a shell script, and
# rewriting the very file a shell is still reading from, from inside that
# same running script, is undefined territory on BusyBox ash (the shell used
# by CoreELEC) — it corrupted/deleted the file outright in practice.
#
# The safe fix: autostart.sh no longer touches itself at all. Cleanup happens
# here instead, in a completely different, later-starting process. By the
# time this Python code runs, autostart.sh (a boot-time init script) has
# already executed to completion and exited — it is not "the same running
# script" from Kodi's point of view, so deleting it here carries none of that
# risk. If it's present when Kodi starts, its one-shot job for this boot is
# already done, so it's always safe and correct to remove it now.
AUTOSTART_PATH   = '/storage/.config/autostart.sh'
AUTOSTART_MARKER = '# [abukarimtools] guisettings restore'


def _cleanup_stale_autostart():
    if not os.path.exists(AUTOSTART_PATH):
        return
    try:
        # errors='replace': the pre-1.7.3 sed self-edit bug could leave
        # autostart.sh with corrupted (non-UTF-8) bytes. A strict read then
        # raises UnicodeDecodeError — which is NOT an OSError — and before
        # this fix that exception escaped, killed the whole service process,
        # and the build.id first-run trigger further down in main() never
        # ran at all ("first run sometimes does not auto start").
        with open(AUTOSTART_PATH, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
    except Exception as e:
        _log('Could not read %s for cleanup: %s' % (AUTOSTART_PATH, e))
        return

    if AUTOSTART_MARKER not in content:
        # Present but not ours — leave it alone.
        return

    try:
        os.remove(AUTOSTART_PATH)
        _log('Removed one-shot %s after restore (safe: this runs from a '
             'separate process, after the script itself already finished '
             'executing).' % AUTOSTART_PATH)
    except OSError as e:
        _log('Could not remove %s: %s' % (AUTOSTART_PATH, e),
             xbmc.LOGWARNING)


def _recommend_restart_if_updated(monitor):
    """Recommend a restart once when THIS add-on was updated in place.

    Kodi registers the new add-on folder on its mid-session rescan but does NOT
    launch the newly-registered xbmc.service until a restart, so the auto-patch
    watchdog (started only from this service) stays dormant until the next
    reboot. We used to force that reboot; now we only RECOMMEND it (a dialog the
    user can decline). If they decline, the new service/watchdog simply start on
    the next normal boot instead — nothing is lost, and repo linking is
    re-applied on every boot by the origin-fix chore in main().

    One-shot and loop-safe: the stamp is rewritten to the CURRENT version
    *before* we prompt, so the recommendation appears exactly once per version
    bump. The very first run (no stamp yet — fresh install/build) is skipped.
    """
    stamp   = os.path.join(PROFILE, 'service_version.stamp')
    current = ''
    try:
        current = _paths.version() or ''
    except Exception:
        return
    if not current:
        return

    last = _read_text(stamp)
    if last == current:
        return

    # Write the new stamp FIRST. If we cannot persist it, do not prompt —
    # an un-stamped prompt would reappear on every boot.
    try:
        os.makedirs(PROFILE, exist_ok=True)
        with open(stamp, 'w', encoding='utf-8') as f:
            f.write(current)
    except OSError as e:
        _log('Could not write service version stamp (%s) — skipping the '
             'post-update restart recommendation to avoid repeating it every '
             'boot.' % e, xbmc.LOGWARNING)
        return

    if not last:
        _log('First service run for version %s — stamped, no recommendation '
             '(fresh install/build).' % current)
        return

    _log('Tools updated %s -> %s (no restart asked - 4.12.101).' % (last, current))
    # 5.2.6: Kodi restarted this service on the update (the old one, which
    # would have run patch_now, was stopped), and the boot sweep skips a run
    # the OLD version finished moments ago - so the new version's patches
    # (new injected files) waited for the next boot. Patch with it now.
    try:
        xbmc.executebuiltin('RunScript(special://home/addons/plugin.program.'
                            'abukarimtools/resources/lib/patch_now.py,'
                            'AB Tools %s update)' % current)
        _log('Tools updated in place - patching with %s now.' % current)
    except Exception as e:
        _log('post-update patch run not started: %s' % e, xbmc.LOGWARNING)
    return
    try:
        from resources.lib import origin_fix
        origin_fix.recommend_restart(
            message=('ABUKARIM TOOLS were updated to %s.\n'
                     'A restart is recommended to finish applying the update '
                     'and start the auto-patch service.\n'
                     'تم تحديث أدوات أبوكريم إلى %s.\n'
                     'يُنصح بإعادة التشغيل لإكمال تطبيق التحديث وتشغيل خدمة '
                     'الترقيع التلقائي.' % (current, current)))
    except Exception:
        _log('Post-update restart recommendation crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)


def _relink_after_rebuild(monitor):
    from resources.lib import addons33_rebuild, origin_fix
    if origin_fix.wait_db_ready(monitor, timeout=90) is None:
        _log('Relink skipped: Addons DB not initialised by Kodi.')
        return
    pending = addons33_rebuild.relink_pending()
    if not pending and not origin_fix.repo_cache_empty():
        # 3.1.11: still refresh+retry when something is linked only to an
        # out-of-date listing (or not at all) - cheap check first.
        quick = origin_fix.fix_addons(None)
        if not quick.get('stale'):
            return
    if addons33_rebuild._read_step() == '2':
        return                      # phase 2 still to run; it reboots anyway
    origins = addons33_rebuild.read_origins() if pending else None
    if not pending:
        # 3.2.22: never force UpdateAddonRepos on an ordinary boot. A stale or
        # empty listing made every boot refresh all repositories (and with them
        # Kodi's auto-updates) while the user was already browsing / starting
        # playback - the window in which the AM9 froze (log 2026-10-04 21:52,
        # redwizard repo timing out mid-refresh). Link from the cached listings
        # only; Kodi refreshes its repositories on its own schedule and the next
        # boot links whatever is new. The manual "Fix Add-on Update Origins"
        # still refreshes.
        res = origin_fix.fix_addons(None)
        if res.get('fixed'):
            _log('Linked on boot (cached listings): %s'
                 % ', '.join(sorted(res['fixed'])))
        return
    _log('Relinking add-ons to their repositories (after rebuild).')
    res = origin_fix.relink_with_repo_refresh(monitor, origins, budget=60)
    if pending:
        addons33_rebuild.clear_origins()
    n = len(res['fixed'])
    if n:
        _log('Relinked %d add-on(s): %s' % (n, ', '.join(sorted(res['fixed']))))
        try:
            xbmcgui.Dialog().notification(
                'ABUKARIM TOOLS', T(30337) % n,
                xbmcgui.NOTIFICATION_INFO, 8000)
        except Exception:
            pass


SERVICE_PROP = 'abukarimtools.service.alive'
_OWNS_HEARTBEAT = False


def _start_update_watch(monitor, boot_version):
    import threading

    def loop():
        stamp = os.path.join(PROFILE, 'service_version.stamp')
        from resources.lib import svc_state
        while not monitor.waitForAbort(5):        # 4.12.101: was 20 s
            if not svc_state.still_mine():
                return
            cur = _paths.version(fresh=True)
            if not cur or cur == '?' or cur == boot_version:
                continue
            # 4.12.101: patch at once - no waiting for playback / a dialog to
            # end (the skin reload after it still waits for a quiet moment)
            try:
                os.makedirs(PROFILE, exist_ok=True)
                with open(stamp, 'w', encoding='utf-8') as f:
                    f.write(cur)              # the next boot won't ask again
            except OSError:
                pass
            # 4.7.33: apply the NEW version's patches now, in a fresh process
            # (this service still runs the old code and old patch list until
            # a restart, so the new skin / add-on patches used to wait for it).
            _log('Tools updated %s -> %s while running; patching with the new '
                 'version now.' % (boot_version, cur))
            xbmc.executebuiltin('RunScript(special://home/addons/plugin.program.'
                                'abukarimtools/resources/lib/patch_now.py,'
                                'AB Tools %s update)' % cur)
            return                        # 4.12.101: no restart prompt
            try:
                from resources.lib import origin_fix
                origin_fix.recommend_restart(
                    message=('ABUKARIM TOOLS were updated to %s.\n'
                             'Restart now to finish the update and start the '
                             'new auto-patch service.\n'
                             'تم تحديث أدوات أبوكريم إلى %s.\n'
                             'أعد التشغيل الآن لإكمال التحديث وتشغيل خدمة '
                             'الترقيع التلقائي الجديدة.' % (cur, cur)))
            except Exception:
                _log('Live-update restart prompt crashed:\n%s'
                     % traceback.format_exc(), xbmc.LOGERROR)
            return

    t = threading.Thread(target=loop, name='abk-update-watch')
    t.daemon = True
    t.start()


def _tinyppi_boot(monitor):
    from resources.lib import addon_portal
    if not addon_portal._upstream_local_ok('script.tinyppi'):
        return                                   # not CoreELEC 22
    if os.path.exists(addon_portal.TINYPPI_DONE):
        return
    if os.path.exists(LOCK_FILE):
        _log('TinyPPI check: setup running - it handles TinyPPI itself.')
        return
    waited = 0
    while not xbmc.getCondVisibility('Window.IsVisible(home)'):
        if monitor.waitForAbort(2):
            return
        waited += 2
        if waited > 180:
            _log('TinyPPI check: Home never came up - next boot.')
            return
    _wait_no_modal(monitor, timeout=120)
    addon_portal.ensure_tinyppi()


def _hades_boot(monitor):
    """5.2.86: Hades PPI, required on CoreELEC 22 (every boot: put back when it
    is missing), with a notice after it was installed."""
    from resources.lib import addon_portal
    if not addon_portal._upstream_local_ok(addon_portal.HADES_ID):
        return                                   # not CoreELEC 22
    if os.path.exists(LOCK_FILE):
        _log('Hades PPI check: setup running - it installs it itself.')
        return
    if not addon_portal._is_local(addon_portal.HADES_ID):
        waited = 0
        while not xbmc.getCondVisibility('Window.IsVisible(home)'):
            if monitor.waitForAbort(2):
                return
            waited += 2
            if waited > 180:
                _log('Hades PPI check: Home never came up - next boot.')
                return
        _wait_no_modal(monitor, timeout=120)
    if addon_portal.ensure_hades() == 'installed':
        xbmcgui.Dialog().ok(T(32885), T(32887))


CORE_PROP = 'abwizard.core_update'      # Home: AB Wizard 4.5.0+ sets check / run / done


def _wizard_updates():
    """True when the installed, enabled AB Wizard updates AB Tools at start-up."""
    try:
        import re
        path = xbmcvfs.translatePath('special://home/addons/%s/addon.xml' % WIZARD_ID)
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            v = re.search(r'<addon\b[^>]*\bversion="(\d+)\.(\d+)', f.read())
        return (int(v.group(1)), int(v.group(2))) >= (4, 5) and \
            bool(xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % WIZARD_ID))
    except Exception:
        return False


def _wait_core_update(monitor, check_s=15, run_s=300):
    """5.2.80: AB Wizard brings AB Tools up to date first; no setup under that.
    Returns True when the files on disk are now another version than this code."""
    ver = _paths.version()
    home = xbmcgui.Window(10000)
    if _wizard_updates():
        t0 = time.time()
        while not monitor.abortRequested():
            state = home.getProperty(CORE_PROP)
            if state == 'done' or time.time() - t0 >= (run_s if state == 'run' else check_s):
                break
            if monitor.waitForAbort(0.5):
                break
        if time.time() - t0 >= 1:
            _log('waited %ds for the AB Wizard update check (%s)'
                 % (time.time() - t0, home.getProperty(CORE_PROP) or 'not started'))
    now = _paths.version(fresh=True)
    return now not in ('', '?', ver)


def main():
    monitor = xbmc.Monitor()

    # 5.2.26: before anything reads the lock (watchdog, TinyPPI, settings,
    # flags, Najd ...). Fenced.
    try:
        _clear_foreign_lock()
    except Exception:
        pass

    # 3.1.10: prove in the log that the service launched (on the AM9 it
    # silently never started on some boots), and publish a heartbeat that the
    # menu checks - if it is missing the menu starts this file via RunScript.
    # The property also stops a second copy from running in the same session.
    global _OWNS_HEARTBEAT
    from resources.lib import svc_state
    home = xbmcgui.Window(10000)
    try:
        ver = _paths.version()
    except Exception:
        ver = '?'
    # 3.2.16: after an in-place update the old copy may still be shutting down
    # - give it 15 s to clear its heartbeat.
    for _ in range(15):
        if not home.getProperty(SERVICE_PROP):
            break
        if monitor.waitForAbort(1):
            return
    running = home.getProperty(SERVICE_PROP)
    if running:
        if running.split('/')[0] == ver:
            _log('Service already running (%s) - this copy exits.' % running)
            return
        # 3.2.18: an OLDER copy (e.g. one the guardian started, which Kodi does
        # not stop on update) - take over; 3.2.18+ copies stop by themselves.
        _log('Older service copy running (%s) - v%s takes over.' % (running, ver))
    _OWNS_HEARTBEAT = True
    started_by = 'menu' if home.getProperty(SERVICE_PROP + '.kick') else 'boot'
    svc_state.claim('%s/%s/%d' % (ver, started_by, int(time.time() * 1000)))
    # 5.2.88: what the background engines wait on: ends them when a newer copy takes over
    live = svc_state.LiveMonitor(monitor)
    xbmc.log('[AbukarimTools Service] started v%s (%s)' % (ver, started_by),
             xbmc.LOGINFO)

    try:
        from resources.lib import skin_rebuild
        skin_rebuild.new_session()                   # 5.4.1
    except Exception:
        _log('Session check failed (ignored):\n%s' % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.79: a setup that will be resumed below holds the skin's own menu build from
    # here on - else it starts now and reloads the skin in the middle of the steps.
    try:
        from resources.lib import setup_flow, skin_rebuild
        if setup_flow.should_auto_resume():
            skin_rebuild.setup_hold()
    except Exception:
        _log('Early build hold failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.80: the wizard's mandatory update first. New files on disk: this copy starts
    # the new version's service and ends here, before it has done anything.
    try:
        from resources.lib import setup_flow
        if _wait_core_update(monitor, 35 if setup_flow.should_auto_resume() else 15) \
                and not monitor.abortRequested():
            _log('AB Tools %s -> %s: the new version takes over.' % (ver, _paths.version()))
            svc_state.release()
            xbmc.executebuiltin('RunPlugin(plugin://plugin.program.abukarimtools/?run=service)')
            return
    except Exception:
        _log('Core update wait failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.146: Kodi 21 - addon_data settings.xml saved by Kodi 22 (version
    # 3-5) are rejected ("unable to read setting values from version 4
    # (current version: 2)"): TMDb Helper / POV / YouTube ... run on defaults
    # and Home froze. First thing at boot: convert them and restart once.
    try:
        from resources.lib import settings_downgrade
        settings_downgrade.auto_fix()
    except Exception:
        _log('Settings version check failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 3.2.16: prompt for the restart the moment this add-on is updated while
    # Kodi runs (not only at the next boot). Fenced.
    try:
        _start_update_watch(monitor, ver)
    except Exception:
        _log('Update watch failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 3.2.13: reopen Home if a skin reload (active-skin update) leaves Kodi
    # with no window at all - black screen that looks like a freeze. Fenced.
    try:
        from resources.lib import window_rescue
        window_rescue.start(live)
    except Exception:
        _log('Window rescue failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.13: boxes with no RTC (AM9 Pro) boot weeks in the past until
    # connman syncs; HTTPS fails meanwhile. NTP by IP + saved-time boot unit.
    # Own thread, early, no-op elsewhere. Fenced.
    try:
        from resources.lib import clock_fix
        clock_fix.start(live)
    except Exception:
        _log('Clock fix failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.40: Network Boost - keep TCP tuning, Wi-Fi power saving off and
    # the chosen DNS in place (CoreELEC / LibreELEC only). Own thread. Fenced.
    try:
        from resources.lib import net_boost
        net_boost.boot_async()
    except Exception:
        _log('Network Boost boot step failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # Finish an in-progress Addons33 rebuild first (phase 2): if the add-on
    # DB was just deleted and Kodi has rebuilt a clean one, re-enable every
    # add-on and restart. This reboots when it fires, so it runs before the
    # other boot chores. Fully fenced; no-op unless a rebuild is pending.
    try:
        from resources.lib import addons33_rebuild
        addons33_rebuild.continue_if_pending(monitor)
    except Exception:
        _log('Addons33 rebuild continuation crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # Recommend (never force) a restart if this add-on was just updated in
    # place, so Kodi starts the freshly-registered service (and its watchdog)
    # once the user agrees; otherwise they start on the next normal boot.
    # Fenced; no longer reboots, so ordering no longer matters, but kept here.
    try:
        _recommend_restart_if_updated(monitor)
    except Exception:
        _log('Post-update restart check crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # The boot chore below is strictly best-effort: it is not allowed to
    # prevent the first-run trigger further down from being evaluated. It is
    # fenced so an unexpected exception is logged and skipped rather than
    # killing the service process.

    # Runs on every boot, unconditionally: autostart.sh's job (if it ran at
    # all this boot) is already finished by the time Kodi is up.
    try:
        _cleanup_stale_autostart()
    except Exception:
        _log('autostart cleanup crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # Runs on every boot: re-apply repository linking (installed.origin) for
    # any add-on that has an empty origin — skins/companions installed from the
    # portal or a zip. This is the "do the necessary linking after a restart"
    # safety net: because we no longer FORCE a reboot after a portal install or
    # a tools update, this guarantees the linking is in place on whatever boot
    # actually happens next. Idempotent (only touches empty origins) and fully
    # fenced. No-op when everything is already linked.
    try:
        from resources.lib import origin_fix
        # 4.5.6: never link while Kodi is still creating / scanning the
        # Addons database - wait for its version row first, skip otherwise.
        if origin_fix.wait_db_ready(monitor, timeout=60) is None:
            _log('Boot-time repo linking skipped: Addons DB not ready.')
            res = {}
        else:
            res = origin_fix.fix_addons(None)
        if res.get('fixed'):
            _log('Repo linking applied on boot for: %s'
                 % ', '.join(sorted(res['fixed'])))
    except Exception:
        _log('Boot-time repo linking crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # Make Arabic readable in every skin (including plugin directory listings
    # this add-on can't otherwise control) by installing an Arabic-capable
    # global fallback font. Best-effort and fully fenced, like the chore above.
    try:
        from resources.lib import font_fallback
        font_fallback.install()
    except Exception:
        _log('Fallback font install crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.7.14: TMDbHelper lists addon_data/.../reconfigured_players/ on every
    # play and logs two GetDirectory errors while it does not exist.
    try:
        _rp = xbmcvfs.translatePath('special://profile/addon_data/'
                                    'plugin.video.themoviedb.helper/reconfigured_players/')
        if os.path.isdir(os.path.dirname(_rp.rstrip('/\\'))) and not os.path.isdir(_rp):
            os.makedirs(_rp, exist_ok=True)
    except Exception:
        pass

    # Force Kodi's UI language to English while first-run setup is still
    # pending, so the setup dialogs (and Kodi's own core dialogs) are readable
    # under a skin whose font lacks Arabic glyphs. Once first-run has completed
    # (_run_steps hands the box back to Arabic at the end), we must NOT keep
    # flipping it back to English on every boot — so this is gated on first-run
    # still being pending. Only switches away from Arabic; a deliberately-chosen
    # non-English language is left alone. Best-effort and fully fenced.
    # Only relevant while auto first-run is active — it makes the auto setup
    # dialogs readable. With AUTO_FIRST_RUN off we never touch the UI language
    # on boot (manual setup handles its own English/Arabic switch in _run_steps).
    try:
        if AUTO_FIRST_RUN and not os.path.exists(DONE_FILE):
            from resources.lib import set_language
            set_language.force_english(only_if_arabic=True)
    except Exception:
        _log('UI language switch crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # Self-trigger: arm first-run whenever the shipped build.id has no
    # matching COMPLETED marker (DONE_FILE). This covers both a fresh build
    # apply and a previous run that was interrupted (crash / power-cycle)
    # before it could finish — the old last_build.id comparison covered only
    # the former. Manual first_run.flag still works as before.
    pending, build_id = _first_run_pending() if AUTO_FIRST_RUN else (False, '')
    if pending:
        _log('First-run pending for build %s — arming.' % build_id)
        for stale in (DONE_FILE, LOCK_FILE):
            try:
                if os.path.exists(stale):
                    os.remove(stale)
            except Exception as e:
                _log('Could not clear %s: %s' % (stale, e))
        try:
            os.makedirs(PROFILE, exist_ok=True)
            open(FLAG_FILE, 'w').close()
        except Exception as e:
            _log('Could not create first-run flag: %s' % e)
        # Kept for logging/diagnostics only — completion is tracked in
        # DONE_FILE now, not here.
        _record_build(build_id)

    if AUTO_FIRST_RUN and os.path.exists(FLAG_FILE):
        _log('First-run flag detected: %s' % FLAG_FILE)
        run_first_run_sequence(monitor)
    elif os.path.exists(FLAG_FILE):
        # Auto first-run is disabled: a stale flag (shipped in the build's
        # userdata, or left by an older version) must NOT start setup on boot.
        # Clear it so it can't fire later either. Manual setup is unaffected.
        _log('Auto first-run disabled — ignoring and clearing stale flag: %s'
             % FLAG_FILE)
        try:
            os.remove(FLAG_FILE)
        except OSError:
            pass

    # 4.7.0: an apply phase cut short by a crash / power cut resumes by
    # itself (answers are already saved, nothing is asked); a finished setup
    # shows its report once after the final reboot. Fenced.
    try:
        from resources.lib import setup_flow
        if setup_flow.should_auto_resume():
            _log('Unfinished setup found - resuming it.')
            if _wait_until_ready(monitor):
                run_now(monitor, remove_flag=True, force=True,
                        mode=setup_flow.RESUME)
        else:
            threading.Thread(target=setup_flow.show_pending_report,
                             args=(monitor,), name='abk-setup-report',
                             daemon=True).start()
            # 4.7.4: TMDb Helper sync provider - Trakt, without its prompts
            from resources.lib import tmdbh_sync
            threading.Thread(target=tmdbh_sync.boot, args=(monitor,),
                             name='abk-tmdbh-sync', daemon=True).start()
    except Exception:
        _log('Setup resume / report crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)
    finally:
        try:
            from resources.lib import skin_rebuild
            skin_rebuild.setup_release()         # no-op when setup released it
        except Exception:
            pass

    # AF3 auto-trailers (3.1.16): their engine runs on its own thread for the
    # rest of the session and idles until turned on from Toggles. Started
    # before the boot repo-linking/watchdog so it never waits on them. Fenced.
    try:
        from resources.lib.af3_trailers import engine as trailers_engine
        trailers_engine.start(live)
    except Exception:
        _log('AF3 auto-trailers failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.8.12: Seek Preview - a picture of the spot you skip to, above the
    # seek bar. Own thread for the session, idles while off (Toggles). Fenced.
    try:
        from resources.lib.seek_preview import engine as seek_preview_engine
        seek_preview_engine.start(live)
    except Exception:
        _log('Seek Preview failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.81: AF3 add-on tabs (YouTube / Dex Hub) - hubs of their own; reaching
    # one opens the add-on's interface, Back returns to the previous tab.
    try:
        from resources.lib import cinema_home      # 5.4.0: a switch that was cut off is finished first
        cinema_home.boot()
    except Exception:
        _log('AB Cinema Home check crashed (ignored):\n%s' % traceback.format_exc(), xbmc.LOGERROR)
    try:
        from resources.lib import addon_tabs
        addon_tabs.start(live)
    except Exception:
        _log('Add-on tabs failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # After an Addons33 rebuild (or whenever the repo listing cache is still
    # empty) the plain boot linking above cannot match anything: restore the
    # phase-1 origin snapshot and refresh the repositories, retrying for up to
    # 3 minutes. Runs before the watchdog; only on those boots. Fenced.
    # 3.2.19: back in line (sequential). 3.2.17 ran this in a thread; its
    # UpdateAddonRepos then overlapped menu_reconcile's add-on lookups and the
    # service main thread (and Kodi) hung (log 2026-10-04 15:40:31). The
    # boot retry budget is cut from 180 s to 60 s instead, so the watchdog
    # still starts about a minute after the service.
    try:
        _relink_after_rebuild(monitor)
    except Exception:
        _log('Post-rebuild repo linking crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 3.4.25: TinyPPI on CoreELEC 22 = repository.jamal2362. Once per box:
    # install it when missing, replace the old ABUKARIM build (taiseer repos /
    # zip). Any other system: nothing. Sequential (no thread - see 3.2.19),
    # never under setup, only once Home is up with no dialog. Fenced.
    try:
        _tinyppi_boot(monitor)
    except Exception:
        _log('TinyPPI check crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.86: Hades PPI on CoreELEC 22 = repository.taiseerKODI22, required.
    # After TinyPPI (it brings script.module.sidedata, which Hades PPI uses).
    try:
        _hades_boot(monitor)
    except Exception:
        _log('Hades PPI check crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 3.2.57: Custom Trakt lists - re-apply the saved picks to an AF3 hub
    # file that was replaced wholesale (restore, Widgets Layout, wizard
    # Patch GUI). No network; a hub edited by hand is left alone. Fenced.
    try:
        from resources.lib import cinema_home, trakt_hubs
        with cinema_home.lifted():
            trakt_hubs.ensure()
    except Exception:
        _log('Trakt Lists check crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.3.0: a backup of the user's AF3 widgets when they changed
    try:
        from resources.lib import cinema_home, widget_keep
        with cinema_home.lifted():
            widget_keep.boot()
    except Exception:
        _log('Widget backup crashed (ignored):\n%s' % traceback.format_exc(), xbmc.LOGERROR)

    # 3.2: hide menu items / widgets whose add-on is missing (and bring back
    # ones whose add-on was installed since). No network, content-compared.
    try:
        from resources.lib import cinema_home, menu_reconcile
        _log('Boot: menu reconcile...')
        with cinema_home.lifted():
            menu_reconcile.run(rebuild=True)
        _log('Boot: menu reconcile done.')
    except Exception:
        _log('Menu reconcile crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 3.2: pull patches.json / portal.json / presets.json / config.json from
    # the taiseer999.github.io repo (at most every 6 h, short timeouts). Everything that uses
    # them reads the cache only, so an offline boot just keeps the old copy.
    try:
        if not monitor.waitForAbort(5):
            from resources.lib import remote_config
            _log('Boot: remote config refresh...')
            remote_config.refresh()
            remote_config.boot_notices()
    except Exception:
        _log('Remote config refresh crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.8.17: AF3 Classic OSD Flags - keep resource.images.af3.classicflags
    # in step with its toggle (install when missing / disable when off).
    # Background thread, delayed, waits out first-run and playback. Fenced.
    try:
        from resources.lib import af3_classicflags_toggle
        af3_classicflags_toggle.start_boot_ensure(monitor)
    except Exception:
        _log('Classic OSD flags check failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.9.5: the skin's own focus colour becomes the Lucent default (once).
    try:
        from resources.lib import af3_lucent_toggle
        af3_lucent_toggle.focus_default()
    except Exception:
        _log('Lucent focus default failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.47: AF3 pills became opt-in upstream - keep Pill for Default OSD users (once).
    try:
        from resources.lib import af3_defaultosd_toggle
        af3_defaultosd_toggle.pills_migrate()
        af3_defaultosd_toggle.style_migrate()
    except Exception:
        _log('Default OSD pills migration failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.8.68: AF3 OSD Flags Style - reinstall resource.images.af3.frbadges
    # when an FR-Badges style is chosen and the add-on is missing. Fenced.
    try:
        from resources.lib import af3_flagstyle
        af3_flagstyle.start_boot_ensure(monitor)
    except Exception:
        _log('Flag style check failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.62: NewPipe removed (AF3 Auto Trailers use the YouTube add-on) -
    # no more boot install of repository.twilight0 / plugin.video.newpipe.

    # 3.3.2: AF3 Subtitle Buttons - make sure script.subtitle.cycler is
    # installed (repository.taiseer) so its OSD button works. Background
    # thread, delayed, waits out first-run and playback. Fenced.
    try:
        from resources.lib import subtitle_tools
        if subtitle_tools.toggle_on():
            subtitle_tools.start_boot_ensure(monitor)
    except Exception:
        _log('Subtitle Cycler check failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.1: Najd Smart Subtitles - install / update the bundled Piers
    # edition, make it Kodi's subtitle service the first time, FFmpeg tools
    # on CoreELEC once. Background thread, delayed, waits out first-run and
    # playback. Fenced.
    try:
        from resources.lib import najd_subs
        najd_subs.start_boot_ensure(monitor)
    except Exception:
        _log('Najd check failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.21: the old Account Manager / Account Viewer add-ons are built into
    # AB Wizard 4.3.0+ - remove them once the wizard has moved the accounts
    # and nothing else imports them. Background thread, delayed, waits out
    # first-run and playback. Fenced.
    try:
        from resources.lib import am_retire
        am_retire.start_boot(monitor)
    except Exception:
        _log('Old Account Manager removal failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.36: video add-ons that still ask for script.module.acctmgr (Fen Light,
    # POV, Umbrella: "Unknown addon id" every second at start-up while they wait
    # for its Trakt state) are pointed at AB Wizard's built-in Account Manager
    # (am_redirect.py). Background thread. Fenced.
    try:
        from resources.lib import am_redirect
        threading.Thread(target=am_redirect.run, name='abk-am-redirect', daemon=True).start()
    except Exception:
        _log('Account Manager redirect failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.7.22: Search All - when the episode it played ends by itself, Kodi's
    # replay of the launching TMDbHelper item searches the NEXT episode.
    try:
        from resources.lib import search_nextep
        search_nextep.start(live)
    except Exception:
        _log('Search All next-episode listener failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.8.79: Blu-ray disc images from a stream - the 127.0.0.1 disc server
    # (menus on any system) and the rescue of a disc link Kodi handed to
    # FFmpeg. Idles while Toggles > AF3: Disc Menu for ISO Streams is off.
    try:
        from resources.lib import disc_stream
        disc_stream.start(monitor)
    except Exception:
        _log('Disc streams failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.23: inputstream.adaptive "Permanent failure" (Kodi 22) - retried
    # with the steps that need no restart, with a debug log of the retry
    # (isa_rescue.py). Fenced.
    try:
        from resources.lib import isa_rescue
        isa_rescue.start(live)
    except Exception:
        _log('ISA rescue failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.33: Playback Rescue - an add-on left "waiting on thread" after its
    # video ended is stopped (StopScript) once nothing plays; long-press Stop
    # does it on demand (invoker_rescue.py). Fenced.
    try:
        from resources.lib import invoker_rescue
        invoker_rescue.start(live)
    except Exception:
        _log('Playback rescue failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 5.2.34: YouTube - TizenTube player: the bar's keymap and the engine
    # (SponsorBlock skips / Skip button, kept speed) for plugin.video.youtube
    # videos (tt_player.py). Fenced.
    try:
        from resources.lib import tt_player
        tt_player.start(live)
    except Exception:
        _log('TizenTube player failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.11.0: Usenet for Search All - the 127.0.0.1 NZB server that streams
    # an NZB straight from the news server (usenet_stream.py). Idles until a
    # pick asks it to open a release. Fenced.
    try:
        from resources.lib import usenet_stream
        usenet_stream.start(monitor)
    except Exception:
        _log('NZB server failed to start (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.7.32: AF3 Lucent Player Back keymap follows the toggle / active skin
    # (a skin switch or a skin-settings reset leaves no stale keymap behind).
    try:
        from resources.lib import lucent_back
        lucent_back.sync_keymap()
    except Exception:
        _log('Lucent Player Back keymap sync failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.10.4: the Lucent Player badge style (AF3: OSD Flags Style) also in
    # Arctic Zephyr Rounded - skin strings belong to the active skin, so the
    # chosen style is written into whichever Lucent Player skin is running.
    try:
        from resources.lib import af3_flagstyle
        af3_flagstyle.sync_skin_string()
    except Exception:
        _log('Flag style skin string sync failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # 4.12.105: What's New on screen by itself after an AB Tools update (once
    # the screen is quiet) - not only when the add-on is next opened. Its own
    # thread: it may wait out a whole film, the watchdog below must not.
    try:
        from resources.lib import whats_new
        if whats_new.pending():
            threading.Thread(target=whats_new.auto_show, args=(monitor,),
                             name='abk-whats-new', daemon=True).start()
    except Exception:
        _log('What\'s New after the update failed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)

    # From here the service stays alive for the rest of the Kodi session and
    # watches the patch targets: a Kodi add-on update replaces the add-on
    # folder wholesale, which silently wipes every patch we applied to it.
    # The watchdog notices and puts them straight back. Fenced so a fault in
    # it can never take the service (and therefore first-run) down with it.
    try:
        from resources.lib import patch_watchdog
        patch_watchdog.watch(monitor)
    except Exception:
        _log('Auto-patch watchdog crashed (ignored):\n%s'
             % traceback.format_exc(), xbmc.LOGERROR)


if __name__ == '__main__':
    try:
        main()
    finally:
        # 4.12.122: name the threads that still hold the interpreter open.
        # kodi.log 2026-12-02 13:41 (Shield, 4.12.94 -> 4.12.116): "script
        # didn't stop in 5 seconds - let's kill it" after the watchdog had
        # already stopped - a non-daemon thread was still running.
        # 5.2.19: daemon threads too, each with the line it is stuck on. Kodi waits on
        # every Python thread of the script, daemon or not (kodi.log 2026-12-11 17:50:
        # "waiting on thread 545694575904" -> killed after 5 s -> SIGSEGV in
        # CVideoPlayer::OnExit), and the old line named none of them.
        try:
            import sys as _sys
            _frames = _sys._current_frames()
            _left = []
            for t in threading.enumerate():
                if t is threading.main_thread() or not t.is_alive():
                    continue
                _f = _frames.get(t.ident)
                _where = ('%s:%d %s' % (os.path.basename(_f.f_code.co_filename), _f.f_lineno,
                                        _f.f_code.co_name)) if _f else '?'
                _left.append('%s%s (%s, ident %s)' % (t.name, '' if t.daemon else ' [non-daemon]',
                                                      _where, t.ident))
            if _left:
                xbmc.log('[AbukarimTools Service] still running at exit: %s'
                         % '; '.join(_left), xbmc.LOGWARNING)
        except Exception:
            pass
        # 3.2.16: free the heartbeat when this copy stops (add-on update /
        # shutdown) so the next copy is not turned away as a duplicate
        if _OWNS_HEARTBEAT:
            try:
                from resources.lib import svc_state
                svc_state.release()
            except Exception:
                pass
