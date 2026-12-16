"""kisskh.co's JSON API: the same requests the site's own pages make. Nothing here needs a login.

Lists and show details are plain GETs. The video link and the subtitle list of an episode need a `kkey` request
token; token() builds it the way the site's player does. If the site changes that recipe the two keyed requests answer
403 and SiteChanged is raised; the constants in SITE then need updating (see START-HERE-SETUP.md, KissKH)."""
import json, threading, time
from . import aes
from urllib.parse import urljoin, urlsplit
from .common import log, probe, read_json, request, write_json

BASE = 'https://kisskh.co/'
API = BASE + 'api/'
# values read from the site's player script on 2026-12-16 (app 2.8.10)
SITE = {'app_ver': '2.8.10', 'platform_ver': '4830201', 'app_name': 'kisskh', 'salt': 'mg3c3b04ba',
	'video_guid': '62f176f3bb1b5b8e70e39932ad34a0c7', 'sub_guid': 'VgV52sWhwvBSf8BsM3BRY9weWiiCbtGp',
	'key': '4f6bdaa39e2f8cb07f5e722d9edef314', 'iv': '01504af356e619cf2e42bba68c3f70f9'}

LIST_TTL, SHOW_TTL, CACHE_FILE, CACHE_MAX = 10 * 60, 10 * 60, 'cache.json', 60
# explore filters, as the site's library page names them
REGIONS = ((0, 'All regions'), (2, 'South Korea'), (1, 'China'), (3, 'Japan'), (5, 'Thailand'), (4, 'Hong Kong'),
	(7, 'Taiwan'), (8, 'Philippines'), (6, 'United States'))
TYPES = ((0, 'Series and movies'), (1, 'Series'), (2, 'Movies'), (3, 'Anime'))
ORDERS = ((1, 'Most popular'), (2, 'Last updated'), (3, 'Newest release'))
PAGE_SIZE = 10 # fixed by the site
VIDEO_TIMEOUT, PROBE_SIZE = 8, 4096

_cache_lock = threading.Lock() # Browse loads several pages at once

class ApiError(Exception):
	"""The site could not be reached or answered with an error."""

class SiteChanged(ApiError):
	"""A keyed request was refused: the site changed how its request token is made."""

class VideoUnavailable(ApiError):
	"""The site gave a video link, but the server behind it does not answer."""

def _hash(text):
	"""The site's checksum: h = (h << 5) - h + code, where only the shift wraps to 32 bits (JavaScript numbers)."""
	h = 0
	for ch in text:
		shifted = ((h & 0xffffffff) << 5) & 0xffffffff
		if shifted >= 0x80000000: shifted -= 0x100000000
		h = shifted - h + ord(ch)
	return h

def token(episode_id, guid):
	"""The `kkey` for one episode: the fields below joined with |, with their checksum put in front, AES-CBC encrypted,
	as upper-case hex."""
	name = SITE['app_name']
	fields = ['', str(episode_id), '', SITE['salt'], SITE['app_ver'], guid, SITE['platform_ver'],
		name, name.lower(), name, name, name, name, '00', '']
	fields.insert(1, str(_hash('|'.join(fields))))
	cipher = aes.Cipher(bytes.fromhex(SITE['key']), bytes.fromhex(SITE['iv']))
	return cipher.encrypt('|'.join(fields).encode('latin-1')).hex().upper()

def _get(path, params=None, ttl=0):
	"""Parsed JSON of an API path. ttl > 0: answers are kept that long in the profile folder (every menu is a new
	Python process, so memory alone would not help); a stale copy is used when the site fails."""
	key = path + '?' + '&'.join('%s=%s' % kv for kv in sorted((params or {}).items()))
	cache = read_json(CACHE_FILE, {}) if ttl else {}
	hit = cache.get(key)
	if hit and time.time() - hit[0] < ttl: return hit[1]
	try:
		status, raw = request(API + path, params=params, headers={'Referer': BASE})
		if status != 200: raise ApiError('kisskh.co answered %s' % status)
		data = json.loads(raw.decode('utf-8'))
	except (OSError, ValueError, ApiError) as e:
		if hit:
			log('%s failed (%r): using the saved copy' % (path, e))
			return hit[1]
		if isinstance(e, ApiError): raise
		raise ApiError('kisskh.co could not be reached (%s)' % type(e).__name__)
	if ttl:
		with _cache_lock:
			cache = read_json(CACHE_FILE, {}) # again: another thread may have saved its answer meanwhile
			cache[key] = [time.time(), data]
			if len(cache) > CACHE_MAX: # drop the oldest answers
				for old in sorted(cache, key=lambda k: cache[k][0])[:len(cache) - CACHE_MAX]: del cache[old]
			write_json(CACHE_FILE, cache)
	return data

def _shows(rows):
	return [{'id': r['id'], 'title': (r.get('title') or '').strip(), 'thumb': _https(r.get('thumbnail') or ''),
		'episodes': r.get('episodesCount') or 0, 'label': (r.get('label') or '').strip()}
		for r in rows or [] if r.get('id')]

def _https(url):
	return 'https://' + url[7:] if url.startswith('http://') else url

def search(query):
	return _shows(_get('DramaList/Search', {'q': query, 'type': 0}))

FEEDS = {'latest': ('DramaList/LastUpdate', {'ispc': 'false'}), 'popular': ('DramaList/MostView', {'ispc': 'false', 'c': 1}),
	'top': ('DramaList/TopRating', {'ispc': 'false'}), 'upcoming': ('DramaList/Upcoming', {'ispc': 'false'})}

def feed(name):
	"""One of the site's home page rows (20 shows)."""
	path, params = FEEDS[name]
	return _shows(_get(path, params, ttl=LIST_TTL))

def explore(page=1, region=0, kind=0, order=1):
	"""(shows, total count) of one library page."""
	data = _get('DramaList/List', {'page': page, 'type': kind, 'sub': 0, 'country': region, 'status': 0, 'order': order}, ttl=LIST_TTL)
	return _shows(data.get('data')), int(data.get('totalCount') or 0)

def show(show_id):
	"""Details of one show; episodes oldest first: {'id', 'number' (int when whole), 'subs' (subtitle count)}."""
	d = _get('DramaList/Drama/%d' % int(show_id), {'isq': 'false'}, ttl=SHOW_TTL)
	episodes = []
	for e in d.get('episodes') or []:
		number = e.get('number') or 0
		episodes.append({'id': e['id'], 'number': int(number) if float(number).is_integer() else number, 'subs': e.get('sub') or 0})
	episodes.sort(key=lambda e: e['number'])
	return {'id': d.get('id'), 'title': (d.get('title') or '').strip(), 'thumb': _https(d.get('thumbnail') or ''),
		'plot': (d.get('description') or '').strip(), 'country': d.get('country') or '', 'status': d.get('status') or '',
		'type': d.get('type') or '', 'date': (d.get('releaseDate') or '')[:10], 'episodes': episodes}

def _keyed(path, params):
	status, raw = request(API + path, params=params, headers={'Referer': BASE})
	if status == 403: raise SiteChanged('kisskh.co refused the request (403)')
	if status != 200: raise ApiError('kisskh.co answered %s' % status)
	try: return json.loads(raw.decode('utf-8'))
	except ValueError: raise ApiError('kisskh.co sent an unreadable answer')

def stream(episode_id):
	"""{'url': direct video (HLS playlist or MP4) or '', 'hls': bool, 'embed': third-party player page or ''}."""
	try:
		d = _keyed('DramaList/Episode/%d.png' % int(episode_id),
			{'err': 'false', 'ts': 'null', 'time': 'null', 'kkey': token(episode_id, SITE['video_guid'])})
	except OSError as e: raise ApiError('kisskh.co could not be reached (%s)' % type(e).__name__)
	url = _https((d.get('Video') or '').strip())
	if url.startswith('//'): url = 'https:' + url
	return {'url': url, 'hls': '.m3u8' in url.split('?')[0].lower(), 'embed': d.get('ThirdParty') or ''}

def subtitles(episode_id):
	"""[{'url', 'label', 'lang', 'default'}]; empty when the episode has none."""
	try: rows = _keyed('Sub/%d' % int(episode_id), {'kkey': token(episode_id, SITE['sub_guid'])})
	except OSError as e: raise ApiError('kisskh.co could not be reached (%s)' % type(e).__name__)
	return [{'url': r['src'], 'label': r.get('label') or '', 'lang': (r.get('land') or '').lower(), 'default': bool(r.get('default'))}
		for r in rows or [] if r.get('src')]

def check_video(url, hls, headers):
	"""Raises VideoUnavailable when the video server does not answer. Kodi itself would wait 30 seconds and then only say
	"Playback failed" (seen on the TV with an old show, 2026-12-16). HLS: the playlist and the first file it names, which
	is often on another server, are both tried. Costs one or two small requests before every start."""
	def first_bytes(link):
		host = urlsplit(link).netloc
		try: status, raw = probe(link, headers=headers, timeout=VIDEO_TIMEOUT, size=PROBE_SIZE)
		except OSError as e: raise VideoUnavailable('%s does not answer (%s)' % (host, type(e).__name__))
		if status not in (200, 206): raise VideoUnavailable('%s answered %s' % (host, status))
		return raw
	raw = first_bytes(url)
	if not hls: return
	lines = raw.decode('utf-8', 'replace').split('\n')
	if not lines[0].strip().startswith('#EXTM3U'): raise VideoUnavailable('%s sent no playlist' % urlsplit(url).netloc)
	if len(raw) >= PROBE_SIZE: lines = lines[:-1] # the last line may be cut off
	first = next((l.strip() for l in lines if l.strip() and not l.startswith('#')), None)
	if first:
		seg = first_bytes(urljoin(url, first))
		if seg[:8] == b'\x89PNG\r\n\x1a\n': log('first segment starts with a PNG header (%d bytes read): the proxy removes it' % len(seg))
