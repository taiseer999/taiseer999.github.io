# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""isa_rescue.py - ABUKARIM TOOLS 5.2.23, cause found and put right in 5.2.58

inputstream.adaptive "Permanent failure" (YouTube does not play until Kodi is
restarted), Kodi 22 on CoreELEC.

The cause, read in Kodi's source (CoreELEC/xbmc 814c174) with the debug log of
2026-12-22 09:06 - "Dll Initializing" and the failure in the same millisecond,
no "SECTION:LoadDLL", no "Could not locate":
  * once anything lists the folder "/" - or an EMPTY path, which Kodi's
    CPosixDirectory opens as "/" - CDirectoryCache keeps it under the key "";
  * from then on CFile::Exists("") is true (file key "" == folder key "");
  * CAddonDll::GetDllPath() asks exactly that for a built-in binary add-on
    (its library is in /usr/lib, its addon.xml in /usr/share, and
    special://xbmcaltbinaddons is empty on Linux), takes the "" as the library
    and gives up without a word. A restart empties the cache.

The cure: CDirectory::Create() on a folder directly under "/" that is already
there (/storage) succeeds, changes nothing on disk and drops the entry "".
  * guard: done every GUARD_EVERY seconds, so the entry does not live long;
  * rescue: done the moment the failure is seen in the log, and a YouTube
    video is played again. Should it still fail, the add-ons are read again
    once with Kodi's debug log on (addon_data/.../isa_rescue.log).
Turning the add-on off and on (5.2.23-5.2.57) is gone: it cannot help, and
while it was off Kodi played the video through ffmpeg, which looked repaired.

Kodi sends no onPlayBackError to Python, only "stopped": the log is read on
every stop. A trailer that fails is left alone - it goes on with IMDb. One
rescue at a time, and none for 10 minutes once every step failed.

Also: inputstream.adaptive in special://home/addons that Kodi ignores (the
system copy in /usr/share/kodi/addons is higher - "will be ignored" on every
add-on scan; put there by the Binary Installer) is moved to addon_data, out of
Kodi's way. Never raises.
"""
import json
import os
import re
import shutil
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

ISA = 'inputstream.adaptive'
FAIL = b'inputstream.adaptive returned bad status "Permanent failure"'
OPEN_ERROR = re.compile(rb'error opening \[(.+?)\]')
YT = 'plugin://plugin.video.youtube/'
LOG = xbmcvfs.translatePath('special://logpath/kodi.log')
DATA = xbmcvfs.translatePath('special://profile/addon_data/plugin.program.abukarimtools/')
NOTES = os.path.join(DATA, 'isa_rescue.log')
NOTES_MAX = 400 * 1024
BUSY = 'abk.isa_rescue.busy'          # home window: one rescue at a time, across service copies
GUARD_EVERY = 2.0                     # seconds between two clearings of the bad cache entry
TRY_WAIT = 25.0                       # seconds a retry gets to start playing
TRAILER_LAST = 'abk.trailer.last'      # home window: when a trailer was last asked for (engine / trailer_play)
TRAILER_FRESH = 30.0
GIVE_UP = 600.0                       # after every step failed: no new rescue for 10 min
TITLE = 'ABUKARIM TOOLS'

_state = {'pos': -1, 'gave_up': 0.0}
_players = []


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools ISARescue] %s' % msg, level)


def _T(sid, fallback):
    try:
        from resources.lib.i18n import T
        return T(sid) or fallback
    except Exception:
        return fallback


def _rpc(method, params=None):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})))
    except Exception:
        return {}


def _home():
    return xbmcgui.Window(10000)


# ---- the log ----------------------------------------------------------------------------------------

def _size():
    try:
        return os.path.getsize(LOG)
    except OSError:
        return -1


def _read_from(pos):
    """kodi.log from byte `pos` on (all of it when the log was started again), and its size now."""
    size = _size()
    if size < 0:
        return b'', pos
    if pos < 0 or size < pos:
        pos = 0
    if size == pos:
        return b'', size
    try:
        with open(LOG, 'rb') as handle:
            handle.seek(pos)
            return handle.read(size - pos), size
    except OSError:
        return b'', pos


def _new_failure():
    """(True, url) when the log written since the last look has the failure, else (False, '')."""
    chunk, _state['pos'] = _read_from(_state['pos'])
    at = chunk.rfind(FAIL)
    if at < 0:
        return False, ''
    found = OPEN_ERROR.search(chunk, at)
    return True, found.group(1).decode('utf-8', 'replace') if found else ''


def log_mark():
    """Where kodi.log ends now, for open_failed()."""
    return _size()


def open_failed(mark):
    """True when kodi.log, from byte `mark` on, says a video could not be opened."""
    return b'CVideoPlayer::OpenInputStream - error opening [' in _read_from(mark)[0]


def _busy():
    """A rescue is running (a flag older than 2 min was left by a killed service copy)."""
    try:
        return time.time() - float(_home().getProperty(BUSY) or 0) < 120
    except ValueError:
        return False


def _is_trailer():
    try:
        return time.time() - float(_home().getProperty(TRAILER_LAST) or 0) < TRAILER_FRESH
    except ValueError:
        return False


def _keep_notes(start, title):
    """The log written during the rescue (debug lines included) into isa_rescue.log, newest last."""
    chunk, _pos = _read_from(start)
    if not chunk:
        return
    try:
        os.makedirs(DATA, exist_ok=True)
        old = b''
        if os.path.exists(NOTES):
            with open(NOTES, 'rb') as handle:
                old = handle.read()
        text = old + ('\n===== %s =====\n' % title).encode('utf-8') + chunk
        with open(NOTES, 'wb') as handle:
            handle.write(text[-NOTES_MAX:])
    except OSError as e:
        _log('notes not kept: %s' % e, xbmc.LOGWARNING)


# ---- debug log for the rescue ------------------------------------------------------------------------

def _debug(on):
    """Turns Kodi's debug log on/off; returns what it was."""
    res = _rpc('Settings.GetSettingValue', {'setting': 'debug.showloginfo'})
    was = bool((res.get('result') or {}).get('value'))
    if was != on:
        _rpc('Settings.SetSettingValue', {'setting': 'debug.showloginfo', 'value': on})
    return was


# ---- the steps -----------------------------------------------------------------------------------------

def _top_folder():
    """The folder directly under "/" that Kodi's home is in (/storage); '' where this is not needed."""
    if not xbmc.getCondVisibility('System.Platform.Linux') or xbmc.getCondVisibility('System.Platform.Android'):
        return ''
    parts = xbmcvfs.translatePath('special://home/').split('/')
    top = '/' + parts[1] if len(parts) > 2 and not parts[0] and parts[1] else ''
    return top if top and os.path.isdir(top) else ''


def clear_root_entry():
    """Drop the directory cache's entry "" (see the top). The folder exists, so nothing is created."""
    top = _top_folder()
    if top:
        xbmcvfs.mkdir(top)
    return bool(top)


def _guard(monitor=None):
    monitor = monitor or xbmc.Monitor()
    try:
        while clear_root_entry():
            if monitor.waitForAbort(GUARD_EVERY):
                return
    except Exception as e:
        _log('guard stopped: %s' % e, xbmc.LOGWARNING)


def _step_cache(monitor):
    clear_root_entry()
    return True


def _step_rescan(monitor):
    xbmc.executebuiltin('UpdateLocalAddons', True)
    if monitor.waitForAbort(3):
        return False
    clear_root_entry()
    return True


def _enabled():
    res = _rpc('Addons.GetAddonDetails', {'addonid': ISA, 'properties': ['enabled']})
    return bool(((res.get('result') or {}).get('addon') or {}).get('enabled'))


def _ensure_enabled():
    """inputstream.adaptive enabled (it is never left off); True when it is."""
    for _ in range(4):
        if _enabled():
            return True
        _rpc('Addons.SetAddonEnabled', {'addonid': ISA, 'enabled': True})
        xbmc.sleep(500)
    return _enabled()


STEPS = (('cache', _step_cache), ('rescan', _step_rescan))


def _try_play(url, monitor):
    """Plays `url`; True once a video plays, False when the failure comes back, None on abort."""
    mark = _size()
    xbmc.Player().play(url)
    start = time.monotonic()
    while time.monotonic() - start < TRY_WAIT:
        if monitor.waitForAbort(0.5):
            return None
        try:
            if xbmc.Player().isPlayingVideo():
                return True
        except Exception:
            pass
        chunk, _pos = _read_from(mark)
        if FAIL in chunk:
            return False
    return False


def _rescue(url):
    monitor = xbmc.Monitor()
    home = _home()
    if not url.startswith(YT) or 'preview=' in url:      # nothing to play again: repair and say so
        clear_root_entry()
        home.clearProperty(BUSY)
        _log('cache entry cleared; %s is not replayed' % (url or 'the link'))
        if 'preview=' not in url:
            xbmcgui.Dialog().notification(TITLE, _T(32750, 'Done - play the video again.'),
                                          xbmcgui.NOTIFICATION_INFO, 5000)
        else:
            xbmc.executebuiltin('Dialog.Close(okdialog)')
        return
    start = _size()
    was_debug = _debug(True)
    worked = None
    try:
        xbmc.executebuiltin('Dialog.Close(okdialog)')          # Kodi's "playback failed"
        xbmcgui.Dialog().notification(TITLE, _T(32747, 'Restoring video playback...'),
                                      xbmcgui.NOTIFICATION_INFO, 4000)
        for name, step in STEPS:
            if not step(monitor):
                return
            _log('trying %s again after step "%s"' % (url, name))
            result = _try_play(url, monitor)
            if result is None:
                return
            if result:
                worked = name
                break
            xbmc.sleep(300)
            xbmc.executebuiltin('Dialog.Close(okdialog)')      # the retry's own "playback failed"
        if worked:
            _log('playback back without a restart - step "%s" did it' % worked)
            xbmcgui.Dialog().notification(TITLE, _T(32748, 'Video playback restored.'),
                                          xbmcgui.NOTIFICATION_INFO, 4000)
        else:
            _state['gave_up'] = time.monotonic()
            _log('every step failed - inputstream.adaptive needs a Kodi restart this time',
                 xbmc.LOGWARNING)
            xbmcgui.Dialog().notification(
                TITLE, _T(32749, 'Video playback could not be restored without restarting Kodi.'),
                xbmcgui.NOTIFICATION_WARNING, 7000)
    finally:
        _ensure_enabled()
        if not was_debug:
            _debug(False)
        _keep_notes(start, '%s  %s  (%s)' % (time.strftime('%Y-%m-%d %H:%M:%S'), url,
                                             'worked: ' + worked if worked else 'not restored'))
        _state['pos'] = _size()           # the rescue's own failures are not new ones
        home.clearProperty(BUSY)


def _on_stop(trailer=False):
    xbmc.sleep(400)                       # let Kodi write the lines
    failed, url = _new_failure()
    if not failed:
        return
    if trailer:
        _log('a trailer failed (%s) - left to its IMDb fallback' % (url or '?'))
        return
    try:
        if xbmc.Player().isPlayingVideo():
            _log('failure on %s, but another video plays already - left alone' % (url or 'a video'))
            return
    except Exception:
        pass
    if _state['gave_up'] and time.monotonic() - _state['gave_up'] < GIVE_UP:
        _log('failure again - every step failed %d s ago, not trying now'
             % (time.monotonic() - _state['gave_up']))
        return
    home = _home()
    if _busy():
        return
    home.setProperty(BUSY, str(time.time()))
    _log('inputstream.adaptive "Permanent failure" on %s - rescuing' % (url or 'a video'))
    try:
        _rescue(url)
    except Exception as e:
        home.clearProperty(BUSY)
        _log('rescue stopped: %s' % e, xbmc.LOGERROR)


class _Watch(xbmc.Player):

    # a video that cannot be opened only sends "stopped" (see the top); the log tells the two apart
    def onPlayBackStopped(self):
        if not _busy():
            threading.Thread(target=_on_stop, args=(_is_trailer(),), name='abk-isa-rescue',
                             daemon=True).start()

    onPlayBackEnded = onPlayBackStopped
    onPlayBackError = onPlayBackStopped


# ---- the copy Kodi ignores -----------------------------------------------------------------------------

def _version(folder):
    try:
        with open(os.path.join(folder, 'addon.xml'), encoding='utf-8', errors='replace') as handle:
            head = handle.read(4096)
        found = re.search(r'<addon\b[^>]*\bversion="([^"]+)"', head)
        return tuple(int(p) if p.isdigit() else 0 for p in re.split(r'[.~+-]', found.group(1))) \
            if found else None
    except OSError:
        return None


def _move_ignored_copy():
    system = os.path.join(xbmcvfs.translatePath('special://xbmc/addons/'), ISA)
    home = os.path.join(xbmcvfs.translatePath('special://home/addons/'), ISA)
    if not (os.path.isdir(system) and os.path.isdir(home)) or os.path.realpath(system) == os.path.realpath(home):
        return
    sys_v, home_v = _version(system), _version(home)
    if not sys_v or not home_v or home_v >= sys_v:
        return                            # Kodi uses the one in home: leave it
    target = os.path.join(DATA, 'ignored_addons', ISA)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.exists(target):
            shutil.rmtree(target, ignore_errors=True)
        shutil.move(home, target)
        _log('%s %s in special://home/addons (ignored - system copy %s) moved to %s'
             % (ISA, '.'.join(map(str, home_v)), '.'.join(map(str, sys_v)), target))
    except Exception as e:
        _log('ignored copy not moved: %s' % e, xbmc.LOGWARNING)


def start(monitor=None):
    """service.py: once per service start."""
    _state['pos'] = _size()
    _move_ignored_copy()
    if not _players:
        _players.append(_Watch())
        threading.Thread(target=_guard, args=(monitor,), name='abk-isa-guard', daemon=True).start()
    _log('watching for inputstream.adaptive "Permanent failure"')
