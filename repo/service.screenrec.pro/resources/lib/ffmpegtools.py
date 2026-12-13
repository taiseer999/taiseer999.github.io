# -*- coding: utf-8 -*-
"""Everything that builds or runs ffmpeg commands."""
import os
import re
import shutil
import subprocess

from . import common as C

# 1080p was removed on purpose: Kodi's capture converts every frame on the CPU, so its
# cost grows with the pixel count and 1080p cannot reach a smooth rate on these boxes.
# (Settings saved with the old indices are clamped to the last entry.)
# index = the stored setting value; 2 is the removed 1080p and now maps to 720p
RESOLUTIONS = [(854, 480), (1280, 720), (1280, 720), (640, 360), (960, 540)]
FPS_VALUES = [24, 25, 30]
CRF_VALUES = [28, 23, 19]                    # low / medium / high
PRESETS = ['ultrafast', 'superfast', 'veryfast']
NICE_VALUES = [15, 8, 0]                     # encoder: low / medium / high priority
WORKER_NICE = [10, 5, 0]                     # capture threads: same levels, milder
HW_KBPS_720 = [3500, 6000, 10000]            # hardware encoder bitrate at 720p


# Options that only tune things.  If a newer ffmpeg refuses one of them, the recorder drops it
# and retries instead of failing (this is what broke recording after an ffmpeg update).
OPTIONAL_OPTS = ('thread_queue_size', 'force_key_frames', 'video_track_timescale',
                 'flush_packets', 'frag_duration')


def find_bad_option(text):
    """Name of an optional option that ffmpeg complained about in `text`, else None."""
    for pat in (r"Option (\S+) .*?cannot be applied", r"Unrecognized option '([^']+)'",
                r"Option (\S+) not found"):
        m = re.search(pat, text or '')
        if m:
            name = m.group(1).lstrip('-').split(':')[0]
            return name if name in OPTIONAL_OPTS else None
    return None


def strip_option(cmd, name):
    """Remove `-name value` from an ffmpeg command line."""
    out, skip = [], False
    for arg in cmd:
        if skip:
            skip = False
            continue
        if arg.startswith('-') and arg.lstrip('-').split(':')[0] == name:
            skip = True
            continue
        out.append(arg)
    return out


def log_since(offset):
    """ffmpeg.log text written after byte `offset`."""
    try:
        with open(C.FFMPEG_LOG, 'rb') as f:
            f.seek(offset)
            return f.read().decode('utf-8', 'ignore')
    except OSError:
        return ''


def last_error_line(text):
    lines = [l.strip() for l in (text or '').splitlines() if l.strip() and not l.startswith('---')]
    lines = [l for l in lines if 'ffmpeg ' not in l[:40] and not l.startswith('/')]
    return lines[-1][:160] if lines else ''


def find_ffmpeg():
    p = shutil.which('ffmpeg')
    if p:
        return p
    for cand in ('/usr/bin/ffmpeg', '/storage/.kodi/addons/tools.ffmpeg-tools/bin/ffmpeg'):
        if os.path.exists(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def _run(cmd, timeout):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def probe_hw(ffmpeg):
    """Return a pixel format that h264_v4l2m2m accepts here, or None."""
    for pix_fmt in ('yuv420p', 'nv12'):
        cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'lavfi',
               '-i', 'color=c=black:s=1280x720:r=30', '-frames:v', '8',
               '-pix_fmt', pix_fmt, '-c:v', 'h264_v4l2m2m', '-b:v', '4M',
               '-f', 'null', '-']
        try:
            r = _run(cmd, 12)
            if r.returncode == 0:
                return pix_fmt
            C.log('hw probe (%s) failed: %s', pix_fmt, r.stderr[-300:].decode('utf-8', 'ignore'))
        except Exception:
            C.log_exc('hw probe exception')
    return None


def choose_encoder(ffmpeg, want_hw):
    """-> dict(name, pix_fmt, hw). Falls back to software when hardware is unusable."""
    if want_hw:
        pf = probe_hw(ffmpeg)
        if pf:
            return {'name': 'h264_v4l2m2m', 'pix_fmt': pf, 'hw': True, 'fallback': False}
        return {'name': 'libx264', 'pix_fmt': 'yuv420p', 'hw': False, 'fallback': True}
    return {'name': 'libx264', 'pix_fmt': 'yuv420p', 'hw': False, 'fallback': False}


def build_cmd(ffmpeg, cfg, enc, out_path, src=None, out=None):
    """ffmpeg reads raw frames from stdin and writes a fragmented MP4.

    `src` describes the raw input: {'kind': 'bgra', 'w', 'h'} (Kodi's composite capture,
    the default) or {'kind': 'nv12', 'w', 'h', 'stride'} (direct vdin frames).  `out` is the
    output size; frames are scaled to it when it differs (parts of one file must match).

    * Default timing is VFR: every frame keeps the wall-clock time it arrived, so the
      recording follows the real rhythm of the source (24p film stays 24p, a still GUI
      costs almost nothing).  -cfr switches to a constant frame rate instead.
    * Colour conversion is forced to BT.709 limited range so colours match the SDR picture.
    * -flush_packets/-frag_duration push data to disk every second, so a crash or a
      killed Kodi loses about a second instead of the whole file.
    """
    fps = cfg.fps
    src = src or {'kind': 'bgra', 'w': cfg.w, 'h': cfg.h}
    ow, oh = out or (src['w'], src['h'])
    resize = (ow, oh) != (src['w'], src['h'])
    if src['kind'] == 'nv12':
        pix_in, size_in = 'nv12', '%dx%d' % (src.get('stride', src['w']), src['h'])
        steps = []
        if src.get('stride', src['w']) != src['w']:
            steps.append('crop=%d:%d:0:0' % (src['w'], src['h']))
        sc = 'scale=%s' % ('%d:%d:' % (ow, oh) if resize else '')
        steps.append(sc + 'in_range=tv:out_range=tv:in_color_matrix=bt709:out_color_matrix=bt709:'
                     'flags=%s' % ('bicubic' if resize else 'fast_bilinear'))
    else:
        pix_in, size_in = 'bgra', '%dx%d' % (src['w'], src['h'])
        sc = 'scale=%s' % ('%d:%d:' % (ow, oh) if resize else '')
        steps = [sc + 'in_range=full:out_range=tv:out_color_matrix=bt709:flags=%s' %
                 ('bicubic' if resize else 'fast_bilinear')]
    vf = ','.join(steps + ['format=%s' % enc['pix_fmt']])
    w, h = ow, oh
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'warning', '-nostats',
           '-f', 'rawvideo', '-pix_fmt', pix_in, '-video_size', size_in,
           '-framerate', str(fps), '-use_wallclock_as_timestamps', '1',
           '-i', 'pipe:0', '-vf', vf]
    if cfg.cfr:
        cmd += ['-fps_mode:v', 'cfr', '-r', str(fps)]
    else:
        cmd += ['-fps_mode:v', 'vfr']
    gop = str(fps * 2)
    if enc['hw']:
        kbps = int(HW_KBPS_720[cfg.quality] * (w * h) / (1280 * 720.0))
        cmd += ['-c:v', enc['name'], '-b:v', '%dk' % max(kbps, 1000), '-g', gop]
    else:
        cmd += ['-c:v', 'libx264', '-preset', PRESETS[cfg.preset], '-tune', 'zerolatency',
                '-crf', str(CRF_VALUES[cfg.quality]), '-g', gop,
                '-force_key_frames', 'expr:gte(t,n_forced*2)',
                '-threads', str(cfg.threads)]
    cmd += ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-color_range', 'tv', '-video_track_timescale', '90000',
            '-movflags', '+frag_keyframe+empty_moov+default_base_moof',
            '-flush_packets', '1', '-frag_duration', '1000000', '-y', out_path]
    nice = shutil.which('nice')
    if nice and cfg.nice:
        cmd = [nice, '-n', str(cfg.nice)] + cmd
    return cmd


def _concat_line(path):
    return "file '%s'\n" % path.replace("'", "'\\''")


def finalize(ffmpeg, parts, final, remux):
    """Turn the recorded part files into the final file.

    Returns (ok, merged_count). On any failure the original part files are kept.
    """
    try:
        if len(parts) == 1:
            if not remux:
                os.replace(parts[0], final)
                return True, 1
            tmp = final + '.tmp.mp4'
            r = _run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-i', parts[0],
                      '-c', 'copy', '-movflags', '+faststart', tmp], 1800)
            if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
                os.replace(tmp, final)
                os.remove(parts[0])
            else:
                C.log('remux failed: %s', r.stderr[-300:].decode('utf-8', 'ignore'))
                if os.path.exists(tmp):
                    os.remove(tmp)
                os.replace(parts[0], final)      # keep the fragmented MP4, it still plays
            return True, 1

        listfile = os.path.join(C.PROFILE, 'concat.txt')
        with open(listfile, 'w', encoding='utf-8') as f:
            for p in parts:
                f.write(_concat_line(p))
        tmp = final + '.tmp.mp4'
        r = _run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat',
                  '-safe', '0', '-i', listfile, '-c', 'copy', '-movflags', '+faststart', tmp], 3600)
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024:
            os.replace(tmp, final)
            for p in parts:
                try:
                    os.remove(p)
                except OSError:
                    pass
            return True, len(parts)
        C.log('concat failed: %s', r.stderr[-300:].decode('utf-8', 'ignore'))
        if os.path.exists(tmp):
            os.remove(tmp)
        return False, len(parts)
    except Exception:
        C.log_exc('finalize failed')
        return False, len(parts)
