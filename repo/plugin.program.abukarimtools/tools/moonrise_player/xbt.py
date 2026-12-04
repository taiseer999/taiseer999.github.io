# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools.
"""Read Kodi's Textures.xbt (XBTF v2): frames A8R8G8B8, LZO1X when packed < unpacked."""
import ctypes
import os
import struct

from PIL import Image

_LZ = None


def _unlzo(data, n):
    global _LZ
    if _LZ is None:
        _LZ = ctypes.CDLL('liblzo2.so.2')
        _LZ.__lzo_init_v2(1, -1, -1, -1, -1, -1, -1, -1, -1, -1)
    out = ctypes.create_string_buffer(n)
    ol = ctypes.c_ulong(n)
    if _LZ.lzo1x_decompress_safe(data, len(data), out, ctypes.byref(ol), None) != 0:
        raise RuntimeError('lzo')
    return out.raw[:ol.value]


def read(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'XBTF'
    cnt = struct.unpack_from('<I', d, 5)[0]
    p, files = 9, {}
    for _ in range(cnt):
        name = d[p:p + 256].split(b'\0')[0].decode()
        p += 256
        _loop, nf = struct.unpack_from('<II', d, p)
        p += 8
        frames = []
        for _ in range(nf):
            w, h, fmt = struct.unpack_from('<III', d, p)
            packed, unpacked = struct.unpack_from('<QQ', d, p + 12)
            off, = struct.unpack_from('<Q', d, p + 32)
            p += 40
            frames.append((w, h, fmt, packed, unpacked, off))
        files[name] = frames
    return d, files


def extract(d, frames, out):
    w, h, fmt, packed, unpacked, off = frames[0]
    raw = d[off:off + packed]
    if packed != unpacked:
        raw = _unlzo(raw, unpacked)
    if fmt & 0xFFFF != 16:
        raise RuntimeError('texture format %x not supported: %s' % (fmt, out))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.frombytes('RGBA', (w, h), raw[:w * h * 4], 'raw', 'BGRA').save(out, optimize=True)
