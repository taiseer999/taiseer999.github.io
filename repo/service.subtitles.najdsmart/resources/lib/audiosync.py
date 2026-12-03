# -*- coding: utf-8 -*-
"""Audio-based sync: listen to the video's audio track with ffmpeg, detect where
people speak, and align the subtitle to that speech.

ffmpeg decodes the audio to 8 kHz mono PCM (speech band only); voice activity is
detected per 20 ms frame with an adaptive energy threshold; the resulting speech
segments become a 'reference' for sync.align()."""
import array
import glob
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse

try:
    import audioop  # C speed-up (Python <= 3.12, which Kodi 21 uses)
except ImportError:  # pragma: no cover
    audioop = None

from .subtitle import Cue

_SUMPROD = getattr(math, 'sumprod', None)

RATE = 8000
FRAME_MS = 20
FRAME_BYTES = RATE * FRAME_MS // 1000 * 2


class AudioSyncError(Exception):
    pass


# ------------------------------------------------------------------ ffmpeg
ADDON_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUNDLED = os.path.join(ADDON_DIR, 'bin', 'windows', 'ffmpeg.exe')


def find_ffmpeg(configured=''):
    cands = []
    if configured:
        cands.append(configured)
        if os.path.isdir(configured):
            cands += [os.path.join(configured, 'ffmpeg.exe'), os.path.join(configured, 'ffmpeg'),
                      os.path.join(configured, 'bin', 'ffmpeg.exe')]
    if sys.platform.startswith('win'):
        cands.append(BUNDLED)                     # built into the add-on
    w = shutil.which('ffmpeg')
    if w:
        cands.append(w)
    if sys.platform.startswith('win'):
        la = os.environ.get('LOCALAPPDATA', '')
        pf = os.environ.get('ProgramFiles', r'C:\Program Files')
        cands += [os.path.join(la, 'Microsoft', 'WinGet', 'Links', 'ffmpeg.exe')]
        cands += glob.glob(os.path.join(la, 'Microsoft', 'WinGet', 'Packages', '*FFmpeg*', '*', 'bin', 'ffmpeg.exe'))
        cands += [r'C:\ffmpeg\bin\ffmpeg.exe', os.path.join(pf, 'ffmpeg', 'bin', 'ffmpeg.exe'),
                  r'C:\ProgramData\chocolatey\bin\ffmpeg.exe',
                  os.path.join(os.environ.get('USERPROFILE', ''), 'scoop', 'shims', 'ffmpeg.exe')]
    else:
        cands += ['/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/opt/homebrew/bin/ffmpeg',
                  '/storage/.kodi/addons/tools.ffmpeg-tools/bin/ffmpeg']
        try:   # Piers edition: CoreELEC's ffmpeg-tools wherever Kodi's home is
            import xbmcvfs
            cands.append(xbmcvfs.translatePath(
                'special://home/addons/tools.ffmpeg-tools/bin/ffmpeg'))
        except Exception:
            pass
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


MF = 'mf'          # engine id for Windows Media Foundation (no ffmpeg)
_engine_cache = {}


def _ffmpeg_runs(path):
    try:
        kw = {'creationflags': 0x08000000} if sys.platform.startswith('win') else {}
        p = subprocess.run([path, '-hide_banner', '-version'], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=20, **kw)
        return p.returncode == 0, ''
    except Exception as e:      # e.g. [WinError 4551] blocked by Smart App Control
        return False, str(e)


def find_engine(configured=''):
    """Best working audio reader: ffmpeg if it is allowed to run, else Windows' own
    Media Foundation. Returns an ffmpeg path, MF, or None."""
    if configured in _engine_cache:
        return _engine_cache[configured]
    engine = None
    seen = set()
    for cand in [find_ffmpeg(configured)] + ([BUNDLED] if sys.platform.startswith('win') else []):
        if cand and cand not in seen and os.path.isfile(cand):
            seen.add(cand)
            ok, err = _ffmpeg_runs(cand)
            if ok:
                engine = cand
                break
            _engine_cache['last_error'] = err
    if engine is None:
        from . import winaudio
        if winaudio.available():
            engine = MF
    _engine_cache[configured] = engine
    return engine


def _wav(pcm, rate=RATE):
    import struct
    return (b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVEfmt ' +
            struct.pack('<IHHIIHH', 16, 1, 1, rate, rate * 2, 2, 16) +
            b'data' + struct.pack('<I', len(pcm)) + pcm)


def media_source(path):
    """Kodi path → (input for ffmpeg, extra ffmpeg args, is_remote)."""
    if not path:
        raise AudioSyncError('no_path')
    if path.startswith(('plugin://', 'pvr://', 'stack://', 'rtmp')):
        raise AudioSyncError('unsupported_path')
    if path.startswith(('http://', 'https://')):
        url, _, hdrs = path.partition('|')
        url = _plain_port(url)
        # Piers edition: ffmpeg's own "Icy-MetaData: 1" header and "Lavf" user agent are
        # refused by some file hosts (easynews answered 400 Bad Request) while Kodi, which
        # sends neither, plays the same link. Ask like Kodi does.
        args = ['-icy', '0']
        h = dict(urllib.parse.parse_qsl(hdrs)) if hdrs else {}
        ua = h.pop('User-Agent', None) or _kodi_ua()
        if ua:
            args += ['-user_agent', ua]
        if h:
            args += ['-headers', ''.join('%s: %s\r\n' % kv for kv in h.items())]
        return url, args, True
    if path.startswith('smb://') and sys.platform.startswith('win'):
        return '\\\\' + urllib.parse.unquote(path[6:]).replace('/', '\\'), [], False
    if path.startswith(('smb://', 'nfs://', 'ftp://', 'sftp://', 'dav')):
        raise AudioSyncError('unsupported_path')
    return path, [], False


def _plain_port(url):
    """'https://host:443/x' → 'https://host/x' (some hosts reject 'Host: host:443')."""
    try:
        p = urllib.parse.urlsplit(url)
        if (p.scheme, p.port) in (('https', 443), ('http', 80)):
            return urllib.parse.urlunsplit((p.scheme, p.netloc.rsplit(':', 1)[0], p.path, p.query, p.fragment))
    except ValueError:
        pass
    return url


def _kodi_ua():
    try:
        import xbmc
        return xbmc.getUserAgent()
    except Exception:
        return ''


STATS = {'layout': '', 'short': 0, 'refused': 0}
_CENTER = {}     # source → False once its center channel proved unusable (stereo, silent...)
CENTER_FILTER = 'pan=mono|c0=FC,'
PLAIN_FILTER = ''


def _quiet(pcm):
    """True when the clip is (nearly) silent — e.g. an empty center channel."""
    if not pcm:
        return True
    try:
        if audioop:
            return audioop.rms(pcm[:len(pcm) - len(pcm) % 2], 2) < 40
        a = array.array('h')
        a.frombytes(pcm[:len(pcm) - len(pcm) % 2][:400000])
        return (sum(x * x for x in a[::7]) / float(max(1, len(a[::7])))) ** 0.5 < 40
    except Exception:
        return False


_LAYOUT_RE = re.compile(r'Stream #\d+:\d+(?:\[[^\]]*\])?(?:\([^)]*\))?: Audio: [^\n]*?, \d+ Hz, ([^,\n]+)')
_WITH_CENTER = ('3.0', '4.0', '5.0', '5.1', '6.0', '6.1', '7.0', '7.1', 'hexagonal', 'octagonal')


def _has_center(ffmpeg, src, args, track):
    """Does the audio track have a front-center channel? Asked once per source."""
    if src in _CENTER:
        return _CENTER[src]
    ok = False
    try:
        kw = {}
        if sys.platform.startswith('win'):
            kw['creationflags'] = 0x08000000
        proc = subprocess.Popen([ffmpeg, '-nostdin', '-hide_banner'] + args + ['-i', src],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
        timer = threading.Timer(40, proc.kill)
        timer.start()
        try:
            err = proc.communicate()[1].decode('utf-8', 'replace')
        finally:
            timer.cancel()
        layouts = _LAYOUT_RE.findall(err)
        if layouts:
            lay = layouts[min(track or 0, len(layouts) - 1)].strip().lower()
            ok = lay.startswith(_WITH_CENTER) or lay in ('6 channels', '8 channels')
            STATS['layout'] = lay + (' (center)' if ok else '')
            from .common import log
            log('audio: layout %s → %s' % (lay, 'center channel' if ok else 'full mix'))
    except Exception:
        ok = False
    _CENTER[src] = ok
    return ok


_REFUSED = {}          # link -> (times the server said 4xx, last time)


def _run_ffmpeg(ffmpeg, src, args, start=None, dur=None, track=None, timeout=900, abort=None):
    """Like _run_mono, but a clip that came back short (the connection dropped half way —
    ffmpeg then often resumes at the wrong spot) is read again once, then refused:
    a cut-off clip would measure a wrong shift.
    A link the server refuses twice (400/403/404/410: expired or one-player-only) is not
    asked again for a few minutes — every other try would fail the same way."""
    import time as _t
    n, when = _REFUSED.get(src, (0, 0))
    if n >= 2 and _t.time() - when < 600:
        raise AudioSyncError('the video server refuses this link (expired?)')
    try:
        pcm = _run_mono(ffmpeg, src, args, start, dur, track, timeout, abort)
    except AudioSyncError as e:
        if re.search(r'Server returned 4\d\d|HTTP error 4\d\d', str(e)):
            _REFUSED[src] = (n + 1, _t.time())
            if n == 0:
                from .common import log
                log('audio: server refused the link: %s' % str(e)[-200:])
            m = re.search(r'(?:Server returned|HTTP error) (4\d\d[^\n.]*)', str(e))
            raise AudioSyncError('the video server refused the link (%s)' % (m.group(1)[:40] if m else '4xx'))
        raise
    _REFUSED.pop(src, None)
    if not dur or ffmpeg == MF:
        return pcm
    want = int(dur * RATE) * 2
    if len(pcm) >= want * 0.92:
        return pcm
    from .common import log
    STATS['short'] += 1
    log('audio: clip @%ss came back short (%d%%), reading it again' % (int(start or 0), 100 * len(pcm) // want))
    pcm = _run_mono(ffmpeg, src, args, start, dur, track, timeout, abort)
    if len(pcm) >= want * 0.92:
        return pcm
    STATS['refused'] += 1
    raise AudioSyncError('short read (%d%%)' % (100 * len(pcm) // want))


def _run_mono(ffmpeg, src, args, start=None, dur=None, track=None, timeout=900, abort=None):
    """Mono 8 kHz speech-band PCM. Surround sound: listen to the center channel only (the
    dialogue lives there, the music and effects mostly don't); falls back to the full mix
    when there is no center channel or it is silent."""
    try:
        from .common import setting_bool
        use_center = setting_bool('center_channel', True)
    except Exception:
        use_center = True
    if not use_center:
        STATS['layout'] = 'center off (setting)'
    if use_center and ffmpeg != MF and _has_center(ffmpeg, src, args, track):
        try:
            pcm = _run_ffmpeg_once(ffmpeg, src, args, start, dur, track, timeout, abort, CENTER_FILTER)
            if not _quiet(pcm):
                return pcm
            from .common import log
            log('audio: center channel is silent here, using the full mix')
            return _run_ffmpeg_once(ffmpeg, src, args, start, dur, track, timeout, abort, PLAIN_FILTER)
        except AudioSyncError as e:
            if 'aborted' in str(e):
                raise
            from .common import log
            log('audio: no center channel (%s), using the full mix' % str(e)[-80:])
        _CENTER[src] = False
    return _run_ffmpeg_once(ffmpeg, src, args, start, dur, track, timeout, abort, PLAIN_FILTER)


def _run_ffmpeg_once(ffmpeg, src, args, start, dur, track, timeout, abort, pre):
    if ffmpeg == MF:
        from . import winaudio
        try:
            return winaudio.read_pcm(src, start or 0.0, dur, abort=abort)
        except winaudio.WinAudioError as e:
            raise AudioSyncError('aborted' if 'aborted' in str(e) else 'windows audio: %s' % e)
    cmd = [ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error'] + args
    if start:
        cmd += ['-ss', '%.3f' % start]
    cmd += ['-i', src]
    if dur:
        cmd += ['-t', '%.3f' % dur]
    cmd += ['-map', '0:a:%d?' % track if track is not None else '0:a:0?',
            '-vn', '-sn', '-dn', '-ar', str(RATE),
            '-af', pre + 'highpass=f=250,lowpass=f=3400,aformat=channel_layouts=mono',
            '-f', 's16le', '-']
    kw = {}
    if sys.platform.startswith('win'):
        kw['creationflags'] = 0x08000000  # CREATE_NO_WINDOW
    import tempfile
    errf = tempfile.TemporaryFile()        # a file, not a pipe: lots of warnings can't block ffmpeg
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, **kw)
    killed = []
    timer = threading.Timer(timeout, lambda: (killed.append(1), proc.kill()))
    timer.start()
    chunks = []
    try:
        while True:
            buf = proc.stdout.read(1 << 16)
            if not buf:
                break
            chunks.append(buf)
            if abort and abort():
                proc.kill()
                raise AudioSyncError('aborted')
        proc.wait()
        errf.seek(0)
        err = errf.read()[-4000:].decode('utf-8', 'replace')
    finally:
        timer.cancel()
        errf.close()
    if killed:
        raise AudioSyncError('ffmpeg timed out')     # a cut-off read must not count as audio
    data = b''.join(chunks)
    if not data:
        raise AudioSyncError('ffmpeg: %s' % (err.strip()[-300:] or 'no audio'))
    return data


_PROBE = {}


def probe(ffmpeg, src, args, timeout=45):
    """One short header read: {'chapters': [(start_ms, end_ms)], 'title': the file's own title
    tag (often the release name), 'audio': the first audio codec ('dts (DTS-HD MA)', 'eac3'...)}.
    Empty values when it can't be read."""
    if src in _PROBE:
        return _PROBE[src]
    info = {'chapters': [], 'title': '', 'audio': ''}
    if not ffmpeg or ffmpeg == MF:
        return info
    cmd = [ffmpeg, '-nostdin', '-hide_banner'] + list(args) + ['-i', src]
    kw = {}
    if sys.platform.startswith('win'):
        kw['creationflags'] = 0x08000000  # CREATE_NO_WINDOW
    try:
        import tempfile
        errf = tempfile.TemporaryFile()
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=errf, **kw)
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            errf.seek(0)
            text = errf.read()[:200000].decode('utf-8', 'replace')
        finally:
            errf.close()
        out = []
        for m in re.finditer(r'Chapter #\d+[:.]\d+: start (-?[\d.]+), end ([\d.]+)', text):
            a, b = int(float(m.group(1)) * 1000), int(float(m.group(2)) * 1000)
            if b > a >= 0:
                out.append((a, b))
        info['chapters'] = sorted(out)
        head = text.split('Stream #', 1)[0]
        m = re.search(r'(?m)^\s{2,6}title\s*:\s*(.+?)\s*$', head)
        if m:
            info['title'] = m.group(1)[:200]
        m = re.search(r'Stream #\d+:\d+[^:]*: Audio: ([^,\n]+)', text)
        if m:
            info['audio'] = m.group(1).strip()[:60]
    except Exception:
        pass
    _PROBE[src] = info
    return info


def chapters(ffmpeg, src, args, timeout=45):
    """The video's chapters [(start_ms, end_ms)] from its header, or []."""
    return probe(ffmpeg, src, args, timeout)['chapters']


CLIP_FORMATS = [  # (ffmpeg output args, mime) — first one that works is used
    (['-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '32k', '-f', 'mp3'], 'audio/mp3'),
    (['-ar', '16000', '-c:a', 'aac', '-b:a', '40k', '-f', 'adts'], 'audio/aac'),
    (['-ar', '16000', '-c:a', 'libopus', '-b:a', '24k', '-f', 'ogg'], 'audio/ogg'),
    (['-ar', '16000', '-c:a', 'flac', '-f', 'flac'], 'audio/flac'),
    (['-ar', '8000', '-c:a', 'pcm_s16le', '-f', 'wav'], 'audio/wav'),
]
_clip_fmt = [None]


def extract_clip(ffmpeg, src, args, start, dur, track=None, timeout=300):
    """Compressed mono clip (for sending to Gemini). Returns (bytes, mime)."""
    if ffmpeg == MF:
        pcm = _run_ffmpeg(MF, src, args, start=start, dur=dur)
        if len(pcm) < 16000:
            raise AudioSyncError('no audio in clip')
        return _wav(pcm), 'audio/wav'
    kw = {}
    if sys.platform.startswith('win'):
        kw['creationflags'] = 0x08000000
    order = [_clip_fmt[0]] if _clip_fmt[0] is not None else range(len(CLIP_FORMATS))
    last = ''
    for idx in order:
        out_args, mime = CLIP_FORMATS[idx]
        cmd = [ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error'] + args + \
              ['-ss', '%.3f' % start, '-i', src, '-t', '%.3f' % dur,
               '-map', '0:a:%d?' % (track or 0), '-vn', '-sn', '-dn', '-ac', '1'] + out_args + ['-']
        try:
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=timeout, **kw)
        except subprocess.TimeoutExpired:
            raise AudioSyncError('ffmpeg timeout')
        if p.returncode == 0 and len(p.stdout) > 1000:
            _clip_fmt[0] = idx
            return p.stdout, mime
        last = p.stderr.decode('utf-8', 'replace')[-200:]
    raise AudioSyncError('ffmpeg clip: %s' % last)


# ------------------------------------------------------------------ VAD
def _frame_db(pcm):
    n = len(pcm) // FRAME_BYTES
    out = []
    if audioop:
        for i in range(n):
            r = audioop.rms(pcm[i * FRAME_BYTES:(i + 1) * FRAME_BYTES], 2)
            out.append(20 * math.log10(r + 1))
    else:
        a = array.array('h')
        a.frombytes(pcm[:n * FRAME_BYTES])
        if sys.byteorder == 'big':
            a.byteswap()
        step = FRAME_BYTES // 2
        for i in range(n):
            seg = a[i * step:(i + 1) * step]
            # Python 3.12+ (Kodi 22: 3.14) has no audioop; math.sumprod is the
            # C-speed sum of squares (Piers edition), the generator the fallback
            r = math.sqrt((_SUMPROD(seg, seg) if _SUMPROD else sum(x * x for x in seg)) / float(step))
            out.append(20 * math.log10(r + 1))
    return out


def _pct(sorted_vals, p):
    if not sorted_vals:
        return 0
    return sorted_vals[min(len(sorted_vals) - 1, int(len(sorted_vals) * p))]


def detect_speech(pcm, offset_ms=0, block_s=30):
    """PCM → list of speech Cue(start,end) in ms (offset_ms added)."""
    db = _frame_db(pcm)
    if not db:
        return []
    per_block = block_s * 1000 // FRAME_MS
    active = []
    glob_sorted = sorted(db)
    g_floor = _pct(glob_sorted, 0.15)
    for b0 in range(0, len(db), per_block):
        blk = db[b0:b0 + per_block]
        s = sorted(blk)
        floor = max(_pct(s, 0.15), g_floor - 6)
        loud = _pct(s, 0.95)
        rng = loud - floor
        if rng < 6:            # silence / steady noise in this block
            active += [False] * len(blk)
            continue
        hi = floor + rng * 0.45
        lo = floor + rng * 0.30
        on = False
        for v in blk:          # hysteresis
            if on:
                on = v > lo
            else:
                on = v > hi
            active.append(on)
    segs = []
    start = None
    for i, a in enumerate(active + [False]):
        if a and start is None:
            start = i
        elif not a and start is not None:
            segs.append([start * FRAME_MS, i * FRAME_MS])
            start = None
    merged = []
    for s in segs:
        if merged and s[0] - merged[-1][1] < 300:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return [Cue(s + offset_ms, e + offset_ms, '') for s, e in merged if 250 <= e - s <= 15000]


# ------------------------------------------------------------------ main
def speech_reference(ffmpeg, path, duration_s, mode='auto', track=None,
                     progress=None, abort=None):
    """Return speech segments for the video. mode: full | sample | auto."""
    src, args, remote = media_source(path)
    if mode == 'auto':
        mode = 'sample' if remote else 'full'
    if mode == 'full' or not duration_s or duration_s < 20 * 60:
        if progress:
            progress(5, 'استخراج الصوت من الفيديو...')
        pcm = _run_ffmpeg(ffmpeg, src, args, track=track, abort=abort,
                          timeout=1800 if remote else 900)
        if progress:
            progress(70, 'تحليل الكلام...')
        return detect_speech(pcm)
    # sample mode: several windows across the video (fast, works on streams)
    if remote:
        n, win = 4, 75.0      # light: ~5 min of a stream in total, one piece at a time
    else:
        n, win = 10, 210.0
    starts = [duration_s * (0.03 + 0.92 * k / (n - 1)) for k in range(n)]
    starts = [max(0.0, min(s, duration_s - win)) for s in starts]
    result = [None] * n
    errors = []
    done = [0]
    lock = threading.Lock()

    def work(k):
        try:
            pcm = _run_ffmpeg(ffmpeg, src, args, start=starts[k], dur=win, track=track,
                              abort=abort, timeout=300)
            result[k] = detect_speech(pcm, offset_ms=int(starts[k] * 1000))
        except Exception as e:
            errors.append(e)
        with lock:
            done[0] += 1
            if progress:
                progress(5 + done[0] * 65 // n, 'الاستماع إلى الصوت (%d/%d)...' % (done[0], n))
    threads = []
    for k in range(n):
        t = threading.Thread(target=work, args=(k,))
        t.start()
        threads.append(t)
        if len(threads) >= (1 if remote else 2 if ffmpeg == MF else 3):
            threads.pop(0).join()
    for t in threads:
        t.join()
    segs = [c for r in result if r for c in r]
    if not segs and errors:
        raise AudioSyncError(str(errors[0]))
    return segs


def describe_error(e):
    m = str(e)
    if 'no_ffmpeg' in m:
        return 'أداة قراءة الصوت غير متوفرة على هذا الجهاز'
    if 'windows audio' in m:
        return 'تعذر على ويندوز قراءة صوت هذا الملف (صيغة صوت غير مدعومة مثل DTS)'
    if 'unsupported_path' in m:
        return 'مصدر الفيديو لا يدعم الاستماع إلى الصوت (رابط إضافة أو شبكة غير مدعومة)'
    if 'aborted' in m:
        return 'توقفت المزامنة الصوتية'
    return 'تعذر تحليل الصوت: %s' % m[:120]
