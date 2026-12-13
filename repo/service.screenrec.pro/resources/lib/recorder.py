# -*- coding: utf-8 -*-
"""Recording engine.

Frames come from Kodi's own xbmc.RenderCapture (composite = video + GUI, as on
screen).  That capture lives inside Kodi, so it survives video start/stop and
HDMI mode changes, unlike an external kmsgrab/fbdev ffmpeg process.  Frames are
piped as raw BGRA into one ffmpeg process that encodes them.
"""
import collections
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time

import xbmc

from . import common as C
from . import autotune
from . import ffmpegtools as F
from . import vdin

try:
    import fcntl
except ImportError:                       # not on Linux (tests on other OSes)
    fcntl = None

F_SETPIPE_SZ = 1031
MAX_RESTARTS = 3


class Config:
    def __init__(self):
        res = min(max(C.get_int('resolution', 4), 0), len(F.RESOLUTIONS) - 1)
        self.w, self.h = F.RESOLUTIONS[res]
        self.fps = F.FPS_VALUES[min(max(C.get_int('fps', 2), 0), len(F.FPS_VALUES) - 1)]
        self.quality = min(max(C.get_int('quality', 2), 0), 2)
        self.want_hw = C.get_int('encoder', 0) == 1
        self.preset = min(max(C.get_int('preset', 0), 0), len(F.PRESETS) - 1)
        self.nice = F.NICE_VALUES[min(max(C.get_int('priority', 1), 0), 2)]
        self.save_dir = C.save_dir()
        self.countdown = C.get_int('countdown', 3)
        self.max_seconds = C.get_int('max_minutes', 0) * 60
        self.min_free = C.get_int('min_free_mb', 500) * 1024 * 1024
        self.remux = C.get_bool('remux', True)
        self.threads = max(2, (os.cpu_count() or 4) - 1)
        self.workers = min(max(C.get_int('workers', 2), 1), 4)
        self.cap_nice = F.WORKER_NICE[min(max(C.get_int('priority', 1), 0), 2)]
        self.cfr = C.get_bool('cfr', False)
        # how much faster than the output rate the screen is sampled; reading a little
        # faster than the source and dropping repeats avoids lost / doubled frames
        self.oversample = (1.0, 1.5, 2.0)[min(max(C.get_int('oversample', 1), 0), 2)]
        self.follow_video = C.get_bool('follow_video', True) and not self.cfr
        # 0 = Kodi composite (tone-mapped), 1 = direct vdin 1080p, 2 = auto (direct, Kodi for HDR/DV)
        self.capture_mode = min(max(C.get_int('capture_mode', 2), 0), 2)
        self.out_w, self.out_h = 1920, 1080
        self.direct_device = '/dev/video70'
        # Automatic tuning (default): the performance settings above are ignored and the add-on
        # decides from this device's cores, load and measured speed.  Experts can switch it off.
        self.manual = C.get_bool('manual_tuning', False)
        if not self.manual:
            self.capture_mode, self.follow_video, self.cfr = 2, True, False
            self.fps, self.want_hw, self.preset, self.oversample = 30, False, 0, 1.5
            self.nice, self.cap_nice = F.NICE_VALUES[1], F.WORKER_NICE[1]
            self.workers = autotune.pick_workers()
            self.threads = autotune.pick_encoder_threads()
            self.w, self.h = autotune.KODI_SIZES[autotune.start_index('ui')]


def preflight(cfg):
    """-> (ffmpeg_path or None, error string or None). Runs on the caller's thread."""
    ffmpeg = F.find_ffmpeg()
    if not ffmpeg:
        return None, C.T(30406)
    try:
        os.makedirs(cfg.save_dir, exist_ok=True)
        probe = os.path.join(cfg.save_dir, '.screenrec_write_test')
        with open(probe, 'w') as f:
            f.write('x')
        os.remove(probe)
    except OSError:
        return None, C.T(30418)
    try:
        if shutil.disk_usage(cfg.save_dir).free < cfg.min_free:
            return None, C.T(30419)
    except OSError:
        pass
    return ffmpeg, None


class Sink:
    """One ffmpeg process plus the thread that feeds it frames."""

    def __init__(self, cmd, max_frames=6):
        self.cmd = cmd
        self.dq = collections.deque(maxlen=max_frames)
        self.cond = threading.Condition()
        self.closed = False
        self.failed = False
        self.dropped = 0
        self.written = 0
        logf = open(C.FFMPEG_LOG, 'ab', buffering=0)
        logf.write(('\n--- %s ---\n%s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'),
                                            ' '.join(cmd))).encode('utf-8', 'ignore'))
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                         stderr=logf, bufsize=0, start_new_session=True)
        finally:
            logf.close()
        if fcntl is not None:
            try:
                fcntl.fcntl(self.proc.stdin.fileno(), F_SETPIPE_SZ, 1 << 20)
            except OSError:
                pass
        self.thread = threading.Thread(target=self._writer, name='screenrec-writer', daemon=True)
        self.thread.start()

    def _writer(self):
        stdin = self.proc.stdin
        try:
            while True:
                with self.cond:
                    while not self.dq and not self.closed:
                        self.cond.wait(0.5)
                    if not self.dq:
                        break                  # closed and fully drained
                    buf = self.dq.popleft()
                mv = memoryview(buf)
                sent = 0
                while sent < len(mv):
                    n = stdin.write(mv[sent:])
                    if n is None:
                        time.sleep(0.001)
                        continue
                    sent += n
                self.written += 1
        except (BrokenPipeError, OSError, ValueError):
            self.failed = True
        finally:
            try:
                stdin.close()
            except Exception:
                pass

    def push(self, buf):
        with self.cond:
            if self.closed:
                return
            if len(self.dq) == self.dq.maxlen:
                self.dropped += 1
            self.dq.append(buf)
            self.cond.notify()

    def alive(self):
        return (not self.failed) and self.proc.poll() is None

    def close(self, timeout=40):
        with self.cond:
            self.closed = True
            self.cond.notify_all()
        self.thread.join(timeout)
        try:
            self.proc.wait(timeout)
        except subprocess.TimeoutExpired:
            C.log('ffmpeg did not exit in time, terminating')
            self.proc.terminate()
            try:
                self.proc.wait(8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        return self.proc.returncode



def display_refresh():
    """Current HDMI refresh rate in Hz (e.g. 23.976), or None."""
    label = xbmc.getInfoLabel('System.ScreenMode') or ''
    m = re.search(r'@\s*([0-9]+(?:\.[0-9]+)?)', label)
    if m:
        return float(m.group(1))
    try:
        with open('/sys/class/display/mode') as f:
            m = re.search(r'p(\d+)hz', f.read())
        if m:
            return float(m.group(1))
    except OSError:
        pass
    return None


def follow_fps(base_fps):
    """Frame rate to capture at: the video's own rate while a video plays."""
    try:
        if not xbmc.getCondVisibility('Player.HasVideo'):
            return float(base_fps)
    except Exception:
        return float(base_fps)
    hz = display_refresh()
    if not hz:
        return float(base_fps)
    fps = hz if hz <= 30.5 else hz / 2.0        # 50/59.94 Hz video -> 25/29.97 fps
    return min(max(fps, 15.0), 30.0)


def hdr_playing():
    """True while an HDR10/HLG/Dolby Vision video plays (the raw vdin picture is not SDR then)."""
    try:
        if not xbmc.getCondVisibility('Player.HasVideo'):
            return False
        kind = (xbmc.getInfoLabel('VideoPlayer.HdrType') or '').strip().lower()
        return kind not in ('', 'none', 'sdr')
    except Exception:
        return False


class CapturePool:
    """Several RenderCapture readers working in parallel.

    One getImage() costs Kodi tens of milliseconds of CPU (it converts the vdin1 frame),
    so a single reader tops out around 10-15 frames per second.  The recorder asks for
    exactly one read per output frame, issued early enough to finish on time, and the
    reads overlap across workers.  Jobs are tagged with the tick they are meant for.
    """

    def __init__(self, w, h, workers, nice):
        self.w, self.h = w, h
        self.frame_bytes = w * h * 4
        self.nice = nice
        self.cond = threading.Condition()
        self.results = {}
        self.idle = collections.deque(range(workers))
        self.jobs = [None] * workers
        self.events = [threading.Event() for _ in range(workers)]
        self.stopping = False
        self.generation = 0
        self.patient = True
        self.ema_ms = 60.0
        self.dev_ms = 10.0                           # typical swing of the read time
        self.grabs_ok = 0
        self.grabs_fail = 0
        self.last_ok = time.monotonic()
        self.video_only = False
        self.phase = 'ui'                            # 'ui' or 'video:<hdr type>'
        self.phase_stats = {}                        # phase -> [reads, total ms]
        self.threads = [threading.Thread(target=self._worker, args=(i,), daemon=True,
                                         name='screenrec-cap%d' % i) for i in range(workers)]
        for t in self.threads:
            t.start()

    def _issue(self, cap):
        try:
            cap.capture(self.w, self.h, True)       # composite: video + GUI
        except TypeError:
            cap.capture(self.w, self.h)              # older Kodi: video only
            self.video_only = True

    def _worker(self, wid):
        try:                                         # keep playback ahead of the capture
            if self.nice:
                os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), self.nice)
        except (AttributeError, OSError):
            pass
        cap, gen, fail_since = None, -1, None
        ev = self.events[wid]
        while True:
            ev.wait(0.5)
            if self.stopping:
                return
            if not ev.is_set():
                continue
            ev.clear()
            idx = self.jobs[wid]
            buf = None
            phase = self.phase
            t0 = time.monotonic()
            try:
                if cap is None or gen != self.generation:
                    cap, gen = xbmc.RenderCapture(), self.generation
                self._issue(cap)
                buf = cap.getImage(2500 if self.patient else 250)
            except Exception:
                C.log_exc('getImage failed')
                cap = None
            now = time.monotonic()
            ok = buf is not None and len(buf) == self.frame_bytes
            with self.cond:
                if ok:
                    self.results[idx] = buf
                    took = (now - t0) * 1000.0
                    self.dev_ms += 0.1 * (abs(took - self.ema_ms) - self.dev_ms)
                    self.ema_ms += 0.1 * (took - self.ema_ms)
                    self.grabs_ok += 1
                    st = self.phase_stats.setdefault(phase, [0, 0.0])
                    st[0] += 1
                    st[1] += took
                    self.last_ok = now
                    self.patient = False
                    fail_since = None
                else:
                    self.grabs_fail += 1
                    fail_since = fail_since or now
                    if now - fail_since > 3.0:       # this reader looks dead: rebuild it
                        cap, fail_since = None, None
                        C.log('capture reader %d returned nothing for 3 s, recreating', wid)
                self.idle.append(wid)

    def submit(self, idx):
        with self.cond:
            if not self.idle:
                return False
            wid = self.idle.popleft()
            self.jobs[wid] = idx
        self.events[wid].set()
        return True

    def take(self, idx):
        """Newest finished frame meant for tick <= idx: (tick, buf) or (None, None)."""
        with self.cond:
            ready = [k for k in self.results if k <= idx]
            if not ready:
                return None, None
            k = max(ready)
            buf = self.results[k]
            for key in [key for key in self.results if key <= k]:
                del self.results[key]
            return k, buf

    def rebuild(self):
        self.generation += 1

    def close(self):
        self.stopping = True
        for ev in self.events:
            ev.set()
        for t in self.threads:
            t.join(3.0)


class Recorder(threading.Thread):
    def __init__(self, cfg, ffmpeg):
        super().__init__(name='screenrec-recorder', daemon=True)
        self.cfg = cfg
        self.ffmpeg = ffmpeg
        self.phase = 'countdown'
        self.stop_reason = None
        self._stop_evt = threading.Event()
        self.sink = None
        self.enc = None
        self.parts = []
        self.part_no = 0
        self.restarts = 0
        self.captured = 0
        self.empty_grabs = 0
        self.capture_restarts = 0
        self.pool = None
        self.src = None                 # raw input of the current ffmpeg part
        self.out_size = None            # output size, fixed for the whole file
        self.direct_ok = False
        self.direct_error = ''
        self.direct_blocked_until = 0.0
        self.direct_frames = 0
        self.gov = autotune.Governor()
        self.tuning_events = []
        self.kodi_idx = None
        self.kodi_too_slow = {}
        self.kodi_size_last = None
        self.workers_last = None
        self.driver_skipped = 0
        self.copy_ms = 0.0
        self.copy_max = 0.0
        self.kodi_call_max_ms = 0.0
        self.seg_time = {'direct': 0.0, 'kodi': 0.0}
        self.phase_total = {}
        self.retired = []
        self.sink_dropped = 0
        self._current = None
        self._sdr_since = None
        self.dropped_opts = []      # tuning options this ffmpeg refused (see _restart_sink)
        self.log_offset = 0
        self.last_error = ''
        self.modes_seen = set()
        self.pushed = 0
        self.dup_skipped = 0
        self.skipped_jobs = 0
        self.read_ms = 0.0
        self.t_start = None
        self.t_end = None
        stamp = time.strftime('%Y%m%d_%H%M%S')
        self.base = os.path.join(cfg.save_dir, 'ScreenRec_%s' % stamp)
        self.final = self.base + '.mp4'

    # ---- control -------------------------------------------------------
    def request_stop(self, reason=None):
        if reason and not self.stop_reason:
            self.stop_reason = reason
        self._stop_evt.set()

    # ---- thread body ---------------------------------------------------
    def run(self):
        try:
            self.enc = F.choose_encoder(self.ffmpeg, self.cfg.want_hw)
            if self.enc['fallback']:
                C.notify(C.T(30413))
            if self.cfg.countdown > 0 and not self._countdown():
                return
            self.phase = 'recording'
            self._record()
        except Exception:
            C.log_exc('recorder crashed')
            C.notify(C.T(30407), error=True)
        finally:
            try:
                self._finish()
            except Exception:
                C.log_exc('finish failed')
            self.phase = 'done'

    def _countdown(self):
        n = self.cfg.countdown
        C.notify(C.T(30400, n), ms=n * 1000)
        end = time.monotonic() + n + 0.7          # let the toast fade before frame 1
        while time.monotonic() < end:
            if self._stop_evt.wait(0.1):
                return False
        return True

    def _open_sink(self):
        self.part_no += 1
        path = '%s.p%d.mp4' % (self.base, self.part_no)
        if not self.cfg.manual:
            self.cfg.threads = autotune.pick_encoder_threads()
        cmd = F.build_cmd(self.ffmpeg, self.cfg, self.enc, path, src=self.src, out=self.out_size)
        for name in self.dropped_opts:
            cmd = F.strip_option(cmd, name)
        C.log('ffmpeg part %d: %s', self.part_no, ' '.join(cmd))
        try:
            self.log_offset = os.path.getsize(C.FFMPEG_LOG)
        except OSError:
            self.log_offset = 0
        sink = Sink(cmd)
        self.parts.append(path)
        return sink

    def _record_kodi(self, until=None):
        cfg = self.cfg
        if cfg.manual:
            kw, kh, workers = cfg.w, cfg.h, cfg.workers
        else:
            self.kodi_idx = autotune.start_index(self._phase_tag())
            kw, kh = autotune.KODI_SIZES[self.kodi_idx]
            workers = autotune.pick_workers()
        self.kodi_size_last, self.workers_last = (kw, kh), workers
        self.src = {'kind': 'bgra', 'w': kw, 'h': kh}
        self.sink = self._open_sink()
        self.pool = CapturePool(kw, kh, workers, cfg.cap_nice)
        next_until = time.monotonic() + 0.25
        seg_start = time.monotonic()
        gov = {'t0': None, 'ok0': 0}
        last_change = seg_start
        fps_now = float(cfg.fps)
        n = 0                                   # tick counter; jobs are tagged with it
        next_t = time.monotonic()
        last_k = -1
        last_pushed = None
        last_push_t = 0.0
        next_check = next_follow = time.monotonic() + 1.0
        next_stats = time.monotonic() + 30.0
        warned_video_only = False

        try:
            while not self._stop_evt.is_set():
                now = time.monotonic()
                delay = next_t - now
                if delay > 0:
                    if self._stop_evt.wait(delay):
                        break
                elif delay < -0.5:               # far behind: resync instead of bursting
                    next_t = now
                # read faster than the source only while the readers can keep up; when they
                # are the bottleneck extra reads would just keep every reader permanently busy
                rate = fps_now * cfg.oversample
                capacity = 0.85 * workers * 1000.0 / max(self.pool.ema_ms, 1.0)
                rate = min(rate, max(capacity, fps_now))
                period = 1.0 / rate
                next_t += period

                # one read per output frame, issued early enough to be ready on time
                budget_ms = self.pool.ema_ms + 2.0 * self.pool.dev_ms
                lead = min(max(int(math.ceil(budget_ms / 1000.0 / period)), 1), 10)
                if not self.pool.submit(n + lead):
                    self.skipped_jobs += 1       # every reader busy: this frame repeats
                k, buf = self.pool.take(n)
                n += 1
                now = time.monotonic()
                if until is not None and now >= next_until:
                    next_until = now + 0.25
                    if until():
                        break
                if buf is not None and k != last_k:
                    last_k = k
                    # a frame identical to the last one carries nothing new; skip it
                    # (VFR keeps the timing, CFR re-fills the gap), but refresh every second
                    if last_pushed is None or now - last_push_t > 1.0 or buf != last_pushed:
                        self.sink.push(buf)
                        last_pushed, last_push_t = buf, now
                        self.pushed += 1
                    else:
                        self.dup_skipped += 1
                if self.pool.video_only and not warned_video_only:
                    warned_video_only = True
                    C.log('RenderCapture has no composite flag; video-only capture')
                    C.notify(C.T(30411), error=True)

                # ffmpeg death is checked every frame (cheap) so little footage is lost
                if not self.sink.alive():
                    if not self._restart_sink():
                        break
                if now >= next_follow:
                    next_follow = now + 1.0
                    self._update_phase()
                    want_fps = follow_fps(cfg.fps) if cfg.follow_video else float(cfg.fps)
                    new_fps = self._govern(want_fps, now)
                    if abs(new_fps - fps_now) > 0.05:
                        C.dlog('capture rate %.3f -> %.3f fps', fps_now, new_fps)
                        fps_now = new_fps
                    if not cfg.manual:
                        if gov['t0'] is None and now - seg_start >= 1.5:
                            gov['t0'], gov['ok0'] = now, self.pool.grabs_ok
                        elif gov['t0'] is not None and now - seg_start >= autotune.MIN_SEG_S \
                                and now - gov['t0'] >= autotune.WINDOW_S:
                            achieved = (self.pool.grabs_ok - gov['ok0']) / (now - gov['t0'])
                            gov['t0'], gov['ok0'] = now, self.pool.grabs_ok
                            tag = self._phase_tag()
                            cap_est = 0.85 * workers * 1000.0 / max(self.pool.ema_ms, 1.0)
                            new_idx = autotune.next_index(
                                self.kodi_idx, achieved, fps_now, cap_est, now - last_change,
                                self.kodi_too_slow.setdefault(tag, set()))
                            if new_idx != self.kodi_idx:
                                old, new = autotune.KODI_SIZES[self.kodi_idx], autotune.KODI_SIZES[new_idx]
                                self.tuning_events.append(
                                    '%ds %s kodi %dx%d -> %dx%d (%.1f reads/s, need %.1f)' % (
                                        now - self.t_start, tag, old[0], old[1], new[0], new[1],
                                        achieved, fps_now))
                                C.log('autotune: %s', self.tuning_events[-1])
                                autotune.remember(tag, new_idx)
                                self.kodi_idx = new_idx
                                break                    # restart this segment at the new size
                    if now - self.pool.last_ok > 3.0 and self.pool.grabs_fail:
                        C.log('no frame for 3 s, rebuilding capture readers')
                        self.capture_restarts += 1
                        self.pool.rebuild()
                        self.pool.last_ok = now
                if now >= next_check:
                    next_check = now + 2.0
                    if cfg.max_seconds and (now - self.t_start) >= cfg.max_seconds:
                        self.request_stop('max')
                        break
                    try:
                        if shutil.disk_usage(cfg.save_dir).free < cfg.min_free:
                            self.request_stop('disk')
                            break
                    except OSError:
                        pass
                if now >= next_stats:
                    next_stats = now + 30.0
                    C.log('stats: fps=%.2f ticks=%d grabs=%d fail=%d pushed=%d same=%d '
                          'skipped_jobs=%d read=%.0fms lead=%d dropped=%d', fps_now, n,
                          self.pool.grabs_ok, self.pool.grabs_fail, self.pushed,
                          self.dup_skipped, self.skipped_jobs, self.pool.ema_ms, lead,
                          self.sink.dropped)
        finally:
            self.t_end = time.monotonic()
            self.captured += self.pool.grabs_ok
            self.empty_grabs += self.pool.grabs_fail
            self.read_ms = self.pool.ema_ms
            self.pool.close()
            for key, v in self.pool.phase_stats.items():
                tot = self.phase_total.setdefault(key, [0, 0.0])
                tot[0] += v[0]
                tot[1] += v[1]
            self.pool = None
            self._retire_sink()
        return True

    def _phase_tag(self):
        try:
            if xbmc.getCondVisibility('Player.HasVideo'):
                return 'video:' + ((xbmc.getInfoLabel('VideoPlayer.HdrType') or 'sdr').strip().lower() or 'sdr')
        except Exception:
            pass
        return 'ui'

    def _govern(self, want_fps, now):
        """Frame rate to offer the encoder: lowered while it cannot keep up (drops)."""
        dropped = self.sink_dropped + (self.sink.dropped if self.sink else 0)
        cap = self.gov.update(dropped, want_fps, now, self.tuning_events)
        return min(want_fps, cap) if cap else want_fps

    def _want_source(self):
        """'direct' (vdin, 1080p) or 'kodi' (composite) for the next stretch of the recording."""
        mode = self.cfg.capture_mode
        now = time.monotonic()
        if mode == 0 or not self.direct_ok or now < self.direct_blocked_until:
            return 'kodi'
        if mode == 2:
            if hdr_playing():
                self._sdr_since = None
                return 'kodi'
            if self._current == 'kodi':                 # leaving HDR: wait a moment before going back
                if self._sdr_since is None:
                    self._sdr_since = now
                if now - self._sdr_since < 3.0:
                    return 'kodi'
        return 'direct'

    def _segment(self, kind):
        until = lambda: self._want_source() != kind
        return self._record_direct(until) if kind == 'direct' else self._record_kodi(until)

    def _record(self):
        cfg = self.cfg
        self.t_start = time.monotonic()
        C.notify(C.T(30401), ms=1500)
        if cfg.capture_mode == 0:
            self.out_size = (cfg.w, cfg.h) if cfg.manual else (cfg.out_w, cfg.out_h)
            self.direct_ok = False
            self._current = 'kodi'
            t0 = time.monotonic()
            self._segment('kodi')
            self.seg_time['kodi'] += time.monotonic() - t0
            return
        # direct / auto: every part of the file must share one size so they can be merged
        self.out_size = (cfg.out_w, cfg.out_h)
        self.direct_ok = True
        while not self._stop_evt.is_set():
            kind = self._want_source()
            self._current = kind
            t0 = time.monotonic()
            ok = self._segment(kind)
            self.seg_time[kind] += time.monotonic() - t0
            if self.stop_reason in ('disk', 'max', 'ffmpeg'):
                break
            if kind == 'direct' and not ok:
                if self.part_no == 0:                    # never worked: Kodi mode only
                    self.direct_ok = False
                    if cfg.manual:                       # (automatic mode keeps the unified 1080p)
                        self.out_size = (cfg.w, cfg.h)
                    C.notify(C.T(30460, self.direct_error), ms=7000, error=True)
                else:                                    # worked before: use Kodi for a while
                    self.direct_blocked_until = time.monotonic() + 5
                    C.log('direct capture failed mid-recording (%s); using Kodi for 5 s',
                          self.direct_error)

    def _record_direct(self, until=None):
        """Read NV12 frames straight from the vdin node (video + GUI, hardware scaled)."""
        cfg = self.cfg
        stream = vdin.Stream(cfg.direct_device, vdin.POST_BLEND_INPUT, cfg.out_w, cfg.out_h)
        for attempt in range(8):
            try:
                stream.start()
                break
            except vdin.VdinError as e:
                # Kodi releases its own capture node a moment after we stop using it
                if e.busy and attempt < 7 and not self._stop_evt.wait(0.5):
                    continue
                self.direct_error = str(e)
                C.log('direct capture unavailable: %s', e)
                return False
        f = stream.fmt
        self.src = {'kind': 'nv12', 'w': f['width'], 'h': f['height'], 'stride': f['stride']}
        self.sink = self._open_sink()
        st = {'fps': float(cfg.fps), 'accept_t': 0.0, 'hz': 0.0, 'last_seq': None, 'acc': 1.0}

        def refresh_pacing():
            """Pick which display frames to keep so that the kept rate equals the target fps
            (fraction fps/refresh, spread evenly).  The driver's frame counter is exact, unlike
            timing, which breaks when a copy takes a while.  If the display rate is unknown it
            is measured from that counter."""
            hz = display_refresh()
            seq_now = st.get('seq_now')
            if not hz and st.get('m_seq') is not None and seq_now is not None:
                dt = time.monotonic() - st['m_t']
                if dt >= 0.9:
                    hz = (seq_now - st['m_seq']) / dt
            if seq_now is not None and (st.get('m_seq') is None or time.monotonic() - st['m_t'] >= 0.9):
                st['m_seq'], st['m_t'] = seq_now, time.monotonic()
            if hz and hz < 5:
                hz = None
            st['hz'] = hz or 0.0
        refresh_pacing()
        last_seq = None
        last_pushed, last_push_t = None, 0.0
        now = time.monotonic()
        last_frame_t = next_until = now
        next_follow = next_check = now + 1.0
        next_stats = now + 30.0
        frames = failures = 0
        ok = True

        def want(seq):          # decide before copying the frame whether to keep it
            if st['hz']:
                last = st['last_seq']
                step = 1 if last is None else max(1, seq - last)
                st['last_seq'] = seq
                st['acc'] = min(st['acc'] + step * min(1.0, st['fps'] / st['hz']), 2.0)
                if st['acc'] >= 0.999:
                    st['acc'] -= 1.0
                    return True
                return False
            t = time.monotonic()    # refresh unknown: pace by arrival time (not by copy end)
            keep = t - st['accept_t'] >= 0.8 / st['fps']
            if keep:
                st['accept_t'] = t
            return keep

        try:
            while not self._stop_evt.is_set():
                got, err = None, None
                try:
                    got = stream.next_frame(0.4, want)
                except vdin.VdinError as e:
                    err = e
                now = time.monotonic()
                if got is not None:
                    last_frame_t = now
                    data, seq = got
                    frames += 1
                    if last_seq is not None and seq > last_seq + 1:
                        self.driver_skipped += seq - last_seq - 1
                    last_seq = seq
                    st['seq_now'] = seq
                    if data is None:
                        self.skipped_jobs += 1
                    else:
                        if last_pushed is None or now - last_push_t > 1.0 or data != last_pushed:
                            self.sink.push(data)
                            last_pushed, last_push_t = data, now
                            self.pushed += 1
                        else:
                            self.dup_skipped += 1
                elif err is not None or now - last_frame_t > 2.5:
                    # display mode switches stop the stream for a moment: reopen it
                    C.log('vdin stream stalled (%s), reopening', err or 'no frames for 2.5 s')
                    self.capture_restarts += 1
                    stream.stop()
                    try:
                        stream.start()
                        failures = 0
                        last_frame_t = now
                        if (stream.fmt['width'], stream.fmt['height'], stream.fmt['stride']) != \
                                (self.src['w'], self.src['h'], self.src['stride']):
                            C.log('vdin format changed, starting a new part')
                            break
                    except vdin.VdinError as e:
                        self.direct_error = str(e)
                        failures += 1
                        last_frame_t = now - 1.5         # try again in a second
                        if failures >= 3:
                            ok = False
                            break

                if not self.sink.alive():
                    if not self._restart_sink():
                        break
                if until is not None and now >= next_until:
                    next_until = now + 0.25
                    t_call = time.monotonic()
                    stop_now = until()
                    self.kodi_call_max_ms = max(self.kodi_call_max_ms,
                                                (time.monotonic() - t_call) * 1000.0)
                    if stop_now:
                        break
                if now >= next_follow:
                    next_follow = now + 1.0
                    self._update_phase()
                    want_fps = follow_fps(cfg.fps) if cfg.follow_video else float(cfg.fps)
                    st['fps'] = self._govern(want_fps, now)
                    refresh_pacing()
                if now >= next_check:
                    next_check = now + 2.0
                    if cfg.max_seconds and (now - self.t_start) >= cfg.max_seconds:
                        self.request_stop('max')
                        break
                    try:
                        if shutil.disk_usage(cfg.save_dir).free < cfg.min_free:
                            self.request_stop('disk')
                            break
                    except OSError:
                        pass
                if now >= next_stats:
                    next_stats = now + 30.0
                    C.log('stats(direct): fps=%.2f hz=%.1f frames=%d pushed=%d same=%d decimated=%d '
                          'driver_skipped=%d copy=%.0f/%.0fms kodi_call_max=%.0fms restarts=%d '
                          'dropped=%d', st['fps'], st['hz'], frames, self.pushed,
                          self.dup_skipped, self.skipped_jobs, self.driver_skipped,
                          stream.copy_ms, stream.copy_max, self.kodi_call_max_ms,
                          self.capture_restarts, self.sink.dropped)
        finally:
            self.t_end = time.monotonic()
            self.direct_frames += frames
            self.captured += frames
            self.copy_ms, self.copy_max = stream.copy_ms, max(self.copy_max, stream.copy_max)
            stream.stop()
            self._retire_sink()
        return ok

    def _close_quiet(self, sink):
        try:
            sink.close()
        except Exception:
            C.log_exc('closing sink')

    def _retire_sink(self):
        """Finish the current ffmpeg part in the background so the next one starts at once."""
        sink, self.sink = self.sink, None
        if sink is None:
            return
        self.sink_dropped += sink.dropped
        t = threading.Thread(target=self._close_quiet, args=(sink,), daemon=True)
        t.start()
        self.retired.append(t)

    def _update_phase(self):
        try:
            tag = 'ui'
            if xbmc.getCondVisibility('Player.HasVideo'):
                tag = 'video:' + (xbmc.getInfoLabel('VideoPlayer.HdrType') or 'sdr')
            if self.pool is not None:
                self.pool.phase = tag
            mode = xbmc.getInfoLabel('System.ScreenMode')
            if mode:
                self.modes_seen.add(mode)
        except Exception:
            pass

    def _restart_sink(self):
        try:
            self.sink.close(timeout=10)
        except Exception:
            C.log_exc('closing dead sink')
        text = F.log_since(self.log_offset)
        bad = F.find_bad_option(text)
        if bad and bad not in self.dropped_opts:
            # a newer ffmpeg refuses a tuning option: carry on without it (not a real restart)
            self.dropped_opts.append(bad)
            C.log('ffmpeg rejected -%s, retrying without it', bad)
        else:
            self.restarts += 1
            self.last_error = F.last_error_line(text) or self.last_error
            C.log('ffmpeg stopped unexpectedly (restart %d/%d): %s', self.restarts, MAX_RESTARTS,
                  self.last_error)
            if self.restarts > MAX_RESTARTS:
                self.stop_reason = self.stop_reason or 'ffmpeg'
                return False
        try:
            self.sink = self._open_sink()
        except Exception:
            C.log_exc('reopening sink failed')
            self.stop_reason = self.stop_reason or 'ffmpeg'
            return False
        if not bad:
            C.notify(C.T(30420))
        return True

    # ---- finishing -----------------------------------------------------
    def _finish(self):
        self.phase = 'finalizing'
        if self.t_end is None and self.t_start is not None:
            self.t_end = time.monotonic()
        if self.sink is not None or self.retired:
            C.notify(C.T(30402), ms=2000)
        self._retire_sink()
        for t in self.retired:
            t.join(60)
        parts = [p for p in self.parts if os.path.exists(p) and os.path.getsize(p) > 1024]
        for p in self.parts:
            if p not in parts and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        if not parts:
            if self.stop_reason == 'ffmpeg':
                C.notify(C.T(30407) + (': ' + self.last_error if self.last_error else ''),
                         ms=8000, error=True)
            elif self.t_start is not None:
                C.notify(C.T(30417), error=True)
            return
        ok, merged = F.finalize(self.ffmpeg, parts, self.final, self.cfg.remux)
        duration = (self.t_end - self.t_start) if (self.t_start and self.t_end) else 0
        C.log('recording finished: parts=%d merged=%s captured=%d empty=%d dropped=%d '
              'capture_restarts=%d duration=%.1fs', len(parts), ok, self.captured,
              self.empty_grabs, self.sink_dropped,
              self.capture_restarts, duration)
        self._save_summary(duration, len(parts), ok)
        if ok and os.path.exists(self.final):
            msg = C.T(30403, '%s (%s, %s)' % (os.path.basename(self.final),
                                              C.fmt_duration(duration),
                                              C.fmt_size(os.path.getsize(self.final))))
            C.notify(msg, ms=6000, force=True)
            if merged > 1:
                C.notify(C.T(30414, merged), ms=4000)
        else:
            C.notify(C.T(30415), ms=6000, error=True)
        if self.stop_reason == 'disk':
            C.notify(C.T(30408), ms=6000, error=True)
        elif self.stop_reason == 'max':
            C.notify(C.T(30409), ms=6000)
        elif self.stop_reason == 'ffmpeg':
            C.notify(C.T(30407) + (': ' + self.last_error if self.last_error else ''),
                     ms=8000, error=True)

    def _save_summary(self, duration, parts, merged):
        cfg = self.cfg
        d = max(duration, 0.001)
        info = {
            'time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'duration_s': round(duration, 1),
            'resolution': '%dx%d' % (self.out_size or (cfg.w, cfg.h)),
            'capture_mode': cfg.capture_mode,
            'seg_seconds': {k: round(v, 1) for k, v in self.seg_time.items()},
            'direct_frames': self.direct_frames, 'direct_error': self.direct_error,
            'driver_skipped': self.driver_skipped, 'copy_ms_avg_max': [round(self.copy_ms, 1), round(self.copy_max, 1)],
            'kodi_call_max_ms': round(self.kodi_call_max_ms, 1),
            'auto': not cfg.manual, 'kodi_size': list(self.kodi_size_last or ()),
            'readers': self.workers_last, 'enc_threads': cfg.threads,
            'fps_cap': self.gov.cap, 'tuning': self.tuning_events[-10:],
            'fps_setting': cfg.fps, 'follow_video': cfg.follow_video,
            'timing': 'CFR' if cfg.cfr else 'VFR',
            'workers': cfg.workers, 'encoder': self.enc['name'] if self.enc else None,
            'grabs_per_s': round(self.captured / d, 1),
            'pushed_per_s': round(self.pushed / d, 1),
            'same_frames_skipped': self.dup_skipped,
            'skipped_jobs': self.skipped_jobs,
            'read_ms': round(self.read_ms, 1),
            'by_phase': {k: {'reads': v[0], 'avg_read_ms': round(v[1] / max(v[0], 1), 1)}
                         for k, v in self.phase_total.items()},
            'display_modes': sorted(self.modes_seen),
            'sink_dropped': self.sink_dropped,
            'capture_restarts': self.capture_restarts,
            'ffmpeg_restarts': self.restarts, 'parts': parts, 'merged': bool(merged),
        }
        C.log('summary: %s', json.dumps(info))
        try:
            with open(os.path.join(C.PROFILE, 'last_recording.json'), 'w') as f:
                json.dump(info, f, indent=1)
        except OSError:
            pass
