"""Adding a playlist or a login from a phone on the same network: a QR code opens a small page that this window serves
for as long as it is on the screen. The address has a random part, and the page takes one answer."""
import html
import http.server
import os
import secrets
import struct
import threading
import urllib.parse
import zlib

import xbmc
import xbmcgui

from resources.lib import common as c, layout
from resources.lib.qrcodegen import QrCode
from resources.lib.screens import BACK

PAGE = """<!doctype html><html lang="%(lang)s" dir="%(dir)s"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AB Live</title><style>
body{margin:0;background:#0b1220;color:#fff;font:17px system-ui,sans-serif}main{max-width:460px;margin:auto;padding:24px 18px}
h1{font-size:24px;margin:0 0 18px}label{display:block;margin:14px 0 6px;color:#aeb4c0}
input{width:100%%;box-sizing:border-box;font:inherit;padding:13px;border-radius:12px;border:1px solid #2c3648;background:#1a2030;color:#fff}
.ltr{direction:ltr;text-align:left}fieldset{border:0;padding:0;margin:0 0 20px}legend{font-weight:700;padding:0}
button{width:100%%;font:inherit;font-weight:700;padding:14px;border:0;border-radius:24px;background:#fff;color:#111}p{color:#aeb4c0}</style>
<main><h1>AB Live</h1>%(body)s</main></html>"""


def png(text, path, dot=12):
    code = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n = code.get_size() + 8                     # the quiet edge is part of the code
    rows = b''.join((b'\0' + b''.join((b'\0' if code.get_module(x - 4, y - 4) else b'\xff') * dot for x in range(n))) * dot for y in range(n))
    part = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>2I5B', n * dot, n * dot, 8, 0, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b''))


def form(note=''):
    field = lambda name, label, kind='text', ltr=' class="ltr"': '<label for="%s">%s</label><input id="%s" name="%s" type="%s"%s autocapitalize="off" autocomplete="off" spellcheck="false">' % (
        name, html.escape(label), name, name, kind, ltr)
    return ('<p>%s</p>' % html.escape(note) if note else '') + '<form method="post"><fieldset><legend>%s</legend>%s%s</fieldset><fieldset><legend>%s</legend>%s%s%s</fieldset><fieldset>%s</fieldset><button>%s</button></form>' % (
        html.escape(c.T(30171)), field('link', c.T(30177), 'url'), field('epg', c.T(30181), 'url'),
        html.escape(c.T(30170)), field('server', c.T(30174)), field('user', c.T(30175)), field('pass', c.T(30176), 'password'),
        field('name', c.T(30178), ltr=''), html.escape(c.T(30491)))


def read(data):
    """What came from the page: {link, epg, server, user, pass, name}, or None when it is not enough."""
    got = {k: v[0].strip() for k, v in urllib.parse.parse_qs(data, max_num_fields=12).items()}
    for k in ('link', 'epg'):
        text = got.get(k, '')
        if text and '://' not in text:          # typed without http://
            text = 'http://' + text
        got[k] = c.link(text)
    for k in ('server', 'user', 'pass'):        # one word each: a phone may paste more than was meant
        got[k] = (got.get(k, '').split() or [''])[0]
    got['name'] = got.get('name', '').split('\n')[0][:60]
    return got if got['link'] or got.get('server') and got.get('user') and got.get('pass') else None


class Page(http.server.BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *a):
        pass

    def say(self, body, code=200):
        raw = (PAGE % {'lang': 'ar' if c.arabic() else 'en', 'dir': 'rtl' if c.arabic() else 'ltr', 'body': body}).encode()
        self.send_response(code)
        for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(raw))), ('Cache-Control', 'no-store'), ('Connection', 'close')):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def mine(self):
        if secrets.compare_digest(self.path.split('?')[0].encode(), ('/' + self.server.word).encode()):
            return True
        self.send_error(404)
        return False

    def do_GET(self):
        if self.mine():
            self.say(form())

    def do_POST(self):
        if not self.mine():
            return
        size = self.headers.get('Content-Length', '')
        if not size.isdigit() or int(size) > 20000:
            return self.send_error(413)
        got = read(self.rfile.read(int(size)).decode('utf-8', 'replace'))
        if not got:
            return self.say(form(c.T(30493)))
        self.say('<p>%s</p>' % html.escape(c.T(30492)))
        self.server.got(got)


class Window(xbmcgui.WindowXMLDialog):
    def onInit(self):
        self.setProperty('qr', self.picture)
        self.setProperty('link', self.link)

    def onAction(self, action):
        if action.getId() in BACK:
            self.close()


def ask():
    """Shows the code and waits. What was typed on the phone, or None."""
    ip = xbmc.getIPAddress()
    if not ip or ip.startswith('127.'):
        c.notify(c.T(30476), xbmcgui.NOTIFICATION_WARNING)
        return None
    server = http.server.ThreadingHTTPServer((ip, 0), Page)
    server.daemon_threads = True
    server.word = ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(8))
    link = 'http://%s:%d/%s' % (ip, server.server_address[1], server.word)
    picture = c.profile('phone-%s.png' % server.word)       # a new name each time: Kodi keeps pictures by name
    answer = []
    server.got = lambda data: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        png(link, picture)
        w = Window('ablive-phone.xml', layout.ready(), 'Default', '1080i')
        w.picture, w.link = picture, link

        def got(data):
            if not answer:
                answer.append(data)
                w.close()
        server.got = got
        w.doModal()
    finally:
        server.shutdown()
        server.server_close()
        try:
            os.remove(picture)
        except OSError:
            pass
    return answer[0] if answer else None
