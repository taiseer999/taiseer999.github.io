# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Xtream Codes API (player_api.php), after XtreamClient.kt from Nuvio + IPTV Mobile 1.1.0 (GPL-3.0)."""
import calendar
import re
import time
import urllib.parse

from resources.lib import common as c


class LoginError(Exception):
    pass


def clean_base(text):
    base = (text or '').strip().rstrip('/')
    if base and not re.match(r'https?://', base, re.I):
        base = 'http://' + base
    return re.sub(r'/(player_api|get|xmltv)\.php.*$', '', base, flags=re.I)


def from_link(link):
    """An M3U link from an Xtream panel (…/get.php?username=…&password=…) as a login, or None."""
    u = urllib.parse.urlsplit((link or '').strip())
    q = {k.lower(): v for k, v in urllib.parse.parse_qsl(u.query)}
    if not u.path.lower().endswith('get.php') or not q.get('username') or 'password' not in q:
        return None
    return {'type': 'xtream', 'url': '%s://%s%s' % (u.scheme, u.netloc, u.path[:-8].rstrip('/')),
            'user': q['username'], 'pass': q['password']}


class NotXtream(Exception):
    """The address answers, but there is no Xtream panel at it."""


def locate(src):
    """Sign in, trying the address as typed, then without its path, then over https. Sets src['url']."""
    typed = clean_base(src['url'])
    root = re.sub(r'^(https?://[^/]+).*$', r'\1', typed, flags=re.I)
    tries = [typed, root] + [re.sub(r'^http:', 'https:', x, flags=re.I) for x in (typed, root)]
    missing, other = None, None
    for base in dict.fromkeys(tries):
        try:
            account = Client({**src, 'url': base, 'active': '', 'backups': []}).account()
            src['url'] = base
            return account
        except LoginError:
            raise
        except c.HttpError as e:
            missing = missing or (e if e.code in (404, 405, 410) else None)
            other = other or e
        except ValueError as e:             # a web page, not a panel's reply
            missing = missing or e
        except OSError:                     # nobody there: other spellings of the address will not help
            if not missing:
                raise
            break
        c.log('no Xtream panel at %s' % base)
    if missing:
        raise NotXtream(str(missing))
    raise other


class Client:
    def __init__(self, src):
        self.src = src
        self.bases = [b for b in [clean_base(src.get('active') or ''), clean_base(src['url'])]
                      + [clean_base(x) for x in src.get('backups') or []] if b]
        self.bases = list(dict.fromkeys(self.bases))
        self.base = self.bases[0]
        self.head = {'User-Agent': src['ua']} if src.get('ua') else {}

    def _auth(self):
        return urllib.parse.urlencode({'username': self.src['user'], 'password': self.src['pass']})

    def api(self, action='', timeout=60, **kw):
        """A reply from the server in use, or from the next backup server when it is down."""
        tail = '/player_api.php?' + self._auth()
        if action:
            tail += '&' + urllib.parse.urlencode({'action': action, **kw})
        error = None
        for base in [self.base] + [b for b in self.bases if b != self.base]:
            try:
                data = c.get_json(base + tail, self.head, timeout)
                self.base = base
                return data
            except c.HttpError as e:
                if e.code in (401, 403):
                    raise LoginError('HTTP %d' % e.code)
                error = e
            except (OSError, ValueError) as e:
                error = e
        raise error

    def account(self):
        info = self.api(timeout=12)
        user = info.get('user_info') if isinstance(info, dict) else None
        if not isinstance(user, dict):
            raise ValueError('not an Xtream server')
        if str(user.get('auth', '1')) == '0':
            raise LoginError('auth')
        exp = int(user['exp_date']) if str(user.get('exp_date') or '').isdigit() else 0
        status = str(user.get('status') or '')
        if (status and status.lower() != 'active') or (exp and exp < time.time()):
            raise LoginError(status or 'Expired')
        formats = [str(f).lower() for f in user.get('allowed_output_formats') or []]
        return {'expires': exp, 'max': str(user.get('max_connections') or ''), 'formats': formats,
                'tz': server_offset(info.get('server_info') or {})}

    @staticmethod
    def _rows(data):
        if isinstance(data, dict):
            data = list(data.values())
        return [x for x in data or [] if isinstance(x, dict)]

    def categories(self, kind):
        action = {'live': 'get_live_categories', 'movie': 'get_vod_categories', 'series': 'get_series_categories'}[kind]
        return [(str(x.get('category_id')), str(x.get('category_name') or '').strip()) for x in self._rows(self.api(action))]

    def live(self):
        return self._rows(self.api('get_live_streams', 120))

    def titles(self, kind):
        return self._rows(self.api('get_vod_streams' if kind == 'movie' else 'get_series', 180))

    def series(self, sid):
        return self.api('get_series_info', series_id=sid)

    def movie(self, vid):
        return self.api('get_vod_info', vod_id=vid)

    def link(self, kind, sid, ext):
        q = urllib.parse.quote
        return '%s/%s/%s/%s/%s.%s' % (self.base, kind, q(self.src['user'], safe=''), q(self.src['pass'], safe=''), sid, ext)

    def guide(self):
        return '%s/xmltv.php?%s' % (self.base, self._auth())


def server_offset(server):
    """Seconds the provider's clock is ahead of UTC: from its own two clocks, else its zone name."""
    try:
        local = calendar.timegm(time.strptime(str(server['time_now'])[:19], '%Y-%m-%d %H:%M:%S'))
        off = local - int(server['timestamp_now'])
        if abs(off) <= 15 * 3600:
            return int(round(off / 900.0)) * 900
    except (KeyError, TypeError, ValueError):
        pass
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return int(datetime.now(ZoneInfo(server['timezone'])).utcoffset().total_seconds())
    except Exception:  # no such zone, or no zone data on this box
        return None
