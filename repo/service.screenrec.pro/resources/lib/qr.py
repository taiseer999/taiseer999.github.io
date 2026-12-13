# -*- coding: utf-8 -*-
"""Tiny QR code generator (byte mode, versions 1-6, error correction L/M) and PNG writer.

Pure Python on purpose: CoreELEC's Kodi has no imaging or qrcode library.
"""
import struct
import zlib

# version -> {level: (ec codewords per block, [(blocks, data codewords per block), ...])}
_TABLE = {
    1: {'L': (7, [(1, 19)]), 'M': (10, [(1, 16)])},
    2: {'L': (10, [(1, 34)]), 'M': (16, [(1, 28)])},
    3: {'L': (15, [(1, 55)]), 'M': (26, [(1, 44)])},
    4: {'L': (20, [(1, 80)]), 'M': (18, [(2, 32)])},
    5: {'L': (26, [(1, 108)]), 'M': (24, [(2, 43)])},
    6: {'L': (18, [(2, 68)]), 'M': (16, [(4, 27)])},
}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34]}
_FORMAT_BITS = {'L': 1, 'M': 0}

# GF(256), polynomial 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(degree):
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, _EXP[i])
        poly = nxt
    return poly            # highest degree first, leading coefficient 1


def _rs_remainder(data, degree):
    gen = _rs_generator(degree)
    rem = list(data) + [0] * degree
    for i in range(len(data)):
        coef = rem[i]
        if coef:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data):]


def _capacity(version, level):
    ec, blocks = _TABLE[version][level]
    return sum(n * d for n, d in blocks)


def _choose(data_len):
    for level in ('M', 'L'):
        for version in sorted(_TABLE):
            if data_len + 2 <= _capacity(version, level):     # mode+count = 12 bits (~2 bytes)
                return version, level
    raise ValueError('text too long for the built-in QR encoder')


def _codewords(data, version, level):
    cap = _capacity(version, level)
    bits = []

    def put(value, n):
        for i in range(n - 1, -1, -1):
            bits.append((value >> i) & 1)
    put(0b0100, 4)
    put(len(data), 8)
    for byte in data:
        put(byte, 8)
    put(0, min(4, cap * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    words = [int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    while len(words) < cap:
        words.append(pad[(len(words) - len(bits) // 8) % 2])
    ec_len, blocks = _TABLE[version][level]
    data_blocks, ec_blocks, pos = [], [], 0
    for count, size in blocks:
        for _ in range(count):
            blk = words[pos:pos + size]
            pos += size
            data_blocks.append(blk)
            ec_blocks.append(_rs_remainder(blk, ec_len))
    out = []
    for i in range(max(len(b) for b in data_blocks)):
        for blk in data_blocks:
            if i < len(blk):
                out.append(blk[i])
    for i in range(ec_len):
        for blk in ec_blocks:
            out.append(blk[i])
    return out


_MASKS = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
]


class _Grid:
    def __init__(self, version):
        self.size = version * 4 + 17
        self.m = [[False] * self.size for _ in range(self.size)]
        self.fn = [[False] * self.size for _ in range(self.size)]
        self.version = version

    def setf(self, x, y, dark):
        self.m[y][x] = dark
        self.fn[y][x] = True

    def draw_function_patterns(self):
        n = self.size
        for i in range(n):                                    # timing patterns
            self.setf(6, i, i % 2 == 0)
            self.setf(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):       # finders + separators
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < n and 0 <= y < n:
                        dist = max(abs(dx), abs(dy))
                        self.setf(x, y, dist not in (2, 4))
        pos = _ALIGN[self.version]
        for i, ax in enumerate(pos):
            for j, ay in enumerate(pos):
                if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or \
                        (i == len(pos) - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
        self.draw_format(0, 'M', reserve=True)

    def draw_format(self, mask, level, reserve=False):
        data = _FORMAT_BITS[level] << 3 | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = ((data << 10) | rem) ^ 0x5412
        n = self.size

        def b(i):
            return False if reserve else ((bits >> i) & 1) == 1
        for i in range(0, 6):
            self.setf(8, i, b(i))
        self.setf(8, 7, b(6))
        self.setf(8, 8, b(7))
        self.setf(7, 8, b(8))
        for i in range(9, 15):
            self.setf(14 - i, 8, b(i))
        for i in range(0, 8):
            self.setf(n - 1 - i, 8, b(i))
        for i in range(8, 15):
            self.setf(8, n - 15 + i, b(i))
        self.setf(8, n - 8, True)                             # dark module

    def place(self, words):
        n, i = self.size, 0
        total = len(words) * 8
        for right in range(n - 1, 0, -2):
            if right <= 6:
                right -= 1
            for vert in range(n):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = (n - 1 - vert) if upward else vert
                    if not self.fn[y][x] and i < total:
                        self.m[y][x] = ((words[i >> 3] >> (7 - (i & 7))) & 1) == 1
                        i += 1

    def apply_mask(self, k):
        f = _MASKS[k]
        for y in range(self.size):
            for x in range(self.size):
                if not self.fn[y][x] and f(x, y):
                    self.m[y][x] = not self.m[y][x]

    def penalty(self):
        n, m, score = self.size, self.m, 0
        lines = [row[:] for row in m] + [[m[y][x] for y in range(n)] for x in range(n)]
        for line in lines:                                    # rule 1 (runs) and rule 3 (finder-like)
            run = 1
            for i in range(1, n):
                if line[i] == line[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run = 1
            if run >= 5:
                score += 3 + run - 5
            s = ''.join('1' if v else '0' for v in line)
            score += 40 * (s.count('10111010000') + s.count('00001011101'))
        for y in range(n - 1):                                # rule 2 (2x2 blocks)
            for x in range(n - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    score += 3
        dark = sum(v for row in m for v in row)               # rule 4 (balance)
        score += 10 * (abs(dark * 20 - n * n * 10) // (n * n))
        return score


def make_matrix(text):
    """-> list of rows of booleans (True = dark), without quiet zone."""
    data = text.encode('utf-8')
    version, level = _choose(len(data))
    words = _codewords(data, version, level)
    best = None
    for k in range(8):
        g = _Grid(version)
        g.draw_function_patterns()
        g.place(words)
        g.apply_mask(k)
        g.draw_format(k, level)
        p = g.penalty()
        if best is None or p < best[0]:
            best = (p, g)
    return best[1].m


def _png_chunk(tag, payload):
    body = tag + payload
    return struct.pack('>I', len(payload)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)


def _png(width, height, color_type, rows):
    raw = b''.join(b'\x00' + r for r in rows)
    return (b'\x89PNG\r\n\x1a\n' +
            _png_chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, color_type, 0, 0, 0)) +
            _png_chunk(b'IDAT', zlib.compress(raw, 6)) + _png_chunk(b'IEND', b''))


def qr_png(text, scale=14, border=4):
    """PNG bytes of the QR code (black modules on white, with a quiet zone)."""
    m = make_matrix(text)
    n = len(m)
    side = (n + 2 * border) * scale
    white, black = b'\xff' * scale, b'\x00' * scale
    blank = b'\xff' * side
    rows = [blank] * (border * scale)
    for y in range(n):
        line = white * border + b''.join(black if v else white for v in m[y]) + white * border
        rows += [line] * scale
    rows += [blank] * (border * scale)
    return _png(side, side, 0, rows)


def solid_png(rgba=(0, 0, 0, 215), size=4):
    """A small solid-colour RGBA PNG, used as a dimmed backdrop."""
    row = bytes(rgba) * size
    return _png(size, size, 6, [row] * size)
