"""Shared helpers: add-on info, logging, HTTP (stdlib only) and small JSON files in the profile folder."""
import json, os, socket, threading, time, urllib.error, urllib.parse, urllib.request
import xbmc, xbmcaddon, xbmcgui, xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
NAME = ADDON.getAddonInfo('name')
VERSION = ADDON.getAddonInfo('version')
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo('path'))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
ICON = os.path.join(ADDON_PATH, 'icon.png')
FANART = os.path.join(ADDON_PATH, 'fanart.jpg')
USER_AGENT = 'KissKH-Kodi/%s' % VERSION

def log(msg, level=xbmc.LOGINFO):
	xbmc.log('[%s] %s' % (ADDON_ID, msg), level)

def setting_int(key, default=0):
	try: return int(ADDON.getSetting(key) or default)
	except ValueError: return default

def notify(text, time_ms=4000):
	xbmcgui.Dialog().notification(NAME, text, ICON, time_ms)

def ok(text):
	xbmcgui.Dialog().ok(NAME, text)

_getaddrinfo = socket.getaddrinfo
def _ipv4_first(*args, **kwargs):
	"""IPv4 addresses before IPv6 ones (same fix as My Running Man: on the test TV HTTPS over IPv6 hung, so every
	request first waited out a connect timeout per IPv6 address). IPv6 stays as the fallback."""
	return sorted(_getaddrinfo(*args, **kwargs), key=lambda info: info[0] != socket.AF_INET)
socket.getaddrinfo = _ipv4_first

def request(url, params=None, headers=None, timeout=15):
	"""(status, body bytes). HTTP errors come back as their status; network errors raise OSError."""
	if params: url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
	hdrs = {'User-Agent': USER_AGENT, 'Accept': 'application/json, */*'}
	hdrs.update(headers or {})
	req = urllib.request.Request(url, headers=hdrs)
	start, status = time.monotonic(), 'error'
	try:
		with urllib.request.urlopen(req, timeout=timeout) as r:
			status = r.status
			return r.status, r.read()
	except urllib.error.HTTPError as e:
		status = e.code
		return e.code, e.read()
	finally: # path only: the query string holds the request token
		log('GET %s -> %s in %.2fs' % (url.split('?')[0], status, time.monotonic() - start))

def probe(url, headers=None, timeout=8, size=4096):
	"""(status, first bytes) of a URL without downloading the rest. Network errors raise OSError."""
	hdrs = {'User-Agent': USER_AGENT, 'Range': 'bytes=0-%d' % (size - 1)}
	hdrs.update(headers or {})
	start, status = time.monotonic(), 'error'
	try:
		with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=timeout) as r:
			status = r.status
			return r.status, r.read(size)
	except urllib.error.HTTPError as e:
		status = e.code
		return e.code, b''
	finally: log('PROBE %s -> %s in %.2fs' % (url.split('?')[0], status, time.monotonic() - start))

def profile_path(name):
	os.makedirs(PROFILE, exist_ok=True)
	return os.path.join(PROFILE, name)

def read_json(name, default):
	try:
		with open(profile_path(name), encoding='utf-8') as f: return json.load(f)
	except (OSError, ValueError): return default

def write_json(name, value):
	path = profile_path(name)
	tmp = '%s.%d.%d.tmp' % (path, os.getpid(), threading.get_ident()) # own name: writers can overlap (threads, plugin runs)
	with open(tmp, 'w', encoding='utf-8') as f: json.dump(value, f)
	os.replace(tmp, path)
