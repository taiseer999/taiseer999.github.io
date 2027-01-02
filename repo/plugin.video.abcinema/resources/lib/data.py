# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything the app shows comes from the build: a list is read from the add-on it belongs to (TMDb Helper for
almost all of them), through Kodi, exactly as a widget of the skin reads it. There is no catalogue of its own here."""
import collections
import json
import re
import struct
import threading
import time
from urllib.parse import parse_qsl, unquote, urlencode

import xbmc
import xbmcvfs

from resources.lib import af3_hub, common as c

HELPER = 'plugin.video.themoviedb.helper'
FIELDS = ['title', 'originaltitle', 'year', 'premiered', 'firstaired', 'plot', 'tagline', 'genre', 'rating', 'mpaa', 'duration', 'runtime', 'director',
          'writer', 'studio', 'country', 'trailer', 'season', 'episode', 'showtitle', 'playcount', 'resume', 'art', 'uniqueid', 'imdbnumber', 'file',
          'customproperties', 'lastplayed', 'userrating']
# key, TMDb Helper's property, its name in the ratings menu of Arctic Fuse 3, picture there, name and colour where there is no picture, text around it
SCORES = (('imdb', 'imdb_rating', 'IMDb_Rating', 'imdb', 'IMDb', 'FFF5C518', '%s'), ('trakt', 'trakt_rating', 'Trakt_Rating', 'trakt', 'Trakt', 'FFFF6B70', '%s'),
          ('mc', 'metacritic_rating', 'MetaCritic_Rating', 'metacritic', 'Metacritic', 'FF66CC66', '%s%%'), ('oscar', 'oscar_wins', 'Oscar_Wins', 'oscars', 'Oscar', 'FFE0B968', 'x%s'),
          ('tmdb', 'tmdb_rating', 'TMDb_Rating', 'tmdb', 'TMDb', 'FF7ED0E8', '%s'), ('rt', 'rottentomatoes_rating', 'RottenTomatoes_Rating', 'rtfresh', 'Rotten', 'FFFA6E5A', '%s%%'),
          ('pop', 'rottentomatoes_usermeter', 'RottenTomatoes_UserMeter', 'popcorn', 'Popcorn', 'FFFFB74D', '%s%%'), ('mdb', 'mdblist_rating', 'MDBList_Rating', 'mdblist', 'MDBList', 'FF6FA8E0', '%s%%'),
          ('lb', 'letterboxd_rating', 'Letterboxd_Rating', 'letterboxd', 'Letterboxd', 'FF7FD28B', '%s'), ('mal', 'myanimelist_rating', 'MyAnimeList_Rating', 'mal', 'MAL', 'FF7C9BE8', '%s'),
          ('kodi', '', 'Rating', 'kodi', 'Kodi', 'FF5BB8E0', '%s'), ('user', '', 'UserRating', 'user', 'User', 'FFF5B942', '%s'))
ASKED = 2                                    # goes up when more ratings are read, so that what was kept is asked for again
_FIELDS_OK = collections.deque(maxlen=1)
_TAGS = re.compile(r'\[/?(?:B|I|CR|UPPERCASE|LOWERCASE|CAPITALIZE|LIGHT|COLOR[^\]]*)\]', re.I)
_GENERAL = re.compile(r'/addons/[^/]+/+(?:resources/)?(?:fanart|icon)\.(?:jpg|png)$')        # an add-on's own picture, the same for everything in it
_TILES = {}
_SIZE = re.compile(r'(image\.tmdb\.org/t/p/)[^/]+/')


def plain(text):
    return ' '.join(_TAGS.sub(' ', text or '').split())


def helper(info, **kw):
    """The address of a list of TMDb Helper."""
    return 'plugin://%s/?%s' % (HELPER, urlencode([('info', info)] + [(k, v) for k, v in kw.items() if v not in (None, '')]))


def query(path):
    return dict(parse_qsl(path.partition('?')[2], keep_blank_values=True))


def without(path, *names):
    """The address without some of its parameters, the others untouched."""
    head, mark, tail = path.partition('?')
    return head + mark + '&'.join(x for x in tail.split('&') if x and x.partition('=')[0] not in names)


def rpc(method, **params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    if 'error' in reply:
        raise OSError('%s: %s' % (method, reply['error'].get('message')))
    return reply.get('result')


def tile(value):
    """(the picture of a folder, True when it is a finished wide card and not a mark to put on one). The build's are
    in Arctic Fuse 3 and are named as the running skin's: under another skin they are taken from where they are."""
    path = picture(value)
    if not path:
        return '', False
    if path not in _TILES:
        here = path
        if path.startswith('special://skin/') and not xbmcvfs.exists(path):
            here = 'special://home/addons/%s/%s' % (af3_hub.SKIN, path[15:])
        wide = False
        if '://' not in here or here.startswith('special://'):
            try:
                with open(xbmcvfs.translatePath(here), 'rb') as f:
                    head = f.read(26)
                if head[:8] == b'\x89PNG\r\n\x1a\n':
                    w, h = struct.unpack('>II', head[16:24])
                    wide = w > h * 1.5
                else:
                    wide = head[:2] == b'\xff\xd8'        # the build's cards that are photos are all wide
            except OSError:
                here = ''
        _TILES[path] = here, wide
    return _TILES[path]


def picture(value, width=None):
    """A picture's own address out of Kodi's image://...; TMDb pictures in the size that is needed."""
    if not value:
        return ''
    if value.startswith('image://'):
        value = unquote(value[8:].rstrip('/'))
    if value.startswith('Default') or value.endswith(('/default.png', 'nextpage.png')) or _GENERAL.search(value):
        return ''
    return _SIZE.sub(r'\g<1>%s/' % width, value) if width else value


def whole(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def number(v):
    """An id, or '' for none: a title that TMDb Helper could not place comes with the word None."""
    return str(v) if str(v).isdigit() else ''


def item(raw):
    """One row of a list in the app's own words."""
    p = raw.get('customproperties') or {}
    uid, path = raw.get('uniqueid') or {}, raw.get('file') or ''
    q = query(path) if path.startswith('plugin://%s/' % HELPER) else {}
    art = raw.get('art') or {}

    def pic(*names):
        return next((art[n] for n in names if art.get(n)), '')
    kind = raw.get('type') or ''
    tt = p.get('tmdb_type') or p.get('item.tmdb_type') or q.get('tmdb_type') or ''
    if tt == 'person' or q.get('info') in ('credits_in_both', 'stars_in_both'):
        kind = 'person'
    elif kind not in ('movie', 'tvshow', 'season', 'episode'):
        if q.get('info') in ('seasons', 'flatseasons') or (q.get('info') == 'details' and tt == 'tv' and not q.get('episode')):
            kind = 'tvshow'
        elif q.get('info') in ('play', 'details') and tt == 'movie':
            kind = 'movie'
        elif q.get('info') in ('play', 'details') and q.get('episode'):
            kind = 'episode'
        else:
            kind = 'folder' if raw.get('filetype') == 'directory' else 'video'
    season, episode = whole(raw.get('season'), -1), whole(raw.get('episode'), -1)
    if kind == 'episode':
        tmdb = uid.get('tvshow.tmdb') or p.get('tvshow.tmdb_id') or q.get('tmdb_id')
        season = season if season >= 0 else whole(q.get('season'), -1)
        episode = episode if episode >= 0 else whole(q.get('episode'), -1)
    elif kind == 'season':
        tmdb = uid.get('tvshow.tmdb') or p.get('tvshow.tmdb_id') or q.get('tmdb_id')
    else:
        tmdb = uid.get('tmdb') or p.get('tmdb_id') or (q.get('tmdb_id') if kind != 'folder' else '')
    imdb = uid.get('imdb') or p.get('imdb_id') or (raw.get('imdbnumber') if str(raw.get('imdbnumber')).startswith('tt') else '')
    resume = raw.get('resume') or {}
    total = resume.get('total') or whole(raw.get('runtime')) or whole(raw.get('duration'))
    at = resume.get('position') or 0
    if not at and p.get('ResumeTime'):
        at, total = float(p['ResumeTime']), float(p.get('TotalTime') or total or 0)
    label = plain(raw.get('title') if kind in ('movie', 'tvshow', 'episode') and raw.get('title') else raw.get('label') or raw.get('title'))
    first = raw.get('premiered') or raw.get('firstaired') or p.get('premiered') or ''
    fan = pic('fanart', 'tvshow.fanart', 'fanart1')
    thumb = pic('thumb', 'landscape') if kind == 'episode' else ''
    still = picture(thumb, 'w780') if thumb and picture(thumb) != picture(pic('poster', 'tvshow.poster')) else ''
    return {
        'kind': kind, 'name': label or plain(raw.get('label')), 'path': path, 'dir': raw.get('filetype') == 'directory',
        'tmdb': number(tmdb), 'imdb': str(imdb or '') if str(imdb or '').startswith('tt') else '', 'set': number(p.get('set.tmdb_id')), 'show': plain(raw.get('showtitle')), 'season': season, 'episode': episode,
        'year': whole(raw.get('year')) or whole(first[:4]), 'date': first[:10], 'plot': plain(raw.get('plot')), 'original': plain(raw.get('originaltitle')),
        'genres': [plain(g) for g in raw.get('genre') or []], 'mpaa': (raw.get('mpaa') or '').replace('Rated ', '').strip(),
        'rating': round(raw.get('rating') or 0, 1), 'length': whole(raw.get('runtime')) or whole(raw.get('duration')), 'at': at, 'total': total or 0,
        'seen': whole(raw.get('playcount')) > 0, 'played': raw.get('lastplayed') or '',
        'directors': raw.get('director') or [], 'writers': raw.get('writer') or [], 'studios': raw.get('studio') or [], 'countries': raw.get('country') or [],
        'trailer': raw.get('trailer') or '', 'seasons': whole(p.get('totalseasons')), 'status': p.get('status') or '', 'role': plain(p.get('role') or raw.get('label2')),
        'air': p.get('air_time') or '', 'stacked': p.get('stacked_episodes') or '', 'stacked_titles': p.get('stacked_titles') or '',
        'poster': picture(pic('poster', 'tvshow.poster'), 'w500') or (picture(pic('thumb', 'icon'), 'w500') if kind == 'person' else ''),
        'fanart': picture(fan, 'w1280'), 'card': still or picture(fan, 'w780') or picture(pic('landscape', 'tvshow.landscape'), 'w780'),
        'logo': picture(pic('clearlogo', 'tvshow.clearlogo'), 'w500'), 'icon': picture(pic('icon', 'thumb', 'poster')),
        'scores': scores_of(raw, p),
    }


def scores_of(raw, p):
    got = {s[0]: str(p[s[1]]).rstrip('%') for s in SCORES if s[1] and str(p.get(s[1]) or '0').rstrip('%') not in ('0', '0.0')}
    got.update({k: str(p[name]) for k, name in (('top', 'top250'), ('rt_image', 'rottentomatoes_image')) if p.get(name)})
    if whole(raw.get('userrating')):
        got['user'] = '%d.0' % whole(raw['userrating'])
    return got


def scores_order(movie):
    """The ratings in the order of the user's ratings menu in Arctic Fuse 3, all of them."""
    menu = af3_hub.read('skinvariables-shortcut-ratings%s.json' % ('movies' if movie else 'tvshows'))[0] or []
    place = {str(m.get('path')).lower(): n for n, m in enumerate(menu) if isinstance(m, dict)}
    return sorted(SCORES, key=lambda s: place.get(s[2].lower(), 99))


def ratings(it, order):
    """[(key, picture, name, colour, text)] of the ratings a title has."""
    have, out = dict(it.get('scores') or {}), []
    if it.get('rating'):                        # what Kodi itself shows; TMDb Helper puts TMDb's there
        own = '%.1f' % it['rating']
        if have.setdefault('tmdb', own) != own:
            have['kodi'] = own
    for k, _p, _menu, pic, name, colour, text in order:
        v = have.get(k)
        if not v:
            continue
        n = whole(v)
        if k == 'rt':
            pic = {'certified': 'certified', 'fresh': 'rtfresh', 'rotten': 'rtrotten'}.get(str(have.get('rt_image')).lower()) or ('certified' if n > 74 else 'rtfresh' if n > 59 else 'rtrotten')
        elif k == 'pop' and n < 60:
            pic = 'popcorn_spilt'
        out.append((k, pic, name, colour, text % v + ('  #%s' % have['top'] if k == 'imdb' and have.get('top') else '')))
    return out


def listing(path, limit=0):
    """(items, address of the next page or '') of any list in Kodi."""
    params = {'directory': path, 'media': 'video', 'properties': FIELDS}
    try:
        rows = rpc('Files.GetDirectory', **params).get('files') or []
        _FIELDS_OK.append(1)
    except OSError:
        if _FIELDS_OK:                      # the list itself failed
            raise
        params['properties'] = [f for f in FIELDS if f != 'customproperties']       # or a Kodi that does not know that field
        rows = rpc('Files.GetDirectory', **params).get('files') or []
    out, more = [], ''
    for raw in rows:
        p, path_ = raw.get('customproperties') or {}, raw.get('file') or ''
        if (p.get('specialsort') or raw.get('specialsort')) == 'bottom' or ('page=' in path_ and raw.get('filetype') == 'directory' and 'nextpage' in str(raw.get('art'))):
            more = path_ if 'page=' in path_ else more
            continue
        if raw.get('label') in ('..', ''):
            continue
        out.append(item(raw))
    return (out[:limit] if limit else out), more


# ---- details, kept so that a title is asked for once ------------------------------

_KEPT, _LOCK = {}, threading.Lock()
KEEP = 900


KINDS = ('movie', 'tvshow', 'season', 'episode')


def wants(it):
    """Something is still to be learned about it: its details, or first its number at TMDb."""
    return not known(it) if key(it) else it['kind'] in KINDS and not it.get('sought')


def identify(it):
    """Finds the number of a title that came without one, by its name and year. A doubtful match is none."""
    if key(it) or it['kind'] not in KINDS or it.get('sought'):
        return key(it)
    it['sought'], it['tmdb'] = 1, ''
    movie = it['kind'] == 'movie'
    name = it['name'] if it['kind'] in ('movie', 'tvshow') else it['show']
    if not name or not c.has(HELPER):
        return ''

    def same_name(a):
        return re.sub(r'[\W_]+', '', (a or '').casefold())
    year = it['year'] if it['kind'] in ('movie', 'tvshow') else 0
    for r in listing(helper('search', tmdb_type='movie' if movie else 'tv', query=name), 20)[0]:
        if number(r['tmdb']) and same_name(name) in (same_name(r['name']), same_name(r['original'])) and (not year or not r['year'] or abs(r['year'] - year) < 2):
            it['tmdb'] = r['tmdb']
            break
    return key(it)


def key(it):
    k = it['kind']
    if not number(it['tmdb']) or k not in KINDS:
        return ''
    return 'movie/%s' % it['tmdb'] if k == 'movie' else 'tv/%s' % it['tmdb']


def remember():
    """What was learned before, from disk. Details older than three days are asked for again."""
    with _LOCK:
        if not _KEPT:
            now = time.time()
            _KEPT.update({k: v for k, v in c.read_json('details.json', {}).items() if now - v.get('kept', 0) < 3 * 86400})


def store():
    with _LOCK:
        data = dict(sorted(_KEPT.items(), key=lambda kv: -kv[1].get('kept', 0))[:KEEP])
    if data:
        c.write_json('details.json', data)


def known(it):
    return _KEPT.get(key(it))


def details(it, scores=False):
    """Logo, age rating, genres, people and so on of a title; of the series for an episode."""
    k = identify(it)
    if not k:
        return None
    have = _KEPT.get(k)
    if have and (have.get('scored') == ASKED or not scores):
        return have
    kind, tmdb = k.split('/')
    rows, _more = listing(helper('details', tmdb_type=kind, tmdb_id=tmdb, ratings='true' if scores else None))
    got = next((r for r in rows if r['kind'] in ('movie', 'tvshow')), None)
    if got:
        got.update(kept=time.time(), scored=ASKED if scores else 0)
        with _LOCK:
            _KEPT[k] = got
    return got or have


def full(it):
    """An item with the gaps filled from its details."""
    d = known(it)
    if not d:
        return it
    out = dict(it)
    for k in ('logo', 'genres', 'mpaa', 'directors', 'writers', 'seasons', 'status', 'imdb'):
        out[k] = it.get(k) or d.get(k)
    for k in ('fanart', 'poster', 'plot', 'year'):
        out[k] = out.get(k) or d.get(k)
    if it['kind'] in ('movie', 'tvshow'):
        for k in ('length', 'studios', 'countries', 'original', 'trailer', 'date', 'rating'):
            out[k] = it.get(k) or d.get(k)
    out['scores'] = dict(d.get('scores') or {}, **(it.get('scores') or {}))
    return out


def imdb_score(it):
    s = it.get('scores') or {}
    if s.get('imdb'):
        return 'IMDb', 'FFF5C518', s['imdb']
    if it.get('rating'):
        return 'TMDb', 'FF7ED0E8', '%.1f' % it['rating']
    return None


# ---- the user's own lists -----------------------------------------------------------

def library_going():
    """What was started and not finished in Kodi's own library."""
    out = []
    going = {'field': 'inprogress', 'operator': 'true', 'value': ''}
    for method, name, kind, more in (('VideoLibrary.GetMovies', 'movies', 'movie', []), ('VideoLibrary.GetEpisodes', 'episodes', 'episode', ['showtitle', 'season', 'episode'])):
        fields = ['title', 'plot', 'art', 'resume', 'runtime', 'file', 'lastplayed', 'uniqueid', 'rating', 'playcount'] + more + (['year', 'genre', 'mpaa'] if kind == 'movie' else ['firstaired'])
        try:
            for raw in rpc(method, filter=going, properties=fields, limits={'start': 0, 'end': 15}, sort={'method': 'lastplayed', 'order': 'descending'}).get(name) or []:
                raw.update(type=kind, filetype='file')
                out.append(item(raw))
        except OSError as e:
            c.warn(e)
    return out


def same(it):
    return (it['kind'], it['tmdb'] or it['name'], it['season'], it['episode']) if it['kind'] == 'episode' else (it['kind'], it['tmdb'] or it['name'])


def continue_watching(stamp=''):
    """One row from Trakt's progress (through TMDb Helper) and Kodi's library, the latest first where it is known."""
    lists, out, seen = [library_going()], [], set()
    for path in (helper('trakt_ondeck', tmdb_type='tv', widget='true', reload=stamp), helper('trakt_inprogress', tmdb_type='movie', widget='true', reload=stamp)):
        try:
            lists.append(listing(path, 20)[0])
        except OSError as e:
            c.warn('continue watching: %s' % e)
    for n in range(max(len(x) for x in lists)):
        for rows in lists:
            if n < len(rows) and rows[n]['kind'] in ('movie', 'episode') and same(rows[n]) not in seen:
                seen.add(same(rows[n]))
                out.append(rows[n])
    dated = [x for x in out if x['played']]
    if len(dated) == len(out):
        out.sort(key=lambda x: x['played'], reverse=True)
    return out[:30]


FRESH = {}                                  # series the user follows: the episodes of the last week that are still to be seen


def coming(start, days):
    """The episodes of the user's series from so many days on: Trakt's calendar, or the Kodi library's."""
    for info in ('trakt_calendar', 'library_nextaired'):
        try:
            got = [x for x in listing(helper(info, tmdb_type='tv', startdate=start, days=days))[0] if x['date']]
        except OSError as e:
            c.log('calendar: %s' % e)
            continue
        if got:
            return got
    return []


def read_fresh():
    now, got = c.today(), {}
    for x in coming(-7, 8):
        if number(x['tmdb']) and x['date'] <= now and not x['seen']:
            got.setdefault(x['tmdb'], set()).add((x['season'], x['episode']))
    FRESH.clear()
    FRESH.update(got)


def is_new(it):
    """A series with an episode of the last week that was not seen yet, or that episode."""
    have = FRESH.get(it['tmdb'])
    if not have or it['seen'] or it['kind'] not in ('tvshow', 'episode'):
        return False
    return it['kind'] == 'tvshow' or (it['season'], it['episode']) in have


def _mark(it):
    """How far a title was watched, in hundredths: what has changed when somebody went on with it."""
    return int(it['at'] * 100 / it['total']) if it['at'] and it['total'] else 0


def remove(it):
    gone = c.read_json('removed.json', {})
    gone[repr(same(it))] = [_mark(it), int(time.time())]
    c.write_json('removed.json', dict(sorted(gone.items(), key=lambda kv: -kv[1][1])[:200]))


def without_removed(items):
    """Those that were not taken out of Continue Watching, or were watched on since. Trakt and Kodi keep their progress."""
    gone = c.read_json('removed.json', {})
    return [x for x in items if repr(same(x)) not in gone or abs(_mark(x) - gone[repr(same(x))][0]) > 2]
