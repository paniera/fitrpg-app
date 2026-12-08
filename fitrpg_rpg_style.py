# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - WYGLĄD: TRANSMOG I NAGRODY KOLEKCJI (v3.0 Beta 1.9, etap P2 specyfikacji wybranych funkcji, rozdz. 11,
12, 16.2-16.3). Wyłącznie prezentacja - nic tutaj nie zmienia statystyk, Mocy bojowej, zestawów, wyposażenia ani XP.

Transmog: rpg["transmog"] = {slot: {"def": id definicji albo None, "at": czas}} - mała mapa poza dziennikiem, łączona
per slot (nowsza zmiana slotu wygrywa, zmiana hełmu nie nadpisuje butów z drugiego telefonu). Wygląd można wybrać z
definicji odkrytych choć raz (dowolna jakość - sprzedaż ani rozłożenie egzemplarza go nie zabiera). Działa tylko na
zajętym slocie i tylko z pasującym rodzajem (hełm na hełm, broń jednoręczna na jednoręczną, tarcza na tarczę...).
RI.char_stats i RS.equipped_map nigdy nie dostają wyglądu - rysuje go tylko fitrpg_rpg_grafika.character(appearance).

Nagrody Kolekcji: kamienie milowe (B.COLLECTION_MILESTONES) liczone z odkryć (st["discovered"], pety: pets_found) -
bez zdarzeń w dzienniku i bez osobnego logu odkryć. Nagrody są tylko kosmetyczne (kolory, ubrania, tło i ramka
podglądu postaci). Zapisywane są tylko wybrane kosmetyki i małe flagi „pokazano okno Nowo odblokowano” (rpg flags
"col:<id>" - łączone jako suma, więc nic nie pokaże się dwa razy).
"""
import math

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_katalog as K
import fitrpg_rpg_storage as R

EXTRA_NAMES = {("hairColor", 12): "Srebrzysty", ("hairColor", 13): "Ognisty", ("accent", 8): "Złoty",
               ("accent", 9): "Lodowy"}
KIND_NAMES = {"bg": "Tło postaci", "frame": "Ramka postaci", "accent": "Kolor akcentu", "hairColor": "Kolor włosów",
              "outfit": "Ubranie"}
LOCKS = {tuple(m[4]): m[0] for m in B.COLLECTION_MILESTONES}      # (pole wyglądu, indeks) -> kamień milowy


# ------------------------------------------------------------------------------------------------
#  TRANSMOG
# ------------------------------------------------------------------------------------------------
def found(d, disc):
    return any((d["id"], q) in disc for q in d["qualities"])


def fits(slot, real, look):
    """Czy wygląd `look` pasuje do slotu z prawdziwym przedmiotem `real` (definicje)."""
    if slot not in B.TRANSMOG_SLOTS or not look or not I.is_equipment(look) or slot not in I.slots_for(look):
        return False
    if real and slot in ("mainHand", "offHand"):
        if real["category"] != look["category"]:
            return False
        if look["category"] == "weapon" and int(look.get("hands", 1)) != int(real.get("hands", 1)):
            return False
        if look["category"] == "offhand" and look.get("cls") != real.get("cls"):
            return False
    return True


def _real_defs(st):
    return {slot: I.DEFS[st["items"][iid]["def"]] for slot, iid in st["equipment"].items() if iid in st["items"]}


def appearance(rpg, st=None):
    """{slot: definicja wyglądu} - tylko zajęte sloty, odkryte definicje i pasujący rodzaj (reszta jest pomijana)."""
    st = st or R.state(rpg)
    real, disc, out = _real_defs(st), st["discovered"], {}
    for slot, v in (rpg.get("transmog") or {}).items():
        d = I.DEFS.get((v or {}).get("def") or "")
        if d and real.get(slot) and d["id"] != real[slot]["id"] and found(d, disc) and fits(slot, real[slot], d):
            out[slot] = d
    return out


def options(rpg, slot, text="", st=None):
    """Wyglądy do wyboru dla slotu: odkryte definicje pasujące do założonego przedmiotu (aktywne i archiwalne)."""
    st = st or R.state(rpg)
    real = _real_defs(st).get(slot)
    ws = [w for w in str(text or "").lower().split() if w]
    out = [d for d in I.DEFS.values() if found(d, st["discovered"]) and fits(slot, real, d)
           and (not real or d["id"] != real["id"]) and all(w in d["name"].lower() for w in ws)]
    return real, sorted(out, key=lambda d: (bool(d.get("legacy")), d["name"]))


def set_look(rpg, slot, def_id, now=None):
    """Ustawia wygląd slotu (def_id puste = jak założony przedmiot). (True, None) albo (False, powód)."""
    if slot not in B.TRANSMOG_SLOTS:
        return False, "Ten slot nie ma wyglądu na postaci (biżuterii nie widać na modelu)."
    st = R.state(rpg)
    if def_id:
        d = I.DEFS.get(def_id)
        real = _real_defs(st).get(slot)
        if not real:
            return False, "Najpierw załóż przedmiot w tym slocie - wygląd zmienia tylko rysunek założonego przedmiotu."
        if not d or not found(d, st["discovered"]):
            return False, "Ten wygląd nie jest jeszcze odkryty - zdobądź taki przedmiot choć raz."
        if not fits(slot, real, d):
            return False, "Ten wygląd nie pasuje do przedmiotu w tym slocie."
    rpg.setdefault("transmog", {})[slot] = {"def": def_id or None, "at": now or R.now_iso()}
    R.touch(rpg)
    return True, None


def clear_all(rpg, now=None):
    at = now or R.now_iso()
    tm = rpg.setdefault("transmog", {})
    for slot in list(tm):
        if (tm[slot] or {}).get("def"):
            tm[slot] = {"def": None, "at": at}
    R.touch(rpg)


# ------------------------------------------------------------------------------------------------
#  KOLEKCJA - KAMIENIE MILOWE I ODBLOKOWANE KOSMETYKI
# ------------------------------------------------------------------------------------------------
def progress(st):
    """Postęp z odkryć: definicje (aktywny katalog, bez petów), warianty jakości, pełne zestawy zbroi, pełne rodziny
    broni (wszystkie aktywne bronie danej klasy), gatunki petów."""
    disc = st["discovered"]
    act = [d for d in I.DEFS.values() if d.get("active", True) and not d.get("legacy")]
    defs_found = sum(1 for d in act if found(d, disc))
    q_all = sum(len(d["qualities"]) for d in act)
    q_found = sum(1 for d in act for q in d["qualities"] if (d["id"], q) in disc)
    sets = [[d for d in act if d["category"] == "armor" and d.get("set") == s] for s in K.ACTIVE_SETS]
    sets_done = sum(1 for s in sets if s and all(found(d, disc) for d in s))
    fam = {}
    for d in act:
        if d["category"] == "weapon":
            fam.setdefault(d["cls"], []).append(d)
    fam_done = sum(1 for v in fam.values() if all(found(d, disc) for d in v))
    pets = len({sp for sp, _ in st.get("pets_found", set())})
    return dict(defs=len(act), defs_found=defs_found, q=q_all, q_found=q_found, sets=len(sets), sets_done=sets_done,
                fams=len(fam), fams_done=fam_done, pets=len(B.PET_SPECIES), pets_found=pets)


def reward_label(kind, idx):
    if kind == "bg":
        return f"{KIND_NAMES[kind]}: {B.HERO_BACKGROUNDS[idx]}"
    if kind == "frame":
        return f"{KIND_NAMES[kind]}: {B.HERO_FRAMES[idx]}"
    if kind == "outfit":
        return f"{KIND_NAMES[kind]}: {B.OUTFITS[idx]}"
    return f"{KIND_NAMES.get(kind, kind)}: {EXTRA_NAMES.get((kind, idx), str(idx + 1))}"


def milestones(rpg, st=None):
    st = st or R.state(rpg)
    p = progress(st)
    out = []
    for mid, kind, thr, name, (rk, ri) in B.COLLECTION_MILESTONES:
        if kind == "defs":
            have, need = p["defs_found"], max(1, math.ceil(thr * p["defs"] - 1e-9))
        elif kind == "quality":
            have, need = p["q_found"], max(1, math.ceil(thr * p["q"] - 1e-9))
        elif kind == "sets":
            have, need = p["sets_done"], thr or p["sets"]
        elif kind == "families":
            have, need = p["fams_done"], thr or p["fams"]
        else:
            have, need = p["pets_found"], p["pets"]
        out.append(dict(id=mid, name=name, have=min(have, need), need=need, done=have >= need, kind=rk, idx=ri,
                        reward=reward_label(rk, ri)))
    return out, p


def done_ids(rpg, st=None):
    return {m["id"] for m in milestones(rpg, st)[0] if m["done"]}


def is_unlocked(kind, idx, done):
    mid = LOCKS.get((kind, int(idx)))
    return mid is None or mid in done


def lock_label(kind, idx):
    """„Kolekcja: …” - wymaganie odblokowania (None, gdy opcja jest dostępna od początku)."""
    mid = LOCKS.get((kind, int(idx)))
    if mid is None:
        return None
    return "Kolekcja: " + next(m[3] for m in B.COLLECTION_MILESTONES if m[0] == mid)


LIMITS = dict(skin=len(B.SKIN_TONES), hairColor=len(B.HAIR_COLORS), hair=len(B.HAIR_STYLES), outfit=len(B.OUTFITS),
              accent=len(B.ACCENTS), bg=len(B.HERO_BACKGROUNDS), frame=len(B.HERO_FRAMES))
DEFAULTS = dict(B.COSMETIC_DEFAULT, **B.COSMETIC_EXTRA)


def effective_cos(rpg, st=None, done=None):
    """Wygląd do rysowania: zapisany wybór, ale opcja nieodblokowana (np. po cofnięciu jedynego odkrycia) albo spoza
    zakresu wraca do domyślnej."""
    done = done if done is not None else done_ids(rpg, st)
    cos = rpg.get("cosmetics") or {}
    out = {}
    for k, dflt in DEFAULTS.items():
        try:
            v = int(cos.get(k, dflt))
        except (TypeError, ValueError):
            v = dflt
        out[k] = v if 0 <= v < LIMITS[k] and is_unlocked(k, v, done) else dflt
    return out


def set_cos(rpg, vals, now=None):
    """Zapis wyglądu postaci: tylko dostępne (odblokowane) opcje. (True, None) albo (False, powód)."""
    done = done_ids(rpg)
    new = {}
    for k in DEFAULTS:
        if k not in vals:
            continue
        v = int(vals[k])
        if not 0 <= v < LIMITS[k]:
            return False, "Nieprawidłowa opcja wyglądu."
        if not is_unlocked(k, v, done):
            return False, f"Ta opcja jest jeszcze zablokowana ({lock_label(k, v)})."
        new[k] = v
    rpg.setdefault("cosmetics", {}).update(new)
    rpg["cosmetics"]["at"] = now or R.now_iso()
    R.touch(rpg)
    return True, None


def new_unlocks(rpg, st=None):
    """Kamienie milowe osiągnięte, a jeszcze niepokazane w oknie „Nowo odblokowano”."""
    flags = rpg.get("flags") or {}
    return [m for m in milestones(rpg, st)[0] if m["done"] and not flags.get("col:" + m["id"])]


def mark_seen(rpg, ids):
    valid = {m[0] for m in B.COLLECTION_MILESTONES}
    fl = rpg.setdefault("flags", {})
    for i in ids:
        if i in valid:
            fl["col:" + i] = 1
    R.touch(rpg)
