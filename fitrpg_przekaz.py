# -*- coding: utf-8 -*-
"""
FitRPG - przekazanie profilu między telefonami (v2.1): animowany kod QR albo plik.

Przekazywany jest zawsze tylko AKTYWNY profil. Paczka zawiera jego dane, identyfikator profilu (i profili z nim
połączonych) oraz nazwę urządzenia. Odbierający telefon łączy dane z SWOIM aktywnym profilem tym samym silnikiem co
wymiana z komputerem (fitrpg_sync.merge3): bez podwójnych nagród, z przeniesieniem cofnięć.

Znane stany: każdy telefon pamięta dla profilu kilka ostatnich stanów danych wymienionych z innym telefonem (skrót +
dane). Gdy nadawca ma stan, który drugi telefon na pewno zna (odebrany od niego albo potwierdzony przyciskiem
„Odebrano”), paczka zawiera tylko zmiany od tego stanu (łatka) - jeden trening to kilka kodów QR, a nie całe dane.
Bez wspólnego stanu (pierwsze przekazanie) paczka zawiera całe dane.

Kod QR: paczka JSON -> gzip -> Base45 (RFC 9285: znaki trybu alfanumerycznego QR) -> ramki
    "FP1" + id przekazu (4 znaki) + nr ramki (3 cyfry) + liczba ramek (3 cyfry) + fragment + "."
Kropka na końcu chroni fragment kończący się spacją (Base45 używa spacji) przed obcięciem przez czytnik.

Moduł nie zależy od interfejsu: telefon - fitrpg_web.py (Pyodide), testy - test_profile.py.
"""
import copy
import gzip
import json
import math
import re
import secrets
import zlib
from datetime import date, datetime

import fitrpg_core as core
import fitrpg_sync as SY
from fitrpg_qrkod import ALNUM, capacity

# v3.0 Beta: własny znacznik paczki i ramek ("FB3" zamiast "FP1" w 2.3.3) - telefon z 2.3.3 nie odczyta kodów bety
# i odwrotnie, więc dane RPG nie trafią do wersji, która ich nie zna.
# v3.0 (pełna wersja - nazwa wersji bez „Beta”): znacznik i ramki jak w 2.3.3 ("fitrpg-profil", "FP1"), paczka w wersji 2.
# 3.0 przyjmuje paczki z 2.3.3 (wersja 1, dane bez RPG - łączone jak zwykle), a 2.3.3 na paczkę 3.0 odpowiada
# „zaktualizuj FitRPG na tym telefonie” (zamiast łączyć dane, których warstwy RPG nie zna).
BETA = "beta" in core.APP_VERSION_NAME.lower()
FORMAT_STABLE = "fitrpg-profil"    # paczka z 2.3.3 (w becie rozpoznawana tylko po to, by wyjaśnić, że nie pasuje)
FORMAT_BETA = "fitrpg-v3beta-profil"
FORMAT = FORMAT_BETA if BETA else FORMAT_STABLE
VERSION = 1 if BETA else 2
MAX_KNOWN = 5                      # tyle ostatnich stanów profilu pamięta telefon
FRAME_TAG = "FB3" if BETA else "FP1"
FRAME_RE = re.compile(r"^" + FRAME_TAG + r"([0-9A-Z]{4})(\d{3})(\d{3})(.*)\.$", re.S)
HEAD = 13                          # długość nagłówka ramki
FRAME_VER, FRAME_ECL = 15, "L"     # domyślny rozmiar ramki: wersja 15 (77 x 77 modułów), ok. 500 bajtów danych
_IDX = {c: i for i, c in enumerate(ALNUM)}


class TransferError(ValueError):
    """Błąd odczytu paczki z czytelnym komunikatem."""


# --------------------------------------------------------------------------------------
#  BASE45 (RFC 9285)
# --------------------------------------------------------------------------------------
def b45encode(b):
    out = []
    for i in range(0, len(b) - 1, 2):
        e, rest = divmod(b[i] * 256 + b[i + 1], 2025)
        d, c = divmod(rest, 45)
        out += [ALNUM[c], ALNUM[d], ALNUM[e]]
    if len(b) % 2:
        d, c = divmod(b[-1], 45)
        out += [ALNUM[c], ALNUM[d]]
    return "".join(out)


def b45decode(s):
    try:
        v = [_IDX[ch] for ch in s]
    except KeyError:
        raise TransferError("Niepoprawne znaki w kodzie.") from None
    out = bytearray()
    for i in range(0, len(v), 3):
        g = v[i:i + 3]
        if len(g) == 3:
            n = g[0] + g[1] * 45 + g[2] * 2025
            if n > 0xFFFF:
                raise TransferError("Uszkodzony kod.")
            out += bytes(divmod(n, 256))
        elif len(g) == 2:
            n = g[0] + g[1] * 45
            if n > 0xFF:
                raise TransferError("Uszkodzony kod.")
            out.append(n)
        else:
            raise TransferError("Uszkodzony kod.")
    return bytes(out)


# --------------------------------------------------------------------------------------
#  ŁATKA (zmiany względem wspólnego stanu)
# --------------------------------------------------------------------------------------
def same(a, b):
    """Dokładna równość danych JSON (80 i 80.0 to różne wartości - inaczej różniłby się skrót danych)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and all(k in b and same(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def diff(base, new):
    """Łatka zamieniająca base w new (None = bez zmian). Węzły: {"v": wartość}, {"d": {klucz: łatka}, "x": [usunięte]}
    (słownik), {"l": [[od, do] | {"v": element}, ...]} (lista: zakresy elementów bazy i nowe elementy)."""
    if same(base, new):
        return None
    if isinstance(base, dict) and isinstance(new, dict):
        d = {}
        for k, v in new.items():
            if k in base:
                p = diff(base[k], v)
                if p is not None:
                    d[k] = p
            else:
                d[k] = {"v": v}
        node = {"d": d}
        gone = [k for k in base if k not in new]
        if gone:
            node["x"] = gone
        return node
    if isinstance(base, list) and isinstance(new, list) and len(new) >= 4:
        idx = {}
        for i, e in enumerate(base):
            idx.setdefault(SY.canon(e), i)
        ops, run = [], None
        for e in new:
            i = idx.get(SY.canon(e))
            if i is None:
                ops.append({"v": e})
                run = None
            elif run is not None and run[1] + 1 == i:
                run[1] = i
            else:
                run = [i, i]
                ops.append(run)
        return {"l": ops}
    return {"v": new}


def patch(base, p):
    if p is None:
        return copy.deepcopy(base)
    if "v" in p:
        return copy.deepcopy(p["v"])
    if "d" in p:
        if not isinstance(base, dict):
            raise TransferError("Łatka nie pasuje do danych.")
        gone = set(p.get("x", []))
        out = {k: copy.deepcopy(v) for k, v in base.items() if k not in gone and k not in p["d"]}
        for k, sp in p["d"].items():
            out[k] = patch(base.get(k), sp)
        return out
    if "l" in p:
        if not isinstance(base, list):
            raise TransferError("Łatka nie pasuje do danych.")
        out = []
        for op in p["l"]:
            if isinstance(op, list):
                if not 0 <= op[0] <= op[1] < len(base):
                    raise TransferError("Łatka nie pasuje do danych.")
                out.extend(copy.deepcopy(base[op[0]:op[1] + 1]))
            else:
                out.append(copy.deepcopy(op["v"]))
        return out
    raise TransferError("Nieznany fragment łatki.")


# --------------------------------------------------------------------------------------
#  ZNANE STANY PROFILU
# --------------------------------------------------------------------------------------
def known_load(text):
    try:
        k = json.loads(text) if text else []
    except ValueError:
        return []
    return [x for x in k if isinstance(x, dict) and isinstance(x.get("data"), dict) and x.get("d")] \
        if isinstance(k, list) else []


def known_add(known, data, ok, at=None):
    """Dodaje stan (ok=True: drugi telefon na pewno go ma). Zwraca nową listę (najnowszy na końcu)."""
    d = SY.digest(data)
    old = next((x for x in known if x["d"] == d), None)
    out = [x for x in known if x["d"] != d]
    out.append(dict(d=d, at=at or SY.now_iso(), ok=bool(ok or (old and old.get("ok"))), data=copy.deepcopy(data)))
    return out[-MAX_KNOWN:]


def known_confirm(known, d):
    for x in known:
        if x["d"] == d:
            x["ok"] = True
    return known


# --------------------------------------------------------------------------------------
#  PACZKA
# --------------------------------------------------------------------------------------
def _valid_data(d):
    return isinstance(d, dict) and isinstance(d.get("history"), list) and isinstance(d.get("profile"), dict) \
        and int(d.get("version", 0) or 0) <= core.DATA_VERSION


def _empty(d):
    return not d.get("history") and not d.get("profile", {}).get("configured")


def build(data, meta, known, full=False):
    """Paczka z danymi aktywnego profilu. meta: uid, name, links, device, device_name, app.
    Zwraca (paczka, nowa lista znanych stanów) - wysłany stan jest zapamiętany jako niepotwierdzony."""
    dig = SY.digest(data)
    base = None if full else next((k for k in reversed(known) if k.get("ok")), None)
    pkg = dict(f=FORMAT, v=VERSION, uid=str(meta.get("uid") or ""), name=str(meta.get("name") or "")[:60],
               links=[str(x) for x in (meta.get("links") or [])][:50], dev=str(meta.get("device") or "")[:20],
               devn=str(meta.get("device_name") or "Telefon")[:40], at=SY.now_iso(), app=str(meta.get("app") or ""),
               dv=data.get("version"), dig=dig, n=len(data.get("history", [])), xp=int(data.get("total_xp", 0)),
               known=[k["d"] for k in known if k.get("ok")])
    if base is not None:
        pkg["base"] = base["d"]
        pkg["patch"] = diff(base["data"], data)
    else:
        pkg["full"] = data
    return pkg, known_add(known, data, ok=False)


def encode(pkg):
    raw = json.dumps(pkg, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return b45encode(gzip.compress(raw, 9, mtime=0))


def decode(text):
    try:
        raw = gzip.decompress(b45decode(text))
        pkg = json.loads(raw.decode("utf-8"))
    except TransferError:
        raise
    except (OSError, EOFError, ValueError, UnicodeDecodeError, zlib.error):
        raise TransferError("Nie udało się odczytać kodów - zeskanuj je ponownie.") from None
    return check(pkg)


def check(pkg):
    if BETA and isinstance(pkg, dict) and pkg.get("f") == FORMAT_STABLE:
        raise TransferError("To profil z FitRPG 2.3.3 - beta przyjmuje tylko dane z FitRPG 3.0 Beta. Dane z 2.3.3 "
                            "skopiujesz do bety z pliku kopii (Ustawienia → Kopie zapasowe → Importuj kopię z 2.3.3).")
    if not BETA and isinstance(pkg, dict) and pkg.get("f") == FORMAT_BETA:
        raise TransferError("To profil z testowej wersji FitRPG 3.0 Beta - pełna wersja 3.0 przyjmuje dane z wersji 3.0 "
                            "i 2.3.3.")
    if not isinstance(pkg, dict) or pkg.get("f") != FORMAT:
        raise TransferError("To nie są dane profilu FitRPG.")
    if int(pkg.get("v", 0) or 0) > VERSION or int(pkg.get("dv", 0) or 0) > core.DATA_VERSION:
        raise TransferError("Dane pochodzą z nowszej wersji aplikacji - zaktualizuj FitRPG na tym telefonie.")
    if "full" in pkg and not _valid_data(pkg["full"]):
        raise TransferError("Paczka nie zawiera poprawnych danych FitRPG.")
    return pkg


def frame_chunk(ver=FRAME_VER, ecl=FRAME_ECL):
    return capacity(ver, ecl, "alnum") - HEAD - 1


def to_frames(text, ver=FRAME_VER, ecl=FRAME_ECL):
    chunk = frame_chunk(ver, ecl)
    n = max(1, math.ceil(len(text) / chunk))
    if n > 999:
        raise TransferError("Za dużo danych na kody QR - wyślij profil jako plik.")
    tid = "".join(secrets.choice(ALNUM[:36]) for _ in range(4))
    return [f"{FRAME_TAG}{tid}{i + 1:03d}{n:03d}{text[i * chunk:(i + 1) * chunk]}." for i in range(n)]


def parse_frame(s):
    """(id, nr, liczba, fragment) albo None, gdy to nie ramka FitRPG."""
    m = FRAME_RE.match(s or "")
    if not m:
        return None
    i, n = int(m.group(2)), int(m.group(3))
    return (m.group(1), i, n, m.group(4)) if 1 <= i <= n else None


def to_file(pkg):
    return json.dumps(pkg, ensure_ascii=False)


def from_file(text):
    try:
        o = json.loads(text)
    except ValueError:
        return None
    return check(o) if isinstance(o, dict) and o.get("f") in (FORMAT_STABLE, FORMAT_BETA) else None


# --------------------------------------------------------------------------------------
#  ODBIÓR
# --------------------------------------------------------------------------------------
def analyze(pkg, local, known, local_uid="", local_links=()):
    """Co zrobić z odebraną paczką na aktywnym profilu tego telefonu. Zwraca słownik z polem situation:
      same      - dane są już takie same,
      pull      - ten profil nie zmienił się od wspólnego stanu (albo jest pusty): dane z drugiego telefonu,
      nothing   - drugi telefon nie ma nic nowego (ten ma nowsze dane),
      merge     - zmiany na obu telefonach: połączenie,
      choice    - brak wspólnego stanu, a oba profile mają treningi: użytkownik wybiera,
      need_full - paczka zawiera tylko zmiany od stanu, którego ten telefon nie zna.
    Pola R (dane nadawcy) i B (wspólny stan albo None) są dla apply()."""
    links = set(local_links or ())
    linked = pkg.get("uid") in links or (local_uid and local_uid in (pkg.get("links") or [])) or \
        (local_uid and pkg.get("uid") == local_uid)
    info = dict(ok=True, uid=pkg.get("uid"), name=pkg.get("name"), devn=pkg.get("devn"), at=pkg.get("at"),
                n=pkg.get("n"), xp=pkg.get("xp"), delta="patch" in pkg, linked=bool(linked),
                local_n=len(local.get("history", [])), local_xp=int(local.get("total_xp", 0)),
                local_empty=_empty(local), R=None, B=None)
    by_d = {k["d"]: k for k in known}
    if "patch" in pkg:
        bk = by_d.get(pkg.get("base"))
        if bk is None:
            return dict(info, situation="need_full")
        R = patch(bk["data"], pkg["patch"])
        B = bk["data"]
    else:
        R = pkg["full"]
        cands = set(pkg.get("known") or []) | {pkg.get("dig")}
        bk = next((k for k in reversed(known) if k["d"] in cands), None)
        B = bk["data"] if bk else None
    if SY.digest(R) != pkg.get("dig") or not _valid_data(R):
        raise TransferError("Dane nie zgadzają się z sumą kontrolną - zeskanuj kody ponownie.")
    dl, dr = SY.digest(local), pkg["dig"]
    if dl == dr:
        sit = "same"
    elif B is not None and dl == SY.digest(B):
        sit = "pull"
    elif B is not None and dr == SY.digest(B):
        sit = "nothing"
    elif _empty(local):
        sit = "pull"
    elif B is not None:
        sit = "merge"
    else:
        sit = "choice"
    return dict(info, situation=sit, R=R, B=B)


def apply(ana, local, choice, today=None):
    """Wynik odbioru: choice = merge / replace / new. Zwraca (dane, opis). Dla new - dane nowego profilu."""
    R, B = ana["R"], ana["B"]
    if choice == "replace":
        return copy.deepcopy(R), "Dane profilu zastąpione danymi z drugiego telefonu."
    if choice == "new":
        return copy.deepcopy(R), "Zapisano jako nowy profil."
    if choice == "merge":
        if ana["situation"] == "pull":
            return copy.deepcopy(R), "Pobrano zmiany z drugiego telefonu."
        merged, rep = SY.merge3(B, local, R, today or date.today())
        return merged, ("Połączono zmiany z obu telefonów.\n" + SY.merge_summary(rep) +
                        ("" if B is not None else "\nPierwsze połączenie: wpisy z obu telefonów zsumowane.")).strip()
    raise TransferError("Nieznany wybór.")


def stamp():
    return datetime.now().strftime("%Y-%m-%d_%H%M")
