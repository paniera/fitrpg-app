# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - GRAFIKA LOW-POLY 2D (specyfikacja v3.0, rozdz. 20).

Wszystkie ikony przedmiotów i warstwy postaci są generowane w kodzie jako wielokąty - bez plików graficznych z
zewnątrz i bez emotek. Każdy kształt jest dzielony na trójkąty z cieniowaniem od jednego światła (z lewej u góry),
więc cały katalog ma jeden spójny styl „low-poly”. Ten sam opis geometrii rysuje telefon (SVG) i - w przyszłości -
program na komputer (płótno Tk).

Ikona nie zależy od jakości ani poziomu przedmiotu: jakość pokazuje ramka, tło i blask (interfejs).
Wynik: lista [[x1, y1, x2, y2, ...], "#kolor"] w polu 64 x 64 (ikony) albo 160 x 240 (postać).
"""
import math
import random

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I

LIGHT = (-0.55, -0.83)                                   # kierunek światła


# ------------------------------------------------------------------------------------------------
#  KOLORY I KSZTAŁTY
# ------------------------------------------------------------------------------------------------
def _rgb(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def shade(c, f):
    r = _rgb(c)
    if f >= 1:
        r = [x + (255 - x) * (f - 1) for x in r]
    else:
        r = [x * f for x in r]
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(x)))) for x in r)


def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * t)) for x, y in zip(ra, rb))


def circle(cx, cy, rx, ry=None, n=8, a0=0.0):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(a0 + 2 * math.pi * i / n), cy + ry * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def rot(pts, ang, cx=32.0, cy=32.0):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


def tr(pts, dx, dy, k=1.0, cx=0.0, cy=0.0):
    return [(cx + (x - cx) * k + dx, cy + (y - cy) * k + dy) for x, y in pts]


def facet(pts, color, out, strength=0.24):
    """Wielokąt jako wachlarz trójkątów od środka - każdy z odcieniem wg kierunku do światła (efekt low-poly)."""
    n = len(pts)
    if n < 3:
        return
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
        ln = math.hypot(mx, my) or 1.0
        f = 1.0 + strength * (mx / ln * LIGHT[0] + my / ln * LIGHT[1])
        out.append([[round(v, 1) for p in ((cx, cy), a, b) for v in p], shade(color, f)])


def flat(pts, color, out):
    out.append([[round(v, 1) for p in pts for v in p], color])


# ------------------------------------------------------------------------------------------------
#  IKONY BRONI
# ------------------------------------------------------------------------------------------------
_BOW = {"luk_dlugi": (28, 9), "luk_krotki": (22, 11), "luk": (25, 12)}     # Beta 1.11: (pół długości, wygięcie) łuku


def _weapon(cls, pal, out, T=None, tilt=None):
    """Broń budowana pionowo (ostrze / głowica u góry, środek x = 32), potem obracana: ikona - ukośnie (domyślny kąt
    klasy), postać - prawie pionowo (tilt)."""
    metal, second, accent = pal
    T = T or (lambda p: p)
    grip = "#5b3b25"

    def F(p, c, s=.24):
        facet(T(p), c, out, s)

    def ang(default):
        return default if tilt is None else tilt

    if cls in ("miecz", "krotki_miecz", "rapier", "miecz_dlugi", "wielki_miecz", "katana", "sztylet", "kosa"):
        L = {"sztylet": 22, "krotki_miecz": 28, "miecz": 32, "rapier": 34, "katana": 34, "miecz_dlugi": 36,
             "wielki_miecz": 38, "kosa": 30}[cls]
        W = {"sztylet": 7, "krotki_miecz": 7, "miecz": 7, "rapier": 3.5, "katana": 5, "miecz_dlugi": 7,
             "wielki_miecz": 10, "kosa": 4}[cls]
        a = ang(-math.pi / 4)
        R = lambda p: rot(p, a)   # noqa: E731
        hx, hy = 32, 42                                         # miejsce jelca (pionowo)
        if cls == "kosa":                                       # drzewce + zakrzywione ostrze
            F(R(rect(30, 6, 34, 60)), shade(second, .9))
            F(R([(32, 8), (52, 10), (58, 18), (48, 14), (34, 14)]), metal)
            return
        if cls == "katana":
            pts = [(hx + 3 * math.sin(i / 8.0 * 2.2), hy - i / 8.0 * L) for i in range(9)]
            F(R([(x - W / 2, y) for x, y in pts] + [(x + W / 2, y) for x, y in pts[::-1]]), metal, .3)
        else:
            w = W / 2
            tip = .2 if cls != "rapier" else .12
            F(R([(hx - w, hy), (hx - w, hy - L * (1 - tip)), (hx, hy - L), (hx + w, hy - L * (1 - tip)), (hx + w, hy)]),
              metal, .32)
            F(R([(hx - w * .25, hy), (hx - w * .25, hy - L * .8), (hx, hy - L * .86), (hx + w * .25, hy - L * .8),
                 (hx + w * .25, hy)]), shade(metal, 1.25), .1)    # grań ostrza
        gw = {"rapier": 7, "sztylet": 9, "katana": 7}.get(cls, 14 if cls in ("wielki_miecz", "miecz_dlugi") else 12)
        if cls == "rapier":
            F(R(circle(hx, hy + 1, 5, n=7)), shade(metal, .85))
        F(R(rect(hx - gw / 2, hy - 2, hx + gw / 2, hy + 2)), accent if cls != "katana" else "#2b2b2b")
        gl = 13 if cls in ("wielki_miecz", "miecz_dlugi") else 9
        F(R(rect(hx - 2, hy + 2, hx + 2, hy + 2 + gl)), grip)
        F(R(circle(hx, hy + gl + 4, 3, n=6)), accent)
    elif cls in ("buzdygan", "mlot"):
        a = ang(-math.pi / 4)
        F(rot(rect(30, 18, 34, 60), a), grip)
        if cls == "buzdygan":
            head = circle(32, 16, 9, n=8)
            spikes = []
            for i in range(8):
                ang = 2 * math.pi * i / 8
                spikes.append([(32 + 8 * math.cos(ang - .3), 16 + 8 * math.sin(ang - .3)),
                               (32 + 14 * math.cos(ang), 16 + 14 * math.sin(ang)),
                               (32 + 8 * math.cos(ang + .3), 16 + 8 * math.sin(ang + .3))])
            for s in spikes:
                F(rot(s, a), shade(metal, .8), .1)
            F(rot(head, a), metal, .35)
            F(rot(circle(32, 16, 3, n=6), a), accent)
        else:
            F(rot([(16, 8), (48, 8), (50, 22), (14, 22)], a), metal, .32)
            F(rot(rect(26, 10, 38, 20), a), shade(metal, .8))
            F(rot(circle(32, 15, 3, n=6), a), accent)
    elif cls in ("topor", "topor_bojowy", "halabarda", "wlocznia"):
        a = ang(-math.pi / 5)
        top = 4 if cls in ("halabarda", "wlocznia") else 12
        F(rot(rect(30, top, 34, 61), a), shade(second, .95) if second != metal else grip)
        if cls == "wlocznia":
            F(rot([(32, 0), (38, 10), (32, 20), (26, 10)], a), metal, .35)
            F(rot(rect(28, 19, 36, 22), a), accent)
        else:
            blade = [(34, 12), (50, 6), (56, 18), (50, 30), (34, 24)]
            F(rot(blade, a), metal, .32)
            if cls in ("topor_bojowy",):
                F(rot([(30, 12), (14, 6), (8, 18), (14, 30), (30, 24)], a), shade(metal, .92), .32)
            if cls == "halabarda":
                F(rot([(30, 14), (22, 18), (30, 22)], a), shade(metal, .85))
                F(rot([(32, 0), (35, 8), (29, 8)], a), metal)
            F(rot(circle(32, 18, 2.6, n=6), a), accent)
    elif cls.startswith("luk"):
        # v3.0 Beta 1.11: ramiona łuku z krótkich WYPUKŁYCH odcinków (wcześniej jeden wklęsły półksiężyc - wypełnienie
        # wachlarzem od środka dawało płaski biały klin zamiast łuku), cięciwa między końcami, strzała z lotkami.
        a = ang(-math.pi / 4)
        wood = second if second != metal else "#8a5a32"
        half, bend = _BOW.get(cls, _BOW["luk"])

        def P(t, off=0.0):                                      # oś ramienia: końce x = 18, środek x = 18 + bend
            return (18 + bend * (1 - t * t) + off, 32 + half * t)
        n = 12
        for i in range(n):
            t0, t1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
            w0, w1 = 1.1 + 1.3 * (1 - abs(t0)), 1.1 + 1.3 * (1 - abs(t1))   # grubsze przy majdanie
            F(rot([P(t0, -w0), P(t1, -w1), P(t1, w1), P(t0, w0)], a), shade(wood, .92 + .12 * (i % 2)), .18)
        if cls == "luk_refleks":                                # odgięte końce łuku refleksyjnego
            for sg in (-1, 1):
                x, y = P(sg)
                F(rot([(x - 1.2, y), (x + 1.2, y), (x + 4.5, y + sg * 4.5), (x + 2.8, y + sg * 5.5)], a), shade(wood, .8), .1)
        tx0, ty0 = P(-1)
        tx1, ty1 = P(1)
        F(rot([(tx0 - .5, ty0), (tx0 + .5, ty0), (tx1 + .5, ty1), (tx1 - .5, ty1)], a), "#e8e2d0", .02)   # cięciwa
        mx = 18 + bend
        F(rot(rect(17.5, 31.3, mx + 16, 32.7), a), shade(metal, 1.05) if metal != second else "#d9cdb2", .05)   # strzała
        F(rot(rect(mx - 2.6, 28.5, mx + 2.6, 35.5), a), grip, .12)                                     # majdan
        F(rot(rect(mx - 2.6, 31, mx + 2.6, 33), a), accent, .05)
        F(rot([(mx + 16, 28.8), (mx + 22, 32), (mx + 16, 35.2)], a), metal, .2)                         # grot
        F(rot([(19, 31.6), (23.5, 28.4), (22.5, 31.6)], a), accent, .05)                                # lotki
        F(rot([(19, 32.4), (23.5, 35.6), (22.5, 32.4)], a), shade(accent, .8), .05)
    elif cls.startswith("kusza"):
        a = ang(-math.pi / 6)
        F(rot(rect(29, 18, 35, 60), a), shade(second, .9) if second != metal else "#7a4e2c")
        F(rot([(10, 20), (32, 14), (54, 20), (54, 24), (32, 19), (10, 24)], a), metal, .3)
        F(rot(rect(31, 10, 33, 20), a), accent)
        F(rot(rect(14, 22.6, 50, 23.4), a), "#e8e2d0", .05)
    else:                                                               # laska / różdżka
        a = ang(-math.pi / 6)
        F(rot(rect(30, 16, 34, 62), a), "#6e5a3a")
        F(rot(circle(32, 12, 8, n=7), a), accent, .4)


# ------------------------------------------------------------------------------------------------
#  IKONY ZBROI, TARCZ, KATALIZATORÓW, BIŻUTERII
# ------------------------------------------------------------------------------------------------
def _armor(slot, arch, pal, out, T=None):
    main, second, accent = pal
    T = T or (lambda p: p)

    def F(p, c, s=.24):
        facet(T(p), c, out, s)
    if slot == "helm":
        if arch == "light":                                             # kaptur
            F([(32, 6), (50, 18), (54, 40), (46, 56), (40, 44), (24, 44), (18, 56), (10, 40), (14, 18)], main, .3)
            F([(24, 26), (40, 26), (42, 42), (22, 42)], "#1a1612", .05)
            F([(24, 42), (40, 42), (38, 46), (26, 46)], accent)
        elif arch == "medium":
            F([(14, 30), (18, 14), (32, 6), (46, 14), (50, 30), (50, 46), (14, 46)], main, .32)
            F(rect(30, 26, 34, 50), shade(main, .75))
            F([(14, 30), (50, 30), (50, 34), (14, 34)], accent)
        else:
            F([(12, 28), (16, 12), (32, 4), (48, 12), (52, 28), (50, 56), (14, 56)], main, .34)
            F(rect(18, 28, 46, 32), "#161616", .05)
            F([(31, 4), (33, 4), (34, 56), (30, 56)], shade(main, .7), .1)
            F(circle(46, 44, 2.5, n=6), accent)
    elif slot == "chest":
        if arch == "light":
            F([(16, 10), (26, 6), (38, 6), (48, 10), (52, 30), (46, 30), (46, 58), (18, 58), (18, 30), (12, 30)], main, .26)
            F([(26, 6), (32, 18), (38, 6)], shade(main, .7))
            F(rect(18, 40, 46, 45), accent)
        elif arch == "medium":
            F([(14, 10), (26, 6), (38, 6), (50, 10), (54, 28), (46, 30), (46, 58), (18, 58), (18, 30), (10, 28)], main, .3)
            for yy in (18, 28, 38, 48):
                F([(20, yy), (44, yy), (44, yy + 4), (20, yy + 4)], shade(main, .82), .08)
            F(circle(14, 14, 7, n=6), second, .3)
            F(circle(50, 14, 7, n=6), second, .3)
            F(rect(20, 50, 44, 54), accent)
        else:
            F([(16, 12), (48, 12), (50, 36), (42, 58), (22, 58), (14, 36)], main, .38)
            F([(32, 12), (34, 12), (33, 56), (31, 56)], shade(main, .75), .05)
            F([(6, 10), (20, 6), (22, 22), (8, 24)], second, .35)
            F([(58, 10), (44, 6), (42, 22), (56, 24)], second, .35)
            F(circle(32, 30, 4, n=6), accent)
    elif slot == "gloves":
        k = 1.0 if arch != "heavy" else 1.1
        F(tr([(22, 30), (42, 30), (44, 46), (40, 58), (24, 58), (20, 46)], 0, 0, k, 32, 44), main, .3)
        for i, x in enumerate((24, 29, 34, 39)):
            F(tr(rect(x, 16 + (2 if i in (0, 3) else 0), x + 4.5, 32), 0, 0, k, 32, 44), shade(main, .95 + .03 * i), .25)
        F(tr([(42, 34), (50, 28), (52, 32), (44, 40)], 0, 0, k, 32, 44), shade(main, .9))
        F(tr(rect(21, 46, 43, 50), 0, 0, k, 32, 44), accent if arch != "light" else second)
    elif slot == "legs":
        F([(16, 6), (48, 6), (50, 16), (46, 60), (36, 60), (33, 22), (31, 22), (28, 60), (18, 60), (14, 16)], main, .28)
        F(rect(16, 6, 48, 12), accent if arch != "heavy" else second)
        if arch != "light":
            F(circle(23, 36, 5, n=6), second, .3)
            F(circle(41, 36, 5, n=6), second, .3)
    elif slot == "boots":
        for dx in (-11, 11):
            F([(26 + dx, 8), (38 + dx, 8), (38 + dx, 40), (46 + dx, 50), (46 + dx, 56), (22 + dx, 56), (24 + dx, 40)], main, .3)
            F(rect(24 + dx, 50, 46 + dx, 56), shade(main, .6))
            F(rect(25 + dx, 12, 38 + dx, 16), accent if arch != "light" else second)


_SHIELD_SHAPE = {"OH01": "round", "OH02": "round", "OH03": "heater", "OH04": "tower", "OH05": "heater",
                 "OH06": "round", "OH07": "kite", "OH08": "star"}
_CAT_SHAPE = {"OH09": "orb", "OH10": "book", "OH11": "talisman", "OH12": "stone", "OH13": "reliquary",
              "OH14": "rod", "OH15": "crystal", "OH16": "eye"}


def _offhand(oid, pal, out, T=None):
    main, second, accent = pal
    T = T or (lambda p: p)

    def F(p, c, s=.24):
        facet(T(p), c, out, s)
    sh = _SHIELD_SHAPE.get(oid)
    if sh:
        if sh == "round":
            F(circle(32, 32, 26, n=10), main, .3)
            F(circle(32, 32, 20, n=10), second if oid != "OH01" else shade(main, .85), .2)
            F(circle(32, 32, 7, n=6), accent, .4)
        elif sh == "heater":
            F([(8, 8), (56, 8), (54, 34), (32, 60), (10, 34)], main, .3)
            F([(14, 13), (50, 13), (48, 33), (32, 52), (16, 33)], second, .2)
            F([(30, 13), (34, 13), (34, 50), (30, 50)], accent)
        elif sh == "tower":
            F(rect(12, 4, 52, 60), main, .3)
            F(rect(17, 9, 47, 55), second, .2)
            F([(32, 18), (40, 32), (32, 46), (24, 32)], accent)
        elif sh == "kite":
            F([(32, 2), (54, 14), (48, 40), (32, 62), (16, 40), (10, 14)], main, .3)
            for i in range(3):
                F(circle(32, 18 + 12 * i, 6, n=6), shade(second, 1 - .07 * i), .3)
        else:
            F(circle(32, 32, 27, n=12), main, .3)
            star = []
            for i in range(10):
                rr = 18 if i % 2 == 0 else 8
                star.append((32 + rr * math.cos(-math.pi / 2 + i * math.pi / 5), 32 + rr * math.sin(-math.pi / 2 + i * math.pi / 5)))
            F(star, accent, .3)
        return
    cs = _CAT_SHAPE.get(oid, "orb")
    if cs == "orb":
        F(rect(26, 46, 38, 58), shade(main, .8))
        F(circle(32, 28, 18, n=10), accent, .45)
        F(circle(26, 22, 5, n=6), shade(accent, 1.5), .1)
    elif cs == "book":
        F([(10, 10), (32, 14), (54, 10), (54, 54), (32, 58), (10, 54)], second, .25)
        F([(14, 14), (32, 18), (32, 54), (14, 50)], "#e9f6ff", .1)
        F([(32, 18), (50, 14), (50, 50), (32, 54)], "#d3ecfa", .1)
        F([(22, 26), (28, 32), (22, 38), (16, 32)], accent)
    elif cs == "talisman":
        F([(26, 4), (38, 4), (36, 14), (28, 14)], shade(main, .8))
        F([(32, 12), (52, 32), (32, 60), (12, 32)], main, .35)
        F(circle(32, 34, 9, n=7), accent, .45)
    elif cs == "stone":
        F([(12, 26), (24, 10), (44, 10), (56, 28), (46, 54), (20, 54)], main, .38)
        F([(30, 20), (38, 30), (28, 38), (36, 48)], accent, .05)
    elif cs == "reliquary":
        F(rect(16, 18, 48, 56), main, .3)
        F([(16, 18), (32, 4), (48, 18)], second, .3)
        F(rect(24, 26, 40, 46), accent, .2)
    elif cs == "rod":
        F(rot(rect(30, 18, 34, 62), -math.pi / 6), shade(main, .85))
        F(rot([(32, 2), (40, 14), (32, 24), (24, 14)], -math.pi / 6), accent, .4)
    elif cs == "crystal":
        F([(32, 2), (44, 18), (40, 56), (24, 56), (20, 18)], accent, .45)
        F([(20, 30), (12, 24), (14, 50), (22, 52)], shade(accent, .85), .3)
    else:                                                               # oko
        F([(4, 32), (18, 16), (46, 16), (60, 32), (46, 48), (18, 48)], "#f3e6cf", .2)
        F(circle(32, 32, 13, n=10), accent, .4)
        F([(30, 20), (34, 20), (35, 44), (29, 44)], "#1b0d05", .05)


def _jewel(jid, kind, pal, out, T=None):
    metal, gem, _ = pal
    T = T or (lambda p: p)

    def F(p, c, s=.24):
        facet(T(p), c, out, s)
    n = int(jid[1:])
    if kind == "neck":
        pts = []
        for i in range(13):
            t = math.pi * i / 12
            pts.append((32 + 22 * math.cos(t), 6 + 22 * math.sin(t) * .7))
        chain = pts + [(x, y + 3) for x, y in pts[::-1]]
        F(chain, metal, .15)
        shape = n % 4
        if shape == 0:
            F(circle(32, 42, 11, n=8), metal, .3)
            F(circle(32, 42, 7, n=6), gem, .45)
        elif shape == 1:
            F([(32, 28), (44, 42), (32, 60), (20, 42)], metal, .3)
            F([(32, 33), (39, 42), (32, 53), (25, 42)], gem, .45)
        elif shape == 2:
            F(circle(32, 44, 12, n=10), gem, .45)
            F(circle(36, 41, 9, n=10), "#141823", .05)
        else:
            star = [(32 + (12 if i % 2 == 0 else 5) * math.cos(-math.pi / 2 + i * math.pi / 4),
                     44 + (12 if i % 2 == 0 else 5) * math.sin(-math.pi / 2 + i * math.pi / 4)) for i in range(8)]
            F(star, gem, .45)
    else:
        F(circle(32, 38, 20, n=12), metal, .35)
        F(circle(32, 38, 13, n=12), "#141823", .05)
        cut = n % 3
        if cut == 0:
            F(circle(32, 16, 9, n=6), gem, .5)
        elif cut == 1:
            F([(32, 4), (42, 16), (32, 26), (22, 16)], gem, .5)
        else:
            F(rect(24, 9, 40, 23), gem, .5)


# ------------------------------------------------------------------------------------------------
#  IKONY SUROWCÓW, SKARBÓW I PRZEDMIOTÓW SPECJALNYCH
# ------------------------------------------------------------------------------------------------
def _feather(out, c, x0, y0, x1, y1, w=9.0, bow=4.0):
    """v3.0 Beta 1.11: pióro po skosie od dutki (x0, y0) do czubka (x1, y1): lekko wygięta stosina, chorągiewki po obu
    stronach z krótkich wypukłych odcinków (szersze w środku, z jednym rozszczepieniem) i jasna dutka. Wcześniej jeden
    wąski wielokąt z prostokątem u dołu - wyglądał jak nóż."""
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln                                   # prostopadła do osi

    def P(t, off=0.0):
        b = bow * math.sin(math.pi * t)                          # wygięcie stosiny
        return (x0 + dx * t + nx * (b + off), y0 + dy * t + ny * (b + off))

    def W(t):                                                    # szerokość chorągiewki
        return w * (math.sin(math.pi * min(1.0, (t - .16) / .84)) ** .7 if t > .16 else 0.0)
    ts = [.16 + .84 * i / 10 for i in range(11)]
    for i in range(10):
        t0, t1 = ts[i], ts[i + 1]
        cut = .55 if i == 4 else 1.0                              # rozszczepienie chorągiewki
        facet([P(t0), P(t1), P(t1, W(t1) * .8), P(t0, W(t0) * cut)], shade(c, 1.08 - .03 * (i % 2)), out, .12)
        facet([P(t0), P(t1), P(t1, -W(t1)), P(t0, -W(t0) * (.6 if i == 6 else 1.0))], shade(c, .88 + .03 * (i % 2)), out, .12)
    for i in range(10):                                          # stosina
        t0, t1 = i / 10, (i + 1) / 10
        facet([P(t0, -.6), P(t1, -.45), P(t1, .45), P(t0, .6)], shade(c, .55) if t0 >= .16 else "#efe6d2", out, .05)


def _material(d, out):
    c, name, grp = d["color"], d["name"].lower(), d.get("group", "")

    def F(p, col=c, s=.28):
        facet(p, col, out, s)
    if d["id"] == "mat_URANIT":
        for (x, y, h, a) in ((32, 50, 40, 0), (20, 52, 26, -.4), (44, 52, 28, .45)):
            F(rot([(x - 5, y), (x - 5, y - h + 8), (x, y - h), (x + 5, y - h + 8), (x + 5, y)], a, x, y), c, .45)
        return
    if grp == "metal":
        F([(8, 40), (16, 26), (56, 26), (48, 40)], shade(c, 1.15), .15)
        F([(8, 40), (48, 40), (48, 52), (8, 52)], c, .2)
        F([(48, 40), (56, 26), (56, 38), (48, 52)], shade(c, .7), .1)
    elif grp == "gem":
        F([(14, 24), (22, 12), (42, 12), (50, 24), (32, 56)], c, .5)
        F([(14, 24), (50, 24), (42, 12), (22, 12)], shade(c, 1.25), .2)
    elif grp == "bio":
        if "pióro" in name:
            _feather(out, c, 14, 58, 50, 6, 9.5, 3.5)
        elif "łusk" in name or "pancerz" in name:
            for i, (x, y) in enumerate(((22, 22), (42, 22), (32, 38), (20, 46), (44, 46))):
                F(circle(x, y, 10, n=6, a0=.5), shade(c, 1 - .06 * i), .35)
        elif "róg" in name:
            F([(14, 56), (20, 30), (34, 12), (50, 6), (40, 18), (30, 36), (24, 58)], c, .3)
        elif "kieł" in name or "ząb" in name:
            F([(24, 8), (40, 8), (44, 20), (36, 58), (28, 20)], c, .35)
        else:                                                           # skóra
            F([(10, 16), (22, 8), (32, 14), (42, 8), (54, 16), (50, 32), (56, 48), (42, 56), (32, 50), (22, 56), (8, 48),
               (14, 32)], c, .25)
    elif grp == "bone":
        F([(14, 40), (40, 14), (46, 20), (20, 46)], c, .2)
        for x, y in ((12, 42), (18, 48), (42, 12), (48, 18)):
            F(circle(x, y, 6, n=6), shade(c, .95), .3)
    elif grp == "textile":
        if "nić" in name:
            F(rect(18, 10, 46, 16), "#8a6a4a")
            F(rect(18, 48, 46, 54), "#8a6a4a")
            F([(20, 16), (44, 16), (40, 32), (44, 48), (20, 48), (24, 32)], c, .3)
        else:
            F([(8, 22), (40, 22), (40, 46), (8, 46)], c, .2)
            F(circle(44, 34, 12, n=8), shade(c, .9), .35)
            F(circle(44, 34, 4, n=6), shade(c, .6), .1)
    elif grp == "wood":
        if "liść" in name:
            F([(10, 54), (18, 26), (40, 10), (54, 8), (50, 30), (30, 48)], c, .35)
        elif "żywica" in name:
            F([(32, 8), (46, 34), (40, 52), (24, 52), (18, 34)], c, .45)
        elif "korzeń" in name:
            F([(28, 6), (36, 6), (38, 26), (50, 52), (40, 44), (34, 58), (28, 44), (16, 54), (26, 26)], c, .3)
        else:
            F([(8, 24), (46, 24), (46, 44), (8, 44)], c, .2)
            F(circle(48, 34, 10, n=8), shade(c, 1.2), .3)
            F(circle(48, 34, 4, n=6), shade(c, .8), .1)
    elif grp == "stone":
        if "cegła" in name:
            F([(8, 26), (48, 26), (56, 18), (16, 18)], shade(c, 1.2), .1)
            F(rect(8, 26, 48, 46), c, .2)
            F([(48, 26), (56, 18), (56, 38), (48, 46)], shade(c, .7), .1)
        else:
            F([(10, 40), (16, 20), (34, 10), (52, 22), (56, 42), (40, 54), (20, 54)], c, .4)
    else:                                                               # alchemia
        if "rdzeń" in name or "esencja" in name:
            F(circle(32, 32, 20, n=10), c, .5)
            F(circle(26, 26, 6, n=6), shade(c, 1.5), .1)
        elif "łza" in name:
            F([(32, 6), (44, 34), (40, 52), (24, 52), (20, 34)], c, .5)
        elif "odłamek" in name:
            F([(28, 4), (44, 20), (38, 60), (22, 40), (20, 16)], c, .5)
        else:                                                           # pył w fiolce
            F(rect(26, 8, 38, 16), "#8a6a4a")
            F([(24, 16), (40, 16), (46, 30), (46, 52), (18, 52), (18, 30)], "#cfe4ef", .15)
            F([(19, 36), (45, 36), (45, 51), (19, 51)], c, .3)


_TREASURE = {"TR01": "coin", "TR02": "ring", "TR03": "crown", "TR04": "talisman", "TR05": "spoon", "TR06": "cup",
             "TR07": "skull", "TR08": "compass", "TR09": "map", "TR10": "seal", "TR11": "bird", "TR12": "statue",
             "TR13": "glass", "TR14": "fang", "TR15": "medal", "TR16": "ring0", "TR17": "chest", "TR18": "amber",
             "TR19": "finger", "TR20": "scroll", "TR21": "watch", "TR22": "flask", "TR23": "mask", "TR24": "chart",
             "TR25": "heart", "TR26": "moon", "TR27": "wing", "TR28": "amulet", "TR29": "reliquary", "TR30": "shell"}


def _treasure(d, out):
    c = d["color"]
    kind = _TREASURE.get(d["id"].split("_")[1], "coin")

    def F(p, col=c, s=.3):
        facet(p, col, out, s)
    if kind == "coin":
        F(circle(32, 32, 22, n=10), c, .4)
        F(circle(32, 32, 15, n=10), shade(c, .85), .2)
    elif kind in ("ring", "ring0"):
        F(circle(32, 38, 20, n=12), c, .35)
        F(circle(32, 38, 13, n=12), "#141823", .05)
        if kind == "ring":
            F(rect(24, 10, 40, 22), "#8b1e2b", .4)
    elif kind == "crown":
        F([(8, 50), (8, 18), (20, 32), (32, 12), (44, 32), (56, 18), (56, 50)], c, .3)
        F(rect(8, 44, 56, 52), shade(c, .8))
    elif kind in ("talisman", "amulet"):
        F([(32, 8), (50, 30), (32, 58), (14, 30)], c, .4)
        F(circle(32, 32, 7, n=6), "#d7263d" if kind == "amulet" else "#e9d6b0", .4)
    elif kind == "spoon":
        F(rot(rect(30, 26, 34, 60), -.5), c, .2)
        F(rot(circle(32, 18, 10, 13, n=8), -.5), c, .45)
    elif kind == "cup":
        F([(14, 10), (50, 10), (44, 34), (20, 34)], c, .35)
        F(rect(29, 34, 35, 48), shade(c, .8))
        F(rect(18, 48, 46, 54), c, .2)
    elif kind == "skull":
        F([(14, 30), (18, 12), (32, 6), (46, 12), (50, 30), (44, 42), (40, 54), (24, 54), (20, 42)], c, .3)
        F(circle(25, 30, 5, n=6), "#2a1f1a", .05)
        F(circle(39, 30, 5, n=6), "#2a1f1a", .05)
    elif kind in ("compass", "watch"):
        F(circle(32, 34, 22, n=10), c, .4)
        F(circle(32, 34, 16, n=10), "#efe6cf", .15)
        F([(32, 20), (35, 34), (32, 48), (29, 34)], "#b33a2a", .1)
        F(rect(29, 6, 35, 12), c)
    elif kind in ("map", "chart"):
        F([(6, 14), (22, 10), (40, 14), (58, 10), (58, 50), (40, 54), (22, 50), (6, 54)], c, .2)
        F([(20, 22), (30, 30), (40, 24), (46, 38)], "#7a2f2f" if kind == "map" else "#2e4a8a", .05)
    elif kind == "seal":
        F(circle(32, 32, 20, n=9), c, .4)
        F([(20, 20), (32, 32), (44, 44), (40, 48), (28, 36), (16, 24)], "#141823", .05)
    elif kind in ("bird", "statue", "finger"):
        if kind == "bird":
            F([(12, 44), (24, 24), (36, 28), (52, 12), (46, 34), (34, 48)], c, .45)
        elif kind == "statue":
            F([(22, 56), (24, 30), (18, 20), (32, 8), (46, 20), (40, 30), (42, 56)], c, .3)
        else:
            F([(10, 50), (14, 30), (38, 12), (54, 14), (52, 24), (30, 40), (24, 56)], c, .3)
        F(rect(14, 52, 50, 58), shade(c, .7))
    elif kind == "glass":                                               # Beta 1.11: pióro w szklanej oprawie
        F(rect(14, 6, 50, 60), "#8a6a3c", .2)
        F(rect(17, 9, 47, 57), "#cfe4ef", .12)
        _feather(out, c, 22, 52, 42, 14, 6.5, 2.5)
        F([(19, 11), (27, 11), (19, 26)], "#ffffff", .02)
    elif kind == "fang":
        F([(22, 6), (42, 6), (40, 20), (32, 58), (24, 20)], "#f2e6c8", .35)
        F(rect(20, 6, 44, 14), "#e7b53e", .3)
    elif kind == "medal":
        F([(20, 4), (30, 4), (34, 22), (24, 22)], "#2e86de")
        F([(34, 4), (44, 4), (40, 22), (30, 22)], "#c0392b")
        F(circle(32, 40, 16, n=8), c, .45)
    elif kind in ("chest", "reliquary"):
        F([(8, 28), (32, 18), (56, 28)], shade(c, 1.1), .2)
        F(rect(8, 28, 56, 56), c, .25)
        F(rect(28, 30, 36, 40), "#e7b53e")
    elif kind == "amber":
        F([(32, 6), (52, 26), (46, 54), (18, 54), (12, 26)], c, .45)
        F([(28, 30), (36, 30), (34, 38)], "#3a2b24", .05)
    elif kind == "scroll":
        F(rect(14, 14, 50, 50), c, .15)
        F(rect(10, 10, 54, 16), shade(c, .8))
        F(rect(10, 48, 54, 54), shade(c, .8))
    elif kind == "flask":
        F(rect(27, 6, 37, 18), "#8a6a4a")
        F(circle(32, 38, 18, n=9), "#cfe4ef", .2)
        F([(16, 40), (48, 40), (44, 52), (20, 52)], c, .3)
    elif kind == "mask":
        F([(12, 14), (52, 14), (50, 38), (32, 58), (14, 38)], c, .35)
        F([(18, 26), (28, 24), (28, 30), (18, 30)], "#141823", .05)
        F([(36, 24), (46, 26), (46, 30), (36, 30)], "#141823", .05)
    elif kind == "heart":
        F([(32, 56), (8, 30), (12, 14), (24, 10), (32, 20), (40, 10), (52, 14), (56, 30)], c, .5)
    elif kind == "moon":
        F(circle(32, 32, 24, n=12), c, .35)
        F(circle(40, 26, 18, n=12), "#141823", .05)
        F([(14, 20), (30, 44), (24, 46)], "#141823", .05)
    elif kind == "wing":
        F([(8, 54), (16, 22), (34, 6), (56, 8), (46, 24), (52, 36), (30, 44)], c, .45)
    else:                                                               # skorupka jaja
        F([(12, 40), (16, 20), (32, 8), (48, 20), (52, 40), (44, 34), (38, 44), (30, 36), (22, 46)], c, .45)


def _special(d, out):
    sid = d["id"]
    if sid == "special_ESSENCE":
        facet(rect(27, 4, 37, 14), "#8a6a4a", out)
        facet([(24, 14), (40, 14), (48, 34), (42, 58), (22, 58), (16, 34)], "#d9c7ff", out, .2)
        facet(circle(32, 42, 12, n=8), "#a65cff", out, .5)
    elif sid == "special_SCROLL":
        facet(rect(12, 14, 52, 50), "#e8dcc0", out, .15)
        facet(rect(8, 8, 56, 16), "#b89a6a", out)
        facet(rect(8, 48, 56, 56), "#b89a6a", out)
        facet(circle(32, 32, 7, n=6), "#a65cff", out, .4)
    elif sid == "special_CHEST":                                         # v3.0 Beta 1.3: skrzynia za kryształy
        facet([(7, 31), (57, 31), (55, 57), (9, 57)], "#8a5a32", out, .25)          # skrzynia
        facet([(7, 31), (11, 15), (53, 15), (57, 31)], "#a8703e", out, .3)          # wieko
        facet(rect(7, 28, 57, 34), "#d6a845", out, .2)                              # okucie
        facet(rect(14, 15, 19, 57), "#c79a3c", out, .15)
        facet(rect(45, 15, 50, 57), "#c79a3c", out, .15)
        facet(rect(27, 25, 37, 41), "#f2c230", out, .2)                             # zamek
        facet(rect(30.5, 31, 33.5, 37), "#3a2a14", out, .05)
        facet(circle(32, 21, 3.2, n=6), "#9be8ff", out, .2)                         # kryształ na wieku
    else:
        egg = [(32 + 18 * math.sin(2 * math.pi * i / 12) * (1 - .12 * math.cos(2 * math.pi * i / 12)),
                34 - 24 * math.cos(2 * math.pi * i / 12)) for i in range(12)]
        facet(egg, "#f3ead7", out, .35)
        rng = random.Random(7)
        for _ in range(5):
            x, y = rng.uniform(22, 42), rng.uniform(22, 50)
            facet(circle(x, y, 2.6, n=5), "#c9a27e", out, .1)


_ICON_CACHE = {}


def icon(def_id):
    """Geometria ikony definicji (pole 64 x 64). Wynik zapamiętany."""
    if def_id in _ICON_CACHE:
        return _ICON_CACHE[def_id]
    d = I.DEFS[def_id]
    out = []
    cat = d["category"]
    if cat == "weapon":
        _weapon(d["cls"], d["palette"], out)
    elif cat == "armor":
        _armor(d["slot"], d["arch"], d["palette"], out)
    elif cat == "offhand":
        _offhand(def_id.split("_")[1], d["palette"], out)
    elif cat == "jewelry":
        _jewel(def_id.split("_")[1], d["slot"], d["palette"], out)
    elif cat == "material":
        _material(d, out)
    elif cat == "treasure":
        _treasure(d, out)
    else:
        _special(d, out)
    _ICON_CACHE[def_id] = out
    return out


# ------------------------------------------------------------------------------------------------
#  PETY (v3.0 Beta 1.4, rozdz. 13.6, 20.3, 20.5): 9 gatunków w polu 64 x 64, profil w prawo, ziemia na y = 59.
#  Części ruchome to osobne grupy (ogon, skrzydło, głowa, oczy, ucho, dym) z punktem obrotu - interfejs dodaje im
#  subtelną animację (mruganie, ruch ogona / skrzydeł), wyłączaną razem z animacjami RPG. Jakość pokazuje ramka.
# ------------------------------------------------------------------------------------------------
def _chain(pts, widths):
    """Ogon / kończyna jako łańcuch wypukłych czworokątów wzdłuż linii środkowej (szerokość w każdym punkcie)."""
    out = []
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        w1, w2 = widths[i] / 2, widths[i + 1] / 2
        out.append([(x1 + nx * w1, y1 + ny * w1), (x2 + nx * w2, y2 + ny * w2), (x2 - nx * w2, y2 - ny * w2),
                    (x1 - nx * w1, y1 - ny * w1)])
    return out


def _pet_eyes(F, pts, col="#1d1a19", hl=True):
    """Oczy (grupa „eyes” - mruganie): (x, y, szerokość, wysokość)."""
    for x, y, w, h in pts:
        F([(x - w / 2, y), (x, y - h / 2), (x + w / 2, y), (x, y + h / 2)], col, .05, "eyes")
        if hl:
            F(circle(x - w * .15, y - h * .15, w * .14, n=4), "#ffffff", .0, "eyes")


def pet(species):
    """Geometria peta: dict(parts=[{"g": grupa, "p": [...], "c": kolor}] w kolejności rysowania, pivots={grupa: [x, y]})."""
    parts, piv = [], {}

    def F(p, c, s=.26, g="body"):
        tmp = []
        facet(p, c, tmp, s)
        parts.extend(dict(g=g, p=a, c=b) for a, b in tmp)

    def chain(pts, widths, c, s=.2, g="tail"):
        for q in _chain(pts, widths):
            F(q, c, s, g)

    if species == "P01":                                   # Kot - rudy, siedzi
        fur, light, dark = "#e8964a", "#f6d6aa", "#b8682c"
        piv.update(tail=[19, 53], head=[38, 31], eyes=[38, 21])
        chain([(19, 53), (12, 50), (8, 43), (8, 36), (11, 31), (14, 30)], [5, 5, 4.6, 4, 3.4, 2.6], fur)
        F([(17, 58), (16, 47), (19, 38), (26, 33), (34, 34), (39, 40), (41, 50), (40, 58)], fur, .3)
        for y in (38, 43, 48):
            F([(18, y), (25, y - 2), (25.5, y - .6), (18.4, y + 1.4)], dark, .05)
        F([(30, 38), (37, 40), (39, 50), (37, 57), (31, 57), (30, 48)], light, .2)
        F([(33, 44), (38.5, 44), (39.5, 57), (34, 57)], shade(fur, .95), .2)
        F([(32.5, 55.5), (40, 55.5), (40.5, 58.5), (32, 58.5)], light, .1)
        F([(18, 55.5), (25, 55.5), (25.5, 58.5), (17.5, 58.5)], light, .1)
        F([(29, 29), (45, 27), (41, 42), (30, 41)], fur, .2)                       # szyja
        F([(32, 31), (43, 30), (39.5, 40), (32.5, 39)], light, .1)
        F([(29.5, 17.5), (31, 6.5), (37.5, 13.5)], fur, .3, "head")
        F([(39, 13.5), (45.5, 6.5), (47, 17.5)], fur, .3, "head")
        F([(31.4, 15.5), (32.2, 9.8), (35.6, 13.6)], "#f2a3a8", .1, "head")
        F([(41, 13.6), (44.4, 9.8), (45.2, 15.5)], "#f2a3a8", .1, "head")
        F([(29, 22), (31, 15), (38, 12), (45, 15), (47.5, 22), (45, 29), (38, 32), (31, 29)], fur, .3, "head")
        F([(34, 12.6), (36.5, 12.2), (36.4, 17), (34.6, 17)], dark, .05, "head")
        F([(39.6, 12.2), (42, 12.6), (41.4, 17), (39.6, 17)], dark, .05, "head")
        F([(33.5, 25), (42.5, 25), (41.5, 29.5), (38, 31), (34.5, 29.5)], light, .15, "head")
        F([(36.8, 24.6), (39.2, 24.6), (38, 26.4)], "#e8707f", .05, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(34.2, 21, 4.2, 3.6), (41.8, 21, 4.2, 3.6)], "#7fc34a")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(34.2, 21, 1.2, 3.2), (41.8, 21, 1.2, 3.2)], "#1d1a19", hl=False)
    elif species == "P02":                                 # Pies - brązowy, siedzi
        fur, light, dark = "#b07a45", "#f1e2c8", "#6e4a2b"
        piv.update(tail=[18, 47], head=[40, 33], eyes=[40, 21], ear=[47, 17])
        chain([(18, 47), (13, 41), (11, 34), (12, 29)], [5, 4.4, 3.6, 2.6], fur)
        F([(17, 58), (16, 48), (20, 40), (27, 36), (35, 37), (40, 44), (41, 58)], fur, .3)
        F([(31, 40), (38, 44), (39.5, 57), (33, 57), (31, 48)], light, .2)
        F([(34, 46), (39, 46), (40, 58), (35, 58)], shade(fur, .95), .2)
        F([(33.5, 56), (40.5, 56), (41, 59), (33, 59)], light, .1)
        F([(17.5, 56), (25, 56), (25.5, 59), (17, 59)], shade(fur, .9), .1)
        F([(31, 28), (47, 27), (41, 44), (30, 42)], fur, .2)                       # szyja
        F([(34, 31), (45, 30), (40, 42), (34, 41)], light, .1)
        F([(32, 24), (33, 16), (40, 13), (47, 16), (48, 24), (46, 30), (40, 32), (34, 30)], fur, .3, "head")
        F([(35, 25), (46, 25), (47, 30), (41.5, 33.5), (36, 30.5)], light, .15, "head")
        F([(39, 24.6), (43.2, 24.6), (41.1, 27.4)], "#2a2220", .05, "head")
        F([(39.8, 30), (42.4, 30), (42, 33.6), (40.2, 33.6)], "#e8707a", .05, "head")
        F([(32.5, 15.5), (28, 18), (27, 28), (30.5, 30), (34, 22)], dark, .2, "head")
        F([(46, 15.5), (51.5, 18.5), (53, 28), (49.5, 30), (46, 22)], dark, .2, "ear")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(36.5, 21, 3.4, 3.4), (43.5, 21, 3.4, 3.4)])
    elif species == "P03":                                 # Koń - kucyk, stoi
        fur, mane, hoof, light = "#9a6235", "#3a2418", "#2b2420", "#c79a6e"
        piv.update(tail=[12, 30], head=[46, 30], eyes=[52, 13])
        chain([(12, 30), (8, 36), (6, 44), (7, 52)], [4, 5, 4.4, 2.6], mane)
        for x in (17, 38):
            F([(x, 40), (x + 4, 40), (x + 4, 57), (x, 57)], shade(fur, .78), .1)
            F([(x - .3, 55.5), (x + 4.3, 55.5), (x + 4.3, 59), (x - .3, 59)], hoof, .05)
        F([(12, 30), (18, 25), (40, 25), (46, 30), (46, 40), (40, 44), (18, 44), (12, 38)], fur, .3)
        for x in (22, 43):
            F([(x, 40), (x + 4, 40), (x + 4, 57), (x, 57)], fur, .2)
            F([(x - .3, 55.5), (x + 4.3, 55.5), (x + 4.3, 59), (x - .3, 59)], hoof, .05)
        F([(40, 28), (45.5, 14), (51.5, 14), (50, 30), (46, 34)], fur, .28, "head")
        F([(45, 13), (49, 8), (55, 9), (60, 18), (59, 23.5), (54, 23.5), (48, 18)], fur, .3, "head")
        F([(54.5, 18), (60, 18), (59.3, 23.5), (54, 23.5)], light, .15, "head")
        F(circle(57.5, 20.5, .9, n=4), mane, .0, "head")
        F([(47.6, 9.5), (48.6, 2.8), (52, 8.4)], fur, .3, "head")
        F([(40.5, 27), (43.5, 12.5), (48.5, 7.6), (47.5, 14), (45.5, 26.5)], mane, .2, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(52, 13.2, 3, 3)])
    elif species == "P04":                                 # Małpa - siedzi, długi ogon
        fur, face, dark = "#7a5236", "#e0b98e", "#4f3422"
        piv.update(tail=[20, 52], head=[37, 31], eyes=[37, 21])
        chain([(20, 52), (13, 51), (8, 46), (8, 40), (12, 37), (15.5, 39), (14.5, 43)], [3.4, 3.2, 3, 2.8, 2.6, 2.2, 1.8], fur)
        F([(20, 57), (19, 46), (23, 38), (30, 35), (37, 38), (40, 47), (39, 57)], fur, .3)
        F([(25.5, 42), (34, 42), (35, 52), (30, 56), (25, 52)], face, .2)
        F([(35, 39.5), (40.5, 41.5), (43, 53), (38.5, 54.5)], shade(fur, .95), .2)
        F(circle(41, 54.5, 2.6, n=6), face, .2)
        F([(21.5, 54), (29.5, 54), (30, 58.5), (21, 58.5)], face, .1)
        F([(31, 54), (39, 54), (40, 58.5), (31, 58.5)], face, .1)
        F([(30, 28), (44, 28), (38, 39), (28, 38)], fur, .2)                       # szyja
        F(circle(28, 21, 4.4, n=7), fur, .3, "head")
        F(circle(46, 21, 4.4, n=7), fur, .3, "head")
        F(circle(28.4, 21, 2.4, n=6), face, .1, "head")
        F(circle(45.6, 21, 2.4, n=6), face, .1, "head")
        F([(28.5, 22), (30, 14), (37, 11), (44, 14), (45.5, 22), (44, 29), (37, 32), (30, 29)], fur, .3, "head")
        F([(31, 18.5), (34.5, 16.2), (37, 18), (39.5, 16.2), (43, 18.5), (43.5, 25), (40, 30), (34, 30), (30.5, 25)], face, .15, "head")
        F(circle(36, 26.2, .55, n=4), dark, .0, "head")
        F(circle(38, 26.2, .55, n=4), dark, .0, "head")
        F([(34.5, 28.2), (39.5, 28.2), (37, 29.4)], dark, .02, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(34.4, 21, 3, 3.2), (39.6, 21, 3, 3.2)])
    elif species == "P05":                                 # Goryl - na kostkach, masywny
        fur, chest, face, dark = "#3b3d44", "#5d6068", "#55575e", "#24252a"
        piv.update(head=[44, 26], eyes=[44.5, 15.5])
        F([(15, 36), (23, 36), (22, 56), (14.5, 56)], shade(fur, .8), .15)
        F([(13.5, 54.5), (23, 54.5), (23.5, 59), (13, 59)], dark, .05)
        F([(14, 46), (16, 34), (24, 24), (36, 22), (46, 28), (48, 40), (44, 48), (20, 50)], fur, .32)
        F([(30, 30), (42, 30), (44, 42), (34, 46), (28, 40)], chest, .2)
        F([(18, 45), (28, 45), (28.5, 57), (17.5, 57)], fur, .2)
        F([(17, 55.5), (29, 55.5), (29.5, 59), (16.5, 59)], dark, .05)
        F([(38, 30), (48, 32), (50, 56), (42, 57.5)], shade(fur, 1.05), .25)
        F([(40.5, 55), (51, 55), (51.5, 59), (40, 59)], dark, .05)
        F([(36, 14), (40, 9), (47, 9), (52, 14), (53, 21), (49, 26.5), (41, 26.5), (36, 21)], fur, .3, "head")
        F([(39, 17), (50, 17), (50.5, 23), (46.5, 26.5), (42, 26.5), (38.5, 23)], face, .15, "head")
        F([(37.5, 13.5), (51.5, 13.5), (51, 17.2), (38, 17.2)], dark, .1, "head")
        F(circle(43, 21.5, .7, n=4), dark, .0, "head")
        F(circle(46, 21.5, .7, n=4), dark, .0, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(42, 15.6, 2.4, 2.2), (47, 15.6, 2.4, 2.2)], "#e8d9b0", hl=False)
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(42, 15.6, 1.1, 1.6), (47, 15.6, 1.1, 1.6)], "#1d1a19", hl=False)
    elif species == "P06":                                 # Niedźwiedź - na czterech łapach
        fur, dark, muzzle = "#7b4f2e", "#4f321d", "#c49a6c"
        piv.update(tail=[11.5, 32], head=[44, 29], eyes=[51, 20])
        F(circle(11.5, 32, 3, n=6), fur, .3, "tail")
        for x in (14, 36):
            F([(x, 42), (x + 6, 42), (x + 6, 58), (x, 58)], shade(fur, .75), .1)
        F([(10, 40), (13, 30), (22, 24), (38, 24), (46, 30), (46, 42), (40, 46), (14, 46)], fur, .32)
        for x in (19, 41):
            F([(x, 42), (x + 7, 42), (x + 7, 57.5), (x, 57.5)], fur, .2)
            F([(x - .3, 56), (x + 7.3, 56), (x + 7.5, 59), (x - .5, 59)], dark, .05)
        F(circle(46, 15.6, 3.6, n=6), fur, .3, "head")
        F(circle(53, 14.2, 3.6, n=6), fur, .3, "head")
        F(circle(46, 15.8, 1.8, n=5), muzzle, .1, "head")
        F(circle(53, 14.4, 1.8, n=5), muzzle, .1, "head")
        F([(42, 22), (46, 16.5), (53, 15.5), (58, 20), (60, 27), (55, 31), (46, 31), (42, 27)], fur, .3, "head")
        F([(52.5, 23), (60, 24), (60.2, 28), (55.5, 31), (52, 28.5)], muzzle, .15, "head")
        F([(57.4, 23.4), (60.4, 23.8), (59.4, 26)], "#2a2220", .05, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(51, 20.5, 2.6, 2.6)])
    elif species == "P07":                                 # Troll - przygarbiony, kły i długie uszy
        skin, dark, cloth, tusk = "#7d9a63", "#55703f", "#7a5a3a", "#efe6cf"
        piv.update(head=[31.5, 26], eyes=[31.5, 13.5])   # Beta 1.10: głowa na osi tułowia (była 2,5 w prawo)
        F([(22, 46), (29, 46), (29.5, 57), (21, 57)], skin, .2)
        F([(33, 46), (40, 46), (41, 57), (33, 57)], skin, .2)
        F([(20, 55.5), (30.5, 55.5), (31, 59), (19.5, 59)], dark, .05)
        F([(32.5, 55.5), (42, 55.5), (42.5, 59), (32, 59)], dark, .05)
        F([(17, 30), (22.5, 30), (20.5, 48), (14, 48)], shade(skin, .9), .2)
        F([(20, 48), (18, 36), (22, 27), (32, 24), (42, 27), (45, 36), (43, 48)], skin, .3)
        F([(25, 34), (38, 34), (40, 44), (32, 47.5), (24, 44)], shade(skin, 1.12), .15)
        F([(19.5, 44.5), (43.5, 44.5), (41.5, 52.5), (22, 52.5)], cloth, .2)
        F([(41, 30), (46.5, 30), (50.5, 46), (44.5, 48)], skin, .22)
        F(circle(47.5, 47.5, 3.2, n=6), skin, .2)
        F([(24.5, 13), (16, 9.5), (24, 18.5)], skin, .25, "head")
        F([(38.5, 13), (47, 9.5), (39, 18.5)], skin, .25, "head")
        F([(23.5, 18), (25.5, 10), (31.5, 7), (37.5, 10), (39.5, 18), (37.5, 24.5), (31.5, 26.5), (25.5, 24.5)], skin, .3, "head")
        F([(26.5, 8.5), (31.5, 5), (36.5, 8.5), (31.5, 9.6)], dark, .1, "head")
        F([(29.5, 14.5), (33.5, 14.5), (34.9, 21), (28.1, 21)], shade(skin, .88), .2, "head")
        F([(27.1, 22), (28.7, 22), (28.1, 18.8)], tusk, .05, "head")
        F([(34.3, 22), (35.9, 22), (34.9, 18.8)], tusk, .05, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(28.1, 13.6, 3, 2.6), (34.9, 13.6, 3, 2.6)], "#f2d45c", hl=False)
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(28.1, 13.6, 1, 1.6), (34.9, 13.6, 1, 1.6)], "#1d1a19", hl=False)
    elif species == "P08":                                 # Gryf - głowa orła, ciało lwa, skrzydła
        body, feather, wing, beak = "#c9a05a", "#f2ece0", "#8a6636", "#f2b43a"
        piv.update(tail=[12, 36], wing=[31, 29], head=[41, 31], eyes=[47, 18])
        chain([(12, 36), (8, 42), (6.5, 48), (8.5, 52)], [3, 2.6, 2.2, 2], body)
        F(circle(8.8, 53, 2.6, n=6), wing, .2, "tail")
        for x in (16, 35):
            F([(x, 42), (x + 4, 42), (x + 4, 57), (x, 57)], shade(body, .78), .1)
        F([(12, 34), (16, 28), (36, 28), (42, 32), (42, 42), (36, 46), (16, 46), (12, 40)], body, .3)
        F([(20, 42), (25, 42), (25, 57), (20, 57)], body, .2)
        F([(19.6, 55.6), (25.4, 55.6), (25.8, 59), (19.2, 59)], shade(body, .7), .05)
        F([(38.5, 40), (42.5, 40), (42.5, 55.5), (39, 55.5)], shade(feather, .86), .2)
        F([(37.5, 55.5), (44.5, 55.5), (45.5, 59), (36.5, 59)], beak, .1)
        F([(37.4, 37), (43, 36.5), (43, 44), (38, 44)], feather, .15)              # pióra na piersi
        F([(36, 30), (38, 20), (44, 14), (51, 15), (54, 21), (50, 27), (42, 33)], feather, .3, "head")
        F([(51, 17), (59.5, 20.5), (55.5, 22.2), (51, 22.6)], beak, .2, "head")
        F([(51.4, 22.6), (55.5, 22.2), (54, 25), (51.2, 24.4)], shade(beak, .8), .1, "head")
        F([(42, 14.6), (40, 9), (45.5, 13.4)], feather, .2, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(47, 18.2, 2.8, 2.8)], "#3a2a14")
        for (x1, y1), (x2, y2), c in (((27, 22), (12.5, 12), shade(wing, .82)), ((29, 18), (16, 6.5), shade(wing, .92)),
                                      ((31.5, 15), (21.5, 2.5), wing), ((34, 13.5), (28, 1.5), shade(wing, 1.1))):
            chain([(x1, y1), ((x1 + x2) / 2, (y1 + y2) / 2 + 1), (x2, y2)], [5, 4.2, 1.6], c, .15, "wing")   # lotki
        F([(27, 30), (25, 21), (29, 14), (37, 12), (42, 17), (40, 25), (35, 30)], wing, .26, "wing")
        F([(28.5, 22), (31, 16.5), (37, 15), (39.5, 19), (35, 21.5)], shade(wing, 1.25), .1, "wing")
    else:                                                  # P09 Smok - czerwony, skrzydła, rogi, ogon z grotem
        body, belly, wing, horn = "#c63d2f", "#f1b35a", "#8e2a22", "#efe1c1"
        piv.update(tail=[16, 47], wing=[30, 31], head=[40, 36], eyes=[49, 16], smoke=[60, 17])
        F([(26.5, 31), (19, 12), (28, 8), (34, 18), (36, 29)], shade(wing, .8), .2, "wing")
        chain([(16, 47), (9, 50), (4.5, 45), (4.5, 39)], [6, 4.6, 3.4, 2.4], body)
        F([(2.2, 39.6), (4.6, 33.4), (7.6, 39)], wing, .2, "tail")
        F([(14, 48), (16, 38), (24, 30), (36, 30), (42, 36), (42, 48), (36, 54), (18, 54)], body, .32)
        F([(30, 34), (38, 36), (40, 48), (35, 53), (29, 50)], belly, .2)
        for y in (39, 43, 47):
            F([(30.5, y), (39, y + .6), (39.2, y + 1.2), (30.4, y + .7)], shade(belly, .82), .02)
        F([(18, 50), (25, 50), (25.5, 57.5), (17, 57.5)], body, .2)
        F([(32, 50), (39, 50), (40, 57.5), (32, 57.5)], body, .2)
        F([(16.5, 56), (26, 56), (26.5, 59), (16, 59)], shade(body, .6), .05)
        F([(31.5, 56), (40.5, 56), (41, 59), (31, 59)], shade(body, .6), .05)
        F([(36, 34), (40, 22), (46, 20), (46, 30), (42, 38)], body, .28, "head")
        F([(40, 18), (44, 12), (52, 12), (58.5, 17.5), (58.5, 22), (50, 24), (42, 24)], body, .3, "head")
        F([(50, 20.4), (58.5, 19.6), (58.5, 22), (50, 24)], belly, .1, "head")
        F([(44.2, 13), (41.5, 3.5), (47, 11.2)], horn, .2, "head")
        F([(48.4, 12.2), (48.8, 2.6), (51.6, 11.6)], horn, .2, "head")
        F(circle(56.6, 17.4, .7, n=4), "#4a1410", .0, "head")
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(49, 16.4, 3, 2.6)], "#f2d45c", hl=False)
        _pet_eyes(lambda p, c, s, g: F(p, c, s, g), [(49, 16.4, .9, 2.2)], "#1d1a19", hl=False)
        F([(25, 33), (10, 15), (19.5, 10.5), (26, 17), (30.5, 8), (37, 14), (34.5, 29)], wing, .28, "wing")
        for a, b in (((25, 31), (13.5, 15.5)), ((27.5, 30), (25.5, 15.5)), ((30, 29.5), (32.5, 13))):
            F([a, b, (b[0] + .9, b[1] + .4), (a[0] + .9, a[1])], shade(wing, .7), .02, "wing")
        F(circle(61, 15.5, 1.6, n=6), "#d9d4cc", .1, "smoke")
        F(circle(62.4, 11.8, 1.2, n=6), "#e8e4de", .1, "smoke")
    return dict(parts=parts, pivots=piv)


_PET_CACHE = {}


def pet_icon(species):
    if species not in _PET_CACHE:
        _PET_CACHE[species] = pet(species)
    return _PET_CACHE[species]


# ------------------------------------------------------------------------------------------------
#  POSTAĆ (rozdz. 2.2 element 12, 20.3-20.5): warstwy w polu 160 x 240
# ------------------------------------------------------------------------------------------------
_OUTFIT_COLORS = [("#c9b48e", "#7a5a3a"), ("#5a6b4a", "#3a2f25"), ("#8a3b2e", "#3a3a40"), ("#4f6b3a", "#5a4632"),
                  ("#3e5a8a", "#2b2b38"), ("#6b4f3a", "#2f2f2f"), ("#4a4f58", "#2a2e35"), ("#9a8f7a", "#5a4b3a"),
                  ("#6a3f8f", "#d9b44a"), ("#1f2b3d", "#c9a04a")]     # Beta 1.9: kolekcjonera, mistrza (z Kolekcji)


CX = 80.0                                                       # oś symetrii postaci (pole 160 x 220)
HAND_R, HAND_L = (50.5, 118.0), (109.5, 118.0)                  # dłoń prawa (po lewej stronie obrazka) i lewa


def _mir(pts):
    """Odbicie lustrzane względem osi postaci (lewa strona ciała z prawej)."""
    return [(2 * CX - x, y) for x, y in pts]


def _both(F, pts, c, s=.24):
    """Ten sam kształt po obu stronach ciała (ręce, nogi, naramienniki, buty)."""
    F(pts, c, s)
    F(_mir(pts), c, s)


# Kształty ciała (v3.0 Beta 1.0.1: głowa mniejsza - ok. 6 długości głowy na wysokość postaci).
HEAD = [(67, 28), (69, 18), (80, 14), (91, 18), (93, 28), (90, 39), (80, 46), (70, 39)]
FACE = [(70.5, 24), (89.5, 24), (90.5, 34), (86, 41), (80, 44), (74, 41), (69.5, 34)]       # owal twarzy pod kapturem
TORSO = [(59, 57), (66, 54), (94, 54), (101, 57), (98, 82), (96, 106), (64, 106), (62, 82)]
ARM = [(55, 55), (64, 60), (60, 86), (56.5, 112), (45, 112), (47, 86), (50, 62)]            # prawa ręka (lewa = odbicie)
LEG = [(63, 106), (79.5, 106), (78.5, 152), (77.5, 196), (67, 196), (65, 152)]               # prawa noga
_ARM_OUT = [(55, 55), (50, 62), (47, 86), (45, 112)]            # zewnętrzna krawędź prawej ręki (z ARM, od barku w dół)
_ARM_IN = [(55, 55), (64, 60), (60, 86), (56.5, 112)]           # wewnętrzna krawędź (od strony tułowia)


def _edge_x(edge, y):
    """x krawędzi ręki na wysokości y (odcinkami liniowo, poza zakresem - skrajny punkt)."""
    if y <= edge[0][1]:
        return edge[0][0]
    for (x0, y0), (x1, y1) in zip(edge, edge[1:]):
        if y0 <= y <= y1:
            return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
    return edge[-1][0]


def _arm_band(y0, y1, pad=0.0, shoulder=False):
    """v3.0 Beta 1.10: pas na prawej ręce od y0 do y1 (rękaw, karwasz) DOKŁADNIE po krawędziach ręki (ARM), poszerzony
    o pad z obu stron - rękaw nie odsłania skóry i nie wystaje poza rękę. shoulder - zaokrąglony bark wchodzący pod
    tułów (tunika i napierśnik rysowane później go przykrywają)."""
    ys = sorted({y0, y1} | {y for _, y in _ARM_OUT + _ARM_IN if y0 < y < y1})
    left = [(_edge_x(_ARM_OUT, y) - pad, y) for y in ys]
    right = [(_edge_x(_ARM_IN, y) + pad, y) for y in reversed(ys)]
    top = []
    if shoulder:                                                 # bark: od wewnętrznej krawędzi (y >= 60) łukiem pod tułów
        right = [p for p in right if p[1] >= 60]
        top = [(66, 57), (62.5, y0 - .6), (57.5, y0 - .9 - pad)]
    return [(round(x, 2), round(y, 2)) for x, y in left + right + top]


def _eyes(out):
    facet(rect(72.5, 28, 76.5, 30.6), "#1d1a19", out, .02)
    facet(rect(83.5, 28, 87.5, 30.6), "#1d1a19", out, .02)


def _hair(style, col, out):
    """Fryzura dopasowana do głowy postaci (HEAD)."""
    if style == 9:                                               # łysy
        return
    F = lambda p, s=.3: facet(p, col, out, s)   # noqa: E731
    top = [(66, 29), (68, 17), (80, 11.5), (92, 17), (94, 29), (91, 23), (80, 20), (69, 23)]
    if style in (0, 2, 3, 4, 5, 6, 7, 10, 11):
        F(top)
    if style == 1:                                               # jeżyk
        F([(66, 28), (67, 17), (71, 18), (73, 10), (77, 15), (81, 8), (84, 15), (88, 10), (90, 18), (93, 17), (94, 28),
           (88, 22), (80, 20), (72, 22)])
    elif style == 2:                                             # grzywka
        F([(67, 26), (71, 19), (89, 19), (93, 26), (88, 28.5), (80, 25), (72, 28.5)])
    elif style == 3:                                             # na bok
        F([(66, 28), (71, 18), (92, 21), (94, 31), (88, 25), (73, 25)])
    elif style == 4:                                             # kucyk
        F([(91, 24), (99, 30), (98, 50), (93, 42)])
    elif style == 5:                                             # długie
        F([(67, 24), (63.5, 56), (70, 58), (70, 34)])
        F(_mir([(67, 24), (63.5, 56), (70, 58), (70, 34)]))
    elif style == 6:                                             # warkocz
        F([(92, 27), (96, 40), (95, 62), (91, 64), (91, 40)])
        for i in range(4):
            F(circle(93.5, 44 + 5.5 * i, 2.6, n=5), .2)
    elif style == 7:                                             # kok
        F(circle(80, 10, 6, n=7))
    elif style == 8:                                             # irokez
        F([(76.5, 5), (83.5, 5), (85, 24), (75, 24)])
    elif style == 10:                                            # loki
        for x, y in ((68, 23), (73, 15), (80, 12), (87, 15), (92, 23), (66.5, 31), (93.5, 31)):
            F(circle(x, y, 5, n=6), .25)
    elif style == 11:                                            # kitka wojownika
        F([(76.5, 12), (83.5, 12), (86, 4), (74, 4)])


# ------------------------------------------------------------------------------------------------
#  ZBROJA NA POSTACI (v3.0 Beta 1.0.1): osobne kształty dopasowane do części ciała - nie rozciągnięte ikony.
#  Archetyp decyduje o kroju (lekka: skóra i tkanina, średnia: łuska i kolczuga, ciężka: płyty), zestaw o kolorach.
# ------------------------------------------------------------------------------------------------
def _wear_helm(arch, pal, skin, out):
    main, second, accent = pal
    F = lambda p, c, s=.26: facet(p, c, out, s)   # noqa: E731
    if arch == "light":                                          # kaptur z maską na dolną część twarzy
        F([(64, 30), (66, 17), (80, 9), (94, 17), (96, 30), (96, 46), (91, 54), (69, 54), (64, 46)], main, .3)
        F(FACE, skin, .2)
        F([(70, 34.5), (90, 34.5), (88.5, 41), (80, 45), (71.5, 41)], second, .18)
        _eyes(out)
    elif arch == "medium":                                       # otwarty hełm z nosalem i osłonami policzków
        F([(65, 26), (67, 16), (80, 10), (93, 16), (95, 26)], main, .34)
        F([(64.6, 22.8), (95.4, 22.8), (95.4, 26.2), (64.6, 26.2)], accent, .1)
        _both(F, [(64.8, 26.2), (70.8, 26.2), (71.2, 42), (66.8, 40)], shade(main, .9), .2)
        F([(78.9, 26), (81.1, 26), (80.9, 36.5), (79.1, 36.5)], shade(main, .75), .1)
        _eyes(out)
    else:                                                        # zamknięty hełm z wizjerem i grzebieniem
        F([(76.5, 10), (83.5, 10), (84.5, 3), (75.5, 3)], accent, .2)
        F([(65, 30), (66, 16), (80, 9), (94, 16), (95, 30), (94, 44), (88, 50), (72, 50), (66, 44)], main, .36)
        F([(67.5, 27), (92.5, 27), (92.5, 30.8), (67.5, 30.8)], "#131418", .02)
        F([(79.2, 10), (80.8, 10), (80.8, 26.5), (79.2, 26.5)], shade(main, .72), .05)
        F([(79.2, 31.3), (80.8, 31.3), (80.8, 48), (79.2, 48)], shade(main, .72), .05)
        for x in (84, 87, 90):
            F(rect(x - .8, 36, x + .8, 40), "#131418", .02)


def _wear_chest(arch, pal, out):
    main, second, accent = pal
    F = lambda p, c, s=.26: facet(p, c, out, s)   # noqa: E731
    body = [(58, 57), (66, 53), (94, 53), (102, 57), (99, 82), (97, 110), (63, 110), (61, 82)]
    # Beta 1.10: rękawy zbroi po krawędziach ręki i szersze od rękawów ubrania (pad), więc ubranie spod nich nie wystaje
    if arch == "light":                                          # kaftan: rękawy do łokci, dekolt, pas
        _both(F, _arm_band(54, 84, .9, shoulder=True), shade(main, .94))
        F(body, main, .26)
        F([(73, 53), (80, 65), (87, 53)], shade(main, .62), .1)
        F(rect(62, 100, 98, 105), accent, .1)
        F(rect(78, 99.5, 82, 105.5), second, .1)
    elif arch == "medium":                                       # łuska: pasy łusek, okrągłe naramienniki
        _both(F, _arm_band(61, 84, .9), shade(main, .9))
        F(body, main, .3)
        for y in (62, 71, 80, 89):
            F([(62.5, y), (97.5, y), (97.2, y + 3.4), (62.8, y + 3.4)], shade(main, .78), .05)
        F(rect(62, 100, 98, 105.5), accent, .1)
        _both(F, circle(56.5, 60, 8.5, 7.5, n=7), second, .32)
    else:                                                        # płyta: napierśnik z grzbietem, fartuch, naramienniki
        _both(F, _arm_band(68, 86.5, 1.0), shade(main, .88))
        F([(60, 56), (100, 56), (99, 80), (94, 104), (66, 104), (61, 80)], main, .4)
        F([(79.2, 57), (80.8, 57), (80.8, 102), (79.2, 102)], shade(main, .72), .05)
        F([(64, 100), (96, 100), (97.5, 113), (62.5, 113)], shade(main, .84), .22)
        F([(64, 106), (96, 106), (96.3, 107.6), (63.7, 107.6)], shade(main, .6), .02)
        _both(F, [(45.5, 57), (61, 51), (67, 57), (64.5, 70), (48.5, 72)], second, .36)
        F(circle(80, 72, 3.2, n=6), accent, .4)


def _wear_gloves(arch, pal, out):
    main, second, accent = pal
    F = lambda p, c, s=.28: facet(p, c, out, s)   # noqa: E731
    hand = [(45, 112), (56.5, 112), (57.3, 118), (54.8, 125.5), (46.3, 125.5), (43.8, 118)]
    if arch == "light":                                          # skórzane rękawice z krótkim mankietem
        _both(F, [(45.6, 102), (57.8, 102), (56.6, 113), (44.8, 113)], main)
        _both(F, hand, shade(main, .95))
        _both(F, [(45, 106.5), (57.3, 106.5), (57.2, 108.5), (44.9, 108.5)], second, .05)
    elif arch == "medium":                                       # karwasze i rękawice z pasem
        _both(F, [(46, 95), (59, 95), (56.8, 113), (44.6, 113)], main)
        _both(F, hand, shade(main, .95))
        _both(F, [(44.8, 112), (56.7, 112), (56.8, 115.5), (44.6, 115.5)], accent, .05)
    else:                                                        # rękawice płytowe z rozszerzonym mankietem i nałokietnikiem
        _both(F, [(44.2, 93), (60.6, 93), (57.4, 113), (43.6, 113)], main, .34)
        _both(F, hand, shade(main, .92), .32)
        _both(F, [(44.6, 112), (56.9, 112), (57, 115.5), (44.4, 115.5)], accent, .05)
        _both(F, circle(53.5, 86, 4.6, n=6), second, .35)


def _wear_legs(arch, pal, out):
    main, second, accent = pal
    F = lambda p, c, s=.26: facet(p, c, out, s)   # noqa: E731
    leg = [(62.5, 110), (79.5, 110), (78.5, 152), (77.8, 190), (66.5, 190), (64.5, 152)]
    _both(F, leg, main, .24)
    F([(62, 105), (98, 105), (97.4, 117), (62.6, 117)], accent if arch == "medium" else second, .2)
    if arch == "light":
        _both(F, rect(64.6, 150, 78.6, 153), shade(main, .78), .05)
    else:
        _both(F, circle(71.5, 152, 5.4, 6.4, n=6), second, .34)
        if arch == "heavy":
            _both(F, [(71, 159), (72.6, 159), (72.6, 186), (71, 186)], shade(main, .7), .05)


def _wear_boots(arch, pal, out):
    main, second, accent = pal
    F = lambda p, c, s=.28: facet(p, c, out, s)   # noqa: E731
    top = 182 if arch == "light" else 172
    _both(F, [(65.6, top), (78.4, top), (78, 200), (80.5, 206), (81, 213.5), (61, 213.5), (62, 206), (66.4, 200)], main)
    if arch == "heavy":
        _both(F, [(62, 204), (80.2, 204), (81, 210), (61, 210)], shade(main, 1.15), .2)
    _both(F, [(61, 210.5), (81, 210.5), (81, 214), (61, 214)], shade(main, .5), .02)
    _both(F, [(65.3, top), (78.7, top), (78.6, top + 5), (65.4, top + 5)], second if arch == "light" else accent, .05)


def _weapon_on_hand(d, out, hx, hy, mirror=False):
    """Broń trzymana w dłoni (prawie pionowo): rękojeść (ok. 32, 50 w polu ikony) w punkcie dłoni.
    v3.0 Beta 1.0.1: mniejsza skala - proporcjonalnie do mniejszej postaci."""
    k = 1.25 if d.get("hands") == 2 else 1.08
    sg = -1 if mirror else 1
    tilt = -0.12 if d["cls"].startswith(("luk", "kusza")) else -0.05
    gx, gy = 32.0, 50.0                                          # punkt chwytu (rękojeść) w polu ikony
    if d["cls"].startswith("luk"):                               # Beta 1.11: majdan w dłoni, strzała od tułowia
        half, bend = _BOW.get(d["cls"], _BOW["luk"])
        gx, gy = rot([(18 + bend, 32.0)], tilt)[0]
        sg = -sg

    def T(p):
        return [(hx + sg * (x - gx) * k, hy + (y - gy) * k) for x, y in p]
    _weapon(d["cls"], d["palette"], out, T, tilt=tilt)


def character(cos, equipped, appearance=None):
    """Warstwy postaci: [{"g": grupa, "p": [...], "c": kolor}] - grupy body, main (broń w prawej ręce), off (lewa
    ręka). cos - wygląd (indeksy z balansu), equipped - {slot: definicja przedmiotu}.
    v3.0 Beta 1.0.1: bez animacji, biżuteria nie jest rysowana na postaci (widać ją w miejscach wyposażenia).
    v3.0 Beta 1.9 (transmog): appearance - {slot: definicja wyglądu} zastępuje TYLKO rysunek zajętego slotu; statystyki
    zawsze liczy się z prawdziwego wyposażenia (RI.char_stats go nie dostaje)."""
    if appearance:
        equipped = dict(equipped, **{s: d for s, d in appearance.items() if d and equipped.get(s)})
    layers = {"body": [], "main": [], "off": []}
    skin = B.SKIN_TONES[int(cos.get("skin", 2)) % len(B.SKIN_TONES)]
    hair = B.HAIR_COLORS[int(cos.get("hairColor", 2)) % len(B.HAIR_COLORS)]
    o1, o2 = _OUTFIT_COLORS[int(cos.get("outfit", 0)) % len(_OUTFIT_COLORS)]
    acc = B.ACCENTS[int(cos.get("accent", 0)) % len(B.ACCENTS)]
    out = layers["body"]
    F = lambda p, c, s=.24: facet(p, c, out, s)   # noqa: E731
    # 1. sylwetka bazowa
    F([(75, 42), (85, 42), (85, 55), (75, 55)], shade(skin, .86), .1)            # szyja
    _both(F, ARM, skin)                                                          # ręce
    _both(F, circle(HAND_R[0], HAND_R[1], 5.6, 6.6, n=6), skin)                  # dłonie
    _both(F, LEG, skin)                                                          # nogi
    F(HEAD, skin, .3)                                                            # głowa
    # 2. domyślne ubranie
    _both(F, _arm_band(54.5, 74, .35, shoulder=True), o1)                       # rękawy (Beta 1.10: po krawędziach ręki)
    F(TORSO[:6] + [(96, 110), (64, 110)] + TORSO[7:], o1, .26)                   # tunika
    F(rect(63, 102, 97, 107), acc, .1)                                           # pas
    F([(63, 107), (97, 107), (95, 152), (93, 194), (82.5, 194), (80.5, 120), (79.5, 120), (77.5, 194), (67, 194),
       (65, 152)], o2, .22)                                                      # spodnie
    _both(F, [(66, 194), (78, 194), (79, 206), (80.5, 212), (62, 212), (63, 206)], "#3a2b22")   # buty domyślne
    # 3-7. zbroja: nogawice, buty, napierśnik, rękawice, hełm (albo fryzura i oczy)
    g = equipped
    if g.get("legs"):
        _wear_legs(g["legs"]["arch"], g["legs"]["palette"], out)
    if g.get("boots"):
        _wear_boots(g["boots"]["arch"], g["boots"]["palette"], out)
    if g.get("chest"):
        _wear_chest(g["chest"]["arch"], g["chest"]["palette"], out)
    if g.get("gloves"):
        _wear_gloves(g["gloves"]["arch"], g["gloves"]["palette"], out)
    if g.get("helm"):
        _wear_helm(g["helm"]["arch"], g["helm"]["palette"], skin, out)
    else:
        _eyes(out)
        _hair(int(cos.get("hair", 0)) % len(B.HAIR_STYLES), hair, out)
    # 8. broń główna, 9. lewa ręka (tarcza na przedramieniu, katalizator w dłoni)
    mw = g.get("mainHand")
    if mw and mw["category"] == "weapon":
        _weapon_on_hand(mw, layers["main"], *HAND_R)
    ow = g.get("offHand")
    if ow:
        lo = layers["off"]
        if ow["category"] == "weapon":
            _weapon_on_hand(ow, lo, *HAND_L, mirror=True)
        elif ow["cls"] == "shield":
            _offhand(ow["id"].split("_")[1], ow["palette"], lo, lambda p: [(91.9 + x * .55, 90.4 + y * .55) for x, y in p])
        else:
            _offhand(ow["id"].split("_")[1], ow["palette"], lo, lambda p: [(96.7 + x * .4, 97.8 + y * .4) for x, y in p])
    return [dict(g=g_, p=p, c=c) for g_, items in layers.items() for p, c in items]
