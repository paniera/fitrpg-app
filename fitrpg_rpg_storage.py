# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - STAN RPG PROFILU: dziennik zdarzeń, partie (loty), pochodzenie nagród, cofanie, łączenie danych.

Dane RPG są w osobnym obiekcie data["rpg"] - dotychczasowe pola profilu (historia, XP, rekordy...) się nie zmieniają.
Źródłem prawdy jest DZIENNIK ZDARZEŃ (rpg["events"], specyfikacja v3.0 rozdz. 16 i 22):
  reward   - nagroda za zdarzenie treningowe (wpis ćwiczenia, ukończenie dungeonu, zadanie): monety, partie surowców,
             egzemplarze przedmiotów, wkład w wyklucie jajek; id = "rw:" + eid wpisu (idempotencja),
  reverse  - cofnięcie nagrody (wpis cofnięty w historii, nagrody nietknięte),
  sale     - sprzedaż u handlarza (egzemplarz albo część stosu) -> nowa partia monet,
  buy      - zakup u handlarza (monety z partii FIFO) -> egzemplarz albo partia surowca,
  upgrade  - kowal (Beta 1.1): poziom / jakość egzemplarza, przemiana surowca,
  enchant  - zaklinacz (Beta 1.2): przelosowanie zaklęć, wyciągnięcie zaklęcia do zwoju, nałożenie zwoju,
  chest    - skrzynie (Beta 1.3): zakup za kryształy (partie FIFO) i otwarcie (zawartość zapisana w zdarzeniu),
  dev      - tryb developerski (Beta 1.3): przedmioty, surowce, monety i kryształy dodane ręcznie albo łup
             z symulacji dungeonów - bez związku z historią treningów (nie cofają się i nie blokują cofania),
  pet      - pety (Beta 1.4, rozdz. 13): wyklucie jajka (jajko zużyte i nowy pet w jednym zdarzeniu), imię, usunięcie,
  tree     - drzewko umiejętności (Beta 1.5, rozdz. 18): aktywacja węzła (kolejność ma znaczenie), reset za monety,
  duel     - wynik pojedynku (Beta 1.5, rozdz. 19.6): historia walk i nagroda w monetach (limity dzienne pilnuje dziennik),
  craft    - wytworzenie u kowala (Beta 1.9, P2): surowce jakości I i monety (FIFO) -> nowy egzemplarz Q1, poziom 0,
  dismantle- rozłożenie (Beta 1.9, P2): egzemplarz zużyty (stan „consumed”) -> nowe partie surowców jakości przedmiotu.
Kryształy (Beta 1.3) to nagroda "reward" za dzień (src = "day:RRRR-MM-DD", rozdz. 31.3) w osobnej partii "cr-".
XP peta (Beta 1.4, rozdz. 31.1) to pole "petxp" nagrody - partia "px-" przypisana do peta aktywnego w chwili zdarzenia
(limit 50 dziennie, nic ponad poziom 30). Awans peta zużywa partie FIFO od razu, gdy XP wystarcza; zużyta partia
blokuje cofnięcie wpisu. Postęp jajka to wkłady "hatch" nagród; po wykluciu wkłady potrzebne do osiągnięcia celu
blokują cofnięcie swoich wpisów (rozdz. 31.2). Aktywny pet to mały stan rpg["pet"] z czasem zmiany (jak wyposażenie).
Stan (ekwipunek, saldo, partie, odkrycia kolekcji, blokady cofania) jest wyliczany z dziennika - zawsze tak samo, także
po połączeniu danych z dwóch telefonów (suma zdarzeń po id). Wyposażenie postaci i wygląd to małe stany z czasem zmiany
(nowsza zmiana wygrywa przy łączeniu).
Beta 1.6 (rebalans): ulepszenie z polem "alias" zużywa FIFO także archiwalne odpowiedniki surowca (partie zachowują
id i pochodzenie); lista poszukiwanych (rpg["wish"]) i cel ulepszania (rpg["target"]) to małe stany z czasem zmiany;
liczniki ochrony przed pechem wynikają z zapisanych nagród (luck_step) - bez osobnego zapisu.

Moduł nie zmienia XP ani żadnych obliczeń silnika treningowego (fitrpg_core).
"""
import copy
import hashlib
import json
import random
import re
import secrets
from datetime import datetime

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_katalog as K

PET_NAMES = {p[0]: p[1] for p in K.PETS}                 # domyślne imię peta = nazwa gatunku


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def h12(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def after(ts, since):
    """Czy wpis o czasie ts jest od chwili since (aktywacja RPG, start dziennej puli). Ta sama granica wszędzie: wpis
    w tej samej sekundzie co aktywacja liczy się jako nowy. Brak / błędny czas wpisu = wpis sprzed (bez nagród wstecz).
    Porównanie po pierwszych 19 znakach (RRRR-MM-DDTGG:MM:SS)."""
    a = str(ts or "")[:19]
    if len(a) < 19 or a[4] != "-" or a[10] not in "T ":
        return not since
    return a.replace(" ", "T") >= str(since or "")[:19]


def seed_for(uid, src):
    """Ziarno losowania nagrody (rozdz. 22.9): profil RPG + zdarzenie źródłowe + wersja systemu nagród."""
    return int(hashlib.sha256(f"{uid}|{src}|{B.REWARD_SYSTEM_VERSION}".encode("utf-8")).hexdigest()[:16], 16)


# ------------------------------------------------------------------------------------------------
#  STRUKTURA
# ------------------------------------------------------------------------------------------------
def new_rpg(now=None):
    return dict(schema=B.SCHEMA_VERSION, uid=secrets.token_hex(6), activatedAt=now or now_iso(), balance=B.BALANCE_VERSION,
                dailyMatsFrom=now or now_iso(),
                events=[], equipment={}, cosmetics=dict(B.COSMETIC_DEFAULT, at=""), flags={}, merchant={"lastDate": ""},
                conflicts=[], pet={"id": None, "at": ""}, wish={"ids": [], "at": ""}, target={"iid": None, "at": ""})


def ensure(data, now=None):
    """data["rpg"] - tworzony przy pierwszym otwarciu profilu w v3.0 (aktywacja). Stare dane nie dostają nagród
    wstecz: nagradzane są tylko zdarzenia od chwili aktywacji (rozdz. 0 pkt 5-6, 22.11).
    v3.0 Beta 1.6: lista poszukiwanych (wish) i cel ulepszania (target) - jak wyposażenie: nowsza zmiana wygrywa."""
    r = data.get("rpg")
    if not isinstance(r, dict) or not r.get("uid"):
        data["rpg"] = r = new_rpg(now)
    for k, v in (("events", []), ("equipment", {}), ("cosmetics", dict(B.COSMETIC_DEFAULT, at="")), ("flags", {}),
                 ("merchant", {"lastDate": ""}), ("conflicts", []), ("pet", {"id": None, "at": ""}),
                 ("wish", {"ids": [], "at": ""}), ("target", {"iid": None, "at": ""}),
                 ("itemMeta", {}), ("builds", {}),            # Beta 1.8: ulubione / blokady, buildy
                 ("transmog", {}),                            # Beta 1.9: wygląd wyposażenia {slot: {"def", "at"}}
                 ("customDungeons", {})):                     # Beta 1.11: własne dungeony {id: szablon / tombstone}
        r.setdefault(k, copy.deepcopy(v))
    # Beta 1.13 (migracja idempotentna): dzienna pula surowców liczy wpisy od pierwszego uruchomienia 1.13 (bez nagród
    # wstecz); numer schematu danych RPG
    if not r.get("dailyMatsFrom"):
        r["dailyMatsFrom"] = now or now_iso()
    if int(r.get("schema", 1) or 1) < B.SCHEMA_VERSION:
        r["schema"] = B.SCHEMA_VERSION
    return r


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.8: ULUBIONE I BLOKADA PRZEDMIOTÓW (specyfikacja wybranych funkcji, rozdz. 4)
#  Mała mapa poza dziennikiem (bez zdarzenia za każde kliknięcie): rpg["itemMeta"][iid] = {"f": 0/1, "fa": czas,
#  "l": 0/1, "la": czas}. Łączenie danych: osobno każde pole - nowsza zmiana wygrywa (gwiazdka z telefonu nie kasuje
#  kłódki z drugiego). Ulubiony nic nie blokuje; zablokowanego nie da się sprzedać ani zniszczyć (wyciągnięcie
#  zaklęcia), ale można go zakładać, ulepszać i zaklinać. Sprawdza to zawsze rdzeń, nie interfejs.
# ------------------------------------------------------------------------------------------------
def meta(rpg, iid):
    m = (rpg.get("itemMeta") or {}).get(iid) or {}
    return dict(fav=bool(m.get("f")), lock=bool(m.get("l")))


def is_locked(rpg, iid):
    return meta(rpg, iid)["lock"]


def set_meta(rpg, iid, field, value, now=None):
    """field: "fav" albo "lock". Tylko istniejące egzemplarze (bez stosów surowców)."""
    if field not in ("fav", "lock"):
        return False, "Nieznana flaga."
    it = state(rpg)["items"].get(iid)
    if not it or it["state"] not in ("inventory", "equipped"):
        return False, "Nie masz tego przedmiotu."
    k = "f" if field == "fav" else "l"
    m = rpg.setdefault("itemMeta", {}).setdefault(iid, {})
    m[k], m[k + "a"] = 1 if value else 0, now or now_iso()
    touch(rpg)
    return True, None


def _merge_meta(lm, rm):
    """Łączenie itemMeta: per egzemplarz i per pole, nowszy czas wygrywa."""
    out = copy.deepcopy(rm or {})
    for iid, m in (lm or {}).items():
        o = out.setdefault(iid, {})
        for k in ("f", "l"):
            if k in m and m.get(k + "a", "") > o.get(k + "a", ""):
                o[k], o[k + "a"] = m[k], m[k + "a"]
    return out


# ------------------------------------------------------------------------------------------------
#  STAN WYLICZANY Z DZIENNIKA
# ------------------------------------------------------------------------------------------------
_CACHE = {}
_REV = {}                    # licznik zmian stanu poza danymi (nie trafia do zapisu - nie zmienia skrótu danych)


def _ev_key(e):
    """Kolejność przyczynowa: czas zdarzenia (nigdy nie cofa się na jednym urządzeniu - add_event) i numer kolejny."""
    return (e.get("at", ""), int(e.get("n", 0) or 0))


CACHE_PROFILES = 3          # v3.0 Beta 1.7: stan zapamiętany dla maks. 3 profili (LRU, tylko w pamięci RAM)


def version(rpg):
    """Wersja stanu RPG (Beta 1.7): zmienia się przy każdym nowym zdarzeniu i każdej zmianie poza dziennikiem
    (touch: wyposażenie, cel, lista poszukiwanych, pet, handlarz, łączenie danych). Klucz pamięci podręcznych - ulotny,
    nie trafia do zapisu."""
    ev = rpg.get("events", [])
    return (id(rpg), rpg.get("uid", ""), len(ev), ev[-1]["id"] if ev else "", _REV.get(id(rpg), 0))


def state(rpg):
    """Stan z dziennika: egzemplarze, partie, saldo, odkrycia, blokady. Wynik zapamiętany do kolejnej zmiany
    (Beta 1.7: dla kilku profili naraz; wpis trzyma obiekt profilu, więc jego id nie może zostać użyte ponownie)."""
    key = version(rpg)
    c = _CACHE.get(id(rpg))
    if c and c[0] == key:
        _CACHE[id(rpg)] = _CACHE.pop(id(rpg))            # ostatnio używany na koniec (LRU)
        return c[1]
    st = _rebuild(rpg)
    _CACHE.pop(id(rpg), None)
    while len(_CACHE) >= CACHE_PROFILES:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[id(rpg)] = (key, st, rpg)
    return st


def touch(rpg):
    _REV[id(rpg)] = _REV.get(id(rpg), 0) + 1


def _intact(e, items, lots):
    """Czy nagroda jest jeszcze w pierwotnej postaci w danej chwili przebiegu dziennika."""
    for k in ("cn-", "cr-", "px-"):
        lot = lots.get(k + e["id"])
        if lot and lot["rem"] < lot["amt"]:
            return False
    for m in e.get("mats", []):
        l = lots.get(m["lot"])
        if l and l["rem"] < l["amt"]:
            return False
    for it in e.get("items", []):
        cur = items.get(it["iid"])
        if cur and (cur["state"] != "inventory" or cur.get("hist") or cur.get("hatched")):
            return False
    return True


def _rebuild(rpg):
    """Stan z dziennika, zdarzenie po zdarzeniu w kolejności (czas, numer).
    v3.0 Beta 1.1: cofnięcie nagrody działa w chwili, w której zostało zapisane, i tylko gdy nagroda jest wtedy
    nienaruszona, a żadne zdarzenie (także z drugiego telefonu) nie sprzedało ani nie ulepszyło jej przedmiotu -
    sprzedaż i ulepszenie mają pierwszeństwo przed cofnięciem z drugiego urządzenia (rozdz. 16.9, 22.10).
    Ulepszenia u kowala są stosowane tylko, gdy przedmiot jest wtedy w stanie „sprzed” ulepszenia i wszystkie
    składniki są dostępne - inaczej trafiają do konfliktów (składniki nie są zużyte)."""
    items, lots, rewards, reversed_, discovered = {}, _Lots(), {}, set(), set()
    debt, sales, buys, upgrades, enchants, rev_conf, chests, devs = 0, [], [], [], [], [], [], []
    pets, pet_evs, pets_found, egg_c, daypx = {}, [], set(), {}, {}         # v3.0 Beta 1.4
    tree, tree_evs, duels, dday = {"on": [], "resets": 0}, [], [], {}        # v3.0 Beta 1.5
    events = sorted(rpg.get("events", []), key=_ev_key)
    used_iids = {x for e in events if e.get("t") in ("sale", "upgrade", "enchant", "chest", "pet", "dismantle")
                 for x in (e.get("iid"), e.get("scroll"), e.get("egg")) if isinstance(x, str) and x}
    crafts, dismantles = [], []                          # v3.0 Beta 1.9 (P2)
    used_iids |= {x.get("iid") for e in events if e.get("t") == "sale" for x in e.get("batch") or [] if x.get("iid")}
    hatch_need = {}                                      # jajko -> wpisy, które telefon wyklucia uznał za potrzebne
    for e in events:
        if e.get("t") == "pet" and e.get("kind") == "hatch":
            hatch_need.setdefault(e.get("egg"), set()).update(x for x in (e.get("need") or []) if isinstance(x, str))
    for o, e in enumerate(events):
        t = e.get("t")
        if t == "reward":
            if e["src"] in rewards:                     # ta sama nagroda drugi raz (nie powinno się zdarzyć)
                continue
            rewards[e["src"]] = e
            _grant(e, e["src"], o, items, lots, discovered)
            _egg_add(e, e["src"], o, egg_c)
            _petxp(e, e["src"], o, lots, pets, daypx)
        elif t == "dev":                                 # v3.0 Beta 1.3: tryb developerski (bez związku z historią)
            _grant(e, e["id"], o, items, lots, discovered, dev=True)
            _egg_add(e, e["id"], o, egg_c)
            _petxp(e, e["id"], o, lots, pets, daypx, dev=True)
            devs.append(e)
        elif t == "chest":                               # v3.0 Beta 1.3: zakup / otwarcie skrzyni
            ok, why = _apply_chest(e, o, items, lots, discovered)
            chests.append(dict(e, ok=ok, why=why))
        elif t == "pet":                                 # v3.0 Beta 1.4: wyklucie, imię, usunięcie peta
            ok, why = _apply_pet(e, items, pets, egg_c, pets_found)
            pet_evs.append(dict(e, ok=ok, why=why))
        elif t == "tree":                                # v3.0 Beta 1.5: drzewko umiejętności
            ok, why = _apply_tree(e, lots, debt, tree)
            tree_evs.append(dict(e, ok=ok, why=why))
        elif t == "duel":                                # v3.0 Beta 1.5: wynik pojedynku
            _apply_duel(e, o, lots, duels, dday)
        elif t == "reverse":
            src = next((s for s, r in rewards.items() if r["id"] == e.get("ref")), None)
            if src is None:
                continue
            r = rewards[src]
            if any(it["iid"] in used_iids for it in r.get("items", [])) or not _intact(r, items, lots) or \
                    _hatch_blocks(r, src, items, hatch_need):
                rev_conf.append(dict(src=src, why="nagroda została już użyta na drugim urządzeniu", at=e.get("at", "")))
                continue
            reversed_.add(e.get("ref"))
            del rewards[src]
            lots.pop("cn-" + r["id"], None)
            lots.pop("cr-" + r["id"], None)
            lots.pop("px-" + r["id"], None)
            for m in r.get("mats", []):
                lots.pop(m["lot"], None)
            for it in r.get("items", []):
                items.pop(it["iid"], None)
            for hc in r.get("hatch", []):                # wkład w jajko znika razem z wpisem (rozdz. 31.2)
                egg_c[hc["egg"]] = [x for x in egg_c.get(hc["egg"], []) if x[0] != src]
        elif t == "upgrade":
            ok, why = _apply_upgrade(e, o, items, lots, debt, discovered)
            upgrades.append(dict(e, ok=ok, why=why))
        elif t == "enchant":
            ok, why = _apply_enchant(e, o, items, lots, debt, discovered)
            enchants.append(dict(e, ok=ok, why=why))
        elif t == "craft":                               # v3.0 Beta 1.9 (P2): wytworzenie
            ok, why = _apply_craft(e, o, items, lots, debt, discovered)
            crafts.append(dict(e, ok=ok, why=why))
        elif t == "dismantle":                           # v3.0 Beta 1.9 (P2): rozłożenie
            ok, why = _apply_dismantle(e, o, items, lots, discovered)
            dismantles.append(dict(e, ok=ok, why=why))
        elif t == "sale":
            ok = False
            if e.get("iid"):
                it = items.get(e["iid"])
                if it and it["state"] in ("inventory", "equipped"):
                    it["state"], it["soldAt"] = "sold", e["at"]
                    ok = True
            elif e.get("stack"):
                ok = _consume(lots, "stack", e["stack"]["n"], e["id"], def_=e["stack"]["def"], q=int(e["stack"]["q"])) == 0
            elif e.get("batch"):                         # Beta 1.8: sprzedaż zbiorcza - wszystko albo nic
                ok = _apply_batch(e, items, lots)
            if ok and e.get("coins"):
                lots["cn-" + e["id"]] = dict(id="cn-" + e["id"], kind="coin", amt=int(e["coins"]), rem=int(e["coins"]),
                                             src=e["id"], at=e["at"], ord=o, used=[])
            sales.append(dict(e, ok=ok))
        elif t == "buy":
            short = _consume(lots, "coin", int(e["price"]), e["id"])
            debt += short
            out = e.get("out", {})
            if out.get("iid"):
                items[out["iid"]] = dict(iid=out["iid"], **{"def": out["def"]}, q=int(out["q"]), lvl=0, ench=[],
                                         src=e["id"], at=e["at"], state="inventory", hist=[])
                discovered.add((out["def"], int(out["q"])))
            elif out.get("lot"):
                lots[out["lot"]] = dict(id=out["lot"], kind="stack", def_=out["def"], q=int(out["q"]), amt=int(out["n"]),
                                        rem=int(out["n"]), src=e["id"], at=e["at"], ord=o, used=[])
                discovered.add((out["def"], int(out["q"])))
            buys.append(e)
    coins = sum(l["rem"] for l in lots.values() if l["kind"] == "coin") - debt
    crystals = sum(l["rem"] for l in lots.values() if l["kind"] == "crystal")
    # jajka: postęp wyklucia z wkładów nagród (tylko niecofniętych); wyklute mają stan z chwili wyklucia
    for it in items.values():
        if it.get("egg") and not it.get("hatched"):
            got = egg_c.get(it["iid"], [])
            it["eggProgress"] = min(float(it["egg"]["target"]), sum(n for _, n, _ in got))
            it["eggSources"] = [s for s, _, _ in got]
    for p in pets.values():                              # niewykorzystane XP peta (do następnego poziomu)
        p["xp"] = sum(l["rem"] for l in lots.values() if l["kind"] == "petxp" and l["pet"] == p["id"])
    ap = (rpg.get("pet") or {}).get("id")
    pet_active = ap if ap in pets and pets[ap]["state"] == "ok" else None
    eq = {}
    for slot, v in (rpg.get("equipment") or {}).items():
        iid = (v or {}).get("iid")
        it = items.get(iid)
        if it and it["state"] == "inventory":
            it["state"] = "equipped"
            eq[slot] = iid
    luck = new_luck()                                    # v3.0 Beta 1.6: liczniki z nagród, które nadal obowiązują
    schematics = {}                                      # Beta 1.13: schematy kowala z nagród (niecofniętych)
    for e in rewards.values():
        luck_step(luck, e)
        did = (e.get("sch") or {}).get("def")
        if did and did not in schematics:
            schematics[did] = {"src": e["src"], "at": e.get("at", "")}
    return dict(items=items, lots=lots, rewards=rewards, reversed=reversed_, discovered=discovered, coins=coins,
                debt=debt, sales=sales, buys=buys, equipment=eq, upgrades=upgrades,
                upgrade_conflicts=[u for u in upgrades if not u["ok"]], reverse_conflicts=rev_conf,
                enchants=enchants, enchant_conflicts=[x for x in enchants if not x["ok"]],
                crystals=crystals, chests=chests, chest_conflicts=[x for x in chests if not x["ok"]], devs=devs,
                pets=pets, pet_active=pet_active, pet_events=pet_evs, pet_conflicts=[x for x in pet_evs if not x["ok"]],
                pets_found=pets_found, petxp_day=daypx, tree=tree, tree_events=tree_evs, duels=duels, luck=luck,
                crafts=crafts, dismantles=dismantles, schematics=schematics,
                craft_conflicts=[x for x in crafts + dismantles if not x["ok"]])


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.6: UKRYTA OCHRONA PRZED PECHEM (rebalans, rozdz. 3.4-3.6)
#  Liczniki NIE są zapisywane osobno - wynikają z zapisanych nagród za dungeony (Beta 1.6+, pole "rs" >= 2), w
#  kolejności dziennika. Każda nagroda zapisuje listę poszukiwanych z chwili dungeonu, więc: cofnięty dungeon znika z
#  liczników, połączenie danych z dwóch telefonów liczy każdą nagrodę raz (kolejność: czas, numer), ponowne
#  sync_rewards niczego nie dolicza, a zapisanych nagród nic nie przelosowuje.
# ------------------------------------------------------------------------------------------------
def new_luck():
    return {"wish": {}, "q": 0}


def luck_step(luck, e):
    """Licznik celu (rozdz. 3.4): +1 dla każdego celu za dungeon z wyposażeniem, w którym nie wypadł ŻADEN cel; zdobyty
    cel - 0 (pozostałe bez zmian); cel, którego nie było na liście w chwili dungeonu, traci licznik (usunięcie z listy
    zeruje). Licznik jakości (Platyna / Elita): +1 za przedmiot bez Q5/Q6, 0 po Q5/Q6."""
    if e.get("stype") != "dungeon" or int(e.get("rs", 1) or 1) < 2:
        return luck
    eq = [it for it in e.get("items", []) if not it.get("egg") and it.get("def") in I.DEFS and
          I.is_equipment(I.DEFS[it["def"]])]
    got = {it["def"] for it in eq}
    wish = [d for d in e.get("wish") or [] if isinstance(d, str)]
    miss = bool(eq) and not (got & set(wish))
    luck["wish"] = {d: 0 if d in got else luck["wish"].get(d, 0) + (1 if miss else 0) for d in wish}
    if int(e.get("tier", 0) or 0) in B.QPITY_TIERS and eq:
        luck["q"] = 0 if any(int(it.get("q", 1)) >= 5 for it in eq) else luck["q"] + 1
    return luck


def _apply_batch(e, items, lots):
    """Sprzedaż zbiorcza (Beta 1.8, rozdz. 8.5): lista egzemplarzy {"iid"} i stosów {"def", "q", "n"} w jednym
    zdarzeniu. Najpierw sprawdzenie WSZYSTKICH pozycji (egzemplarz w ekwipunku, dość sztuk w stosie, bez powtórzeń),
    dopiero potem sprzedaż - inaczej nic się nie zmienia (np. coś sprzedano wcześniej na drugim telefonie)."""
    seen, need = set(), {}
    for x in e.get("batch") or []:
        if x.get("iid"):
            it = items.get(x["iid"])
            if x["iid"] in seen or not it or it["state"] not in ("inventory", "equipped"):
                return False
            seen.add(x["iid"])
        else:
            k = (x.get("def"), int(x.get("q", 0) or 0))
            if k in need or int(x.get("n", 0) or 0) <= 0:
                return False
            need[k] = int(x["n"])
    if any(_avail(lots, "stack", d, q) < n for (d, q), n in need.items()):
        return False
    for iid in seen:
        items[iid]["state"], items[iid]["soldAt"] = "sold", e.get("at", "")
    for (d, q), n in need.items():
        _consume(lots, "stack", n, e["id"], def_=d, q=q)
    return True


def _apply_tree(e, lots, debt, tree):
    """Drzewko (rozdz. 18.2): „on” dopisuje węzeł do kolejności aktywacji (czy działa - warunek, poprzednie węzły,
    punkty - liczy fitrpg_rpg_skills z historii), „reset” zwraca wszystkie punkty: pierwszy bezpłatny, kolejne
    500 x liczba wcześniejszych resetów monet (zużywane FIFO, wszystko albo nic)."""
    kind = e.get("kind")
    if kind == "on":
        nid = str(e.get("node", ""))
        if not re.match(r"^[A-Z]{2}\d{2}$", nid):
            return False, "nieprawidłowa umiejętność"
        if nid in tree["on"]:
            return False, "umiejętność już aktywna"
        tree["on"].append(nid)
        return True, None
    if kind == "reset":
        cost = B.TREE_RESET_COST * tree["resets"]
        if int(e.get("coins", 0) or 0) != cost:
            return False, "koszt resetu się zmienił (reset na innym urządzeniu)"
        if _avail(lots, "coin") - debt < cost:
            return False, "zabrakło monet (wydane na innym urządzeniu)"
        _consume(lots, "coin", cost, e["id"])
        tree["on"], tree["resets"] = [], tree["resets"] + 1
        return True, None
    return False, "nieznana czynność drzewka"


def _apply_duel(e, o, lots, duels, dday):
    """Pojedynek (rozdz. 19.6): tryb rankingowy - wygrana 30, przegrana 10, remis 15 monet; maks. 3 nagradzane walki
    dziennie i tylko pierwsza walka danego dnia z tym samym przeciwnikiem. Towarzyski - bez nagrody. Id = mecz, więc
    ten sam wynik nie liczy się dwa razy (także po połączeniu danych)."""
    res, coins, why = e.get("result"), 0, None
    if e.get("mode") != "rank":
        why = "pojedynek towarzyski"
    elif res in B.DUEL_REWARD:
        dd = dday.setdefault(e.get("day", ""), {"n": 0, "opp": set()})
        if dd["n"] >= B.DUEL_REWARDED_PER_DAY:
            why = f"limit {B.DUEL_REWARDED_PER_DAY} nagradzanych pojedynków dziennie"
        elif e.get("opp") in dd["opp"]:
            why = "z tym przeciwnikiem nagroda była już dzisiaj"
        else:
            coins = B.DUEL_REWARD[res]
            dd["n"] += 1
            dd["opp"].add(e.get("opp"))
    if coins:
        _lot(lots, "cn-" + e["id"], "coin", coins, e["id"], e.get("at", ""), o)
    duels.append(dict(e, coins=coins, why=why))


# ------------------------------------------------------------------------------------------------
#  PETY W DZIENNIKU (v3.0 Beta 1.4, rozdz. 13, 31.1-31.2)
# ------------------------------------------------------------------------------------------------
def pet_id(egg_iid):
    return "pt-" + h12("pet", egg_iid)


def pet_species(egg):
    """Gatunek z ziarna zapisanego w jajku przy zdobyciu (rozdz. 13.5: równo z 9 gatunków). Losowanie zawsze daje ten
    sam wynik dla tego samego jajka - na każdym telefonie i po każdym przeliczeniu (gatunek losowany tylko raz)."""
    return B.PET_SPECIES[random.Random(f"pet:{egg.get('seed')}").randrange(len(B.PET_SPECIES))]


def pet_level_cost(lvl):
    """XP peta potrzebne do awansu z poziomu lvl na lvl+1 (rozdz. 13.7): 35 + 7 x lvl."""
    return B.PET_LEVEL_COST[0] + B.PET_LEVEL_COST[1] * int(lvl)


def pet_xp_to_max(lvl):
    return sum(pet_level_cost(L) for L in range(int(lvl), B.PET_LEVEL_MAX))


def clean_name(name):
    s = " ".join(str(name or "").split())
    return s[:B.PET_NAME_MAX]


def _egg_add(e, src, o, egg_c):
    for hc in e.get("hatch", []):
        n = float(hc.get("n", 0) or 0)
        if n > 0:
            egg_c.setdefault(hc["egg"], []).append((src, n, o))


def _pet_lots(lots, pid):
    return sorted((l for l in _lots_of(lots, "petxp", pet=pid) if l["kind"] == "petxp" and l["pet"] == pid and l["rem"] > 0),
                  key=lambda l: (l["ord"], l["id"]))


def _petxp(e, src, o, lots, pets, daypx, dev=False):
    """Partia XP peta z nagrody (rozdz. 31.1): tylko dla peta, który był aktywny w chwili zdarzenia (zapisany w nagrodzie)
    i nadal istnieje. Limit 50 dziennie na profil (nie dotyczy trybu developerskiego) i nic ponad to, czego pet
    potrzebuje do poziomu 30. Potem od razu awans, jeśli XP wystarcza (partie zużywane FIFO)."""
    px = e.get("petxp")
    if not isinstance(px, dict):
        return
    pet = pets.get(px.get("pet"))
    n = int(px.get("n", 0) or 0)
    if not pet or pet["state"] != "ok" or n <= 0:
        return
    day = e.get("day", "")
    if not dev:
        n = min(n, B.PET_XP_DAY_CAP - daypx.get(day, 0))
    n = min(n, pet_xp_to_max(pet["lvl"]) - sum(l["rem"] for l in _pet_lots(lots, pet["id"])))
    if n <= 0:
        return
    if not dev:
        daypx[day] = daypx.get(day, 0) + n
    lid = "px-" + e["id"]
    lots[lid] = dict(id=lid, kind="petxp", pet=pet["id"], amt=n, rem=n, src=src, at=e.get("at", ""), ord=o, used=[])
    while pet["lvl"] < B.PET_LEVEL_MAX:                  # awans: zużycie partii FIFO (rozdz. 31.1)
        cost, pool = pet_level_cost(pet["lvl"]), _pet_lots(lots, pet["id"])
        if sum(l["rem"] for l in pool) < cost:
            break
        tag = f"lv:{pet['id']}:{pet['lvl'] + 1}"
        for l in pool:
            take = min(cost, l["rem"])
            l["rem"] -= take
            l["used"].append(tag)
            cost -= take
            if cost <= 0:
                break
        pet["lvl"] += 1
        pet["levels"].append(dict(lvl=pet["lvl"], at=e.get("at", ""), by=e["id"]))


def _apply_pet(e, items, pets, egg_c, pets_found):
    """hatch  - jajko gotowe (postęp >= cel) znika (stan „consumed”) i powstaje pet tej samej jakości z gatunkiem z ziarna
                jajka - jedno zdarzenie (rozdz. 31.2). Zapamiętuje wkłady potrzebne do osiągnięcia celu (blokada cofania).
       rename - nowe imię (późniejsze zdarzenie wygrywa),
       delete - pet usunięty na zawsze (zdarzenie zostaje w dzienniku, więc stary stan z drugiego telefonu go nie
                przywróci)."""
    kind, at = e.get("kind"), e.get("at", "")
    if kind == "hatch":
        egg = items.get(e.get("egg"))
        if not egg or not egg.get("egg") or egg["state"] != "inventory":
            return False, "jajka nie ma już w ekwipunku (wyklute, sprzedane albo cofnięte na innym urządzeniu)"
        pid = e.get("pet")
        if pid != pet_id(egg["iid"]) or pid in pets or int(e.get("q", 0) or 0) != int(egg["q"]) or \
                e.get("species") != pet_species(egg["egg"]):
            return False, "nieprawidłowe wyklucie"
        target = float(egg["egg"]["target"])
        got = sorted(egg_c.get(egg["iid"], []), key=lambda x: x[2])
        if sum(n for _, n, _ in got) < target - 1e-9:
            return False, "jajko nie było jeszcze gotowe do wyklucia"
        need, acc = [], 0.0
        for s, n, _ in got:                              # wkłady potrzebne do przekroczenia progu (rozdz. 31.2)
            if acc >= target - 1e-9:
                break
            need.append(s)
            acc += n
        egg.update(state="consumed", consumedBy=e["id"], hatched=True, hatchNeeded=need, petId=pid,
                   eggProgress=target, eggSources=[s for s, _, _ in got])
        sp = e["species"]
        pets[pid] = dict(id=pid, species=sp, q=int(egg["q"]), egg=egg["iid"], at=at, name=PET_NAMES.get(sp, sp), lvl=0,
                         levels=[], state="ok", hatchedBy=e["id"], dev=bool(egg.get("dev")), xp=0)
        pets_found.add((sp, int(egg["q"])))
        return True, None
    pet = pets.get(e.get("pet"))
    if not pet or pet["state"] != "ok":
        return False, "tego peta już nie ma (usunięty na innym urządzeniu)"
    if kind == "rename":
        name = clean_name(e.get("name"))
        if not name:
            return False, "puste imię"
        pet["name"] = name
        return True, None
    if kind == "delete":
        pet["state"], pet["deletedAt"] = "deleted", at
        return True, None
    return False, "nieznana czynność peta"


def _hatch_blocks(r, src, items, hatch_need):
    """Czy cofnięcie nagrody r odebrałoby wkład potrzebny do wyklucia jajka: wyklutego już (wkład niezbędny do progu)
    albo wyklutego na innym urządzeniu, które ten wpis uznało za potrzebny (wyklucie ma pierwszeństwo przed
    cofnięciem - jak sprzedaż). Cofnięcie zrobione na tym samym telefonie przed wykluciem nie jest blokowane, bo
    wyklucie liczyło już postęp bez tego wpisu."""
    for hc in r.get("hatch", []):
        egg = items.get(hc["egg"])
        if egg and egg.get("hatched"):
            if src in (egg.get("hatchNeeded") or []):
                return True
        elif src in hatch_need.get(hc["egg"], ()):
            return True
    return False


def hatch_need(egg_item, st):
    """Wpisy potrzebne do osiągnięcia celu jajka (kolejność zdarzeń) - zapisywane w zdarzeniu wyklucia."""
    target = float(egg_item["egg"]["target"])
    need, acc = [], 0.0
    for r in sorted(st["rewards"].values(), key=_ev_key):
        for hc in r.get("hatch", []):
            if hc["egg"] == egg_item["iid"] and acc < target - 1e-9 and float(hc.get("n", 0) or 0) > 0:
                need.append(r["src"])
                acc += float(hc["n"])
    return need


def _lot(lots, lid, kind, n, src, at, o, def_=None, q=None):
    l = dict(id=lid, kind=kind, amt=int(n), rem=int(n), src=src, at=at, ord=o, used=[])
    if def_ is not None:
        l.update(def_=def_, q=int(q))
    lots[lid] = l


def _grant(e, src, o, items, lots, discovered, dev=False):
    """Monety, kryształy, partie surowców i egzemplarze z nagrody (albo z trybu developerskiego)."""
    at = e.get("at", "")
    if e.get("coins"):
        _lot(lots, "cn-" + e["id"], "coin", e["coins"], src, at, o)
    if e.get("crystals"):
        _lot(lots, "cr-" + e["id"], "crystal", e["crystals"], src, at, o)
    for m in e.get("mats", []):
        _lot(lots, m["lot"], "stack", m["n"], src, at, o, m["def"], m["q"])
        discovered.add((m["def"], int(m["q"])))
    for it in e.get("items", []):
        items[it["iid"]] = dict(it, src=src, at=at, state="inventory", lvl=it.get("lvl", 0),
                                ench=list(it.get("ench", [])), hist=[])
        if dev:
            items[it["iid"]]["dev"] = True
        discovered.add((it["def"], int(it["q"])))


CHEST = "special_CHEST"


def _apply_chest(e, o, items, lots, discovered):
    """Skrzynie (rozdz. 15.4, v3.0 Beta 1.3) - wszystko albo nic.
    buy  - kryształy z partii FIFO (dokładna cena), nowa skrzynia w ekwipunku z własnym ziarnem otwarcia,
    open - skrzynia znika (stan „consumed”), zawartość zapisana w zdarzeniu trafia do ekwipunku. Id zdarzenia otwarcia
           = id skrzyni, więc tej samej skrzyni nie da się otworzyć dwa razy (także na dwóch telefonach)."""
    kind, at = e.get("kind"), e.get("at", "")
    if kind == "buy":
        out, q, price = e.get("out") or {}, int(e.get("q", 0) or 0), int(e.get("price", 0) or 0)
        prices = {t.get(q) for t in [B.CHEST_PRICE] + list(B.CHEST_PRICE_OLD)}     # Beta 1.6: stare zakupy ważne
        if q not in B.QUALITIES or price not in prices or not isinstance(out.get("iid"), str) or out["iid"] in items:
            return False, "nieprawidłowy zakup skrzyni"
        if _avail(lots, "crystal") < price:
            return False, "zabrakło kryształów (wydane na innym urządzeniu)"
        _consume(lots, "crystal", price, e["id"])
        items[out["iid"]] = dict(iid=out["iid"], **{"def": CHEST}, q=q, lvl=0, ench=[], src=e["id"], at=at,
                                 state="inventory", hist=[], seed=out.get("seed"))
        discovered.add((CHEST, q))
        return True, None
    if kind == "open":
        ch = items.get(e.get("iid"))
        if not ch or ch.get("def") != CHEST or ch["state"] != "inventory":
            return False, "tej skrzyni nie ma już w ekwipunku (otwarta albo zużyta na innym urządzeniu)"
        if int(ch["q"]) != int(e.get("q", 0) or 0):
            return False, "nieprawidłowe otwarcie skrzyni"
        ch["state"], ch["consumedBy"] = "consumed", e["id"]
        for m in e.get("mats", []):
            _lot(lots, m["lot"], "stack", m["n"], e["id"], at, o, m["def"], m["q"])
            discovered.add((m["def"], int(m["q"])))
        for it in e.get("items", []):
            if it["iid"] in items:
                continue
            items[it["iid"]] = dict(it, src=e["id"], at=at, state="inventory", lvl=0, ench=list(it.get("ench", [])),
                                    hist=[])
            discovered.add((it["def"], int(it["q"])))
        return True, None
    return False, "nieznana czynność skrzyni"


class _Lots(dict):
    """Beta 1.15 (wydajność): partie (monety, kryształy, stosy, XP peta) z indeksem kandydatów - wg rodzaju,
    (rodzaj, definicja, jakość), kanonicznej definicji (aliasy) i peta. Wcześniej każde sprawdzenie i zużycie
    przeglądało wszystkie partie, więc przeliczenie dziennika rosło kwadratowo z liczbą nagród (u aktywnego gracza
    po roku - sekundy na telefonie). Pozostałość partii (rem) tylko maleje, więc wyczerpane partie są usuwane
    z indeksu przy przeglądaniu. Wynik zapytań identyczny jak przy pełnym przeglądzie (te same warunki _match)."""

    def _idx(self):
        by = self.__dict__.get("_by")
        if by is None:
            by = self.__dict__["_by"] = {}
        return by

    @staticmethod
    def _keys(l):
        k = l.get("kind")
        ks = [(k,)]
        if k == "stack":
            ks += [(k, l.get("def_"), l.get("q")), ("canon", I.canon(l.get("def_")), l.get("q"))]
        elif k == "petxp":
            ks.append((k, l.get("pet")))
        return ks

    def __setitem__(self, key, l):
        if dict.__contains__(self, key):
            self._drop(key)
        dict.__setitem__(self, key, l)
        if isinstance(l, dict):
            by = self._idx()
            for kk in self._keys(l):
                by.setdefault(kk, {})[key] = l

    def _drop(self, key):
        l = dict.get(self, key)
        if isinstance(l, dict):
            by = self._idx()
            for kk in self._keys(l):
                by.get(kk, {}).pop(key, None)

    def pop(self, key, *default):
        self._drop(key)
        return dict.pop(self, key, *default)

    def __delitem__(self, key):
        self._drop(key)
        dict.__delitem__(self, key)

    def cands(self, kind, def_=None, q=None, alias=False, pet=None):
        """Żywe partie (rem > 0), które mogą pasować - do dokładnego filtra _match."""
        by = self._idx()
        if kind == "petxp" and pet is not None:
            maps = [by.get((kind, pet), {})]
        elif kind == "stack" and def_ is not None:
            maps = [by.get((kind, def_, q), {})] + ([by.get(("canon", def_, q), {})] if alias else [])
        else:
            maps = [by.get((kind,), {})]
        out, seen = [], set()
        for m in maps:
            dead = []
            for key, l in m.items():
                if l["rem"] <= 0:
                    dead.append(key)
                elif key not in seen:
                    seen.add(key)
                    out.append(l)
            for key in dead:                             # rem nigdy nie rośnie - wyczerpana partia już nie wróci
                m.pop(key, None)
        return out


def _lots_of(lots, kind, def_=None, q=None, alias=False, pet=None):
    return lots.cands(kind, def_, q, alias, pet) if isinstance(lots, _Lots) else lots.values()


def _match(l, def_, q, alias):
    """Czy partia pasuje: ta sama definicja i jakość; z alias=True (Beta 1.6) także archiwalny odpowiednik
    aktywnego surowca def_ (partia zachowuje własny identyfikator, pochodzenie i listę zużyć)."""
    if def_ is None:
        return True
    return l["q"] == q and (l["def_"] == def_ or (alias and I.canon(l["def_"]) == def_))


def _avail(lots, kind, def_=None, q=None, alias=False):
    return sum(l["rem"] for l in _lots_of(lots, kind, def_, q, alias)
               if l["kind"] == kind and l["rem"] > 0 and _match(l, def_, q, alias))


def _apply_upgrade(e, o, items, lots, debt, discovered):
    """Ulepszenie u kowala (rozdz. 12) w przebiegu dziennika - wszystko albo nic (rozdz. 22.8).
    level / quality: egzemplarz musi istnieć i mieć jakość i poziom „sprzed”; material: przemiana stosu surowca.
    Zwraca (True, None) albo (False, powód) - wtedy nic nie jest zużyte."""
    need = {}
    for d, q, n in e.get("mats", []):
        need[(d, int(q))] = need.get((d, int(q)), 0) + int(n)
    if e.get("uranit"):
        k = ("mat_URANIT", B.URANIT_QUALITY)
        need[k] = need.get(k, 0) + int(e["uranit"])
    it = None
    kind, frm, to = e.get("kind"), [int(x) for x in e.get("frm", [])], [int(x) for x in e.get("to", [])]
    qmax = max(B.QUALITIES)
    if kind == "level":                                  # tylko L -> L+1 przy L0-L9 (rozdz. 24.5)
        if len(frm) != 2 or not (0 <= frm[1] < B.LEVEL_MAX) or to != [frm[0], frm[1] + 1]:
            return False, "nieprawidłowe ulepszenie poziomu"
    elif kind == "quality":                              # tylko przy L10, Q -> Q+1, nigdy ponad Q6
        if len(frm) != 2 or frm[1] != B.LEVEL_MAX or frm[0] >= qmax or to != [frm[0] + 1, 0]:
            return False, "nieprawidłowe ulepszenie jakości"
    elif kind == "material":                             # zwykły surowiec Q -> Q+1, nigdy Uranit
        out = e.get("out") or {}
        if (len(frm) != 1 or frm[0] >= qmax or out.get("def") == "mat_URANIT" or int(out.get("q", 0)) != frm[0] + 1
                or not out.get("lot")):
            return False, "nieprawidłowa przemiana surowca"
    else:
        return False, "nieznany rodzaj ulepszenia"
    if kind in ("level", "quality"):
        it = items.get(e.get("iid"))
        if not it or it["state"] not in ("inventory", "equipped"):
            return False, "przedmiotu nie ma już w ekwipunku"
        if [int(it["q"]), int(it.get("lvl", 0))] != frm:
            return False, "ten przedmiot został już ulepszony na innym urządzeniu"
    alias = bool(e.get("alias"))                         # Beta 1.6: składniki z archiwalnymi odpowiednikami
    if _avail(lots, "coin") - debt < int(e.get("coins", 0)):
        return False, "zabrakło monet (wydane na innym urządzeniu)"
    for (d, q), n in need.items():
        if _avail(lots, "stack", d, q, alias and d != "mat_URANIT") < n:
            return False, "zabrakło surowców (zużyte na innym urządzeniu)"
    _consume(lots, "coin", int(e.get("coins", 0)), e["id"])
    for (d, q), n in need.items():
        _consume(lots, "stack", n, e["id"], def_=d, q=q, alias=alias and d != "mat_URANIT")
    if it is not None:
        it["q"], it["lvl"] = int(e["to"][0]), int(e["to"][1])
        it["hist"].append(dict(id=e["id"], kind=e["kind"], frm=list(e["frm"]), to=list(e["to"]), at=e.get("at", "")))
        discovered.add((it["def"], it["q"]))
    else:
        out = e["out"]
        lots[out["lot"]] = dict(id=out["lot"], kind="stack", def_=out["def"], q=int(out["q"]), amt=int(out["n"]),
                                rem=int(out["n"]), src=e["id"], at=e.get("at", ""), ord=o, used=[])
        discovered.add((out["def"], int(out["q"])))
    return True, None


def _apply_craft(e, o, items, lots, debt, discovered):
    """Wytworzenie (Beta 1.9, P2, rozdz. 10.7) - wszystko albo nic: koszt zgodny ze wzorem (I.craft_base) z wersji
    zapisanej w zdarzeniu, surowce i monety dostępne (FIFO, z archiwalnymi odpowiednikami); nowy egzemplarz jakości I,
    poziom 0, bez zaklęć. Id egzemplarza nadaje rdzeń (z klucza czynności), więc drugie dotknięcie nic nie tworzy."""
    d, iid = I.DEFS.get(e.get("def")), e.get("iid")
    if not d or not I.is_equipment(d) or int(e.get("q", 0) or 0) != B.CRAFT_MAT_Q or not isinstance(iid, str) \
            or not iid or iid in items:
        return False, "nieprawidłowe wytworzenie"
    need = {}
    for dd, q, n in e.get("mats", []):
        need[(dd, int(q))] = need.get((dd, int(q)), 0) + int(n)
    b = I.craft_base(d["id"]) if int(e.get("v", 1) or 1) == B.CRAFT_VERSION else None
    if b:                                                # wzór z tej wersji - koszt musi się zgadzać (bez taniego obejścia)
        want = {}
        for m, n in b["primary"] + [b["support"]]:
            want[(m, b["q"])] = want.get((m, b["q"]), 0) + n
        if want != need or int(e.get("coins", 0) or 0) != b["coins"]:
            return False, "nieprawidłowy koszt wytworzenia"
    alias, coins = bool(e.get("alias")), int(e.get("coins", 0) or 0)
    if _avail(lots, "coin") - debt < coins:
        return False, "zabrakło monet (wydane na innym urządzeniu)"
    for (dd, q), n in need.items():
        if _avail(lots, "stack", dd, q, alias) < n:
            return False, "zabrakło surowców (zużyte na innym urządzeniu)"
    _consume(lots, "coin", coins, e["id"])
    for (dd, q), n in need.items():
        _consume(lots, "stack", n, e["id"], def_=dd, q=q, alias=alias)
    items[iid] = dict(iid=iid, **{"def": d["id"]}, q=B.CRAFT_MAT_Q, lvl=0, ench=[], src=e["id"], at=e.get("at", ""),
                      state="inventory", hist=[], crafted=True)
    discovered.add((d["id"], B.CRAFT_MAT_Q))
    return True, None


def _apply_dismantle(e, o, items, lots, discovered):
    """Rozłożenie (Beta 1.9, P2, rozdz. 5.5) - wszystko albo nic: egzemplarz wyposażenia w ekwipunku (nie sprzedany,
    nie rozłożony wcześniej, także na drugim telefonie), zwrot zgodny ze wzorem (I.dismantle_out) jego jakości. Przedmiot
    dostaje stan „consumed” (jego nagroda źródłowa nie da się już cofnąć), surowce to nowe partie z pochodzeniem z tego
    zdarzenia."""
    it = items.get(e.get("iid"))
    if not it or it["state"] != "inventory":
        return False, "przedmiotu nie ma już w ekwipunku (sprzedany albo rozłożony na innym urządzeniu)"
    d = I.DEFS.get(it["def"])
    if not d or not I.is_equipment(d):
        return False, "rozkładać można tylko wyposażenie"
    out = e.get("out") or []
    got = sorted((x.get("def"), int(x.get("q", 0) or 0), int(x.get("n", 0) or 0)) for x in out)
    if int(e.get("v", 1) or 1) == B.DISMANTLE_VERSION and got != sorted(I.dismantle_out(d["id"], it["q"])):
        return False, "jakość przedmiotu zmieniła się na innym urządzeniu"
    if any(not isinstance(x.get("lot"), str) or x["lot"] in lots for x in out):
        return False, "nieprawidłowe rozłożenie"
    it["state"], it["consumedBy"] = "consumed", e["id"]
    for x in out:
        _lot(lots, x["lot"], "stack", x["n"], e["id"], e.get("at", ""), o, x["def"], x["q"])
        discovered.add((x["def"], int(x["q"])))
    return True, None


ESSENCE = ("special_ESSENCE", B.ESSENCE_QUALITY)


def ench_key(ench):
    """Porównywalna postać listy zaklęć: [(rodzaj, wartość zaokrąglona)]."""
    return [(x.get("e"), round(float(x.get("v", 0)), 5)) for x in (ench or [])]


def _apply_enchant(e, o, items, lots, debt, discovered):
    """Zaklinacz (rozdz. 14, v3.0 Beta 1.2) w przebiegu dziennika - wszystko albo nic (rozdz. 22.8).
    reroll  - pełne przelosowanie: k esencji (1-5), wynik losowania zapisany w zdarzeniu (ziarno + zaklęcia),
    extract - zaklęcie nr idx do Magicznego Zwoju: 1 esencja, przedmiot zniszczony (stan „consumed”), nowy zwój,
    apply   - nałożenie zwoju: 1 esencja, zwój zużyty, zaklęcie dodane albo zastępuje wybrane.
    Przedmiot musi mieć zaklęcia „sprzed” (zmienione na drugim telefonie = konflikt, nic nie jest zużyte)."""
    kind, k = e.get("kind"), int(e.get("k", 1) or 0)
    it = items.get(e.get("iid"))
    if not it or it["state"] not in ("inventory", "equipped"):
        return False, "przedmiotu nie ma już w ekwipunku"
    d = I.DEFS.get(it["def"])
    if not I.enchantable(d):
        return False, "tego przedmiotu nie można zaklinać"
    if ench_key(it.get("ench")) != ench_key(e.get("frm")):
        return False, "zaklęcia tego przedmiotu zmieniły się na innym urządzeniu"
    scroll, new = None, None
    if kind == "reroll":
        q = int(e.get("q", 0) or 0)
        if not 1 <= k <= B.ENCHANT_ESSENCE_MAX or q not in B.QUALITIES or not I.enchant_valid(e.get("to"), d["id"], q):
            return False, "nieprawidłowe zaklinanie"
        new = e["to"]
    elif kind == "extract":
        out, idx = e.get("out") or {}, e.get("idx")
        cur = it.get("ench") or []
        if (k != 1 or not isinstance(idx, int) or not 0 <= idx < len(cur) or not isinstance(out.get("iid"), str)
                or out["iid"] in items or ench_key([out]) != ench_key([cur[idx]])):
            return False, "nieprawidłowe wyciągnięcie zaklęcia"
        if int(out.get("q", 0) or 0) != int(it["q"]):
            return False, "jakość przedmiotu zmieniła się na innym urządzeniu"
    elif kind == "apply":
        scroll = items.get(e.get("scroll"))
        if not scroll or scroll["state"] != "inventory" or scroll.get("def") != "special_SCROLL" or not scroll.get("scroll"):
            return False, "zwoju nie ma już w ekwipunku"
        sc, cur, rep = scroll["scroll"], list(it.get("ench") or []), e.get("replace", -1)
        if k != 1 or sc.get("e") not in I.pool_of(d) or not isinstance(rep, int):
            return False, "nieprawidłowe nałożenie zwoju"
        if int(it["q"]) > int(scroll["q"]):
            return False, "jakość przedmiotu jest wyższa niż jakość zwoju"
        others = [x for i, x in enumerate(cur) if i != rep]
        if any(x.get("e") == sc["e"] for x in others) or not (-1 <= rep < len(cur)) or \
                (rep == -1 and len(cur) >= B.ENCHANT_MAX):
            return False, "nieprawidłowe nałożenie zwoju"
        new = cur[:rep] + [dict(e=sc["e"], v=sc["v"])] + cur[rep + 1:] if rep >= 0 else cur + [dict(e=sc["e"], v=sc["v"])]
        if ench_key(new) != ench_key(e.get("to")):
            return False, "nieprawidłowe nałożenie zwoju"
    else:
        return False, "nieznany rodzaj zaklinania"
    coins = int(e.get("coins", 0) or 0)
    if _avail(lots, "coin") - debt < coins:
        return False, "zabrakło monet (wydane na innym urządzeniu)"
    if _avail(lots, "stack", *ESSENCE) < k:
        return False, "zabrakło Magicznej Esencji (zużyta na innym urządzeniu)"
    _consume(lots, "coin", coins, e["id"])
    _consume(lots, "stack", k, e["id"], def_=ESSENCE[0], q=ESSENCE[1])
    rec = dict(id=e["id"], kind="enchant", op=kind, frm=list(it.get("ench") or []), at=e.get("at", ""), k=k)
    if kind == "extract":
        out = e["out"]
        rec["to"] = []
        it["state"], it["consumedBy"] = "consumed", e["id"]
        items[out["iid"]] = dict(iid=out["iid"], **{"def": "special_SCROLL"}, q=int(out["q"]), lvl=0, ench=[], src=e["id"],
                                 at=e.get("at", ""), state="inventory", hist=[],
                                 scroll=dict(e=out["e"], v=float(out["v"]), srcDef=it["def"], srcQ=int(out["q"])))
        discovered.add(("special_SCROLL", int(out["q"])))
    else:
        it["ench"] = [dict(e=x["e"], v=round(float(x["v"]), 5)) for x in new]
        rec["to"] = list(it["ench"])
        if kind == "reroll":
            rec["seed"] = e.get("seed")
        else:
            scroll["state"], scroll["consumedBy"] = "consumed", e["id"]
    it["hist"].append(rec)
    return True, None


def _consume(lots, kind, n, by, def_=None, q=None, alias=False):
    """Zużycie FIFO z partii (monety albo stos danego surowca / skarbu; z alias=True - także archiwalnych odpowiedników,
    najstarsze najpierw). Zwraca niedobór (0 = wystarczyło)."""
    need = int(n)
    for l in sorted((l for l in _lots_of(lots, kind, def_, q, alias)
                     if l["kind"] == kind and l["rem"] > 0 and _match(l, def_, q, alias)),
                    key=lambda l: (l["ord"], l["id"])):
        take = min(need, l["rem"])
        l["rem"] -= take
        l["used"].append(by)
        need -= take
        if need <= 0:
            break
    return max(0, need)


def add_event(rpg, ev):
    """Dopisuje zdarzenie (idempotentnie po id) z numerem kolejnym i czasem, który nigdy nie jest wcześniejszy od
    poprzedniego zdarzenia (cofnięcie zegara nie zmienia kolejności zakupów i nagród). Zwraca True, gdy dopisano."""
    if any(e.get("id") == ev["id"] for e in rpg["events"]):
        return False
    last = max((e.get("at", "") for e in rpg["events"]), default="")
    if ev.get("at", "") < last:
        ev["at"] = last
    rpg["seq"] = int(rpg.get("seq", 0) or 0) + 1
    ev["n"] = rpg["seq"]
    rpg["events"].append(ev)
    touch(rpg)
    return True


# ------------------------------------------------------------------------------------------------
#  EKWIPUNEK: widoki, stosy, wyposażenie
# ------------------------------------------------------------------------------------------------
def stacks(st, canon=False):
    """Stosy widoczne w ekwipunku: suma partii o tej samej definicji i jakości. canon=True (Beta 1.6): sumy według
    aktywnego odpowiednika - archiwalne surowce doliczone do surowca, który mogą zastąpić (do receptur kowala)."""
    agg = {}
    for l in st["lots"].values():
        if l["kind"] == "stack" and l["rem"] > 0:
            k = (I.canon(l["def_"]) if canon else l["def_"], l["q"])
            agg[k] = agg.get(k, 0) + l["rem"]
    return agg


def owned_items(st):
    return {k: v for k, v in st["items"].items() if v["state"] in ("inventory", "equipped")}


def equipped_map(rpg):
    """{slot: egzemplarz} do statystyk postaci."""
    st = state(rpg)
    return {slot: st["items"][iid] for slot, iid in st["equipment"].items() if iid in st["items"]}


def _set_slot(rpg, slot, iid, at):
    rpg.setdefault("equipment", {})[slot] = {"iid": iid, "at": at}
    touch(rpg)


def equip(rpg, iid, slot=None, now=None):
    """Zakłada egzemplarz. Zasady (rozdz. 2.3): broń dwuręczna zajmuje obie ręce (lewa = blokada), tarcza / katalizator /
    druga broń tylko przy broni jednoręcznej, dwa pierścienie - różne egzemplarze, jeden egzemplarz w jednym slocie."""
    st = state(rpg)
    it = st["items"].get(iid)
    if not it or it["state"] not in ("inventory", "equipped"):
        return False, "Nie masz tego przedmiotu."
    d = I.DEFS[it["def"]]
    allowed = I.slots_for(d)
    if not allowed:
        return False, "Tego przedmiotu nie można założyć."
    at = now or now_iso()
    eq = dict(st["equipment"])
    if slot is None:
        slot = next((s for s in allowed if s not in eq), allowed[0])
        if d.get("slot") == "weapon":
            slot = "mainHand" if "mainHand" not in eq or d["hands"] == 2 else ("offHand" if "offHand" not in eq else "mainHand")
    if slot not in allowed:
        return False, "Ten przedmiot nie pasuje do tego miejsca."
    main = st["items"].get(eq.get("mainHand"))
    if slot == "offHand":
        if main and main["iid"] != iid and I.DEFS[main["def"]].get("hands") == 2:
            return False, "Lewa ręka jest zajęta przez broń dwuręczną. Najpierw zdejmij broń dwuręczną."
    for s, v in list(eq.items()):                       # ten sam egzemplarz nie może być w dwóch miejscach
        if v == iid and s != slot:
            _set_slot(rpg, s, None, at)
    if d.get("slot") == "weapon" and d["hands"] == 2 and slot == "mainHand" and eq.get("offHand"):
        _set_slot(rpg, "offHand", None, at)             # dwuręczna zwalnia lewą rękę
    _set_slot(rpg, slot, iid, at)
    return True, slot


def unequip(rpg, slot, now=None):
    _set_slot(rpg, slot, None, now or now_iso())
    return True


def two_handed_lock(rpg):
    """Czy lewa ręka jest zablokowana bronią dwuręczną (do wyświetlenia symbolu blokady)."""
    eq = equipped_map(rpg)
    m = eq.get("mainHand")
    return bool(m and I.DEFS[m["def"]].get("hands") == 2)


# ------------------------------------------------------------------------------------------------
#  COFANIE WPISÓW A NAGRODY (rozdz. 16)
# ------------------------------------------------------------------------------------------------
def reward_lock(st, src):
    """Powód, dla którego nagrody z wpisu `src` nie są już nienaruszone (None = można cofnąć)."""
    e = st["rewards"].get(src)
    if not e:
        return None
    lot = st["lots"].get("cn-" + e["id"])
    if lot and lot["rem"] < lot["amt"]:
        return "monety z tej nagrody zostały wydane"
    lot = st["lots"].get("cr-" + e["id"])                # v3.0 Beta 1.3: kryształy za dzień (rozdz. 31.3)
    if lot and lot["rem"] < lot["amt"]:
        return (f"kryształy za dzień {e.get('day', '')} zostały wydane na skrzynię, a bez tego wpisu ten dzień "
                f"nie dawałby kryształów")
    lot = st["lots"].get("px-" + e["id"])                # v3.0 Beta 1.4: XP peta zużyte na awans (rozdz. 31.1)
    if lot and lot["rem"] < lot["amt"]:
        p = st.get("pets", {}).get(lot["pet"])
        return f"XP peta z tego wpisu zostało już zużyte na awans peta {p['name'] if p else ''}".rstrip()
    for hc in e.get("hatch", []):                        # v3.0 Beta 1.4: wkład potrzebny do wyklucia (rozdz. 31.2)
        egg = st["items"].get(hc["egg"])
        if egg and egg.get("hatched") and src in (egg.get("hatchNeeded") or []):
            p = st.get("pets", {}).get(egg.get("petId"))
            return ("ten wpis był potrzebny do wyklucia jajka" +
                    (f" - wykluł się z niego pet {p['name']}" if p else ""))
    for m in e.get("mats", []):
        l = st["lots"].get(m["lot"])
        if l and l["rem"] < l["amt"]:
            if any(u.startswith("sl:") for u in l["used"]):
                return "surowiec z tej nagrody został sprzedany"
            if any(u.startswith("up:") for u in l["used"]):
                return "surowiec z tej nagrody został zużyty do ulepszenia"
            if any(u.startswith("en:") for u in l["used"]):
                return "Magiczna Esencja z tej nagrody została zużyta u zaklinacza"
            return "surowiec z tej nagrody został zużyty"
    did = (e.get("sch") or {}).get("def")                # Beta 1.13: schemat z tej nagrody użyty do wytworzenia
    if did and any(c.get("ok") and c.get("def") == did and c.get("at", "") >= e.get("at", "") for c in st.get("crafts", [])):
        return "schemat z tej nagrody został już użyty do wytworzenia przedmiotu"
    for it in e.get("items", []):
        cur = st["items"].get(it["iid"])
        if not cur:
            continue
        if cur["state"] == "sold":
            return "przedmiot z tej nagrody został sprzedany"
        if cur["state"] == "consumed":
            by = str(cur.get("consumedBy", ""))
            if by.startswith("ph:"):                     # v3.0 Beta 1.4
                p = st.get("pets", {}).get(cur.get("petId"))
                return "jajko z tej nagrody zostało wyklute" + (f" (pet {p['name']})" if p else "")
            return ("przedmiot z tej nagrody został zniszczony przy wyciąganiu zaklęcia do zwoju"
                    if by.startswith("en:") else "przedmiot z tej nagrody został zużyty")
        if cur.get("hist"):
            kinds = {h.get("kind") for h in cur["hist"]}
            if kinds <= {"level", "quality"}:
                return "przedmiot z tej nagrody został ulepszony u kowala"
            if kinds <= {"enchant"}:
                return "przedmiot z tej nagrody został zaklęty u zaklinacza"
            return "przedmiot z tej nagrody został ulepszony u kowala i zaklęty u zaklinacza"
        if cur.get("egg") and cur.get("hatched"):
            return "jajko z tej nagrody zostało już wyklute"
    return None


def undo_lock(rpg, srcs):
    """Czy cofnięcie wpisów `srcs` (eid wpisów, które znikną z historii) jest możliwe. Zwraca (False, powód) albo
    (True, None). Założenie przedmiotu nie blokuje cofania (rozdz. 16.3)."""
    st = state(rpg)
    for s in srcs:
        why = reward_lock(st, s)
        if why:
            return False, f"Nie można cofnąć: {why}."
    return True, None


def reverse_missing(rpg, history_eids, now=None):
    """Nagrody, których wpisu źródłowego nie ma już w historii (cofnięty tutaj albo na drugim urządzeniu): cofnięcie,
    jeżeli są nienaruszone. Gdy nie da się ich cofnąć (np. sprzedane po cofnięciu na drugim telefonie) - zostają,
    a konflikt trafia do rpg["conflicts"]. Zwraca listę cofniętych źródeł."""
    st = state(rpg)
    done = []
    for src, e in list(st["rewards"].items()):
        if src in history_eids:
            continue
        why = reward_lock(st, src)
        if why:
            if not any(c.get("src") == src for c in rpg.get("conflicts", [])):
                rpg.setdefault("conflicts", []).append(dict(src=src, why=why, at=now or now_iso()))
            continue
        # kryształy za dzień mogą zostać przyznane ponownie (np. wpis cofnięty i wpisany jeszcze raz) - cofnięcie
        # każdej z tych nagród ma własny identyfikator
        rid = "rv:" + (e["id"] if src.startswith(("day:", "mats:")) else src)
        add_event(rpg, dict(t="reverse", id=rid, ref=e["id"], at=now or now_iso()))
        done.append(src)
    if done:
        for slot, v in list((rpg.get("equipment") or {}).items()):     # zdjęte przy cofnięciu
            iid = (v or {}).get("iid")
            if iid and iid not in state(rpg)["items"]:
                rpg["equipment"][slot] = {"iid": None, "at": now or now_iso()}
        touch(rpg)
    return done


# ------------------------------------------------------------------------------------------------
#  ŁĄCZENIE DANYCH Z DRUGIEGO URZĄDZENIA (rozdz. 16.9, 22.10)
# ------------------------------------------------------------------------------------------------
def _merge_builds(lb, rb):
    """Łączenie buildów (Beta 1.8): per id buildu, nowszy czas zmiany wygrywa; usunięty build to wpis z "del" (tombstone),
    więc usunięcie na jednym telefonie nie wraca z drugiego."""
    out = copy.deepcopy(rb or {})
    for bid, b in (lb or {}).items():
        if not isinstance(b, dict):
            continue
        if bid not in out or b.get("at", "") > (out[bid] or {}).get("at", ""):
            out[bid] = copy.deepcopy(b)
    return out


def _merge_cdg(lc, rc):
    """Łączenie własnych dungeonów (Beta 1.11): per szablon, nowsza zmiana wygrywa; przy tym samym czasie wygrywa
    usunięcie (tombstone), więc usunięty szablon nie wraca z drugiego telefonu."""
    out = copy.deepcopy(rc or {})
    for tid, t in (lc or {}).items():
        if not isinstance(t, dict):
            continue
        o = out.get(tid) if isinstance(out.get(tid), dict) else None
        if o is None or t.get("at", "") > o.get("at", "") or (t.get("at", "") == o.get("at", "") and t.get("del") and not o.get("del")):
            out[tid] = copy.deepcopy(t)
    return out


def _ev_pref(e):
    """Kolejność wyboru, gdy oba telefony mają zdarzenie o tym samym id i różnej treści: wcześniejsze, potem treść
    (bez numeru kolejnego - ten jest inny na każdym urządzeniu). Ten sam wynik na obu telefonach."""
    return (e.get("at", ""), json.dumps({k: v for k, v in e.items() if k != "n"}, sort_keys=True, ensure_ascii=False))


def merge(local, remote):
    """Łączy stan RPG dwóch urządzeń: suma zdarzeń po id (te same nagrody i zakupy liczone raz, sprzedaż na jednym
    urządzeniu wygrywa ze starszym widokiem z drugiego), wyposażenie i wygląd - nowsza zmiana wygrywa, flagi - suma."""
    if not isinstance(local, dict):
        return copy.deepcopy(remote) if isinstance(remote, dict) else None
    if not isinstance(remote, dict):
        return copy.deepcopy(local)
    out = copy.deepcopy(remote)
    ensure({"rpg": out})
    out["activatedAt"] = min(x for x in (local.get("activatedAt"), remote.get("activatedAt")) if x) \
        if local.get("activatedAt") or remote.get("activatedAt") else now_iso()
    dm = [x for x in (local.get("dailyMatsFrom"), remote.get("dailyMatsFrom")) if x]   # Beta 1.13: najwcześniejszy
    if dm:
        out["dailyMatsFrom"] = min(dm)
    seen = {e["id"]: k for k, e in enumerate(out["events"])}
    for e in local.get("events", []):
        k = seen.get(e.get("id"))
        if k is None:
            out["events"].append(copy.deepcopy(e))
            seen[e["id"]] = len(out["events"]) - 1
        elif _ev_pref(e) < _ev_pref(out["events"][k]):  # Beta 1.6: to samo id z różną treścią (np. nagroda za ten sam
            out["events"][k] = copy.deepcopy(e)          # wpis policzona na dwóch telefonach) - na obu wygrywa ta sama
    out["events"].sort(key=_ev_key)
    out["seq"] = max([int(local.get("seq", 0) or 0), int(out.get("seq", 0) or 0)] +
                     [int(e.get("n", 0) or 0) for e in out["events"]])
    for slot, v in (local.get("equipment") or {}).items():
        rv = out["equipment"].get(slot)
        if not rv or (v or {}).get("at", "") > (rv or {}).get("at", ""):
            out["equipment"][slot] = copy.deepcopy(v)
    lc, rc = local.get("cosmetics") or {}, out.get("cosmetics") or {}
    if lc.get("at", "") > rc.get("at", ""):
        out["cosmetics"] = copy.deepcopy(lc)
    for key in ("pet", "wish", "target"):               # aktywny pet (1.4), poszukiwane i cel ulepszania (1.6) -
        lp, rp = local.get(key) or {}, out.get(key) or {}      # nowsza zmiana wygrywa
        if lp.get("at", "") > rp.get("at", ""):
            out[key] = copy.deepcopy(lp)
    out["itemMeta"] = _merge_meta(local.get("itemMeta"), out.get("itemMeta"))     # Beta 1.8: per pole
    out["builds"] = _merge_builds(local.get("builds"), out.get("builds"))          # Beta 1.8: per build (z usunięciami)
    out["transmog"] = _merge_builds(local.get("transmog"), out.get("transmog"))    # Beta 1.9: per slot, nowszy wygrywa
    out["customDungeons"] = _merge_cdg(local.get("customDungeons"), out.get("customDungeons"))     # Beta 1.11: per szablon
    out["flags"] = {**(local.get("flags") or {}), **{k: v for k, v in (out.get("flags") or {}).items() if v}}
    lm, rm = local.get("merchant") or {}, out["merchant"]
    if lm.get("day", "") > rm.get("day", ""):           # Beta 1.6: zapamiętane oferty dnia - nowszy dzień wygrywa
        for k in ("day", "v", "offers"):
            if k in lm:
                rm[k] = copy.deepcopy(lm[k])
    rm["lastDate"] = max(lm.get("lastDate", ""), rm.get("lastDate", ""))
    seen_c = {(c.get("src"), c.get("why")) for c in out.get("conflicts", [])}
    for c in local.get("conflicts", []):
        if (c.get("src"), c.get("why")) not in seen_c:
            out["conflicts"].append(copy.deepcopy(c))
    st = state(out)
    if st["debt"] > 0 and not any(c.get("why") == "debt" for c in out["conflicts"]):
        out["conflicts"].append(dict(src="", why="debt", at=now_iso(),
                                     text=f"Na obu telefonach wydano te same monety - brak monet: {st['debt']}."))
    touch(out)
    return out


# ------------------------------------------------------------------------------------------------
#  KOLEKCJA
# ------------------------------------------------------------------------------------------------
def in_collection(d, disc):
    """Beta 1.6: kolekcja = aktywna zawartość + archiwalne definicje, które już odkryto (archiwum nie jest nową
    zawartością do zbierania, ale zdobyte rzeczy nie znikają z kolekcji)."""
    return d.get("active", True) or any((d["id"], q) in disc for q in d["qualities"])


def collection_summary(rpg):
    st = state(rpg)
    disc = st["discovered"]
    cats = {}
    total_q = 0
    n_defs = 0
    for d in I.DEFS.values():
        if not in_collection(d, disc):
            continue
        n_defs += 1
        c = cats.setdefault(d["category"], dict(defs=0, defs_found=0, q=0, q_found=0))
        qs = d["qualities"]
        c["defs"] += 1
        c["q"] += len(qs)
        total_q += len(qs)
        found = [q for q in qs if (d["id"], q) in disc]
        c["q_found"] += len(found)
        c["defs_found"] += 1 if found else 0
    # v3.0 Beta 1.4: pety (rozdz. 17.2) - 9 gatunków w 6 jakościach, odkrycie przy wykluciu (osobno od jajka)
    pf = st.get("pets_found", set())
    sp_found = {sp for sp, _ in pf}
    cats["pet"] = dict(defs=len(B.PET_SPECIES), defs_found=len(sp_found), q=len(B.PET_SPECIES) * len(B.QUALITIES),
                       q_found=len(pf))
    total_q += cats["pet"]["q"]
    found_q = sum(c["q_found"] for c in cats.values())
    return dict(defs=n_defs + len(B.PET_SPECIES), defs_found=sum(c["defs_found"] for c in cats.values()), q=total_q,
                q_found=found_q, pct=100.0 * found_q / total_q if total_q else 0.0, cats=cats)
