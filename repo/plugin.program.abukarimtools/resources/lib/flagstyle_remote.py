# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""flagstyle_remote.py - ABUKARIM TOOLS (5.2.55)

The "Badges-Nuvio" flags style: Vincent Grimond's stream badges
(github.com/VincentGrimond/Badges-Nuvio). That repository names no licence, so
none of its pictures are shipped or re-hosted: when the user picks the style
they are downloaded from the author's own repository, the way the badge file he
publishes for Nuvio loads them.

  addon_data/plugin.program.abukarimtools/badges_vincent/   the downloads
  resource.images.af3.frbadges/resources/vincent/           the built style

The built style is a copy of metal/ with every badge the set has drawn over
it, scaled down to the sizes the skin uses (the originals are up to 4380 px
wide). It lives in the badge add-on's folder so every resource:// path that
takes a style name works unchanged; an update of that add-on removes it, and
restore() rebuilds it from the downloads without the network."""
import os
import shutil
import threading

import xbmc
import xbmcvfs

STYLE = 'vincent'
BASE = 'metal'          # 5.2.56: frameless metallic lettering, made to sit beside these logos (was tinted)
MARK = 'base-metal-1'    # written into the built style; another name here = build it again
# pinned: what is shown never changes behind the user's back
COMMIT = 'e5f26072696d10e736aaa5a443bc4e7f9392d32c'
URL = 'https://raw.githubusercontent.com/VincentGrimond/Badges-Nuvio/%s/Images/%s'
_RES = os.path.join(xbmcvfs.translatePath('special://home/addons/'),
                    'resource.images.af3.frbadges', 'resources')
_CACHE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                      'plugin.program.abukarimtools', 'badges_vincent')
_MAX_BYTES = 8 * 1024 * 1024
_LOCK = threading.Lock()
# picture -> (player / stream badge, OSD + footer files)
FILES = {
    '4k_ultra_hd.png': ('4K', 'resolution/2160 resolution/4k other/4k source/4k'),
    '1080p_full_hd.png': ('1080P', 'resolution/1080 other/1080'),
    '720p_hd.png': ('720P', 'resolution/720'),
    '480p_sd.png': ('SD', 'resolution/480 other/sdtv'),
    '10Bit_transparent_4x.png': ('10-BIT', ''),
    '8Bit_transparent_4x.png': ('8-BIT', ''),
    '3D_Lunettes.png': ('3D', 'other/3d source/3dbd source/bluray3d'),
    'dolby_vision.png': ('DV', 'other/dolbyvision'),
    'hdr10_plus.png': ('HDR10+', 'other/hdr10plus'),
    'hdr10.png': ('HDR10', 'other/hdr10'),
    'hdr.png': ('HDR', 'other/hdr'),
    'SDR_transparent_4x.png': ('SDR', 'other/sdr'),
    'HEVC_transparent_4x.png': ('HEVC', 'source/hevc source/h265 source/hev1 source/hvc1 source/x265'),
    'AVC_transparent_4x.png': ('AVC', 'source/avc source/avc1 source/h264 source/x264 source/x264-2'),
    'dolby_atmos.png': ('ATMOS', 'audio/atmos audio/truehd_atmos audio/eac3_ddp_atmos'),
    'truehd.png': ('TRUEHD', 'audio/truehd audio/dolbytruehd'),
    'dolby_digital_plus.png': ('DD+', 'audio/eac3'),
    'dolby_digital.png': ('DD', 'audio/ac3 audio/dolbydigital'),
    'dts_x.png': ('DTS-X', 'audio/dtsx audio/dts_x audio/dtshd_ma_x'),
    'dts_hd_master_audio.png': ('DTS-HDMA', 'audio/dtshd_ma audio/dtshdma audio/dtsma'),
    'dts_hd.png': ('DTS-HD', 'audio/dtshd_hra'),
    'dts.png': ('DTS', 'audio/dts audio/dca'),
    'Audio_7.1.png': ('7.1', 'channels/8'),
    'Audio_5.1.png': ('5.1', 'channels/6'),
    'Audio_2.0.png': ('2.0', 'channels/2'),
    'remux.png': ('REMUX', ''),
    'blu_ray_disc.png': ('BLURAY', 'other/bluray other/bluray_flat source/bluray source/bluray_flat'),
    'WEBDL_transparent_4x.png': ('WEB', 'other/web-dl source/webtv'),
    'HDTV_transparent_4x.png': ('HDTV', 'other/hdtv source/hdtv source/hdtv_old'),
    'DVD_RIP_transparent_4x.png': ('DVDRIP', 'other/dvd source/dvd'),
    'imax.png': ('IMAX', ''),
    'LANG Multi.png': ('MULTI', ''),
}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools FlagStyle] %s' % msg, level)


def style_dir():
    return os.path.join(_RES, STYLE)


def ready():
    return os.path.isfile(os.path.join(style_dir(), MARK))


def _cached(name):
    return os.path.join(_CACHE, name.replace(' ', '_'))


def _is_png(path):
    try:
        with open(path, 'rb') as f:
            return f.read(8) == b'\x89PNG\r\n\x1a\n'
    except OSError:
        return False


def download(progress=None):
    """Fetch what is not here yet. progress(done, total) -> False stops."""
    import urllib.request
    from urllib.parse import quote
    os.makedirs(_CACHE, exist_ok=True)
    for n, name in enumerate(FILES):
        if progress and progress(n, len(FILES)) is False:
            return False
        dst = _cached(name)
        if _is_png(dst):
            continue
        req = urllib.request.Request(URL % (COMMIT, quote(name)), headers={'User-Agent': 'Kodi'})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES or data[:8] != b'\x89PNG\r\n\x1a\n':
            raise ValueError('%s: not a badge picture' % name)
        with open(dst + '.tmp', 'wb') as f:
            f.write(data)
        os.replace(dst + '.tmp', dst)
    return True


def build():
    """tinted/ + the downloaded badges -> vincent/ (swapped in when complete)."""
    from PIL import Image
    base, tmp = os.path.join(_RES, BASE), style_dir() + '.tmp'
    if not os.path.isdir(base):
        raise ValueError('%s is missing from the badge add-on' % BASE)
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(base, tmp)
    try:
        for name, (player, osd) in FILES.items():
            im = Image.open(_cached(name)).convert('RGBA')
            box = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
            if box:
                im = im.crop(box)
            k = min(172.0 / im.width, 64.0 / im.height)
            small = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            slot = Image.new('RGBA', (176, 68), (0, 0, 0, 0))
            slot.paste(small, ((176 - small.width) // 2, (68 - small.height) // 2))
            slot.save(os.path.join(tmp, 'lucent_player', player + '.png'))
            if osd:
                k = min(430.0 / im.width, 110.0 / im.height)
                big = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                for rel in osd.split():
                    big.save(os.path.join(tmp, *rel.split('/')) + '.png')
        with open(os.path.join(tmp, MARK), 'w'):
            pass
        shutil.rmtree(style_dir(), ignore_errors=True)
        os.replace(tmp, style_dir())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    _log('Badges-Nuvio style built (%d pictures)' % len(FILES))


def install(progress=None):
    """Download + build. Returns 'ok', 'cancel' or 'error'; never raises."""
    with _LOCK:
        if ready():
            return 'ok'
        try:
            if not download(progress):
                return 'cancel'
            build()
            return 'ok' if ready() else 'error'
        except Exception as e:
            _log('Badges-Nuvio: %s' % e, xbmc.LOGWARNING)
            return 'error'


def restore():
    """Rebuild from the downloads only (after a badge add-on update)."""
    if ready():
        return True
    if not all(_is_png(_cached(n)) for n in FILES):
        return False
    return install() == 'ok'
