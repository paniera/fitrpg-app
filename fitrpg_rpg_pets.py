# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - PETY (Beta 1.4, specyfikacja v3.0 rozdz. 13, 24.8, 31.1-31.2).

Jajko (zdobywane od Bety 1.0) zbiera postęp swojego celu (powtórzenia / minuty cardio / treningi / dungeony) z treningów
wykonanych po jego zdobyciu. Gdy postęp osiągnie cel, jajko jest „gotowe” - wyklucie to jedno zdarzenie dziennika
(R._apply_pet): jajko znika, powstaje pet tej samej jakości. Gatunek wynika z ziarna zapisanego w jajku przy zdobyciu
(równo z 9 gatunków) - zawsze ten sam, nie da się go przelosować.

Aktywny może być jeden pet (osobny slot, nie zajmuje miejsca wyposażenia). Tylko on:
  - daje premie bojowe: baza gatunku x mnożnik jakości x (1 + 0,01 x poziom), potem globalne capy (char_stats),
  - zdobywa XP peta za nowe treningi (wpis ćwiczenia floor(XP / 20), ukończony dungeon +10, zadanie +3, maks. 50
    dziennie na profil); awans L -> L+1 kosztuje 35 + 7 x L XP, maks. poziom 30. XP jest w partiach z pochodzeniem -
    zużyte na awans blokuje cofnięcie wpisu, niezużyte znika razem z cofniętym wpisem (rozdz. 31.1).
Peta nie da się sprzedać ani zmienić jego jakości. Można nadać mu imię albo usunąć go (nieodwracalnie).
Pety nie wpływają na XP, poziomy postaci, rekordy ani trening.
"""
import math
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_blacksmith as RK
import fitrpg_rpg_katalog as K
import fitrpg_rpg_storage as R

INFO = {p[0]: dict(id=p[0], name=p[1], spec=p[2], desc=p[3]) for p in K.PETS}
rollback = RK.rollback


# ------------------------------------------------------------------------------------------------
#  PREMIE I XP (rozdz. 13.6-13.7)
# ------------------------------------------------------------------------------------------------
def mult(q, lvl):
    return B.PET_QUALITY_MULT[int(q)] * (1 + B.PET_LEVEL_STEP * int(lvl))


def bonuses(species, q, lvl):
    """Premie peta: [(statystyka, wartość)] = baza x mnożnik jakości x mnożnik poziomu (przed globalnymi capami)."""
    m = mult(q, lvl)
    return [(k, round(v * m, 6)) for k, v in B.PET_BONUS[species]]


def xp_for(h, kind):
    """XP peta za zdarzenie (przed dziennym limitem): wpis ćwiczenia, ukończony dungeon, zadanie."""
    if kind == "exercise":
        return int(math.floor(float(h.get("xp", 0) or 0) / B.PET_XP_EXERCISE_DIV))
    if kind == "dungeon":
        return B.PET_XP_DUNGEON
    if kind == "quest":
        return B.PET_XP_QUEST
    return 0


def active(st):
    """Aktywny pet (słownik ze stanu) albo None."""
    pid = st.get("pet_active")
    return st["pets"].get(pid) if pid else None


def stat_pet(st):
    """Aktywny pet w postaci potrzebnej do statystyk postaci (I.char_stats) albo None."""
    p = active(st)
    if not p:
        return None
    return dict(name=p["name"], species=p["species"], spname=INFO[p["species"]]["name"], q=p["q"], lvl=p["lvl"],
                bonus=bonuses(p["species"], p["q"], p["lvl"]))


def egg_ready(it):
    return bool(it.get("egg")) and float(it.get("eggProgress", 0)) >= float(it["egg"]["target"]) - 1e-9


# ------------------------------------------------------------------------------------------------
#  CZYNNOŚCI
# ------------------------------------------------------------------------------------------------
def _commit(rpg, ev, done_msg):
    if not R.add_event(rpg, ev):
        return False, done_msg
    x = next((y for y in R.state(rpg)["pet_events"] if y["id"] == ev["id"]), None)
    if not x or not x["ok"]:                             # nie powinno się zdarzyć (sprawdzone wcześniej) - wycofanie
        rollback(rpg, ev["id"])
        return False, "Nie udało się: " + ((x or {}).get("why") or "nieznany błąd") + "."
    return True, ev


def hatch(rpg, egg_iid, now=None):
    """Wyklucie gotowego jajka (rozdz. 13.5, 31.2). Gdy żaden pet nie jest aktywny, nowy pet staje się aktywny.
    Zwraca (True, zdarzenie) albo (False, powód)."""
    st = R.state(rpg)
    it = st["items"].get(egg_iid)
    if not it or not it.get("egg"):
        return False, "Nie masz tego jajka."
    if it["state"] != "inventory":
        return False, "To jajko zostało już wyklute."
    if not egg_ready(it):
        return False, (f"Jajko nie jest jeszcze gotowe: {fmt_progress(it['eggProgress'])} / {it['egg']['target']}.")
    pid = R.pet_id(egg_iid)
    ev = dict(t="pet", kind="hatch", id="ph:" + egg_iid, egg=egg_iid, pet=pid, q=int(it["q"]),
              species=R.pet_species(it["egg"]), need=R.hatch_need(it, st), at=now or R.now_iso())
    ok, res = _commit(rpg, ev, "To jajko zostało już wyklute.")
    if ok and not R.state(rpg)["pet_active"]:
        set_active(rpg, pid, now)
        ev["activated"] = True
    return ok, res


def set_active(rpg, pid, now=None):
    """Ustawia aktywnego peta (pid) albo zdejmuje go (None). Bez kosztu (rozdz. 13.8)."""
    st = R.state(rpg)
    if pid and (pid not in st["pets"] or st["pets"][pid]["state"] != "ok"):
        return False, "Nie masz tego peta."
    rpg["pet"] = {"id": pid or None, "at": now or R.now_iso()}
    R.touch(rpg)
    return True, None


def rename(rpg, pid, name, token=None, now=None):
    name = R.clean_name(name)
    if not name:
        return False, "Wpisz imię."
    p = R.state(rpg)["pets"].get(pid)
    if not p or p["state"] != "ok":
        return False, "Nie masz tego peta."
    if p["name"] == name:
        return False, "Pet ma już to imię."
    ev = dict(t="pet", kind="rename", id="pn:" + str(token or secrets.token_hex(8)), pet=pid, name=name,
              at=now or R.now_iso())
    return _commit(rpg, ev, "To imię zostało już zapisane.")


def delete(rpg, pid, now=None):
    """Usunięcie peta - nieodwracalne (rozdz. 13.1). Zdarzenie zostaje w dzienniku, więc pet nie wróci przy łączeniu
    ze starszymi danymi z drugiego telefonu."""
    st = R.state(rpg)
    p = st["pets"].get(pid)
    if not p or p["state"] != "ok":
        return False, "Nie masz tego peta."
    ev = dict(t="pet", kind="delete", id="pd:" + pid, pet=pid, at=now or R.now_iso())
    ok, res = _commit(rpg, ev, "Ten pet został już usunięty.")
    if ok and (rpg.get("pet") or {}).get("id") == pid:
        rpg["pet"] = {"id": None, "at": ev["at"]}
        R.touch(rpg)
    return ok, res


def conflicts(rpg):
    flags = rpg.get("flags") or {}
    return [x for x in R.state(rpg)["pet_conflicts"] if not flags.get("ack:" + x["id"])]


# ------------------------------------------------------------------------------------------------
#  OPIS DLA INTERFEJSU
# ------------------------------------------------------------------------------------------------
def fmt_progress(v):
    v = float(v)
    return str(int(v)) if abs(v - round(v)) < 1e-9 else f"{v:.1f}".replace(".", ",")


def level_info(p):
    """Poziom, XP do następnego poziomu i koszt (None przy poziomie maksymalnym)."""
    lvl = int(p["lvl"])
    if lvl >= B.PET_LEVEL_MAX:
        return dict(lvl=lvl, max=True, xp=0, cost=None)
    return dict(lvl=lvl, max=False, xp=int(p.get("xp", 0)), cost=R.pet_level_cost(lvl))


def today_xp(st, day):
    return int(st.get("petxp_day", {}).get(day, 0))


def granted(st, event_id):
    """Ile XP peta faktycznie przyznała nagroda (po limicie dziennym i poziomie 30)."""
    lot = st["lots"].get("px-" + event_id)
    return (lot["pet"], int(lot["amt"])) if lot else (None, 0)


def levels_snapshot(st):
    return {pid: p["lvl"] for pid, p in st["pets"].items()}


def reward_lines(rpg, new, before):
    """Linie do okna nagrody: XP peta z nowych nagród i awanse (before = poziomy przed nagrodami)."""
    st = R.state(rpg)
    got = {}
    for e in new:
        pid, n = granted(st, e["id"])
        if pid:
            got[pid] = got.get(pid, 0) + n
    out = []
    for pid, n in got.items():
        p = st["pets"].get(pid)
        if not p:
            continue
        out.append([f"Pet {p['name']}: +{n} XP peta", "#f6bd47"])
        if p["lvl"] > before.get(pid, p["lvl"]):
            out.append([f"▲ Pet {p['name']} awansował na poziom {p['lvl']}!", "#f6bd47"])
    return out
