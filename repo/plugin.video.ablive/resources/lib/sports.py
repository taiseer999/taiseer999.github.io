# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Games (ESPN's public scoreboard) and which of your channels show each one.
After SportsFeeds.kt and SportsMatcher.kt from Nuvio + IPTV Mobile 1.1.0 (GPL-3.0)."""
import bisect
import calendar
import os
import queue
import re
import threading
import time

from resources.lib import common as c
from resources.lib import store
from resources.lib.leagues import DEFAULT, LEAGUES, NOT_LIVE, TEAMS

API = 'https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s'
_BITS = re.compile(r'^(fc|afc|cf|sc|ac|ss|ssc|as|rc|cd|ca|sv|vfb|vfl|tsg|1 fc) | (fc|afc|cf|sc)$')
_OFF = re.compile(r'POSTPONED|CANCEL|SUSPENDED|FORFEIT|ABANDON')


def followed():
    mine = store.user()['leagues']
    return [x for x in (DEFAULT if mine is None else mine) if x in LEAGUES]


def everything():
    """Every league, the ones you follow first."""
    mine = followed()
    return mine + [x for x in LEAGUES if x not in mine]


def league_name(lid):
    return LEAGUES[lid][1 if c.arabic() else 0]


def team_name(team):
    known = TEAMS.get(c.norm(team['name']).strip())
    return known[0] if known and c.arabic() else team['name']


def title(g):
    if not g.get('home'):
        return g['title']
    return '%s × %s' % (team_name(g['home']), team_name(g['away']))


unreachable = False          # the last round of questions got no answer at all


# ---- the feed ---------------------------------------------------------------

def _iso(text):
    for fmt in ('%Y-%m-%dT%H:%MZ', '%Y-%m-%dT%H:%M:%SZ'):
        try:
            return calendar.timegm(time.strptime(text or '', fmt))
        except ValueError:
            pass
    return None


def parse(lid, data):
    out = []
    for ev in data.get('events') or []:
        try:
            g = _game(lid, ev)
        except (KeyError, TypeError, AttributeError, IndexError) as e:
            c.warn('%s: a game could not be read: %r' % (lid, e))
            continue
        if g:
            out.append(g)
    return out


def _game(lid, ev):
    start = _iso(ev.get('date'))
    if not start:
        return None
    comp = (ev.get('competitions') or [{}])[0]
    kind = LEAGUES[lid][4]
    status = (ev.get('status') if kind == 'event' else comp.get('status')) or comp.get('status') or ev.get('status') or {}
    st = status.get('type') or {}
    state = {'in': 'live', 'post': 'post'}.get(st.get('state'), 'pre')
    if _OFF.search(st.get('name') or ''):
        state = 'off'
    nets = []
    for b in comp.get('broadcasts') or []:
        nets += b.get('names') or []
    nets += [(b.get('media') or {}).get('shortName') for b in comp.get('geoBroadcasts') or []]
    g = {'id': str(ev['id']), 'league': lid, 'start': start, 'state': state, 'title': ev.get('name') or '',
         'status': st.get('shortDetail') or st.get('detail') or '', 'nets': list(dict.fromkeys(n for n in nets if n)),
         'venue': (comp.get('venue') or {}).get('fullName') or '', 'end': _iso(ev.get('endDate')) or 0}
    if kind == 'event':
        # practice, qualifying and the race each have a time of their own: go by the one that is on or next
        parts = [(_iso(x.get('date')), ((x.get('status') or {}).get('type') or {}).get('state')) for x in ev.get('competitions') or []]
        parts = [p for p in parts if p[0]]
        ahead = [p for p in parts if p[1] == 'in'] or [p for p in parts if p[1] == 'pre'] or parts[-1:]
        if ahead:
            g['start'] = ahead[0][0]
            g['state'] = {'in': 'live', 'post': 'post'}.get(ahead[0][1], 'pre') if state != 'off' else 'off'
        return g
    for side in comp.get('competitors') or []:
        t = side.get('team') or {}
        score = side.get('score')
        score = score.get('displayValue') if isinstance(score, dict) else score
        g['home' if side.get('homeAway') == 'home' else 'away'] = {
            'id': '%s:%s' % (lid.split('/')[0], t.get('id')), 'name': t.get('displayName') or t.get('name') or '',
            'short': t.get('shortDisplayName') or '', 'nick': t.get('name') or '', 'logo': t.get('logo') or '',
            'color': t.get('color') or '', 'score': '' if state == 'pre' or score is None else str(score)}
    return g if g.get('home') and g.get('away') else None


def _days(back, ahead):
    """The feed's own days (US Eastern), today being 0."""
    return [(d, time.strftime('%Y%m%d', time.gmtime(time.time() - 5 * 3600 + d * 86400))) for d in range(-back, ahead + 1)]


def _keep(day, entry, now):
    """How long a day's reply still counts, in seconds."""
    if entry.get('failed'):
        return 120
    if any(g['state'] == 'live' or (g['state'] == 'pre' and -10800 < g['start'] - now < 900) for g in entry['games']):
        return 45
    if not entry['games']:                      # most leagues do not play on most days
        return 3 * 3600
    return 900 if day in (0, 1) else 6 * 3600


def games(leagues=None, back=1, ahead=2, ask=True, only=None, stop=None, seconds=25):
    """Games from [back] days ago to [ahead] days from now. The feed answers HTTP 400 to a range of days, so
    each league is asked a day at a time and every day is kept for as long as it can still be right.
    ask=False: only what is already here. only: the days to ask for now. All of it takes [seconds] at most."""
    leagues = leagues or followed()
    now = time.time()
    days = _days(back, ahead)
    cache = {k: v for k, v in c.read_json('sports.json', {}).items() if now - v['at'] < 3 * 86400 and '|' in k}
    due = []
    for n, day in sorted(days, key=lambda d: (d[0] != 0, d[0] < 0, d[0])):         # today first
        for lid in leagues:
            old = cache.get('%s|%s' % (lid, day))
            if ask and (only is None or n in only) and (not old or now - old['at'] > _keep(n, old, now)):
                due.append((lid, day))
    if due:
        global unreachable
        got, errors = _ask(due, seconds, stop)
        unreachable = not got
        for lid, day in due:
            key = '%s|%s' % (lid, day)
            if (lid, day) in got:
                cache[key] = {'at': now, 'games': got[(lid, day)]}
            elif not (stop and stop()):         # what was there stays, and it is asked again in two minutes
                cache[key] = {'at': now, 'games': (cache.get(key) or {}).get('games', []), 'failed': True}
        c.write_json('sports.json', cache)
        for text, hit in errors.items():
            c.warn('scores: %s for %d of %d requests (%s)' % (text, len(hit), len(due), ', '.join(sorted(set(hit))[:4])))
        c.log('scores: %d of %d requests answered in %.1f s' % (len(got), len(due), time.time() - now))
    out = {}
    for lid in leagues:
        for _n, day in days:
            for g in (cache.get('%s|%s' % (lid, day)) or {}).get('games', []):
                out[g['id']] = g
    return sorted(out.values(), key=lambda g: (g['start'], g['league']))


def _ask(due, seconds, stop=None):
    """Twelve at a time, and never longer than [seconds] for all of them: whoever has not answered is left behind."""
    jobs, answers = queue.Queue(), queue.Queue()
    for job in due:
        jobs.put(job)
    end = time.time() + seconds

    def work():
        while time.time() < end and not (stop and stop()):
            try:
                lid, day = job = jobs.get_nowait()
            except queue.Empty:
                return
            try:
                # no made-up browser name: ESPN turns away what claims to be Chrome and does not connect like it
                answers.put((job, parse(lid, c.get_json(API % (lid, day), {'User-Agent': 'ABLive/1.0 (Kodi)', 'Accept': 'application/json'}, 8)), None))
            except Exception as e:
                answers.put((job, None, repr(e)))

    for _ in range(min(12, len(due))):
        threading.Thread(target=work, daemon=True).start()
    got, errors, left = {}, {}, set(due)
    while left and time.time() < end and not (stop and stop()):
        try:
            job, found, error = answers.get(timeout=.3)
        except queue.Empty:
            continue
        left.discard(job)
        if error:
            errors.setdefault(error, []).append(job[0])
        else:
            got[job] = found
    if left and not (stop and stop()):
        errors['no answer in time'] = [job[0] for job in left]
    return got, errors


def current(found, now=None):
    """On now first, then what starts within a day and a half; your teams lead each part."""
    now = now or time.time()
    mine = set(store.user()['teams'])
    keep = [g for g in found if g['state'] == 'live' or (g['state'] == 'pre' and now - 3600 < g['start'] < now + 36 * 3600)]
    return sorted(keep, key=lambda g: (g['state'] != 'live', not is_mine(g, mine), g['start']))


def is_mine(g, mine):
    return any((g.get(s) or {}).get('id') in mine for s in ('home', 'away'))


# ---- which channels show it -------------------------------------------------

def names(team):
    out = set()
    for raw in (team['name'], team['nick'], team['short']):
        n = c.norm(raw).strip()
        if len(n) < 3:
            continue
        out |= {n, _BITS.sub('', n).strip()}
        out |= {c.norm(a).strip() for a in TEAMS.get(n, ())}
    return {n for n in out if len(n) >= 3}


def _any(text, words):
    return any(' %s ' % w in text for w in words)


def _pad(text):
    return ' %s ' % c.norm(text).strip()


def score_text(t, d, a, b, league):
    a_t, b_t = _any(t, a), _any(t, b)
    if a_t and b_t:
        return 100
    if (a_t or _any(d, a)) and (b_t or _any(d, b)):
        return 85
    if (a_t or b_t) and _any(t, league):
        return 58
    return 0


class Matcher:
    """Which of your channels show which game. Reads the channels and the guide once for all the games, and
    puts each title into comparable form once, instead of doing all of that again for every game."""

    def __init__(self, found):
        from resources.lib.views import visible
        self.user = store.user()
        self.shown = visible(user=self.user)
        self.by_eid = {}
        for ch in self.shown:
            if ch['eid']:
                self.by_eid.setdefault(ch['eid'], []).append(ch)
        self.shift = store.shift_seconds()
        self.texts, self.names = {}, None
        self.shows, self.starts = [], []
        if found and self.by_eid:
            first, last = min(g['start'] for g in found), max(g['start'] for g in found)
            self.shows = [p for p in store.rows('SELECT eid, start, stop, title, sub, descr FROM epg WHERE start BETWEEN ? AND ? ORDER BY start',
                                                (first - 6000 - self.shift, last + 3600 - self.shift)) if p['eid'] in self.by_eid]
            self.starts = [p['start'] for p in self.shows]

    def _text(self, i):
        got = self.texts.get(i)
        if got is None:
            p = self.shows[i]
            title = _pad('%s %s' % (p['title'], p['sub']))
            got = self.texts[i] = (title, '' if _any(title, NOT_LIVE) else _pad((p['descr'] or '')[:600]), _any(title, NOT_LIVE))
            if len(self.texts) % 40 == 0:
                time.sleep(.002)                # the remote comes first
        return got

    def channels(self, g, limit=40):
        """[(score, channel, why)], best first."""
        league = [c.norm(w).strip() for w in LEAGUES[g['league']][2]]
        teams = bool(g.get('home'))
        a, b = (names(g['home']), names(g['away'])) if teams else (set(), set())
        event = {w for w in c.norm(g['title']).split() if len(w) > 3 and w not in ('grand', 'prix', 'night', 'fight')}
        found = {}

        def add(ch, score, why):
            if ch['key'] not in found or found[ch['key']][0] < score:
                found[ch['key']] = (score, ch, why)

        # 1. your guide: a show around kick-off that names both teams, or the event
        kick = g['start'] - self.shift
        for i in range(bisect.bisect_left(self.starts, kick - 6000), bisect.bisect_right(self.starts, kick + 3600)):
            p = self.shows[i]
            if p['stop'] < kick + 900:
                continue
            t, d, repeat = self._text(i)
            if repeat:
                continue
            if teams:
                score = score_text(t, d, a, b, league)
            else:
                score = 90 if _any(t, league) and _any(t + d, event) else 70 if _any(t, league) else 0
            if score:
                for ch in self.by_eid[p['eid']]:
                    add(ch, score, p['title'])

        # 2. the channel's own name ("NBA 03: Lakers @ Celtics"), 3. a network the feed names
        if self.names is None:
            self.names = []
            for n, ch in enumerate(self.shown):
                self.names.append(_pad(ch['name'].replace('@', ' at ').replace('+', ' plus ')))
                if n % 200 == 199:
                    time.sleep(.002)
        nets = {c.base_name(n) for n in g['nets']} - {''}
        for ch, n in zip(self.shown, self.names):
            if teams and _any(n, a) and _any(n, b):
                add(ch, 95, ch['name'])
            elif ch['base'] in nets and c.country(ch['tvg_id']) in ('', 'us', 'ca'):      # the feed names American networks
                add(ch, 50, ch['name'])

        # 4. the channel you picked yourself always leads
        for key in (self.user['picks'].get(g['id']), self.user['picks'].get(g['league'])):
            ch = next((x for x in self.shown if x['key'] == key), None) if key else None
            if ch:
                add(ch, 200, ch['name'])
        return sorted(found.values(), key=lambda x: (45 * store.off(x[1]['key']) - x[0], -c.quality(x[1]['name']), x[1]['idx']))[:limit]


def channels(g, limit=40):
    return Matcher([g]).channels(g, limit)


# ---- a card for each game ---------------------------------------------------

def card_path(g):
    return c.profile('cards', '%s-%s.jpg' % (g['home']['id'].replace(':', '_'), g['away']['id'].replace(':', '_')))


def art(g):
    """A drawn card when there is one, else the home side's logo."""
    if not g.get('home'):
        return c.path('resources', 'media', 'sports.png'), ''
    card = card_path(g)
    return g['home']['logo'] or c.path('resources', 'media', 'sports.png'), card if os.path.exists(card) else ''


def draw_cards(found, limit=12):
    """Two logos over the two team colours. Needs Pillow; returns how many were drawn."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return 0
    import io
    os.makedirs(c.profile('cards'), exist_ok=True)
    done = 0
    for g in found:
        if done >= limit:
            break
        if not g.get('home') or not g['home']['logo'] or not g['away']['logo'] or os.path.exists(card_path(g)):
            continue
        try:
            img = Image.new('RGB', (640, 360), (18, 20, 26))
            pen = ImageDraw.Draw(img)
            for side, shape in (('home', [(0, 0), (380, 0), (260, 360), (0, 360)]), ('away', [(386, 0), (640, 0), (640, 360), (266, 360)])):
                pen.polygon(shape, fill=_shade(g[side]['color']))
            for side, x in (('home', 160), ('away', 480)):
                logo = Image.open(io.BytesIO(c.get(g[side]['logo'], timeout=10))).convert('RGBA')
                logo.thumbnail((190, 190))
                img.paste(logo, (x - logo.width // 2, 180 - logo.height // 2), logo)
            img.save(card_path(g) + '.part', 'JPEG', quality=88)
            os.replace(card_path(g) + '.part', card_path(g))
            done += 1
        except Exception as e:
            c.warn('card for %s: %r' % (g['id'], e))
    return done


def _shade(color):
    try:
        rgb = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
    except (ValueError, TypeError):
        rgb = [60, 66, 80]
    return tuple(int(v * 0.5 + 14) for v in rgb)
