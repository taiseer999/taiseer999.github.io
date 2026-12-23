# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""M3U / M3U8 playlists. Python port of M3uParser.kt from Nuvio + IPTV Mobile 1.1.0 (GPL-3.0)."""
import json
import re
import urllib.parse

_ATTR = re.compile(r'([A-Za-z0-9_-]+)\s*=\s*(?:"([^"]*)"|([^\s",]+))')
_CATCHUP = ('catchup', 'catchup-type', 'catchup-source', 'catchup-days', 'catchup-correction', 'tvg-rec',
            'timeshift', 'tvg-shift')
_HEAD = {'user-agent': 'User-Agent', 'referer': 'Referer', 'referrer': 'Referer', 'origin': 'Origin', 'cookie': 'Cookie'}
VOD = re.compile(r'/(movie|series)/|\.(mp4|mkv|avi|mov|m4v)(\?|$)', re.I)


def _head(key):
    return _HEAD.get(key.lower(), key)


def attributes(line):
    out, bare = {}, {}
    for key, quoted, plain in _ATTR.findall(line):
        key = key.lower()
        if plain:
            if key != 'extinf':
                bare.setdefault(key, plain)
        else:
            out[key] = quoted
    return {**bare, **out}


def display_name(info):
    quotes = False
    for i, c in enumerate(info):
        if c == '"':
            quotes = not quotes
        elif c == ',' and not quotes:
            return info[i + 1:].strip()
    return ''


def _float(text, default=0.0):
    try:
        return float(str(text).strip().lstrip('+').replace(',', '.'))
    except ValueError:
        return default


def _int(text):
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def _pairs(text, into):
    for part in text.split('&'):
        k, _, v = part.partition('=')
        if k.strip():
            into[_head(k.strip())] = urllib.parse.unquote_plus(v)


def parse(lines):
    """Yields ('epg', link) and ('entry', dict) as they are read, so a big playlist is never held twice."""
    info, group, headers, props, defaults = None, None, {}, {}, {}
    for raw in lines:
        line = raw.strip().lstrip('\ufeff')
        if not line:
            continue
        up = line[:12].upper()
        if up.startswith('#EXTM3U'):
            attrs = attributes(line)
            defaults.update({k: attrs[k] for k in _CATCHUP if attrs.get(k)})
            for key in ('url-tvg', 'x-tvg-url', 'tvg-url'):
                for link in (attrs.get(key) or '').split(','):
                    if link.strip().startswith('http'):
                        yield 'epg', link.strip()
        elif up.startswith('#EXTINF'):
            info, group = line, None
        elif up.startswith('#EXTGRP:'):
            group = line[8:].strip()
        elif up.startswith('#EXTVLCOPT:'):
            key, _, value = line[11:].partition('=')
            key, value = key.strip().lower(), value.strip().strip('"').strip()
            name = {'http-user-agent': 'User-Agent', 'http-referrer': 'Referer', 'http-referer': 'Referer',
                    'http-origin': 'Origin'}.get(key)
            if name:
                headers[name] = value
        elif up.startswith('#KODIPROP:'):
            key, _, value = line[10:].partition('=')
            props[key.strip()] = value.strip()
        elif up.startswith('#EXTHTTP:'):
            try:
                headers.update({_head(k): str(v) for k, v in json.loads(line[9:]).items()})
            except (ValueError, AttributeError):
                pass
        elif not line.startswith('#'):
            if info:
                yield 'entry', _entry(info, group, line, headers, props, defaults)
            info, group, headers, props = None, None, {}, {}


def _entry(info, group, line, headers, props, defaults):
    attrs = {**defaults, **attributes(info)}
    head = dict(headers)
    link, _, tail = line.partition('|')
    if tail:
        _pairs(tail, head)
    for key, name in (('user-agent', 'User-Agent'), ('http-user-agent', 'User-Agent'), ('http-referrer', 'Referer')):
        if attrs.get(key):
            head[name] = attrs[key]
    kind = attrs.get('catchup') or attrs.get('catchup-type')
    days = _int(attrs.get('catchup-days') or attrs.get('tvg-rec') or attrs.get('timeshift'))
    shift = _float(attrs.get('tvg-shift') or 0)
    return {
        'name': display_name(info) or attrs.get('tvg-name') or link.rsplit('/', 1)[-1],
        'tvg_id': (attrs.get('tvg-id') or '').strip(),
        'tvg_name': (attrs.get('tvg-name') or '').strip(),
        'logo': (attrs.get('tvg-logo') or attrs.get('logo') or '').strip(),
        'grp': ((attrs.get('group-title') or '').strip() or group or '').split(';')[0].strip(),
        'chno': _int(attrs.get('tvg-chno') or attrs.get('channel-number') or attrs.get('tvg-num')),
        'url': link.strip(), 'headers': head, 'props': dict(props),
        'cu_type': (kind or 'default').lower() if kind or (days or 0) > 0 else '',
        'cu_src': attrs.get('catchup-source') or '',
        'cu_days': days or 1,
        'cu_corr': _float(attrs.get('catchup-correction') or 0),
        'shift': int(round(shift * 60)) if abs(shift) <= 24 else 0,
    }
