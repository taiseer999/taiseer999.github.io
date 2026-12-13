# -*- coding: utf-8 -*-
"""Direct read of the Amlogic vdin capture nodes (V4L2), experimental.

Kodi's own capture opens /dev/video71 (vdin1) with plain V4L2: pick the input, ask for NV12,
map a few buffers and stream.  This module repeats exactly that sequence from Python and
reports every step, so we can see whether frames can be read without Kodi's slow CPU
conversion.  Nothing here is used by recordings yet.
"""
import collections
import ctypes
import errno
import fcntl
import mmap
import os
import select
import subprocess
import time

from . import common as C

BUF_TYPE = 9            # V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE
MEM_MMAP = 1
FIELD_NONE = 1
POST_BLEND_INPUT = 6    # VIU1_WB0_POST_BLEND: video + GUI as sent to the display
NBUF = 4

u8, u16, u32, u64 = ctypes.c_uint8, ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint64


def fourcc(s):
    return ord(s[0]) | ord(s[1]) << 8 | ord(s[2]) << 16 | ord(s[3]) << 24


PIX_NV12 = fourcc('NV12')


class PlanePix(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('sizeimage', u32), ('bytesperline', u16), ('reserved', u16 * 6)]


class PixMp(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('width', u32), ('height', u32), ('pixelformat', u32), ('field', u32),
                ('colorspace', u32), ('plane_fmt', PlanePix * 8), ('num_planes', u8),
                ('flags', u8), ('ycbcr_enc', u8), ('quantization', u8), ('xfer_func', u8),
                ('reserved', u8 * 7)]


class FmtUnion(ctypes.Union):
    _fields_ = [('pix_mp', PixMp), ('raw', u8 * 200), ('align', u64)]


class Format(ctypes.Structure):
    _fields_ = [('type', u32), ('fmt', FmtUnion)]


class RequestBuffers(ctypes.Structure):
    _fields_ = [('count', u32), ('type', u32), ('memory', u32), ('capabilities', u32),
                ('flags', u8), ('reserved', u8 * 3)]


class PlaneM(ctypes.Union):
    _fields_ = [('mem_offset', u32), ('userptr', ctypes.c_ulong), ('fd', ctypes.c_int32)]


class Plane(ctypes.Structure):
    _fields_ = [('bytesused', u32), ('length', u32), ('m', PlaneM), ('data_offset', u32),
                ('reserved', u32 * 11)]


class Timeval(ctypes.Structure):
    _fields_ = [('tv_sec', ctypes.c_long), ('tv_usec', ctypes.c_long)]


class Timecode(ctypes.Structure):
    _fields_ = [('type', u32), ('flags', u32), ('frames', u8), ('seconds', u8),
                ('minutes', u8), ('hours', u8), ('userbits', u8 * 4)]


class BufM(ctypes.Union):
    _fields_ = [('offset', u32), ('userptr', ctypes.c_ulong),
                ('planes', ctypes.POINTER(Plane)), ('fd', ctypes.c_int32)]


class Buffer(ctypes.Structure):
    _fields_ = [('index', u32), ('type', u32), ('bytesused', u32), ('flags', u32),
                ('field', u32), ('timestamp', Timeval), ('timecode', Timecode),
                ('sequence', u32), ('memory', u32), ('m', BufM), ('length', u32),
                ('reserved2', u32), ('request_fd', ctypes.c_int32)]


def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord('V') << 8) | nr


def _iow(nr, size):
    return _ioc(1, nr, size)


def _iowr(nr, size):
    return _ioc(3, nr, size)


S_INPUT = _iowr(39, ctypes.sizeof(ctypes.c_int))
S_FMT = _iowr(5, ctypes.sizeof(Format))
REQBUFS = _iowr(8, ctypes.sizeof(RequestBuffers))
QUERYBUF = _iowr(9, ctypes.sizeof(Buffer))
QBUF = _iowr(15, ctypes.sizeof(Buffer))
DQBUF = _iowr(17, ctypes.sizeof(Buffer))
STREAMON = _iow(18, ctypes.sizeof(ctypes.c_int))
STREAMOFF = _iow(19, ctypes.sizeof(ctypes.c_int))


class RealIO:
    """The few OS calls the probe needs; tests replace this with a fake device."""

    def open(self, path):
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)

    def ioctl(self, req, arg):
        fcntl.ioctl(self.fd, req, arg)

    def mmap(self, length, offset):
        return mmap.mmap(self.fd, length, mmap.MAP_SHARED, mmap.PROT_READ, offset=offset)

    def wait(self, timeout):
        p = select.poll()
        p.register(self.fd, select.POLLIN)
        return bool(p.poll(int(timeout * 1000)))

    def close(self):
        os.close(self.fd)


def _err(e):
    return '%s (%s)' % (errno.errorcode.get(e.errno, e.errno), os.strerror(e.errno or 0))


def _luma_stats(data, stride, width, height):
    """Mean Y, share of near-black samples and mean chroma, sampled."""
    y_size = stride * height
    ys = data[0:y_size:997]
    uv = data[y_size:y_size + y_size // 2:499]
    if not ys:
        return {}
    return {'luma_mean': round(sum(ys) / len(ys), 1),
            'black_pct': round(100.0 * sum(1 for v in ys if v <= 20) / len(ys), 1),
            'chroma_mean': round(sum(uv) / max(len(uv), 1), 1)}


def probe(path, input_index=POST_BLEND_INPUT, width=1920, height=1080, seconds=4.0, io=None):
    """Open `path`, stream NV12 from `input_index` for `seconds`; never raises.

    Returns a dict: steps (list of (name, result)), ok, frames, fps, dropped, fmt, stats,
    first_frame (bytes of the first frame, for a sample image).
    """
    io = io or RealIO()
    res = {'device': path, 'input': input_index, 'steps': [], 'ok': False, 'frames': 0,
           'fps': 0.0, 'dropped': 0, 'fmt': {}, 'stats': {}, 'first_frame': None}
    steps = res['steps']
    maps, opened, streaming = [], False, False

    def attempt(name, fn):
        try:
            out = fn()
            steps.append((name, 'ok'))
            return True, out
        except OSError as e:
            steps.append((name, _err(e)))
            return False, None

    try:
        ok, _ = attempt('open', lambda: io.open(path))
        if not ok:
            return res
        opened = True
        if not attempt('S_INPUT %d' % input_index,
                       lambda: io.ioctl(S_INPUT, ctypes.c_int(input_index)))[0]:
            return res
        fmt = Format()
        fmt.type = BUF_TYPE
        pm = fmt.fmt.pix_mp
        pm.width, pm.height, pm.pixelformat, pm.field, pm.num_planes = \
            width, height, PIX_NV12, FIELD_NONE, 1
        if not attempt('S_FMT NV12 %dx%d' % (width, height), lambda: io.ioctl(S_FMT, fmt))[0]:
            return res
        stride = pm.plane_fmt[0].bytesperline or pm.width
        res['fmt'] = {'width': pm.width, 'height': pm.height, 'stride': stride,
                      'sizeimage': pm.plane_fmt[0].sizeimage, 'planes': pm.num_planes,
                      'pixelformat': 'NV12' if pm.pixelformat == PIX_NV12 else hex(pm.pixelformat),
                      'colorspace': pm.colorspace, 'ycbcr_enc': pm.ycbcr_enc,
                      'quantization': pm.quantization, 'xfer_func': pm.xfer_func}
        req = RequestBuffers()
        req.count, req.type, req.memory = NBUF, BUF_TYPE, MEM_MMAP
        ok, _ = attempt('REQBUFS', lambda: io.ioctl(REQBUFS, req))
        if not ok or req.count == 0:
            if ok:
                steps[-1] = ('REQBUFS', 'granted 0 buffers')
            return res

        bufs = []
        for i in range(req.count):
            planes = (Plane * 1)()
            b = Buffer()
            b.index, b.type, b.memory, b.length = i, BUF_TYPE, MEM_MMAP, 1
            b.m.planes = ctypes.cast(planes, ctypes.POINTER(Plane))
            ok, _ = attempt('QUERYBUF %d' % i, lambda b=b: io.ioctl(QUERYBUF, b))
            if not ok:
                return res
            ok, mm = attempt('mmap %d' % i,
                             lambda p=planes: io.mmap(p[0].length, p[0].m.mem_offset))
            if not ok:
                return res
            maps.append(mm)
            bufs.append((b, planes))
            ok, _ = attempt('QBUF %d' % i, lambda b=b: io.ioctl(QBUF, b))
            if not ok:
                return res
        ok, _ = attempt('STREAMON', lambda: io.ioctl(STREAMON, ctypes.c_int(BUF_TYPE)))
        if not ok:
            return res
        streaming = True

        t_start = time.monotonic()
        t_first = t_last = None
        prev_seq = None
        while True:
            now = time.monotonic()
            if res['frames'] == 0 and now - t_start > 3.0:
                steps.append(('first frame', 'TIMEOUT: no frame within 3 s'))
                break
            if res['frames'] and now - t_first >= seconds:
                break
            if not io.wait(0.5):
                continue
            b = Buffer()
            planes = (Plane * 1)()
            b.type, b.memory, b.length = BUF_TYPE, MEM_MMAP, 1
            b.m.planes = ctypes.cast(planes, ctypes.POINTER(Plane))
            try:
                io.ioctl(DQBUF, b)
            except OSError as e:
                if e.errno == errno.EAGAIN:
                    continue
                steps.append(('DQBUF', _err(e)))
                break
            t_last = time.monotonic()
            if res['frames'] == 0:
                t_first = t_last
                steps.append(('first frame', 'ok after %.2f s' % (t_last - t_start)))
                used = planes[0].bytesused or planes[0].length
                data = bytes(maps[b.index][:used])
                res['first_frame'] = data
                res['stats'] = _luma_stats(data, stride, pm.width, pm.height)
            if prev_seq is not None and b.sequence > prev_seq + 1:
                res['dropped'] += b.sequence - prev_seq - 1
            prev_seq = b.sequence
            res['frames'] += 1
            try:
                io.ioctl(QBUF, b)
            except OSError as e:
                steps.append(('QBUF (requeue)', _err(e)))
                break
        if res['frames'] > 1 and t_last > t_first:
            res['fps'] = round((res['frames'] - 1) / (t_last - t_first), 1)
        res['ok'] = res['frames'] > 0
        return res
    finally:
        if streaming:
            try:
                io.ioctl(STREAMOFF, ctypes.c_int(BUF_TYPE))
            except OSError:
                pass
        for m in maps:
            try:
                m.close()
            except Exception:
                pass
        if opened:
            try:
                io.close()
            except OSError:
                pass


def describe(res):
    """Human-readable lines for the on-screen report and the log."""
    lines = ['== %s (input %s)' % (res['device'], res['input'])]
    lines += ['  %s: %s' % s for s in res['steps']]
    f = res['fmt']
    if f:
        lines.append('  format: %s %dx%d stride %d, colorspace %d xfer %d quant %d' % (
            f['pixelformat'], f['width'], f['height'], f['stride'], f['colorspace'],
            f['xfer_func'], f['quantization']))
    if res['frames']:
        lines.append('  frames: %d  speed: %.1f fps  skipped by driver: %d' %
                     (res['frames'], res['fps'], res['dropped']))
    if res['stats']:
        s = res['stats']
        lines.append('  picture: luma %.0f, black %.0f%%, chroma %.0f' %
                     (s['luma_mean'], s['black_pct'], s['chroma_mean']))
    return lines


def summary(res):
    if res['ok']:
        return '%s %.1f fps' % (os.path.basename(res['device']), res['fps'])
    bad = [s for s in res['steps'] if s[1] != 'ok' and not s[1].startswith('ok')]
    return '%s FAILED %s' % (os.path.basename(res['device']), '%s: %s' % bad[-1] if bad else 'no frames')


def save_sample_png(ffmpeg, res, out_path):
    """Convert the first frame (NV12, BT.709 limited) to a PNG; -> True on success."""
    f, data = res['fmt'], res['first_frame']
    if not (ffmpeg and f and data):
        return False
    need = f['stride'] * f['height'] * 3 // 2
    if len(data) < need:
        return False
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'nv12',
           '-video_size', '%dx%d' % (f['stride'], f['height']), '-i', 'pipe:0', '-frames:v', '1',
           '-vf', 'crop=%d:%d:0:0,scale=in_color_matrix=bt709:in_range=tv,format=rgb24' %
                  (f['width'], f['height']), '-y', out_path]
    try:
        r = subprocess.run(cmd, input=data[:need], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=30)
        return r.returncode == 0 and os.path.exists(out_path)
    except Exception:
        C.log_exc('sample png failed')
        return False


class VdinError(Exception):
    """A V4L2 step failed; .step names it (e.g. 'S_INPUT 6') and .text says why."""

    def __init__(self, step, text):
        super().__init__('%s: %s' % (step, text))
        self.step, self.text = step, text

    @property
    def busy(self):
        return 'EBUSY' in self.text


class Stream:
    """Continuous NV12 reader for a vdin node, used by the recorder's direct mode."""

    def __init__(self, path, input_index=POST_BLEND_INPUT, width=1920, height=1080, io=None):
        self.path, self.input_index, self.width, self.height = path, input_index, width, height
        self.io = io or RealIO()
        self.maps, self.fmt, self.need = [], {}, 0
        self.copies, self.copy_ms, self.copy_max = 0, 0.0, 0.0
        self._opened = self._streaming = False

    def _do(self, name, fn):
        try:
            return fn()
        except OSError as e:
            raise VdinError(name, _err(e))

    def start(self):
        try:
            self._do('open', lambda: self.io.open(self.path))
            self._opened = True
            self._do('S_INPUT %d' % self.input_index,
                     lambda: self.io.ioctl(S_INPUT, ctypes.c_int(self.input_index)))
            fmt = Format()
            fmt.type = BUF_TYPE
            pm = fmt.fmt.pix_mp
            pm.width, pm.height, pm.pixelformat, pm.field, pm.num_planes = \
                self.width, self.height, PIX_NV12, FIELD_NONE, 1
            self._do('S_FMT NV12 %dx%d' % (self.width, self.height), lambda: self.io.ioctl(S_FMT, fmt))
            stride = pm.plane_fmt[0].bytesperline or pm.width
            self.fmt = {'width': pm.width, 'height': pm.height, 'stride': stride}
            self.need = stride * pm.height * 3 // 2
            req = RequestBuffers()
            req.count, req.type, req.memory = NBUF, BUF_TYPE, MEM_MMAP
            self._do('REQBUFS', lambda: self.io.ioctl(REQBUFS, req))
            if req.count == 0:
                raise VdinError('REQBUFS', 'granted 0 buffers')
            for i in range(req.count):
                planes = (Plane * 1)()
                b = Buffer()
                b.index, b.type, b.memory, b.length = i, BUF_TYPE, MEM_MMAP, 1
                b.m.planes = ctypes.cast(planes, ctypes.POINTER(Plane))
                self._do('QUERYBUF %d' % i, lambda b=b: self.io.ioctl(QUERYBUF, b))
                self.maps.append(self._do('mmap %d' % i, lambda p=planes: self.io.mmap(
                    p[0].length, p[0].m.mem_offset)))
                self._do('QBUF %d' % i, lambda b=b: self.io.ioctl(QBUF, b))
            self._do('STREAMON', lambda: self.io.ioctl(STREAMON, ctypes.c_int(BUF_TYPE)))
            self._streaming = True
        except VdinError:
            self.stop()
            raise

    def next_frame(self, timeout, want=None):
        """-> None on timeout, (None, seq) if `want(seq)` declined the frame, else (bytes, seq)."""
        if not self.io.wait(timeout):
            return None
        b = Buffer()
        planes = (Plane * 1)()
        b.type, b.memory, b.length = BUF_TYPE, MEM_MMAP, 1
        b.m.planes = ctypes.cast(planes, ctypes.POINTER(Plane))
        try:
            self.io.ioctl(DQBUF, b)
        except OSError as e:
            if e.errno == errno.EAGAIN:
                return None
            raise VdinError('DQBUF', _err(e))
        data = None
        if want is None or want(b.sequence):
            t0 = time.perf_counter()
            data = bytes(self.maps[b.index][:self.need])
            dt = (time.perf_counter() - t0) * 1000.0
            self.copy_ms = dt if not self.copies else self.copy_ms + 0.1 * (dt - self.copy_ms)
            self.copy_max = max(self.copy_max, dt)
            self.copies += 1
            if len(data) < self.need:
                data = None
        try:
            self.io.ioctl(QBUF, b)
        except OSError as e:
            raise VdinError('QBUF', _err(e))
        return data, b.sequence

    def stop(self):
        if self._streaming:
            try:
                self.io.ioctl(STREAMOFF, ctypes.c_int(BUF_TYPE))
            except OSError:
                pass
            self._streaming = False
        for m in self.maps:
            try:
                m.close()
            except Exception:
                pass
        self.maps = []
        if self._opened:
            try:
                self.io.close()
            except OSError:
                pass
            self._opened = False
