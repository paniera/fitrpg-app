# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - ZAKLINACZ (specyfikacja v3.0, rozdz. 14, 16.7, 22.8, 24.6) - v3.0 Beta 1.2.

Trzy czynności (stałe: fitrpg_rpg_balans - ENCHANT_*, EXTRACT_COINS, APPLY_SCROLL_COINS; losowanie:
fitrpg_rpg_economy.roll_enchants; zakresy: fitrpg_rpg_items.enchant_range):
  - pełne przelosowanie zaklęć: 1-5 Magicznych Esencji + 50 x jakość x esencje monet. Wszystkie obecne zaklęcia
    znikają, nowe losowanie daje 0-3 zaklęć (5/70/20/5%), także ujemne. Więcej esencji = wyższe wartości zaklęć
    dodatnich (nie więcej zaklęć i nie mniej ujemnych),
  - wyciągnięcie zaklęcia do Magicznego Zwoju: 1 esencja + 100 x jakość monet, przedmiot jest NISZCZONY, zwój
    zapisuje dokładny rodzaj, znak, wartość i jakość źródła,
  - nałożenie zwoju: 1 esencja + 100 x jakość celu monet, cel zgodny z rodzajem zaklęcia i o jakości nie wyższej
    niż jakość zwoju; dodaje zaklęcie albo zastępuje wybrane (przy 3 zaklęciach - trzeba wybrać).

Każda czynność to jedno zdarzenie „enchant” w dzienniku RPG (fitrpg_rpg_storage) - w całości albo wcale. Wynik
losowania (ziarno i zaklęcia) jest zapisany w zdarzeniu i w historii przedmiotu. Podwójne dotknięcie nie wykona
dwóch czynności: zdarzenie ma klucz z interfejsu (token), a każda czynność sprawdza zaklęcia „sprzed”.
Zużycie esencji z nagrody i zaklęcie / zniszczenie przedmiotu z nagrody blokują cofnięcie wpisu źródłowego.
Warstwa RPG nie wpływa na XP ani na trening.
"""
import random
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_blacksmith as RK
import fitrpg_rpg_economy as E
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R

ESSENCE = R.ESSENCE
rollback = RK.rollback                                   # usunięcie zdarzenia po nieudanym zapisie (wspólne z kowalem)


def essences(st):
    return R.stacks(st).get(ESSENCE, 0)


def _owned(st, iid):
    it = st["items"].get(iid)
    return it if it and it["state"] in ("inventory", "equipped") else None


def _item_or_why(st, iid):
    it = _owned(st, iid)
    if not it:
        return None, "Nie masz już tego przedmiotu."
    if not I.enchantable(I.DEFS.get(it["def"])):
        return None, "Zaklinacz pracuje tylko na wyposażeniu: broni, zbrojach, tarczach, katalizatorach i biżuterii."
    return it, None


def _costs(st, coins, k):
    have_e, have_c = essences(st), st["coins"]
    ok_e, ok_c = have_e >= k, have_c >= coins
    why = None
    if not ok_e:
        why = f"Brakuje Magicznej Esencji: masz {have_e}, potrzeba {k}."
    elif not ok_c:
        why = f"Brakuje monet: masz {have_c}, potrzeba {coins}."
    return dict(k=k, coins=coins, ess_have=have_e, ess_ok=ok_e, coins_have=have_c, coins_ok=ok_c, ok=ok_e and ok_c, why=why)


def pool_rows(def_id, q):
    """Pula zaklęć przedmiotu z zakresami dla jakości (rozdz. 14.5, 14.7)."""
    out = []
    for eid in I.pool_of(I.DEFS[def_id]):
        stat, pos, neg = I.enchant_range(eid, q)
        out.append(dict(e=eid, label=I.stat_label(stat), pos=[I.fmt_stat(stat, pos[0]), I.fmt_stat(stat, pos[1])],
                        neg=[I.fmt_stat(stat, neg[0]), I.fmt_stat(stat, neg[1])]))
    return out


# ------------------------------------------------------------------------------------------------
#  PEŁNE PRZELOSOWANIE (rozdz. 14.3, 14.4)
# ------------------------------------------------------------------------------------------------
def reroll_plan(rpg, iid, k=1):
    st = R.state(rpg)
    it, why = _item_or_why(st, iid)
    if not it:
        return dict(ok=False, why=why)
    k = max(1, min(B.ENCHANT_ESSENCE_MAX, int(k)))
    q = int(it["q"])
    c = _costs(st, B.ENCHANT_COINS * q * k, k)
    return dict(c, iid=iid, op="reroll", q=q, frm=list(it.get("ench") or []),
                kmax=max(1, min(B.ENCHANT_ESSENCE_MAX, c["ess_have"])), power=B.ENCHANT_POWER[k])


def _commit(rpg, ev):
    """Dopisanie zdarzenia i sprawdzenie, że zostało zastosowane (wszystko albo nic). Zwraca (True, zdarzenie)."""
    if not R.add_event(rpg, ev):
        return False, "Ta czynność została już wykonana."
    x = next((y for y in R.state(rpg)["enchants"] if y["id"] == ev["id"]), None)
    if not x or not x["ok"]:                             # nie powinno się zdarzyć (plan sprawdzał) - wycofanie
        rollback(rpg, ev["id"])
        return False, "Nie udało się: " + ((x or {}).get("why") or "nieznany błąd") + "."
    return True, ev


def _expect_ok(it, expect):
    return expect is None or R.ench_key(expect) == R.ench_key(it.get("ench"))


def reroll(rpg, iid, k=1, token=None, expect=None, now=None, seed=None):
    """Pełne przelosowanie zaklęć za k esencji. expect = zaklęcia widziane w interfejsie (drugie dotknięcie po
    zmianie nic nie robi). Zwraca (True, zdarzenie) albo (False, powód)."""
    plan = reroll_plan(rpg, iid, k)
    if "frm" in plan and not _expect_ok(R.state(rpg)["items"][iid], expect):
        return False, "Zaklęcia tego przedmiotu już się zmieniły - karta pokazuje teraz aktualny stan."
    if not plan["ok"]:
        return False, plan["why"]
    it = R.state(rpg)["items"][iid]
    seed = int(seed) if seed is not None else secrets.randbits(62)
    to = E.roll_enchants(random.Random(seed), it["def"], plan["q"], plan["k"])
    tok = str(token or secrets.token_hex(8))
    ev = dict(t="enchant", id="en:" + tok, kind="reroll", iid=iid, q=plan["q"], frm=plan["frm"], to=to, k=plan["k"],
              coins=plan["coins"], seed=seed, at=now or R.now_iso())
    return _commit(rpg, ev)


# ------------------------------------------------------------------------------------------------
#  MAGICZNY ZWÓJ: WYCIĄGNIĘCIE (rozdz. 14.8) I NAŁOŻENIE (rozdz. 14.9)
# ------------------------------------------------------------------------------------------------
def extract_plan(rpg, iid, idx=0):
    st = R.state(rpg)
    it, why = _item_or_why(st, iid)
    if not it:
        return dict(ok=False, why=why)
    cur = list(it.get("ench") or [])
    if not cur:
        return dict(ok=False, why="Ten przedmiot nie ma zaklęć - nie ma czego wyciągnąć do zwoju.")
    if R.is_locked(rpg, iid):                            # Beta 1.8: wyciągnięcie niszczy przedmiot - kłódka chroni
        return dict(ok=False, why="Ten przedmiot jest zablokowany (kłódka) - wyciągnięcie zaklęcia zniszczyłoby go. "
                                  "Odblokuj go na karcie przedmiotu, jeśli naprawdę tego chcesz.")
    idx = int(idx)
    if not 0 <= idx < len(cur):
        return dict(ok=False, why="Wybierz zaklęcie do wyciągnięcia.")
    q = int(it["q"])
    c = _costs(st, B.EXTRACT_COINS * q, 1)
    slot = next((s for s, x in st["equipment"].items() if x == iid), "")
    return dict(c, iid=iid, op="extract", q=q, frm=cur, idx=idx, pick=cur[idx], equipped=slot)


def extract(rpg, iid, idx, token=None, expect=None, now=None):
    """Wyciągnięcie zaklęcia nr idx do Magicznego Zwoju - przedmiot zostaje zniszczony. Zwraca (True, zdarzenie)."""
    plan = extract_plan(rpg, iid, idx)
    if "frm" in plan and not _expect_ok(R.state(rpg)["items"][iid], expect):
        return False, "Zaklęcia tego przedmiotu już się zmieniły - karta pokazuje teraz aktualny stan."
    if not plan["ok"]:
        return False, plan["why"]
    tok = str(token or secrets.token_hex(8))
    it = R.state(rpg)["items"][iid]
    pick = plan["pick"]
    ev = dict(t="enchant", id="en:" + tok, kind="extract", iid=iid, q=plan["q"], frm=plan["frm"], idx=plan["idx"], k=1,
              coins=plan["coins"], at=now or R.now_iso(),
              out=dict(iid="it-" + R.h12("scroll", rpg.get("uid", ""), tok), q=plan["q"], e=pick["e"],
                       v=round(float(pick["v"]), 5), srcDef=it["def"]))
    # założony przedmiot znika z postaci sam (zniszczony egzemplarz nie jest już „założony” w stanie z dziennika) -
    # bez zmiany wyposażenia wycofanie po nieudanym zapisie przywraca też założenie
    return _commit(rpg, ev)


def scroll_targets(rpg, scroll_iid):
    """Przedmioty, na które można nałożyć zwój: zgodny rodzaj zaklęcia (pula slotu) i jakość nie wyższa niż zwoju.
    Zwraca (zwój, [(egzemplarz, powód albo None)])."""
    st = R.state(rpg)
    sc = st["items"].get(scroll_iid)
    if not sc or sc["state"] != "inventory" or not sc.get("scroll"):
        return None, []
    out = []
    for it in R.owned_items(st).values():
        d = I.DEFS[it["def"]]
        if not I.enchantable(d):
            continue
        why = None
        if sc["scroll"]["e"] not in I.pool_of(d):
            why = "to zaklęcie nie pasuje do tego rodzaju przedmiotu"
        elif int(it["q"]) > int(sc["q"]):
            why = f"jakość przedmiotu wyższa niż zwoju ({B.QUALITY_NAMES[int(sc['q'])]})"
        out.append((it, why))
    return sc, out


def apply_plan(rpg, scroll_iid, target_iid, replace=-1):
    st = R.state(rpg)
    sc = st["items"].get(scroll_iid)
    if not sc or sc["state"] != "inventory" or not sc.get("scroll"):
        return dict(ok=False, why="Nie masz już tego zwoju.")
    it, why = _item_or_why(st, target_iid)
    if not it:
        return dict(ok=False, why=why)
    d, s = I.DEFS[it["def"]], sc["scroll"]
    if s["e"] not in I.pool_of(d):
        return dict(ok=False, why="To zaklęcie nie pasuje do tego rodzaju przedmiotu.")
    if int(it["q"]) > int(sc["q"]):
        return dict(ok=False, why=f"Zwój z przedmiotu jakości {B.QUALITY_NAMES[int(sc['q'])]} można nałożyć tylko na "
                                  f"przedmiot tej samej albo niższej jakości.")
    cur, replace = list(it.get("ench") or []), int(replace)
    same = next((i for i, x in enumerate(cur) if x["e"] == s["e"]), None)
    need_pick = None
    if same is not None and replace != same:
        need_pick = f"Przedmiot ma już zaklęcie tego rodzaju - zwój może zastąpić tylko je."
    elif replace == -1 and len(cur) >= B.ENCHANT_MAX:
        need_pick = "Przedmiot ma już 3 zaklęcia - wybierz, które zastąpić."
    elif not -1 <= replace < len(cur):
        need_pick = "Wybierz zaklęcie do zastąpienia."
    new = cur[:replace] + [dict(e=s["e"], v=s["v"])] + cur[replace + 1:] if replace >= 0 else cur + [dict(e=s["e"], v=s["v"])]
    c = _costs(st, B.APPLY_SCROLL_COINS * int(it["q"]), 1)
    if need_pick:
        c.update(ok=False, why=need_pick)
    return dict(c, iid=target_iid, scroll=scroll_iid, op="apply", q=int(it["q"]), frm=cur, to=new, replace=replace,
                same=same, need_replace=len(cur) >= B.ENCHANT_MAX or same is not None)


def apply_scroll(rpg, scroll_iid, target_iid, replace=-1, token=None, expect=None, now=None):
    """Nałożenie zwoju na przedmiot (dodanie albo zastąpienie zaklęcia nr replace). Zwraca (True, zdarzenie)."""
    plan = apply_plan(rpg, scroll_iid, target_iid, replace)
    if "frm" in plan and not _expect_ok(R.state(rpg)["items"][target_iid], expect):
        return False, "Zaklęcia tego przedmiotu już się zmieniły - karta pokazuje teraz aktualny stan."
    if not plan["ok"]:
        return False, plan["why"]
    tok = str(token or secrets.token_hex(8))
    ev = dict(t="enchant", id="en:" + tok, kind="apply", iid=target_iid, scroll=scroll_iid, q=plan["q"], frm=plan["frm"],
              to=plan["to"], replace=plan["replace"], k=1, coins=plan["coins"], at=now or R.now_iso())
    return _commit(rpg, ev)


def conflicts(rpg):
    """Czynności zaklinacza niezastosowane po połączeniu danych z dwóch telefonów (bez przyjętych do wiadomości)."""
    flags = rpg.get("flags") or {}
    return [x for x in R.state(rpg)["enchant_conflicts"] if not flags.get("ack:" + x["id"])]
