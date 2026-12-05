"""رمز QR كصورة PNG محليًا (بلا إنترنت وبلا PIL): qrcodegen من Project Nayuki (MIT) + كاتب PNG بـ zlib."""
import os
import struct
import zlib

from .qrcodegen import QrCode


def _chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def make_png(text, path, scale=12, border=4):
    """يكتب رمز QR لـ text في path (أبيض وأسود، 8 بت رمادي). يعيد path أو '' عند الفشل."""
    try:
        qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    except Exception:
        return ""
    n = qr.get_size()
    size = (n + border * 2) * scale
    rows = []
    for y in range(size):
        my = y // scale - border
        line = bytearray(b"\x00")  # فلتر PNG: none
        for x in range(size):
            mx = x // scale - border
            dark = 0 <= mx < n and 0 <= my < n and qr.get_module(mx, my)
            line.append(0 if dark else 255)
        rows.append(bytes(line))
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    png += _chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(png)
    os.replace(tmp, path)
    return path
