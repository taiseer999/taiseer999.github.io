# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Archive links. Python port of CatchupUrlBuilder.kt from Nuvio + IPTV Mobile 1.1.0 (GPL-3.0).

tz: the provider's clock, as seconds ahead of UTC (None: this box's own clock)."""
import re
import time

_XTREAM = re.compile(r'^(https?://[^?#\s]+?)/(?:live/)?([^/]+)/([^/]+)/(\d+)(\.[a-z0-9]+)?(\?.*)?$', re.I)
_SHIFT = re.compile(r'^(https?://[^?#\s]+?)/timeshift/([^/]+)/([^/]+)/(\d+)/([0-9-]+:[0-9-]+)/(\d+)(\.[a-z0-9]+)?(\?.*)?$', re.I)
_FLUSSONIC = re.compile(r'^(https?://[^/]+)/(.*)/([^/?]*)(\?.*)?$')
_FORMATTED = re.compile(r'\$?\{(utc|start|utcend|end|lutc|now|timestamp):([^}]+)\}')


def available(kind, days, start, now=None):
    now = now or time.time()
    return bool(kind) and start < now and now - start <= max(1, days or 1) * 86400


def _civil(ts, tz):
    return time.localtime(ts) if tz is None else time.gmtime(ts + tz)


def _stamp(ts, tz):
    return time.strftime('%Y-%m-%d:%H-%M', _civil(ts, tz))


def _xtream(url, start, length, hls, tz):
    m = _XTREAM.match(url)
    if not m:
        return None
    host, user, pw, sid, ext, query = m.groups()
    return '%s/timeshift/%s/%s/%d/%s/%s%s%s' % (host, user, pw, max(1, length // 60), _stamp(start, tz), sid,
                                               '.m3u8' if hls else (ext or '.ts'), query or '')


def _utc(url, start, now):
    return '%s%sutc=%d&lutc=%d' % (url, '&' if '?' in url else '?', start, now)


def _flussonic(url, start, length):
    m = _FLUSSONIC.match(url)
    if not m:
        return None
    host, stream, name, query = m.groups()
    if not name or name.endswith('.m3u8'):
        stem = name[:-5] if name else 'index'
        return '%s/%s/%s-%d-%d.m3u8%s' % (host, stream, stem or 'index', start, length, query or '')
    return '%s/%s/timeshift_abs-%d.ts%s' % (host, stream, start, query or '')


def fill(template, start, end, now, tz=None):
    length = max(60, end - start)
    server = tz is not None and re.search(r'/timeshift/|timeshift\.php', template, re.I)

    def dated(m):
        ts = {'utcend': end, 'end': end, 'lutc': now, 'now': now, 'timestamp': now}.get(m.group(1), start)
        t = _civil(ts, tz if server else 0)
        parts = {'Y': '%04d' % t.tm_year, 'm': '%02d' % t.tm_mon, 'd': '%02d' % t.tm_mday,
                 'H': '%02d' % t.tm_hour, 'M': '%02d' % t.tm_min, 'S': '%02d' % t.tm_sec}
        return ''.join(parts.get(c, c) for c in m.group(2))

    out = _FORMATTED.sub(dated, template)
    out = re.sub(r'\$?\{duration:(\d+)\}', lambda m: str(length // max(1, int(m.group(1)))), out)
    out = re.sub(r'\$?\{offset:(\d+)\}', lambda m: str((now - start) // max(1, int(m.group(1)))), out)
    for key, value in (('utc', start), ('start', start), ('timestamp', now), ('utcend', end), ('end', end),
                       ('lutc', now), ('now', now), ('duration', length), ('offset', now - start)):
        out = out.replace('${%s}' % key, str(value)).replace('{%s}' % key, str(value))
    t = _civil(start, tz)
    for key, value in (('Y', '%04d' % t.tm_year), ('m', '%02d' % t.tm_mon), ('d', '%02d' % t.tm_mday),
                       ('H', '%02d' % t.tm_hour), ('M', '%02d' % t.tm_min), ('S', '%02d' % t.tm_sec)):
        out = out.replace('{%s}' % key, value)
    return out


def build(url, kind, source, start, end, corr=0.0, hls=False, tz=None, now=None):
    now = int(now or time.time())
    start, end = int(start + corr * 3600), int(end + corr * 3600)
    length = max(60, end - start)
    if kind == 'append':
        return url + fill(source, start, end, now, tz) if source else None
    if kind == 'default':
        if not source:
            return _xtream(url, start, length, hls, tz) or _utc(url, start, now)
        filled = fill(source, start, end, now, tz)
        return filled if source.lower().startswith('http') else url + filled
    if kind in ('shift', 'timeshift'):
        return (not source and _xtream(url, start, length, hls, tz)) or _utc(url, start, now)
    if kind in ('flussonic', 'flussonic-hls', 'flussonic-ts', 'fs'):
        return _flussonic(url, start, length)
    if kind in ('xc', 'xtream'):
        return _xtream(url, start, length, hls, tz)
    return fill(source, start, end, now, tz) if source else None


def alternatives(url):
    """Other ways to ask an Xtream panel for the same show, tried in turn when the first one fails."""
    m = _SHIFT.match(url or '')
    if not m:
        return []
    host, user, pw, minutes, stamp, sid, ext, query = m.groups()
    other = '.ts' if (ext or '').lower() == '.m3u8' else '.m3u8'
    return ['%s/timeshift/%s/%s/%s/%s/%s%s%s' % (host, user, pw, minutes, stamp, sid, other, query or ''),
            '%s/streaming/timeshift.php?username=%s&password=%s&stream=%s&start=%s&duration=%s'
            % (host, user, pw, sid, stamp, minutes)]
