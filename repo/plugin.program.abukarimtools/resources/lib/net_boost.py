# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""net_boost.py - Network Boost (5.2.40).

One page (Setup & Install > Network Boost) for faster streaming on the box:

  * Speed test - download speed to the servers that matter for streaming:
    the nearest Cloudflare server, and Germany / France, where the debrid
    services keep their servers. One connection, then four at once to the
    German server: a big gap between them means each connection is held
    back on the long route - the TCP tuning below is made for that.
  * TCP tuning (CoreELEC / LibreELEC) - BBR congestion control when the
    kernel has it, larger socket buffers, no slow start after a pause.
    Written to /storage/.config/sysctl.d/90-abtools-net.conf (read at boot)
    and set at once through /proc/sys. Off puts back the values that were
    there before.
  * DNS (CoreELEC / LibreELEC) - Automatic (router / ISP) or Cloudflare,
    Google, Quad9, set on the active connman connections. Checked again at
    every boot, so a newly joined Wi-Fi network gets it too.
  * Wi-Fi power saving off - Amlogic Wi-Fi chips save power by sleeping
    between packets, which shows as buffering. Set again at every boot.
  * Streaming cache - Normal (what Device Tuning picks for the RAM) or
    Large (about 400 MB on 4 GB boxes) - through hw_tuning.

No VPN.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
PATH = xbmcvfs.translatePath(
    'special://profile/addon_data/plugin.program.abukarimtools/net_boost.json')
SYSCTL_DIR = '/storage/.config/sysctl.d'
SYSCTL_FILE = SYSCTL_DIR + '/90-abtools-net.conf'

DEFAULTS = {'tcp': False, 'dns': 'auto', 'wifi_ps': False, 'cache': 'normal',
            'tcp_prev': {}}

DNS = (
    ('auto',       32806, []),
    ('cloudflare', 32807, ['1.1.1.1', '1.0.0.1']),
    ('google',     32808, ['8.8.8.8', '8.8.4.4']),
    ('quad9',      32809, ['9.9.9.9', '149.112.112.112']),
)

TCP_BASE = [
    ('net.core.rmem_max', '16777216'),
    ('net.core.wmem_max', '16777216'),
    ('net.ipv4.tcp_rmem', '4096 131072 16777216'),
    ('net.ipv4.tcp_wmem', '4096 65536 16777216'),
    ('net.ipv4.tcp_slow_start_after_idle', '0'),
    ('net.ipv4.tcp_mtu_probing', '1'),
]
TCP_BBR = [
    ('net.core.default_qdisc', 'fq'),
    ('net.ipv4.tcp_congestion_control', 'bbr'),
]

# (label id, url) - big files on fast servers; only the first seconds are read
TARGETS = (
    (32813, 'https://speed.cloudflare.com/__down?bytes=100000000'),
    (32814, 'https://fsn1-speed.hetzner.com/1GB.bin'),
    (32815, 'https://proof.ovh.net/files/1Gb.dat'),
)
PARALLEL_URL = TARGETS[1][1]
SECONDS = 6
UA = 'Mozilla/5.0 (X11; Linux aarch64) AB-Tools NetBoost'


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools NetBoost] %s' % msg, level)


# ---------------------------------------------------------------- config ---

def load():
    cfg = dict(DEFAULTS)
    try:
        with open(PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if cfg['dns'] not in [k for k, _l, _s in DNS]:
        cfg['dns'] = 'auto'
    if cfg['cache'] not in ('normal', 'large'):
        cfg['cache'] = 'normal'
    return cfg


def save(cfg):
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        tmp = PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=1)
        os.replace(tmp, PATH)
    except OSError as e:
        _log('could not save settings: %s' % e, xbmc.LOGWARNING)


# ---------------------------------------------------------------- system ---

def is_elec():
    """CoreELEC / LibreELEC - root, /storage, connman."""
    if os.path.isdir('/etc/coreelec'):
        return True
    try:
        with open('/etc/os-release') as f:
            text = f.read().lower()
        return 'coreelec' in text or 'libreelec' in text
    except OSError:
        return False


def _read(path):
    try:
        with open(path, 'r') as f:
            return f.read().strip()
    except OSError:
        return ''


def _proc(key):
    return '/proc/sys/' + key.replace('.', '/')


def _sysctl_get(key):
    return ' '.join(_read(_proc(key)).split())


def _sysctl_set(key, value):
    try:
        with open(_proc(key), 'w') as f:
            f.write(value)
        return True
    except OSError as e:
        _log('%s = %s refused: %s' % (key, value, e), xbmc.LOGWARNING)
        return False


def _run(args, timeout=10):
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout)
        return p.returncode, p.stdout.decode('utf-8', 'replace')
    except Exception as e:
        return -1, str(e)


def bbr_available():
    avail = _sysctl_get('net.ipv4.tcp_available_congestion_control').split()
    if 'bbr' in avail:
        return True
    if shutil.which('modprobe'):
        _run(['modprobe', 'tcp_bbr'])
        avail = _sysctl_get('net.ipv4.tcp_available_congestion_control').split()
    return 'bbr' in avail


def _wifi_ifaces():
    try:
        return sorted(n for n in os.listdir('/sys/class/net')
                      if os.path.isdir('/sys/class/net/%s/wireless' % n))
    except OSError:
        return []


def connection():
    """(kind, detail) of the link in use: ('eth', '1000 Mb/s') / ('wifi', '...')."""
    try:
        names = os.listdir('/sys/class/net')
    except OSError:
        names = []
    wifi = set(_wifi_ifaces())
    for n in sorted(names):
        if n == 'lo' or n in wifi or _read('/sys/class/net/%s/operstate' % n) != 'up':
            continue
        if n.startswith(('eth', 'en')):
            sp = _read('/sys/class/net/%s/speed' % n)
            return 'eth', ('%s Mb/s' % sp) if sp.lstrip('-').isdigit() and int(sp) > 0 else ''
    for n in sorted(wifi):
        if _read('/sys/class/net/%s/operstate' % n) != 'up':
            continue
        detail = ''
        if shutil.which('iw'):
            _rc, out = _run(['iw', 'dev', n, 'link'])
            m = re.search(r'rx bitrate:\s*([\d.]+\s*MBit/s)', out)
            f = re.search(r'freq:\s*(\d+)', out)
            parts = []
            if f:
                parts.append('5 GHz' if int(f.group(1)) > 4900 else '2.4 GHz')
            if m:
                parts.append(m.group(1).replace('MBit/s', 'Mb/s'))
            detail = ', '.join(parts)
        return 'wifi', detail
    return '', ''


# ------------------------------------------------------------------- TCP ---

def tcp_apply(cfg):
    """Turn the TCP tuning on: conf file for the next boots + /proc now."""
    pairs = list(TCP_BASE) + (list(TCP_BBR) if bbr_available() else [])
    prev = dict(cfg.get('tcp_prev') or {})
    for k, _v in pairs:
        if k not in prev:
            prev[k] = _sysctl_get(k)
    cfg['tcp_prev'] = prev
    try:
        os.makedirs(SYSCTL_DIR, exist_ok=True)
        with open(SYSCTL_FILE, 'w') as f:
            f.write('# AB Tools - Network Boost (TCP tuning). Turn it off in AB Tools.\n')
            for k, v in pairs:
                f.write('%s = %s\n' % (k, v))
    except OSError as e:
        _log('could not write %s: %s' % (SYSCTL_FILE, e), xbmc.LOGWARNING)
    ok = all([_sysctl_set(k, v) for k, v in pairs])
    _log('TCP tuning on (%s): %s' % ('bbr' if len(pairs) > len(TCP_BASE) else 'no bbr',
                                     ', '.join('%s=%s' % p for p in pairs)))
    return ok


def tcp_remove(cfg):
    try:
        os.remove(SYSCTL_FILE)
    except OSError:
        pass
    for k, v in (cfg.get('tcp_prev') or {}).items():
        if v:
            _sysctl_set(k, v)
    cfg['tcp_prev'] = {}
    _log('TCP tuning off, previous values restored')


def tcp_active():
    return (_sysctl_get('net.ipv4.tcp_slow_start_after_idle') == '0'
            and _sysctl_get('net.core.rmem_max') == '16777216')


# ------------------------------------------------------------------- DNS ---

def _services():
    """connman ids of the connections in use (ready / online)."""
    if not shutil.which('connmanctl'):
        return []
    _rc, out = _run(['connmanctl', 'services'])
    ids = []
    for line in out.splitlines():
        flags = line[:4]
        if flags.startswith('*A') and ('O' in flags or 'R' in flags):
            parts = line.split()
            if parts:
                ids.append(parts[-1])
    return ids


def _configured(svc):
    _rc, out = _run(['connmanctl', 'services', svc])
    m = re.search(r'Nameservers\.Configuration\s*=\s*\[(.*?)\]', out)
    return [x.strip() for x in (m.group(1) if m else '').split(',') if x.strip()]


def dns_apply(key):
    servers = dict((k, s) for k, _l, s in DNS).get(key, [])
    done = 0
    for svc in _services():
        if _configured(svc) == servers:
            done += 1
            continue
        rc, out = _run(['connmanctl', 'config', svc, '--nameservers'] + servers)
        if rc == 0 and _configured(svc) == servers:
            done += 1
            _log('DNS of %s -> %s' % (svc, ' '.join(servers) or 'automatic'))
        else:
            _log('DNS of %s -> %s refused: %s' % (svc, servers, out.strip()), xbmc.LOGWARNING)
    return done


# ----------------------------------------------------------------- Wi-Fi ---

def wifi_ps(off):
    if not shutil.which('iw'):
        return False
    ok = False
    for n in _wifi_ifaces():
        rc, out = _run(['iw', 'dev', n, 'set', 'power_save', 'off' if off else 'on'])
        if rc == 0:
            ok = True
        else:
            _log('power_save on %s: %s' % (n, out.strip()), xbmc.LOGDEBUG)
    return ok


# ----------------------------------------------------------------- cache ---

def cache_apply(mode):
    from resources.lib import hw_tuning
    rec = hw_tuning.recommend()
    if mode == 'large':
        mb = rec['ram_mb']
        size = 400 if mb >= 3500 else (200 if mb >= 1800 else rec['memorysize'])
        rec = dict(rec, memorysize=size, readfactor=20, tier='boost')
    return hw_tuning.apply(rec)


# ------------------------------------------------------------------ boot ---

def boot():
    """Service, every boot: keep what is switched on in place."""
    if not is_elec():
        return
    cfg = load()
    if cfg['tcp'] and not tcp_active():
        tcp_apply(cfg)
        save(cfg)
    if cfg['wifi_ps'] and _wifi_ifaces():
        wifi_ps(True)
    if cfg['dns'] != 'auto':
        # connman comes up a little after Kodi - try for a minute
        mon = xbmc.Monitor()
        for _ in range(12):
            if _services():
                dns_apply(cfg['dns'])
                break
            if mon.waitForAbort(5):
                return


def boot_async():
    t = threading.Thread(target=_boot_safe, name='abk-netboost')
    t.daemon = True
    t.start()


def _boot_safe():
    try:
        boot()
    except Exception as e:
        _log('boot step failed: %s' % e, xbmc.LOGWARNING)


# ------------------------------------------------------------ speed test ---

def _download(url, seconds, stop, out, idx):
    import ssl
    import urllib.request
    got, t0 = 0, time.monotonic()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            t0 = time.monotonic()
            while not stop.is_set() and time.monotonic() - t0 < seconds:
                chunk = r.read(65536)
                if not chunk:
                    break
                got += len(chunk)
                out[idx] = (got, time.monotonic() - t0)
    except Exception as e:
        _log('speed test %s: %s' % (url, e), xbmc.LOGWARNING)
    out[idx] = (got, max(time.monotonic() - t0, 0.001))


def _ping(url):
    host = re.sub(r'^https?://([^/:]+).*$', r'\1', url)
    best = None
    for _ in range(3):
        try:
            t = time.monotonic()
            s = socket.create_connection((host, 443), timeout=3)
            s.close()
            ms = (time.monotonic() - t) * 1000
            best = ms if best is None else min(best, ms)
        except OSError:
            pass
    return best


def _measure(url, streams, dp, pct0, pct1, label):
    stop = threading.Event()
    out = [(0, 0.001)] * streams
    ths = [threading.Thread(target=_download, args=(url, SECONDS, stop, out, i))
           for i in range(streams)]
    for t in ths:
        t.daemon = True
        t.start()
    start = time.monotonic()
    while any(t.is_alive() for t in ths):
        el = time.monotonic() - start
        mbps = sum(g for g, _s in out) * 8 / 1e6 / max(el, 0.5)
        dp.update(int(pct0 + (pct1 - pct0) * min(el / (SECONDS + 2), 1)),
                  '%s[CR]%.0f Mb/s' % (label, mbps))
        if dp.iscanceled():
            stop.set()
            return None
        xbmc.sleep(250)
    total = sum(g for g, _s in out)
    secs = max(s for _g, s in out)
    return total * 8 / 1e6 / secs if total else 0.0


def _verdict(mbps):
    if mbps >= 120:
        return T(32819)
    if mbps >= 60:
        return T(32820)
    if mbps >= 25:
        return T(32821)
    return T(32822)


def speed_test():
    dp = xbmcgui.DialogProgress()
    dp.create(T(32810), T(32811))
    results = []
    n = len(TARGETS) + 1
    try:
        for i, (lid, url) in enumerate(TARGETS):
            label = T(lid)
            dp.update(int(100.0 * i / n), '%s[CR]%s' % (label, T(32811)))
            ping = _ping(url)
            mbps = _measure(url, 1, dp, 100.0 * i / n, 100.0 * (i + 1) / n, label)
            if mbps is None:
                return
            results.append((label, mbps, ping))
        label = '%s - %s' % (T(32814), T(32816))
        par = _measure(PARALLEL_URL, 4, dp, 100.0 * (n - 1) / n, 100.0, label)
        if par is None:
            return
    finally:
        dp.close()

    kind, detail = connection()
    lines = []
    if kind:
        lines.append('[B]%s:[/B] %s%s' % (T(32823), T(32824) if kind == 'eth' else 'Wi-Fi',
                                          ('  (%s)' % detail) if detail else ''))
        lines.append('')
    def _mb(v):
        return ('%.0f Mb/s' % v) if v else '-'
    for label, mbps, ping in results:
        lines.append('[B]%s[/B]   %s%s' % (
            label, _mb(mbps), ('   |   %s %.0f ms' % (T(32817), ping)) if ping else ''))
    single = results[1][1]
    lines.append('[B]%s - %s[/B]   %s' % (T(32814), T(32816), _mb(par)))
    lines.append('')
    eu = max(results[1][1], results[2][1]) or results[0][1]
    lines.append('[B]%s[/B]  %s' % (T(32818), _verdict(eu)))
    tips = []
    if single > 0 and par > single * 1.6 and not load()['tcp']:
        tips.append(T(32825))
    if eu and results[0][1] > eu * 2 and eu < 60:
        tips.append(T(32826))
    if kind == 'wifi':
        tips.append(T(32827))
    if tips:
        lines.append('')
        lines += ['- ' + t for t in tips]
    _log('speed test: %s, parallel %.0f Mb/s, link %s %s'
         % (', '.join('%s %.0f' % (l, m) for l, m, _p in results), par, kind, detail))
    xbmcgui.Dialog().textviewer(T(32810), '[CR]'.join(lines))


# ------------------------------------------------------------------ page ---

def _on(flag):
    return T(32724) if flag else T(32725)


def mode_label(cfg=None):
    cfg = cfg or load()
    on = sum([bool(cfg['tcp']), cfg['dns'] != 'auto', bool(cfg['wifi_ps']),
              cfg['cache'] == 'large'])
    return '%d / 4' % on


def _dns_label(key):
    return T(dict((k, l) for k, l, _s in DNS).get(key, 32806))


def run():
    elec = is_elec()
    pos = 0
    while True:
        cfg = load()
        kind, detail = connection()
        rows = [('test', T(32810))]
        if elec:
            rows.append(('tcp', '%s: %s' % (T(32803), _on(cfg['tcp']))))
            rows.append(('dns', '%s: %s' % (T(32805), _dns_label(cfg['dns']))))
            if _wifi_ifaces() and shutil.which('iw'):
                rows.append(('wifi_ps', '%s: %s' % (T(32828), _on(cfg['wifi_ps']))))
        rows.append(('cache', '%s: %s' % (T(32829), T(32831 if cfg['cache'] == 'large' else 32830))))
        if kind:
            rows.append(('info', '%s: %s%s' % (T(32823), T(32824) if kind == 'eth' else 'Wi-Fi',
                                                ('  (%s)' % detail) if detail else '')))
        pick = xbmcgui.Dialog().select(T(32802), [r[1] for r in rows], preselect=pos)
        if pick < 0:
            return
        pos = pick
        key = rows[pick][0]
        if key == 'test':
            speed_test()
        elif key == 'tcp':
            if cfg['tcp']:
                tcp_remove(cfg)
                cfg['tcp'] = False
                save(cfg)
                xbmcgui.Dialog().notification(TITLE, T(32833), xbmcgui.NOTIFICATION_INFO, 3000)
            else:
                bbr = bbr_available()
                if xbmcgui.Dialog().yesno(T(32803), T(32804) + '[CR][CR]' +
                                          (T(32834) if bbr else T(32835))):
                    cfg['tcp'] = True
                    ok = tcp_apply(cfg)
                    save(cfg)
                    xbmcgui.Dialog().notification(TITLE, T(32832 if ok else 32836),
                                                  xbmcgui.NOTIFICATION_INFO, 3000)
        elif key == 'dns':
            keys = [k for k, _l, _s in DNS]
            labels = ['%s%s' % (T(l), ('  (%s)' % ', '.join(s)) if s else '') for _k, l, s in DNS]
            sel = xbmcgui.Dialog().select(T(32805), labels,
                                          preselect=keys.index(cfg['dns']))
            if sel >= 0 and keys[sel] != cfg['dns']:
                n = dns_apply(keys[sel])
                if n:
                    cfg['dns'] = keys[sel]
                    save(cfg)
                    xbmcgui.Dialog().notification(TITLE, T(32832), xbmcgui.NOTIFICATION_INFO, 3000)
                else:
                    xbmcgui.Dialog().ok(T(32805), T(32837))
        elif key == 'wifi_ps':
            cfg['wifi_ps'] = not cfg['wifi_ps']
            wifi_ps(cfg['wifi_ps'])
            save(cfg)
        elif key == 'cache':
            new = 'normal' if cfg['cache'] == 'large' else 'large'
            if xbmcgui.Dialog().yesno(T(32829), T(32838 if new == 'large' else 32839)):
                changed = cache_apply(new)
                cfg['cache'] = new
                save(cfg)
                if changed:
                    from resources.lib import hw_tuning
                    hw_tuning._recommend_restart()
