# -*- coding: utf-8 -*-
"""Download the saved stream of a history entry (1.3.0).

Runs inside the RunPlugin call that started it, with a background progress
bar.  Data goes to "<name>.part" and gets its real name only when complete.
A dropped connection continues with an HTTP Range request; on local folders a
download cut by a Kodi exit continues the next time it is started, provided
the link still serves a file of exactly the same size.

State lives on the Home window, so every plugin call can see it:
    abk.lastplayed.dl.<uid>         percent while running
    abk.lastplayed.dlcancel.<uid>   set to ask for a cancel
"""

import base64
import json
import os
import re
import shutil
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, quote, unquote, urlsplit, urlunsplit

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

import store

RUN = 'abk.lastplayed.dl.'
CANCEL = 'abk.lastplayed.dlcancel.'
CHUNK = 256 * 1024
TIMEOUT = 10
RETRIES = 6                 # in a row, without a single new byte
VEXT = ('.mkv', '.mp4', '.avi', '.m2ts', '.ts', '.mov', '.webm', '.m4v', '.wmv',
        '.iso', '.mpg', '.mpeg', '.flv')
CTYPES = {'matroska': '.mkv', 'webm': '.webm', 'mp4': '.mp4', 'mp2t': '.ts',
          'quicktime': '.mov', 'msvideo': '.avi', 'mpeg': '.mpg'}
# Kodi's own "|key=value" options that are not HTTP headers
KODI_OPTS = ('verifypeer', 'seekable', 'auth', 'sslcipherlist', 'cipherlist',
             'connection-timeout', 'failonerror', 'redirect-limit', 'postdata',
             'customrequest', 'noshout', 'httpproxy', 'acceptencoding',
             'range', 'accept-encoding')


class Failed(Exception):
    """args[0] = string id shown to the user."""


class Cancelled(Exception):
    pass


class Aborted(Exception):
    """Kodi is closing."""


def _home():
    return xbmcgui.Window(10000)


# -------------------------------------------------------------- used by menus
def link(e):
    """The http(s) link that can be downloaded, or ''."""
    for s in (e.get('stream'), e.get('path')):
        s = (s or '').strip()
        if s.lower().startswith(('http://', 'https://')):
            return s
        if s and not s.startswith('plugin://'):
            return ''               # last played from a local / network file
    return ''


def progress(e):
    """'' when not downloading, else the percent as text."""
    return _home().getProperty(RUN + store.uid(e))


def cancel(e):
    if progress(e):
        _home().setProperty(CANCEL + store.uid(e), '1')


# --------------------------------------------------------------------- names
def _clean(name):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', ' ', name or '')
    name = ' '.join(name.split()).strip(' .')
    # 255 BYTES is the limit of most file systems; Arabic takes 2 per letter
    return name.encode('utf-8')[:200].decode('utf-8', 'ignore').strip(' .') or 'video'


def base_name(e):
    title = e.get('title') or ''
    try:
        s, ep = int(e.get('season', -1)), int(e.get('episode', -1))
    except (TypeError, ValueError):
        s, ep = -1, -1
    if e.get('show') and s >= 0 and ep > 0:
        name = '%s S%02dE%02d' % (e['show'], s, ep)
        if title and title != e['show']:
            name += ' - ' + title
        return _clean(name)
    low = title.lower()
    for x in VEXT:
        if low.endswith(x):
            title = title[:-len(x)]
            break
    if e.get('year') and str(e['year']) not in title:
        title = '%s (%s)' % (title, e['year'])
    return _clean(title)


def _ext(resp, url):
    names = [resp.headers.get_filename() or '', urlsplit(url).path, urlsplit(resp.geturl()).path]
    for n in names:
        x = os.path.splitext(unquote(n).rstrip('/'))[1].lower()
        if x in VEXT:
            return x
    ctype = (resp.headers.get('Content-Type') or '').lower()
    for k, x in CTYPES.items():
        if k in ctype:
            return x
    return '.mkv'


# ---------------------------------------------------------------------- http
class Source(object):
    def __init__(self, raw):
        url, _, opts = raw.partition('|')
        opts = dict(parse_qsl(opts))
        self.headers = {'User-Agent': 'Mozilla/5.0'}
        self.ctx = None
        for k, v in opts.items():
            if k.lower() == 'verifypeer' and v.lower() in ('false', '0'):
                self.ctx = ssl._create_unverified_context()     # as Kodi plays it
            if k.lower() not in KODI_OPTS:
                if k.lower() == 'user-agent':
                    k = 'User-Agent'
                self.headers[k] = v
        self.auth = ''
        p = urlsplit(url)
        if '@' in p.netloc:                     # http://user:pass@host/...
            cred, host = p.netloc.rsplit('@', 1)
            self.auth = 'Basic ' + base64.b64encode(unquote(cred).encode('utf-8')).decode('ascii')
            p = p._replace(netloc=host)
        self.url = quote(urlunsplit(p), safe="%/:=&?~#+!$,;'@()*[]")

    def open(self, pos=0):
        """-> (response, offset the body starts at, total size or 0)"""
        req = urllib.request.Request(self.url, headers=self.headers)
        if self.auth:
            req.add_unredirected_header('Authorization', self.auth)
        if pos:
            req.add_header('Range', 'bytes=%d-' % pos)
        r = urllib.request.urlopen(req, timeout=TIMEOUT, context=self.ctx)
        if r.status == 206:
            m = re.match(r'bytes\s+(\d+)-\d+/(\d+|\*)', r.headers.get('Content-Range') or '')
            if not m:
                r.close()
                raise Failed(30121)
            return r, int(m.group(1)), int(m.group(2)) if m.group(2) != '*' else 0
        try:
            total = int(r.headers.get('Content-Length') or 0)
        except ValueError:
            total = 0
        return r, 0, total


def _check_type(resp):
    ctype = (resp.headers.get('Content-Type') or '').lower()
    if 'mpegurl' in ctype or 'dash+xml' in ctype:
        raise Failed(30119)
    if ctype.startswith(('text/html', 'application/json')):
        raise Failed(30118)


def _check_head(data):
    head = data[:512].lstrip(b'\xef\xbb\xbf \r\n\t').lower()
    if head.startswith(b'#extm3u') or b'<mpd' in head:
        raise Failed(30119)
    if head.startswith((b'<!doctype html', b'<html')):
        raise Failed(30118)


# --------------------------------------------------------------------- files
class Target(object):
    """<folder>/<base>.part, then <folder>/<base><ext>.  Local folders use
    plain Python files (they can be continued), smb:// nfs:// ... use Kodi's."""

    def __init__(self, folder, base):
        real = xbmcvfs.translatePath(folder)
        self.local = '://' not in real
        self.folder = real if self.local else folder
        self.base = base
        self.part = self._join(base + '.part')
        self.info = self.part + '.json'
        self.f = None

    def _join(self, name):
        if self.local:
            return os.path.join(self.folder, name)
        return self.folder.rstrip('/') + '/' + name

    def exists(self, p):
        return os.path.exists(p) if self.local else bool(xbmcvfs.exists(p))

    def partial(self):
        """(bytes already there, full size) of an interrupted download."""
        if not self.local:
            return 0, 0
        try:
            with open(self.info, 'r', encoding='utf-8') as f:
                size = int(json.load(f)['size'])
            have = os.path.getsize(self.part)
            return (have, size) if 0 < have < size else (0, 0)
        except (OSError, ValueError, KeyError, TypeError):
            return 0, 0

    def free(self):
        try:
            return shutil.disk_usage(self.folder).free if self.local else None
        except OSError:
            return None

    def open(self, append, size):
        if self.local:
            self.f = open(self.part, 'ab' if append else 'wb')
            if size:
                with open(self.info, 'w', encoding='utf-8') as f:
                    json.dump({'size': size}, f)
        else:
            self.f = xbmcvfs.File(self.part, 'w')

    def write(self, data):
        if self.local:
            self.f.write(data)
        elif not self.f.write(bytearray(data)):
            raise OSError('write refused: %s' % self.part)

    def close(self):
        f, self.f = self.f, None
        if f:
            f.close()

    def _delete(self, p):
        try:
            if self.local:
                os.remove(p)
            else:
                xbmcvfs.delete(p)
        except OSError:
            pass

    def discard(self):
        self.close()
        self._delete(self.part)
        if self.local:
            self._delete(self.info)

    def finish(self, ext, replace=''):
        """Give the file its name.  Never overwrites a file, except the earlier
        download of this same title (replace)."""
        self.close()
        dest, n = self._join(self.base + ext), 2
        while dest != replace and self.exists(dest):
            dest = self._join('%s (%d)%s' % (self.base, n, ext))
            n += 1
        if self.local:
            os.replace(self.part, dest)
            self._delete(self.info)
        else:
            if self.exists(dest):
                xbmcvfs.delete(dest)
            if not xbmcvfs.rename(self.part, dest):
                raise OSError('rename refused: %s' % dest)
        return dest


# ------------------------------------------------------------------ transfer
def _size(n):
    return '%.2f GB' % (n / 1073741824.0) if n >= 1073741824 else '%.0f MB' % (n / 1048576.0)


def transfer(src, tgt, report, check):
    """Fetch src into tgt -> file extension.  report(done, total) is called for
    every chunk; check() raises Cancelled / Aborted."""
    have, size = tgt.partial()
    pos = have
    total = 0
    ext = ''
    tries = 0
    started = False
    while True:
        check()
        resp = None
        try:
            resp, start, now = src.open(pos)
            if not started:
                _check_type(resp)
                if have and now != size:        # another file: start over
                    have = pos = 0
                    if start:
                        resp.close()
                        resp, start, now = src.open(0)
                total = now
                ext = _ext(resp, src.url)
                free = tgt.free()
                if free is not None and total and total - pos > free:
                    raise Failed(30120)
                tgt.open(bool(have), total)
                started = True
            elif now != total:
                raise Failed(30121)             # link now serves something else
            if start > pos:
                raise Failed(30121)
            skip = pos - start                  # server ignored Range
            while True:
                check()
                data = resp.read(CHUNK)
                if not data:
                    break
                if skip:
                    n = min(skip, len(data))
                    skip -= n
                    data = data[n:]
                    if not data:
                        continue
                if pos == 0:
                    _check_head(data)
                try:
                    tgt.write(data)
                except OSError as ex:
                    store.log('download write failed: %r' % ex, xbmc.LOGWARNING)
                    raise Failed(30122)
                pos += len(data)
                tries = 0
                report(pos, total)
            if pos and (not total or pos == total):
                return ext
            if total and pos > total:
                raise Failed(30121)
            store.log('download: connection closed at %d of %d' % (pos, total))
        except urllib.error.HTTPError as ex:
            store.log('download: HTTP %s at %d' % (ex.code, pos), xbmc.LOGWARNING)
            if ex.code == 416 and not started and have:
                have = pos = 0                  # cannot continue: start over
                continue
            if ex.code < 500 and ex.code not in (408, 429):
                raise Failed(30118)
        except (Failed, Cancelled, Aborted):
            raise
        except Exception as ex:                 # timeout, reset, DNS, cut body
            store.log('download: %r at %d' % (ex, pos), xbmc.LOGWARNING)
            if isinstance(ex, OSError) and tgt.f is None and started is False and ex.filename:
                raise Failed(30122)             # .part could not be created
        finally:
            if resp is not None:
                resp.close()
        tries += 1
        if tries >= (RETRIES if started else 3) or (started and not total):
            raise Failed(30121 if started else 30118)
        for _ in range(min(2 ** tries, 15)):
            check(1)


# ----------------------------------------------------------------- front end
def _folder(addon, L):
    path = addon.getSetting('dl_path')
    if path and (xbmcvfs.exists(path if path.endswith(('/', '\\')) else path + '/')):
        return path
    path = xbmcgui.Dialog().browse(3, L(30113), 'files')
    if not path or not isinstance(path, str):
        return ''
    addon.setSetting('dl_path', path)
    return path


def start(e, label):
    addon = xbmcaddon.Addon(store.ADDON_ID)
    L = addon.getLocalizedString
    name, icon = addon.getAddonInfo('name'), addon.getAddonInfo('icon')
    dlg = xbmcgui.Dialog()
    raw = link(e)
    if not raw:
        return dlg.ok(name, L(30123))
    if progress(e):
        return dlg.notification(name, L(30124), icon, 4000)
    old = e.get('local') or ''
    if old and xbmcvfs.exists(old) and not dlg.yesno(name, L(30125)):
        return
    folder = _folder(addon, L)
    if not folder:
        return

    uid = store.uid(e)
    home = _home()
    if home.getProperty(RUN + uid):             # started twice meanwhile
        return
    home.clearProperty(CANCEL + uid)
    home.setProperty(RUN + uid, '0')
    mon = xbmc.Monitor()
    tgt = Target(folder, base_name(e))
    bar = xbmcgui.DialogProgressBG()
    bar.create(L(30114), label)
    state = {'t': time.time(), 'pos': None, 'speed': 0.0}

    def check(wait=0):
        if (mon.waitForAbort(wait) if wait else mon.abortRequested()):
            raise Aborted()
        if home.getProperty(CANCEL + uid):
            raise Cancelled()

    def report(pos, total):
        now = time.time()
        if state['pos'] is None:
            state['pos'], state['t'] = pos, now
            return
        dt = now - state['t']
        if dt < 1:
            return
        cur = (pos - state['pos']) / dt
        state['speed'] = cur if not state['speed'] else 0.7 * state['speed'] + 0.3 * cur
        state['pos'], state['t'] = pos, now
        pct = int(100 * pos / total) if total else 0
        parts = ['%s / %s' % (_size(pos), _size(total)) if total else _size(pos),
                 '%.1f MB/s' % (state['speed'] / 1048576.0)]
        if total and state['speed'] > 0:
            left = int((total - pos) / state['speed'])
            parts.append('%d:%02d:%02d' % (left // 3600, left % 3600 // 60, left % 60))
        home.setProperty(RUN + uid, str(pct))
        bar.update(pct, '%s %d%%' % (L(30114), pct) if total else L(30114),
                   '%s[CR]%s' % (label, '  ·  '.join(parts)))

    error = 0
    dest = ''
    store.log('download start: "%s" -> %s' % (label, tgt.part))
    try:
        ext = transfer(Source(raw), tgt, report, check)
        dest = tgt.finish(ext, old)
        store.set_local(uid, dest)
        store.log('download done: %s' % dest)
    except Cancelled:
        tgt.discard()
        store.log('download cancelled: "%s"' % label)
        dlg.notification(name, L(30116), icon, 4000)
    except Aborted:
        store.log('download interrupted by Kodi exit: "%s"' % label)
    except Failed as ex:
        error = ex.args[0]
        tgt.close()
        if not tgt.partial()[0]:                # nothing that can be continued
            tgt.discard()
    except Exception as ex:
        store.log('download failed: %r' % ex, xbmc.LOGWARNING)
        error = 30122
    finally:
        try:
            tgt.close()
        except Exception:
            pass
        bar.close()
        home.clearProperty(RUN + uid)
        home.clearProperty(CANCEL + uid)
    if dest:
        dlg.notification(L(30115), label, icon, 6000)
    elif error:
        store.log('download failed (%d): "%s"' % (error, label), xbmc.LOGWARNING)
        if xbmc.getCondVisibility('Player.HasVideo'):       # no dialog over a film
            dlg.notification(L(30117), label, icon, 6000)
        else:
            dlg.ok(L(30117), '%s[CR]%s' % (label, L(error)))
