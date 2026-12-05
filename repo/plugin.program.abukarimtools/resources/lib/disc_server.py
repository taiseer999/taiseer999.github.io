# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
disc_server.py - ABUKARIM TOOLS (4.12.90)

The disc server of disc_stream.py (bluray://http://127.0.0.1:<port>/abkdisc/
<key>/...), standard library only, so it runs as its OWN Python process
(python3 -I disc_server.py --serve), like the NZB server since 4.11.6.

Why its own process (kodi.log 2026-11-30 18:55:28 -> 18:56:29): inside Kodi
every add-on shares one Python lock, and Kodi's Stat / File calls keep it while
they wait - after a stop Kodi Stat'ed .../menu and .../BDMV/index.bdmv on this
server, the server (in the AB Tools service) could not answer, each Stat ran
into curl's 10 s timeout three times, and Kodi stood still for a minute. Java
menus read hundreds of small files here; in-process each one also waited for
the other add-ons' Python.

Also: the small files of a debrid disc (JARs, .bdmv, playlists, fonts,
pictures) are fetched and kept HERE. In 4.12.89 they were fetched by the
script that opened the disc - another Python interpreter than the server's -
so the server never had them (the menu still took 40 s).

disc_stream.py talks to it only over HTTP:
  POST /abkctl/prefetch  {"key": ..., "tokens": {"AD": ..., "TB": ..., "PM": ...}}
  GET  /abkctl/ping
In-Kodi fallback (no python3 on the system): disc_stream imports this file
and runs make_server() in a thread.
"""
import html
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request

PATH_MARK = 'abkdisc'
CTL_MARK = 'abkctl'
HOST = '127.0.0.1'

SMALL_MAX = 24 << 20                          # one file
SMALL_TOTAL = 160 << 20                       # all discs together
SMALL_STREAM = ('.m2ts', '.ssif', '.mts')
LINK_KEEP = 3 * 3600

AD_API = 'https://api.alldebrid.com'
TB_API = 'https://api.torbox.app/v1/api'
AGENT = 'abtools'


def _stdout_log(msg, level=1):
    try:
        sys.stdout.write('LOG %d [AbukarimTools Disc] %s\n' % (level, msg))
        sys.stdout.flush()
    except Exception:
        pass


class State(object):
    """Registry (disc_streams.json), tokens, links, small files."""

    def __init__(self, data_file, log):
        self.data_file = data_file
        self.log = log
        self.reg = {'mtime': -1, 'data': {}}
        self.lock = threading.Lock()
        self.tokens = {}
        self.links = {}
        self.small = {}                       # (key, rel) -> bytes, oldest first
        self.busy = {}                        # (key, rel) -> Event
        self.slock = threading.Lock()

    # registry
    def disc(self, key):
        try:
            mtime = os.path.getmtime(self.data_file)
        except OSError:
            return None
        with self.lock:
            if mtime != self.reg['mtime']:
                try:
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    self.reg['data'] = data if isinstance(data, dict) else {}
                except Exception:
                    self.reg['data'] = {}
                self.reg['mtime'] = mtime
            return self.reg['data'].get(key)

    # debrid links
    def resolve(self, code, ref):
        with self.lock:
            hit = self.links.get((code, ref))
            if hit and time.time() - hit[1] < LINK_KEEP:
                return hit[0]
        tok = self.tokens.get(code) or ''
        if not tok:
            raise IOError('no %s token' % code)
        if code == 'AD':
            q = urllib.parse.urlencode({'agent': AGENT, 'link': ref})
            res = _call('%s/v4/link/unlock?%s' % (AD_API, q), tok)
            link = (res.get('data') or {}).get('link')
        elif code == 'TB':
            tid, fid = ref.split(':', 1)
            q = urllib.parse.urlencode({'token': tok, 'torrent_id': tid, 'file_id': fid, 'redirect': 'false'})
            link = _call('%s/torrents/requestdl?%s' % (TB_API, q), tok).get('data')
        else:
            link = ref                         # Premiumize: the ref is the link
        if not link:
            raise IOError('%s: no link' % code)
        with self.lock:
            self.links[(code, ref)] = (link, time.time())
        return link

    def url_of(self, disc, entry):
        url = entry.get('url') or ''
        if not url:
            url = self.resolve(disc.get('svc'), entry.get('ref'))
        return url

    # small files
    @staticmethod
    def small_ok(rel, entry):
        size = int(entry.get('size') or 0)
        return 0 < size <= SMALL_MAX and not rel.lower().endswith(SMALL_STREAM)

    def small_bytes(self, key, disc, rel, entry, wait=45):
        ck = (key, rel)
        with self.slock:
            data = self.small.get(ck)
            if data is not None:
                return data
            ev = self.busy.get(ck)
            mine = ev is None
            if mine:
                ev = self.busy[ck] = threading.Event()
        if not mine:
            ev.wait(wait)
            return self.small.get(ck)
        try:
            req = urllib.request.Request(self.url_of(disc, entry), headers={'User-Agent': 'Kodi'})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read(SMALL_MAX + 1)
            if len(data) > SMALL_MAX:
                return None
            with self.slock:
                total = sum(len(v) for v in self.small.values())
                while self.small and total + len(data) > SMALL_TOTAL:
                    total -= len(self.small.pop(next(iter(self.small))))
                self.small[ck] = data
            return data
        except Exception as e:
            self.log('small file %s: %s' % (rel, e), 2)
            return None
        finally:
            with self.slock:
                self.busy.pop(ck, None)
            ev.set()

    def prefetch(self, key, workers=4):
        disc = self.disc(key)
        if not disc or disc.get('kind') != 'debrid':
            return
        files = disc.get('files') or {}
        todo = sorted((r for r, e in files.items() if not e.get('dir') and self.small_ok(r, e)),
                      key=lambda r: (0 if r.lower().endswith(('.bdmv', '.mpls', '.clpi', '.bdjo')) else 1,
                                     int(files[r].get('size') or 0)))
        if not todo:
            return
        count, started, lock = len(todo), time.time(), threading.Lock()

        def work():
            while True:
                with lock:
                    if not todo:
                        return
                    rel = todo.pop(0)
                self.small_bytes(key, disc, rel, files[rel])

        threads = [threading.Thread(target=work, name='abk-disc-prefetch', daemon=True) for _ in range(workers)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(180)
        with self.slock:
            have = [v for (k, _r), v in self.small.items() if k == key]
        self.log('debrid disc %s: %d of %d small files ready in the disc server (%.1f MB) in %.1fs'
                 % (key, len(have), count, sum(len(v) for v in have) / 1048576.0, time.time() - started))


def _call(url, tok, timeout=30):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer %s' % tok, 'User-Agent': 'AB Tools'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def _split_link(link):
    url, _sep, extra = str(link or '').partition('|')
    headers = {'User-Agent': 'Kodi'}
    for pair in extra.split('&') if extra else []:
        name, _eq, value = pair.partition('=')
        if name:
            headers[urllib.parse.unquote(name)] = urllib.parse.unquote(value)
    return url, headers


def _open_range(link, start, length, timeout=60):
    url, headers = _split_link(link)
    headers['Range'] = 'bytes=%d-%d' % (start, start + length - 1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)


def _handler(state):
    from http.server import BaseHTTPRequestHandler
    log = state.log

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self._serve(True)

        def do_GET(self):
            self._serve(False)

        def do_POST(self):
            parts = urllib.parse.urlsplit(self.path).path.strip('/').split('/')
            try:
                n = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(n).decode('utf-8') or '{}') if n else {}
            except Exception:
                body = {}
            if parts[:2] == [CTL_MARK, 'prefetch'] and body.get('key'):
                state.tokens.update({k: v for k, v in (body.get('tokens') or {}).items() if v})
                threading.Thread(target=state.prefetch, args=(str(body['key']),),
                                 name='abk-disc-prefetch-run', daemon=True).start()
                return self._plain(200, b'ok', 'text/plain')
            return self._plain(404)

        def _plain(self, code, body=b'', ctype='text/html; charset=utf-8', head=False):
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            if body and not head:
                self.wfile.write(body)

        def _serve(self, head):
            parts = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/').split('/', 2)
            if parts[:2] == [CTL_MARK, 'ping']:
                return self._plain(200, b'pong', 'text/plain', head)
            if len(parts) < 2 or parts[0] != PATH_MARK:
                return self._plain(404, head=head)
            disc = state.disc(parts[1])
            if not disc:
                return self._plain(404, head=head)
            files = disc.get('files') or {}
            name = parts[2] if len(parts) > 2 else ''
            entry = files.get(name)
            if entry is None:                               # Kodi may change the case
                low = name.lower()
                for k, v in files.items():
                    if k.lower() == low:
                        name, entry = k, v
                        break
            if entry is not None and not entry.get('dir'):
                if disc.get('kind') == 'debrid':
                    if state.small_ok(name, entry):
                        data = state.small_bytes(parts[1], disc, name, entry)
                        if data is not None:
                            return self._file(disc, {'size': len(data), 'raw': data}, head)
                    return self._redirect(disc, entry, head)
                return self._file(disc, entry, head)
            prefix = name if not name or name.endswith('/') else name + '/'
            kids = set()
            for k in files:
                if k.startswith(prefix) and k != prefix:
                    rest = k[len(prefix):]
                    kids.add(rest.split('/', 1)[0] + ('/' if '/' in rest else ''))
            if not kids:
                return self._plain(404, head=head)
            page = ('<html><head><title>Index of /%s</title></head><body><pre>\n' % html.escape(prefix)
                    + ''.join('<a href="%s">%s</a>\n' % (urllib.parse.quote(k), html.escape(k))
                              for k in sorted(kids))
                    + '</pre></body></html>\n').encode('utf-8')
            return self._plain(200, page, head=head)

        def _redirect(self, disc, entry, head):
            try:
                url = state.url_of(disc, entry)
            except Exception as e:
                log('debrid link: %s' % e, 2)
                return self._plain(502, head=head)
            self.send_response(302)
            self.send_header('Location', url)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def _file(self, disc, entry, head):
            size = int(entry.get('size') or 0)
            first, last, partial = 0, size - 1, False
            want = str(self.headers.get('Range') or '').strip()
            if want.startswith('bytes=') and ',' not in want:
                lo, _d, hi = want[6:].partition('-')
                try:
                    if lo.strip():
                        first = int(lo)
                        last = min(int(hi), size - 1) if hi.strip() else size - 1
                    elif hi.strip():
                        first, last = max(0, size - int(hi)), size - 1
                    partial = True
                except ValueError:
                    first, last, partial = 0, size - 1, False
            if size and first > last:
                self.send_response(416)
                self.send_header('Content-Range', 'bytes */%d' % size)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            self.send_response(206 if partial else 200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(max(0, last - first + 1)))
            if partial:
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, size))
            self.end_headers()
            if head or size <= 0:
                return
            try:
                if entry.get('raw') is not None:
                    self.wfile.write(entry['raw'][first:last + 1])
                    return
                if entry.get('data') is not None:
                    self.wfile.write(bytes.fromhex(entry['data'])[first:last + 1])
                    return
                pos = 0                                       # file offset of this extent
                for offset, length in entry.get('x') or []:
                    lo, hi = max(first, pos), min(last, pos + length - 1)
                    if lo <= hi:
                        if offset < 0:
                            self.wfile.write(b'\0' * (hi - lo + 1))
                        else:
                            with _open_range(disc['link'], offset + lo - pos, hi - lo + 1) as r:
                                while True:
                                    block = r.read(256 * 1024)
                                    if not block:
                                        break
                                    self.wfile.write(block)
                    pos += length
                    if pos > last:
                        break
            except (BrokenPipeError, ConnectionError):
                pass                                          # Kodi seeked / stopped
            except Exception as e:
                log('read failed: %s' % e, 2)
                self.close_connection = True

    return Handler


def make_server(data_file, log=_stdout_log, port=0):
    from http.server import ThreadingHTTPServer

    class _Server(ThreadingHTTPServer):
        daemon_threads = True

        # the player closes connections it no longer wants (a seek, a stop):
        # no traceback for that
        def handle_error(self, request, client_address):
            e = sys.exc_info()[1]
            if isinstance(e, (ConnectionError, TimeoutError)):
                return
            log('request failed: %r' % (e,), 2)

    return _Server((HOST, port), _handler(State(data_file, log)))


def _serve_main():
    """python3 -I disc_server.py --serve <disc_streams.json>: prints PORT n,
    ends with Kodi (its parent)."""
    import signal
    parent = os.getppid()
    srv = make_server(sys.argv[sys.argv.index('--serve') + 1])
    threading.Thread(target=srv.serve_forever, name='abk-disc-server', daemon=True).start()
    print('PORT %d' % srv.server_address[1], flush=True)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *a: stop.set())
    while not stop.wait(3):
        if os.getppid() != parent:
            break
    try:
        srv.shutdown()
    except Exception:
        pass


if __name__ == '__main__' and '--serve' in sys.argv:
    _serve_main()
