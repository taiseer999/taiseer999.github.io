# -*- coding: utf-8 -*-
"""Phone-assisted LAN text entry dialog for TV-remote setups."""
import hmac
import html
import ipaddress
import secrets
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import xbmc

from acctmgr.modules import log_utils
from acctmgr.modules.auth.base_auth import BaseDeviceAuth

MAX_ATTEMPTS = 8
MAX_BODY = 4096
EXPIRES_IN = 300


def local_ip():
    """Return Kodi's LAN IPv4 address, or None if unavailable."""
    try:
        raw = (xbmc.getIPAddress() or '').strip()
        addr = ipaddress.ip_address(raw)
    except Exception:
        return None
    if addr.version != 4 or addr.is_loopback or addr.is_unspecified or addr.is_link_local:
        return None
    return str(addr)


_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>%(title)s</title>
<style>
 body{font-family:system-ui,sans-serif;background:#16181d;color:#f2f2f2;margin:0;padding:24px;max-width:480px}
 h1{font-size:1.25rem;margin:0 0 16px} label{display:block;margin:16px 0 6px;color:#b9bfca;font-size:.9rem}
 input{width:100%%;box-sizing:border-box;padding:14px;font-size:1.05rem;border-radius:8px;border:1px solid #3a4150;
  background:#1f232b;color:#fff} button{margin-top:22px;width:100%%;padding:14px;font-size:1.05rem;border:0;
  border-radius:8px;background:#4fc3f7;color:#000;font-weight:600}
 .msg{padding:12px;border-radius:8px;margin-bottom:8px} .err{background:#4a2326;color:#ffb4b4}
 .ok{background:#1f3d2a;color:#b7f0c8} a{color:#4fc3f7} .hint{margin-top:18px;font-size:.85rem;color:#8d95a3}
</style></head><body>
<h1>%(title)s</h1>
%(body)s
</body></html>"""


def _render(title, body):
    return (_PAGE % {'title': html.escape(title), 'body': body}).encode('utf-8')


class _Handler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = 'AMLite'
    sys_version = ''

    def log_message(self, fmt, *args):
        pass

    def _send(self, status, payload):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(payload)

    def _route_ok(self):
        return self.path.split('?', 1)[0] == self.server.secret_path

    def do_GET(self):
        if not self._route_ok():
            return self._send(404, _render('Not found', '<div class="msg err">Not found</div>'))
        self._send(200, self.server.form_page())

    def do_POST(self):
        if not self._route_ok():
            return self._send(404, _render('Not found', '<div class="msg err">Not found</div>'))
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            return self._send(400, self.server.form_page('Invalid request.'))
        form = parse_qs(self.rfile.read(length).decode('utf-8', 'replace'), keep_blank_values=True)
        pin = (form.get('pin') or [''])[0].strip()
        if hasattr(self.server, 'submit_many'):
            status, payload = self.server.submit_many(pin, form)
            return self._send(status, payload)
        value = (form.get('value') or [''])[0].strip()
        status, payload = self.server.submit(pin, value)
        self._send(status, payload)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, secret_path, pin, validator, title, field_label, help_url):
        ThreadingHTTPServer.__init__(self, address, _Handler)
        self.secret_path = secret_path
        self.pin = pin
        self.validator = validator
        self.title = title
        self.field_label = field_label
        self.help_url = help_url
        self.result = None
        self.locked = False
        self.attempts = 0
        self._lock = threading.Lock()

    def server_bind(self):
        # without HTTPServer's reverse DNS lookup, which can take many seconds
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def form_page(self, error=None):
        e = html.escape
        parts = []
        if error:
            parts.append('<div class="msg err">%s</div>' % e(error))
        parts.append(
            '<form method="post" autocomplete="off">'
            '<label>Code shown on your TV</label>'
            '<input name="pin" inputmode="numeric" pattern="[0-9]*" maxlength="8" required autofocus>'
            '<label>%s</label>'
            '<input name="value" autocapitalize="off" autocorrect="off" spellcheck="false" required>'
            '<button type="submit">Send to Kodi</button></form>' % e(self.field_label))
        if self.help_url:
            parts.append('<p class="hint">Need it? <a href="%s" target="_blank" rel="noopener noreferrer">%s</a></p>'
                         % (e(self.help_url, quote=True), e(self.help_url)))
        return _render(self.title, ''.join(parts))

    def _fail(self, message):
        self.attempts += 1
        if self.attempts >= MAX_ATTEMPTS:
            self.locked = True
            return 429, _render(self.title, '<div class="msg err">Too many attempts. '
                                            'Please restart the setup on your TV.</div>')
        return 200, self.form_page(message)

    def submit(self, pin, value):
        with self._lock:
            if self.result is not None:
                return 200, _render(self.title, '<div class="msg ok">Already received. You can close this page.</div>')
            if self.locked:
                return 429, _render(self.title, '<div class="msg err">Locked. Restart the setup on your TV.</div>')
            if not hmac.compare_digest(pin.encode('utf-8'), self.pin.encode('utf-8')):
                return self._fail('Wrong code. Check the number shown on your TV.')
            if not value:
                return 200, self.form_page('Please enter a value.')

        try:
            ok, message, extra = self.validator(value)
        except Exception as e:
            log_utils.error('Remote entry validator crashed: %s' % e)
            ok, message, extra = False, 'Could not verify that value. Try again.', None

        with self._lock:
            if self.result is not None:
                return 200, _render(self.title, '<div class="msg ok">Already received.</div>')
            if ok:
                self.result = dict(extra or {}, value=value)
                return 200, _render(self.title, '<div class="msg ok">Saved! Look at your TV - '
                                                'you can close this page.</div>')
            return self._fail(message or 'That value was rejected.')


class RemoteKeyEntry(BaseDeviceAuth):
    """Temporary local HTTP server for phone-based text entry."""
    msg_success = ''
    msg_start_failed = 'Unable to start phone entry'
    msg_expired = 'Phone entry timed out'

    def __init__(self, provider_name, validator, icon=None, field_label=None, help_url=None):
        self.provider_name = provider_name
        self.icon = icon
        self._validator = validator
        self._field_label = field_label or provider_name
        self._help_url = help_url
        self._server = None
        self._thread = None

    @staticmethod
    def available():
        """Return True if Kodi has a usable LAN IPv4 address."""
        return local_ip() is not None

    def run(self):
        return self.token_data if self.authenticate() else None

    def _make_server(self, ip, secret_path, pin):
        return _Server((ip, 0), secret_path, pin, self._validator,
                       'Send %s to Kodi' % self._field_label, self._field_label, self._help_url)

    def get_device_code(self):
        ip = local_ip()
        if not ip:
            log_utils.error('RemoteKeyEntry: no usable LAN IPv4 address')
            return None
        pin = '%04d' % secrets.randbelow(10000)
        secret_path = '/' + secrets.token_urlsafe(9)
        try:
            server = self._make_server(ip, secret_path, pin)
        except OSError as e:
            log_utils.error('RemoteKeyEntry: could not bind a local port: %s' % e)
            return None

        self._server = server
        self._thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.25})
        self._thread.daemon = True
        self._thread.start()

        url = 'http://%s:%d%s' % (ip, server.server_address[1], secret_path)
        return {
            'device_code': secret_path,
            'user_code': pin,
            'verification_url': url,
            'expires_in': EXPIRES_IN,
            'interval': 1,
            'qr_data': url,
        }

    def poll_token(self, device_data):
        server = self._server
        if server is None:
            return
        if server.result is not None:
            self.token_data = server.result
        elif server.locked:
            self.abort_auth('Too many failed attempts')

    def save_account(self):
        return bool(self.token_data)

    def authenticate(self):
        try:
            return BaseDeviceAuth.authenticate(self)
        finally:
            self._stop_server()

    def _stop_server(self):
        server, thread = self._server, self._thread
        self._server = self._thread = None
        if server is None:
            return
        try:
            if thread is not None and thread.is_alive():
                server.shutdown()
            server.server_close()
        except Exception as e:
            log_utils.error('RemoteKeyEntry: server shutdown failed: %s' % e)

    def _notify(self, message):
        if message:
            BaseDeviceAuth._notify(self, message)


# ---------------------------------------------------------------- several keys on one page (4.6.0)
MANY_EXPIRES_IN = 900
_MANY_CSS = """*{box-sizing:border-box}body{font-family:system-ui,sans-serif;background:#0e1013;color:#eef0f3;margin:0 auto;
padding:20px 16px 48px;max-width:560px;line-height:1.5}h1{font-size:1.35rem;margin:4px 0}p{color:#a9b0ba;margin:0 0 14px}
section{background:#191c21;border-radius:14px;padding:14px 16px 16px;margin:12px 0}label{font-weight:600}
small{color:#a9b0ba;display:block;margin:2px 0 10px}input{width:100%;padding:13px;font-size:1rem;color:#fff;
background:#0e1013;border:1px solid #474e59;border-radius:10px;direction:ltr;text-align:left}a{color:#8fd8fb;display:inline-block;
padding:10px 0 0}button{width:100%;padding:15px;border:0;border-radius:12px;background:#4fc3f7;color:#08222e;font-size:1.05rem;
font-weight:600;margin-top:8px}.m{border-radius:10px;padding:9px 12px;margin:8px 0}.ok{background:#143524;color:#a5ebc4}
.err{background:#43201f;color:#ffc2bd}.wait{background:#3a3016;color:#f6dc9a}"""


def _t(sid):
    import xbmcaddon
    return xbmcaddon.Addon('plugin.program.ABUKARIMwizard').getLocalizedString(sid)


class _ManyServer(_Server):
    def __init__(self, address, secret_path, pin, title, fields, save):
        _Server.__init__(self, address, secret_path, pin, None, title, '', '')
        self.fields, self.save, self.saved = fields, save, []

    def _page(self, body):
        arabic = (xbmc.getLanguage(xbmc.ISO_639_1) or '') == 'ar'
        return ('<!doctype html><html lang="%s" dir="%s"><head><meta charset="utf-8"><meta name="viewport" '
                'content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><title>%s</title>'
                '<style>%s</style></head><body><h1>%s</h1>%s</body></html>'
                % ('ar' if arabic else 'en', 'rtl' if arabic else 'ltr', html.escape(self.title), _MANY_CSS,
                   html.escape(self.title), body)).encode('utf-8')

    def form_page(self, error=None, done=None, pin='', typed=None):
        """pin: only after it was right once, so it need not be typed again."""
        e, done = html.escape, done or {}
        out = ['<div class="m err" role="alert">%s</div>' % e(error) if error else '',
               '<p>%s</p><form method="post" autocomplete="off">' % e(_t(30485))]
        if pin:
            out.append('<input type="hidden" name="pin" value="%s">' % e(pin))
        else:
            out.append('<section><label for="pin">%s</label><small>%s</small><input id="pin" name="pin" inputmode="numeric" '
                       'pattern="[0-9]*" maxlength="8" required></section>' % (e(_t(30486)), e(_t(30487))))
        for kid, name, why, link, now in self.fields():
            out.append('<section><label for="%s">%s</label><small>%s</small>' % (kid, e(name), e(why)))
            if kid in done:
                state, text = done[kid]
                out.append('<div class="m %s" role="status">%s</div>'
                           % ('ok' if state else 'wait' if state is None else 'err', e(text)))
            out.append('<input id="%s" name="%s" value="%s" maxlength="512" placeholder="%s" autocapitalize="off" autocorrect="off" '
                       'spellcheck="false" autocomplete="off"><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></section>'
                       % (kid, kid, e((typed or {}).get(kid, '')), e('%s %s' % (_t(30488), now) if now else _t(30489)), e(link, quote=True), e(_t(30490))))
        out.append('<button type="submit">%s</button></form>' % e(_t(30491)))
        return self._page(''.join(out))

    def submit_many(self, pin, form):
        with self._lock:                                # one at a time
            if self.locked:
                return 429, self._page('<div class="m err">%s</div>' % html.escape(_t(30492)))
            known = [f[0] for f in self.fields()]
            values = {k: form[k][0].strip() for k in known if (form.get(k) or [''])[0].strip()}
            if not hmac.compare_digest(pin.encode('utf-8'), self.pin.encode('utf-8')):
                self.attempts += 1
                self.locked = self.attempts >= MAX_ATTEMPTS
                return 200, self.form_page(_t(30493), typed=values)     # what was pasted is not lost
            if not values:
                return 200, self.form_page(_t(30494), pin=pin)
            done = self.save(values)
            self.saved += [k for k, (state, _x) in done.items() if state is not False and k not in self.saved]
            if any(state is False for state, _x in done.values()):
                return 200, self.form_page(done=done, pin=pin)      # the refused ones can be corrected
            self.result = {'value': ','.join(self.saved)}
            rows = ''.join('<div class="m %s">%s: %s</div>' % ('ok' if state else 'wait', html.escape(name), html.escape(done[k][1]))
                           for k, name, _w, _l, _n in self.fields() if k in done for state in (done[k][0],))
            return 200, self._page(rows + '<p>%s</p>' % html.escape(_t(30495)))


class MultiKeyEntry(RemoteKeyEntry):
    """fields() -> [(id, name, why, link, dots)]; save({id: key}) -> {id: (True | None | False, text)}"""

    def __init__(self, title, fields, save, icon=None):
        RemoteKeyEntry.__init__(self, title, None, icon=icon)
        self._fields, self._save, self.saved = fields, save, []

    def _make_server(self, ip, secret_path, pin):
        server = _ManyServer((ip, 0), secret_path, pin, self.provider_name, self._fields, self._save)
        self.saved = server.saved                       # kept when the window is closed half-way
        return server

    def get_device_code(self):
        data = RemoteKeyEntry.get_device_code(self)
        if data:
            data['expires_in'] = MANY_EXPIRES_IN
        return data
