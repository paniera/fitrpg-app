# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - TRYB DEVELOPERSKI (v3.0 Beta 1.3, prośba użytkownika 03.12.2026). Tylko do testów w becie.

Dwie czynności, każda jako jedno zdarzenie "dev" w dzienniku RPG (fitrpg_rpg_storage):
  - dodanie dowolnego przedmiotu w wybranej ilości i jakości (wyposażenie także z poziomem i losowymi zaklęciami,
    surowce, skarby, esencje, Uranit, zwoje, jajka, skrzynie) albo monet / kryształów,
  - symulacja przejścia dowolnej liczby dungeonów wybranego poziomu jednym dotknięciem: łup liczony TYM SAMYM
    generatorem co prawdziwe dungeony (fitrpg_rpg_economy.make_reward, aktualny balans, także surowce dla założonego
    wyposażenia), ale bez wpisów w historii treningów.
Zdarzenia "dev" nie są związane z historią: nie dają XP, nie zmieniają poziomu, rekordów, odznak, zadań ani
regularności, nie cofają się przy cofaniu wpisów i ich nie blokują. Przedmioty mają pochodzenie „tryb developerski”.
"""
import random
import secrets
from datetime import date

import fitrpg_core as C
import fitrpg_rpg_balans as B
import fitrpg_rpg_economy as E
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R

COINS, CRYSTALS = "dev_COINS", "dev_CRYSTALS"            # pseudo-definicje na liście „Dodaj przedmiot”
PETXP = "dev_PETXP"                                      # v3.0 Beta 1.4: XP aktywnego peta (bez limitu dziennego)


def catalog():
    """Lista do wyboru: monety, kryształy, XP peta i wszystkie definicje gry (id, nazwa, kategoria, jakości, stos /
    sztuki)."""
    out = [dict(id=COINS, name="Monety", cat="currency", qs=[], stack=True, equip=False),
           dict(id=CRYSTALS, name="Kryształy", cat="currency", qs=[], stack=True, equip=False),
           dict(id=PETXP, name="XP aktywnego peta", cat="currency", qs=[], stack=True, equip=False)]
    for d in I.DEFS.values():
        out.append(dict(id=d["id"], name=d["name"], cat=d["category"], qs=list(d["qualities"]), stack=bool(d.get("stack")),
                        equip=I.is_equipment(d), sub=d.get("slot") or d.get("group") or ""))
    return out


def _clamp(v, lo, hi):
    return max(lo, min(hi, int(v)))


def _scroll(rng, q):
    """Zwój z losowym zaklęciem (jak po wyciągnięciu z losowego wyposażenia tej jakości)."""
    did = E.pick_equipment(rng)
    one = E.roll_one_enchant(rng, did, q) or {"e": "E01", "v": I.enchant_range("E01", q)[1][1]}
    return dict(e=one["e"], v=one["v"], srcDef=did, srcQ=q)


def grant(rpg, def_id, q=1, n=1, lvl=0, enchants="none", token=None, now=None, ready=False):
    """Dodanie przedmiotu / surowca / waluty. enchants: "none" albo "random" (wyposażenie: 1-3 losowe zaklęcia jak
    w zaklętym łupie). ready (jajka, Beta 1.4): jajko od razu gotowe do wyklucia. XP peta trafia do aktywnego peta
    (bez limitu dziennego, nic ponad poziom 30). Zwraca (True, zdarzenie) albo (False, powód)."""
    tok = str(token or secrets.token_hex(8))
    at = now or R.now_iso()
    ev = dict(t="dev", kind="grant", id="dv:" + tok, at=at, def_id=def_id, coins=0, crystals=0, mats=[], items=[],
              hatch=[])
    if def_id == COINS:
        ev["coins"] = _clamp(n, 1, B.DEV_MAX_COINS)
    elif def_id == CRYSTALS:
        ev["crystals"] = _clamp(n, 1, B.DEV_MAX_COINS)
    elif def_id == PETXP:
        pid = R.state(rpg)["pet_active"]
        if not pid:
            return False, "Najpierw ustaw aktywnego peta (RPG → Pety)."
        ev["petxp"] = {"pet": pid, "n": _clamp(n, 1, B.DEV_MAX_COUNT)}
    else:
        d = I.DEFS.get(def_id)
        if not d:
            return False, "Nie ma takiego przedmiotu."
        q = int(q)
        if q not in d["qualities"]:
            q = d["qualities"][0]
        n = _clamp(n, 1, B.DEV_MAX_COUNT)
        ev["q"], ev["count"] = q, n          # "count", nie "n": pole "n" to numer kolejny zdarzenia (add_event)
        if d.get("stack"):
            ev["mats"].append({"lot": "lt-" + R.h12("dev", rpg.get("uid", ""), tok), "def": def_id, "q": q, "n": n})
        else:
            rng = random.Random(R.seed_for(rpg.get("uid", ""), "dev:" + tok))
            lvl = _clamp(lvl, 0, B.LEVEL_MAX) if I.is_equipment(d) else 0
            for k in range(n):
                it = {"iid": "it-" + R.h12("dev", rpg.get("uid", ""), tok, k), "def": def_id, "q": q, "lvl": lvl, "ench": []}
                if I.is_equipment(d) and enchants == "random":
                    it["ench"] = E.roll_enchants(rng, def_id, q, 1, True)
                elif def_id == "special_SCROLL":
                    it["scroll"] = _scroll(rng, q)
                elif def_id == "special_EGG":
                    it["egg"] = E._egg(rng, q, ev["id"], at)
                    if ready:                    # cel wyklucia od razu osiągnięty (wkład tego zdarzenia)
                        ev["hatch"].append({"egg": it["iid"], "n": it["egg"]["target"]})
                elif def_id == R.CHEST:
                    it["seed"] = rng.getrandbits(62)
                ev["items"].append(it)
            ev["lvl"], ev["enchants"] = lvl, enchants
            if def_id == "special_EGG":
                ev["ready"] = bool(ready)
    if not R.add_event(rpg, ev):
        return False, "To dodanie zostało już wykonane."
    return True, ev


def _tier_dungeon(tier):
    return next(d for d in C.DUNGEONS if d["tier"] == tier)


def sim_state(st):
    """Stan symulacji (Beta 1.6): cały ekwipunek (cel ulepszania może być niezałożony), wyposażenie, zapas według
    aktywnych odpowiedników i liczniki ochrony przed pechem - aktualizowane po każdym symulowanym dungeonie."""
    import copy
    return dict(items={k: dict(v) for k, v in st["items"].items()}, equipment=dict(st["equipment"]),
                rewards={"_": {"firstEgg": True}}, have=dict(R.stacks(st, canon=True)),
                luck=copy.deepcopy(st.get("luck") or R.new_luck()))


def sim_dungeon(data, rpg, sim, dg, eid, at):
    """Jeden symulowany dungeon: ten sam generator co prawdziwy (make_reward), potem łup dopisany do stanu symulacji
    (zapas, nowe egzemplarze, liczniki listy poszukiwanych i jakości). Nic nie trafia do dziennika."""
    h = dict(eid=eid, date=at[:10], ts=at, dungeon=dg["id"])
    ev = E.make_reward(data, rpg, h, "dungeon", sim)
    for m in ev["mats"]:
        key = (I.canon(m["def"]), int(m["q"]))
        sim["have"][key] = sim["have"].get(key, 0) + int(m["n"])
    for it in ev["items"]:
        sim["items"][it["iid"]] = dict(it, state="inventory")
    R.luck_step(sim["luck"], ev)
    return ev


def simulate(data, rpg, tier, n, token=None, now=None):
    """Symulacja n ukończonych dungeonów poziomu tier (0 Brąz ... 5 Elita): łup każdego dungeonu z make_reward (ziarno
    z identyfikatora symulacji), surowce zsumowane w partie, wyposażenie i jajka jako osobne egzemplarze. Surowiec
    „dla celu / wyposażenia”, lista poszukiwanych i ochrona przed pechem uwzględniają łup poprzednich dungeonów tej samej
    symulacji (Beta 1.6). Gwarantowane pierwsze jajko i postęp wyklucia jajek nie są symulowane.
    Zwraca (True, zdarzenie) albo (False, powód)."""
    tier = _clamp(tier, 0, len(C.TIER_NAMES) - 1)
    n = _clamp(n, 1, B.DEV_MAX_DUNGEONS)
    tok = str(token or secrets.token_hex(8))
    at = now or R.now_iso()
    sim = sim_state(R.state(rpg))
    dg = _tier_dungeon(tier)
    coins, agg, items, gear_n, wish_n = 0, {}, [], 0, 0
    for k in range(n):
        ev = sim_dungeon(data, rpg, sim, dg, f"dev:{tok}:{k}", at)
        coins += int(ev["coins"])
        for m in ev["mats"]:
            key = (m["def"], int(m["q"]))
            agg[key] = agg.get(key, 0) + int(m["n"])
            if m.get("gear"):
                gear_n += int(m["n"])
        items += ev["items"]
        wish_n += sum(1 for it in ev["items"] if it.get("wish"))
    mats = [{"lot": "lt-" + R.h12("dev", rpg.get("uid", ""), tok, k), "def": d_, "q": q, "n": c}
            for k, ((d_, q), c) in enumerate(sorted(agg.items()))]
    ev = dict(t="dev", kind="sim", id="dv:" + tok, at=at, tier=tier, count=n, dungeon=dg["id"], coins=coins, crystals=0,
              mats=mats, items=items, gear=gear_n, wish=wish_n)
    if not R.add_event(rpg, ev):
        return False, "Ta symulacja została już wykonana."
    return True, ev


def summary(ev):
    """Podsumowanie zdarzenia dev do okna wyniku: monety, esencje, Uranit, skarby, surowce wg jakości, wyposażenie wg
    jakości (z liczbą zaklętych), jajka."""
    by_q_mat, by_q_eq, ench, eggs = {}, {}, 0, 0
    ess = ur = tre = 0
    for m in ev.get("mats", []):
        d = I.DEFS[m["def"]]
        if m["def"] == "special_ESSENCE":
            ess += m["n"]
        elif m["def"] == "mat_URANIT":
            ur += m["n"]
        elif d["category"] == "treasure":
            tre += m["n"]
        else:
            by_q_mat[int(m["q"])] = by_q_mat.get(int(m["q"]), 0) + int(m["n"])
    for it in ev.get("items", []):
        if it.get("egg"):
            eggs += 1
        elif I.is_equipment(I.DEFS[it["def"]]):
            by_q_eq[int(it["q"])] = by_q_eq.get(int(it["q"]), 0) + 1
            ench += 1 if it.get("ench") else 0
    legacy = sum(int(m["n"]) for m in ev.get("mats", []) if I.DEFS[m["def"]].get("legacy")) + \
        sum(1 for it in ev.get("items", []) if I.DEFS[it["def"]].get("legacy"))
    return dict(coins=int(ev.get("coins", 0)), crystals=int(ev.get("crystals", 0)), essences=ess, uranit=ur,
                treasures=tre, mats=sum(by_q_mat.values()), mats_q=by_q_mat, equip=sum(by_q_eq.values()),
                equip_q=by_q_eq, enchanted=ench, eggs=eggs, gear=int(ev.get("gear", 0)),
                items=len(ev.get("items", [])), wish=int(ev.get("wish", 0)), legacy=legacy)


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.6 - RAPORT SYMULACJI (rebalans, rozdz. 9): scenariusze profili, wiele ziaren, p10 / mediana / p90
# ------------------------------------------------------------------------------------------------
def pct(values, p):
    """Percentyl p (0-100) z listy (interpolacja liniowa)."""
    v = sorted(values)
    if not v:
        return 0.0
    x = (len(v) - 1) * p / 100.0
    lo = int(x)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (x - lo)


def upgrades_possible(items, have, coins):
    """Ile kolejnych ulepszeń poziomu / jakości dałoby się wykonać z zapasu (kolejno: najtańsze najpierw, zapas i
    monety maleją) - miara „ile z łupu da się zrobić”. Zwraca (liczba ulepszeń, braki do następnego {(surowiec, q): n})."""
    have, coins, its = dict(have), int(coins), [dict(it) for it in items]
    done = 0
    while True:
        best = None
        for it in its:
            c = I.upgrade_cost(it["def"], it["q"], it.get("lvl", 0))
            if not c or c["kind"] == "max":
                continue
            need = {}
            for m, q, n in c["mats"]:
                need[("mat_" + m, int(q))] = need.get(("mat_" + m, int(q)), 0) + int(n)
            if c["uranit"]:
                need[("mat_URANIT", B.URANIT_QUALITY)] = c["uranit"]
            miss = {k: n - have.get(k, 0) for k, n in need.items() if have.get(k, 0) < n}
            cost = sum(need.values())
            if best is None or (not miss, -cost) > (not best[2], -best[3]):
                best = (it, c, miss, cost, need)
        if best is None or best[2] or coins < best[1]["coins"]:
            return done, (best[2] if best else {})
        it, c, _, _, need = best
        for k, n in need.items():
            have[k] -= n
        coins -= c["coins"]
        it["q"], it["lvl"] = c["to"]
        done += 1
