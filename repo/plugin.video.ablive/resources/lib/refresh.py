# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Downloads playlists, titles and guides into library.db."""
import calendar
import hashlib
import io
import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET

from resources.lib import common as c
from resources.lib import m3u, store, xtream

_BANNER = re.compile(r'^[\W_]{3,}.*[\W_]{3,}$|^[\W_]+$')
_YEAR = re.compile(r'[\s\-(\[]*((?:19|20)\d{2})[)\]]?\s*$')
_TIME = re.compile(r'(\d{8,14})\s*([+-]\d{4})?')


class Aborted(Exception):
    pass


def _key(src, *parts):
    return '%s-%s' % (src, hashlib.md5('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:14])


def _num(value, kind=int, default=0):
    try:
        return kind(float(value))
    except (TypeError, ValueError):
        return default


def split_year(name):
    m = _YEAR.search(name)
    return (name[:m.start()].strip() or name, int(m.group(1))) if m else (name, 0)


def refresh_source(src, abort=lambda: False, step=lambda pct, text: None):
    """One playlist or login. Raises on failure; what was there before then stays."""
    step(5, src['name'])
    if src['type'] == 'xtream':
        live, titles, cats, guides = _xtream(src, step)
    else:
        live, titles, cats, guides = _m3u(src, abort)
    if not live and not titles:
        raise ValueError('empty playlist')
    if abort():
        raise Aborted()
    step(70, src['name'])
    cols = ('key', 'src', 'idx', 'name', 'base', 'tvg_id', 'tvg_name', 'logo', 'grp', 'chno', 'url', 'headers', 'props',
            'cu_type', 'cu_src', 'cu_days', 'cu_corr', 'shift')
    with store.db() as con:
        con.execute('DELETE FROM channels WHERE src=?', (src['id'],))
        con.executemany('INSERT OR IGNORE INTO channels(%s) VALUES(%s)' % (','.join(cols), store.marks(cols)),
                        [[ch.get(k) for k in cols] for ch in live])
        if titles is not None:
            con.execute('DELETE FROM vod WHERE src=?', (src['id'],))
            con.execute('DELETE FROM vod_cats WHERE src=?', (src['id'],))
            con.executemany('INSERT OR REPLACE INTO vod VALUES(%s)' % store.marks(range(14)), titles)
            con.executemany('INSERT OR REPLACE INTO vod_cats VALUES(?,?,?,?,?)', cats)
    # the source may have been edited meanwhile: only add what was learned here
    fresh = store.source(src['id'])
    if fresh:
        fresh.update({k: src[k] for k in ('active', 'account') if k in src})
        fresh.update(updated=int(time.time()), error='', guides=guides, channels=len(live), titles=len(titles or []))
        store.save_source(fresh)
    link_guide()
    step(100, src['name'])


def _finish(src, idx, e):
    e.update(src=src['id'], idx=idx, base=c.base_name(e['name']), headers=json.dumps(e.get('headers') or {}),
             props=json.dumps(e.get('props') or {}))
    return e


def _m3u(src, abort):
    target = c.profile('playlist-%s.part' % src['id'])
    try:
        c.download(src['url'], target, {'User-Agent': src['ua']} if src.get('ua') else None, 90, abort)
        live, titles, cats, guides, seen = [], [], {}, [], {}
        with c.opener(target) as f:
            for what, e in m3u.parse(io.TextIOWrapper(f, encoding='utf-8', errors='replace')):
                if what == 'epg':
                    guides.append(e)
                    continue
                if m3u.VOD.search(e['url']):
                    if '/series/' in e['url'] or re.search(r's\d{1,2}\s*e\d{1,3}', e['name'], re.I):
                        continue
                    name, year = split_year(e['name'])
                    cat = e['grp'] or '-'
                    cats.setdefault(cat, len(cats))
                    titles.append((src['id'], 'movie', _key('v', e['url']), name, c.norm(name), e['logo'], cat, '', '',
                                   year, 0, 0, '', e['url']))
                    continue
                if _BANNER.match(e['name']):
                    continue
                # the key outlives a changed link: name and id, then a counter for repeats
                ident = (e['tvg_id'], e['name'])
                seen[ident] = seen.get(ident, 0) + 1
                e['key'] = _key(src['id'], *ident, seen[ident])
                e['name'] = c.no_marks(e['name']) or e['name']
                live.append(_finish(src, len(live), e))
        return live, titles, [(src['id'], 'movie', k, k, n) for k, n in cats.items()], guides
    finally:
        if os.path.exists(target):
            os.remove(target)


def _xtream(src, step):
    api = xtream.Client(src)
    account = api.account()
    src['active'], src['account'] = api.base, account
    formats = account['formats']
    want = c.setting('live_format', 'auto')
    ext = 'm3u8' if want == 'hls' or (want == 'auto' and formats and 'ts' not in formats) else 'ts'
    live, titles, cats = [], None, []
    if src.get('live', True):
        step(15, src['name'])
        names = dict(api.categories('live'))
        for x in api.live():
            name = str(x.get('name') or '').strip()
            if not name or not x.get('stream_id') or _BANNER.match(name):
                continue
            archive = _num(x.get('tv_archive')) == 1
            live.append(_finish(src, len(live), {
                'key': '%s-%s' % (src['id'], x['stream_id']), 'name': name, 'tvg_id': x.get('epg_channel_id') or '',
                'tvg_name': '', 'logo': x.get('stream_icon') or '', 'grp': names.get(str(x.get('category_id')), ''),
                'chno': _num(x.get('num')) or None, 'url': api.link('live', x['stream_id'], ext), 'shift': 0,
                'cu_type': 'xc' if archive else '', 'cu_src': '', 'cu_corr': 0,
                'cu_days': _num(x.get('tv_archive_duration')) or 1}))
    if src.get('vod', True):
        titles = []
        for n, kind in enumerate(('movie', 'series')):
            step(35 + n * 15, src['name'])
            try:
                cats += [(src['id'], kind, cid, name, i) for i, (cid, name) in enumerate(api.categories(kind))]
                listed = api.titles(kind)
            except xtream.LoginError as e:      # a login without movies: keep its channels
                c.warn('%s: no %s list (%s)' % (src['name'], kind, e))
                continue
            for x in listed:
                vid = str(x.get('stream_id' if kind == 'movie' else 'series_id') or '')
                raw = str(x.get('title') or x.get('name') or '').strip()
                if not vid or not raw:
                    continue
                name, year = split_year(raw)
                year = _num(str(x.get('year') or x.get('releaseDate') or x.get('release_date') or '')[:4]) or year
                tmdb = str(x.get('tmdb') or x.get('tmdb_id') or '')
                titles.append((src['id'], kind, vid, name, c.norm(name), x.get('stream_icon') or x.get('cover') or '',
                               str(x.get('category_id') or ''), x.get('container_extension') or 'mp4',
                               tmdb if tmdb.isdigit() and tmdb != '0' else '', year, _num(x.get('rating'), float, 0.0),
                               _num(x.get('added') or x.get('last_modified')), x.get('plot') or '', ''))
    return live, titles, cats, [api.guide()]


# ---- guide ------------------------------------------------------------------

MANY = 3                # a playlist with more guides than this gets a selection, not all of them
_RIPPER = re.compile(r'epg_ripper_([A-Za-z_-]+?)\d*\.xml', re.I)
_REGION = ('ALJAZEERA', 'BEIN', 'SA', 'AE', 'EG', 'JO', 'QA')


def guide_name(link):
    m = _RIPPER.search(link)
    return m.group(1).upper() if m else link.split('?')[0].rsplit('/', 1)[-1] or link


def suggested(guides):
    """Public playlists name a guide for every country (Free-TV: 101, one of them with all the others in it).
    Taken unasked: the Arabic ones on an Arabic Kodi, and the countries of your favourite channels."""
    want = list(_REGION) if c.arabic() else []
    favs = store.user()['favs']
    if favs:
        for r in store.rows('SELECT tvg_id FROM channels WHERE key IN (%s)' % store.marks(favs), favs):
            want.append(r['tvg_id'].rsplit('.', 1)[-1].upper())
    return [g for g in guides if guide_name(g) in want][:8]


DEFAULTS = (({'id': 'arabic', 'type': 'm3u', 'url': 'https://iptv-org.github.io/iptv/languages/ara.m3u', 'on': True}, 30409),
            ({'id': 'world', 'type': 'm3u', 'url': 'https://iptv-org.github.io/iptv/index.m3u', 'on': True}, 30468),
            ({'id': 'us', 'type': 'm3u', 'url': 'https://iptv-org.github.io/iptv/countries/us.m3u', 'on': True}, 30498),
            ({'id': 'freeus', 'type': 'm3u', 'url': 'https://raw.githubusercontent.com/Smore10/free-us-tv/main/playlist.m3u',
              'epg': 'https://raw.githubusercontent.com/Smore10/free-us-tv/main/epg.xml.gz', 'on': True}, 30499))
# iptv-org's lists name no guide of their own; these are the ones that carry the Arabic channels
_FOR_IPTV_ORG = ['https://epgshare01.online/epgshare01/epg_ripper_%s.xml.gz' % x for x in ('AE1', 'BEIN1', 'SA2')]


def seed():
    """The public playlists the add-on comes with: the Arabic one, then the whole world. Each is added once: remove
    it and it stays removed. "seeded" counts how many of them this installation has been given."""
    data = store.user()
    had = int(data.get('seeded') or 0)
    if had >= len(DEFAULTS):
        return False
    data['seeded'] = len(DEFAULTS)
    store.save_user(data)
    have = store.sources()
    new = [dict(s, name=c.T(sid)) for s, sid in DEFAULTS[had:] if not any(x.get('url') == s['url'] for x in have)]
    if new:
        first = [s for s in new if s['id'] == 'arabic']
        c.write_json('sources.json', first + have + [s for s in new if s not in first])
    return bool(new)


def mend():
    """Links that came with other text around them (pasted from a phone) are put right, and the same list added again
    in the attempts is dropped. True when something can now be read."""
    listed, out, seen, news, named = store.sources(), [], set(), False, False
    ours = {s['url']: sid for s, sid in DEFAULTS}
    for s in listed:
        if s.get('url') in ours and s.get('name') == s['url'].split('/')[2]:        # added by hand, before it came built in
            s['name'], named = c.T(ours[s['url']]), True
        for k in ('url', 'epg'):
            link = s.get(k) or ''
            if link.lower().startswith('http') and c.link(link) != link:
                s[k], news = c.link(link), True
                s.update(tried=0, updated=0)
        mark = (s.get('url'), s.get('user', ''))
        if mark in seen and s.get('error'):
            news = True
            continue
        seen.add(mark)
        out.append(s)
    if news or named:
        c.write_json('sources.json', out)
    return news


def used_guides(src):
    guides = list(src.get('guides') or [])
    if 'iptv-org' in src.get('url', '') and ('/ara.m3u' in src['url'] or '/iptv/index.m3u' in src['url']):
        guides = _FOR_IPTV_ORG + guides
    if src.get('use') is not None:
        return [g for g in guides if g in src['use']]
    return guides if len(guides) <= MANY else suggested(guides)


def guide_links():
    """Every guide in use once, the ones you added first: [(id, link, user agent)]."""
    out, seen = [], set()
    on = [s for s in store.sources() if s.get('on', True)]
    links = [(s['epg'], s.get('ua')) for s in on if s.get('epg')]
    links += [(g, s.get('ua')) for s in on for g in used_guides(s)]
    for link, ua in links:
        if link not in seen:
            seen.add(link)
            out.append((hashlib.md5(link.encode('utf-8')).hexdigest()[:8], link, ua))
    return out


def epoch(text):
    m = _TIME.match((text or '').strip())
    if not m:
        return None
    digits, zone = m.groups()
    try:
        ts = calendar.timegm(time.strptime(digits.ljust(14, '0'), '%Y%m%d%H%M%S'))
    except ValueError:
        return None
    if zone:
        ts -= (1 if zone[0] == '+' else -1) * (int(zone[1:3]) * 3600 + int(zone[3:5]) * 60)
    return ts


def _pick(el, tag, langs):
    """The text of a tag, in the preferred language when a guide carries several."""
    found = [(x.get('lang') or '', (x.text or '').strip()) for x in el.findall(tag)]
    found = [f for f in found if f[1]]
    for lang in langs:
        for got, text in found:
            if got.lower().startswith(lang):
                return text
    return found[0][1] if found else ''


def refresh_guide(gid, link, ua='', abort=lambda: False, step=lambda pct, text: None):
    target = c.profile('guide-%s.part' % gid)
    now = int(time.time())
    first, last = now - max(1, c.number('epg_past', 3)) * 86400, now + max(1, c.number('epg_days', 3)) * 86400
    langs = ('ar', 'en') if c.arabic() else ('en', 'ar')
    try:
        c.download(link, target, {'User-Agent': ua} if ua else None, 120, abort)
        wanted, names, alike = _wanted()
        chans, shows, cut, count = [], [], False, 0
        try:
            with c.opener(target) as f:
                it = ET.iterparse(f, events=('start', 'end'))
                root = next(it)[1]
                for event, el in it:
                    if event != 'end':
                        continue
                    if el.tag == 'channel':
                        cid = (el.get('id') or '').strip()
                        bases = {c.base_name(d.text or '') for d in el.findall('display-name')} - {''}
                        if cid.lower() in wanted or bases & names or c.loose(cid) in alike:
                            icon = el.find('icon')
                            chans += [(gid + ':' + cid.lower(), gid, cid.lower(), b, icon.get('src', '') if icon is not None else '')
                                      for b in ([x for x in bases if x in names] or list(bases) or [''])[:1]]
                            wanted.add(cid.lower())
                    elif el.tag == 'programme':
                        count += 1
                        cid = (el.get('channel') or '').strip().lower()
                        if cid in wanted:
                            start, stop = epoch(el.get('start')), epoch(el.get('stop'))
                            if start and stop and stop > start and stop > first and start < last:
                                icon = el.find('icon')
                                shows.append((gid + ':' + cid, start, stop, _pick(el, 'title', langs), _pick(el, 'sub-title', langs),
                                              _pick(el, 'desc', langs)[:900],
                                              ' / '.join(filter(None, ((x.text or '').strip() for x in el.findall('category')[:4]))),
                                              icon.get('src', '') if icon is not None else ''))
                        if count % 4000 == 0:
                            root.clear()
                            if abort():
                                raise Aborted()
                            time.sleep(0.02)        # leave the box some air
                    else:
                        continue
                    el.clear()
        except (ET.ParseError, EOFError, OSError) as e:
            cut = True
            c.warn('guide %s broke off after %d shows: %s' % (gid, count, e))
        with store.db() as con:
            ahead = con.execute('SELECT COUNT(*) FROM epg WHERE eid LIKE ? AND start>?', (gid + ':%', now)).fetchone()[0]
            fresh = sum(1 for s in shows if s[1] > now)
            if cut and (not shows or fresh < ahead):
                raise ValueError('guide kept as it was (%d shows read)' % len(shows))
            if not shows:                   # a whole guide with none of your channels in it is no failure
                c.log('guide %s has none of your channels' % guide_name(link))
                return
            seen = {s[0] for s in shows}
            con.executemany('INSERT OR REPLACE INTO guide_ch VALUES(?,?,?,?,?)',
                            chans + [(e, gid, e.split(':', 1)[1], '', '') for e in seen - {x[0] for x in chans}])
            # shows that already aired stay for catch-up, even when the guide stops listing them
            edge = {}
            for s in shows:
                edge[s[0]] = min(s[1], edge.get(s[0], s[1]))
            con.executemany('DELETE FROM epg WHERE eid=? AND stop>?', list(edge.items()))
            con.executemany('INSERT OR REPLACE INTO epg VALUES(?,?,?,?,?,?,?,?)', shows)
            con.execute('DELETE FROM epg WHERE stop<?', (first,))
        c.log('guide %s: %d channels, %d shows' % (gid, len(seen), len(shows)))
    finally:
        if os.path.exists(target):
            os.remove(target)
    link_guide()


def _wanted():
    chans = store.rows('SELECT tvg_id, tvg_name, base FROM channels')
    ids = {x['tvg_id'].lower() for x in chans if x['tvg_id']}
    ids |= {v.split(':', 1)[1] for v in store.user()['epg'].values() if ':' in v}
    names = {x['base'] for x in chans} | {c.base_name(x['tvg_name']) for x in chans if x['tvg_name']}
    return ids, names - {''}, {k for k in map(c.loose, (x['tvg_id'] for x in chans if x['tvg_id'])) if len(k) > 2}


def link_guide():
    """Which guide channel belongs to each channel: your own choice, then its id, then its name."""
    picks = store.user()['epg']
    order, arab = {}, set()
    for i, (gid, link, _u) in enumerate(guide_links()):
        order[gid] = i
        if link in _FOR_IPTV_ORG:
            arab.add(gid)
    with store.db() as con:
        ids, names, alike, land = {}, {}, {}, {}
        langs = ('ar:', '_ar.bein') if c.arabic() else ('en:', '_en.bein')
        for r in sorted(store.read(con, 'SELECT * FROM guide_ch'), key=lambda r: order.get(r['guide'], 99)):
            ids.setdefault(r['id'], r['eid'])
            land[r['eid']] = c.country(r['id']) or ('sa' if r['guide'] in arab else '')
            if r['base']:
                names.setdefault(r['base'], r['eid'])
            key = c.loose(r['id'])
            if len(key) > 2 and (key not in alike or (any(x in r['id'] for x in langs) and r['guide'] == alike[key][0])):
                alike[key] = (r['guide'], r['eid'])
        chans = store.read(con, 'SELECT key, src, tvg_id, tvg_name, base FROM channels')
        # Arabic channels from elsewhere (France24Arabic.fr) belong with the Arab ones
        arabic = {r['tvg_id'].split('@')[0].lower() for r in chans if r['src'] == 'arabic' and r['tvg_id']}

        def near(r, eid):
            """A name alone is not enough across the world: MBC in Seoul is not MBC in Riyadh."""
            if not eid:
                return None
            stem = r['tvg_id'].split('@')[0].lower()
            here = 'sa' if stem in arabic or 'arab' in stem else c.country(r['tvg_id'])
            return eid if c.same_land(here, land.get(eid, '')) else None

        con.executemany('UPDATE channels SET eid=? WHERE key=?', [
            (picks.get(r['key']) or ids.get(r['tvg_id'].lower()) or near(r, alike.get(c.loose(r['tvg_id']), ('', None))[1]) or near(r, names.get(r['base']))
             or (near(r, names.get(c.base_name(r['tvg_name']))) if r['tvg_name'] else None), r['key'])
            for r in chans])


def refresh_sources(abort=lambda: False, step=lambda pct, text: None, only=None, force=True):
    """Playlists and logins that are due. Returns the names of what failed."""
    failed, now, changed = [], time.time(), False
    listed = [s for s in store.sources() if s.get('on', True) and only in (None, s['id'])]
    hours = c.number('refresh_hours', 24)
    for n, src in enumerate(listed):
        if not force and (now - src.get('tried', 0) < 1800 or now - src.get('updated', 0) < hours * 3600):
            continue
        try:
            refresh_source(src, abort, lambda pct, text, n=n: step(int((n + pct / 100.0) * 100 / len(listed)), text))
            changed = True
        except (Aborted, InterruptedError):
            break
        except Exception as e:
            c.warn('%s: %r' % (src['name'], e))
            failed.append(src['name'])
            fresh = store.source(src['id'])
            if fresh:
                fresh.update(error=c.safe(e)[:200], tried=int(now))
                store.save_source(fresh)
    if changed:
        c.touch()
    return failed


def refresh_guides(abort=lambda: False, since=0):
    """Guides that are due, or older than [since]. False when it was cut short: what is done by then stays."""
    links = guide_links()
    times = {g: t for g, t in c.read_json('guides.json', {}).items() if g in {x[0] for x in links}}
    keep = [x[0] for x in links]
    with store.db() as con:             # guides you no longer use
        old = [r[0] for r in con.execute('SELECT DISTINCT guide FROM guide_ch') if r[0] not in keep]
        for gid in old:
            con.execute('DELETE FROM epg WHERE eid IN (SELECT eid FROM guide_ch WHERE guide=?)', (gid,))
            con.execute('DELETE FROM guide_ch WHERE guide=?', (gid,))
    if old:
        link_guide()
    for gid, link, ua in links:
        now, state = time.time(), times.get(gid, {})
        fresh = now - state.get('ok', 0) < c.number('epg_hours', 12) * 3600 and state.get('ok', 0) >= since
        if fresh or (state.get('tried', 0) >= since and now - state.get('tried', 0) < 1800):
            continue
        if abort():
            return False
        state = {'tried': int(now), 'ok': state.get('ok', 0)}
        try:
            refresh_guide(gid, link, ua, abort)
            state['ok'] = int(now)
            c.touch('Live')
        except (Aborted, InterruptedError):
            return False
        except Exception as e:
            state['error'] = c.safe(e)[:200]
            c.warn('guide %s: %r' % (guide_name(link), e))
        times[gid] = state
        c.write_json('guides.json', times)
    c.write_json('guides.json', times)
    return True


# ---- pictures ------------------------------------------------------------------

def pictures(stop=lambda: False):
    """Which picture servers do not answer: up to two pictures of each are asked for. common.known leaves theirs out."""
    was = c.read_json('pics.json', {})
    by_host = {}
    with store.db() as con:                     # not store.rows: the ones left out now are asked again too
        for sql in ('SELECT DISTINCT logo FROM channels', 'SELECT DISTINCT icon FROM epg', "SELECT DISTINCT icon FROM vod"):
            for (link,) in con.execute(sql):
                host = c.pic_host(link or '')
                if host and len(by_host.setdefault(host, [])) < 2:
                    by_host[host].append(link)
    todo, dead, lock = list(by_host), [], threading.Lock()

    def work():
        while not stop():
            with lock:
                if not todo:
                    return
                host = todo.pop()
            if not any(_answers(x) for x in by_host[host]):
                dead.append(host)

    crew = [threading.Thread(target=work, daemon=True) for _ in range(8)]
    for t in crew:
        t.start()
    for t in crew:
        t.join()
    if stop() or not by_host or len(dead) == len(by_host) > 1:      # nobody at all: that is this box being offline
        return
    c.write_json('pics.json', {'at': int(time.time()), 'dead': sorted(dead)})
    if sorted(dead) != was.get('dead', []):
        c.log('pictures: %d of %d servers do not answer: %s' % (len(dead), len(by_host), ', '.join(sorted(dead)[:8])))
        c.touch()


def _answers(link):
    try:
        with c._open(link.split('|')[0].replace(' ', '%20'), timeout=8) as r:
            r.read(1)
        return True
    except c.HttpError as e:
        return e.code < 500                     # "not found" comes quickly and holds nobody up
    except Exception:
        return False
