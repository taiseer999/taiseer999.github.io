# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""A game in detail, from ESPN's public summary: events, statistics, line-ups, form, table, meetings, chances.
Field by field after SportsExtras.kt from Nuvio + IPTV 1.2.0 (GPL-3.0)."""
import re

from resources.lib import common as c, sports

API = 'https://site.api.espn.com/apis/site/v2/sports/%s/summary?event=%s'
STATS = {'soccer': ('possessionPct', 'totalShots', 'shotsOnTarget', 'wonCorners', 'foulsCommitted', 'offsides', 'yellowCards', 'redCards', 'saves', 'passPct'),
         'basketball': ('fieldGoalPct', 'threePointFieldGoalPct', 'freeThrowPct', 'totalRebounds', 'assists', 'turnovers', 'steals', 'blocks'),
         'football': ('totalYards', 'netPassingYards', 'rushingYards', 'firstDowns', 'turnovers', 'possessionTime', 'thirdDownEff'),
         'hockey': ('shotsTotal', 'powerPlayGoals', 'hits', 'blockedShots', 'faceoffPercent')}
STAT_AR = {'possessionPct': 'الاستحواذ', 'totalShots': 'التسديدات', 'shotsOnTarget': 'على المرمى', 'wonCorners': 'الركنيات', 'foulsCommitted': 'الأخطاء',
           'offsides': 'التسلل', 'yellowCards': 'البطاقات الصفراء', 'redCards': 'البطاقات الحمراء', 'saves': 'التصديات', 'passPct': 'دقة التمرير'}
_MISSED = re.compile(r'miss|saved|disallow|cancel', re.I)


def _l(x):
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def _d(x):
    return x if isinstance(x, dict) else {}


def fetch(g):
    """{'events', 'stats', 'lineups', 'form', 'meetings', 'table', 'chance', 'venue', 'referee'}; parts the feed lacks are left out."""
    if not g.get('home'):
        return {}
    root = c.get_json(API % (g['league'], g['id']), {'User-Agent': 'ABLive/1.0 (Kodi)', 'Accept': 'application/json'}, 12)
    out = {}
    for name, part in (('events', _events), ('stats', _stats), ('lineups', _lineups), ('form', _form), ('meetings', _meetings), ('table', _table), ('chance', _chance)):
        try:
            found = part(root, g)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
            c.warn('%s of %s: %r' % (name, g['id'], e))
            continue
        if found:
            out[name] = found
    info = _d(root.get('gameInfo'))
    out['venue'] = _d(info.get('venue')).get('fullName') or g.get('venue') or ''
    refs = _l(info.get('officials'))
    out['referee'] = refs[0].get('displayName') or '' if refs else ''
    return out


def _side(g, team_id):
    for side in ('home', 'away'):
        if g[side]['id'].split(':')[-1] == str(team_id):
            return side
    return ''


def _name(g, team):
    side = _side(g, _d(team).get('id'))
    return sports.team_name(g[side]) if side else sports.team_name({'name': _d(team).get('displayName') or _d(team).get('shortDisplayName') or _d(team).get('abbreviation') or ''})


def _events(root, g):
    out = []
    for k in _l(root.get('keyEvents')):
        kind = _d(k.get('type'))
        words = ('%s %s' % (kind.get('type') or '', kind.get('text') or '')).lower()
        what = ('' if 'delay' in words else 'break' if re.search(r'half ?time|start-2nd|full.?time|end-regular', words) else 'sub' if 'substitution' in words else 'red' if re.search(r'red.card', words)
                else 'yellow' if re.search(r'yellow.card', words) else 'goal' if (k.get('scoringPlay') or 'goal' in words or 'try' in words) and not _MISSED.search(words) else '')
        if not what:
            continue
        people = [_d(p.get('athlete')).get('displayName') or '' for p in _l(k.get('participants'))]
        people = [p for p in people if p]
        side = _side(g, _d(k.get('team')).get('id')) if k.get('team') else ''
        text = people[0] if people else k.get('shortText') or kind.get('text') or ''
        if what == 'break':
            text = c.T(30431 if re.search('half ?time', words) else 30432 if '2nd' in words else 30128)
        elif what == 'goal' and len(people) > 1 and 'own' not in words:
            text += '  (%s)' % people[1]
        elif what == 'sub' and len(people) > 1:
            text = '%s ← %s' % (people[0], people[1])
        out.append({'t': _d(k.get('clock')).get('displayValue') or '', 'kind': what, 'side': side, 'text': text})
    if not out:                                 # basketball, hockey, American football
        for p in _l(root.get('scoringPlays')) or [x for x in _l(root.get('plays')) if x.get('scoringPlay')][-14:]:
            out.append({'t': _d(p.get('clock')).get('displayValue') or '', 'kind': 'goal', 'side': _side(g, _d(p.get('team')).get('id')), 'text': p.get('text') or ''})
    return out


def _stats(root, g):
    teams = _l(_d(root.get('boxscore')).get('teams'))
    if len(teams) != 2:
        return []
    flat = {}
    for t in teams:
        side = t.get('homeAway') or _side(g, _d(t.get('team')).get('id'))
        rows = {}
        for o in _l(t.get('statistics')):
            for s in _l(o.get('stats')) or [o]:
                if s.get('name') and s.get('displayValue') is not None:
                    rows.setdefault(s['name'], (s.get('label') or s.get('displayName') or s['name'], str(s['displayValue'])))
        flat[side] = rows
    h, a = flat.get('home') or {}, flat.get('away') or {}
    keys = [k for k in STATS.get(g['league'].split('/')[0], ()) if k in h and k in a]
    if len(keys) < 4:
        keys += [k for k in h if k in a and k not in keys][:8 - len(keys)]
    pct = lambda k, v: v + '%' if k.lower().endswith('pct') and '%' not in v else v
    if g['league'].startswith('soccer'):        # football's shares come as 0.87 or 54.2
        pct = lambda k, v: '%d%%' % round(float(v) * (100 if float(v) <= 1 else 1)) if k.endswith('Pct') and v.replace('.', '', 1).isdigit() else v
    return [(STAT_AR.get(k, h[k][0]) if c.arabic() else h[k][0].capitalize(), pct(k, h[k][1]), pct(k, a[k][1])) for k in keys[:9]]


def _lineups(root, g):
    out = []
    for r in _l(root.get('rosters')):
        men = ['%s  %s' % (p.get('jersey') or '', _d(p.get('athlete')).get('displayName') or '') for p in _l(r.get('roster')) if p.get('starter')]
        if len(men) >= 5:
            out.append({'side': r.get('homeAway') or _side(g, _d(r.get('team')).get('id')), 'name': _name(g, r.get('team')), 'formation': r.get('formation') or '', 'men': men})
    return sorted(out, key=lambda x: x['side'] != 'home')[:2]


def _form(root, g):
    out = {}
    for t in _l(root.get('lastFiveGames')) or _l(_d(root.get('boxscore')).get('form')):
        side = _side(g, _d(t.get('team')).get('id'))
        seen = [str(e.get('gameResult') or '')[:1].upper() for e in _l(t.get('events'))]
        seen = [x for x in seen if x in ('W', 'D', 'L')][:5]
        if side and seen:
            out[side] = seen[::-1]
    return out


def _meetings(root, g):
    out = []
    for t in _l(root.get('headToHeadGames'))[:1]:
        team = _d(t.get('team'))
        for e in _l(t.get('events'))[:5]:
            opp = _d(e.get('opponent'))
            home = str(e.get('homeTeamId')) == str(team.get('id'))
            first, second = (team, opp) if home else (opp, team)
            if e.get('homeTeamScore') is not None:
                out.append((str(e.get('gameDate') or '')[:10], '%s  %s - %s  %s' % (_name(g, first), e['homeTeamScore'], e.get('awayTeamScore'), _name(g, second))))
    return out


def _table(root, g):
    ours = {g[s]['id'].split(':')[-1] for s in ('home', 'away')}
    for group in _l(_d(root.get('standings')).get('groups')):
        rows = _l(_d(group.get('standings')).get('entries'))
        if not any(str(e.get('id')) in ours for e in rows):
            continue
        out = []
        for n, e in enumerate(rows):
            s = {}
            for x in _l(e.get('stats')):
                for k in (x.get('name'), x.get('type')):
                    if k:
                        s.setdefault(k, str(x.get('displayValue') or ''))
            team = e.get('team')
            name = sports.team_name({'name': team if isinstance(team, str) else _d(team).get('displayName') or ''})
            if 'points' in s and 'gamesPlayed' in s:
                line = '%s   %s   %s' % (s['gamesPlayed'], s.get('pointDifferential') or s.get('pointsDiff') or '', s['points'])
            else:
                line = '%s - %s' % (s.get('wins', ''), s.get('losses', ''))
            out.append({'pos': s.get('rank') or str(n + 1), 'name': name, 'line': line, 'mine': str(e.get('id')) in ours})
        return out
    return []


def _chance(root, g):
    """(home %, draw %, away %): the live win chance when there is one, else the forecast or the odds."""
    last = (_l(root.get('winprobability')) or [None])[-1]
    if last and last.get('homeWinPercentage') is not None:
        h, t = last['homeWinPercentage'] * 100, (last.get('tiePercentage') or 0) * 100
        return round(h), round(t), max(0, 100 - round(h) - round(t))
    p = _d(root.get('predictor'))
    h, a = _d(p.get('homeTeam')).get('gameProjection'), _d(p.get('awayTeam')).get('gameProjection')
    if h and a:
        return round(float(h)), max(0, 100 - round(float(h)) - round(float(a))), round(float(a))
    return None
