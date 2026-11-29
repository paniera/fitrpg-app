# -*- coding: utf-8 -*-
"""
FitRPG - generator kodów QR bez dodatkowych bibliotek (v2.1).

Tryb bajtowy (dowolny tekst UTF-8) i alfanumeryczny (cyfry, WIELKIE litery, spacja i $%*+-./: - o ok. 30% więcej
danych w jednym kodzie), poziomy korekcji L / M / Q / H, wersje 1-40. Algorytm wg normy ISO/IEC 18004 (jak w
referencyjnym generatorze Project Nayuki).

Używają go: program na komputer (kod wymiany z telefonem, fitrpg_qr.py) i aplikacja na telefon (przekazanie profilu
animowanym kodem QR, kod z adresem aplikacji) - na telefonie w przeglądarce (Pyodide), dlatego bez zależności.
"""
import re

ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
_ALNUM_IDX = {c: i for i, c in enumerate(ALNUM)}

# liczba kodów korekcji na blok i liczba bloków (indeks = wersja, 0 nieużywane)
_ECC = {
    "L": (0, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30,
          30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
    "M": (0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28,
          28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28),
    "Q": (0, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30,
          30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
    "H": (0, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30,
          30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30)}
_BLK = {
    "L": (0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19,
          19, 20, 21, 22, 24, 25),
    "M": (0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31,
          33, 35, 37, 38, 40, 43, 45, 47, 49),
    "Q": (0, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43,
          45, 48, 51, 53, 56, 59, 62, 65, 68),
    "H": (0, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48,
          51, 54, 57, 60, 63, 66, 70, 74, 77, 81)}
_FMT = {"L": 1, "M": 0, "Q": 3, "H": 2}
_MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
          lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
          lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
          lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]
_RUN = re.compile(r"0{5,}|1{5,}")
_FIND = re.compile(r"(?=10111010000|00001011101)")

# arytmetyka w ciele GF(256) (Reed-Solomon) - tablice potęg i logarytmów
_EXP, _LOG = [0] * 512, [0] * 256
_v = 1
for _i in range(255):
    _EXP[_i], _LOG[_v] = _v, _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]
_DIV = {}


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_divisor(deg):
    if deg not in _DIV:
        res, root = [0] * (deg - 1) + [1], 1
        for _ in range(deg):
            for j in range(deg):
                res[j] = _mul(res[j], root)
                if j + 1 < deg:
                    res[j] ^= res[j + 1]
            root = _mul(root, 2)
        _DIV[deg] = res
    return _DIV[deg]


def _rs_remainder(data, div):
    res = [0] * len(div)
    for b in data:
        f = b ^ res.pop(0)
        res.append(0)
        if f:
            lf = _LOG[f]
            for i, c in enumerate(div):
                if c:
                    res[i] ^= _EXP[_LOG[c] + lf]
    return res


def _raw_modules(ver):
    r = (16 * ver + 128) * ver + 64
    if ver >= 2:
        n = ver // 7 + 2
        r -= (25 * n - 10) * n - 55
        if ver >= 7:
            r -= 36
    return r


def data_codewords(ver, ecl="M"):
    return _raw_modules(ver) // 8 - _ECC[ecl][ver] * _BLK[ecl][ver]


def _cc_bits(mode, ver):
    if mode == "alnum":
        return 9 if ver <= 9 else 11 if ver <= 26 else 13
    return 8 if ver <= 9 else 16


def is_alnum(text):
    return bool(text) and all(c in _ALNUM_IDX for c in text)


def capacity(ver, ecl="M", mode="alnum"):
    """Ile znaków (alnum) albo bajtów (byte) zmieści kod danej wersji i poziomu korekcji."""
    bits = data_codewords(ver, ecl) * 8 - 4 - _cc_bits(mode, ver)
    if mode == "alnum":
        return bits // 11 * 2 + (1 if bits % 11 >= 6 else 0)
    return bits // 8


def _seg_bits(mode, n, ver):
    body = 11 * (n // 2) + 6 * (n % 2) if mode == "alnum" else 8 * n
    return 4 + _cc_bits(mode, ver) + body


def qr_matrix(text, ecl="M", min_ver=1, max_ver=40, mode=None, mask=None):
    """Macierz kodu QR (lista wierszy, True = ciemny moduł), bez strefy ciszy. mode: None = sam wybiera (alnum, gdy
    tekst ma tylko znaki trybu alfanumerycznego), mask: None = najlepsza z 8 (kara wg normy)."""
    mode = mode or ("alnum" if is_alnum(text) else "byte")
    data = text if mode == "alnum" else text.encode("utf-8")
    n = len(data)
    for ver in range(max(1, min_ver), max_ver + 1):
        cap = data_codewords(ver, ecl)
        if _seg_bits(mode, n, ver) <= cap * 8:
            break
    else:
        raise ValueError("Tekst jest za długi dla kodu QR.")
    bits = []

    def put(v, k):
        bits.extend((v >> i) & 1 for i in reversed(range(k)))
    if mode == "alnum":
        put(2, 4)
        put(n, _cc_bits(mode, ver))
        for i in range(0, n - 1, 2):
            put(_ALNUM_IDX[data[i]] * 45 + _ALNUM_IDX[data[i + 1]], 11)
        if n % 2:
            put(_ALNUM_IDX[data[-1]], 6)
    else:
        put(4, 4)
        put(n, _cc_bits(mode, ver))
        for b in data:
            put(b, 8)
    put(0, min(4, cap * 8 - len(bits)))
    put(0, (-len(bits)) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < cap:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    # korekcja błędów (Reed-Solomon) i przeplot bloków
    nblk, eclen = _BLK[ecl][ver], _ECC[ecl][ver]
    raw = _raw_modules(ver) // 8
    nshort, shortlen = nblk - raw % nblk, raw // nblk
    div = _rs_divisor(eclen)
    blocks, k = [], 0
    for i in range(nblk):
        m = shortlen - eclen + (0 if i < nshort else 1)
        dat = words[k:k + m]
        k += m
        ecc = _rs_remainder(dat, div)
        if i < nshort:
            dat = dat + [0]
        blocks.append(dat + ecc)
    final = [b[i] for i in range(len(blocks[0])) for j, b in enumerate(blocks) if i != shortlen - eclen or j >= nshort]
    # wzory stałe
    size = ver * 4 + 17
    M = [[False] * size for _ in range(size)]
    F = [[False] * size for _ in range(size)]

    def setf(x, y, dark):
        M[y][x], F[y][x] = dark, True
    for i in range(size):
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    setf(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    if ver >= 2:
        na = ver // 7 + 2
        step = (ver * 8 + na * 3 + 5) // (na * 4 - 4) * 2
        pos = [6] + list(reversed([size - 7 - i * step for i in range(na - 1)]))
        for i, a in enumerate(pos):
            for j, b in enumerate(pos):
                if (i, j) in ((0, 0), (0, na - 1), (na - 1, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setf(a + dx, b + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format(msk):
        d = _FMT[ecl] << 3 | msk
        rem = d
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        fb = (d << 10 | rem) ^ 0x5412
        g = lambda i: ((fb >> i) & 1) == 1                 # noqa: E731
        for i in range(6):
            setf(8, i, g(i))
        setf(8, 7, g(6))
        setf(8, 8, g(7))
        setf(7, 8, g(8))
        for i in range(9, 15):
            setf(14 - i, 8, g(i))
        for i in range(8):
            setf(size - 1 - i, 8, g(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, g(i))
        setf(8, size - 8, True)
    draw_format(0)
    if ver >= 7:
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        vb = ver << 12 | rem
        for i in range(18):
            bit = ((vb >> i) & 1) == 1
            a, b = size - 11 + i % 3, i // 3
            setf(a, b, bit)
            setf(b, a, bit)
    # dane (zygzakiem od prawego dolnego rogu)
    i, nbits, right = 0, len(final) * 8, size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if ((right + 1) & 2) == 0 else vert
                if not F[y][x] and i < nbits:
                    M[y][x] = ((final[i >> 3] >> (7 - (i & 7))) & 1) == 1
                    i += 1
        right -= 2
    free = [(x, y) for y in range(size) for x in range(size) if not F[y][x]]

    def apply_mask(m):
        f = _MASKS[m]
        for x, y in free:
            if f(x, y):
                M[y][x] = not M[y][x]
    if mask is None:
        best = None
        for m in range(8):
            apply_mask(m)
            draw_format(m)
            pen = _penalty(M, size)
            if best is None or pen < best[0]:
                best = (pen, m)
            apply_mask(m)
        mask = best[1]
    apply_mask(mask)
    draw_format(mask)
    return M


def _penalty(M, size):
    rows = ["".join("1" if v else "0" for v in r) for r in M]
    cols = ["".join(r[x] for r in rows) for x in range(size)]
    p = 0
    for line in rows + cols:
        for m in _RUN.finditer(line):
            p += len(m.group()) - 2
        p += 40 * len(_FIND.findall(line))
    ints = [int(r, 2) for r in rows]
    full = (1 << (size - 1)) - 1
    for a, b in zip(ints, ints[1:]):
        v = ~(a ^ b)
        h = ~(a ^ (a >> 1))
        p += 3 * bin(v & (v >> 1) & h & full).count("1")
    dark, total = sum(r.count("1") for r in rows), size * size
    return p + 10 * ((abs(dark * 20 - total * 10) + total - 1) // total - 1)


def qr_rows(text, ecl="M", min_ver=1, max_ver=40, mode=None, mask=None):
    """Kod QR jako lista napisów "0101…" (1 = ciemny) - wygodne do narysowania w przeglądarce."""
    return ["".join("1" if v else "0" for v in r) for r in qr_matrix(text, ecl, min_ver, max_ver, mode, mask)]
