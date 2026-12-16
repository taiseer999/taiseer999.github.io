"""AES-128 in CBC mode with PKCS#7 padding, in plain Python (Kodi ships no crypto module in its standard library).
Only used for short inputs: the request token (about 130 bytes) and subtitle lines. Not constant-time; nothing secret here."""

def _tables():
	sbox, p, q = [0] * 256, 1, 1
	while True: # p runs through the field with generator 3, q through the inverses
		p = (p ^ (p << 1) ^ (0x1b if p & 0x80 else 0)) & 0xff
		q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xff
		if q & 0x80: q ^= 0x09
		x = q ^ (q << 1 | q >> 7) ^ (q << 2 | q >> 6) ^ (q << 3 | q >> 5) ^ (q << 4 | q >> 4)
		sbox[p] = (x ^ 0x63) & 0xff
		if p == 1: break
	sbox[0] = 0x63
	inv = [0] * 256
	for i, v in enumerate(sbox): inv[v] = i
	return sbox, inv

SBOX, INV_SBOX = _tables()

def _xtime(a):
	return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else a << 1

def _mul(a, b):
	r = 0
	while b:
		if b & 1: r ^= a
		a, b = _xtime(a), b >> 1
	return r

MUL2 = [_xtime(i) for i in range(256)]
MUL3 = [MUL2[i] ^ i for i in range(256)]
MUL9, MUL11, MUL13, MUL14 = ([_mul(i, n) for i in range(256)] for n in (9, 11, 13, 14))

def _round_keys(key):
	if len(key) != 16: raise ValueError('AES-128 needs a 16-byte key')
	words, rcon = [list(key[i:i + 4]) for i in range(0, 16, 4)], 1
	for i in range(4, 44):
		t = list(words[i - 1])
		if i % 4 == 0:
			t = [SBOX[t[1]] ^ rcon, SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
			rcon = _xtime(rcon)
		words.append([a ^ b for a, b in zip(words[i - 4], t)])
	return [sum(words[r * 4:r * 4 + 4], []) for r in range(11)]

# state: 16 bytes, column by column (index = 4 * column + row), the same order as the input bytes
_SHIFT = [(i + 4 * (i % 4)) % 16 for i in range(16)]      # ShiftRows: new[i] = old[_SHIFT[i]]
_UNSHIFT = [(i - 4 * (i % 4)) % 16 for i in range(16)]

def _encrypt_block(block, keys):
	s = [b ^ k for b, k in zip(block, keys[0])]
	for rnd in range(1, 10):
		s = [SBOX[s[j]] for j in _SHIFT]
		out = []
		for c in range(0, 16, 4):
			a, b, cc, d = s[c:c + 4]
			out += [MUL2[a] ^ MUL3[b] ^ cc ^ d, a ^ MUL2[b] ^ MUL3[cc] ^ d, a ^ b ^ MUL2[cc] ^ MUL3[d], MUL3[a] ^ b ^ cc ^ MUL2[d]]
		s = [b ^ k for b, k in zip(out, keys[rnd])]
	return [SBOX[s[j]] ^ k for j, k in zip(_SHIFT, keys[10])]

def _decrypt_block(block, keys):
	s = [b ^ k for b, k in zip(block, keys[10])]
	for rnd in range(9, 0, -1):
		s = [INV_SBOX[s[j]] ^ k for j, k in zip(_UNSHIFT, keys[rnd])]
		out = []
		for c in range(0, 16, 4):
			a, b, cc, d = s[c:c + 4]
			out += [MUL14[a] ^ MUL11[b] ^ MUL13[cc] ^ MUL9[d], MUL9[a] ^ MUL14[b] ^ MUL11[cc] ^ MUL13[d],
				MUL13[a] ^ MUL9[b] ^ MUL14[cc] ^ MUL11[d], MUL11[a] ^ MUL13[b] ^ MUL9[cc] ^ MUL14[d]]
		s = out
	return [INV_SBOX[s[j]] ^ k for j, k in zip(_UNSHIFT, keys[0])]

class Cipher:
	"""One key and IV, reusable: the key schedule is built once."""
	def __init__(self, key, iv):
		if len(iv) != 16: raise ValueError('CBC needs a 16-byte IV')
		self.keys, self.iv = _round_keys(bytes(key)), bytes(iv)

	def encrypt(self, data):
		pad = 16 - len(data) % 16
		data, prev, out = bytes(data) + bytes([pad]) * pad, self.iv, bytearray()
		for i in range(0, len(data), 16):
			prev = _encrypt_block([a ^ b for a, b in zip(data[i:i + 16], prev)], self.keys)
			out += bytes(prev)
		return bytes(out)

	def decrypt(self, data):
		"""ValueError when the input is not whole blocks or the padding is wrong (wrong key, or not encrypted at all)."""
		data = bytes(data)
		if not data or len(data) % 16: raise ValueError('not AES-CBC data')
		prev, out = self.iv, bytearray()
		for i in range(0, len(data), 16):
			block = data[i:i + 16]
			out += bytes(a ^ b for a, b in zip(_decrypt_block(block, self.keys), prev))
			prev = block
		pad = out[-1]
		if not 1 <= pad <= 16 or out[-pad:] != bytes([pad]) * pad: raise ValueError('bad padding')
		return bytes(out[:-pad])
