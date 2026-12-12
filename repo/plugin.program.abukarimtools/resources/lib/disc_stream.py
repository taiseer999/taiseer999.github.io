# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
disc_stream.py - ABUKARIM TOOLS (4.8.79)

Whole Blu-ray discs (.iso images) from a stream link - Debrid, TorBox,
Usenet through AIOStreams - played as discs: menus, chapters, languages,
subtitles, without downloading the image first.

Two parts, both behind Toggles > "AF3: Disc Menu for ISO Streams"
(skin bool abk.discmenu):

1. The disc server (service.py, one per Kodi session, 127.0.0.1 only).
   open_image(link) reads the image's UDF file system over a few ranged
   reads (disc_udf.py), remembers the disc in addon_data, and Kodi opens
     bluray://<http://127.0.0.1:<port>/abkdisc/<key>/>/menu
   Kodi's Blu-ray reader (libbluray) then asks this server for index.bdmv,
   the playlists and clip files, and the streams as it plays them; each
   request becomes the same range of the image link. Nothing is cached on
   disk, nothing is fetched that Kodi does not read.

2. The rescue (Player callbacks in the service). A disc image behind a link
   with no .iso in it (debrid / AIOStreams resolver links) is handed by Kodi
   to FFmpeg, which cannot read a disc, and playback fails. When a stream
   that may be a disc fails to start, its first bytes are checked for the
   ISO 9660 / UDF volume marks; a disc is opened again as a disc:
     CoreELEC / LibreELEC  udf://<link>/BDMV/index.bdmv  (Kodi reads it itself;
                           Java menus with "JRE for BD-J menus", disc_menu.py)
     other systems         through the disc server above (Kodi on the Mac
                           hangs on a streamed udf:// image)

Java (BD-J) menus need Java in Kodi: only CoreELEC / LibreELEC have it
(tools.jre.zulu). Elsewhere a disc with Java titles opens on its main movie
(the longest playlist) - opening its menu would stop at the first Java title.
Kodi's own Settings > Player > Discs > "Blu-ray playback mode" = Play main
movie is followed everywhere.
"""
import hashlib
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import urllib.request

import xbmc
import xbmcgui
import xbmcvfs

HOST = '127.0.0.1'
PATH_MARK = 'abkdisc'                         # in every served path (skin visibility)
PORT_PROP = 'abk.disc.port'
SOURCE_PROP = 'abk.disc.source'               # image link of the disc playing now
BUSY_PROP = 'abk.disc.busy'                   # a disc is being opened (Search All waits)
SETTING = 'abk.discmenu'
KEEP_FOR = 24 * 3600
_KODI_SAFE = '-._!()'                         # what URIUtils::URLEncode leaves alone
_VIDEO_EXT = ('.mkv', '.mp4', '.m4v', '.avi', '.m2ts', '.mts', '.ts', '.mov', '.webm', '.wmv',
              '.mpg', '.mpeg', '.flv', '.m3u8', '.mpd', '.strm', '.mp3', '.flac', '.aac')
_DISC_MARKS = (b'CD001', b'BEA01', b'NSR02', b'NSR03', b'BOOT2', b'TEA01')
_PLAYLIST = re.compile(r'^\d{5}\.mpls$', re.I)
_MAIN_TITLE = 2                               # Kodi disc.playback: Play main movie

_lock = threading.Lock()
_server = [None]
_stopping = [False]      # 5.1.1: set by stop_server() - no restart after it



def prefetch(key, tokens=None):
    """Right after a debrid disc is listed: the disc server fetches its small
    files (JARs, .bdmv, playlists, fonts, pictures), several at a time, and
    keeps them (4.12.90: in the server itself - 4.12.89 kept them in the
    script that listed the disc, where the server could not see them)."""
    number = port()
    if not number:
        return False
    body = json.dumps({'key': key, 'tokens': tokens or {}}).encode('utf-8')
    try:
        req = urllib.request.Request('http://%s:%d/abkctl/prefetch' % (HOST, number), data=body,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except Exception as e:
        _log('prefetch not started: %s' % e, xbmc.LOGWARNING)
        return False


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools Disc] %s' % msg, level)


def _home():
    return xbmcgui.Window(10000)


def enabled():
    return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % SETTING))


def kodi_encode(text):
    """Kodi's URIUtils::URLEncode (how a URL nested in bluray:// / udf:// is written)."""
    out = []
    for b in text.encode('utf-8'):
        c = chr(b)
        out.append(c if c.isascii() and (c.isalnum() or c in _KODI_SAFE) else '%%%02x' % b)
    return ''.join(out)


def on_coreelec():
    try:
        with open('/etc/os-release', encoding='utf-8') as f:
            text = f.read().lower()
        return 'coreelec' in text or 'libreelec' in text
    except Exception:
        return False


def _data_file():
    folder = xbmcvfs.translatePath('special://profile/addon_data/plugin.program.abukarimtools/')
    return os.path.join(folder, 'disc_streams.json')


# ───────────────────────── links ─────────────────────────

def split_link(link):
    """'url|Header=value&...' (Kodi's form) -> (url, headers)."""
    url, _sep, extra = str(link or '').partition('|')
    headers = {'User-Agent': 'Kodi'}
    for pair in extra.split('&') if extra else []:
        name, _eq, value = pair.partition('=')
        if name:
            headers[urllib.parse.unquote(name)] = urllib.parse.unquote(value)
    return url, headers


def _open_range(link, start, length, timeout=30):
    url, headers = split_link(link)
    headers['Range'] = 'bytes=%d-%d' % (start, start + length - 1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)


def read_range(link, start, length, timeout=30):
    with _open_range(link, start, length, timeout) as r:
        if r.status != 206:
            raise IOError('the link does not answer ranges (HTTP %d)' % r.status)
        return r.read(length)


def maybe_disc(path):
    """Cheap test before any network: an http link that is not plainly a video file."""
    p = str(path or '')
    low = p.lower()
    if not low.startswith(('http://', 'https://')) or ('/%s/' % PATH_MARK) in low:
        return False                                  # not a stream, or our own disc server
    bare = urllib.parse.urlsplit(p.split('|', 1)[0]).path.lower()
    return not bare.endswith(_VIDEO_EXT)


def probe(link, waits=(45, 30)):
    """(final link, image size) when the link is a disc image, else None.
    Sector 16 holds the ISO 9660 / UDF volume recognition marks. Usenet links
    from AIOStreams answer only once the file is ready - one more wait then."""
    url, headers = split_link(link)
    extra = link.split('|', 1)[1] if '|' in str(link) else ''
    for timeout in waits:
        req = urllib.request.Request(url, headers=dict(headers, Range='bytes=32768-34815'))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                head = r.read(2048)
                final = r.geturl() or url
                named = r.headers.get('Content-Disposition') or ''
                total = str(r.headers.get('Content-Range') or '').rsplit('/', 1)[-1]
                status = r.status
            break
        except Exception as e:
            _log('probe: %s' % e, xbmc.LOGWARNING)
            if 'timed out' not in str(e).lower() or xbmc.Monitor().abortRequested():
                return None
    else:
        return None
    if status != 206:
        return None
    is_disc = any(m in head[:16] for m in _DISC_MARKS) or re.search(r'\.(?:iso|img)\b', named, re.I)
    if not is_disc:
        return None
    size = int(total) if total.isdigit() else 0
    return (final + ('|' + extra if extra else '')), size


# ───────────────────────── Blu-ray structures ─────────────────────────

def has_java(index):
    """index.bdmv: does First Play, Top Menu or any title run a BD-J object?
    (BD spec: Indexes() at the address in bytes 8-11 - length, FirstPlayback,
    TopMenu, number_of_Titles, titles; object type in the top 2 bits, 2 = BD-J.)
    Unreadable -> True (the main movie is the safe choice)."""
    try:
        if index[:4] != b'INDX':
            return True
        at = struct.unpack_from('>I', index, 8)[0] + 4
        kinds = [index[at] >> 6, index[at + 12] >> 6]
        titles = struct.unpack_from('>H', index, at + 24)[0]
        kinds += [index[at + 26 + 12 * n] >> 6 for n in range(titles)]
        return 2 in kinds
    except Exception:
        return True


def playlist_seconds(mpls):
    """A .mpls playlist's length: sum of OUT-IN of its play items (45 kHz)."""
    try:
        if mpls[:4] != b'MPLS':
            return 0.0
        at = struct.unpack_from('>I', mpls, 8)[0]
        count = struct.unpack_from('>H', mpls, at + 6)[0]
        at += 10
        ticks = 0
        for _ in range(count):
            size = struct.unpack_from('>H', mpls, at)[0]
            # PlayItem: name 5, codec 4, flags 2, STC id 1, IN 4, OUT 4
            t_in, t_out = struct.unpack_from('>II', mpls, at + 2 + 12)
            if t_out > t_in:
                ticks += t_out - t_in
            at += 2 + size
        return ticks / 45000.0
    except Exception:
        return 0.0


def main_playlist(names, fetch):
    """The longest of the disc's playlists (Kodi's own idea of the main movie)."""
    best, best_len = '', 0.0
    for name in sorted(n for n in names if _PLAYLIST.match(n))[:300]:
        try:
            length = playlist_seconds(fetch(name))
        except Exception:
            length = 0.0
        if length > best_len:
            best, best_len = name, length
    return best, best_len


def kodi_disc_mode():
    """Kodi's Settings > Player > Discs > Blu-ray playback mode (disc.playback)."""
    try:
        q = {'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
             'params': {'setting': 'disc.playback'}}
        return int(json.loads(xbmc.executeJSONRPC(json.dumps(q)))['result']['value'])
    except Exception:
        return None


# ───────────────────────── the registry (plugin call <-> service) ─────────────────────────

_registry = {'mtime': -1, 'data': {}}       # 4.12.92: lost in 4.12.91


def _load():
    path = _data_file()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}
    with _lock:
        if mtime != _registry['mtime']:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                _registry['data'] = data if isinstance(data, dict) else {}
            except Exception:
                _registry['data'] = {}
            _registry['mtime'] = mtime
        return _registry['data']


def _remember(key, disc):
    now = time.time()
    data = {k: v for k, v in dict(_load()).items()
            if isinstance(v, dict) and now - float(v.get('at') or 0) < KEEP_FOR}
    data[key] = dict(disc, at=int(now))
    path = _data_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(data, f)
        os.replace(path + '.tmp', path)
    except Exception as e:
        _log('disc not remembered: %s' % e, xbmc.LOGWARNING)


def disc_for(key):
    return _load().get(key)


def key_of(path):
    """The disc key in a served path (bluray://http%3a%2f%2f127.0.0.1...abkdisc%2fKEY...)."""
    p = urllib.parse.unquote(urllib.parse.unquote(str(path or '')))
    m = re.search(r'/%s/([0-9a-f]{12})/' % PATH_MARK, p)
    return m.group(1) if m else ''


# ───────────────────────── opening a disc ─────────────────────────

def port():
    try:
        return int(_home().getProperty(PORT_PROP) or 0)
    except ValueError:
        return 0


def open_image(link, size=0):
    """Read the image's file system and remember it. Returns
    {'key', 'base' (bluray://.../, ends with '/'), 'java', 'main' (.mpls or '')}
    or None (no server, not a Blu-ray image, or the link gives no ranges)."""
    number = port()
    if not number:
        _log('the disc server is not running', xbmc.LOGWARNING)
        return None
    if not size:
        found = probe(link, waits=(30,))
        if not found:
            return None
        link, size = found
    if size <= 0:
        return None
    from resources.lib import disc_udf
    started = time.time()
    try:
        image = disc_udf.Image(lambda off, n: read_range(link, off, n), size).open()
        files = image.disc_files()
    except Exception as e:
        _log('image not read as a Blu-ray disc: %s' % e, xbmc.LOGWARNING)
        return None
    key = hashlib.sha1(link.split('|', 1)[0].encode('utf-8')).hexdigest()[:12]
    lower = {k.lower(): v for k, v in files.items()}

    def small(rel):
        entry = lower.get(rel.lower())
        return disc_udf.file_bytes(image, entry) if entry and not entry.get('dir') else b''

    try:
        java = has_java(small('BDMV/index.bdmv'))
    except Exception:
        java = True
    names = [k.rsplit('/', 1)[-1] for k in files if k.lower().startswith('bdmv/playlist/')]
    main, seconds = main_playlist(names, lambda n: small('BDMV/PLAYLIST/' + n))
    _remember(key, {'link': link, 'size': size, 'files': files, 'java': java, 'main': main})
    base = 'bluray://%s/' % kodi_encode('http://%s:%d/%s/%s/' % (HOST, number, PATH_MARK, key))
    _log('disc image: %d files in %.1fs (%d reads), %s menus, main %s (%.0f min)'
         % (len(files), time.time() - started, image.reads, 'Java' if java else 'HDMV',
            main or '?', seconds / 60.0))
    return {'key': key, 'base': base, 'java': java, 'main': main, 'link': link}


def remember_debrid(source, code, files, java, main):
    """disc_debrid: a disc folder from a debrid torrent; each file is a redirect
    to its debrid link (files[rel]['url'], else resolved when Kodi asks)."""
    key = hashlib.sha1(source.encode('utf-8')).hexdigest()[:12]
    _remember(key, {'kind': 'debrid', 'svc': code, 'link': source, 'files': files,
                    'java': java, 'main': main})
    return key


def disc_info(key):
    """An opened disc again, by its key (the OSD buttons while it plays)."""
    disc = disc_for(key)
    number = port()
    if not disc or not number:
        return None
    base = 'bluray://%s/' % kodi_encode('http://%s:%d/%s/%s/' % (HOST, number, PATH_MARK, key))
    return {'key': key, 'base': base, 'java': disc.get('java', True), 'main': disc.get('main') or '',
            'link': disc.get('link') or ''}


def disc_path(disc, menu=None):
    """The bluray:// path to play for an opened disc: its menu, or its main movie
    when Kodi is set to Play main movie / the menus are Java without Java here."""
    if menu is None:
        menu = kodi_disc_mode() != _MAIN_TITLE and (on_coreelec() or not disc['java'])
    if menu or not disc.get('main'):
        return disc['base'] + 'menu', 'menu'
    return disc['base'] + 'BDMV/PLAYLIST/' + disc['main'], 'main movie'


def udf_path(link):
    """CoreELEC / LibreELEC: Kodi reads the streamed image itself."""
    return 'udf://%s/BDMV/index.bdmv' % kodi_encode(link.split('|', 1)[0])


# ───────────────────────── the server ─────────────────────────

# 4.12.90: the server itself is disc_server.py, run as its own python3
# process (inside Kodi only when the system has no python3) - see there why.

def _python():
    import shutil
    import subprocess
    import sys
    if sys.platform == 'darwin':
        cands = ['/opt/homebrew/bin/python3', '/usr/local/bin/python3',
                 '/Library/Developer/CommandLineTools/usr/bin/python3']
    else:
        cands = ['/usr/bin/python3', '/usr/local/bin/python3', shutil.which('python3') or '']
    for c in cands:
        if not c or not os.path.isfile(c) or not os.access(c, os.X_OK):
            continue
        try:
            out = subprocess.run([c, '-I', '-c', 'import ssl, http.server, json; print(1)'],
                                 capture_output=True, timeout=20)
            if out.returncode == 0 and out.stdout.strip() == b'1':
                return c
        except Exception:
            continue
    return ''


class _External(object):
    def __init__(self, proc):
        self.proc = proc

    def stop(self):
        try:
            self.proc.terminate()
            self.proc.wait(2)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


class _Inside(object):
    def __init__(self, srv):
        self.srv = srv

    def stop(self):
        try:
            self.srv.shutdown()
            self.srv.server_close()
        except Exception:
            pass


def _start_external():
    import subprocess
    py = _python()
    if not py:
        return 0
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'disc_server.py')
    proc = subprocess.Popen([py, '-I', script, '--serve', _data_file()], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=dict(os.environ, PYTHONUNBUFFERED='1'), close_fds=True)
    first = {}

    def reader():
        for raw in proc.stdout:
            line = raw.decode('utf-8', 'replace').rstrip('\n')
            if line.startswith('PORT '):
                first['port'] = int(line[5:])
            elif line.startswith('LOG '):
                try:
                    lvl, msg = line[4:].split(' ', 1)
                    xbmc.log(msg, int(lvl))
                except ValueError:
                    _log(line)
            elif line.strip():
                _log('server: %s' % line, xbmc.LOGWARNING)
        code = proc.wait()
        if _server[0] is not None and getattr(_server[0], 'proc', None) is proc:
            _server[0] = None
            _home().clearProperty(PORT_PROP)
            # 5.1.1: on shutdown systemd sends SIGTERM to the whole kodi
            # cgroup, so this process ends (0) before Kodi stops the service.
            # Restarting it inside Kodi then left a serve_forever thread that
            # held the service past Kodi's 5 s limit ("script didn't stop in
            # 5 seconds - let's kill it", kodi.log 2026-12-12 10:46:44-49).
            if _stopping[0] or xbmc.Monitor().abortRequested():
                _log('disc server process ended (%s) - Kodi is stopping, not restarted' % code)
                return
            _log('disc server process ended (%s) - restarting it inside Kodi' % code, xbmc.LOGWARNING)
            _start_inside('process ended')

    threading.Thread(target=reader, name='abk-disc-proc', daemon=True).start()
    for _ in range(100):
        if 'port' in first or proc.poll() is not None:
            break
        time.sleep(0.1)
    if 'port' not in first:
        _log('disc server process did not start (%s)' % py, xbmc.LOGWARNING)
        try:
            proc.kill()
        except Exception:
            pass
        return 0
    _server[0] = _External(proc)
    _log('disc server on %s:%d (own process, %s, pid %d)' % (HOST, first['port'], py, proc.pid))
    return first['port']


def _start_inside(why='no python3 found'):
    if _stopping[0]:
        return 0
    from resources.lib import disc_server
    srv = disc_server.make_server(_data_file(), lambda msg, level=xbmc.LOGINFO: _log(msg, level))
    threading.Thread(target=srv.serve_forever, name='abk-disc-server', daemon=True).start()
    _server[0] = _Inside(srv)
    _home().setProperty(PORT_PROP, str(srv.server_address[1]))
    _log('disc server on %s:%d (inside Kodi - %s)' % (HOST, srv.server_address[1], why))
    return srv.server_address[1]


def start_server():
    if _server[0] is not None:
        return True
    try:
        number = _start_external() or _start_inside()
        if not number:
            return False
        _home().setProperty(PORT_PROP, str(number))
        return True
    except Exception as e:
        _log('disc server not started: %s' % e, xbmc.LOGERROR)
        return False


def stop_server():
    _stopping[0] = True
    srv = _server[0]
    _server[0] = None
    _home().clearProperty(PORT_PROP)
    if srv is not None:
        srv.stop()


# ───────────────────────── the rescue ─────────────────────────

_RESCUE_WINDOW = 25.0          # s from start to failure that counts as "would not open"


class _Rescue(xbmc.Player):

    def __init__(self):
        super().__init__()
        self.path = ''
        self.started = 0.0
        self.av = False
        self.item = None
        self.busy = False

    def _remember_item(self, path):
        try:
            from resources.lib import disc_menu
            self.item = disc_menu._listitem(path, chosen=False)
        except Exception:
            self.item = None

    def onPlayBackStarted(self):
        try:
            path = self.getPlayingFile() or ''
        except Exception:
            path = ''
        if not path:
            path = _last_opened_from_log()
        self.path, self.started, self.av = path, time.time(), False
        if path and key_of(path) == '' and not path.lower().startswith(('udf://', 'bluray://')):
            if _home().getProperty(SOURCE_PROP) and path.split('|', 1)[0] != \
                    _home().getProperty(SOURCE_PROP).split('|', 1)[0]:
                _home().clearProperty(SOURCE_PROP)           # another file: no disc now
        if self.path and enabled() and maybe_disc(self.path):
            self._remember_item(self.path)
        _clear_old_source_badge(path)

    def onAVStarted(self):
        self.av = True
        try:
            path = self.getPlayingFile()
        except Exception:
            path = ''
        pick = _sample_of_disc(path)
        if pick:
            threading.Thread(target=_play_whole_disc, args=(pick, path),
                             name='abk-disc-sample', daemon=True).start()
            return
        try:
            from resources.lib import disc_debrid
            disc_debrid.bind_playing(path)
        except Exception as e:
            _log('disc pick: %s' % e, xbmc.LOGWARNING)
        _source_badge_fallback(path)
        try:
            from resources.lib import stream_badges      # 4.9.9: bit depth / container / multi audio
            stream_badges.started(path)
        except Exception as e:
            _log('stream badges: %s' % e, xbmc.LOGWARNING)
        try:
            _explain_disc_button(path)
        except Exception:
            pass

    def onPlayBackError(self):
        self._failed('error')

    def onPlayBackStopped(self):
        self.path, self.item = '', None            # the user stopped it: never reopen
        _clear_stream_badges()

    def onPlayBackEnded(self):
        _clear_stream_badges()
        self._failed('ended')

    def _failed(self, how):
        path, self.path = self.path, ''
        if self.av or not path or self.busy:
            return
        if time.time() - self.started > _RESCUE_WINDOW or not enabled() or not maybe_disc(path):
            return
        item, self.item = self.item, None
        self.busy = True
        threading.Thread(target=self._reopen, args=(path, item, how),
                         name='abk-disc-rescue', daemon=True).start()

    def _reopen(self, link, item, how):
        home = _home()
        home.setProperty(BUSY_PROP, '1')
        xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        try:
            found = probe(link)
            if not found:
                _log('%s link (%s) is not a disc image - left alone' % (how, link.split('|', 1)[0][:80]))
                return
            final, size = found
            if on_coreelec():
                try:
                    from resources.lib import disc_menu
                    xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
                    disc_menu._ensure_jre()
                except Exception as e:
                    _log('Java check: %s' % e, xbmc.LOGWARNING)
                path, what = udf_path(final), 'udf'
            else:
                disc = open_image(final, size)
                if not disc:
                    return
                path, what = disc_path(disc)
            home.setProperty(SOURCE_PROP, final)
            _log('a Blu-ray image would not play (%s) - opening it as a disc (%s)' % (how, what))
            from resources.lib.i18n import T
            xbmcgui.Dialog().notification('ABUKARIM TOOLS', T(32269), xbmcgui.NOTIFICATION_INFO, 3000)
            li = item if item is not None else xbmcgui.ListItem(path=path, offscreen=True)
            li.setPath(path)
            if what != 'udf':
                li.setProperty('playlist_chosen', 'true')
            xbmc.Player().play(path, li)
        except Exception as e:
            _log('rescue failed: %s' % e, xbmc.LOGWARNING)
        finally:
            xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
            home.clearProperty(BUSY_PROP)
            self.busy = False


# 4.12.95: a whole-disc release picked in Search All, and the add-on starts
# the release's sample clip instead of the disc (kodi.log 2026-12-01 05:17:41:
# "the.odyssey.2026.complete.uhd.bluray-surcode.sample..m2ts", 10 s, then the
# TMDb Helper item again). The disc itself is opened and its main movie played.
_SAMPLE = re.compile(r'(?:^|[._\-\s\[(])sample(?:[._\-\s\])]|$)', re.I)


def _sample_of_disc(path):
    low = str(path or '').split('|', 1)[0]
    if not low.lower().startswith(('http://', 'https://')):
        return None
    name = urllib.parse.unquote(urllib.parse.urlsplit(low).path).rsplit('/', 1)[-1]
    if not _SAMPLE.search(name):
        return None
    try:
        from resources.lib import disc_debrid
        pick = disc_debrid.current_pick()
    except Exception:
        return None
    if not pick.get('hash') or pick.get('file') or time.time() - float(pick.get('ts') or 0) > 180:
        return None
    return pick


def _play_whole_disc(pick, sample):
    from resources.lib import disc_debrid, disc_menu
    from resources.lib.i18n import T
    name = urllib.parse.unquote(urllib.parse.urlsplit(sample.split('|', 1)[0]).path).rsplit('/', 1)[-1]
    _log('the pick started its sample clip (%s) - opening the whole disc' % name, xbmc.LOGWARNING)
    li = disc_menu._listitem('', 0.0)            # title / art / ids of what plays now
    try:
        xbmc.PlayList(xbmc.PLAYLIST_VIDEO).clear()   # no TMDb Helper item after it
    except Exception:
        pass
    home = _home()
    home.setProperty(BUSY_PROP, '1')         # 4.12.153: Search All waits on the swap, then tries its next pick
    xbmc.Player().stop()
    xbmcgui.Dialog().notification('ABUKARIM TOOLS', T(32426), xbmcgui.NOTIFICATION_INFO, 4000)
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
    try:
        try:
            disc = disc_debrid.open_disc(pick, sample)
        except disc_debrid.DebridError as e:
            iso = getattr(e, 'iso', None)
            if not iso:
                raise
            path = _iso_path(iso)                # 4.12.153: the disc is an .iso in the torrent
            li.setPath(path)
            if not path.lower().startswith('udf://'):
                li.setProperty('playlist_chosen', 'true')
            home.setProperty(SOURCE_PROP, iso['link'])
            _log('disc image instead of the sample: %s' % iso['path'])
            xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
            xbmc.Player().play(path, li)
            return
        if not disc or not disc.get('main'):
            raise disc_debrid.DebridError('no main movie playlist')
        path = disc['base'] + 'BDMV/PLAYLIST/' + disc['main']
        li.setPath(path)
        li.setProperty('playlist_chosen', 'true')
        _log('whole disc instead of the sample: %s' % path)
        xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
        disc_menu._play(path, li)
    except Exception as e:
        _log('whole disc for the sample: %s' % e, xbmc.LOGWARNING)
        xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
        xbmcgui.Dialog().notification('ABUKARIM TOOLS', T(32274), xbmcgui.NOTIFICATION_WARNING, 5000)
    finally:
        home.clearProperty(BUSY_PROP)


def _iso_path(iso):
    """Kodi path of a debrid .iso: udf:// on CoreELEC (Kodi reads it itself),
    else the image's file system through the disc server (as _reopen)."""
    if on_coreelec():
        try:
            from resources.lib import disc_menu
            disc_menu._ensure_jre()
        except Exception as e:
            _log('Java check: %s' % e, xbmc.LOGWARNING)
        return udf_path(iso['link'])
    disc = open_image(iso['link'], iso.get('size') or 0)
    if not disc:
        raise RuntimeError('the .iso in the torrent did not open')
    return disc_path(disc)[0]


def _clear_stream_badges():
    try:
        from resources.lib import stream_badges
        stream_badges.clear()
    except Exception:
        pass


def _clear_old_source_badge(path):
    """4.8.85: abk.lp.src (Search All pick's release type) belongs to the file
    that pick starts - drop it when something else plays (a disc reopened from
    that pick keeps it)."""
    home = _home()
    if not home.getProperty('abk.lp.src'):
        return
    low = str(path or '').lower()
    if low.startswith(('bluray://', 'udf://')) or ('/%s/' % PATH_MARK) in low:
        return
    try:
        age = time.time() - float(home.getProperty('abk.lp.src.ts') or 0)
    except ValueError:
        age = 1e9
    if age > 180:
        home.clearProperty('abk.lp.src')
        home.clearProperty('abk.lp.src.ts')
        home.clearProperty('abk.lp.imax')


def _source_badge_fallback(path):
    """4.8.87: no Search All pick to name the release type - the file type
    does: a Blu-ray stream (.m2ts, bluray://) is BLURAY, a disc image ISO."""
    home = _home()
    if home.getProperty('abk.lp.src'):
        return
    low = str(path or '').lower().split('|', 1)[0]
    bare = urllib.parse.urlsplit(low).path if low.startswith('http') else low
    src = ''
    if low.startswith('udf://') or bare.endswith('.iso'):
        src = 'ISO'
    elif low.startswith('bluray://') or bare.endswith(('.m2ts', '.mts')):
        src = 'BLURAY'
    if src:
        home.setProperty('abk.lp.src', src)
        home.setProperty('abk.lp.src.ts', str(int(time.time())))


def _explain_disc_button(path):
    """4.8.85: one log line saying why the AF3 Disc Menu button is (not) shown
    for an http .m2ts / .iso (the skin evaluates the same conditions)."""
    low = str(path or '').lower().split('|', 1)[0]
    if not low.startswith('http') or not (low.endswith('.m2ts') or '.iso' in low or PATH_MARK in low):
        return
    cond = xbmc.getCondVisibility
    parts = {'toggle on': cond('Skin.HasSetting(abk.discmenu)'),
             'disc pick': bool(_home().getProperty('abk.disc.pick')),
             'iso path': '.iso' in low,
             'skin buttons v7': _skin_has_buttons()}
    # 4.12.87: and what the skin itself makes of its condition - the line
    # said yes while the skin hid the button (a header after the .m2ts)
    try:
        from resources.lib.patcher import _AF3_DISCMENU_VIS
        parts['skin shows it'] = cond(_AF3_DISCMENU_VIS)
    except Exception:
        pass
    _log('Disc Menu button for %s: %s' % (low.rsplit('/', 1)[-1][:60],
                                         ', '.join('%s=%s' % kv for kv in parts.items())))


def _skin_has_buttons():
    try:
        p = xbmcvfs.translatePath('special://skin/1080i/VideoOSD.xml')
        with open(p, 'r', encoding='utf-8') as f:
            return '<!-- ABUKARIM: AF3 disc menu buttons v7 -->' in f.read()
    except Exception:
        return None


def _last_opened_from_log():
    """The file Kodi's VideoPlayer opened last, from the end of kodi.log - for a
    link that failed before Python could ask the player for it."""
    try:
        path = xbmcvfs.translatePath('special://logpath/kodi.log')
        with open(path, 'rb') as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 65536))
            tail = f.read().decode('utf-8', 'replace')
        found = re.findall(r'VideoPlayer::OpenFile: (\S+)', tail)
        return found[-1] if found else ''
    except Exception:
        return ''


_players = []


def start(monitor=None):
    """service.py: the disc server and the rescue, for the rest of the session."""
    _stopping[0] = False
    start_server()
    if not _players:
        _players.append(_Rescue())
    _log('disc streams ready (rescue %s)' % ('on' if enabled() else 'off until the toggle is on'))


def stop():
    """service.py, on Kodi's abort: end the server; nothing restarts it."""
    stop_server()
    del _players[:]
