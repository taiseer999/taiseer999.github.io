# -*- coding: utf-8 -*-
"""Problem report page.

Starts a small web server on the LAN and shows its address in Kodi.  Opened from a
phone browser it offers: copy the full report, send it by WhatsApp / Telegram / email,
or download it as a text file.  The report holds only the add-on's own log, settings
and basic system facts (no keys, no links).
"""
import json
import os
import platform
import random
import re
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import xbmc
import xbmcgui

from . import common as C
from . import autotune
from . import ffmpegtools as F
from . import qr

PORTS = list(range(8791, 8801))
TOKEN_ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789'     # no look-alike characters (l 1 i o 0)
TOKEN_CHARS = 'abcdefghjkmnpqrstuvwxyz23456789'     # no l/1/i/o/0: easy to read from a TV
COMPACT_LIMIT = 1500           # chars of the message sent through WhatsApp/Telegram/email links


def _read(path, default=''):
    try:
        with open(path, 'r', errors='ignore') as f:
            return f.read().strip('\x00\n ')
    except OSError:
        return default


def _tail(path, lines, width=400):
    try:
        with open(path, 'r', errors='ignore') as f:
            rows = f.read().splitlines()[-lines:]
    except OSError:
        return []
    return [r[:width] for r in rows]


def _meminfo():
    info = {}
    for row in _read('/proc/meminfo').splitlines():
        m = re.match(r'(\w+):\s+(\d+)', row)
        if m:
            info[m.group(1)] = int(m.group(2)) // 1024
    return 'MemAvailable %s MB / %s MB' % (info.get('MemAvailable', '?'), info.get('MemTotal', '?'))


def _temp():
    out = []
    for i in range(3):
        v = _read('/sys/class/thermal/thermal_zone%d/temp' % i)
        if v.isdigit():
            out.append('%.0fC' % (int(v) / 1000.0))
    return ' '.join(out) or '?'


def _cpu_freq():
    out = []
    for i in range(8):
        v = _read('/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq' % i)
        if v.isdigit():
            out.append('%d' % (int(v) // 1000))
    return '/'.join(out) + ' MHz' if out else '?'


def _video_line():
    if not xbmc.getCondVisibility('Player.HasVideo'):
        return 'not playing'
    parts = [xbmc.getInfoLabel('VideoPlayer.VideoResolution'), xbmc.getInfoLabel('VideoPlayer.VideoCodec'),
             'hdr=' + (xbmc.getInfoLabel('VideoPlayer.HdrType') or 'sdr'),
             'fps=' + xbmc.getInfoLabel('VideoPlayer.VideoFps')]
    return 'playing ' + ' '.join(p for p in parts if p)


def system_lines():
    os_name = ''
    m = re.search(r'PRETTY_NAME="?([^"\n]+)', _read('/etc/os-release'))
    if m:
        os_name = m.group(1)
    try:
        load = '%.2f %.2f %.2f' % os.getloadavg()
    except OSError:
        load = '?'
    return [
        'Add-on: %s %s' % (C.ADDON_ID, C.addon().getAddonInfo('version')),
        'Time: %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
        'Kodi: %s' % xbmc.getInfoLabel('System.BuildVersion'),
        'OS: %s  kernel %s' % (os_name, platform.release()),
        'Device: %s' % _read('/proc/device-tree/model', '?'),
        'Display: %s | mode %s' % (xbmc.getInfoLabel('System.ScreenMode'),
                                   _read('/sys/class/display/mode', '?')),
        'Video: %s' % _video_line(),
        'CPU: load %s | freq %s | temp %s' % (load, _cpu_freq(), _temp()),
        'Memory: %s' % _meminfo(),
        'ffmpeg: %s' % (F.find_ffmpeg() or 'NOT FOUND'),
    ]


def settings_line():
    keys = ('resolution', 'fps', 'follow_video', 'workers', 'quality', 'encoder', 'preset',
            'priority', 'cfr', 'remux')
    return 'Settings: ' + ' '.join('%s=%s' % (k, C.get_str(k, '?')) for k in keys)


def last_recording_lines():
    path = os.path.join(C.PROFILE, 'last_recording.json')
    try:
        with open(path) as f:
            info = json.load(f)
    except (OSError, ValueError):
        return ['Last recording: none']
    phases = info.pop('by_phase', {})
    modes = info.pop('display_modes', [])
    text = 'Last recording: ' + ' '.join('%s=%s' % kv for kv in info.items())
    ph = ' '.join('%s:%sms(%d reads)' % (k, v.get('avg_read_ms'), v.get('reads', 0))
                  for k, v in phases.items())
    return [text, 'Read cost by phase: ' + (ph or 'n/a') + ' | modes: ' + ', '.join(modes)]


def last_test_lines():
    try:
        with open(os.path.join(C.PROFILE, 'last_test.json')) as f:
            info = json.load(f)
        return ['Last capture test: ' + info.get('summary', '?')]
    except (OSError, ValueError):
        return ['Last capture test: none']


def last_vdin_lines():
    try:
        with open(os.path.join(C.PROFILE, 'last_vdin_test.json')) as f:
            return ['Last direct capture test: ' + json.load(f).get('summary', '?')]
    except (OSError, ValueError):
        return ['Last direct capture test: none']


def build_report():
    """-> (full_text, compact_text)"""
    head = system_lines() + [settings_line()] + last_recording_lines() + last_test_lines() + last_vdin_lines() + [autotune.learned_line()]
    log_tail = _tail(C.LOG_FILE, 80, 500)
    ff_tail = _tail(C.FFMPEG_LOG, 40, 300)
    full = '\n'.join(['=== Screen Recorder Pro report ==='] + head +
                     ['', '=== screenrec.log (last %d lines) ===' % len(log_tail)] + log_tail +
                     ['', '=== ffmpeg.log (last %d lines) ===' % len(ff_tail)] + ff_tail)
    # compact: the essentials + only the newest log lines that still fit
    wanted = ('Add-on', 'Kodi', 'OS', 'Display', 'CPU', 'Video', 'Settings', 'Read cost', 'Last capture', 'Last direct', 'Autotune')
    keep = [h for h in head if h.startswith(wanted)]
    last = [h for h in head if h.startswith('Last recording')]
    keep += [x[:260] for x in last]
    compact_lines = ['Screen Recorder Pro'] + keep
    room = COMPACT_LIMIT - sum(len(x) + 1 for x in compact_lines)
    tail = []
    for row in reversed(_tail(C.LOG_FILE, 15, 160)):
        if room - len(row) - 1 < 0:
            break
        tail.insert(0, row)
        room -= len(row) + 1
    compact = '\n'.join(compact_lines + ['--- log ---'] + tail)[:COMPACT_LIMIT + 200]
    return full, compact


PAGE = '''<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>تقرير مشكلة</title>
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:22px 20px 40px;background:#0f1626;color:#dfe6f3;
 font-family:system-ui,-apple-system,"Noto Sans Arabic","Segoe UI",Tahoma,sans-serif}
h1{color:#e9b949;font-size:26px;margin:6px 0 14px}
p{line-height:1.8;color:#c9d3e6;margin:0 0 14px;font-size:17px}
textarea{width:100%;min-height:230px;background:#16213a;color:#dfe6f3;border:1px solid #2b3a5c;
 border-radius:18px;padding:16px;font-size:17px;font-family:inherit;resize:vertical}
.btn{display:block;width:100%;border:0;border-radius:18px;padding:22px 12px;margin:16px 0;
 font-size:21px;font-weight:600;font-family:inherit;cursor:pointer;color:#10151f}
.gold{background:#ecbc5c}.green{background:#25d366}.blue{background:#2aabee}
.mail{background:#c7d2ea}.dark{background:#24304a;color:#dfe6f3}
.small{font-size:14px;color:#8d9bb5;margin-top:22px}
#toast{position:fixed;bottom:22px;left:50%;transform:translateX(-50%);background:#e9b949;
 color:#10151f;padding:12px 22px;border-radius:14px;font-size:17px;display:none}
</style></head><body>
<h1>تقرير مشكلة — Screen Recorder Pro</h1>
<p>اكتب ما حدث بأسلوبك (ماذا كنت تسجّل، وما الذي ضغطته، وما الذي ظهر لك).
لا يحتوي التقرير على مفاتيح ولا روابط.</p>
<textarea id="d" placeholder="مثال: سجّلت فيلماً 4K HDR بدقة 720 فظهر تقطيع بعد دقيقتين ..."></textarea>
<button class="btn gold" onclick="copyFull()">نسخ التقرير كاملاً</button>
<button class="btn green" onclick="wa()">إرسال بالواتساب</button>
<button class="btn blue" onclick="tg()">إرسال بتيليجرام</button>
<button class="btn mail" onclick="mail()">إرسال بالبريد الإلكتروني</button>
<button class="btn dark" onclick="dl()">تنزيل ملف التقرير</button>
<div class="small">التقرير الكامل: __FULLLEN__ حرف — الرسالة المختصرة (واتساب/تيليجرام/بريد): __COMPACTLEN__ حرف.
للتفاصيل الكاملة استخدم «نسخ التقرير كاملاً» أو التنزيل.</div>
<div id="toast"></div>
<script>
var FULL=__FULL__, COMPACT=__COMPACT__;
function text(full){var d=document.getElementById('d').value.trim();return (d?d+'\\n\\n':'')+(full?FULL:COMPACT);}
function toast(m){var t=document.getElementById('toast');t.textContent=m;t.style.display='block';
 setTimeout(function(){t.style.display='none'},2500);}
function legacyCopy(t){var a=document.createElement('textarea');a.value=t;a.style.position='fixed';
 a.style.opacity='0';document.body.appendChild(a);a.focus();a.select();var ok=false;
 try{ok=document.execCommand('copy')}catch(e){}document.body.removeChild(a);
 toast(ok?'تم نسخ التقرير':'تعذّر النسخ، استخدم تنزيل الملف');}
function copyFull(){var t=text(true);
 if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(t).then(function(){toast('تم نسخ التقرير')},function(){legacyCopy(t)});}
 else{legacyCopy(t);}}
function wa(){location.href='https://wa.me/?text='+encodeURIComponent(text(false));}
function tg(){var t=encodeURIComponent(text(false));location.href='tg://msg?text='+t;
 setTimeout(function(){if(!document.hidden){location.href='https://t.me/share/url?url=%20&text='+t;}},1500);}
function mail(){location.href='mailto:?subject='+encodeURIComponent('تقرير مشكلة — Screen Recorder Pro')+'&body='+encodeURIComponent(text(false));}
function dl(){var b=new Blob([text(true)],{type:'text/plain;charset=utf-8'});var a=document.createElement('a');
 a.href=URL.createObjectURL(b);a.download='screenrec_report.txt';document.body.appendChild(a);a.click();
 setTimeout(function(){document.body.removeChild(a)},500);toast('جارٍ التنزيل');}
</script></body></html>
'''


def render_page(full, compact):
    def js(s):
        return json.dumps(s, ensure_ascii=False).replace('</', '<\\/')
    return (PAGE.replace('__FULLLEN__', str(len(full))).replace('__COMPACTLEN__', str(len(compact)))
            .replace('__FULL__', js(full)).replace('__COMPACT__', js(compact)))


def _make_handler(token, page, full):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            C.log('report http %s: ' % self.client_address[0] + fmt, *args)

        def _send(self, code, body, ctype, extra=None):
            data = body.encode('utf-8') if isinstance(body, str) else body
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split('?')[0]
            if path == '/' + token:
                self._send(302, '', 'text/plain', {'Location': '/%s/' % token})
            elif path == '/%s/' % token:
                self._send(200, page, 'text/html; charset=utf-8')
            elif path == '/%s/report.txt' % token:
                self._send(200, full, 'text/plain; charset=utf-8',
                           {'Content-Disposition': 'attachment; filename="screenrec_report.txt"'})
            else:
                self._send(404, 'not found', 'text/plain')
    return Handler


def lan_ip():
    ip = (xbmc.getIPAddress() or '').strip()
    if ip and not ip.startswith('127.'):
        return ip
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))        # no packet is sent
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return '127.0.0.1'


def start_server():
    """-> (server, url) or (None, None).  Called by the service (it lives as long as Kodi)."""
    full, compact = build_report()
    token = ''.join(random.SystemRandom().choice(TOKEN_CHARS) for _ in range(8))
    handler = _make_handler(token, render_page(full, compact), full)
    for port in PORTS:
        try:
            server = ThreadingHTTPServer(('0.0.0.0', port), handler)
        except OSError:
            continue
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, name='screenrec-report', daemon=True).start()
        return server, 'http://%s:%d/%s/' % (lan_ip(), port, token)
    return None, None


def self_check(url):
    """Fetch the page the way a phone would; -> (ok, message).  Logged for later diagnosis."""
    errors = []
    local = re.sub(r'^http://[^:/]+', 'http://127.0.0.1', url)
    for label, u in (('local', local), ('lan', url)):
        try:
            with urllib.request.urlopen(u, timeout=4) as r:
                if r.status != 200:
                    errors.append('%s HTTP %s' % (label, r.status))
        except Exception as e:                      # noqa: BLE001 - shown to the user
            errors.append('%s %s' % (label, e))
    C.log('report self-check: %s %s', 'ok' if not errors else 'FAILED', '; '.join(errors))
    return (not errors), '; '.join(errors)


class _QRDialog(xbmcgui.WindowDialog):
    """Overlay: the QR code on one side, the steps, the link in large type and a self-check."""

    def __init__(self, url, qr_path, backdrop_path, check_text=''):
        super().__init__()
        W, H, side = 1280, 720, 470

        def label(x, y, w, h, text, font='font13', color='0xFFFFFFFF', align=0x1):
            self.addControl(xbmcgui.ControlLabel(x, y, w, h, text, font=font,
                                                 textColor=color, alignment=align))
        self.addControl(xbmcgui.ControlImage(0, 0, W, H, backdrop_path))
        label(40, 30, W - 80, 60, C.T(30433), 'font14', align=0x2)             # centered title
        self.addControl(xbmcgui.ControlImage(70, 120, side, side, qr_path))     # QR on the left
        x, w = 590, 620                                                          # steps on the right
        label(x, 135, w, 40, C.T(30434), 'font14')
        label(x, 185, w, 40, C.T(30435), 'font14')
        label(x, 235, w, 40, C.T(30436), 'font14')
        label(x, 295, w, 40, C.T(30437), 'font13', '0xFFC9D3E6')
        label(x, 375, w, 40, C.T(30439), 'font13', '0xFFC9D3E6')
        label(x, 415, w, 50, url, 'font14', '0xFFE9B949', align=0x0)            # the link, left-to-right
        label(x, 490, w, 40, check_text, 'font12', '0xFF8D9BB5')
        label(40, 650, W - 80, 40, C.T(30438), 'font12', '0xFF8D9BB5', 0x2)

    def onAction(self, action):
        if action.getId() in (10, 92, 7, 13):       # menu / back / select / stop
            self.close()


def show_qr_dialog(url):
    """Block until the user closes the QR overlay (falls back to a plain dialog)."""
    ok, err = self_check(url)
    check_text = C.T(30440) if ok else C.T(30441, err)
    try:
        qr_path = os.path.join(C.PROFILE, 'report_qr.png')
        dim_path = os.path.join(C.PROFILE, 'report_dim.png')
        for path, data in ((qr_path, qr.qr_png(url)), (dim_path, qr.solid_png())):
            try:
                os.remove(path)                    # new mtime -> Kodi never shows a stale cached image
            except OSError:
                pass
            with open(path, 'wb') as f:
                f.write(data)
        win = _QRDialog(url, qr_path, dim_path, check_text)
        win.doModal()
        del win
    except Exception:
        C.log_exc('QR window failed, falling back to a dialog')
        xbmcgui.Dialog().ok(C.ADDON_NAME, C.T(30430, url) + '\n' + check_text)
