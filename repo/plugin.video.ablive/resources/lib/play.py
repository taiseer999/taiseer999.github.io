# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turning a channel, a past show or a title into something Kodi can play."""
import json
import re
import time
import urllib.parse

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
    found.sort(key=lambda x: (-c.quality(x['name']), x['src'] != ch['src'], x['idx']))
    out, seen, land = [], {ch['url']}, c.country(ch['tvg_id'])
    for x in found:                             # the same link in two playlists is no second chance
        if x['url'] not in seen and c.same_land(land, c.country(x['tvg_id'])):
            seen.add(x['url'])
            out.append(x)
    return out


def _hand_over(links, name, art, windowed=False, key=''):
    """What the service tries next, in order, when the link that starts now does not play."""
    c.home().setProperty('ABLive.Playing', json.dumps({'at': time.time(), 'name': name, 'art': art, 'next': links, 'windowed': windowed, 'key': key}))


def live(handle, key, windowed=False):
    ch = store.channel(key)
    if not ch:
        c.notify(c.T(30150), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    page = web_page(ch['url'])
    if page == '':
        c.notify(c.T(30157), xbmcgui.NOTIFICATION_WARNING)
        return cancel(handle)
    store.watched(key)
    spare = [x for x in alternates(ch) if web_page_free(x['url'])][:4] if c.flag('failover', True) else []
    _hand_over([{'url': x['url'], 'headers': json.loads(x['headers']), 'props': json.loads(x['props']), 'name': c.show_name(x['name']),
                 'live': True} for x in spare], c.show_name(ch['name']), ch['logo'], windowed, key)
    on = store.now_next([ch]).get(key, [None])[0]
    if page:
        c.home().clearProperty('ABLive.Playing')
        resolve(handle, xbmcgui.ListItem(ch['name'], path=page), windowed)
        c.touch('Live')
        return True
    li = item(ch['url'], ch['name'], ch['logo'], json.loads(ch['headers']), json.loads(ch['props']), live=True)
    tag = li.getVideoInfoTag()
    tag.setTitle('%s • %s' % (c.show_name(ch['name']), on['title']) if on else c.show_name(ch['name']))
    if on:
        tag.setPlot(on['descr'] or on['sub'])
    resolve(handle, li, windowed)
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
