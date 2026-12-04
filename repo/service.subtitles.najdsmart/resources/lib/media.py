# -*- coding: utf-8 -*-
"""Collect info about the playing video (title, ids, season/episode, hash)."""
import json
import os
import re
import struct
import urllib.parse

import xbmc
import xbmcvfs

from .common import log


def _rpc(method, params):
    q = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    try:
        return json.loads(xbmc.executeJSONRPC(q)).get('result', {})
    except Exception:
        return {}


def os_hash(path):
    """OpenSubtitles hash (size + 64k head + 64k tail checksum)."""
    try:
        f = xbmcvfs.File(path)
        size = f.size()
        if not size or size < 65536 * 2:
            f.close()
            return None, size
        h = size
        head = f.readBytes(65536)
        f.seek(max(0, size - 65536), 0)
        tail = f.readBytes(65536)
        f.close()
        for chunk in (bytes(head), bytes(tail)):
            for (v,) in struct.iter_unpack('<q', chunk[:len(chunk) // 8 * 8]):
                h = (h + v) & 0xFFFFFFFFFFFFFFFF
        return '%016x' % h, size
    except Exception as e:
        log('hash failed: %s' % e)
        return None, 0


# '(?<!\d)…(?!\d)': a resolution like 1920x1080 is not season 20 episode 108
_SE_RE = re.compile(r'[Ss](\d{1,2})[ ._-]?[Ee](\d{1,3})|(?<![\dA-Za-z])(\d{1,2})x(\d{2,3})(?![\dpP])')
_YEAR_RE = re.compile(r'[\.\s\(\[_-]((?:19|20)\d{2})[\.\s\)\]_-]')


_RELEASE_RE = re.compile(r'(?i)\bS\d{1,2}\s*E\d{1,3}\b|\b(480|576|720|1080|2160)p\b|\bx26[45]\b|\bh\.?26[45]\b'
                         r'|\bblu-?ray\b|\bweb-?(dl|rip)\b|\bhdtv\b')


def guess_from_name(name):
    base = os.path.splitext(os.path.basename(urllib.parse.unquote(name)))[0]
    info = {'season': '', 'episode': '', 'year': '', 'title': ''}
    m = _SE_RE.search(base)
    if m:
        info['season'] = str(int(m.group(1) or m.group(3)))
        info['episode'] = str(int(m.group(2) or m.group(4)))
        info['title'] = re.sub(r'[._]', ' ', base[:m.start()]).strip(' -')
    y = _YEAR_RE.search(' ' + base + ' ')
    if y:
        info['year'] = y.group(1)
        if not info['title']:
            info['title'] = re.sub(r'[._]', ' ', (' ' + base)[:y.start()]).strip(' -([')
    if not info['title']:
        info['title'] = re.sub(r'[._]', ' ', re.split(
            r'[\.\s](?:480p|720p|1080p|2160p|4k|web|bluray|hdtv|x264|x265|hevc)', base, flags=re.I)[0]).strip()
    return info


_FAMILY = [
    ('bluray', ('bluray', 'blu', 'bdrip', 'brrip', 'bdremux', 'remux', 'bd25', 'bd50', 'uhdbd')),
    ('web', ('web', 'webdl', 'webrip', 'amzn', 'nf', 'dsnp', 'hmax', 'atvp', 'hulu', 'itunes', 'pcok', 'max')),
    ('hdtv', ('hdtv', 'pdtv', 'tvrip')),
    ('dvd', ('dvd', 'dvdrip', 'dvd5', 'dvd9')),
]


def release_family(name):
    """bluray / web / hdtv / dvd — releases of the same family share timing far more often."""
    toks = release_tokens(name)
    joined = re.sub(r'[^a-z0-9]', '', (name or '').lower())
    for fam, words in _FAMILY:
        if toks & set(words) or any(w in joined for w in ('webdl', 'webrip', 'bluray', 'bdremux') if w in words):
            return fam
    return ''


# Piers edition: which cut a release is. Different cuts have different timelines, so a
# Director's Cut subtitle must never time a Theatrical Cut video (and the other way round).
_EDITIONS = [
    ('directors', r"director'?s?[ ._-]*cut|\bdirectors\b|\bdir[ ._-]?cut\b"),
    ('extended', r'\bextended\b|\bext[ ._-]?cut\b|\bextended[ ._-]?edition\b'),
    ('unrated', r'\bunrated\b|\buncut\b|\buncensored\b'),
    ('final', r'\bfinal[ ._-]?cut\b'),
    ('ultimate', r'\bultimate[ ._-]?(?:cut|edition)\b'),
    ('special', r'\bspecial[ ._-]?edition\b'),
    ('theatrical', r'\btheatrical\b|\btheatrical[ ._-]?cut\b'),
]


def release_edition(name):
    """'directors' / 'extended' / 'unrated' / ... / 'theatrical'. A name that says nothing
    is the ordinary (theatrical) cut, which is what almost every release is."""
    base = os.path.basename(urllib.parse.unquote(name or '')).lower()
    base = re.sub(r'\.(mkv|mp4|avi|m4v|ts|m2ts|webm|mov|wmv|srt|ass|ssa|sub|vtt|zip|rar)$', '', base)
    base = re.sub(r'[._]', ' ', base)
    # 'DC' alone is a cut only after the year ('Memoir of a Murderer 2017 DC'), not in a
    # title ('The DC Story') or a group name ('-DCX')
    y = re.search(r'\b(?:19|20)\d{2}\b', base)
    if y and re.search(r'\bdc\b', base[y.end():]):
        return 'directors'
    for ed, pat in _EDITIONS:
        if re.search(pat, base):
            return ed
    return 'theatrical'


def editions_conflict(a, b):
    """True when two release names are clearly different cuts of the film."""
    return release_edition(a) != release_edition(b)


def release_tokens(name):
    base = os.path.splitext(os.path.basename(urllib.parse.unquote(name or '')))[0].lower()
    return set(t for t in re.split(r'[^a-z0-9]+', base) if t)


def _home(prop):
    try:
        import xbmcgui
        return (xbmcgui.Window(10000).getProperty(prop) or '').strip()
    except Exception:
        return ''


def is_dexhub_item(player=None):
    """True when Dex Hub started the playing video (it has its own subtitle flow)."""
    try:
        return (player or xbmc.Player()).getPlayingItem().getProperty('dexhub_item') == '1'
    except Exception:
        return False


def _ids_from_addons(v, player):
    """Piers edition: streams from add-ons often carry no ids on the info tag.
    Dex Hub publishes them as dexhub.sub.* Home properties, and Fen Light /
    Umbrella / POV / Seren as the JSON in script.trakt.ids - fill the gaps
    from those so the searches can go by id instead of by title."""
    found = {}
    if is_dexhub_item(player):
        found = {'imdb': _home('dexhub.sub.imdb_id'), 'tmdb': _home('dexhub.sub.tmdb_id')}
        if _home('dexhub.sub.mediatype') == 'episode' and not v['episode']:
            v['season'] = _home('dexhub.sub.season')
            v['episode'] = _home('dexhub.sub.episode')
            if not v['tvshow']:
                v['tvshow'] = _home('dexhub.sub.title') or v['title']
        elif not v['title'] and not v['tvshow']:
            v['title'] = _home('dexhub.sub.title')
    else:
        raw = _home('script.trakt.ids')
        if raw:
            try:
                d = json.loads(raw)
                found = {'imdb': str(d.get('imdb') or ''), 'tmdb': str(d.get('tmdb') or '')}
            except ValueError:
                pass
    imdb = found.get('imdb') or ''
    if imdb and not imdb.startswith('tt') and imdb.isdigit():
        imdb = 'tt%07d' % int(imdb)
    if v['tvshow'] or v['episode']:
        # for an episode these are the SHOW's ids
        if imdb.startswith('tt') and not v['show_imdb']:
            v['show_imdb'] = imdb
        if found.get('tmdb') and not v['show_tmdb']:
            v['show_tmdb'] = found['tmdb']
    else:
        if imdb.startswith('tt') and not v['imdb']:
            v['imdb'] = imdb
        if found.get('tmdb') and not v['tmdb']:
            v['tmdb'] = found['tmdb']


def current():
    """Return a dict describing the playing (or selected) video."""
    player = xbmc.Player()
    path = ''
    tag = None
    duration = 0.0
    try:
        if player.isPlayingVideo():
            path = player.getPlayingFile()
            tag = player.getVideoInfoTag()
            duration = player.getTotalTime()
    except Exception:
        pass

    def il(x):
        return xbmc.getInfoLabel(x)

    v = {
        'path': path,
        'title': il('VideoPlayer.OriginalTitle') or il('VideoPlayer.Title'),
        'tvshow': il('VideoPlayer.TVshowtitle'),
        'year': il('VideoPlayer.Year'),
        'season': il('VideoPlayer.Season'),
        'episode': il('VideoPlayer.Episode'),
        'imdb': '', 'tmdb': '', 'show_imdb': '', 'show_tmdb': '',
        'fps': 0.0, 'hash': None, 'size': 0, 'filename': '', 'duration': duration,
    }
    if tag is not None:
        try:
            v['imdb'] = tag.getUniqueID('imdb') or ''
            v['tmdb'] = tag.getUniqueID('tmdb') or ''
            if not v['imdb']:
                n = tag.getIMDBNumber() or ''
                if n.startswith('tt'):
                    v['imdb'] = n
        except Exception:
            pass
    _ids_from_addons(v, player)
    # Show ids for episodes
    show_dbid = il('VideoPlayer.TvShowDBID')
    if v['tvshow'] and show_dbid and show_dbid.isdigit():
        r = _rpc('VideoLibrary.GetTVShowDetails',
                 {'tvshowid': int(show_dbid), 'properties': ['uniqueid', 'imdbnumber']})
        uid = r.get('tvshowdetails', {}).get('uniqueid', {})
        v['show_imdb'] = uid.get('imdb', '')
        v['show_tmdb'] = uid.get('tmdb', '')
        if not v['show_imdb']:
            n = r.get('tvshowdetails', {}).get('imdbnumber', '')
            if n.startswith('tt'):
                v['show_imdb'] = n
    if v['tvshow'] and v['imdb'] and not v['show_imdb']:
        # many addons set the show's imdb on episodes
        pass
    try:
        v['fps'] = float(il('Player.Process(videofps)') or 0)
    except ValueError:
        v['fps'] = 0.0

    # filename (strip addon/stream junk)
    fname = path
    if path.startswith(('http://', 'https://')):
        fname = urllib.parse.urlparse(path).path
    v['filename'] = os.path.basename(urllib.parse.unquote(fname.split('|')[0]))

    # a player that knows nothing about the video shows its release name as the title
    # ('Prisoner 951 S01E02 1080p BluRay x264-PRiSONER'): keep only the name
    for k in ('title', 'tvshow'):
        if v[k] and _RELEASE_RE.search(v[k]):
            v.setdefault('release_hint', v[k])          # the release name, before it is cleaned
            clean = guess_from_name(v[k] + '.mkv')['title']
            if clean:
                v[k] = clean
    # fill gaps from the file name
    g = guess_from_name(v['filename'])
    # a link id, or a sign-in token used as the file name (eyJhbGci... from some debrid
    # links): it is no title, never search with it
    fname_ok = bool(g['title']) and not re.match(
        r'^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{16,}|eyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*)*|[A-Za-z0-9_-]{40,})$',
        os.path.splitext(v['filename'])[0], re.I)
    # a film the player calls an episode ('Lupin III - The Mystery of Mamo (1978).mkv' sent
    # as season 20 episode 108): the file name has a year and no episode number, and Kodi's
    # episode title is the show's own name
    if fname_ok and v['episode'] and not g['season'] and g['year'] and (
            v['title'] and v['title'] == v['tvshow']):
        log('the player calls this an episode (S%sE%s) but the file is a film: searching as a film'
            % (v['season'], v['episode']))
        v['title'] = v['title'] or v['tvshow']
        v['tvshow'] = v['season'] = v['episode'] = v['show_imdb'] = v['show_tmdb'] = ''
    # a title with no Latin letters (Japanese, or a library in Arabic) is never found by name
    # on the subtitle sites: search with the English name in the file name
    latin = g['title'] if fname_ok and re.search(r'[A-Za-z]{3}', g['title'] or '') else ''
    for k in ('title', 'tvshow'):
        if latin and v[k] and not re.search(r'[A-Za-z]{3}', v[k]):     # 'ルパンVS複製人間' too
            v[k + '_orig'] = v[k]
            v[k] = latin
            log('%s "%s" has no Latin letters: searching as "%s"' % (k, v[k + '_orig'], latin))
    if not v['title'] and not v['tvshow'] and fname_ok:
        if g['season']:
            v['tvshow'] = g['title']
        else:
            v['title'] = g['title']
    if not v['season'] and g['season']:
        v['season'], v['episode'] = g['season'], g['episode']
        if not v['tvshow']:
            v['tvshow'] = v['title'] or g['title']
    if not v['year']:
        v['year'] = g['year']
    if v['season'] in ('-1', '0') and not v['episode']:
        v['season'] = ''

    try:
        v['audio_codec'] = (il('VideoPlayer.AudioCodec') or '').lower()
    except Exception:
        v['audio_codec'] = ''
    # hash only for local / smb / nfs files
    if path and not path.startswith(('http', 'plugin://', 'pvr://', 'rtmp', 'stack://')):
        v['hash'], v['size'] = os_hash(path)
    v['is_episode'] = bool(v['tvshow'] and v['episode'])
    log('video: %s' % {k: v[k] for k in v if k != 'path'})
    return v


def is_arabic_code(code):
    """'ar', 'ara', 'arabic', 'ar-SA', 'عربي' — but not 'arm'/'armenian'."""
    c = (code or '').strip().lower()
    return c in ('ar', 'ara', 'arabic') or c.startswith(('ar-', 'ar_', 'arabic', 'عرب'))


def subtitle_streams_have_arabic():
    try:
        langs = xbmc.Player().getAvailableSubtitleStreams() or []
        return any(is_arabic_code(l) for l in langs)
    except Exception:
        return False


def _is_ar(lang, name=''):
    lang = (lang or '').lower()
    name = (name or '').lower()
    return lang in ('ar', 'ara', 'arabic') or lang.startswith('ar-') or \
        'arabic' in name or 'عرب' in name


def enable_arabic_stream():
    """Piers edition: the video carries an Arabic subtitle but Kodi showed
    another one (or none) - switch to the Arabic one and turn subtitles on.
    Prefers a full (not forced) and not hearing-impaired track. Returns
    'already' when Arabic is on screen, 'switched' after switching, '' when
    there is no Arabic track or the switch failed."""
    def rpc(method, params):
        try:
            return json.loads(xbmc.executeJSONRPC(json.dumps(
                {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
        except Exception:
            return None
    pid = None
    for p in rpc('Player.GetActivePlayers', {}) or []:
        if p.get('type') == 'video':
            pid = p.get('playerid')
    if pid is None:
        return ''
    props = rpc('Player.GetProperties', {'playerid': pid, 'properties':
                                         ['subtitles', 'currentsubtitle', 'subtitleenabled']}) or {}
    subs = [s for s in props.get('subtitles') or [] if _is_ar(s.get('language'), s.get('name'))]
    if not subs:
        return ''
    cur = props.get('currentsubtitle') or {}
    if props.get('subtitleenabled') and _is_ar(cur.get('language'), cur.get('name')) \
            and not cur.get('isforced'):
        return 'already'
    subs.sort(key=lambda s: (bool(s.get('isforced')), bool(s.get('isimpaired')), s.get('index', 0)))
    best = subs[0]
    ok = rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': best.get('index', 0), 'enable': True})
    log('arabic stream: switched to #%s (%s, forced=%s) -> %s'
        % (best.get('index'), best.get('name') or best.get('language'), best.get('isforced'), ok))
    return 'switched' if ok == 'OK' else ''


_RANDOM_NAME = re.compile(r'^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{16,}|eyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*)*|[A-Za-z0-9_-]{40,})$', re.I)


def source_of_audio(codec):
    """The kind of copy an audio codec gives away: lossless film audio (DTS-HD MA, TrueHD,
    PCM) only comes from a Blu-ray; Dolby Digital Plus (EAC3) is what web shops stream."""
    c = (codec or '').lower().replace('-', '').replace(' ', '')
    if any(x in c for x in ('dtshdma', 'dtshd_ma', 'truehd', 'mlp', 'pcm')):
        return 'bluray'
    if 'eac3' in c or 'ddp' in c:
        return 'web'
    return ''


def _picked_release():
    """The release name the player add-on says it is playing. A player that picked a copy from
    a list of sources (AB Tools, Red Light...) knows its full name; it can hand it to Najd as
    Window(Home).Property(najd.release), with najd.release.time = the unix time it was picked."""
    try:
        name = xbmc.getInfoLabel('Window(Home).Property(najd.release)').strip()
        if not name:
            return ''
        when = xbmc.getInfoLabel('Window(Home).Property(najd.release.time)').strip()
        import time as _t
        if when and abs(_t.time() - float(when)) > 6 * 3600:
            return ''                          # left from an older play
        return name[:200]
    except Exception:
        return ''


_BADGES = {'BLURAY': 'bluray', 'REMUX': 'bluray', 'BDRIP': 'bluray', 'UHD': 'bluray',
           'WEB': 'web', 'WEBDL': 'web', 'WEB-DL': 'web', 'WEBRIP': 'web',
           'HDTV': 'tv', 'TV': 'tv', 'DVD': 'dvd', 'DVDRIP': 'dvd', 'CAM': 'cam', 'TS': 'cam'}


def _picked_badge():
    """AB Tools writes the kind of copy it picked to Kodi's log ("source badge for the pick:
    BLURAY"): use it when that pick was made in the last few minutes."""
    try:
        import time as _t
        p = os.path.join(xbmcvfs.translatePath('special://logpath'), 'kodi.log')
        with open(p, 'rb') as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400000))
            tail = f.read().decode('utf-8', 'replace')
        hits = re.findall(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.\d+ .*?source badge for the pick: ([A-Za-z-]+)', tail)
        if not hits:
            return ''
        stamp, badge = hits[-1]
        age = _t.time() - _t.mktime(_t.strptime(stamp, '%Y-%m-%d %H:%M:%S'))
        if age > 15 * 60:
            return ''
        return _BADGES.get(badge.upper(), '')
    except Exception:
        return ''


def release_info(video):
    """Which copy is playing, also for a stream whose link is a random id:
    video['release'] (a release name, or '') and video['src_hint'] ('bluray' / 'web' / '').
    From the file name, else the name the player shows, else the file's own title tag,
    else its audio (DTS-HD MA / TrueHD → Blu-ray, EAC3 → web). Read once per video."""
    if 'src_hint' in video:
        return video.get('release', ''), video.get('src_hint', '')
    from .providers import _source
    fname = video.get('filename') or ''
    rel = ''
    picked = _picked_release()
    if picked and _source(release_tokens(picked)):
        rel = picked
    if fname and not _RANDOM_NAME.match(os.path.splitext(fname)[0]) and _source(release_tokens(fname)):
        rel = fname
    if not rel and video.get('release_hint') and _source(release_tokens(video['release_hint'])):
        rel = video['release_hint']
    path = video.get('path') or ''
    audio = video.get('audio_codec') or ''
    if not rel and path:
        from .common import cache_get, cache_put
        import hashlib
        import json as _json
        key = 'probe_%s.json' % hashlib.sha1(path.split('|')[0].encode('utf-8')).hexdigest()[:16]
        c = cache_get(key, 12 * 3600)
        info = None
        if c:
            try:
                info = _json.loads(c.decode('utf-8'))
            except ValueError:
                info = None
        if info is None:
            try:
                from . import audiosync
                from .pipeline import ffmpeg_path
                src, args, _remote = audiosync.media_source(path)
                info = audiosync.probe(ffmpeg_path(), src, args, timeout=12)
                cache_put(key, _json.dumps(info))
            except Exception as e:
                log('release probe failed: %s' % e)
                info = {}
        t = (info or {}).get('title') or ''
        if t and _source(release_tokens(t)):
            rel = t
        audio = audio or (info or {}).get('audio') or ''
    src = _source(release_tokens(rel)) if rel else ''
    if not src:
        src = _picked_badge()
    if not src:
        src = source_of_audio(audio)
    video['release'], video['src_hint'] = rel, src
    if rel or src:
        log('this copy: %s%s' % (rel or '(no name)', ' → %s' % src if src else ''))
    return rel, src
