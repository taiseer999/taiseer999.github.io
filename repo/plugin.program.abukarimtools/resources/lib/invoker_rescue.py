# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""invoker_rescue.py - ABUKARIM TOOLS 5.2.33 (5.2.35: per invoker, unbroken waits only)

Playback Rescue: get playback working again without restarting Kodi.

kodi.log / crash log 2026-12-18 19:23-19:46 (AM9, Kodi 22 RC2): a plugin that
plays through its own 127.0.0.1 proxy (master.m3u8) finishes its script, and
Kodi logs "CPythonInvoker(N, .../default.py): waiting on thread ..." for as
long as the proxy thread lives. That is NORMAL while the video plays (the
proxy serves it) and ends a moment after CloseFile. The bad case is the one
that never ends: the stream stalls, the invoker stays alive for good, every
new play from that add-on fails ("GetDirectory(...) failed") and only a Kodi
restart cleared it (SIGABRT at 19:46:02).

Two ways out, no restart:
  * Manual - long-press STOP on the remote (or X on a keyboard), or
        RunScript(plugin.program.abukarimtools, rescue):
      stop the player, clear both playlists, close dialogs, then StopScript
      every plugin/script invoker still "waiting on thread" (Kodi asks it to
      stop and kills it after 5 s - the same path as "script didn't stop in
      5 seconds - let's kill it").
  * Automatic (service): an invoker still "waiting on thread" with NOTHING
      playing for STUCK_IDLE seconds gets the same StopScript. Never while a
      video plays - that would cut a healthy stream.

Never touches AB Tools' own invokers or service add-ons. Never raises.
"""
import json
import os
import re
import threading
import time
from datetime import datetime

import xbmc
import xbmcgui
import xbmcvfs

LOG = xbmcvfs.translatePath('special://logpath/kodi.log')
WAIT_RE = re.compile(
    r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\.\d+ .*?CPythonInvoker\((\d+), (.+?)\): waiting on thread',
    re.M)
SELF = 'plugin.program.abukarimtools'
TITLE = 'ABUKARIM TOOLS'
POLL = 2.0
STUCK_IDLE = 20.0          # automatic: seconds of "waiting" with nothing playing
FRESH = 6.0                # a "waiting" line this recent means the invoker is still waiting
REPEAT = 60.0              # the same add-on is stopped at most once a minute
GAP = 10.0                 # seconds between two "waiting" lines of one invoker that end a run

KEYMAP_DIR = 'special://profile/keymaps/'
KEYMAP_PATH = KEYMAP_DIR + 'abk-playback-rescue.xml'
_ACTION = 'RunScript(plugin.program.abukarimtools,rescue)'
KEYMAP = ('<keymap>\n'
          '    <!-- AB Tools - Playback Rescue: long-press Stop when playback fails,\n'
          '         instead of restarting Kodi (invoker_rescue.py). -->\n'
          '    <global>\n'
          '        <keyboard>\n'
          '            <stop mod="longpress">%s</stop>\n'
          '            <x mod="longpress">%s</x>\n'
          '        </keyboard>\n'
          '        <remote>\n'
          '            <stop mod="longpress">%s</stop>\n'
          '        </remote>\n'
          '    </global>\n'
          '</keymap>\n') % (_ACTION, _ACTION, _ACTION)

_state = {'pos': -1, 'idle_since': None}
_waiting = {}      # path -> (first_seen, last_seen) epoch seconds, from the log
_stopped = {}      # path -> when we last stopped it


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools PlaybackRescue] %s' % msg, level)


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


def _addon_of(path):
    p = path.replace('\\', '/')
    if '/addons/' not in p:
        return ''
    return p.split('/addons/', 1)[1].split('/', 1)[0]


def _target(path):
    name = _addon_of(path)
    return bool(name) and name != SELF and name.startswith(('plugin.', 'script.'))


def _ts(text):
    try:
        return datetime.strptime(text, '%Y-%m-%d %H:%M:%S').timestamp()
    except ValueError:
        return 0.0


# ---- the log ----------------------------------------------------------------------------------------

def _read_new():
    """kodi.log written since the last look (from the start when the log was begun again)."""
    try:
        size = os.path.getsize(LOG)
    except OSError:
        return ''
    pos = _state['pos']
    if pos < 0:                                  # first look: only the last 200 KB
        pos = max(0, size - 200 * 1024)
    elif size < pos:                             # new log (Kodi restarted / rotated)
        pos = 0
    if size == pos:
        _state['pos'] = size
        return ''
    try:
        with open(LOG, 'rb') as handle:
            handle.seek(pos)
            data = handle.read(size - pos)
    except OSError:
        return ''
    _state['pos'] = size
    return data.decode('utf-8', 'replace')


def _update_waiting():
    """5.2.35: one entry per invoker (its id and path), and one unbroken run of its
    "waiting on thread" lines - kodi.log 2026-12-18 20:52:18 (Mac): two short waits of
    DIFFERENT TMDbHelper script.py invokers 50 s apart were taken for one stuck script."""
    for m in WAIT_RE.finditer(_read_new()):
        path = m.group(3)
        if not _target(path):
            continue
        ts, key = _ts(m.group(1)), (m.group(2), path)
        first, last = _waiting.get(key, (ts, ts))
        if ts - last > GAP:                      # a new wait of this invoker
            first = ts
        _waiting[key] = (min(first, ts), ts)
    now = time.time()
    for key in [k for k, (_f, last) in _waiting.items() if now - last > 120]:
        del _waiting[key]


def _still_waiting(fresh=FRESH):
    """{path: seconds it has waited without a break} of invokers still waiting."""
    now, out = time.time(), {}
    for (_inv, path), (first, last) in _waiting.items():
        if now - last <= fresh:
            out[path] = max(out.get(path, 0.0), last - first)
    return out


def _stop(path):
    _stopped[path] = time.time()
    for key in [k for k in _waiting if k[1] == path]:
        del _waiting[key]
    _log('stopping stuck add-on script: %s' % path, xbmc.LOGWARNING)
    xbmc.executebuiltin('StopScript(%s)' % path)


# ---- manual -----------------------------------------------------------------------------------------

def _reset_player():
    player = xbmc.Player()
    if player.isPlaying() or xbmc.getCondVisibility('Player.HasMedia'):
        xbmc.executebuiltin('PlayerControl(Stop)')
        for _ in range(25):                      # up to 5 s for VideoPlayer to close
            xbmc.sleep(200)
            if not xbmc.getCondVisibility('Player.HasMedia'):
                break
    for pid in (0, 1):
        _rpc('Playlist.Clear', {'playlistid': pid})
    xbmc.executebuiltin('Dialog.Close(all,true)')


def rescue_now():
    """Long-press Stop / RunScript(plugin.program.abukarimtools, rescue)."""
    _log('manual rescue')
    _reset_player()
    # a healthy proxy thread ends right after CloseFile - give it 2 s, then
    # stop whatever is still waiting
    xbmc.sleep(2000)
    _state['pos'] = -1
    _waiting.clear()
    _update_waiting()
    stuck = list(_still_waiting(fresh=4.0))
    for path in stuck:
        _stop(path)
    if stuck:
        names = ', '.join(sorted({_addon_of(p) for p in stuck}))
        msg = '%s %s' % (_T(32753, 'Stopped stuck add-on:'), names)
    else:
        msg = _T(32754, 'Player reset - play the video again.')
    xbmcgui.Dialog().notification(TITLE, msg, xbmcgui.NOTIFICATION_INFO, 4000)


# ---- automatic --------------------------------------------------------------------------------------

def _tick():
    _update_waiting()
    now = time.time()
    if xbmc.getCondVisibility('Player.HasMedia'):
        _state['idle_since'] = None
        return
    if _state['idle_since'] is None:
        _state['idle_since'] = now
    idle = now - _state['idle_since']
    for path, waited in _still_waiting().items():
        if (idle >= STUCK_IDLE and waited >= STUCK_IDLE
                and now - _stopped.get(path, 0) > REPEAT):
            _stop(path)
            xbmcgui.Dialog().notification(
                TITLE, '%s %s' % (_T(32753, 'Stopped stuck add-on:'), _addon_of(path)),
                xbmcgui.NOTIFICATION_INFO, 4000)


def _loop(monitor):
    _log('watching for add-ons stuck after playback')
    while not monitor.abortRequested():
        if monitor.waitForAbort(POLL):
            break
        try:
            _tick()
        except Exception as e:
            _log('tick failed (ignored): %s' % e, xbmc.LOGWARNING)


def sync_keymap():
    try:
        current = None
        if xbmcvfs.exists(KEYMAP_PATH):
            fh = xbmcvfs.File(KEYMAP_PATH)
            try:
                current = fh.read()
            finally:
                fh.close()
        if current != KEYMAP:
            xbmcvfs.mkdirs(KEYMAP_DIR)
            fh = xbmcvfs.File(KEYMAP_PATH, 'w')
            try:
                fh.write(KEYMAP)
            finally:
                fh.close()
            xbmc.executebuiltin('Action(reloadkeymaps)')
            _log('keymap written: long-press Stop = Playback Rescue')
    except Exception as e:
        _log('keymap failed (ignored): %s' % e, xbmc.LOGWARNING)


def start(monitor=None):
    """service.py: once per service start."""
    sync_keymap()
    threading.Thread(target=_loop, args=(monitor or xbmc.Monitor(),),
                     name='abk-playback-rescue', daemon=True).start()


if __name__ == '__main__':
    rescue_now()
