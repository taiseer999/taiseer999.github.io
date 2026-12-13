# -*- coding: utf-8 -*-
"""Automatic performance tuning, so nobody has to touch resolution / thread settings.

What is decided here, and from what:
* readers (capture threads): from the number of CPU cores and the current load;
* encoder threads: same;
* Kodi-mode internal size: starts from what this box managed last time for the same kind
  of picture (GUI / SDR video / HDR10 ...), then steps down when the readers cannot reach
  the target frame rate and cautiously up when there is plenty of headroom;
* frame-rate cap: lowered when the encoder cannot keep up (frames would be dropped).
The output file is always 1080p; only the internal capture size varies.
"""
import json
import os

from . import common as C

KODI_SIZES = [(640, 360), (854, 480), (960, 540), (1280, 720)]
DEFAULT_START = {'ui': 2, 'video': 1}          # 540p for the GUI, 480p for video until learned
PATH = os.path.join(C.PROFILE, 'autotune.json')

# timing (module level so tests can shorten them)
MIN_SEG_S = 6.0         # settle time after a segment starts before judging it
WINDOW_S = 5.0          # measurement window for reads per second
HOLD_DOWN_S = 8.0       # minimum time between size changes when stepping down
HOLD_UP_S = 25.0        # ... and before trying a bigger size
GOV_DROP_GAP_S = 3.0    # minimum time between frame-rate reductions
GOV_CLEAN_S = 30.0      # drop-free time before the frame-rate cap is relaxed again


def cores():
    return max(1, os.cpu_count() or 1)


def load_ratio():
    try:
        return os.getloadavg()[0] / cores()
    except (OSError, AttributeError):
        return 0.0


def pick_workers():
    """Capture readers.  Inside Kodi most of a read is serial: a 2nd reader gives about 2/3 of
    the possible gain and more add almost nothing, so more than 2 only costs CPU."""
    if cores() <= 2 or load_ratio() > 1.25:
        return 1
    return 2


def pick_encoder_threads():
    t = cores() - 1 if cores() > 2 else 1          # leave a core for Kodi and the capture
    if load_ratio() > 1.0:
        t -= 1
    return max(1, min(4, t))


def _load():
    try:
        with open(PATH) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def start_index(tag):
    """Size index to start with for picture kind `tag` ('ui', 'video:hdr10', ...)."""
    default = DEFAULT_START['ui' if tag == 'ui' else 'video']
    try:
        idx = int(_load().get(tag, default))
    except (TypeError, ValueError):
        idx = default
    return min(max(idx, 0), len(KODI_SIZES) - 1)


def remember(tag, idx):
    data = _load()
    if data.get(tag) == idx:
        return
    data[tag] = idx
    try:
        with open(PATH, 'w') as f:
            json.dump(data, f)
    except OSError:
        pass


def learned_line():
    data = _load()
    if not data:
        return 'Autotune learned: nothing yet'
    return 'Autotune learned: ' + ' '.join(
        '%s=%dx%d' % ((k,) + KODI_SIZES[min(max(int(v), 0), len(KODI_SIZES) - 1)])
        for k, v in sorted(data.items()) if isinstance(v, int))


def next_index(idx, achieved, target, cap_est, held_s, too_slow):
    """Pick the Kodi-mode size index for the next stretch.

    achieved: successful reads per second over the last window; target: wanted frames/s;
    cap_est: reads/s the readers could sustain; too_slow: sizes already found too slow."""
    if held_s >= HOLD_DOWN_S and achieved < 0.85 * target and idx > 0:
        too_slow.add(idx)
        return idx - 1
    if held_s >= HOLD_UP_S and idx < len(KODI_SIZES) - 1 and (idx + 1) not in too_slow:
        cur, nxt = KODI_SIZES[idx], KODI_SIZES[idx + 1]
        predicted = cap_est * (cur[0] * cur[1]) / float(nxt[0] * nxt[1])
        if predicted >= 1.5 * target:
            return idx + 1
    return idx


class Governor:
    """Caps the offered frame rate when the encoder cannot keep up (dropped frames)."""

    def __init__(self):
        self.cap = None
        self.last_dropped = 0
        self.t_change = self.t_clean = 0.0

    def update(self, dropped_total, wanted_fps, now, events=None):
        new = dropped_total - self.last_dropped
        self.last_dropped = dropped_total
        if new > 0:
            self.t_clean = now
            if now - self.t_change >= GOV_DROP_GAP_S:
                base = self.cap or wanted_fps
                self.cap = max(12.0, base * 0.8)
                self.t_change = now
                if events is not None:
                    events.append('fps cap %.1f (encoder dropped %d frames)' % (self.cap, new))
        elif self.cap is not None and now - self.t_clean >= GOV_CLEAN_S and \
                now - self.t_change >= GOV_CLEAN_S:
            self.cap *= 1.15
            self.t_change = now
            if self.cap >= wanted_fps:
                self.cap = None
            if events is not None:
                events.append('fps cap relaxed to %s' % ('none' if self.cap is None else '%.1f' % self.cap))
        return self.cap
