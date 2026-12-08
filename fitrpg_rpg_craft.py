# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - WYTWARZANIE I ROZKŁADANIE U KOWALA (v3.0 Beta 1.9, etap P2 specyfikacji wybranych funkcji, rozdz. 5,
10, 16). Wzory: fitrpg_rpg_items.craft_base / dismantle_out, stałe: fitrpg_rpg_balans.CRAFT_* / DISMANTLE_*.

Wytwarzanie: receptura definicji jest odblokowana, gdy znasz jej SCHEMAT (Beta 1.13: wiedza zdobywana treningami,
zadaniami i dungeonami - fitrpg_rpg_economy.schematic_roll; nie wymaga wcześniejszego egzemplarza) albo gdy tę
definicję odkryto choć raz (dowolna jakość - zgodność ze starszymi profilami). Tylko aktywne wyposażenie z recepturą.
Wynik: jakość I, poziom 0, bez zaklęć - nic nie jest losowane. Koszt: surowce jakości I (archiwalne odpowiedniki też
się liczą) i monety. Posiadany egzemplarz nie przeszkadza (ostrzeżenie o duplikacie w podglądzie).
Rozkładanie: egzemplarz wyposażenia w ekwipunku, niezałożony, bez kłódki -> 30% materiałów głównych i 20%
pomocniczego z kosztu wytworzenia, w jakości przedmiotu (zaokrąglenie w dół, bez losowania; poziom i zaklęcia nic nie
dodają, bez monet, kryształów, Uranitu i esencji).

Każda czynność to jedno zdarzenie w dzienniku RPG („craft” / „dismantle”) - stosowane w całości albo wcale; zużyte
surowce i rozłożony przedmiot blokują cofnięcie wpisów, z których pochodzą. Klucz czynności (token z interfejsu) daje
id zdarzenia i nowych egzemplarzy / partii, więc podwójne dotknięcie nie wykona czynności dwa razy. Bez XP i kryształów.
Uwaga (rozbieżność ze specyfikacją 10.7): zdarzenie zapisuje potrzebne ilości, a konkretne partie wybiera przebieg
dziennika (FIFO, najstarsze najpierw) - tak jak przy ulepszaniu; dzięki temu dane z dwóch telefonów łączą się bez
podwójnego zużycia.
"""
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_blacksmith as BK
import fitrpg_rpg_economy as E
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R


def recipe_unlocked(d, st):
    """Beta 1.13 (F5): schemat poznany (nagroda) albo przedmiot kiedyś odkryty. st - stan RPG (R.state); dla zgodności
    przyjmuje też sam zbiór odkryć."""
    if isinstance(st, dict):
        if d["id"] in (st.get("schematics") or {}):
            return True
        disc = st.get("discovered") or set()
    else:
        disc = st
    return any((d["id"], q) in disc for q in d["qualities"])


def craftable(d, st):
    """(True, None) albo (False, powód) - czy definicję można wytworzyć (bez sprawdzania składników)."""
    if not d or not I.is_equipment(d):
        return False, "Wytwarzać można tylko wyposażenie: broń, zbroje, tarcze, katalizatory i biżuterię."
    if d.get("legacy") or not d.get("active", True):
        return False, "To archiwalny przedmiot - nie da się go już wytworzyć."
    if d.get("nosell") or not d.get("recipe") or B.CRAFT_MAT_Q not in d["qualities"]:
        return False, "Ten przedmiot nie ma receptury."
    if not recipe_unlocked(d, st):
        return False, "Nie znasz jeszcze schematu. Wykonuj treningi, zadania i dungeony, aby zdobywać wiedzę."
    return True, None


def _need(b):
    need = {}
    for m, n in b["primary"] + [b["support"]]:
        need[(m, b["q"])] = need.get((m, b["q"]), 0) + n
    return need


def craft_plan(rpg, def_id, stk=None, st=None):
    """Podgląd wytworzenia: składniki (masz / potrzeba), monety, czy można. stk - stosy policzone raz (lista)."""
    st = st or R.state(rpg)
    d = I.DEFS.get(def_id)
    ok, why = craftable(d, st)
    if not ok:
        return dict(ok=False, can=False, def_id=def_id, why=why)
    dup = sum(1 for it in st["items"].values() if it["def"] == def_id and it.get("state") in ("inventory", "equipped"))
    b = I.craft_base(def_id)
    lines = BK._lines(st, _need(b), stk)
    coins_ok = st["coins"] >= b["coins"]
    can = coins_ok and all(x["ok"] for x in lines)
    return dict(ok=True, can=can, def_id=def_id, q=b["q"], lines=lines, coins=b["coins"], coins_have=st["coins"],
                coins_ok=coins_ok, dup=dup, why=None if can else "Brakuje składników - brakujące są zaznaczone na czerwono.")


def schematics_view(rpg, st=None):
    """Beta 1.13 (F7): poznane i nieznane schematy, postęp zestawu startowego (X/6)."""
    st = st or R.state(rpg)
    known = E.known_schematics(st)
    pool = E.schematic_pool(rpg, st)
    return dict(known=sorted(known), pool=pool, pool_known=sum(1 for d in pool if d in known), pool_n=len(pool),
                all=E.recipe_defs())


def craft(rpg, def_id, token=None, now=None):
    """Wytworzenie egzemplarza (jakość I, poziom 0). Zwraca (True, zdarzenie) albo (False, powód)."""
    tok = str(token or secrets.token_hex(8))
    eid = "cf:" + tok
    if any(e.get("id") == eid for e in rpg.get("events", [])):
        return False, "Ten przedmiot został już wytworzony."
    plan = craft_plan(rpg, def_id)
    if not plan["can"]:
        return False, plan["why"]
    ev = dict(t="craft", id=eid, **{"def": def_id}, q=plan["q"], iid="it-" + R.h12("craft", rpg.get("uid", ""), tok),
              coins=plan["coins"], mats=[[x["def_id"], x["q"], x["need"]] for x in plan["lines"]], alias=True,
              v=B.CRAFT_VERSION, at=now or R.now_iso())
    return _commit(rpg, ev, "crafts", "Nie udało się wytworzyć")


def dismantle_plan(rpg, iid, st=None):
    """Podgląd rozłożenia: co odzyskasz albo powód, dla którego nie można (rdzeń sprawdza wszystko - nie interfejs)."""
    st = st or R.state(rpg)
    it = st["items"].get(iid)
    if not it or it["state"] not in ("inventory", "equipped"):
        return dict(ok=False, iid=iid, why="Nie masz już tego przedmiotu.")
    d = I.DEFS.get(it["def"])
    if not d or not I.is_equipment(d) or d.get("nosell"):
        return dict(ok=False, iid=iid, why="Rozkładać można tylko wyposażenie (bez petów, jajek, surowców, skrzyń, "
                                           "esencji i zwojów).")
    if it["state"] == "equipped":
        return dict(ok=False, iid=iid, why="Najpierw zdejmij przedmiot - założonego nie można rozłożyć.")
    if R.is_locked(rpg, iid):
        return dict(ok=False, iid=iid, why="Ten przedmiot jest zablokowany (kłódka) - odblokuj go na karcie przedmiotu, "
                                           "jeśli naprawdę chcesz go rozłożyć.")
    out = I.dismantle_out(d["id"], it["q"])
    if not out:
        return dict(ok=False, iid=iid, why="Ten przedmiot nie ma receptury - nie da się go rozłożyć.")
    return dict(ok=True, iid=iid, def_id=d["id"], q=int(it["q"]), lvl=int(it.get("lvl", 0)), ench=len(it.get("ench", [])),
                out=[dict(def_id=m, q=q, n=n) for m, q, n in out], n=sum(n for _, _, n in out))


def dismantle(rpg, iid, token=None, now=None):
    """Rozłożenie egzemplarza. Zwraca (True, zdarzenie) albo (False, powód)."""
    tok = str(token or secrets.token_hex(8))
    eid = "dm:" + tok
    if any(e.get("id") == eid for e in rpg.get("events", [])):
        return False, "Ten przedmiot został już rozłożony."
    plan = dismantle_plan(rpg, iid)
    if not plan["ok"]:
        return False, plan["why"]
    out = [dict(lot="lt-" + R.h12("dm", rpg.get("uid", ""), tok, k), **{"def": x["def_id"]}, q=x["q"], n=x["n"])
           for k, x in enumerate(plan["out"])]
    ev = dict(t="dismantle", id=eid, iid=iid, out=out, v=B.DISMANTLE_VERSION, at=now or R.now_iso())
    return _commit(rpg, ev, "dismantles", "Nie udało się rozłożyć")


def _commit(rpg, ev, key, fail):
    """Dopisanie zdarzenia i sprawdzenie, że zostało zastosowane (wszystko albo nic) - inaczej wycofanie."""
    if not R.add_event(rpg, ev):
        return False, "Ta czynność została już wykonana."
    x = next((y for y in R.state(rpg)[key] if y["id"] == ev["id"]), None)
    if not x or not x["ok"]:
        BK.rollback(rpg, ev["id"])
        return False, f"{fail}: " + ((x or {}).get("why") or "nieznany błąd") + "."
    return True, ev


def conflicts(rpg):
    """Wytworzenia / rozłożenia z drugiego telefonu, których nie zastosowano po połączeniu danych (bez przyjętych)."""
    flags = rpg.get("flags") or {}
    return [x for x in R.state(rpg)["craft_conflicts"] if not flags.get("ack:" + x["id"])]
