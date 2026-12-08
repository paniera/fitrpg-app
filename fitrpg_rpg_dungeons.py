# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - WŁASNE DUNGEONY (v3.0 Beta 1.13, specyfikacja naprawcza rozdz. E; szablony i udostępnianie z Bety 1.11).

Szablon to lekki wpis w rpg["customDungeons"][id] (poza dziennikiem RPG):
    {"id", "n": nazwa, "d": opis, "c": kategoria, "s": [[id ćwiczenia, serie, ilość], ...], "src": "own"/"imp",
     "o": pseudonim autora (opcjonalnie, tylko z importu), "cr": utworzony, "at": zmieniony, "h": skrót treści, "v"}
Usunięcie = tombstone {"id", "del": 1, "at"} - łączenie danych z drugiego telefonu nie przywraca usuniętego szablonu.
Szablon to tylko definicja: bez XP, monet, łupu, poziomu i czasu podanego przez twórcę (import je pomija).

OCENA TRUDNOŚCI (0-100) - zawsze dla AKTUALNEGO profilu, z jego rekordów, nie z XP (E2):
  * zdolność referencyjna ćwiczenia: najlepszy wiarygodny wynik z ostatnich 180 dni (bez wpisów do weryfikacji);
    brak danych = ostrożny wzorzec (wzorzec ćwiczenia x 1,5, etap „szacowany”) - brak rekordu nigdy nie znaczy, że
    ćwiczenie jest łatwe;
  * seria: obciążenie = min(1, ilość / zdolność) (ćwiczenia z ciężarem: powtórzenia względem tego, ile zrobisz przy
    70% swojego 1RM); etap = suma serii z malejącymi wagami 1 / 0,65 / 0,45 / 0,30 / 0,20;
  * kolejne etapy na tę samą partię mięśni: x 1 / 0,85 / 0,70 / 0,60;
  * wynik = 0,55 x objętość + 0,30 x intensywność + 0,15 x czas (czas z katalogu ćwiczeń, serii i przerw - nie z pola
    twórcy), potem x (1 - 0,25 x udział etapów szacowanych). Bez mnożnika za liczbę etapów.
RANGA (E3): progi 20/35/50/78/88 i twarde bramki: Platyna (>= 35 min, >= 4 etapy, >= 3 ćwiczenia, <= 25% szacowanych,
>= 2 partie), Elita (>= 50 min, >= 5 etapów, >= 4 ćwiczenia, <= 10% szacowanych, >= 3 partie, żadna partia > 50%
objętości); < 20 min maks. Złoto, 20-34 min maks. Diament, 35-49 min maks. Platyna; > 25% etapów szacowanych maks.
Złoto; etap szacowany nie podnosi rangi ponad Diament.
NAGRODY (E4, rdzeń dungeon_finish): pełna nagroda za 1 własny dziennie (i razem z wbudowanymi maks. 2), łup wg czasu
przejścia, premia XP x min(1, czas / 35 min) - nigdy wyższa niż za wbudowany dungeon tej rangi.
"""
import base64
import copy
import gzip
import hashlib
import json
import math
import secrets
from datetime import date, timedelta

import fitrpg_core as C
import fitrpg_rpg_balans as B
import fitrpg_rpg_storage as R

PREFIX = "FDG1."                       # kod QR szablonu: FDG1.<base64url(gzip(json))>
FILE_FORMAT = "FITRPG_DUNGEON"


class TemplateError(ValueError):
    """Błąd szablonu z komunikatem dla użytkownika."""


# ------------------------------------------------------------------------------------------------
#  ETAPY: tryb ćwiczenia, jednostki, zakresy, czas
# ------------------------------------------------------------------------------------------------
def _akey(ex):
    return "Ekm" if ex.mode == "E" and ex.dunit == "km" else "Em" if ex.mode == "E" else ex.mode


def unit(ex):
    return {"R": "powt.", "H": "s", "C": "min", "Ekm": "km", "Em": "m", "D": "m"}[_akey(ex)]


def fixed_sets(ex):
    """Cardio minutowe i dystans - zawsze jeden odcinek (dystans i czas), jak we wbudowanych dungeonach."""
    return ex.mode in ("C", "E")


def stage_default(ex):
    lo, hi, amt, sets = B.CDG_AMOUNT[_akey(ex)]
    if ex.mode == "R" and ex.f == 0:
        amt = 8                                           # ćwiczenie z ciężarem - mniej powtórzeń
    return [ex.id, 1 if fixed_sets(ex) else sets, amt]


def clean_stage(raw):
    """[id ćwiczenia, serie, ilość] po sprawdzeniu typów i zakresów (TemplateError z opisem)."""
    try:
        ex_id, sets, amt = int(raw[0]), int(raw[1]), float(raw[2])
    except (TypeError, ValueError, IndexError):
        raise TemplateError("Nieprawidłowy etap.")
    ex = C.EX_BY_ID.get(ex_id)
    if ex is None:
        raise TemplateError(f"Ćwiczenia nr {ex_id} nie ma w bazie tej wersji aplikacji.")
    lo, hi, _, _ = B.CDG_AMOUNT[_akey(ex)]
    if fixed_sets(ex):
        sets = 1
    if not B.CDG_SETS[0] <= sets <= B.CDG_SETS[1]:
        raise TemplateError(f"{ex.name}: liczba serii {B.CDG_SETS[0]}-{B.CDG_SETS[1]}.")
    if not math.isfinite(amt) or not lo <= amt <= hi:
        raise TemplateError(f"{ex.name}: ilość {C.fmt(lo)}-{C.fmt(hi)} {unit(ex)}.")
    amt = round(amt, 1) if _akey(ex) == "Ekm" else int(round(amt))
    if amt <= 0:
        raise TemplateError(f"{ex.name}: etap musi zawierać realną pracę.")
    return [ex.id, sets, amt]


def stage_dict(s):
    return dict(ex=int(s[0]), sets=int(s[1]), amt=s[2])


def stage_seconds(s):
    """Szacowany czas etapu w sekundach z katalogu ćwiczeń (serie, powtórzenia, przerwy, dystans) - nie z pola twórcy."""
    ex, st = C.EX_BY_ID[int(s[0])], stage_dict(s)
    n, a = st["sets"], float(st["amt"])
    if ex.mode == "R":
        return n * (a * 3.0 + 75)
    if ex.mode == "H":
        return n * (a + 60)
    if ex.mode == "C":
        return a * 60 + 60
    if ex.mode == "E":
        return C.dg_stage_time(ex, st) + 60
    return n * (a / (ex.vref or 1.2) + 75)


def minutes(stages):
    return int(round(sum(stage_seconds(s) for s in stages) / 60.0))


# ------------------------------------------------------------------------------------------------
#  SZABLON: walidacja, skrót treści, zapis, usunięcie, kopia
# ------------------------------------------------------------------------------------------------
def _txt(v, n):
    return " ".join(str(v or "").replace("<", "").replace(">", "").split())[:n]


def content_hash(n, d, c, s):
    raw = json.dumps([n, d, c, [list(x) for x in s]], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def clean(t):
    """Szablon po walidacji (E1): (dict n/d/c/s, lista błędów). Błędy do pokazania w kreatorze, bez wyjątków."""
    errs = []
    if not isinstance(t, dict):
        return None, ["Nieprawidłowy szablon."]
    n = _txt(t.get("n"), B.CDG_NAME_MAX)
    d = _txt(t.get("d"), B.CDG_DESC_MAX)
    c = t.get("c") if t.get("c") in B.CDG_CATS else B.CDG_CATS[-1]
    if not n:
        errs.append("Podaj nazwę dungeonu.")
    stages = []
    raw = t.get("s") if isinstance(t.get("s"), list) else []
    for k, s in enumerate(raw[:B.CDG_STAGES[1] + 1]):
        try:
            stages.append(clean_stage(s))
        except TemplateError as e:
            errs.append(f"Etap {k + 1}: {e}")
    if len(raw) < B.CDG_STAGES[0]:
        errs.append(f"Dodaj co najmniej {B.CDG_STAGES[0]} etapy.")
    if len(raw) > B.CDG_STAGES[1]:
        errs.append(f"Najwyżej {B.CDG_STAGES[1]} etapów.")
    for ex_id in sorted({s[0] for s in stages}):
        if sum(1 for s in stages if s[0] == ex_id) > B.CDG_SAME_EX:
            errs.append(f"{C.EX_BY_ID[ex_id].name}: najwyżej {B.CDG_SAME_EX} etapy z tym samym ćwiczeniem.")
    return dict(n=n, d=d, c=c, s=stages), errs


def active(rpg):
    return {k: v for k, v in (rpg.get("customDungeons") or {}).items() if isinstance(v, dict) and not v.get("del")}


def get(rpg, tid):
    t = (rpg.get("customDungeons") or {}).get(str(tid))
    return t if isinstance(t, dict) and not t.get("del") else None


def new_id():
    return "cd" + secrets.token_hex(5)


def edits_today(rpg, today=None):
    """Szablony utworzone albo zmienione dziś (limit E4: 3 dziennie)."""
    day = (today or date.today()).isoformat()
    return sum(1 for t in active(rpg).values() if str(t.get("at", ""))[:10] == day and t.get("src") == "own")


def save(rpg, raw, tid=None, now=None, src="own", owner="", new_tid=None, today=None):
    """Nowy szablon (tid=None; new_tid - id z importu) albo zmiana istniejącego. Zwraca (True, id) albo (False, komunikat)."""
    t, errs = clean(raw)
    if errs:
        return False, errs[0]
    box = rpg.setdefault("customDungeons", {})
    at = now or R.now_iso()
    old = get(rpg, tid) if tid else None
    if tid and old is None:
        return False, "Tego dungeonu już nie ma (usunięty, także na drugim telefonie)."
    if old is None and len(active(rpg)) >= B.CDG_MAX:
        return False, f"Masz już {B.CDG_MAX} własnych dungeonów - usuń któryś, żeby dodać nowy."
    day = (today or date.today()).isoformat()
    if src == "own" and not (old and str(old.get("at", ""))[:10] == day and old.get("src") == "own") \
            and edits_today(rpg, today) >= B.CDG_EDITS_PER_DAY:
        return False, (f"Dziś utworzono albo zmieniono już {B.CDG_EDITS_PER_DAY} własne dungeony - kolejne zmiany "
                       f"jutro.")
    tid = tid or new_tid or new_id()
    rec = dict(id=tid, n=t["n"], d=t["d"], c=t["c"], s=t["s"], src=(old or {}).get("src", src),
               cr=(old or {}).get("cr", at), at=at, h=content_hash(t["n"], t["d"], t["c"], t["s"]), v=B.CDG_VERSION)
    o = (old or {}).get("o") or _txt(owner, 20)
    if o:
        rec["o"] = o
    box[tid] = rec
    R.touch(rpg)
    return True, tid


def delete(rpg, tid, now=None):
    if get(rpg, tid) is None:
        return False, "Tego dungeonu już nie ma."
    rpg["customDungeons"][str(tid)] = dict(id=str(tid), **{"del": 1}, at=now or R.now_iso())
    R.touch(rpg)
    return True, str(tid)


def duplicate(rpg, tid, now=None):
    t = get(rpg, tid)
    if t is None:
        return False, "Tego dungeonu już nie ma."
    name = _txt(t["n"], B.CDG_NAME_MAX - 7) + " (kopia)"
    return save(rpg, dict(n=name, d=t["d"], c=t["c"], s=copy.deepcopy(t["s"])), None, now, "own")


def broken(t):
    """Etapy, których nie da się odtworzyć w tej wersji (ćwiczenie usunięte z bazy) - numery od 1."""
    out = []
    for k, s in enumerate(t.get("s") or []):
        try:
            ok = C.EX_BY_ID.get(int(s[0])) is not None
        except (TypeError, ValueError, IndexError):
            ok = False
        if not ok:
            out.append(k + 1)
    return out


def problems(t):
    """Szablon zapisany wg starszych zasad (np. z Bety 1.11: 8 serii, 3 etapy z tym samym ćwiczeniem) - lista błędów
    (pusta = można wejść). Takiego dungeonu nie da się rozpocząć do czasu poprawienia."""
    miss = broken(t)
    if miss:
        return [f"Etap {', '.join(map(str, miss))}: ćwiczenia nie ma w bazie tej wersji aplikacji."]
    return clean(t)[1]


# ------------------------------------------------------------------------------------------------
#  UDOSTĘPNIANIE: kod QR i plik - tylko definicja (bez historii, XP, poziomu, ekwipunku i danych profilu)
# ------------------------------------------------------------------------------------------------
def package(t):
    p = dict(format=FILE_FORMAT, v=B.CDG_VERSION, id=t["id"], n=t["n"], d=t["d"], c=t["c"], s=t["s"])
    p["h"] = content_hash(t["n"], t["d"], t["c"], t["s"])
    return p


def export_qr(t):
    raw = json.dumps(package(t), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return PREFIX + base64.urlsafe_b64encode(gzip.compress(raw, mtime=0)).decode("ascii").rstrip("=")


def export_file(t):
    return json.dumps(package(t), ensure_ascii=False, indent=1)


def decode(text):
    """Tekst z kodu QR albo z pliku -> paczka (dict). TemplateError przy złym formacie. Bez wykonywania czegokolwiek."""
    s = str(text or "").strip()
    if len(s) > B.CDG_IMPORT_MAX:
        raise TemplateError("Plik albo kod jest za duży jak na szablon dungeonu.")
    try:
        if s.startswith(PREFIX):
            b = s[len(PREFIX):]
            raw = gzip.decompress(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
            if len(raw) > B.CDG_IMPORT_MAX:
                raise TemplateError("Kod jest za duży jak na szablon dungeonu.")
            p = json.loads(raw.decode("utf-8"))
        else:
            p = json.loads(s)
    except TemplateError:
        raise
    except Exception:
        raise TemplateError("To nie jest kod ani plik własnego dungeonu FitRPG.")
    if not isinstance(p, dict) or p.get("format") != FILE_FORMAT:
        raise TemplateError("To nie jest kod ani plik własnego dungeonu FitRPG.")
    if not isinstance(p.get("v"), int) or p["v"] > B.CDG_VERSION:
        raise TemplateError("Szablon pochodzi z nowszej wersji aplikacji - zaktualizuj FitRPG.")
    return p


def import_text(rpg, text, now=None):
    """Import szablonu (kod QR albo plik). Zwraca dict(ok, id, dup, renamed, error). Tylko definicja: poziom, ocena,
    XP, szanse i nagrody z pliku są pomijane (E1, E4) - ocenę liczy zawsze ten telefon dla swojego profilu. Ten sam
    szablon nie jest dublowany; szablon o zajętym id i innej treści dostaje nowe id (nic nie jest nadpisywane)."""
    try:
        p = decode(text)
    except TemplateError as e:
        return dict(ok=False, error=str(e))
    miss = broken(p) if isinstance(p.get("s"), list) else []
    if miss:
        return dict(ok=False, error=f"Szablon wymaga aktualizacji - etap {', '.join(map(str, miss))}: ćwiczenia nie ma "
                                    f"w bazie tej wersji aplikacji.")
    t, errs = clean({k: p.get(k) for k in ("n", "d", "c", "s")})
    if errs:
        return dict(ok=False, error="Szablon jest nieprawidłowy: " + errs[0])
    if p.get("h") and p["h"] != content_hash(t["n"], t["d"], t["c"], t["s"]):
        return dict(ok=False, error="Szablon jest uszkodzony (suma kontrolna się nie zgadza).")
    h = content_hash(t["n"], t["d"], t["c"], t["s"])
    for k, v in active(rpg).items():
        if v.get("h") == h:
            return dict(ok=True, id=k, dup=True)
    tid = str(p.get("id") or "")
    renamed = False
    if not (tid.startswith("cd") and len(tid) <= 16 and tid[2:].isalnum()) or tid in (rpg.get("customDungeons") or {}):
        tid, renamed = None, bool(tid)
    ok, res = save(rpg, t, None, now, "imp", p.get("o", ""), new_tid=tid)
    if not ok:
        return dict(ok=False, error=res)
    return dict(ok=True, id=res, dup=False, renamed=renamed)


# ------------------------------------------------------------------------------------------------
#  OCENA WZGLĘDEM PROFILU (E2, E3)
# ------------------------------------------------------------------------------------------------
def _reliable_hist(data):
    """Wpisy z ostatnich 180 dni bez wpisów do weryfikacji (review / invalid)."""
    import fitrpg_rzetelnosc as REL
    st = REL.analyze(data).get("status", {})
    lim = (date.today() - timedelta(days=B.CDG_RECORD_DAYS)).isoformat()
    return [h for i, h in enumerate(data.get("history", []))
            if h.get("ex") and str(h.get("date", "")) >= lim and st.get(i) not in ("review", "invalid")]


def capacities(data):
    """{id ćwiczenia: zdolność} z wiarygodnej historii: R bez ciężaru - najwięcej powtórzeń w serii; R z ciężarem -
    szacowany 1RM (Epley, serie 1-10 powt.); H - najdłuższe utrzymanie (s); C - najdłuższa sesja (min); E / D - najdłuższy
    odcinek (m)."""
    cap = {}
    for h in _reliable_hist(data):
        ex = C.EX_BY_ID.get(h.get("ex"))
        if ex is None:
            continue
        for s in h.get("sets") or []:
            try:
                reps, kg, t, d = int(s.get("reps", 0) or 0), float(s.get("kg", 0) or 0), float(s.get("t", 0) or 0), \
                    float(s.get("d", 0) or 0)
            except (TypeError, ValueError, AttributeError):
                continue
            if ex.mode == "R":
                if ex.f > 0 and kg <= 0:
                    v, key = float(reps), (ex.id, "bw")
                elif kg > 0 and 1 <= reps <= 10:
                    v, key = kg * (1 + reps / 30.0), (ex.id, "1rm")
                else:
                    continue
            elif ex.mode == "H":
                v, key = t, (ex.id, "t")
            elif ex.mode == "C":
                v, key = t / 60.0, (ex.id, "min")
            else:
                v, key = d, (ex.id, "d")
            if v > cap.get(key, 0.0):
                cap[key] = v
    return cap


def _est_ref(ex):
    """Ostrożny wzorzec przy braku danych (x CDG_EST_CAPACITY) - ćwiczenie wygląda na łatwiejsze, nie trudniejsze."""
    k = B.CDG_EST_CAPACITY
    if ex.mode == "R":
        return k * max(5.0, float(ex.r_ref or 10))
    if ex.mode == "H":
        return k * max(20.0, float(ex.tref or 60))
    if ex.mode == "C":
        return k * 30.0
    if ex.mode == "E":
        return k * max(1000.0, (ex.vref or 2.5) * 1800.0)
    return k * max(20.0, float(ex.dref or 40))


def stage_eval(st, cap):
    """Ocena etapu: (obciążenie etapu, obciążenie pierwszej serii, szacowany?)."""
    ex = C.EX_BY_ID[int(st[0])]
    sets, amt = int(st[1]), float(st[2])
    est = False
    if ex.mode == "R":
        if ex.f > 0:
            ref = cap.get((ex.id, "bw"))
        else:
            ref = C.reps_at(B.CDG_WORK_LOAD) if cap.get((ex.id, "1rm")) else None
        if ref is None:
            ref, est = (_est_ref(ex) if ex.f > 0 else C.reps_at(B.CDG_WORK_LOAD) * B.CDG_EST_CAPACITY), True
        set_load = min(1.0, amt / max(1.0, ref))
    elif ex.mode == "H":
        ref = cap.get((ex.id, "t"))
        ref, est = (ref, False) if ref else (_est_ref(ex), True)
        set_load = min(1.0, amt / max(1.0, ref))
    elif ex.mode == "C":
        ref = cap.get((ex.id, "min"))
        ref, est = (ref, False) if ref else (_est_ref(ex), True)
        set_load = min(1.0, amt / max(1.0, ref))
    else:
        dist = amt * 1000.0 if _akey(ex) == "Ekm" else amt
        ref = cap.get((ex.id, "d"))
        ref, est = (ref, False) if ref else (_est_ref(ex), True)
        set_load = min(1.0, dist / max(1.0, ref))
    w = B.CDG_SET_W
    load = sum(set_load * w[min(i, len(w) - 1)] for i in range(max(1, sets)))
    return load, set_load, est


def evaluate(data, stages):
    """Pełna ocena szablonu dla profilu: wynik 0-100, składniki, czas, udział etapów szacowanych, partie, ranga
    z bramkami i jej uzasadnienie. Nic nie zapisuje."""
    cap = capacities(data)
    seen_g = {}
    vols, firsts, ests, groups = [], [], [], {}
    for s in stages:
        ex = C.EX_BY_ID[int(s[0])]
        load, first, est = stage_eval(s, cap)
        g = ex.primary or max(ex.gw, key=ex.gw.get)
        k = seen_g.get(g, 0)
        seen_g[g] = k + 1
        f = B.CDG_GROUP_FATIGUE[min(k, len(B.CDG_GROUP_FATIGUE) - 1)]
        vols.append(load * f)
        firsts.append(first)
        ests.append(est)
        groups[g] = groups.get(g, 0.0) + load * f
    n = len(stages)
    exp_min = sum(stage_seconds(s) for s in stages) / 60.0
    est_share = sum(ests) / n if n else 1.0

    def score_of(mask):
        v = sum(x for x, m in zip(vols, mask) if m)
        fs = [x for x, m in zip(firsts, mask) if m]
        vol = 100.0 * min(1.0, v / B.CDG_VOLUME_REF)
        inten = 100.0 * (sum(fs) / len(fs)) if fs else 0.0
        dur = 100.0 * min(1.0, exp_min / B.CDG_DURATION_REF_MIN)
        raw = B.CDG_W[0] * vol + B.CDG_W[1] * inten + B.CDG_W[2] * dur
        return raw, vol, inten, dur

    raw, vol, inten, dur = score_of([True] * n)
    final = raw * (1 - B.CDG_EST_PENALTY * est_share)
    tot_v = sum(groups.values()) or 1.0
    share = max(groups.values()) / tot_v if groups else 1.0
    n_ex = len({int(s[0]) for s in stages})
    tier = sum(1 for t in range(1, 6) if final >= B.CDG_TIER_MIN[t])
    why = []
    for t in (5, 4):                                         # twarde bramki Elity i Platyny
        if tier >= t:
            g = B.CDG_GATE[t]
            miss = [x for x, ok in (("min. %d min" % g["min"], exp_min >= g["min"]), ("min. %d etapów" % g["stages"], n >= g["stages"]),
                                     ("min. %d różnych ćwiczeń" % g["ex"], n_ex >= g["ex"]),
                                     ("maks. %d%% etapów szacowanych" % round(g["est"] * 100), est_share <= g["est"] + 1e-9),
                                     ("min. %d partie mięśni" % g["groups"], len(groups) >= g["groups"]),
                                     ("żadna partia ponad %d%% objętości" % round(g["share"] * 100), share <= g["share"] + 1e-9))
                    if not ok]
            if miss:
                why.append(f"{C.TIER_NAMES[t]}: brakuje - " + ", ".join(miss))
                tier = t - 1
    for lim, mx in B.CDG_CAP_BY_MIN:                         # czas z katalogu ogranicza rangę
        if exp_min < lim and tier > mx:
            why.append(f"czas {int(round(exp_min))} min - maks. {C.TIER_NAMES[mx]}")
            tier = mx
    if est_share > 0.25 + 1e-9 and tier > 2:
        why.append("ponad 25% etapów bez Twoich wyników - maks. Złoto")
        tier = 2
    if any(ests) and tier > 3:                               # etap szacowany nie podnosi rangi ponad Diament
        raw2 = score_of([not e for e in ests])[0] * (1 - B.CDG_EST_PENALTY * est_share)
        t2 = sum(1 for t in range(1, 6) if raw2 >= B.CDG_TIER_MIN[t])
        if t2 < tier:
            tier = max(3, t2)
            why.append("etapy szacowane nie podnoszą rangi ponad Diament")
    return dict(score=round(final, 1), raw=round(raw, 1), volume=round(vol, 1), intensity=round(inten, 1),
                duration=round(dur, 1), minutes=int(round(exp_min)), exp_min=round(exp_min, 1), est_share=round(est_share, 3),
                est=[i + 1 for i, e in enumerate(ests) if e], groups=len(groups), top_share=round(share, 3), n_ex=n_ex,
                tier=tier, tname=C.TIER_NAMES[tier], why=why, xp_k=round(min(1.0, exp_min / B.CDG_XP_FULL_MIN), 3))


def personal(data, engine, stages, est=None):
    """Ocena szablonu dla aktualnego profilu + szacunek XP etapów (tylko do pokazania - XP nie wpływa na rangę)."""
    ev = evaluate(data, stages)
    base = C.dg_max_base(data, engine, {"stages": [stage_dict(s) for s in stages]})
    ev.update(base=int(base), xp=int(round(base + base * (C.DG_MULT[ev["tier"]] - 1) * ev["xp_k"])),
              pv=f"{len(data.get('history', []))}:{int(round(data.get('total_xp', 0)))}")
    return ev


def run_def(t, ev):
    """Niezmienna kopia szablonu do wyprawy (snapshot w rdzeniu) - ranga, wynik i skala premii z oceny na starcie."""
    return dict(id="cu:" + t["id"], tid=t["id"], name=t["n"], base=t["n"], cat=t["c"], gear="własny dungeon",
                tier=int(ev["tier"]), stages=[stage_dict(s) for s in t["s"]], score=ev["score"],
                expected_min=ev["exp_min"], est_share=ev["est_share"], xp_k=ev["xp_k"])


def reward_used(data, day):
    """Czy dziś odebrano już pełną nagrodę za własny dungeon (wspólny limit dla wszystkich szablonów)."""
    return C.custom_reward_used(data, day)
