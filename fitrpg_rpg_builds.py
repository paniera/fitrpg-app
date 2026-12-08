# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - REKOMENDATOR ZESTAWU I BUILDY (v3.0 Beta 1.8, specyfikacja wybranych funkcji rozdz. 3 i 6).

Rekomendator „Znajdź najlepszy zestaw”: spośród posiadanego wyposażenia wybiera komplet na 10 slotów, oceniany
PRAWDZIWYM kalkulatorem statystyk (fitrpg_rpg_items.char_stats - archetypy, zestawy 2/4/5, wady, broń dwuręczna, dwie
bronie, tarcza, pet i drzewko, limity statystyk; od Bety 1.17 także szacunek cech sytuacyjnych i efektu kompletu 5/5).
Tryby: "cp" (Moc bojowa), "dmg" (obrażenia: DPS x oczekiwany mnożnik krytyka x cechy sytuacyjne), "surv"
(przeżywalność: wewnętrzna ocena „efektywnego HP” - tylko do rankingu, nie statystyka).
Algorytm: zawężenie kandydatów w slotach, potem przeszukiwanie wiązką (stałe RECO_* w balansie). Nic nie zakłada -
interfejs pokazuje wynik, a założenie (apply_set) wymaga potwierdzenia i sprawdza egzemplarze jeszcze raz.

Buildy (rpg["builds"], poza dziennikiem, łączone per build z usunięciami jako „tombstone”):
  zapisany  - egzemplarze (iid) w 10 slotach + aktywny pet: „Załóż build” zakłada wszystko naraz albo nic,
  planowany - definicje z Kolekcji z docelową jakością i poziomem (bez posiadania): szacowana Moc bojowa (bez zaklęć),
              co już masz, czego brakuje, koszt ulepszeń do celu.
Ani rekomendator, ani buildy nie tworzą zdarzeń RPG, nie zmieniają XP i nie kopiują przedmiotów (tylko identyfikatory).
"""
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R

ARMOR = list(B.ARMOR_SLOTS)
ORDER = ARMOR + ["mainHand", "offHand", "neck", "ring1", "ring2"]     # najpierw zbroja (premie zestawów), potem reszta
MODES = {"cp": "Uniwersalny", "dmg": "Obrażenia", "surv": "Przeżywalność"}


# ------------------------------------------------------------------------------------------------
#  OCENA
# ------------------------------------------------------------------------------------------------
def score(final, mode):
    """Beta 1.17: wszystkie tryby z tych samych wartości co Moc bojowa (RI.char_stats) - z premiami zestawów 2/5 i 4/5,
    szacunkiem cech sytuacyjnych i efektu kompletu 5/5 (offEst / ehpEst)."""
    if mode == "dmg":
        return final["offEst"]
    if mode == "surv":
        res = [final[k] for k in B.RES_KEYS if k != "resPhys"]
        return final["ehpEst"] * (1 + 0.25 * sum(res) / max(1, len(res))) * (1 + 0.5 * final["lifesteal"])
    return final["cp"]


def _eq(state_items):
    return {s: {"def": it["def"], "q": it["q"], "lvl": it.get("lvl", 0), "ench": it.get("ench", [])}
            for s, it in state_items.items() if it}


def evaluate(items, pet, tree, mode):
    cs = I.char_stats(_eq(items), pet, tree)
    return score(cs["final"], mode), cs


def valid(items):
    """Reguły slotów: broń dwuręczna zajmuje lewą rękę, ten sam egzemplarz tylko raz, każdy przedmiot w pasującym slocie."""
    seen = set()
    for s, it in items.items():
        if not it:
            continue
        if it["iid"] in seen or s not in I.slots_for(I.DEFS[it["def"]]):
            return False
        seen.add(it["iid"])
    m = items.get("mainHand")
    if m and I.DEFS[m["def"]].get("hands") == 2 and items.get("offHand"):
        return False
    return True


# ------------------------------------------------------------------------------------------------
#  REKOMENDATOR
# ------------------------------------------------------------------------------------------------
def _sig(it):
    return (it["def"], int(it["q"]), int(it.get("lvl", 0)), tuple((x["e"], round(float(x["v"]), 5)) for x in it.get("ench", [])))


def candidates(owned, current, favs, pet, tree, mode, k=None):
    """Kandydaci w każdym slocie: najlepsi wg wkładu (obecne wyposażenie z tym jednym slotem zamienionym), obecny
    przedmiot, ulubione i najlepsza część każdego zestawu, który ma części w co najmniej 2 slotach. Identyczne
    egzemplarze (definicja, jakość, poziom, zaklęcia) liczone raz."""
    k = k or B.RECO_CANDIDATES
    reps = {}
    for it in sorted(owned, key=lambda x: (x["iid"] not in current.values(), x["iid"] not in favs, x["iid"])):
        reps.setdefault(_sig(it), it)
    uniq = list(reps.values())
    cur_items = {s: next((x for x in owned if x["iid"] == iid), None) for s, iid in current.items()}
    sets_slots = {}
    for it in uniq:
        d = I.DEFS[it["def"]]
        if d.get("set"):
            sets_slots.setdefault(d["set"], set()).add(d["slot"])
    out = {}
    for s in ORDER:
        scored = []
        for it in uniq:
            if s not in I.slots_for(I.DEFS[it["def"]]):
                continue
            trial = dict(cur_items, **{s: it})
            if s == "mainHand" and I.DEFS[it["def"]].get("hands") == 2:
                trial["offHand"] = None
            if s == "offHand" and trial.get("mainHand") and I.DEFS[trial["mainHand"]["def"]].get("hands") == 2:
                trial["mainHand"] = None
            trial = {x: v for x, v in trial.items() if v and (x == s or v["iid"] != it["iid"])}
            scored.append((evaluate(trial, pet, tree, mode)[0], it))
        scored.sort(key=lambda x: (-x[0], x[1]["iid"]))
        keep = [it for _, it in scored[:k]]
        extra = [it for _, it in scored if it["iid"] in favs or it["iid"] == current.get(s)]
        if s in ARMOR:                                  # najlepsza część każdego zestawu do złożenia (2+ sloty)
            best_set = {}
            for _, it in scored:
                st = I.DEFS[it["def"]].get("set")
                if st and len(sets_slots.get(st, ())) >= 2 and st not in best_set:
                    best_set[st] = it
            extra += list(best_set.values())
        seen, lst = set(), []
        for it in keep + extra:
            if it["iid"] not in seen:
                seen.add(it["iid"])
                lst.append(it)
        out[s] = lst
    return out


def search(cands, pet, tree, mode, beam=None):
    """Przeszukiwanie wiązką po slotach (kolejność ORDER). Stan = {slot: egzemplarz}; ocena każdego stanu przez
    char_stats. Różnorodność: najwyżej RECO_SET_SPREAD stanów o tym samym układzie zestawów zbroi przed dopełnieniem."""
    beam = beam or B.RECO_BEAM
    states = [({}, 0.0)]
    for s in ORDER:
        nxt = []
        for items, _ in states:
            opts = [None] + cands.get(s, [])
            for it in opts:
                if it is not None and any(v["iid"] == it["iid"] for v in items.values()):
                    continue
                st = dict(items)
                if it is not None:
                    st[s] = it
                    if s == "offHand" and st.get("mainHand") and I.DEFS[st["mainHand"]["def"]].get("hands") == 2:
                        continue
                if not valid(st):
                    continue
                nxt.append((st, evaluate(st, pet, tree, mode)[0]))
        nxt.sort(key=lambda x: -x[1])
        picked, per = [], {}
        for st, sc in nxt:
            key = tuple(sorted(I.DEFS[v["def"]].get("set", "") for x, v in st.items() if x in ARMOR))
            if per.get(key, 0) < B.RECO_SET_SPREAD:
                per[key] = per.get(key, 0) + 1
                picked.append((st, sc))
            if len(picked) >= beam:
                break
        for x in nxt:                                   # dopełnienie wiązki najlepszymi pozostałymi
            if len(picked) >= beam:
                break
            if not any(x[0] is p[0] for p in picked):
                picked.append(x)
        states = picked
    return states


def recommend(rpg, mode, pet=None, tree=None):
    """Najlepszy zestaw z posiadanych przedmiotów. Zwraca dict: mode, cur (ocena i statystyki), best (ocena,
    statystyki, sloty -> iid), changes [(slot, stary iid, nowy iid)]. Nic nie zmienia w danych."""
    mode = mode if mode in MODES else "cp"
    st = R.state(rpg)
    owned = [it for it in R.owned_items(st).values() if I.is_equipment(I.DEFS[it["def"]])]
    current = dict(st["equipment"])
    favs = {iid for iid in (rpg.get("itemMeta") or {}) if R.meta(rpg, iid)["fav"]}
    cur_items = {s: st["items"][iid] for s, iid in current.items() if iid in st["items"]}
    cur_score, cur_cs = evaluate(cur_items, pet, tree, mode)
    cands = candidates(owned, current, favs, pet, tree, mode)
    best_items, best_score = search(cands, pet, tree, mode)[0]
    if best_score <= cur_score + 1e-9:                  # obecny zestaw jest najlepszy (albo lepszego nie znaleziono)
        best_items, best_score = cur_items, cur_score
    best_cs = evaluate(best_items, pet, tree, mode)[1]
    best = {s: (best_items[s]["iid"] if best_items.get(s) else None) for s in B.SLOTS}
    changes = [(s, current.get(s), best[s]) for s in B.SLOTS if current.get(s) != best[s]]
    return dict(mode=mode, cur=dict(score=cur_score, cs=cur_cs), best=dict(score=best_score, cs=best_cs, slots=best),
                changes=changes)


def apply_set(rpg, slots, now=None):
    """Założenie całego zestawu {slot: iid albo None} - po potwierdzeniu. Sprawdza jeszcze raz, że każdy egzemplarz
    nadal jest w ekwipunku i pasuje do slotu (broń dwuręczna = pusta lewa ręka). Wszystko albo nic. (True, None) albo
    (False, powód)."""
    st = R.state(rpg)
    items = {}
    for s in B.SLOTS:
        iid = slots.get(s)
        if not iid:
            continue
        it = st["items"].get(iid)
        if not it or it["state"] not in ("inventory", "equipped"):
            return False, "Jednego z przedmiotów zestawu już nie masz (sprzedany albo zużyty) - wyszukaj zestaw jeszcze raz."
        items[s] = it
    if not valid(items):
        return False, "Ten zestaw nie pasuje do slotów (np. broń dwuręczna i przedmiot w lewej ręce)."
    at = now or R.now_iso()
    for s in B.SLOTS:
        want = items[s]["iid"] if s in items else None
        if st["equipment"].get(s) != want:
            R._set_slot(rpg, s, want, at)
    return True, None


# ------------------------------------------------------------------------------------------------
#  BUILDY
# ------------------------------------------------------------------------------------------------
def builds(rpg):
    """Buildy bez usuniętych, od najnowszych: [(id, build)]."""
    bs = [(bid, b) for bid, b in (rpg.get("builds") or {}).items() if isinstance(b, dict) and not b.get("del")]
    bs.sort(key=lambda x: x[1].get("at", ""), reverse=True)
    return sorted(bs, key=lambda x: not x[1].get("fav"))      # ulubione na górze, w grupach najnowsze najpierw


def _clean(s, n):
    return " ".join(str(s or "").split())[:n]


def _put(rpg, bid, b, now):
    b["at"] = now or R.now_iso()
    rpg.setdefault("builds", {})[bid] = b
    R.touch(rpg)


def save_current(rpg, name, note="", bid=None, now=None):
    """Zapisany build z obecnego wyposażenia i aktywnego peta (tylko identyfikatory). bid - nadpisanie istniejącego
    zapisanego buildu (świadomy ponowny zapis). (True, id) albo (False, powód)."""
    name = _clean(name, B.BUILD_NAME_MAX)
    if not name:
        return False, "Podaj nazwę buildu."
    if bid is None and len(builds(rpg)) >= B.BUILDS_MAX:
        return False, f"Możesz mieć najwyżej {B.BUILDS_MAX} buildów - usuń któryś, żeby zapisać nowy."
    old = (rpg.get("builds") or {}).get(bid) if bid else None
    if bid and (not old or old.get("del") or old.get("kind") != "saved"):
        return False, "Nie ma takiego zapisanego buildu."
    st = R.state(rpg)
    slots = {s: st["equipment"].get(s) for s in B.SLOTS}
    b = dict(kind="saved", name=name, note=_clean(note, B.BUILD_NOTE_MAX), slots=slots,
             pet=(rpg.get("pet") or {}).get("id") if st.get("pet_active") else None, fav=bool(old and old.get("fav")))
    bid = bid or "b-" + secrets.token_hex(5)
    _put(rpg, bid, b, now)
    return True, bid


def new_plan(rpg, name, note="", now=None):
    name = _clean(name, B.BUILD_NAME_MAX)
    if not name:
        return False, "Podaj nazwę buildu."
    if len(builds(rpg)) >= B.BUILDS_MAX:
        return False, f"Możesz mieć najwyżej {B.BUILDS_MAX} buildów - usuń któryś, żeby zapisać nowy."
    bid = "b-" + secrets.token_hex(5)
    _put(rpg, bid, dict(kind="plan", name=name, note=_clean(note, B.BUILD_NOTE_MAX), plan={}, fav=False), now)
    return True, bid


def _get(rpg, bid):
    b = (rpg.get("builds") or {}).get(bid)
    return b if isinstance(b, dict) and not b.get("del") else None


def edit(rpg, bid, name=None, note=None, fav=None, now=None):
    b = _get(rpg, bid)
    if not b:
        return False, "Nie ma takiego buildu."
    b = dict(b)
    if name is not None:
        if not _clean(name, B.BUILD_NAME_MAX):
            return False, "Podaj nazwę buildu."
        b["name"] = _clean(name, B.BUILD_NAME_MAX)
    if note is not None:
        b["note"] = _clean(note, B.BUILD_NOTE_MAX)
    if fav is not None:
        b["fav"] = bool(fav)
    _put(rpg, bid, b, now)
    return True, None


def delete(rpg, bid, now=None):
    if not _get(rpg, bid):
        return False, "Nie ma takiego buildu."
    _put(rpg, bid, {"del": True}, now)                  # „tombstone” - usunięcie dociera na drugi telefon
    return True, None


def plan_slot(rpg, bid, slot, def_id=None, q=1, lvl=0, now=None):
    """Planowany build: definicja z Kolekcji w slocie z docelową jakością i poziomem (def_id=None czyści slot)."""
    b = _get(rpg, bid)
    if not b or b.get("kind") != "plan":
        return False, "Nie ma takiego planowanego buildu."
    plan = dict(b.get("plan") or {})
    if def_id:
        d = I.DEFS.get(def_id)
        if not d or slot not in I.slots_for(d):
            return False, "Ten przedmiot nie pasuje do tego slotu."
        q = int(q) if int(q) in d["qualities"] else d["qualities"][0]
        plan[slot] = dict(def_id=def_id, q=q, lvl=max(0, min(B.LEVEL_MAX, int(lvl))))
        if slot == "mainHand" and d.get("hands") == 2:
            plan.pop("offHand", None)
        if slot == "offHand":
            m = plan.get("mainHand")
            if m and I.DEFS[m["def_id"]].get("hands") == 2:
                return False, "W planie jest broń dwuręczna - lewa ręka musi zostać pusta."
    else:
        plan.pop(slot, None)
    _put(rpg, bid, dict(b, plan=plan), now)
    return True, None


def saved_view(rpg, b, pet=None, tree=None):
    """Zapisany build: sloty z egzemplarzami (albo „brakuje”), Moc bojowa zestawu (tylko z posiadanych)."""
    st = R.state(rpg)
    slots, have, missing = {}, {}, []
    for s in B.SLOTS:
        iid = (b.get("slots") or {}).get(s)
        it = st["items"].get(iid) if iid else None
        ok = bool(it and it["state"] in ("inventory", "equipped"))
        slots[s] = dict(iid=iid, ok=ok, def_id=it["def"] if it else None, q=int(it["q"]) if it else 0,
                        lvl=int(it.get("lvl", 0)) if it else 0, ench=len(it.get("ench", [])) if it else 0)
        if iid and not ok:
            missing.append(s)
        elif ok:
            have[s] = it
    cp = I.char_stats(_eq(have), pet, tree)["final"]["cp"]
    worn = all(st["equipment"].get(s) == (b.get("slots") or {}).get(s) for s in B.SLOTS)
    return dict(slots=slots, missing=missing, cp=cp, worn=worn)


def equip_saved(rpg, bid, partial=False, now=None):
    """Załóż zapisany build: brak któregoś egzemplarza = nic (chyba że partial=True - wtedy tylko dostępne części,
    puste sloty buildu zostają puste). Aktywny pet buildu, jeśli nadal jest. (True, lista brakujących) albo (False, powód)."""
    b = _get(rpg, bid)
    if not b or b.get("kind") != "saved":
        return False, "Nie ma takiego zapisanego buildu."
    v = saved_view(rpg, b)
    if v["missing"] and not partial:
        return False, "missing"
    slots = {s: x["iid"] for s, x in v["slots"].items() if x["ok"]}
    ok, why = apply_set(rpg, slots, now)
    if not ok:
        return False, why
    pid = b.get("pet")
    st = R.state(rpg)
    if pid and pid in st["pets"] and st["pets"][pid]["state"] == "ok" and (rpg.get("pet") or {}).get("id") != pid:
        rpg["pet"] = {"id": pid, "at": now or R.now_iso()}
        R.touch(rpg)
    return True, v["missing"]


def upgrade_path(def_id, q0, l0, q1, l1):
    """Suma kosztów ulepszeń od (q0, l0) do (q1, l1) wg RI.upgrade_cost (poziomy, potem jakość z L10 -> L0).
    {(surowiec, jakość): sztuk}, Uranit, monety; None, gdy cel jest niżej niż stan."""
    if (q1, l1) < (q0, l0):
        return None
    mats, ur, coins, q, l = {}, 0, 0, q0, l0
    for _ in range(80):
        if (q, l) >= (q1, l1):
            break
        c = I.upgrade_cost(def_id, q, l)
        if not c or c["kind"] == "max":
            break
        for m, qq, n in c["mats"]:
            mats[(m, qq)] = mats.get((m, qq), 0) + n
        ur += c["uranit"]
        coins += c["coins"]
        q, l = c["to"]
    return dict(mats=mats, uranit=ur, coins=coins)


def plan_view(rpg, b, pet=None, tree=None):
    """Planowany build: szacowana Moc bojowa (bez zaklęć), dla każdego slotu - czy definicja jest odkryta, czy masz
    egzemplarz (najlepszy: jakość i poziom), koszt ulepszeń do celu, brakujące części zestawów."""
    st = R.state(rpg)
    disc = {d for d, _ in st["discovered"]}
    owned = {}
    for it in R.owned_items(st).values():
        cur = owned.get(it["def"])
        if not cur or (int(it["q"]), int(it.get("lvl", 0))) > (int(cur["q"]), int(cur.get("lvl", 0))):
            owned[it["def"]] = it
    slots, eq = {}, {}
    for s in B.SLOTS:
        p = (b.get("plan") or {}).get(s)
        if not p:
            slots[s] = None
            continue
        it = owned.get(p["def_id"])
        path = upgrade_path(p["def_id"], int(it["q"]), int(it.get("lvl", 0)), p["q"], p["lvl"]) if it else None
        slots[s] = dict(p, discovered=p["def_id"] in disc, have=bool(it), iid=it["iid"] if it else None,
                        have_q=int(it["q"]) if it else 0, have_lvl=int(it.get("lvl", 0)) if it else 0,
                        done=bool(it) and (int(it["q"]), int(it.get("lvl", 0))) >= (p["q"], p["lvl"]), path=path)
        eq[s] = {"def": p["def_id"], "q": p["q"], "lvl": p["lvl"], "ench": []}
    cp = I.char_stats(eq, pet, tree)["final"]["cp"] if eq else 0.0
    return dict(slots=slots, cp_est=cp)


def plan_matches(rpg, def_id):
    """Nazwy planowanych buildów, w których jest ta definicja (etykieta „Pasuje do buildu” na ekranie nagród)."""
    return [b["name"] for _, b in builds(rpg) if b.get("kind") == "plan"
            and any(p.get("def_id") == def_id for p in (b.get("plan") or {}).values())]
