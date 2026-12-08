# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - KRYSZTAŁY I SKRZYNIE (specyfikacja v3.0, rozdz. 15, 22.6, 24.7, 31.3-31.4) - v3.0 Beta 1.3.

Kryształy (waluta premium, tylko za regularność - nie da się ich kupić): +5 za dzień treningowy (min. 150 XP z ćwiczeń)
przy premii za regularność x1.20, raz na dzień, od aktywacji RPG. Naliczanie: fitrpg_rpg_economy.sync_rewards
(nagroda "reward" za dzień, partia kryształów "cr-"). Cofnięcie wpisu, przez które dzień przestaje się kwalifikować,
odbiera kryształy - a gdy zostały już wydane na skrzynię, wpis jest nieodwracalny.

Sześć skrzyń Q1-Q6 (Beta 1.6: 15 / 25 / 40 / 60 / 85 / 120 kryształów; wcześniejsze zakupy po 20-480 zostają ważne).
Zakup od razu zużywa kryształy (partie FIFO) i dodaje skrzynię do ekwipunku. Otwarcie to osobna czynność: zawartość
wynika z ziarna zapisanego przy zakupie i jest zapisywana w zdarzeniu otwarcia (id = id skrzyni - tej samej skrzyni nie
da się otworzyć dwa razy). Skrzynia zawsze daje surowce dokładnie swojej jakości (Beta 1.6: Q1 3-5 ... Q6 7-10 szt.,
tylko aktywne surowce) i z szansą 65% dokładnie jeden przedmiot aktywnego wyposażenia (L0, jakość skrzyni, 8% na jedno
zaklęcie). Nigdy esencji, jajka ani peta.
Warstwa RPG nie wpływa na XP ani na trening.
"""
import random
import secrets
from datetime import date

import fitrpg_core as C
import fitrpg_rpg_balans as B
import fitrpg_rpg_blacksmith as RK
import fitrpg_rpg_economy as E
import fitrpg_rpg_storage as R

CHEST = R.CHEST
rollback = RK.rollback                                   # usunięcie zdarzenia po nieudanym zapisie (wspólne z kowalem)


# ------------------------------------------------------------------------------------------------
#  ZAWARTOŚĆ SKRZYNI (rozdz. 15.3)
# ------------------------------------------------------------------------------------------------
def contents(iid, q, seed):
    """Zawartość skrzyni z jej ziarna: (partie surowców, przedmioty). Zawsze ta sama dla tej samej skrzyni."""
    q = int(q)
    rng = random.Random(int(seed) if seed is not None else R.seed_for("chest", iid))
    agg = {}
    for _ in range(rng.randint(*B.CHEST_MAT_COUNT[q])):
        mid = E.pick_material(rng)
        agg[mid] = agg.get(mid, 0) + 1
    mats = [{"lot": "lt-" + R.h12(iid, "m", k), "def": mid, "q": q, "n": n} for k, (mid, n) in enumerate(sorted(agg.items()))]
    items = []
    if rng.random() < B.CHEST_EQUIP_CHANCE:
        did = E.pick_equipment(rng)
        one = E.roll_one_enchant(rng, did, q) if rng.random() < B.CHEST_ENCHANT_CHANCE else None
        items.append({"iid": "it-" + R.h12(iid, "eq"), "def": did, "q": q, "lvl": 0, "ench": [one] if one else []})
    return mats, items


# ------------------------------------------------------------------------------------------------
#  ZAKUP I OTWIERANIE (rozdz. 15.4)
# ------------------------------------------------------------------------------------------------
def owned_chests(st):
    return sorted((it for it in st["items"].values() if it.get("def") == CHEST and it["state"] == "inventory"),
                  key=lambda it: (-int(it["q"]), it.get("at", ""), it["iid"]))


def buy_plan(rpg, q):
    st = R.state(rpg)
    q = int(q)
    if q not in B.CHEST_PRICE:
        return dict(ok=False, why="Nie ma takiej skrzyni.")
    price, have = B.CHEST_PRICE[q], st["crystals"]
    ok = have >= price
    return dict(ok=ok, q=q, price=price, have=have, after=have - price,
                why=None if ok else f"Brakuje kryształów: masz {have}, potrzeba {price}.")


def _commit(rpg, ev, done_msg):
    if not R.add_event(rpg, ev):
        return False, done_msg
    x = next((y for y in R.state(rpg)["chests"] if y["id"] == ev["id"]), None)
    if not x or not x["ok"]:                             # nie powinno się zdarzyć (plan sprawdzał) - wycofanie
        rollback(rpg, ev["id"])
        return False, "Nie udało się: " + ((x or {}).get("why") or "nieznany błąd") + "."
    return True, ev


def buy(rpg, q, token=None, now=None):
    """Zakup skrzyni jakości q za kryształy. Zwraca (True, zdarzenie) albo (False, powód)."""
    p = buy_plan(rpg, q)
    if not p["ok"]:
        return False, p["why"]
    tok = str(token or secrets.token_hex(8))
    ev = dict(t="chest", kind="buy", id="cb:" + tok, q=p["q"], price=p["price"], at=now or R.now_iso(),
              out=dict(iid="it-" + R.h12("chest", rpg.get("uid", ""), tok), q=p["q"], seed=secrets.randbits(62)))
    return _commit(rpg, ev, "Ta skrzynia została już kupiona.")


def open_chest(rpg, iid, now=None):
    """Otwarcie skrzyni: zawartość z ziarna skrzyni zapisana w zdarzeniu (po przerwaniu aplikacji wynik jest odtwarzany
    z zapisu, nie losowany drugi raz). Zwraca (True, zdarzenie) albo (False, powód)."""
    st = R.state(rpg)
    ch = st["items"].get(iid)
    if not ch or ch.get("def") != CHEST:
        return False, "Nie masz tej skrzyni."
    if ch["state"] != "inventory":
        return False, "Ta skrzynia jest już otwarta."
    mats, items = contents(iid, ch["q"], ch.get("seed"))
    ev = dict(t="chest", kind="open", id="co:" + iid, iid=iid, q=int(ch["q"]), mats=mats, items=items,
              at=now or R.now_iso())
    return _commit(rpg, ev, "Ta skrzynia jest już otwarta.")


def conflicts(rpg):
    flags = rpg.get("flags") or {}
    return [x for x in R.state(rpg)["chest_conflicts"] if not flags.get("ack:" + x["id"])]


# ------------------------------------------------------------------------------------------------
#  KRYSZTAŁY - stan dla interfejsu
# ------------------------------------------------------------------------------------------------
def crystal_status(data, rpg, today=None):
    """Kryształy: saldo, dzisiejsza premia za regularność, ile brakuje do x1.20, XP z ćwiczeń dzisiaj, czy dzisiejsze
    kryształy są już przyznane, ostatnie nagrody."""
    today = today or date.today()
    hist = data.get("history", [])
    st = R.state(rpg)
    rg = C.regularity_state(hist, today)
    need_n = int(round((B.CRYSTAL_MIN_MULT - 1.0) / C.REG_STEP))
    xp_today = C.day_exercise_xp(hist).get(today.isoformat(), 0.0)
    days = sorted((e for e in st["rewards"].values() if e.get("stype") == "regularity"), key=lambda e: e.get("day", ""),
                  reverse=True)
    return dict(crystals=st["crystals"], mult=rg["mult"], n=rg["n"], need_n=need_n, missing=max(0, need_n - rg["n"]),
                mult_ok=rg["mult"] >= B.CRYSTAL_MIN_MULT - 1e-9, xp_today=xp_today, xp_need=C.REG_MIN_XP,
                got_today=("day:" + today.isoformat()) in st["rewards"], per_day=B.CRYSTALS_PER_DAY,
                recent=[dict(day=e["day"], n=int(e.get("crystals", 0)), xp=e.get("xp"), mult=e.get("mult"),
                             spent=(st["lots"].get("cr-" + e["id"]) or {}).get("rem", 0) <
                             (st["lots"].get("cr-" + e["id"]) or {}).get("amt", 0)) for e in days[:10]],
                activated=rpg.get("activatedAt", ""))
