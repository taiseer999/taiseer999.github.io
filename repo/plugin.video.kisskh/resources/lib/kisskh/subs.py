"""Subtitles of an episode, saved as .srt files Kodi can load.

Most of the site's subtitle files are plain SubRip. Files ending in .txt or .txt1 (and any other non-.srt name) are
SubRip too, but every text line is AES-encrypted and base64-coded; the site's player decodes them line by line with
one of three fixed keys picked by the file extension. decode() does the same."""
import base64, binascii, os, re, shutil
from concurrent.futures import ThreadPoolExecutor
from . import aes
from .common import log, profile_path, request

# extension -> (key, iv), read from the site's subtitle scripts on 2026-12-16; '' is the site's fallback for other names
_KEYS = {'txt': (b'8056483646328763', b'6852612370185273'),
	'txt1': (b'AmSmZVcH93UQUezi', b'ReBKWW8cqdjPEnF6'),
	'': (b'sWODXX04QRTkHdlZ', b'8pwhapJeC4hrS9hO')}
_BASE64 = re.compile(r'[A-Za-z0-9+/]{20,}={0,2}')
_TIMING = re.compile(r'\d+:\d+:\d+[,.]\d+\s*-->')
MAX_SIZE = 2 * 1024 * 1024

def extension(url):
	return url.split('#')[0].split('?')[0].rsplit('.', 1)[-1].lower()

def decode(text, ext):
	"""SubRip text with its encrypted lines made readable. Lines that are not encrypted (numbers, timings, plain text)
	pass through unchanged, so a file that is plain after all comes out as it went in."""
	if ext in ('srt', 'vtt'): return text
	cipher = aes.Cipher(*_KEYS.get(ext, _KEYS['']))
	out = []
	for line in text.splitlines():
		stripped = line.strip()
		if stripped and not _TIMING.match(stripped) and _BASE64.fullmatch(stripped):
			try: # a decoded line can hold several lines; an empty one in between would end the cue early
				line = re.sub(r'\s*\n\s*', '\n', cipher.decrypt(base64.b64decode(stripped)).decode('utf-8').strip())
			except (ValueError, binascii.Error): pass # not encrypted after all
		out.append(line)
	return '\n'.join(out) + '\n'

def _fetch(sub, folder, index):
	try:
		status, raw = request(sub['url'], timeout=10)
		if status != 200 or not raw or len(raw) > MAX_SIZE: raise ValueError('status %s, %d bytes' % (status, len(raw or b'')))
		text = decode(raw.decode('utf-8-sig', 'replace'), extension(sub['url']))
		if '-->' not in text: raise ValueError('not a subtitle file')
		# Kodi reads the language from the file name: <anything>.<language code>.srt
		path = os.path.join(folder, '%d.%s.srt' % (index, re.sub(r'[^a-z-]', '', sub['lang']) or 'und'))
		with open(path, 'w', encoding='utf-8') as f: f.write(text)
		return path
	except (OSError, ValueError) as e:
		log('subtitle %s (%s) skipped: %r' % (sub['label'], extension(sub['url']), e))
		return None

def download(subs, wanted):
	"""Paths of the saved .srt files. wanted: 'all', or a language code (that language only; when the episode does not
	have it, the site's default one). The file for the site's default language comes first, so Kodi turns that one on."""
	if wanted != 'all':
		subs = [s for s in subs if s['lang'] == wanted] or [s for s in subs if s['default']][:1] or subs[:1]
	subs = sorted(subs, key=lambda s: not (s['lang'] == wanted or (wanted == 'all' and s['default'])))
	folder = profile_path('subs')
	shutil.rmtree(folder, ignore_errors=True) # the previous episode's files
	os.makedirs(folder, exist_ok=True)
	if not subs: return []
	with ThreadPoolExecutor(max_workers=min(6, len(subs))) as pool:
		paths = list(pool.map(lambda pair: _fetch(pair[1], folder, pair[0]), enumerate(subs)))
	return [p for p in paths if p]
