# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Games (ESPN's public scoreboard) and which of your channels show each one.
After SportsFeeds.kt and SportsMatcher.kt from Nuvio + IPTV Mobile 1.1.0 (GPL-3.0)."""
import calendar
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from resources.lib import common as c
from resources.lib import store
from resources.lib.leagues import DEFAULT, LEAGUES, NOT_LIVE, TEAMS

API = 'https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s'
_BITS = re.compile(r'^(fc|afc|cf|sc|ac|ss|ssc|as|rc|cd|ca|sv|vfb|vfl|tsg|1 fc) | (fc|afc|cf|sc)$')
_OFF = re.compile(r'POSTPONED|CANCEL|SUSPENDED|FORFEIT|ABANDON')


def followed():
    mine = store.user()['leagues']
    return [x for x in (DEFAULT if mine is None else mine) if x in LEAGUES]


def league_name(lid):
    return LEAGUES[lid][1 if c.arabic() else 0]


def team_name(team):
    known = TEAMS.get(c.norm(team['name']).strip())
    return known[0] if known and c.arabic() else team['name']


def title(g):
    if not g.get('home'):
        return g['title']
    return '%s × %s' % (team_name(g['home']), team_name(g['away']))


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
    return 900 if day in (0, 1) else 6 * 3600


def games(leagues=None, back=1, ahead=2):
    """Games from [back] days ago to [ahead] days from now. The feed answers HTTP 400 to a range of days, so
    each league is asked a day at a time and every day is kept for as long as it can still be right."""
    leagues = leagues or followed()
    now = time.time()
    days = _days(back, ahead)
    cache = {k: v for k, v in c.read_json('sports.json', {}).items() if now - v['at'] < 3 * 86400 and '|' in k}
    due = []
    for lid in leagues:
        for n, day in days:
            old = cache.get('%s|%s' % (lid, day))
            if not old or now - old['at'] > _keep(n, old, now):
                due.append((lid, day))
    errors = {}

    def load(job):
        lid, day = job
        try:
            # no made-up browser name: ESPN turns away what claims to be Chrome and does not connect like it
            return job, parse(lid, c.get_json(API % (lid, day), {'User-Agent': 'ABLive/1.0 (Kodi)', 'Accept': 'application/json'}, 12))
        except Exception as e:
            errors.setdefault(repr(e), []).append(lid)
            return job, None

    if due:
        with ThreadPoolExecutor(8) as pool:
            for (lid, day), found in pool.map(load, due):
                key = '%s|%s' % (lid, day)
                if found is not None:
                    cache[key] = {'at': now, 'games': found}
                else:                       # what was there stays, and it is asked again in two minutes
                    cache[key] = {'at': now, 'games': (cache.get(key) or {}).get('games', []), 'failed': True}
        c.write_json('sports.json', cache)
        for text, hit in errors.items():
            c.warn('scores: %s for %d of %d requests (%s)' % (text, len(hit), len(due), ', '.join(sorted(set(hit))[:4])))
    out = {}
    for lid in leagues:
        for _n, day in days:
            for g in (cache.get('%s|%s' % (lid, day)) or {}).get('games', []):
                out[g['id']] = g
    return sorted(out.values(), key=lambda g: (g['start'], g['league']))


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


def channels(g, limit=40):
    """[(score, channel, why)], best first."""
    shift = store.shift_seconds()
    league = [c.norm(w).strip() for w in LEAGUES[g['league']][2]]
    teams = bool(g.get('home'))
    a, b = (names(g['home']), names(g['away'])) if teams else (set(), set())
    event = {w for w in c.norm(g['title']).split() if len(w) > 3 and w not in ('grand', 'prix', 'night', 'fight')}
    found = {}

    def add(ch, score, why):
        if ch['key'] not in found or found[ch['key']][0] < score:
            found[ch['key']] = (score, ch, why)

    from resources.lib.views import visible
    user = store.user()
    shown = visible(user=user)
    by_eid = {}
    for ch in shown:
        if ch['eid']:
            by_eid.setdefault(ch['eid'], []).append(ch)

    # 1. your guide: a show around kick-off that names both teams, or the event
    for p in store.rows('SELECT * FROM epg WHERE start BETWEEN ? AND ? AND stop>=?',
                        (g['start'] - 6000 - shift, g['start'] + 3600 - shift, g['start'] + 900 - shift)):
        if p['eid'] not in by_eid:
            continue
        t, d = _pad('%s %s' % (p['title'], p['sub'])), _pad(p['descr'])
        if _any(t, NOT_LIVE):
            continue
        if teams:
            score = score_text(t, d, a, b, league)
        else:
            score = 90 if _any(t, league) and _any(t + d, event) else 70 if _any(t, league) else 0
        if score:
            for ch in by_eid[p['eid']]:
                add(ch, score, p['title'])

    # 2. the channel's own name ("NBA 03: Lakers @ Celtics"), 3. a network the feed names
    nets = {c.base_name(n) for n in g['nets']} - {''}
    for ch in shown:
        n = _pad(ch['name'].replace('@', ' at ').replace('+', ' plus '))
        if teams and _any(n, a) and _any(n, b):
            add(ch, 95, ch['name'])
        elif ch['base'] in nets:
            add(ch, 50, ch['name'])

    # 4. the channel you picked yourself always leads
    for key in (user['picks'].get(g['id']), user['picks'].get(g['league'])):
        ch = next((x for x in shown if x['key'] == key), None)
        if ch:
            add(ch, 200, ch['name'])
    return sorted(found.values(), key=lambda x: (-x[0], -c.quality(x[1]['name']), x[1]['idx']))[:limit]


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
