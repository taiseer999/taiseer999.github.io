# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers: paths, strings, settings, http and text normalising."""
import gzip
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ID = 'plugin.video.ablive'
BASE = 'plugin://%s/' % ID
UA = 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
_SECRET = re.compile(r'((?:username|password|user|pass|token)=)[^&\s|]+', re.I)
_PATHCRED = re.compile(r'(https?://[^/\s]+/(?:(?:live|movie|series|timeshift)/)?)[^/\s]+/[^/\s]+/(?=\d)', re.I)


def addon():
    return xbmcaddon.Addon(ID)


def path(*parts):
    return os.path.join(xbmcvfs.translatePath('special://home/addons/%s/' % ID), *parts)


def profile(*parts):
    root = xbmcvfs.translatePath('special://profile/addon_data/%s/' % ID)
    os.makedirs(root, exist_ok=True)
    return os.path.join(root, *parts)


def safe(text):
    """Text without logins: links go to kodi.log only through here."""
    return _PATHCRED.sub(r'\1***/***/', _SECRET.sub(r'\1***', str(text)))


def log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AB Live] %s' % safe(msg), level)


def warn(msg):
    log(msg, xbmc.LOGWARNING)


def T(sid):
    return addon().getLocalizedString(sid)


def arabic():
    return xbmc.getLanguage(xbmc.ISO_639_1).lower().startswith('ar')


def setting(key, default=''):
    return addon().getSetting(key) or default


def flag(key, default=False):
    value = addon().getSetting(key)
    return default if value == '' else value.lower() == 'true'


def number(key, default):
    try:
        return int(float(addon().getSetting(key)))
    except (TypeError, ValueError):
        return default


def notify(msg, icon=xbmcgui.NOTIFICATION_INFO, ms=4000):
    xbmcgui.Dialog().notification('AB Live', msg, icon, ms)


def url(**kw):
    return BASE + '?' + urllib.parse.urlencode({k: v for k, v in kw.items() if v not in (None, '')})


def home():
    return xbmcgui.Window(10000)


def touch(*which):
    """Ask the skin's rows to load again (their paths carry these properties)."""
    stamp = str(int(time.time()))
    for name in which or ('Live', 'Sports', 'Vod'):
        home().setProperty('ABLive.Reload.%s' % name, stamp)


# ---- json files -------------------------------------------------------------

_LOCK = threading.RLock()


def read_json(name, default):
    try:
        with open(profile(name), 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(name, data):
    with _LOCK:
        target = profile(name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        part = '%s.%d.part' % (target, threading.get_ident())
        with open(part, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(part, target)


# ---- pictures ----------------------------------------------------------------

_PICS = {'at': 0, 'dead': frozenset()}


def pic_host(link):
    return link.split('/', 3)[2].split('@')[-1].lower() if link[:4] == 'http' and link.count('/') > 2 else ''


def link(text):
    """The first web address in what somebody typed or pasted, '' without one. A link has no spaces and no Arabic in
    it: what follows came along by accident."""
    m = re.search(r'https?://[!-~]+', text or '', re.I)
    return m.group(0) if m else ''


def known(row):
    """A row without its picture when the server it is on does not answer (refresh.pictures finds that out). Kodi would
    wait up to a minute for each one, with the few workers that also have to tell everybody that a channel started."""
    if time.time() - _PICS['at'] > 60:
        _PICS.update(at=time.time(), dead=frozenset(read_json('pics.json', {}).get('dead', ())))
    if _PICS['dead']:
        for k in ('logo', 'icon'):
            if row.get(k) and pic_host(row[k]) in _PICS['dead']:
                row[k] = ''
    return row


# ---- http -------------------------------------------------------------------

class HttpError(Exception):
    def __init__(self, code, text=''):
        super().__init__('HTTP %s %s' % (code, text))
        self.code = code


def _open(link, headers=None, timeout=20):
    head = {'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Accept': '*/*'}
    head.update(headers or {})
    try:
        return urllib.request.urlopen(urllib.request.Request(link, headers=head), timeout=timeout)
    except urllib.error.HTTPError as e:
        raise HttpError(e.code)


def get(link, headers=None, timeout=20, limit=64 * 1024 * 1024):
    with _open(link, headers, timeout) as r:
        data = r.read(limit + 1)
        if len(data) > limit:
            raise ValueError('reply too large')
    return gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data


def get_json(link, headers=None, timeout=20):
    return json.loads(get(link, headers, timeout).decode('utf-8', 'replace'))


def download(link, target, headers=None, timeout=60, abort=None):
    """Stream a link (or a local / network file) to target. A reply that is cut off raises."""
    if not re.match(r'https?://', link, re.I):
        if not xbmcvfs.copy(link, target):
            raise OSError('cannot read %s' % link)
        return
    with _open(link, headers, timeout) as r, open(target, 'wb') as f:
        want, got = r.headers.get('Content-Length'), 0
        while True:
            if abort and abort():
                raise InterruptedError('aborted')
            chunk = r.read(262144)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
        if want and want.isdigit() and got < int(want):
            raise OSError('cut off at %d of %s bytes' % (got, want))


def opener(target):
    """A downloaded file as a binary stream, unzipped when it is gzip or xz."""
    with open(target, 'rb') as f:
        magic = f.read(6)
    if magic[:2] == b'\x1f\x8b':
        return gzip.open(target, 'rb')
    if magic == b'\xfd7zXZ\x00':
        import lzma
        return lzma.open(target, 'rb')
    return open(target, 'rb')


# ---- text -------------------------------------------------------------------

_AR = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ئ': 'ي', 'ؤ': 'و', 'ة': 'ه',
                     'ـ': None, 'گ': 'ك', 'ک': 'ك', 'ی': 'ي', 'ڤ': 'ف', 'پ': 'ب', 'چ': 'ج'})
_POINTS = re.compile('[\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]')
_NOT = re.compile(r'[^0-9a-z\u0621-\u064a]+')
_INITIALS = re.compile(r'\b(?:[A-Za-z]\.){2,}[A-Za-z]?')


def norm(text):
    """Lower case, no accents or diacritics, Arabic letter forms unified, words between single spaces."""
    s = _INITIALS.sub(lambda m: m.group(0).replace('.', ''), text or '')
    if not s.isascii():                         # most titles need far less than the full treatment
        s = s.translate(_AR)
        if not unicodedata.is_normalized('NFKD', s):
            s = unicodedata.normalize('NFKD', s).translate(_AR)
        s = _POINTS.sub('', s)
    return ' %s ' % _NOT.sub(' ', s.lower().replace('&', ' and ')).strip()


_QUALITY = re.compile(r'\b(4k|uhd|fhd|hd|sd|hevc|h265|h264|x265|1080p?|720p?|(?:2160|576|540|480|432|360|240)p|50fps|60fps|raw|vip|backup|low|hq|multi)\b')


_MARKS = re.compile('[\u24b6-\u24e9]')


def no_marks(name):
    """A name without the circled letters public playlists add (SD, geo-blocked, YouTube)."""
    return ' '.join(_MARKS.sub(' ', name or '').split())


_NOTES = re.compile(r'\s*(\[(geo-?blocked|not 24/7|offline)\]|\(\d{3,4}[pi]\))', re.I)


def show_name(name):
    """A channel's name as the screens show it: quality and notes have places of their own there."""
    return _NOTES.sub('', no_marks(name)).strip() or name


_LOOSE_WORDS = {'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6'}
_LOOSE_ALIAS = {'aliraqia': 'aliraqiya', 'news': 'beinsportsnews', 'beinsportsfta': 'beinsports', 'beinsports66': 'beinsports6', 'abudhabitv': 'abudhabi', 'ktv1': 'kuwait1', 'ktv2': 'kuwait2',
                'saudi1': 'saudi', 'alsaudiya': 'saudi', 'ertu1': 'alawla', 'jordantv': 'jordan', 'lbcinternational': 'lbc', 'abudhabisports1': 'adsports1',
                'abudhabisports2': 'adsports2', 'skynewsarabialive': 'skynewsarabia', 'qatartelevision': 'qatar', 'bahrain': 'bahrain', 'omantv': 'oman', 'rotanakhaleejiah': 'rotanakhalijia',
                'alhayattv': 'alhayah', 'alikhbaria': 'saudialekhbariya', 'almamlakatv': 'almamlaka'}


def loose(ident):
    """One spelling for 'MBC1.ae@SD', 'MBC.1.HD.ae' and 'en:.MBC.1.ae': guides and playlists write ids their own way."""
    s = re.sub(r'@.*$', '', (ident or '').strip())
    s = re.sub(r'\.(?:[a-z]{2}|bein)$', '', s, flags=re.I)
    s = re.sub(r'^(?:en|ar):\.?|^(?:logos-_|new_)', '', s, flags=re.I)
    s = re.sub(r'(_|\.)(ar|en)$', '', re.sub(r'bein\.com', '', s, flags=re.I), flags=re.I)
    s = re.sub(r'digital|mono(-d)?-\d+|mono|_h?hdr?$', ' ', s, flags=re.I)
    s = re.sub(r'(?<=[a-z])(?=[A-Z0-9])|(?<=[A-Za-z])(?=\d)', ' ', s)
    out = ''
    for word in norm(s).split():
        if word in ('hd', 'fhd', 'tv', 'channel', 'live'):
            continue
        word = _LOOSE_WORDS.get(word, word.lstrip('0') if word.isdigit() else word)
        out += word
    return _LOOSE_ALIAS.get(out, out)


ARAB = frozenset('ae sa qa kw bh om ye iq sy lb jo ps eg sd ly tn dz ma mr so dj km'.split())


def country(ident):
    """'fr' of 'France24Arabic.fr@SD', '' when an id does not say."""
    m = re.search(r'\.([a-z]{2})(?:@.*)?$', (ident or '').strip(), re.I)
    return m.group(1).lower() if m else ''


def same_land(a, b):
    """Two countries that may well carry one channel. Most Arabic channels are for all Arab countries."""
    return not a or not b or a == b or (a in ARAB and b in ARAB)


def base_name(name):
    """The channel behind a name: 'AR| beIN SPORTS 1 FHD' and 'beIN Sports 1 HD' are one channel."""
    s = re.sub(r'^\s*[\[(|]?\s*[A-Za-z]{2,4}\s*[\])|:]\s*', '', no_marks(name))
    s = norm(s.replace('+', ' plus '))
    return ' '.join(_QUALITY.sub(' ', s).split())


def quality(name):
    n = norm(name)
    for words, score in ((('4k', 'uhd', '2160p'), 4), (('fhd', '1080p', '1080'), 3), (('hd', '720p', '720'), 2),
                         (('sd', 'low', '480p'), 0)):
        if any(' %s ' % w in n for w in words):
            return score
    return 1


def clock(ts):
    fmt = xbmc.getRegion('time').replace(':%S', '').replace('%H%H', '%H')
    try:
        return time.strftime(fmt, time.localtime(ts)) if '%' in fmt else time.strftime('%H:%M', time.localtime(ts))
    except ValueError:
        return time.strftime('%H:%M', time.localtime(ts))


def day(ts):
    """'Today', 'Tomorrow', 'Yesterday' or the weekday and date, in the add-on's language."""
    d, now = time.localtime(ts), time.time()
    for diff, sid in ((0, 30120), (86400, 30121), (-86400, 30122)):
        n = time.localtime(now + diff)
        if (d.tm_year, d.tm_yday) == (n.tm_year, n.tm_yday):
            return T(sid)
    return '%s %d/%d' % (xbmc.getLocalizedString(11 + d.tm_wday), d.tm_mday, d.tm_mon)
