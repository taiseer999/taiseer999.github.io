# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turning a channel, a past show or a title into something Kodi can play."""
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

import xbmc
import xbmcgui
import xbmcplugin

from resources.lib import catchup, common as c, store, xtream


def web_page_free(link):
    return not re.match(r'https?://([\w-]+\.)*(youtube\.com|youtu\.be|twitch\.tv|dailymotion\.com)/', link, re.I)


def _with_headers(link, headers):
    return link + ('|' + urllib.parse.urlencode(headers) if headers else '')


def item(link, name, art='', headers=None, props=None, live=False):
    props = props or {}
    path = link.split('?')[0].lower()
    li = xbmcgui.ListItem(name, path=_with_headers(link, headers))
    li.setContentLookup(False)
    if path.endswith('.m3u8') or '/hls' in path:
        li.setMimeType('application/vnd.apple.mpegurl')
    elif path.endswith('.mpd'):
        li.setMimeType('application/dash+xml')
    elif path.endswith('.ts'):
        li.setMimeType('video/mp2t')
    if art:
        li.setArt({'thumb': art, 'icon': art})
    if props:                                   # the playlist's own #KODIPROP lines, as they are
        for k, v in props.items():
            li.setProperty('inputstream' if k in ('inputstreamaddon', 'inputstreamclass') else k, v)
        if headers and 'inputstream.adaptive' in props.values():
            for k in ('inputstream.adaptive.manifest_headers', 'inputstream.adaptive.stream_headers'):
                li.setProperty(k, urllib.parse.urlencode(headers))
            li.setPath(link)
    elif path.endswith('.mpd') and xbmc.getCondVisibility('System.AddonIsEnabled(inputstream.adaptive)'):
        li.setProperty('inputstream', 'inputstream.adaptive')       # Kodi's own player cannot read these
        if int(xbmc.getInfoLabel('System.BuildVersion').split('.')[0] or 21) < 21:
            li.setProperty('inputstream.adaptive.manifest_type', 'mpd')
        if headers:
            for k in ('inputstream.adaptive.manifest_headers', 'inputstream.adaptive.stream_headers'):
                li.setProperty(k, urllib.parse.urlencode(headers))
            li.setPath(link)
    elif live and c.flag('timeshift') and xbmc.getCondVisibility('System.AddonIsEnabled(inputstream.ffmpegdirect)'):
        li.setProperty('inputstream', 'inputstream.ffmpegdirect')
        li.setProperty('inputstream.ffmpegdirect.stream_mode', 'timeshift')
        li.setProperty('inputstream.ffmpegdirect.is_realtime_stream', 'true')
        if path.endswith('.m3u8'):
            li.setProperty('inputstream.ffmpegdirect.manifest_type', 'hls')
    return li


def unnamed(ch):
    """A link that does not say what it is. HLS among these plays only when Kodi is told. Xtream links are left alone:
    they are plain streams, often one connection each."""
    path = ch['url'].split('|')[0].split('?')[0]
    return bool(re.match('https?://', path, re.I)) and not re.search(r'\.\w{2,4}$|/hls|/udp/|/rtp/|/[^/]+/[^/]+/\d+$', path, re.I) and web_page_free(path)


_YT_ID = re.compile(r'(?:[?&]v=|youtu\.be/|/embed/|/live/|/shorts/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])')
_DESKTOP = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def web_page(link):
    """A channel whose link is a web page, as a path another add-on plays. None: an ordinary stream; '': cannot play."""
    host = (urllib.parse.urlsplit(link).hostname or '').lower()
    if host == 'youtu.be' or host.endswith('youtube.com'):
        if not xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.youtube)'):
            return ''
        m = _YT_ID.search(link)
        if not m:                               # a channel's /live address: the page names the video that is on
            try:
                page = c.get(link, {'User-Agent': _DESKTOP, 'Cookie': 'SOCS=CAI', 'Accept-Language': 'en'}, 15).decode('utf-8', 'replace')
            except (OSError, ValueError, c.HttpError) as e:
                c.warn('YouTube page: %r' % e)
                return ''
            m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})"', page)
        return 'plugin://plugin.video.youtube/play/?video_id=' + m.group(1) if m else ''
    if host.endswith('twitch.tv'):
        name = urllib.parse.urlsplit(link).path.strip('/')
        ready = xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.twitch)')
        return 'plugin://plugin.video.twitch/?mode=play&channel_name=' + name if ready else ''
    return '' if host in ('www.dailymotion.com', 'dailymotion.com') else None


def resolve(handle, li, windowed=False):
    if handle >= 0:
        xbmcplugin.setResolvedUrl(handle, True, li)
    else:
        xbmc.Player().play(li.getPath(), li, windowed)


def cancel(handle):
    if handle >= 0:
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())


def alternates(ch):
    """The same channel elsewhere: other playlists, other qualities. Best quality first."""
    if not ch['base']:
        return []
    found = store.rows('SELECT * FROM channels WHERE base=? AND key<>?', (ch['base'], ch['key']))
    found.sort(key=lambda x: (store.off(x['key']), -c.quality(x['name']), x['src'] != ch['src'], x['idx']))
    out, seen, land = [], {ch['url']}, c.country(ch['tvg_id'])
    for x in found:                             # the same link in two playlists is no second chance
        if x['url'] not in seen and c.same_land(land, c.country(x['tvg_id'])):
            seen.add(x['url'])
            out.append(x)
    return out


def _hand_over(links, name, art, windowed=False, key='', **more):
    """What the service tries next, in order, when the link that starts now does not play: other links of the
    channel, then the channels after it in the list it was chosen from."""
    now = time.time()
    c.home().setProperty('ABLive.Playing', json.dumps(dict({'at': now, 'first': now, 'name': name, 'art': art, 'next': links, 'windowed': windowed, 'key': key}, **more)))


def stop():
    """Somebody wants it off: nothing is tried after this."""
    c.home().clearProperty('ABLive.Playing')
    if xbmc.getCondVisibility('Player.HasMedia'):
        xbmc.Player().stop()


def following(listed, key, by=1, most=40):
    """The channels after this one in a list, in the direction somebody goes through it."""
    at = next((i for i, x in enumerate(listed) if x['key'] == key), None)
    if at is None:
        return []
    return [listed[(at + by * n) % len(listed)]['key'] for n in range(1, min(most, len(listed) - 1) + 1)]


def _ask(link, headers, timeout, most):
    """(address it ended at, first bytes). Certificates are not checked, as Kodi's own player does not either."""
    ctx = ssl.create_default_context()
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    ask = urllib.request.Request(link, headers=dict({'User-Agent': 'Lavf/61.7.100', 'Accept': '*/*'}, **headers))
    try:
        ctx.set_ciphers('DEFAULT:@SECLEVEL=0')  # old servers, which the player takes too
    except ssl.SSLError:
        pass
    with urllib.request.urlopen(ask, timeout=timeout, context=ctx) as r:
        try:
            return r.geturl(), r.read(most)
        except http.client.IncompleteRead as e: # shorter than it said: what came is there
            return r.geturl(), e.partial


def alive(ch, timeout=5, deep=False, quiet=False):
    """A look at a channel's playlist before Kodi gets it: Kodi would show a wheel, then a box. False only when it
    is sure (no server, no answer, not there); anything else is left to the player. Plain streams are not asked:
    many providers allow one connection. deep: down to the first piece of the picture."""
    link = ch['url']
    if not re.match('https?://', link, re.I) or not web_page_free(link) or not (link.split('?')[0].lower().endswith('.m3u8') or unnamed(ch)):
        return True
    plain = not link.split('?')[0].lower().endswith('.m3u8')
    headers = {k: v for k, v in json.loads(ch['headers']).items()}
    until = time.time() + timeout * 1.5
    try:
        for step in range(3 if deep else 1):
            link, body = _ask(link, headers, max(1, min(timeout, until - time.time())), 188 if plain and not step or '.m3u8' not in link and step else 262144)
            if step and not body:
                return False
            text = body.decode('utf-8', 'replace').lstrip('\ufeff \r\n')
            if plain and not step:
                return 'hls' if text.startswith('#EXTM3U') else True
            if not text.startswith('#EXTM3U'):
                return bool(text) and not text.startswith('<')
            # as the player reads it: an address is the line after one of these two, whatever else stands around
            inner = re.search(r'^#(?:EXTINF|EXT-X-STREAM-INF):.*(?:\r?\n#.*|\r?\n[ \t]*)*\r?\n([^#\s].*)', text, re.M)
            if not inner:
                return False
            link = urllib.parse.urljoin(link, inner.group(1).strip())
            if not link.lower().startswith('http'):
                return True
        return True
    except urllib.error.HTTPError as e:
        return e.code not in (400, 404, 410, 451) and e.code < 500
    except (OSError, ValueError, http.client.HTTPException) as e:
        if not quiet:
            c.log('%s: %r' % (ch['name'], e))
        return False


def _neighbours(ch):
    """Started from a row or a reminder: its favourites or its group."""
    from resources.lib import library
    gid = 'favs' if ch['key'] in store.user()['favs'] else '%s|%s' % (ch['src'], ch['grp'])
    return following(library.channels(gid), ch['key'])


def live(handle, key, windowed=False, after=None, trail=(), again=False, checked=False, hls=False):
    """after: the channels to go on to when this one is off. trail: the ones that were off on the way here.
    again: a second try at a channel that was playing. checked: the service has looked at its link."""
    ch = store.channel(key)
    if not ch:
        c.notify(c.T(30150), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    skip = c.flag('skip_dead', True)
    if after is None:
        after = _neighbours(ch) if skip else []
    more = {'after': after if skip else [], 'trail': list(trail) + [key], 'again': again}
    if skip and handle < 0 and not checked:     # the service looks at the link, and starts it or the next one
        _hand_over([], c.show_name(ch['name']), ch['logo'], windowed, key, check=True, **more)
        if not trail:
            store.watched(key)
        return True
    if skip and handle >= 0 and not checked:                    # Kodi waits for one address: the first channel that answers
        for n, k in enumerate([key] + after[:5]):
            x = store.channel(k)
            said = x and alive(x, 4, n > 0)
            hls = said == 'hls'
            if said:
                if n:
                    return live(handle, k, windowed, after[n:], list(trail) + [key] + after[:n - 1], checked=True, hls=hls)
                break
    page = web_page(ch['url'])
    if page == '':
        c.notify(c.T(30157), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    if not trail and not checked:
        store.watched(key)
    spare = [x for x in alternates(ch) if web_page_free(x['url'])][:4] if c.flag('failover', True) else []
    _hand_over([{'url': x['url'], 'headers': json.loads(x['headers']), 'props': json.loads(x['props']), 'name': c.show_name(x['name']),
                 'live': True} for x in spare], c.show_name(ch['name']), ch['logo'], windowed, key, **more)
    on = store.now_next([ch]).get(key, [None])[0]
    if page:
        _hand_over([], c.show_name(ch['name']), ch['logo'], windowed, key, slow=True, **more)
        resolve(handle, xbmcgui.ListItem(ch['name'], path=page), windowed)
        c.touch('Live')
        return True
    li = item(ch['url'], ch['name'], ch['logo'], json.loads(ch['headers']), json.loads(ch['props']), live=True)
    if hls:
        li.setMimeType('application/vnd.apple.mpegurl')
    tag = li.getVideoInfoTag()
    tag.setTitle('%s • %s' % (c.show_name(ch['name']), on['title']) if on else c.show_name(ch['name']))
    if on:
        tag.setPlot(on['descr'] or on['sub'])
    resolve(handle, li, windowed)
    if not trail:
        c.touch('Live')
    if handle >= 0 and c.flag('overlay', True) and not c.home().getProperty('ABLive.App'):
        xbmc.executebuiltin('RunScript(%s,player=%s)' % (c.ID, key))        # the play bar and quick channels, from any widget
    return True


def past(handle, key, start, stop):
    """A show that already aired, from the provider's archive."""
    ch = store.channel(key)
    start, stop = int(start), int(stop)
    link = None
    if ch and catchup.available(ch['cu_type'], ch['cu_days'], start):
        src = store.source(ch['src']) or {}
        tz = (src.get('account') or {}).get('tz')
        pad = c.number('catchup_pad', 5) * 60
        hls = c.setting('catchup_format', 'auto') == 'hls' or ch['url'].split('?')[0].endswith('.m3u8')
        link = catchup.build(ch['url'], ch['cu_type'], ch['cu_src'], start, stop + pad, ch['cu_corr'] or 0, hls, tz)
    if not link:
        c.notify(c.T(30151), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    head = json.loads(ch['headers'])
    show = next((p for p in store.schedule(ch, start, stop) if p['start'] == start), None)
    name = show['title'] if show else ch['name']
    _hand_over([{'url': u, 'headers': head, 'props': {}, 'name': name, 'live': False} for u in catchup.alternatives(link)], name, ch['logo'])
    li = item(link, name, ch['logo'], head)
    tag = li.getVideoInfoTag()
    tag.setTitle(name)
    tag.setPlot((show or {}).get('descr') or '')
    resolve(handle, li)


def _tag(li, kind, name, year=0, plot='', tmdb='', rating=0, show='', season=0, episode=0):
    tag = li.getVideoInfoTag()
    tag.setMediaType(kind)
    tag.setTitle(name)
    if year:
        tag.setYear(int(year))
    if plot:
        tag.setPlot(plot)
    if rating:
        tag.setRating(float(rating))
    if show:
        tag.setTvShowTitle(show)
        tag.setSeason(int(season))
        tag.setEpisode(int(episode))
    if tmdb:
        tag.setUniqueIDs({'tmdb': str(tmdb)}, 'tmdb')
    return li


def movie(handle, sid, vid):
    found = store.rows("SELECT * FROM vod WHERE src=? AND kind='movie' AND id=?", (sid, vid))
    src = store.source(sid)
    if not found or not src:
        c.notify(c.T(30150), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    v = found[0]
    link = v['url'] or xtream.Client(src).link('movie', vid, v['ext'])
    c.home().clearProperty('ABLive.Playing')
    head = {'User-Agent': src['ua']} if src.get('ua') else {}
    resolve(handle, _tag(item(link, v['name'], v['icon'], head), 'movie', v['name'], v['year'], v['plot'], v['tmdb'], v['rating']))


def episode(handle, sid, eid, ext, series='', season=0, number=0, name=''):
    src = store.source(sid)
    if not src:
        return cancel(handle)
    found = store.rows("SELECT * FROM vod WHERE src=? AND kind='series' AND id=?", (sid, series))
    show = found[0] if found else {'name': '', 'icon': '', 'tmdb': ''}
    c.home().clearProperty('ABLive.Playing')
    head = {'User-Agent': src['ua']} if src.get('ua') else {}
    li = item(xtream.Client(src).link('series', eid, ext or 'mp4'), name or show['name'], show['icon'], head)
    resolve(handle, _tag(li, 'episode', name, show=show['name'], season=season, episode=number))


def find(kind, tmdb='', title='', year=0):
    """Your provider's copies of a title, by TMDb id first, then by the same name and year."""
    found = store.rows('SELECT * FROM vod WHERE kind=? AND tmdb=?', (kind, str(tmdb))) if tmdb else []
    if not found and title:
        year = int(year or 0)
        found = [v for v in store.rows('SELECT * FROM vod WHERE kind=? AND norm=?', (kind, c.norm(title)))
                 if not year or not v['year'] or abs(v['year'] - year) <= 1]
    return sorted(found, key=lambda v: -c.quality(v['name']))


def from_player(handle, kind, tmdb='', title='', year=0, season=0, episode_no=0):
    """TMDb Helper asks for a movie or an episode: play your provider's copy."""
    found = find('movie' if kind == 'movie' else 'series', tmdb, title, year)
    labels, calls = [], []
    names = {s['id']: s['name'] for s in store.sources()}
    for v in found[:6]:
        if kind == 'movie':
            labels.append('%s  [%s]' % (v['name'], names.get(v['src'], '')))
            calls.append((movie, (handle, v['src'], v['id'])))
            continue
        try:
            for ep in episodes(store.source(v['src']), v['id']):
                if ep['season'] == int(season) and ep['episode'] == int(episode_no):
                    labels.append('%s  %dx%02d  [%s]' % (v['name'], ep['season'], ep['episode'], names.get(v['src'], '')))
                    calls.append((episode, (handle, v['src'], ep['id'], ep['ext'], v['id'], season, episode_no, ep['title'])))
        except Exception as e:
            c.warn('episodes of %s: %r' % (v['id'], e))
    if not calls:
        c.notify(c.T(30152))
        return cancel(handle)
    pick = 0 if len(calls) == 1 else xbmcgui.Dialog().select('AB Live', labels)
    if pick < 0:
        return cancel(handle)
    calls[pick][0](*calls[pick][1])


def episodes(src, sid, info=None):
    info = info or xtream.Client(src).series(sid)
    seasons = info.get('episodes') or {}
    lists = seasons.values() if isinstance(seasons, dict) else seasons
    out = []
    for group in lists:
        for e in group if isinstance(group, list) else [group]:
            if not isinstance(e, dict) or not e.get('id'):
                continue
            more = e.get('info') if isinstance(e.get('info'), dict) else {}
            try:
                season, number = int(e.get('season') or 0), int(e.get('episode_num') or 0)
            except ValueError:
                season, number = 0, 0
            out.append({'id': str(e['id']), 'season': season, 'episode': number, 'title': e.get('title') or '',
                        'ext': e.get('container_extension') or 'mp4', 'plot': more.get('plot') or '',
                        'thumb': more.get('movie_image') or '', 'secs': more.get('duration_secs') or 0})
    return sorted(out, key=lambda e: (e['season'], e['episode']))
