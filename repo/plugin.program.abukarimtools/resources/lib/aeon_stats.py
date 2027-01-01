# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""AB Tools 5.2.75 - the "Aeon MQ 9" statistics panel for Arctic Fuse 3.

    RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/aeon_stats.py)

The window (ABK_AeonStats.xml, in the active skin) has the look of the skin Aeon MQ 9 Mod's
DialogPlayerProcessInfo and only draws. That dialog reads info labels which only modified Kodi builds
have (video.dovi.*, amlogic.vs10.* ...), so on CoreELEC 22 most of it would stay empty. Here each value is
looked for in this order, and a row nobody can fill is left out:

  1. the names Aeon uses (modified builds)
  2. Kodi 22 / CoreELEC 22's own (amlogic.displaymode, amlogic.eoft_gamut, videolivebitrate ...)
  3. Player.Process(video.sidedata), CoreELEC 22's raw Dolby Vision / HDR payloads: the configuration
     record, MDCV and CLL are read here; the per-frame RPU (L1, L5, L6, CM version) through
     script.module.sidedata when that add-on is on the box (TinyPPI installs it)

Written once a second into Window(Home) properties abk.aq.<key>: <section>.<n>.l / .v / .b (label, value,
bar step 0-20), g.m.<n> / g.a.<n> (columns of the HDR Live graph), live, title, sub, img.hdr / audio / res / codec / channels (picture names), sp.<speaker>.
"""
import base64
import json
import os
import re
import struct
import sys
import threading
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import xbmc                                                     # noqa: E402
import xbmcgui                                                  # noqa: E402
import xbmcvfs                                                  # noqa: E402

from resources.lib import lucent_playerinfo as lp               # noqa: E402

HOME = xbmcgui.Window(10000)
PREFIX = 'abk.aq.'
WINDOW = 'ABK_AeonStats.xml'
ROWS = {'video': 9, 'proc': 9, 'sys': 9, 'audio': 9, 'dv': 9, 'meta': 9}
BAR_STEPS = 20
SPEAKERS = ('FL', 'FR', 'FC', 'SW', 'SL', 'SR', 'BL', 'BR', 'TML', 'TMR')
_BY_CHANNELS = {1: ('FC',), 2: ('FL', 'FR'), 3: ('FL', 'FR', 'SW'), 4: ('FL', 'FR', 'BL', 'BR'),
                5: ('FL', 'FR', 'FC', 'SL', 'SR'), 6: ('FL', 'FR', 'FC', 'SW', 'SL', 'SR'),
                7: ('FL', 'FR', 'FC', 'SW', 'SL', 'SR'), 8: ('FL', 'FR', 'FC', 'SW', 'SL', 'SR', 'BL', 'BR')}
_IN = {1: 'FC', 2: 'FL FR', 3: 'FL FR LFE', 4: 'FL FR BL BR', 5: 'FL FR FC SL SR', 6: 'FL FR FC LFE SL SR',
       7: 'FL FR FC LFE BC SL SR', 8: 'FL FR FC LFE SL SR BL BR'}
_EMPTY = ('', 'unknown', 'n/a', 'none', 'unknown, unknown', 'unknown unknown')
say, label = lp.say, lp.label


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AeonStats] %s' % msg, level)


def pp(*names):
    """The first Player.Process(name) that has a value."""
    for name in names:
        value = label('Player.Process(%s)' % name).strip()
        if value.lower() not in _EMPTY:
            return value
    return ''


def _num(value):
    """1000.0 -> '1000', 0.0050 -> '0.005'; '' for None."""
    if value is None or value == '':
        return ''
    try:
        return ('%.4f' % float(value)).rstrip('0').rstrip('.')
    except (TypeError, ValueError):
        return str(value)


def _pair(*values):
    """'0.005 | 1000'; '' unless every part is known."""
    parts = [_num(v) for v in values]
    return ' | '.join(parts) if all(parts) else ''


# ============================================================================ Dolby Vision / HDR payloads
_PARSER = [None]                 # None = not looked for yet, False = not on this box


def _parser():
    if _PARSER[0] is None:
        _PARSER[0] = False
        base = xbmcvfs.translatePath('special://home/addons/script.module.sidedata/')
        if os.path.isdir(base) and xbmc.getCondVisibility('System.AddonIsEnabled(script.module.sidedata)'):
            try:
                with open(os.path.join(base, 'addon.xml'), 'r', encoding='utf-8') as f:
                    m = re.search(r'point="xbmc\.python\.module"[^>]*library="([^"]*)"', f.read())
                folder = os.path.join(base, m.group(1) if m else 'lib')
                if folder not in sys.path:
                    sys.path.append(folder)
                from sidedata import parse_sidedata
                _PARSER[0] = parse_sidedata
            except Exception as e:
                _log('script.module.sidedata not usable: %s' % e, xbmc.LOGWARNING)
    return _PARSER[0]


def _payload(data, key):
    try:
        return base64.b64decode(data.get(key) or '')
    except Exception:
        return b''


def basic_sidedata(raw):
    """What can be read without the RPU: the dvcC / dvvC record, MDCV and CLL."""
    out = {}
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        return out
    if not isinstance(data, dict):
        return out
    c = _payload(data, 'dovi.config')
    if len(c) >= 5:
        out['config'] = {'version_major': c[0], 'version_minor': c[1], 'profile': c[2] >> 1,
                         'level': ((c[2] & 1) << 5) | (c[3] >> 3), 'rpu_present': bool(c[3] & 4),
                         'el_present': bool(c[3] & 2), 'bl_present': bool(c[3] & 1), 'compat_id': c[4] >> 4}
    m = _payload(data, 'mdcv')
    if len(m) >= 24:
        top, low = struct.unpack('>II', m[16:24])
        out['mdcv'] = {'max_luminance': top / 10000.0, 'min_luminance': low / 10000.0}
    c = _payload(data, 'cll')
    if len(c) >= 4:
        cll, fall = struct.unpack('>HH', c[:4])
        out['cll'] = {'max_cll': cll, 'max_fall': fall}
    out['flags'] = data.get('flags') or []
    out['structure'] = data.get('structure') or ''
    return out


def sidedata(raw):
    """The payloads as a dict of blocks. The add-on's result wins; what it lacks is filled in here."""
    out = basic_sidedata(raw)
    parse = _parser() if raw else False
    if parse:
        try:
            for key, value in (parse(raw) or {}).items():
                if value:
                    out[key] = value
        except Exception as e:
            if _PARSER[0]:
                _log('side data not parsed: %s' % e, xbmc.LOGWARNING)
            _PARSER[0] = False
    return out


class Latch(object):
    """Blocks that only some frames carry stay on screen until the next film."""

    def __init__(self):
        self.path, self.kept = None, {}

    def hold(self, path, key, value):
        if path != self.path:
            self.path, self.kept = path, {}
        if value:
            self.kept[key] = value
        return self.kept.get(key, '')


LATCH = Latch()


# ============================================================================ the sections
def _yes(value):
    return '' if value is None else ('[COLOR lightgreen]✓[/COLOR]' if value else '[COLOR FFFF6B6B]✗[/COLOR]')


def _flag_label(name):
    v = pp(name).lower()
    return None if not v else v in ('1', 'true', 'yes')


def _dovi(r, side):
    """Every Dolby Vision fact as one dict, whichever source knows it."""
    cfg, rpu = side.get('config') or {}, side.get('rpu') or {}
    head = rpu.get('header') or {}
    layer = (head.get('el_type') or '').upper()
    if layer not in ('FEL', 'MEL'):
        el = pp('video.dovi.el.type').lower()
        layer = 'FEL' if 'full' in el else 'MEL' if 'minimum' in el or 'minimal' in el else (r.dv_layer or '')
    profile = ''
    if cfg.get('profile') is not None:
        profile = '%s.%s' % (cfg['profile'], cfg.get('compat_id', 0))
    if not profile:
        profile = pp('video.dovi.profile')
        compat = pp('video.dovi.bl.signal.compatibility')
        if profile and compat and '.' not in profile:
            profile += '.' + compat
    if not profile:
        m = re.match(r'\s*(\d+(?:\.\d+)?)', r.hdr_detail or '')
        profile = m.group(1) if m else ''
    version = ('%s.%s' % (cfg['version_major'], cfg['version_minor']) if cfg.get('version_major') is not None
               else '.'.join(v for v in (pp('video.dovi.version.major'), pp('video.dovi.version.minor')) if v))
    present = {}
    for part in ('rpu', 'bl', 'el'):
        v = cfg.get(part + '_present') if cfg else _flag_label('video.dovi.%s.present' % part)
        present[part] = None if v is None else bool(v)
    cm = rpu.get('cm_version')
    level = _num(cfg.get('level')) or pp('video.dovi.level')
    return {'profile': profile, 'layer': layer, 'version': version, 'present': present,
            'level': level if level != '0' else '',
            'cm': ('CM v%s' % cm) if cm else pp('video.dovi.meta.version')}


def _blocks(r, side):
    rpu = side.get('rpu') or {}
    l1, l5, l6, src = (rpu.get(k) or {} for k in ('l1', 'l5', 'l6', 'source'))
    mdcv, cll = side.get('mdcv') or {}, side.get('cll') or {}

    def pair(block, keys, *names):
        got = _pair(*[block.get(k) for k in keys]) if block else ''
        return got or _pair(*[pp(n) for n in names])
    d = 'video.dovi.'
    b = {'mdl': pair(mdcv, ('min_luminance', 'max_luminance'), 'video.hdr.min.lum', 'video.hdr.max.lum'),
         'cll': pair(cll, ('max_cll', 'max_fall'), 'video.hdr.max.cll', 'video.hdr.max.fall'),
         'l6mdl': pair(l6, ('min_lum_nits', 'max_lum_nits'), d + 'l6.min.lum', d + 'l6.max.lum'),
         'l6cll': pair(l6, ('max_cll', 'max_fall'), d + 'l6.max.cll', d + 'l6.max.fall'),
         'src': pair(src, ('min_nits', 'max_nits'), d + 'source.min.nits', d + 'source.max.nits'),
         'l1': pair(l1, ('min_nits', 'max_nits', 'avg_nits'), d + 'l1.min.nits', d + 'l1.max.nits', d + 'l1.avg.nits'),
         'l1pq': pair(l1, ('min_pq', 'max_pq', 'avg_pq'), d + 'l1.min.pq', d + 'l1.max.pq', d + 'l1.avg.pq'),
         'l5': pair(l5, ('left', 'right', 'top', 'bottom'), d + 'l5.left.offset', d + 'l5.right.offset',
                    d + 'l5.top.offset', d + 'l5.bottom.offset')}
    for key in ('mdl', 'cll', 'l6mdl', 'l6cll', 'src'):              # not in every frame
        b[key] = LATCH.hold(r.path, key, b[key])
    return b


def _source_text(r, dv):
    if r.hdr == 'dolbyvision':
        return ' '.join(p for p in ('Dolby Vision', dv['profile'], dv['layer']) if p)
    return pp('video.source.hdr.type') or r.hdr_name or {'hdr10': 'HDR10', 'hdr10plus': 'HDR10+', 'hlg': 'HLG'}.get(r.hdr, 'SDR')


def _out_kind(eotf):
    e = eotf.lower()
    return ('dv' if 'dolby' in e or e.startswith('dv') else 'hlg' if 'hlg' in e
            else 'hdr' if 'hdr' in e or '2084' in e else 'sdr' if e else '')


def video_rows(r, side, dv, blocks):
    w, h = pp('video.width.raw') or r.width, pp('video.height.raw') or r.height
    scan = pp('videoscantype')[:1].lower()
    size = '%sx%s%s' % (w, h, scan if scan in ('p', 'i') else '') if w and h else ''
    area = blocks['l5'].split(' | ') if blocks['l5'] else []
    if len(area) == 4 and any(a != '0' for a in area):
        bars = (say('Top %s | Bottom %s', 'أعلى %s | أسفل %s') % (area[2], area[3]) if area[2] != '0' or area[3] != '0'
                else say('Left %s | Right %s', 'يسار %s | يمين %s') % (area[0], area[1]))
    else:
        t, b = pp('video.active.area.top.lines'), pp('video.active.area.bottom.lines')
        bars = say('Top %s | Bottom %s', 'أعلى %s | أسفل %s') % (t, b) if t and b else ''
    deint = pp('deintmethod')
    # an SDR film: amlogic.pixformat is the signal sent to the TV, it does not tell the film's own depth
    bits = r.bits if r.hdr or pp('video.bit.depth', 'video.bitdepth', 'pixformat') else 0
    return [(say('Display mode', 'وضع العرض'), pp('amlogic.displaymode') or r.screen),
            (say('Video mode', 'وضع الفيديو'), ' '.join(p for p in (size, '%s fps' % r.fps if r.fps else '') if p)),
            (say('Pixel format', 'صيغة البكسل'), pp('amlogic.pixformat') or r.pixfmt),
            (say('Bit depth', 'عمق البت'), '%d-bit' % bits if bits else ''),
            (say('Aspect ratio', 'نسبة العرض'), '%s:1' % r.dar if r.dar else ''),
            (say('Black bars', 'الأشرطة السوداء'), bars),
            (say('Decoder', 'فك الترميز'), '%s (%s)' % (r.vdecoder.upper(), 'HW' if r.hw else 'SW') if r.vdecoder else ''),
            (say('Codec', 'الترميز'), r.vcodec),
            (say('Deinterlacing', 'إزالة التشابك'), deint.title())]


def process_rows(r, side, dv):
    out = pp('amlogic.eoft_gamut')
    parts = [p for p in out.split() if p.lower() != 'unknown']
    # "HDR10-GAMMA_ST2084 BT.2020nc": the first word is the signal, the last the colour space
    eotf = parts[0] if parts and not re.match(r'(?i)(bt|rec|itu|dci)', parts[0]) else ''
    gamut = parts[-1] if parts and parts[-1] != eotf else ''
    source = _source_text(r, dv)
    kind = 'dv' if r.hdr == 'dolbyvision' else 'hlg' if r.hdr == 'hlg' else 'hdr' if r.hdr else 'sdr'
    names = {'dv': 'Dolby Vision', 'hdr': 'HDR10', 'hlg': 'HLG', 'sdr': 'SDR'}
    to = _out_kind(eotf)
    convert = '%s → %s' % (names[kind], names[to]) if to and to != kind else ''
    if not convert and kind == 'dv' and 'converted' in (side.get('flags') or []):
        convert = say('Profile %s → 8.1', 'الملف %s → 8.1') % (dv['profile'] or '7')
    rate = '%.1f Mb/s' % r.vrate if r.vrate else ''
    average = lp.number(label('VideoPlayer.VideoBitrate').replace(',', ''))
    if rate and average:
        rate += '  [COLOR FF13BFBF](Ø %.1f)[/COLOR]' % (average / 1000.0)
    done, total = label('Player.Time'), label('Player.Duration')
    live = bool(xbmc.getCondVisibility('PVR.IsPlayingTV')) or not total
    clock = say('Live', 'بث مباشر') if live else '%s / %s  (%s%%)' % (done, total, label('Player.Progress') or '0')
    return [(say('Media source', 'نوع الصورة'), source),
            (say('Output', 'الخرج'), eotf.replace('_', ' ')),
            (say('Conversion', 'التحويل'), convert),
            (say('Color space', 'فضاء الألوان'), gamut or pp('video.hdr.colour.primaries')),
            (say('Bitrate', 'معدل البت'), rate),
            (say('Playing from', 'مصدر التشغيل'), lp.where_from(r.path)),
            (say('Playback time', 'وقت التشغيل'), clock),
            (say('Ends at', 'ينتهي عند'), '' if live else label('Player.FinishTime'))]


def _percent_row(name, *labels):
    text = next((t for t in (label(n) for n in labels) if t), '')
    if not text:
        return name, '', None
    value = max(0.0, min(100.0, lp.number(text)))
    return name, '%d%%' % round(value), int(round(value / 100.0 * BAR_STEPS))


def system_rows(r):
    cpu = label('System.CpuUsage').replace(',', '.')
    cores = [float(v) for v in re.findall(r'#\d+:\s*([\d.]+)%', cpu)]
    load = sum(cores) / len(cores) if cores else lp.number(cpu)
    temp = lp.number(label('System.CPUTemperature'), -1)
    clean = lambda n: re.sub(r'\s*(MB|GB)', r' \1', label(n)).strip()
    used, total = clean('System.Memory(used)'), clean('System.Memory(total)')
    return [(say('Memory', 'الذاكرة'), '%s  (%s | %s)' % (label('System.Memory(used.percent)'), used, total) if used else ''),
            (say('Processor', 'المعالج'), ' | '.join(p for p in ('%d °C' % round(temp) if temp > 0 else '',
                                                               '%d%%' % round(load) if cpu else '') if p)),
            (say('Render rate', 'رسم الواجهة'), '%.2f fps' % r.render_fps if r.render_fps else ''),
            _percent_row(say('Player cache', 'المخزن المؤقت'), 'Player.CacheLevel'),
            _percent_row(say('Video queue', 'طابور الفيديو'), 'Player.Process(video.queue.level)', 'Player.Process(videoqueuelevel)'),
            _percent_row(say('Video data', 'بيانات الفيديو'), 'Player.Process(video.queue.data.level)', 'Player.Process(videoqueuedatalevel)'),
            _percent_row(say('Audio queue', 'طابور الصوت'), 'Player.Process(audio.queue.level)', 'Player.Process(audioqueuelevel)'),
            _percent_row(say('Audio data', 'بيانات الصوت'), 'Player.Process(audio.queue.data.level)', 'Player.Process(audioqueuedatalevel)'),
            (say('Buffered ahead', 'المحمَّل مسبقًا'), r.ahead)]


def audio_rows(r):
    codec = r.alabel + (' (DTS:X)' if r.dtsx and 'X' not in r.alabel else '')
    kbps = r.arate * 1024
    sink = pp('audiochannelssink') or pp('audiochannels')
    sub = say('None', 'لا توجد')
    if xbmc.getCondVisibility('VideoPlayer.HasSubtitles'):
        sub = say('Off', 'متوقفة')
        if xbmc.getCondVisibility('VideoPlayer.SubtitlesEnabled'):
            cur = r.tracks.get('currentsubtitle') or {}
            sub = (lp.language(cur.get('language') or label('VideoPlayer.SubtitlesLanguage'))
                   or cur.get('name') or say('On', 'مفعّلة'))
    cur = r.tracks.get('currentaudiostream') or {}
    lang = lp.language(cur.get('language') or label('VideoPlayer.AudioLanguage')) or ''
    return [(say('Codec', 'الترميز'), ' '.join(p for p in (codec, r.layout) if p)),
            (say('Objects', 'الكائنات الصوتية'), pp('audio.object.description')),
            (say('Bit depth', 'عمق البت'), ' / '.join(p for p in ('%s-bit' % r.abits if r.abits else '', r.khz) if p)),
            (say('Bitrate', 'معدل البت'), '%d kb/s' % round(kbps) if kbps else ''),
            (say('Input', 'الدخل'), _IN.get(r.channels, '%d ch' % r.channels if r.channels else '')),
            (say('Output', 'الخرج'), say('Passthrough', 'تمرير مباشر') if r.passthrough or
             xbmc.getCondVisibility('Player.Passthrough') else sink.replace(',', ' ').replace('  ', ' ')),
            (say('Audio language', 'لغة الصوت'), lang),
            (say('Subtitles', 'الترجمة'), sub),
            (say('Dialog norm.', 'معايرة الحوار'), pp('audio.dialnorm'))]


def dv_rows(r, dv, blocks):
    if r.hdr != 'dolbyvision' and not dv['profile']:
        return []
    p = dv['present']
    layers = '   '.join('%s %s' % (n, _yes(p[k])) for n, k in (('RPU', 'rpu'), ('BL', 'bl'), ('EL', 'el')) if p[k] is not None)
    colour = {'FEL': 'lightgreen', 'MEL': 'orange'}.get(dv['layer'])
    return [(say('Profile', 'الملف'), dv['profile'] + ('  [COLOR %s]%s[/COLOR]' % (colour, dv['layer']) if colour else '')),
            (say('Level', 'المستوى'), dv['level']),
            (say('Version', 'الإصدار'), dv['version']),
            (say('Metadata', 'البيانات الوصفية'), dv['cm']),
            (say('Layers', 'الطبقات'), layers)]


def meta_rows(r, blocks):
    nits, bit = ' cd/m²', '  12-bit'
    rows = [('HDR10 MDL', blocks['mdl'], nits), ('HDR10 CLL | FALL', blocks['cll'], nits),
            ('L6 MDL', blocks['l6mdl'], nits), ('L6 CLL | FALL', blocks['l6cll'], nits),
            (say('Source min | max', 'المصدر أدنى | أقصى'), blocks['src'], nits),
            (say('L1 min | max | Ø', 'L1 أدنى | أقصى | Ø'), blocks['l1'], nits),
            ('L1 PQ', blocks['l1pq'], bit),
            (say('L5 active area', 'L5 منطقة الصورة'), blocks['l5'], '')]
    if not blocks['l1']:
        rows = [x for x in rows if x[0] != 'L1 PQ']
    return [(a, b + unit if b else '') for a, b, unit in rows]


# ============================================================================ HDR Live (5.2.76)
class HdrLive(object):
    """The scrolling graph of Aeon MQ 9 Mod 1.9.0 ("HDR Live" by DMD61): the scene brightness the film's
    Dolby Vision metadata states (RPU L1), read from the file, not measured from the picture. Four
    readings a second; each column is the peak (blue) and the mean (violet) of its second, on the PQ
    (SMPTE ST 2084) scale. The mod reads video.dovi.l1.*; CoreELEC 22 has it in the side data."""
    COLUMNS, READS, LEVELS = 60, 4, 100
    PICTURES = 'special://home/addons/plugin.program.abukarimtools/resources/aeon_stats/hdrlive/'

    def __init__(self):
        self.path, self.seen = None, False
        self.reset()

    def reset(self):
        self.columns = {'m': [0] * self.COLUMNS, 'a': [0] * self.COLUMNS}
        self.readings = []
        self.ticks = 0

    @classmethod
    def level(cls, nits):
        if nits <= 0:
            return 0
        y = (min(nits, 10000.0) / 10000.0) ** 0.1593017578125
        pq = ((0.8359375 + 18.8515625 * y) / (1 + 18.6875 * y)) ** 78.84375
        return max(1, min(cls.LEVELS, int(round(pq * cls.LEVELS))))

    @staticmethod
    def read():
        """(max, avg) nits of the frame on screen, or None."""
        top, mean = pp('video.dovi.l1.max.nits'), pp('video.dovi.l1.avg.nits')
        if not top:
            raw = pp('video.sidedata')
            l1 = ((sidedata(raw).get('rpu') or {}).get('l1') or {}) if raw else {}
            top, mean = l1.get('max_nits'), l1.get('avg_nits')
        if top in (None, ''):
            return None
        return lp.number(str(top)), lp.number(str(mean or 0))

    def tick(self):
        """Every quarter second. Properties to write (empty when nothing changed)."""
        path = label('Player.Filenameandpath')
        out = {}
        if path != self.path:                                  # another film: an empty graph
            self.path, self.seen = path, False
            self.reset()
            out = self.drawn()
            out.update({'live': '', 'live.max': '', 'live.avg': ''})
        paused = bool(xbmc.getCondVisibility('Player.Paused'))
        if paused and self.seen:                               # a still picture adds nothing more
            return out
        got = self.read()
        if paused and got:                                     # opened while paused: this frame, at once
            self.ticks = self.READS
        if got:
            self.readings.append(got)
            if not self.seen:
                self.seen = True
                out['live'] = '1'
        self.ticks += 1
        if self.ticks >= self.READS:
            self.ticks = 0
            if self.readings:
                peak = max(r[0] for r in self.readings)
                mean = sum(r[1] for r in self.readings) / len(self.readings)
                self.readings = []
                self.columns['m'] = self.columns['m'][1:] + [self.level(peak)]
                self.columns['a'] = self.columns['a'][1:] + [self.level(mean)]
                out.update(self.drawn())
                out['live.max'] = say('Max: %s cd/m²', 'الأقصى: %s cd/m²') % self.short(peak)
                out['live.avg'] = say('Avg: %s cd/m²', 'المتوسط: %s cd/m²') % self.short(mean)
        return out

    @staticmethod
    def short(nits):
        return '%d' % round(nits) if nits >= 10 else _num(round(nits, 2))

    def drawn(self):
        return {'g.%s.%d' % (k, n): '%s%s_%03d.png' % (self.PICTURES, k, v) if v else ''
                for k in ('m', 'a') for n, v in enumerate(self.columns[k])}


# ============================================================================ one update
def _badges(r, dv):
    """Names of the pictures (AB AF3 Extra Flags, aeonmq/)."""
    here = xbmcvfs.translatePath('special://home/addons/resource.images.af3.frbadges/resources/aeonmq/')

    def known(folder, name):
        return '%s/%s' % (folder, name) if name and os.path.isfile(os.path.join(here, folder, name + '.png')) else ''
    try:
        w = int(r.width or 0)
    except ValueError:
        w = 0
    res = ('8k' if w >= 7000 else '2160' if w >= 3000 else '1080' if w >= 1800 else '720' if w >= 1200
           else '576' if r.height == '576' else '480' if w else '')
    hdr = {'dolbyvision': 'dolbyvision', 'hdr10plus': 'hdr10plus', 'hdr10': 'hdr10', 'hlg': 'hlg'}.get(r.hdr, 'hdr' if r.hdr else 'sdr')
    acodec = r.acodec
    if r.atmos and acodec in ('truehd', 'eac3'):
        acodec = {'truehd': 'truehd_atmos', 'eac3': 'eac3_ddp_atmos'}[acodec]
    return {'img.hdr': known('other', hdr), 'img.audio': known('audio', acodec), 'img.res': known('resolution', res),
            'img.codec': known('source', label('VideoPlayer.VideoCodec').lower()),
            'img.channels': known('channels', str(r.channels) if r.channels else '')}


def collect(now):
    """Every property of the window."""
    r = lp.Reading(now)
    side = sidedata(pp('video.sidedata'))
    dv = _dovi(r, side)
    blocks = _blocks(r, side)
    out = {}
    top = (blocks['src'] or blocks['mdl']).split(' | ')[-1]           # the mastering display's peak
    out['live.mdl'] = 'MDL: %s' % top if top else ''
    show = label('VideoPlayer.TVShowTitle')
    out['title'] = show or label('VideoPlayer.Title') or label('Player.Title') or r.filename
    season, episode = label('VideoPlayer.Season'), label('VideoPlayer.Episode')
    out['sub'] = (lp.joined('S%s E%s' % (season, episode) if season and episode else '', label('VideoPlayer.Title'))
                  if show else label('VideoPlayer.Year'))
    out['file'] = r.filename if not r.path.startswith('plugin://') and '?' not in r.filename else ''
    out.update(_badges(r, dv))
    sections = {'video': video_rows(r, side, dv, blocks), 'proc': process_rows(r, side, dv), 'sys': system_rows(r),
                'audio': audio_rows(r), 'dv': dv_rows(r, dv, blocks), 'meta': meta_rows(r, blocks)}
    for name, rows in sections.items():
        rows = [row for row in rows if row[1]][:ROWS[name]]
        out[name] = '1' if rows else ''
        for n in range(1, ROWS[name] + 1):
            row = rows[n - 1] if n <= len(rows) else ('', '')
            key = '%s.%d.' % (name, n)
            out[key + 'l'], out[key + 'v'] = row[0], row[1]
            if name == 'sys':
                out[key + 'b'] = '' if len(row) < 3 or row[2] is None else '%02d' % row[2]
    on = set(_BY_CHANNELS.get(r.channels, _BY_CHANNELS[8] if r.channels > 8 else ()))
    if r.immersive:
        on.update(('TML', 'TMR'))
    for s in SPEAKERS:
        out['sp.' + s] = '1' if s in on else ''
    return out


def write(values):
    for key, value in values.items():
        value = '' if value is None else str(value)
        if HOME.getProperty(PREFIX + key) != value:
            HOME.setProperty(PREFIX + key, value)


HEADS = (('h.video', 'VIDEO', 'الفيديو'), ('h.proc', 'PROCESSING', 'المعالجة'), ('h.sys', 'SYSTEM', 'النظام'),
         ('h.audio', 'AUDIO', 'الصوت'), ('h.dv', 'DOLBY VISION', 'DOLBY VISION'), ('h.meta', 'METADATA', 'البيانات الوصفية'),
         ('h.live', 'HDR LIVE', 'HDR LIVE'), ('live.note', 'Dolby Vision L1 · last 60 s', 'Dolby Vision L1 · آخر 60 ثانية'),
         ('h.close', 'Close', 'إغلاق'))


class AeonWindow(xbmcgui.WindowXMLDialog):
    done = False

    def onInit(self):
        if getattr(self, 'started', False):
            return
        self.started = True
        try:
            self.setFocusId(101)
        except Exception:
            pass
        th = threading.Thread(target=self._update, name='abk-aeon-stats')
        th.daemon = True
        th.start()

    def _update(self):
        monitor = xbmc.Monitor()
        warned = False
        live, ticks = HdrLive(), 0
        while not self.done and not monitor.abortRequested():
            if monitor.waitForAbort(1.0 / HdrLive.READS):
                return
            if self.done:
                return
            if HOME.getProperty(PREFIX + 'close') or not xbmc.getCondVisibility('Player.HasVideo'):
                self.close()
                return
            ticks += 1
            try:
                write(live.tick())
                if ticks % HdrLive.READS == 0:                # the rows once a second, as before
                    write(collect(time.time()))
            except Exception as e:
                if not warned:
                    warned = True
                    _log('update: %s' % e, xbmc.LOGWARNING)

    def onClick(self, control):
        if control == 101:
            self.close()

    def onAction(self, action):
        if action.getId() in lp.CLOSE_ACTIONS:
            self.close()

    def close(self):
        self.done = True
        xbmcgui.WindowXMLDialog.close(self)


def open_window():
    if not xbmc.getCondVisibility('Player.HasVideo'):
        return
    if HOME.getProperty(PREFIX + 'open') and xbmc.getCondVisibility('Window.IsVisible(%s)' % WINDOW):
        HOME.setProperty(PREFIX + 'close', '1')            # the button again: close it
        return
    HOME.clearProperty(PREFIX + 'close')
    HOME.setProperty(PREFIX + 'open', '1')
    HOME.clearProperty(PREFIX + 'live')                    # no old graph for the first moment
    try:
        write({k: say(en, ar) for k, en, ar in HEADS})
        try:
            write(collect(time.time()))
        except Exception as e:
            _log('first reading: %s' % e, xbmc.LOGWARNING)
        win = AeonWindow(WINDOW, lp._skin_path(), 'Default', '1080i')
        win.doModal()
        del win
    finally:
        HOME.clearProperty(PREFIX + 'open')
        HOME.clearProperty(PREFIX + 'close')


if __name__ == '__main__':
    xbmc.executebuiltin('Dialog.Close(videoosd,true)')
    from resources.lib import af3_statsstyle
    if not af3_statsstyle.open_addon():                         # "Statistics Window": Spatial Vision / Hades PPI
        open_window()
