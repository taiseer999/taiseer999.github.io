# -*- coding: utf-8 -*-
import os
import concurrent.futures
import re

from ..common import log, cache_get, cache_put
from ..media import release_tokens
from . import subdl, opensubtitles, subsource, kodiaddons, najdindex

PROVIDERS = {
    'subdl': subdl,
    'opensubtitles': opensubtitles,
    'subsource': subsource,
    'kodi': kodiaddons,
    'najdindex': najdindex,
}


LAST = {'failed': 0, 'total': 0}


def all_failed():
    return LAST['total'] > 0 and LAST['failed'] >= LAST['total']


_EP_RE = re.compile(r'(?<![a-z0-9])s(\d{1,2})[ ._-]?e(\d{1,3})(?:[ ._-]?(?:-|e)[ ._-]?e?(\d{1,3}))?'
                    r'|(?<![a-z0-9])(?<!\d\.)(\d{1,2})x(?!26[45])(\d{2,3})(?![0-9])', re.I)
_SEASON_RE = re.compile(r'(?<![a-z0-9])(?:s(\d{1,2})(?![0-9]|[ ._-]?e\d)|season[ ._-]?(\d{1,2}))(?![0-9])', re.I)


def _int(x):
    try:
        return int(x)
    except (ValueError, TypeError):
        return None


def episode_fit(item, video):
    """'match' / 'pack' (whole season) / 'other' (another episode or season) / '' (can't tell)."""
    if not video.get('is_episode'):
        return ''
    vs, ve = _int(video.get('season')), _int(video.get('episode'))
    if ve is None:
        return ''
    ie = _int(item.get('episode'))
    if ie is not None and ie > 0:
        return 'match' if ie == ve else 'other'
    found = set()
    for rel in item.get('releases') or [item.get('release', '')]:
        rel = rel or ''
        hit = False
        for m in _EP_RE.finditer(rel):
            hit = True
            s_ = _int(m.group(1) or m.group(4))
            a = _int(m.group(2) or m.group(5))
            b = _int(m.group(3)) or a
            if vs is not None and s_ != vs:
                found.add('other')
            elif a <= ve <= max(a, b):
                found.add('match')
            else:
                found.add('other')
        if not hit:
            m = _SEASON_RE.search(rel)
            if m:
                s_ = _int(m.group(1) or m.group(2))
                found.add('pack' if vs is None or s_ == vs else 'other')
    for k in ('match', 'pack', 'other'):
        if k in found:
            return k
    return ''


# words of a release name that say nothing about its timing (picture size, codec, audio,
# HDR): 1080p and 2160p of the same WEB release share one timeline
_NO_TIMING = set('''
360p 480p 540p 576p 720p 1080p 1080i 2160p 4320p 4k 8k uhd hd sd fhd
x264 x265 h264 h265 hevc avc av1 vp9 xvid divx 8bit 10bit 12bit hdr hdr10 hdr10plus hdr10p dv dovi sdr hlg
aac aac2 ac3 eac3 dd dd2 dd5 ddp ddp2 ddp5 ddpa5 dts dtshd dts-hd ma truehd atmos flac opus mp3 lpcm
1 0 2 5 7 51 71 20 ch 6ch 8ch dual multi multisub subs sub ar ara arabic en eng english mkv mp4 srt
'''.split())
_WEB = {'web', 'webdl', 'webrip', 'amzn', 'nf', 'dsnp', 'atvp', 'hmax', 'max', 'hulu', 'pcok', 'pmtp',
        'ma', 'stan', 'cr', 'it', 'itunes', 'ip', 'dcu', 'roku', 'sho', 'shout', 'bcore'}
_PLATFORMS = {'amzn', 'nf', 'dsnp', 'atvp', 'hmax', 'max', 'hulu', 'pcok', 'pmtp', 'stan', 'itunes', 'sho'}
_BLURAY = {'bluray', 'blu', 'bdrip', 'brrip', 'bdremux', 'remux', 'bd', 'bdmv', 'bd25', 'bd50', 'uhdbd'}
_DVD = {'dvdrip', 'dvd', 'dvd5', 'dvd9', 'dvdscr'}
_TV = {'hdtv', 'pdtv', 'sdtv', 'tvrip', 'dsr', 'dsrip', 'satrip'}
_CAM = {'cam', 'camrip', 'hdcam', 'ts', 'hdts', 'telesync', 'tc', 'telecine', 'scr', 'screener', 'hdtc'}


def _source(tokens):
    """'web' / 'bluray' / 'dvd' / 'tv' / 'cam' / '' — the kind of copy, which decides the timeline."""
    t = set(tokens)
    if t & _CAM:
        return 'cam'
    if t & _BLURAY:
        return 'bluray'
    if t & {'web', 'webdl', 'webrip'} or ({'web', 'dl'} <= t) or (t & _PLATFORMS):
        return 'web'
    if t & _DVD:
        return 'dvd'
    if t & _TV:
        return 'tv'
    return ''


def _group(name):
    """Release group: the last '-NAME' of a release name (FLUX, NTb, Kitsune...)."""
    import os
    base = os.path.splitext(os.path.basename(name or ''))[0]
    base = re.sub(r'\[[^\]]*\]$', '', base).strip()
    m = re.search(r'-([A-Za-z0-9]{2,15})$', base)
    g = m.group(1).lower() if m else ''
    return '' if g in ('dl', 'rip', 'ar', 'ara', 'arabic', 'en', 'eng') else g


def score(item, video):
    s = 0.0
    if item.get('hash_match'):
        s += 100
    vname = video.get('release') or video.get('filename') or ''
    vt_all = release_tokens(vname)
    vt = vt_all - _NO_TIMING
    v_src, v_grp = _source(vt_all) or video.get('src_hint', ''), _group(vname)
    v_plat = vt_all & _PLATFORMS
    best = 0.0
    kind = None
    for rel in item.get('releases') or [item.get('release', '')]:
        st_all = release_tokens(rel)
        st = st_all - _NO_TIMING
        if vt and st:
            best = max(best, len(vt & st) / float(len(vt | st)))
        # same kind of copy = same timeline (WEB with WEB, BluRay with BluRay)
        k = 0.0
        r_src = _source(st_all)
        if v_src and r_src:
            if r_src == v_src:
                k += 20
                if v_plat and (st_all & v_plat):
                    k += 8           # the same streaming service
            else:
                k -= 10
        if v_grp and _group(rel) == v_grp:
            k += 12                  # the same release group
        if r_src == 'cam' and v_src != 'cam':
            k -= 60                  # a copy filmed in a cinema: last resort only
        kind = k if kind is None else max(kind, k)     # the best-fitting name of the item counts
    s += best * 50 + (kind or 0.0)
    if item.get('provider') == 'subsource':
        s += 3                       # Arab translators are most active there: wins a tie
    # Piers edition: a subtitle made for another cut (Director's Cut vs Theatrical...) has
    # another timeline; prefer the same cut as the video, and never call it a release match
    try:
        from ..media import release_edition
        v_ed = release_edition(video.get('filename'))
        rels = [r for r in (item.get('releases') or [item.get('release', '')]) if r]
        if not item.get('hash_match') and rels and all(release_edition(r) != v_ed for r in rels):
            s -= 30
            best = min(best, 0.49)
            item['other_cut'] = True
    except Exception:
        pass
    item['match'] = best
    fit = item.get('fit') or ''
    if fit == 'match':
        s += 15
    elif fit == 'pack':
        s -= 5
    if item.get('hi'):
        s -= 2
    s += min(item.get('downloads', 0), 10000) / 2000.0
    s += item.get('bonus', 0)      # فهرس نجد: same length as this video = made for it
    return s


def search_all(video, langs, enabled=None):
    """Search every enabled provider in parallel; returns a sorted list."""
    mods = [(n, m) for n, m in PROVIDERS.items()
            if (enabled is None or n in enabled) and m.available()]
    results = []
    LAST['failed'], LAST['total'] = 0, len(mods)
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=len(mods) or 1)
    futs = {ex.submit(m.search, video, langs): n for n, m in mods}
    try:
        done_iter = list(concurrent.futures.as_completed(futs, timeout=60))
    except concurrent.futures.TimeoutError:
        done_iter = [f for f in futs if f.done()]
        slow = [futs[f] for f in futs if not f.done()]
        LAST['failed'] += len(slow)
        log('too slow, skipped: %s' % ', '.join(slow))
    finally:
        ex.shutdown(wait=False)      # never wait for a source that hangs
    for f in done_iter:
        name = futs[f]
        try:
            items = f.result() or []
            log('%s: %d results' % (name, len(items)))
            results.extend(items)
        except Exception as e:
            LAST['failed'] += 1
            log('%s search failed: %s' % (name, e))
    try:
        from ..media import release_info
        release_info(video)          # which copy is playing (BluRay / WEB), also for random links
    except Exception as e:
        log('release info: %s' % e)
    kept, dropped = [], 0
    for it in results:
        it['fit'] = episode_fit(it, video)
        if it['fit'] == 'other':
            dropped += 1
            continue
        it['score'] = score(it, video)
        if limited(it.get('provider', '')):
            it['score'] -= 1000          # its downloads are used up today: others first
        kept.append(it)
    if dropped:
        log('dropped %d results for other episodes/seasons' % dropped)
    results = kept
    words = title_words(video.get('tvshow') or video.get('title') or '')
    # only Latin titles: an Arabic title would never appear in the release names
    if words and all(re.match(r'^[a-z0-9]+$', w) for w in words):
        if not (video.get('imdb') or video.get('show_imdb')):
            # searched by name only: 'Prisoner 951' must not take 'Prison Break', nor
            # 'Ripper Street S05' take 'Stargate SG-1 S05'
            fit = [it for it in results if names_have(it, words)]
        else:
            # searched by id, but a site can still answer with a look-alike title
            # ('The West Wing' for 'How the West Was Won'): drop a result only when its
            # name clearly carries another title
            fit = [it for it in results if not other_title(it, words)]
        if len(fit) < len(results):
            log('dropped %d results for another title (wanted: %s)'
                % (len(results) - len(fit), ' '.join(words)))
        results = fit
    results.sort(key=lambda x: -x['score'])
    return results


_STOP = set('the a an of and in on at to'.split())


def _norm(t):
    return re.sub(r'[^a-z0-9\u0600-\u06ff]+', ' ', (t or '').lower()).split()


def title_words(title):
    return [w for w in _norm(title) if w not in _STOP]


def names_have(it, words):
    names = list(it.get('releases') or []) + [it.get('release') or '', it.get('name') or '',
                                                it.get('title') or '']
    for n in names:
        toks = set(_norm(n))
        if toks and all(w in toks for w in words):
            return True
    return False


def _title_part(name):
    """The words before the season/episode or the year of a release name ('' if none)."""
    toks = _norm(name)
    out = []
    for t in toks:
        if re.match(r'^s\d{1,2}(e\d{1,3})?$', t) or re.match(r'^(19|20)\d{2}$', t) or \
                re.match(r'^\d{3,4}p$', t) or t in ('season', 'complete'):
            break
        out.append(t)
    return [t for t in out if t not in _STOP]


def other_title(it, words):
    """True when every Latin name of the result starts with a title that is not this one."""
    if it.get('provider') == 'najdindex' or it.get('hash_match'):
        return False
    names = [n for n in (list(it.get('releases') or []) + [it.get('release') or ''])
             if n and re.search(r'[A-Za-z]{3}', n)]
    if not names:
        return False
    for n in names:
        tp = _title_part(n)
        if not tp or all(t in words for t in tp) or ''.join(tp) in ''.join(words):
            return False         # no title in it, or this title (shortened, or 'Mob.Land'): keep
    return True


NAMES = {'najdindex': 'فهرس نجد', 'subdl': 'SubDL', 'subsource': 'SubSource', 'opensubtitles': 'OpenSubtitles'}


class DailyLimit(Exception):
    pass


def limited(provider):
    """True while a site has said its free daily downloads are used up."""
    import time
    c = cache_get('limit_%s.json' % provider, 86400)
    try:
        return bool(c) and float(c.decode('utf-8')) > time.time()
    except ValueError:
        return False


def source_limited(item):
    """A Kodi add-on (OpenSubtitles.com ...) that stopped giving files is skipped for a few
    hours, so its pop-up (e.g. «download limit») does not come back for every try."""
    if item.get('provider') == 'kodi':
        return limited('kodi_' + re.sub(r'\W+', '_', item.get('source', '')))
    return limited(item.get('provider', ''))


def limited_names():
    """Names of the sites / add-ons that are resting now (for the message to the viewer)."""
    import time
    out = []
    try:
        from ..common import CACHE_DIR
        for n in os.listdir(CACHE_DIR):
            if n.startswith('limit_') and n.endswith('.json') and limited(n[6:-5]):
                k = n[6:-5]
                out.append(k[5:].replace('_', ' ').strip() if k.startswith('kodi_') else NAMES.get(k, k))
    except Exception:
        pass
    return out


def _note_limit(provider, err):
    import time
    m = re.search(r'retryAfterSeconds"?\s*:\s*(\d+)', err)
    wait = int(m.group(1)) if m else 6 * 3600
    cache_put('limit_%s.json' % provider, str(time.time() + min(wait, 86400)))
    log('%s: daily download limit reached — not used for %d min' % (provider, wait // 60))


def download(item):
    """Returns raw bytes (zip or subtitle file)."""
    prov = item['provider']
    if limited(prov):
        raise DailyLimit('%s: نفد حد التنزيل المجاني اليوم' % NAMES.get(prov, prov))
    try:
        return PROVIDERS[prov].download(item)
    except Exception as e:
        t = str(e)
        if prov == 'kodi' and 'ملف ترجمة' in t:
            # the add-on gave no file (usually its own download limit): rest it, once
            _note_limit('kodi_' + re.sub(r'\W+', '_', item.get('source', '')), '')
        if '429' in t and ('limit' in t.lower() or 'quota' in t.lower()):
            _note_limit(prov, t)
            raise DailyLimit('%s: نفد حد التنزيل المجاني اليوم' % NAMES.get(prov, prov))
        raise


def same_kind(item, video):
    """The subtitle was made for the same kind of copy as the video (BluRay with BluRay,
    WEB with WEB): its timing already fits, nothing needs checking on the sound."""
    try:
        from ..media import release_info
        _rel, v_src = release_info(video)
    except Exception:
        return False
    if not v_src:
        return False
    for rel in item.get('releases') or [item.get('release', '')]:
        if rel and _source(release_tokens(rel)) == v_src:
            return True
    return False
