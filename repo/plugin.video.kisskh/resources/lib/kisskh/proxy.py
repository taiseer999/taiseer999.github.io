"""A small local HTTP proxy for kisskh.co's HLS streams.

Why: the video servers name their segments *.png (and may put a fake PNG header in front of the MPEG-TS data).
Kodi's FFmpeg (7.1+, 9.x on Piers) refuses HLS segments whose extension is not a media one (allowed_segment_extensions /
extension_picky), so playback stops with "OpenDemuxStream - Error creating demuxer" although every URL answers 200.
Kodi cannot pass those FFmpeg options from an add-on, so the add-on serves the stream itself:
  /p/<url>.m3u8   the playlist, with every URI (variants, segments, keys, init maps) pointing back here
  /s/<url>.<ext>  a segment, with anything before the first MPEG-TS sync bytes dropped
  /k/<url>.bin    an AES key or an init map, passed through unchanged
<url> is the upstream URL in URL-safe base64. It must not be a query string: FFmpeg guesses a segment's format from the
end of the whole URL, and "...?u=...seg.png" is probed as a PNG image.
The site's headers (User-Agent, Referer) are added here, so Kodi gets a plain http://127.0.0.1 URL.
The server lives in the plugin process that resolved the episode, until that playback ends (see serve_until_stopped)."""
import base64, re, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import xbmc
from .common import log

TS_PACKET, SCAN_LIMIT, CHUNK, TIMEOUT = 188, 64 * 1024, 64 * 1024, 20
MEDIA_EXTS = {'ts', 'm4s', 'mp4', 'm4v', 'aac', 'm4a', 'mp3', 'vtt', 'webvtt'}
_URI_ATTR = re.compile(r'URI="([^"]+)"')

def ts_start(data):
	"""Offset of the first MPEG-TS packet in data (three sync bytes 188 apart), or None when there is none."""
	limit = min(len(data) - 2 * TS_PACKET, SCAN_LIMIT)
	for i in range(max(limit, 0)):
		if data[i] == 0x47 and data[i + TS_PACKET] == 0x47 and data[i + 2 * TS_PACKET] == 0x47: return i
	return None

def _ext(url):
	ext = urllib.parse.urlsplit(url).path.rsplit('/', 1)[-1]
	return ext.rsplit('.', 1)[-1].lower() if '.' in ext else ''

def pack(url):
	return base64.urlsafe_b64encode(url.encode('utf-8')).decode('ascii').rstrip('=')

def unpack(token):
	return base64.urlsafe_b64decode(token + '=' * (-len(token) % 4)).decode('utf-8')

def rewrite(text, base):
	"""The playlist text with its URIs pointing at this proxy (root-relative, so no host or port is needed here)."""
	q = lambda u: pack(urllib.parse.urljoin(base, u))
	is_master = '#EXT-X-STREAM-INF' in text
	fmp4 = '#EXT-X-MAP' in text
	out, next_is_variant = [], False
	for line in text.splitlines():
		s = line.strip()
		if not s:
			out.append(line)
			continue
		if s.startswith('#'):
			if s.startswith('#EXT-X-MEDIA') and 'URI="' in s: # alternative audio / subtitle playlists
				s = _URI_ATTR.sub(lambda m: 'URI="/p/%s.m3u8"' % q(m.group(1)), s)
			elif s.startswith(('#EXT-X-KEY', '#EXT-X-SESSION-KEY', '#EXT-X-MAP')) and 'URI="' in s:
				s = _URI_ATTR.sub(lambda m: 'URI="/k/%s.bin"' % q(m.group(1)), s)
			next_is_variant = s.startswith('#EXT-X-STREAM-INF')
			out.append(s)
			continue
		if is_master or next_is_variant: out.append('/p/%s.m3u8' % q(s))
		else:
			ext = _ext(s)
			if ext not in MEDIA_EXTS: ext = 'm4s' if fmp4 else 'ts'
			out.append('/s/%s.%s' % (q(s), ext))
		next_is_variant = False
	return '\n'.join(out) + '\n'

class _Handler(BaseHTTPRequestHandler):
	protocol_version = 'HTTP/1.0'
	server_version = 'KissKH-proxy'

	def log_message(self, *args): pass

	def _upstream(self, url):
		return urllib.request.urlopen(urllib.request.Request(url, headers=self.server.headers), timeout=TIMEOUT)

	def _reply(self, status, ctype, body=b'', length=None):
		self.send_response(status)
		self.send_header('Content-Type', ctype)
		self.send_header('Content-Length', str(len(body) if length is None else length))
		self.end_headers()
		if body: self.wfile.write(body)

	def do_GET(self):
		self.server.last_request = time.monotonic()
		kind, _, rest = urllib.parse.urlsplit(self.path).path.lstrip('/').partition('/')
		try: url = unpack(rest.rsplit('.', 1)[0])
		except ValueError: url = ''
		if kind not in ('p', 's', 'k') or not url.startswith(('http://', 'https://')): return self._reply(400, 'text/plain')
		try:
			if kind == 'p': self._playlist(url)
			elif kind == 's': self._segment(url)
			else: self._passthrough(url)
		except urllib.error.HTTPError as e:
			log('proxy: %s answered %s' % (urllib.parse.urlsplit(url).netloc, e.code), xbmc.LOGWARNING)
			try: self._reply(e.code, 'text/plain')
			except OSError: pass
		except (OSError, ValueError) as e: # upstream timeout, or Kodi closed the connection (seek, stop)
			if isinstance(e, (BrokenPipeError, ConnectionResetError)): return
			log('proxy: %s: %r' % (urllib.parse.urlsplit(url).netloc, e), xbmc.LOGWARNING)
			try: self._reply(502, 'text/plain') # fails harmlessly when the reply had already started
			except OSError: pass

	def _playlist(self, url):
		with self._upstream(url) as r:
			final, text = r.geturl(), r.read().decode('utf-8', 'replace')
		if not text.lstrip().startswith('#EXTM3U'): raise ValueError('not a playlist')
		self.server.encrypted = self.server.encrypted or bool(re.search(r'#EXT-X-KEY:.*METHOD=(?!NONE)', text))
		self._reply(200, 'application/vnd.apple.mpegurl', rewrite(text, final).encode('utf-8'))

	def _passthrough(self, url):
		with self._upstream(url) as r: body = r.read()
		self._reply(200, 'application/octet-stream', body)

	def _segment(self, url):
		with self._upstream(url) as r:
			length = r.headers.get('Content-Length')
			head = r.read(SCAN_LIMIT + 2 * TS_PACKET)
			skip = 0
			if not self.server.encrypted: # encrypted bytes cannot be searched for sync bytes
				found = ts_start(head)
				skip = found or 0
				if skip and not self.server.logged_skip:
					self.server.logged_skip = True
					log('proxy: segments carry %d bytes before the video (%s); removing them' % (skip, head[:8]))
			head = head[skip:]
			total = int(length) - skip if length and length.isdigit() else None
			if total is None: # unknown size: read it all so Kodi gets a Content-Length
				body = head + r.read()
				return self._reply(200, 'video/mp2t', body)
			self._reply(200, 'video/mp2t', length=total)
			self.wfile.write(head)
			while True:
				chunk = r.read(CHUNK)
				if not chunk: break
				self.wfile.write(chunk)

class Proxy:
	def __init__(self, headers):
		self.server = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
		self.server.daemon_threads = True
		self.server.headers = dict(headers)
		self.server.encrypted = False
		self.server.logged_skip = False
		self.server.last_request = time.monotonic()
		self.port = self.server.server_address[1]
		threading.Thread(target=self.server.serve_forever, name='kisskh-proxy', daemon=True).start()
		log('proxy: listening on 127.0.0.1:%d' % self.port)

	def url(self, playlist):
		return 'http://127.0.0.1:%d/p/%s.m3u8' % (self.port, pack(playlist))

	def serve_until_stopped(self, start_timeout=60):
		"""Keep this process (and so the proxy) alive while Kodi plays from it. Ends when Kodi quits, playback stops or
		moves to another item, or playback has not started after start_timeout seconds."""
		monitor, player, mark = xbmc.Monitor(), xbmc.Player(), '127.0.0.1:%d/' % self.port
		def ours():
			try: return player.isPlaying() and mark in player.getPlayingFile()
			except RuntimeError: return False
		started = time.monotonic()
		while not monitor.abortRequested() and not ours():
			if time.monotonic() - started > start_timeout or monitor.waitForAbort(0.5): break
		while not monitor.abortRequested() and ours():
			if monitor.waitForAbort(1): break
		self.stop()

	def stop(self):
		try:
			self.server.shutdown()
			self.server.server_close()
		except OSError: pass
		log('proxy: stopped (port %d)' % self.port)
