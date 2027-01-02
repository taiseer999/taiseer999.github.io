# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
skin_rebuild.py - make a skinvariables skin (Arctic Fuse 2/3) really rebuild
its home menus / widgets after its nodes were changed on disk.

Why (3.2.43~beta8, from a kodi.log where "rebuild queued" did nothing):
the skin's skinvariables-build-templates.json runs

    route=action=buildtemplate&lastbuildtime={Skin.String(Shortcuts.RebuildDateTime)}

and script.skinvariables only regenerates when the hash of (those arguments +
the generator template + profile name) differs from the stored
Skin.String(script-skinvariables-generator-hash). The NODE FILES ARE NOT PART
OF THAT HASH, so after replacing them a plain RunScript(...build-templates...)
sees "already up to date" and returns silently. The skin's own editor and the
ABUKARIM Wizard's Patch GUI bump Shortcuts.RebuildDateTime first - so do we.

  * active skin   -> Skin.SetString(Shortcuts.RebuildDateTime,<now>) and run
                     the build (skinvariables regenerates and reloads the skin)
  * other skin    -> Kodi only keeps the ACTIVE skin's settings in memory, so
                     its addon_data/<skin>/settings.xml is edited directly:
                     new RebuildDateTime, generator hash(es) emptied. The menus
                     are rebuilt the next time that skin loads.
"""

import json
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

ADDON_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
STAMP_ID = 'Shortcuts.RebuildDateTime'


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools SkinRebuild] %s' % msg, level)


def _stamp():
    return time.strftime('%Y-%m-%d_%H:%M:%S')


def _templates_exist(skin_id):
    p = xbmcvfs.translatePath('special://home/addons/%s/shortcuts/'
                              'skinvariables-build-templates.json' % skin_id)
    return os.path.isfile(p)


def _mark_settings_file(skin_id, stamp):
    """Bump the stamp and empty the generator hashes in a non-active skin."""
    path = os.path.join(ADDON_DATA, skin_id, 'settings.xml')
    if not os.path.isfile(path):
        _log('%s: no settings.xml - it builds from scratch on first load' % skin_id)
        return False
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    new = re.sub(
        r'(<setting id="script-skinvariables-generator[^"]*-hash"[^>]*?)'
        r'(?:/>|>[^<]*</setting>)',
        r'\1></setting>', text)
    stamp_re = re.compile(r'(<setting id="%s"[^>]*?)(?:/>|>[^<]*</setting>)'
                          % re.escape(STAMP_ID))
    if stamp_re.search(new):
        new = stamp_re.sub(lambda m: '%s>%s</setting>' % (m.group(1), stamp), new)
    else:
        new = new.replace('</settings>',
                          '    <setting id="%s" type="string">%s</setting>\n'
                          '</settings>' % (STAMP_ID, stamp), 1)
    if new == text:
        return False
    tmp = path + '.abk.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(new)
    os.replace(tmp, path)
    _log('%s: rebuild armed in settings.xml (stamp %s)' % (skin_id, stamp))
    return True


# ---------------------------------------------------------------------------
# skinvariables activity (3.2.47) - lets the patcher hold its ReloadSkin() until
# a skinvariables build has finished. skinvariables sets no "busy" property; the
# only evidence is: a build we started, its progress window, and the
# script-skinvariables-*.xml files it writes into the skin right before it
# calls ReloadSkin() itself.
# ---------------------------------------------------------------------------
BUILD_MARKER = os.path.join(ADDON_DATA, 'plugin.program.abukarimtools',
                            'skinvariables_build.started')
SV_START_GRACE = 30     # s: a build we started counts as running until it writes
SV_QUIET       = 10     # s: generated files must be still this long = finished


def _note_build_started():
    try:
        os.makedirs(os.path.dirname(BUILD_MARKER), exist_ok=True)
        with open(BUILD_MARKER, 'w') as f:
            f.write(str(time.time()))
    except Exception as e:
        _log('could not note build start: %s' % e, xbmc.LOGWARNING)


def last_generated_write():
    """mtime of the newest script-skinvariables-*.xml in the active skin (0 if none)."""
    newest = 0.0
    try:
        root = xbmcvfs.translatePath('special://skin/')
        for d in os.listdir(root):
            full = os.path.join(root, d)
            if not os.path.isdir(full):
                continue
            for f in os.listdir(full):
                if f.startswith('script-skinvariables') and f.endswith('.xml'):
                    try:
                        newest = max(newest, os.path.getmtime(os.path.join(full, f)))
                    except OSError:
                        pass
    except Exception:
        pass
    return newest


SV_STALE_MARK = 600
_MARK_SEEN = [0.0]


def busy():
    """Return a reason string while skinvariables is (probably) still building,
    else ''. Never raises."""
    try:
        now = time.time()
        last = last_generated_write()
        if last and now - last < SV_QUIET:
            return 'skin files written %ds ago' % int(now - last)
        if xbmc.getCondVisibility('Window.IsActive(progressdialog) | '
                                  'Window.IsActive(extendedprogressdialog)'):
            return 'progress window open'
        # 5.2.60: AF3 55.12.77+ marks its own menu build (one at a time); a mark left by a
        # build that failed is dropped after SV_STALE_MARK seconds without a generated write
        if xbmc.getInfoLabel('Window(Home).Property(ABK.ShortcutsBuilding)'):
            seen = _MARK_SEEN[0] = _MARK_SEEN[0] or now
            if now - max(seen, last or 0) < SV_STALE_MARK:
                return 'skin menu build running'
            xbmc.executebuiltin('ClearProperty(ABK.ShortcutsBuilding,Home)')
            _log('stale skin build mark cleared')
        _MARK_SEEN[0] = 0.0
        if os.path.exists(BUILD_MARKER):
            started = os.path.getmtime(BUILD_MARKER)
            if last >= started:
                os.remove(BUILD_MARKER)          # the build we started finished
            elif now - started < SV_START_GRACE:
                return 'build started %ds ago' % int(now - started)
            else:
                os.remove(BUILD_MARKER)          # nothing to rebuild (hash equal)
    except Exception as e:
        _log('busy check failed: %s' % e, xbmc.LOGWARNING)
    return ''


# ---------------------------------------------------------------------------
# 5.2.29: our builds no longer let script.skinvariables reload the skin itself.
# Its ReloadSkin() comes 45-120 s after the build starts, whatever is on screen
# then; under an open add-on window (Last Played, YouTube TV, a source list) it
# crashed Kodi (SIGSEGV, crash log 2026-12-17 10:45:49: AF3 update -> New Look
# -> rebuild -> reload 2 s after Last Played opened). We run the skin's own
# build list from a copy that adds no_reload=true to the template build, and
# owe the reload: once the build has written its files, the patcher's guarded
# reload (no add-on window, dialog or OSD up) does it.
# ---------------------------------------------------------------------------
NO_RELOAD_JSON = os.path.join(ADDON_DATA, 'plugin.program.abukarimtools',
                              'skinvariables_build_noreload.json')
RELOAD_OWED = os.path.join(ADDON_DATA, 'plugin.program.abukarimtools',
                           'skinvariables_build.reload')
RELOAD_OWED_MAX = 900   # s: a build that never wrote anything owes nothing


def _no_reload_copy(skin_id):
    """Path of the skin's build list with no_reload=true on every template build,
    or '' when that cannot be made (then the skin's own list runs, as before)."""
    try:
        src = xbmcvfs.translatePath('special://home/addons/%s/shortcuts/'
                                    'skinvariables-build-templates.json' % skin_id)
        with open(src, 'r', encoding='utf-8') as f:
            data = json.load(f)
        hits = [0]

        def walk(v):
            if isinstance(v, str):
                if 'action=buildtemplate' in v and 'no_reload' not in v:
                    hits[0] += 1
                    return v + '&no_reload=true'
                return v
            if isinstance(v, list):
                return [walk(x) for x in v]
            if isinstance(v, dict):
                return {k: (walk(x) if k != 'infolabels' else x) for k, x in v.items()}
            return v

        data = walk(data)
        if not hits[0]:
            return ''
        os.makedirs(os.path.dirname(NO_RELOAD_JSON), exist_ok=True)
        with open(NO_RELOAD_JSON, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return NO_RELOAD_JSON
    except Exception as e:
        _log('%s: no-reload build list failed (%s) - the build reloads itself'
             % (skin_id, e), xbmc.LOGWARNING)
        return ''


def _owe_reload():
    try:
        os.makedirs(os.path.dirname(RELOAD_OWED), exist_ok=True)
        with open(RELOAD_OWED, 'w', encoding='utf-8') as f:
            f.write(xbmc.getSkinDir())
    except Exception as e:
        _log('could not note owed reload: %s' % e, xbmc.LOGWARNING)


def new_session():
    """5.4.1, service start: a reload noted in an earlier Kodi session is not owed any more - this Kodi has just
    loaded the skin from the finished files. It used to fire later on, in the middle of something else."""
    try:
        home = xbmcgui.Window(10000)
        if home.getProperty('abk.session'):
            return                                   # the service alone was started again (an update)
        home.setProperty('abk.session', '1')
        from resources.lib import lucent_keep, patcher
        if os.path.exists(RELOAD_OWED) and last_generated_write() >= os.path.getmtime(RELOAD_OWED):
            os.remove(RELOAD_OWED)
        if os.path.exists(patcher._SKIN_RELOAD_MARKER) and not lucent_keep.colors_pending():
            os.remove(patcher._SKIN_RELOAD_MARKER)
            _log('a skin reload left from the last session - not needed any more')
    except Exception as e:
        _log('session check failed: %s' % e, xbmc.LOGWARNING)


def reload_owed():
    """Watchdog poll: once a no-reload build has written its files, hand the
    reload to the patcher's guarded one. True if handed over. Never raises."""
    try:
        if not os.path.exists(RELOAD_OWED):
            return False
        owed_at = os.path.getmtime(RELOAD_OWED)
        with open(RELOAD_OWED, 'r', encoding='utf-8') as f:
            skin = f.read().strip()
        if skin and skin != xbmc.getSkinDir():
            os.remove(RELOAD_OWED)               # other skin now: it loaded fresh
            return False
        if busy():
            return False
        if last_generated_write() < owed_at:
            if time.time() - owed_at > RELOAD_OWED_MAX:
                os.remove(RELOAD_OWED)           # nothing was written: nothing to show
            return False
        os.remove(RELOAD_OWED)
        _HANDED[0] = time.time()                 # 5.2.73
        from resources.lib import patcher
        patcher._mark_skin_reload()              # newer than the build's files
        _log('build finished - skin reload handed to the guarded reload')
        return True
    except Exception as e:
        _log('owed reload check failed: %s' % e, xbmc.LOGWARNING)
        return False


def addon_window_open():
    """True while a script window/dialog (Kodi ids 13000-13099: Last Played,
    YouTube TV, source lists, AB Tools pages) is on screen. ReloadSkin() under
    one rebuilds it while its script keeps the old controls - Kodi crashes."""
    try:
        # 5.4.1: AB Cinema stays alive under the windows opened from it (add-on
        # browser, video add-ons): a reload there lost the user's place in both.
        if xbmcgui.Window(10000).getProperty('ABCinema.App'):
            return True
        for wid in (xbmcgui.getCurrentWindowId(), xbmcgui.getCurrentWindowDialogId()):
            if 13000 <= wid <= 13099:
                return True
    except Exception:
        pass
    return False


# 5.0.7: one build at a time. On a slow box (Ugoos AM9: a template build took
# 80-117 s right after an AF3 reinstall) two or three builds started within
# seconds of each other - patcher, New Look, the skin's own first load - each
# finished with its own stamp and ReloadSkin(), and every reload started the
# next build: the skin reloaded every ~80 s. A rebuild asked for while one is
# still running is now held and started once that one has finished.
PENDING = os.path.join(ADDON_DATA, 'plugin.program.abukarimtools',
                       'skinvariables_build.pending')


def pending():
    return os.path.exists(PENDING)


# 5.2.73: kodi.log 2026-12-23 13:14:49 - the held rebuild started 2 s after the
# reload it had just handed over; that reload's Home started the skin's own
# build too, so two full builds (129 + 130 s) ran side by side. A held rebuild
# now waits RELOAD_SETTLE after such a reload, and is dropped when the skin's
# own build started after it was asked for - that build reads the same files.
RELOAD_SETTLE = 30
_HANDED = [0.0]


def run_pending():
    """Watchdog poll: start a held rebuild once skinvariables is quiet.
    True if one was started. Never raises."""
    try:
        if not os.path.exists(PENDING) or setup_held():
            return False
        try:
            from resources.lib import patcher
            if os.path.exists(patcher._SKIN_RELOAD_MARKER):
                return False                     # a reload is still to come
        except Exception:
            pass
        if time.time() - _HANDED[0] < RELOAD_SETTLE:
            return False
        reason = busy()
        if reason:
            if _MARK_SEEN[0] and _MARK_SEEN[0] > os.path.getmtime(PENDING):
                os.remove(PENDING)
                _log('held rebuild dropped - the skin\'s own build started after it was asked for')
            return False
        with open(PENDING, 'r', encoding='utf-8') as f:
            skin_id = f.read().strip()
        os.remove(PENDING)
        if skin_id and skin_id == xbmc.getSkinDir():
            _log('%s: held rebuild starts now' % skin_id)
            return force(skin_id)
    except Exception as e:
        _log('held rebuild failed: %s' % e, xbmc.LOGWARNING)
    return False


# ---------------------------------------------------------------------------
# 5.2.79: no menu build while the Installation Wizard applies its steps, ONE at
# the end. kodi.log 2026-12-25 02:00-02:03 (AM6B): the skin's own build, a second
# one after a skin reload and the restore step's ran side by side (73 + 68 + 54 s),
# each ended in a ReloadSkin(), and what Widgets Layout wrote was in none of
# them - its rebuild was held for the watchdog, which does not run during setup.
#   * our own builds: force() only notes the request while the hold is on
#   * the skin's own: its Home onload starts one only while no alarm named
#     rebuild_shortcuts exists (all AF3 releases) - the hold is that alarm
# Both live in Kodi's memory only, so a crash or restart ends the hold.
# ---------------------------------------------------------------------------
HOLD_PROP = 'abk.setup.holdbuilds'
SKIN_ALARM = 'rebuild_shortcuts'


def setup_held():
    try:
        return bool(xbmcgui.Window(10000).getProperty(HOLD_PROP))
    except Exception:
        return False


def _note_pending(skin_id):
    try:
        os.makedirs(os.path.dirname(PENDING), exist_ok=True)
        with open(PENDING, 'w', encoding='utf-8') as f:
            f.write(skin_id)
        return True
    except Exception as e:
        _log('could not hold rebuild: %s' % e, xbmc.LOGWARNING)
        return False


def _drop(*paths):
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


def setup_hold():
    """Hold every menu build (setup only). Called again before each step: an
    editor window of the skin cancels the alarm. Never raises."""
    try:
        first = not setup_held()
        alarm = xbmc.getCondVisibility('System.HasAlarm(%s)' % SKIN_ALARM)
        if first:
            xbmcgui.Window(10000).setProperty(HOLD_PROP, '1')
            if alarm:                            # the skin's own 1 s timer
                xbmc.executebuiltin('CancelAlarm(%s,true)' % SKIN_ALARM, True)
                alarm = False
            _log('setup: menu builds held until its last step')
        if not alarm:
            xbmc.executebuiltin('AlarmClock(%s,ClearProperty(%s,Home),120:00,silent)'
                                % (SKIN_ALARM, HOLD_PROP), True)
    except Exception as e:
        _log('setup hold failed: %s' % e, xbmc.LOGWARNING)


def setup_release():
    """End of the hold, however setup ended. A skin that never got to build its
    menus is noted, so the watchdog builds them. Never raises."""
    try:
        if not setup_held():
            return
        xbmcgui.Window(10000).clearProperty(HOLD_PROP)
        xbmc.executebuiltin('CancelAlarm(%s,true)' % SKIN_ALARM, True)
        skin = xbmc.getSkinDir()
        if _templates_exist(skin) and not last_generated_write() and not pending():
            _note_pending(skin)
    except Exception as e:
        _log('setup hold release failed: %s' % e, xbmc.LOGWARNING)


def _wait_idle(monitor, timeout):
    """True once no build is seen, False on timeout / Kodi stopping."""
    deadline = time.time() + timeout
    while busy():
        if time.time() >= deadline or monitor.waitForAbort(1):
            return False
    return not monitor.abortRequested()


def build_once(monitor, timeout=300):
    """Setup's last step: the single menu build, from everything the steps
    wrote. The restart that follows shows it, so no skin reload is made.
    Returns (ok, detail)."""
    skin = xbmc.getSkinDir()
    if not _templates_exist(skin):
        _drop(PENDING)
        return True, 'nothing to build (%s)' % skin
    if not _wait_idle(monitor, timeout):
        return False, 'another build did not finish'
    if skin == 'skin.arctic.fuse.3':
        try:                                     # else AF3's list refuses to run, and
            from resources.lib import af3_build_hold     # the next boot builds again
            af3_build_hold.mark_patched()
        except Exception as e:
            _log('AF3 build rule not set: %s' % e, xbmc.LOGWARNING)
    before = last_generated_write()
    t0 = time.time()
    if not force(skin, final=True):
        return False, 'build could not start'
    monitor.waitForAbort(2)
    idle = _wait_idle(monitor, timeout)
    if idle and last_generated_write() > before:
        try:                                     # what the watchdog would fix (and reload
            from resources.lib import af3_static_targets         # for) after the restart
            af3_static_targets.poll()
        except Exception as e:
            _log('static targets after the build: %s' % e, xbmc.LOGWARNING)
        _drop(PENDING, RELOAD_OWED, BUILD_MARKER)
        return True, 'built in %ds' % int(time.time() - t0)
    if monitor.abortRequested():
        return False, 'Kodi is stopping'
    # the new stamp is in the skin settings: the skin builds by itself at the next start
    _drop(PENDING, RELOAD_OWED)
    return False, 'no result after %ds - the skin builds its menus at the next start' \
        % int(time.time() - t0)


def force(skin_id, final=False):
    """Rebuild skin_id's skinvariables menus now (active) or on next load."""
    if skin_id == 'skin.arctic.fuse.3':                  # 5.4.0: AB Cinema Home - its menus are out while a tool works
        try:
            from resources.lib import cinema_home
            if cinema_home.before_build(final):
                _log('%s: rebuild noted - it runs when the menus of AB Cinema Home are back' % skin_id)
                return True
        except Exception as e:
            _log('AB Cinema Home: %s' % e, xbmc.LOGWARNING)
    stamp = _stamp()
    if skin_id == xbmc.getSkinDir():
        if not _templates_exist(skin_id):
            return False
        if setup_held() and not final:
            _log('%s: rebuild noted - setup builds the menus once, at its end' % skin_id)
            return _note_pending(skin_id)
        reason = busy()
        try:
            fresh = os.path.exists(BUILD_MARKER) and \
                time.time() - os.path.getmtime(BUILD_MARKER) < 3
        except OSError:
            fresh = False
        if reason and fresh:
            # same burst (one patch run asking twice): the build just started
            # has not read the nodes yet - it covers this request too
            _log('%s: joins the build started a moment ago' % skin_id)
            return True
        if reason:
            _note_pending(skin_id)
            _log('%s: a build is still running (%s) - this rebuild waits for it'
                 % (skin_id, reason))
            return True
        _note_build_started()
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (STAMP_ID, stamp))
        build_list = _no_reload_copy(skin_id)
        if build_list:
            _owe_reload()
        xbmc.executebuiltin('RunScript(script.skinvariables,run_executebuiltin='
                            '%s,use_rules)' % (build_list or
                            'special://skin/shortcuts/skinvariables-build-templates.json'))
        _log('%s: rebuild started (active skin, stamp %s%s)'
             % (skin_id, stamp, ', reload held for a safe moment' if build_list else ''))
        return True
    try:
        return _mark_settings_file(skin_id, stamp)
    except Exception as e:
        _log('%s: could not arm rebuild: %s' % (skin_id, e), xbmc.LOGWARNING)
        return False
