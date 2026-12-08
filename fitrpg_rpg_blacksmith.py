# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - KOWAL (specyfikacja v3.0, rozdz. 12, 16.6-16.7, 22.8, 22.10) - v3.0 Beta 1.1.

Trzy czynności (wzory i stałe: fitrpg_rpg_balans.SMITH_*, koszty: fitrpg_rpg_items.upgrade_cost):
  - poziom przedmiotu L -> L+1 (L0-L9): materiały główne i pomocniczy z receptury w jakości przedmiotu + monety,
  - jakość przedmiotu Q -> Q+1 (tylko przy L10, do Q6): materiały jakości Q+1, Uranit, monety;
    poziom wraca do 0, zaklęcia zostają bez zmian,
  - przemiana surowca Q -> Q+1 (Beta 1.6: 3 + (Q-1) sztuk jakości Q, bez Uranitu, 20 x Q monet) = 1 sztuka Q+1
    (Uranitu nie da się ulepszać ani przetwarzać).
Beta 1.6 (rebalans): receptury mają tylko aktywne surowce; archiwalny zapas liczy się jako jego aktywny odpowiednik
(„masz”) i jest zużywany FIFO razem z nim (zdarzenie z polem "alias"); przetworzony archiwalny surowiec daje aktywny.

Każda czynność to jedno zdarzenie „upgrade” w dzienniku RPG (fitrpg_rpg_storage) - stosowane w całości albo wcale:
monety i surowce są zużywane FIFO (od najstarszych partii), egzemplarz zachowuje swój identyfikator, pochodzenie i
zaklęcia, a w historii egzemplarza zostaje wpis ulepszenia. Zużycie nagrody blokuje cofnięcie wpisu źródłowego.
Podwójne dotknięcie nie wykona dwóch ulepszeń: zdarzenie ma klucz z interfejsu (token), a ulepszenie egzemplarza
zapisuje stan „sprzed” - drugie żądanie z tym samym stanem zostanie odrzucone.
"""
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R

URANIT = ("mat_URANIT", B.URANIT_QUALITY)


def _needs(mats, uranit):
    """{(id surowca, jakość): sztuk} - materiały z receptury (te same pozycje zsumowane) i Uranit na końcu."""
    need = {}
    for mid, q, n in mats:
        k = (mid if mid.startswith("mat_") else "mat_" + mid, int(q))
        need[k] = need.get(k, 0) + int(n)
    if uranit:
        need[URANIT] = need.get(URANIT, 0) + int(uranit)
    return need


def _lines(st, need, stk=None):
    """Składniki z tym, ile ich masz. Beta 1.6: „masz” liczy też archiwalne odpowiedniki surowca (alias - ile z nich).
    stk = (stosy kanoniczne, stosy surowe) policzone raz dla wielu przedmiotów (lista u kowala, Beta 1.7)."""
    have, raw = stk or (R.stacks(st, canon=True), R.stacks(st))
    return [dict(def_id=k[0], q=k[1], need=n, have=have.get(k, 0), ok=have.get(k, 0) >= n,
                 alias=have.get(k, 0) - raw.get(k, 0)) for k, n in need.items() if n > 0]


def stocks(st):
    """Stosy (kanoniczne, surowe) - raz na stan, do planów wielu przedmiotów naraz."""
    return R.stacks(st, canon=True), R.stacks(st)


def item_plan(rpg, iid, stk=None):
    """Co kowal może zrobić z egzemplarzem: rodzaj (level / quality / max), stan przed i po, składniki z tym,
    ile ich masz, monety, ok (czy wszystko jest). stk - stosy policzone raz (stocks), gdy planów jest wiele."""
    st = R.state(rpg)
    it = st["items"].get(iid)
    if not it or it["state"] not in ("inventory", "equipped"):
        return dict(ok=False, kind=None, why="Nie masz już tego przedmiotu.")
    d = I.DEFS[it["def"]]
    if not I.is_equipment(d):
        return dict(ok=False, kind=None, why="Kowal ulepsza tylko wyposażenie: broń, zbroje, tarcze, katalizatory i biżuterię.")
    q, lvl = int(it["q"]), int(it.get("lvl", 0))
    cost = I.upgrade_cost(d["id"], q, lvl)
    if cost["kind"] == "max":
        return dict(ok=False, kind="max", iid=iid, frm=[q, lvl], to=[q, lvl],
                    why="Przedmiot ma już najwyższą jakość (VI) i poziom 10 - nie da się go bardziej ulepszyć.")
    lines = _lines(st, _needs(cost["mats"], cost["uranit"]), stk)
    coins_ok = st["coins"] >= cost["coins"]
    ok = coins_ok and all(x["ok"] for x in lines)
    return dict(ok=ok, kind=cost["kind"], iid=iid, frm=[q, lvl], to=list(cost["to"]), lines=lines, coins=cost["coins"],
                coins_have=st["coins"], coins_ok=coins_ok, uranit=cost["uranit"],
                why=None if ok else "Brakuje składników - brakujące są zaznaczone na czerwono.")


def _commit(rpg, ev):
    """Dopisanie zdarzenia i sprawdzenie, że zostało zastosowane (wszystko albo nic). Zwraca (True, zdarzenie)."""
    if not R.add_event(rpg, ev):
        return False, "To ulepszenie zostało już wykonane."
    u = next((x for x in R.state(rpg)["upgrades"] if x["id"] == ev["id"]), None)
    if not u or not u["ok"]:                            # nie powinno się zdarzyć (plan sprawdzał) - wycofanie
        rollback(rpg, ev["id"])
        return False, "Nie udało się ulepszyć: " + ((u or {}).get("why") or "nieznany błąd") + "."
    return True, ev


def rollback(rpg, event_id):
    """Usunięcie zdarzenia z dziennika (np. gdy zapis danych się nie udał) - stan wraca do sprzed czynności."""
    n = len(rpg["events"])
    rpg["events"] = [e for e in rpg["events"] if e.get("id") != event_id]
    if len(rpg["events"]) != n:
        R.touch(rpg)


def upgrade_item(rpg, iid, token=None, expect=None, now=None):
    """Ulepszenie egzemplarza (poziom albo jakość - zależnie od stanu). expect = [jakość, poziom] widziane w
    interfejsie: gdy się nie zgadza (np. drugie dotknięcie), nic się nie dzieje. Zwraca (True, zdarzenie) albo
    (False, powód)."""
    plan = item_plan(rpg, iid)
    if expect is not None and plan.get("frm") and [int(x) for x in expect] != plan["frm"]:
        return False, "Ten przedmiot został już ulepszony - karta pokazuje teraz aktualny stan."
    if not plan["ok"]:
        return False, plan["why"]
    tok = str(token or secrets.token_hex(8))
    ev = dict(t="upgrade", id="up:" + tok, kind=plan["kind"], iid=iid, frm=plan["frm"], to=plan["to"],
              coins=plan["coins"], uranit=plan["uranit"], at=now or R.now_iso(), alias=True,
              mats=[[x["def_id"], x["q"], x["need"]] for x in plan["lines"] if (x["def_id"], x["q"]) != URANIT])
    return _commit(rpg, ev)


def material_plan(rpg, def_id, q, k=1):
    """Przemiana surowca Q -> Q+1 (k razy naraz). kmax - ile przemian pozwalają posiadane zasoby."""
    cost = I.material_upgrade_cost(def_id, q)
    if not cost:
        why = ("Uranitu nie można ulepszać ani przetwarzać." if def_id == "mat_URANIT" else
               "Ten surowiec ma już najwyższą jakość (VI)." if def_id in I.DEFS and int(q) >= max(B.QUALITIES) else
               "Kowal ulepsza jakość tylko zwykłych surowców.")
        return dict(ok=False, kind="material", why=why)
    st = R.state(rpg)
    have = R.stacks(st, canon=True)
    q = int(q)
    out = cost["out"]                                   # Beta 1.6: wynik = aktywny odpowiednik (dla archiwalnego)
    caps = [have.get((out, q), 0) // cost["n"], max(0, st["coins"]) // cost["coins"]]
    if cost["uranit"]:
        caps.append(have.get(URANIT, 0) // cost["uranit"])
    kmax = min(caps)
    k = max(1, int(k))
    lines = _lines(st, {(out, q): cost["n"] * k, URANIT: cost["uranit"] * k})
    coins = cost["coins"] * k
    coins_ok = st["coins"] >= coins
    ok = coins_ok and all(x["ok"] for x in lines)
    return dict(ok=ok, kind="material", def_id=out, src_def=def_id, frm=[q], to=[cost["to"]], k=k, kmax=kmax, per=cost,
                lines=lines, coins=coins, coins_have=st["coins"], coins_ok=coins_ok, uranit=cost["uranit"] * k,
                why=None if ok else "Brakuje składników - brakujące są zaznaczone na czerwono.")


def upgrade_material(rpg, def_id, q, k=1, token=None, now=None):
    """Przemiana k x (3 + (Q-1)) sztuk surowca jakości Q (Beta 1.6: także jego archiwalnych odpowiedników, najstarsze
    partie najpierw) w k sztuk aktywnego surowca jakości Q+1. Zwraca (True, zdarzenie)."""
    plan = material_plan(rpg, def_id, q, k)
    if not plan["ok"]:
        return False, plan["why"]
    tok = str(token or secrets.token_hex(8))
    out = plan["def_id"]
    ev = dict(t="upgrade", id="up:" + tok, kind="material", frm=plan["frm"], to=plan["to"], k=plan["k"],
              coins=plan["coins"], uranit=plan["uranit"], at=now or R.now_iso(), alias=True,
              mats=[[out, int(q), plan["per"]["n"] * plan["k"]]],
              out=dict(lot="lt-" + R.h12("up", rpg.get("uid", ""), tok), **{"def": out}, q=int(q) + 1, n=plan["k"]))
    return _commit(rpg, ev)


def conflicts(rpg):
    """Ulepszenia, których nie zastosowano po połączeniu danych z dwóch telefonów (rozdz. 22.10: nie łączyć po cichu)
    - bez tych, które użytkownik już przyjął do wiadomości."""
    flags = rpg.get("flags") or {}
    return [u for u in R.state(rpg)["upgrade_conflicts"] if not flags.get("ack:" + u["id"])]
