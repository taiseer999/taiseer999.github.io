# -*- coding: utf-8 -*-
"""Diagnostics: capture test and log export."""
import json
import os
import subprocess
import threading
import time
import zipfile

import xbmc
import xbmcgui

from . import common as C
from . import ffmpegtools as F


def _stats(buf):
    """Sample the BGRA buffer and describe it."""
    step = 4 * 211
    px = [(buf[i], buf[i + 1], buf[i + 2], buf[i + 3]) for i in range(0, len(buf) - 3, step)]
    n = max(len(px), 1)
    black = sum(1 for b, g, r, a in px if max(b, g, r) <= 8)
    return {
        'samples': n,
        'black_pct': 100.0 * black / n,
        'avg_r': sum(p[2] for p in px) / n,
        'avg_g': sum(p[1] for p in px) / n,
        'avg_b': sum(p[0] for p in px) / n,
        'avg_a': sum(p[3] for p in px) / n,
    }


SIZES = [(640, 360), (854, 480), (960, 540), (1280, 720)]


def _bench(w, h, workers, warm=1.0, seconds=2.0):
    """Reads per second with `workers` readers; the first second is warm-up (stream start)."""
    counts = [0] * workers
    t_start = time.monotonic()
    t_count = t_start + warm
    t_end = t_count + seconds

    def work(i):
        cap = xbmc.RenderCapture()
        while time.monotonic() < t_end:
            try:
                cap.capture(w, h, True)
            except TypeError:
                cap.capture(w, h)
            b = cap.getImage(300)
            if b and len(b) == w * h * 4 and time.monotonic() >= t_count:
                counts[i] += 1
    threads = [threading.Thread(target=work, args=(i,)) for i in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return sum(counts) / seconds


def _video_text():
    if not xbmc.getCondVisibility('Player.HasVideo'):
        return 'no video playing (GUI only)'
    return '%s %s hdr=%s' % (xbmc.getInfoLabel('VideoPlayer.VideoResolution'),
                             xbmc.getInfoLabel('VideoPlayer.VideoCodec'),
                             xbmc.getInfoLabel('VideoPlayer.HdrType') or 'sdr')


def run_test(delay=8):
    from . import recorder
    ffmpeg = F.find_ffmpeg()
    # close the settings window and give the user time to return to the video, so the
    # numbers describe real recording conditions instead of a dialog drawn over the video
    xbmc.executebuiltin('Dialog.Close(all,true)')
    C.notify(C.T(30432, delay), ms=delay * 1000, force=True)
    if xbmc.Monitor().waitForAbort(delay + 0.5):
        return
    lines = []
    target = recorder.follow_fps(30)
    lines.append('Video: %s' % _video_text())
    lines.append('Display: %s   (capture target %.2f fps)' % (xbmc.getInfoLabel('System.ScreenMode'), target))
    lines.append('ffmpeg: %s' % (ffmpeg or 'NOT FOUND'))
    lines.append('')
    results = {}
    for bw, bh in SIZES:
        one = _bench(bw, bh, 1)
        four = _bench(bw, bh, 4)
        results[(bw, bh)] = (one, four)
        lines.append('%dx%d : 1 reader %.1f/s   |   4 readers %.1f/s' % (bw, bh, one, four))
    ok = [sz for sz in SIZES if max(results[sz]) >= target * 0.95]
    lines.append('')
    if ok:
        best = ok[-1]
        lines.append('Recommended: %dx%d (can sustain ~%.0f fps)' % (best[0], best[1], max(results[best])))
    else:
        best = max(SIZES, key=lambda sz: max(results[sz]))
        lines.append('No size reaches %.0f fps here. Fastest: %dx%d (~%.1f fps). This is a limit of '
                     'the capture inside CoreELEC for this content.' % (target, best[0], best[1], max(results[best])))
    # one picture so the colours / content can be checked
    w, h = 1280, 720
    cap = xbmc.RenderCapture()
    try:
        cap.capture(w, h, True)
    except TypeError:
        cap.capture(w, h)
        lines.append('! RenderCapture has no composite flag (video-only capture)')
    buf = cap.getImage(4000)
    png = os.path.join(C.PROFILE, 'test_capture.png')
    if buf and len(buf) == w * h * 4 and ffmpeg:
        s = _stats(buf)
        lines.append('Picture: %.0f%% black, avg R/G/B %.0f/%.0f/%.0f' %
                     (s['black_pct'], s['avg_r'], s['avg_g'], s['avg_b']))
        try:
            r = subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo',
                                '-pix_fmt', 'bgra', '-video_size', '%dx%d' % (w, h), '-i', 'pipe:0',
                                '-frames:v', '1', '-vf', 'format=rgb24', '-y', png],
                               input=bytes(buf), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
            lines.append('Image: %s' % (png if r.returncode == 0 else 'failed'))
        except Exception as e:
            lines.append('PNG failed: %s' % e)
    else:
        lines.append('Picture: no frame returned')
    C.log('capture test: %s', ' | '.join(l for l in lines if l))
    try:
        summary = '%s | %s | %s' % (_video_text(), ' '.join(
            '%dp %.1f/%.1f' % (sz[1], r[0], r[1]) for sz, r in results.items()),
            xbmc.getInfoLabel('System.ScreenMode'))
        with open(os.path.join(C.PROFILE, 'last_test.json'), 'w') as f:
            json.dump({'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'summary': summary}, f)
    except OSError:
        pass
    xbmcgui.Dialog().textviewer(C.T(30421), '\n'.join(lines))


def run_vdin_test(delay=8):
    """Try reading the vdin capture nodes directly (video + GUI, no Kodi conversion)."""
    from . import vdin
    ffmpeg = F.find_ffmpeg()
    xbmc.executebuiltin('Dialog.Close(all,true)')
    C.notify(C.T(30432, delay), ms=delay * 1000, force=True)
    if xbmc.Monitor().waitForAbort(delay + 0.5):
        return
    lines = ['Video: %s' % _video_text(), 'Display: %s' % xbmc.getInfoLabel('System.ScreenMode')]
    parts = []
    for dev in ('/dev/video70', '/dev/video71'):
        res = vdin.probe(dev)
        lines += vdin.describe(res)
        parts.append(vdin.summary(res))
        png = os.path.join(C.PROFILE, 'vdin_sample_%s.png' % dev[-2:])
        if res['ok'] and vdin.save_sample_png(ffmpeg, res, png):
            lines.append('  sample image: %s' % png)
    lines.append('')
    lines.append('Send the problem report afterwards; it contains this result.')
    C.log('vdin test: %s', ' | '.join(l.strip() for l in lines if l))
    try:
        with open(os.path.join(C.PROFILE, 'last_vdin_test.json'), 'w') as f:
            json.dump({'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'summary': ' | '.join(parts)}, f)
    except OSError:
        pass
    xbmcgui.Dialog().textviewer(C.T(30421), '\n'.join(lines))


def export_logs():
    out = os.path.join(C.PROFILE, 'screenrec_logs_%s.zip' % time.strftime('%Y%m%d_%H%M%S'))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in ('screenrec.log', 'screenrec.log.1', 'ffmpeg.log', 'test_capture.png'):
            p = os.path.join(C.PROFILE, name)
            if os.path.exists(p):
                z.write(p, arcname=name)
    xbmcgui.Dialog().ok(C.ADDON_NAME, C.T(30416, out))
