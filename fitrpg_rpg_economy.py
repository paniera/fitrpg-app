# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - NAGRODY RPG I HANDEL (specyfikacja v3.0, rozdz. 10, 11, 13.4, 22.9).

sync_rewards(data) - jedno wywołanie po każdej zmianie historii (zapis ćwiczenia, dungeon, zadania, cofnięcie,
połączenie danych). Przegląda wpisy od chwili aktywacji RPG i dla każdego, który nie ma jeszcze nagrody, tworzy ją
deterministycznie (ziarno = profil RPG + eid wpisu), a nagrody wpisów, które zniknęły z historii, cofa (o ile są
nienaruszone). Nie zmienia XP ani niczego w dotychczasowych danych - czyta tylko XP serii zapisane we wpisie.

Źródła nagród:
  wpis ćwiczenia (także etap dungeonu)  -> monety: floor(XP serii / 12) x 0,8-1,2 (+ wkład w wyklucie jajek);
                                           od Bety 1.6 także surowce: XP / 250 (rzut na resztę, maks. 3, Q1-Q3),
  nagroda za zadanie (wpis w historii)  -> monety + 1-7 surowców maks. Q3 (+ 0,5% na jajko, raz dziennie),
  ukończenie dungeonu (wpis w historii) -> monety, surowce, szansa na wyposażenie, skarb, Uranit, esencję, jajko;
                                           pierwszy dungeon od aktywacji - gwarantowane jajko Q1,
  dzień treningowy przy regularności x1.20 -> 5 kryształów raz na dzień (Beta 1.3, rozdz. 15.1, 31.3).
Od Bety 1.4 nagroda za wpis, zadanie i dungeon niesie też XP aktywnego peta (pole "petxp", rozdz. 13.7).
Beta 1.6 (rebalans po audycie kodu): tylko aktywny katalog, surowce ważone recepturami i brakami celu ulepszania,
lista poszukiwanych (maks. 3) i ukryta ochrona przed pechem - liczniki z zapisanych nagród (storage.luck_step).
Zapisane nagrody się nie zmieniają (REWARD_SYSTEM_VERSION 2 dotyczy tylko nowych).
"""
import bisect
import math
import random
import secrets
from datetime import date, timedelta

import fitrpg_core as C
import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_katalog as K
import fitrpg_rpg_pets as P
import fitrpg_rpg_storage as R


# ------------------------------------------------------------------------------------------------
#  LOSOWANIA
# ------------------------------------------------------------------------------------------------
def pick_q(rng, table):
    """Jakość z rozkładu [p(Q1), p(Q2), ...] (jedno losowanie)."""
    x, acc = rng.random(), 0.0
    for i, p in enumerate(table):
        acc += p
        if x < acc:
            return i + 1
    return max(i + 1 for i, p in enumerate(table) if p > 0)


# v3.0 Beta 1.6: łup i handlarz losują tylko z AKTYWNEGO katalogu (32 surowce, aktywne wyposażenie); archiwalne
# definicje zostają w I.DEFS (stare partie i egzemplarze), ale nie wypadają.
STANDARD_MATS = list(I.ACTIVE_MATS)
TREASURE_DEFS = [d["id"] for d in I.DEFS.values() if d["category"] == "treasure"]


def _recipe_demand():
    """Zapotrzebowanie receptur AKTYWNEGO wyposażenia (Beta 1.6; archiwalne receptury nie zwiększają wag): jednostki
    surowca na ulepszenie poziomu wszystkich aktywnych definicji (główne wg proporcji x main_base, pomocniczy x
    sup_base). Waga bazowa losowania surowca z łupu - każdy z 32 aktywnych surowców ma wagę > 0."""
    w = {m: 0.0 for m in STANDARD_MATS}
    for did in I.ACTIVE_EQUIPMENT:
        r = I.DEFS[did]["recipe"]
        for m, ratio in r["primary"]:
            w["mat_" + m] += ratio * r["units"] * B.SMITH_LEVEL["main_base"]
        w["mat_" + r["support"]] += B.SMITH_LEVEL["sup_base"] * r["units"]
    keys = sorted(w)
    return keys, [w[k] for k in keys]


RECIPE_MATS, RECIPE_WEIGHTS = _recipe_demand()
_BASE_P = [x / sum(RECIPE_WEIGHTS) for x in RECIPE_WEIGHTS]


def _mix(deficit):
    """Rozkład losowania: (1 - S) x zapotrzebowanie receptur + S x braki (S = MAT_TARGET_SHARE), ale żaden surowiec
    ponad MAT_TARGET_MAX_MULT x swoja waga bazowa (nadwyżka rozdzielona proporcjonalnie na pozostałe)."""
    td = sum(deficit)
    if td <= 0:
        return list(_BASE_P)
    s = B.MAT_TARGET_SHARE
    goal = [(1 - s) * b + s * d / td for b, d in zip(_BASE_P, deficit)]
    cap = [B.MAT_TARGET_MAX_MULT * b for b in _BASE_P]
    p, fixed = list(goal), set()
    while True:
        free = [i for i in range(len(p)) if i not in fixed]
        mass = 1.0 - sum(p[i] for i in fixed)
        tot = sum(goal[i] for i in free)
        for i in free:
            p[i] = goal[i] * mass / tot
        over = [i for i in free if p[i] > cap[i] + 1e-12]
        if not over:
            return p
        for i in over:
            p[i] = cap[i]
            fixed.add(i)


def pick_material(rng, weights=None):
    """Jedna jednostka zwykłego surowca: jeden z 32 aktywnych, wg wag (domyślnie - zapotrzebowanie receptur)."""
    return rng.choices(RECIPE_MATS, weights or _BASE_P)[0]


def _needs_of(items, have):
    """Składniki następnego ulepszenia podanych egzemplarzy: [((surowiec, jakość), potrzeba, brakuje)] (bez Uranitu).
    have - stosy według aktywnych odpowiedników (archiwalny zapas liczy się do surowca, który zastępuje)."""
    need = {}
    for it in items:
        cost = I.upgrade_cost(it["def"], it["q"], it.get("lvl", 0))
        if not cost or cost["kind"] == "max":
            continue
        for m, q, n in cost["mats"]:
            k = ("mat_" + m, int(q))
            need[k] = need.get(k, 0) + int(n)
    return [(k, n, max(0, n - have.get(k, 0))) for k, n in need.items()]


def target_iid(st, rpg):
    """Cel ulepszania (Beta 1.6): egzemplarz wyposażenia z ekwipunku (założony albo nie) albo None."""
    iid = ((rpg or {}).get("target") or {}).get("iid")
    it = st["items"].get(iid) if iid else None
    if not it or it["state"] not in ("inventory", "equipped") or not I.is_equipment(I.DEFS[it["def"]]):
        return None
    return iid


def needs_for(st, rpg, max_q=6):
    """Braki do łupu celowanego (rebalans, rozdz. 4.3): (źródło, potrzeby). Priorytet: cel ulepszania (gdy da się go
    jeszcze ulepszyć) > założone wyposażenie > nic. Tylko składniki jakości <= max_q (np. tier dungeonu).
    st["have"] (symulacja w trybie developerskim) zastępuje stosy z dziennika."""
    have = st["have"] if "have" in st else R.stacks(st, canon=True)
    tid = target_iid(st, rpg)
    if tid:
        n = [x for x in _needs_of([st["items"][tid]], have) if x[0][1] <= max_q]
        if n:
            return "target", n
    eq = [st["items"][st["equipment"][s]] for s in B.SLOTS if st["equipment"].get(s) in st["items"]]
    n = [x for x in _needs_of(eq, have) if x[0][1] <= max_q]
    return ("equipped", n) if n else (None, [])


def gear_needs(st, rpg=None):
    """Zgodność (Beta 1.2-1.5): składniki następnego ulepszenia według priorytetu needs_for."""
    return needs_for(st, rpg)[1]


def mat_weights(st, rpg, max_q=6):
    """Wagi losowania rodzaju surowca dla jednej nagrody: receptury + braki (cel / założone) osiągalne w tej jakości."""
    _, needs = needs_for(st, rpg, max_q)
    miss = {}
    for (m, _q), _n, k in needs:
        if k > 0:
            miss[m] = miss.get(m, 0) + k
    return _mix([miss.get(m, 0) for m in RECIPE_MATS])


def _tier_max_q(tier):
    return max(i + 1 for i, p in enumerate(B.DG_MAT_QUALITY[tier]) if p > 0)


def _gear_mats(rng, st, rpg, src, tier):
    """Porcje dokładnie potrzebnego surowca (dungeon, rebalans rozdz. 4.3): losowanie ważone brakami (gdy niczego nie
    brakuje - potrzebą), jakość jak w recepturze, ale nie wyższa niż najwyższa jakość surowców tego tieru. Od Platyny
    dwa niezależne losowania, każde połowa zakresu. [] gdy nie ma ani celu, ani założonego wyposażenia z potrzebami."""
    if rng.random() >= B.DG_GEAR_MAT_CHANCE[tier]:
        return []
    source, needs = needs_for(st, rpg, _tier_max_q(tier))
    if not needs:
        return []
    lo, hi = B.DG_GEAR_MAT_COUNT[tier]
    rolls = 1
    if tier >= B.DG_GEAR_MAT_SPLIT_TIER:
        rolls, lo, hi = 2, -(-lo // 2), -(-hi // 2)
    miss = [x for x in needs if x[2] > 0]
    pool, weights = (miss, [x[2] for x in miss]) if miss else (needs, [x[1] for x in needs])
    out = []
    for k in range(rolls):
        (mid, q), _, _ = rng.choices(pool, weights)[0]
        out.append({"lot": "lt-" + (R.h12(src, "gear") if k == 0 else R.h12(src, "gear", k)), "def": mid, "q": q,
                    "n": rng.randint(lo, hi), "gear": True, "for": source})
    return out


_BY_SLOT = {}
for _did in I.ACTIVE_EQUIPMENT:
    _d = I.DEFS[_did]
    _BY_SLOT.setdefault((_d["category"], _d.get("slot")), []).append(_did)


def wish_ids(rpg):
    """Lista poszukiwanych (Beta 1.6): maks. 3 definicje AKTYWNEGO wyposażenia (archiwalne nie mają premii)."""
    out = []
    for d in ((rpg or {}).get("wish") or {}).get("ids") or []:
        if d in I.DEFS and I.is_equipment(I.DEFS[d]) and I.DEFS[d].get("active") and d not in out:
            out.append(d)
    return out[:B.WISHLIST_MAX]


def wish_chance(st, wish):
    """Szansa na definicję z listy przy udanym rzucie na wyposażenie: 25% + 4 pp za każdy dungeon z wyposażeniem bez
    żadnego celu, maks. 60%. Liczy się najmniejszy licznik z listy - nowo dodany cel nie dziedziczy „pecha” innych."""
    if not wish:
        return 0.0
    lv = (st.get("luck") or {}).get("wish", {})
    return min(B.WISH_MAX, B.WISH_BASE + B.WISH_STEP * min(lv.get(d, 0) for d in wish))


def _pick_drop(rng, st, wish):
    """Definicja wyposażenia z dungeonu: z listy poszukiwanych (szansa wish_chance; cele z większym licznikiem i cele
    bez egzemplarza mają większą wagę) albo z całej aktywnej puli."""
    x = rng.random()
    p = wish_chance(st, wish)
    if wish and x < p:
        lv = (st.get("luck") or {}).get("wish", {})
        owned = {it["def"] for it in st["items"].values() if it["state"] in ("inventory", "equipped")}
        w = [(B.WISH_BASE + B.WISH_STEP * lv.get(d, 0)) * (1.0 if d in owned else B.WISH_MISSING_WEIGHT) for d in wish]
        return rng.choices(wish, w)[0], p
    return pick_equipment(rng), p


def equip_quality(tier, st):
    """Rozkład jakości wyposażenia z dungeonu z ukrytą ochroną (Platyna / Elita): po QPITY_AFTER przedmiotach bez Q5/Q6
    +2 pp za każdy kolejny (maks. +12 pp) do Q5+Q6 (w ich proporcji), zabrane proporcjonalnie z Q1/Q2."""
    t = list(B.DG_EQUIP_QUALITY[tier])
    if tier not in B.QPITY_TIERS:
        return t, 0.0
    m = int((st.get("luck") or {}).get("q", 0))
    bonus = min(B.QPITY_MAX, B.QPITY_STEP * max(0, m - B.QPITY_AFTER), t[0] + t[1])
    if bonus <= 0:
        return t, 0.0
    hi, lo = t[4] + t[5], t[0] + t[1]
    t[4], t[5] = t[4] + bonus * t[4] / hi, t[5] + bonus * t[5] / hi
    t[0], t[1] = t[0] - bonus * t[0] / lo, t[1] - bonus * t[1] / lo
    return t, round(bonus, 4)


def set_target(rpg, iid, now=None):
    """Cel ulepszania (Beta 1.6): jeden egzemplarz wyposażenia z ekwipunku albo None (bez celu). (True, None) albo
    (False, powód). Mały stan z czasem zmiany - przy łączeniu danych nowsza zmiana wygrywa."""
    if iid:
        it = R.state(rpg)["items"].get(iid)
        if not it or it["state"] not in ("inventory", "equipped") or not I.is_equipment(I.DEFS[it["def"]]):
            return False, "Tego przedmiotu nie można ustawić jako celu ulepszania."
    rpg["target"] = {"iid": iid or None, "at": now or R.now_iso()}
    R.touch(rpg)
    return True, None


def toggle_wish(rpg, def_id, now=None):
    """Dodanie / usunięcie definicji z listy poszukiwanych (maks. 3, tylko aktywne wyposażenie). (True, lista) albo
    (False, powód). Usunięcie celu zeruje jego ukryty licznik (przy następnym dungeonie)."""
    d = I.DEFS.get(def_id)
    ids = wish_ids(rpg)
    if def_id in ids:
        ids.remove(def_id)
    else:
        if not d or not I.is_equipment(d):
            return False, "Szukać można tylko wyposażenia: broni, zbroi, tarcz, katalizatorów i biżuterii."
        if not d.get("active"):
            return False, "To archiwalny przedmiot - nie wypada już z dungeonów, więc nie można go szukać."
        if len(ids) >= B.WISHLIST_MAX:
            return False, f"Możesz szukać najwyżej {B.WISHLIST_MAX} przedmiotów naraz - najpierw usuń któryś z listy."
        ids.append(def_id)
    rpg["wish"] = {"ids": ids, "at": now or R.now_iso()}
    R.touch(rpg)
    return True, ids


def wish_status(rpg):
    """Lista poszukiwanych do interfejsu - bez procentów (ukryty system), tylko subtelna podpowiedź, gdy szansa rośnie."""
    st = R.state(rpg)
    ids = wish_ids(rpg)
    owned = {it["def"] for it in st["items"].values() if it["state"] in ("inventory", "equipped")}
    hot = wish_chance(st, ids) >= B.WISH_BASE + 3 * B.WISH_STEP - 1e-9
    return dict(ids=ids, max=B.WISHLIST_MAX, owned=[d for d in ids if d in owned],
                hint="Twoje poszukiwania przynoszą coraz lepsze rezultaty." if hot else None)


def pick_equipment(rng):
    """Rodzaj wyposażenia wg wag (Beta 1.6: zbroja 42%, broń 30%, biżuteria 20%, lewa ręka 8%), potem slot i definicja
    - równo, tylko z aktywnego katalogu."""
    x, acc, cat = rng.random(), 0.0, "armor"
    for c, w in B.EQUIP_TYPE_WEIGHTS:
        acc += w
        if x < acc:
            cat = c
            break
    slots = sorted(s for (c, s) in _BY_SLOT if c == cat)
    slot = rng.choice(slots)
    return rng.choice(sorted(_BY_SLOT[(cat, slot)]))


def _band(x, table):
    """Pasmo mocy rzutu (1-4) z jednej liczby losowej x i rozkładu [niska, średnia, wysoka, maks.]."""
    acc = 0.0
    for i, p in enumerate(table):
        acc += p
        if x < acc:
            return i + 1
    return max(i + 1 for i, p in enumerate(table) if p > 0)


def roll_enchants(rng, def_id, q, essences=1, at_least_one=False):
    """Zaklęcia (rozdz. 14.3-14.5): liczba 0-3 wg 5/70/20/5% (dla zaklętego łupu - co najmniej 1), rodzaj z puli slotu
    (bez powtórzeń), wartość z zakresu JAKOŚCI przedmiotu (poziom nie ma wpływu), znak dodatni 75%.
    Moc rzutu (niska / średnia / wysoka / maks.) wg liczby esencji - tylko dla zaklęć dodatnich; ujemne zawsze jak przy
    1 esencji. Kolejność losowań jest stała (4 liczby na zaklęcie), więc przy tym samym ziarnie liczba i rodzaje zaklęć
    nie zależą od liczby esencji - zmieniają się tylko wartości."""
    pool = I.pool_of(I.DEFS[def_id])
    if not pool:
        return []
    table = [(n, p) for n, p in B.ENCHANT_COUNT if not (at_least_one and n == 0)]
    tot = sum(p for _, p in table)
    x, acc, n = rng.random() * tot, 0.0, 1
    for k, p in table:
        acc += p
        if x < acc:
            n = k
            break
    out, used = [], set()
    power = B.ENCHANT_POWER[max(1, min(B.ENCHANT_ESSENCE_MAX, int(essences)))]
    for _ in range(min(n, B.ENCHANT_MAX)):
        choices = [e for e in pool if e not in used] or pool
        eid = rng.choice(sorted(choices))
        used.add(eid)
        stat, pos, neg = I.enchant_range(eid, q)
        xb, f0, xs = rng.random(), rng.random(), rng.random()
        positive = xs < B.ENCHANT_POSITIVE
        lo, hi = B.ENCHANT_BANDS[_band(xb, power if positive else B.ENCHANT_POWER[1]) - 1]
        f = lo + (hi - lo) * f0
        rngv = pos if positive else neg
        v = rngv[0] + (rngv[1] - rngv[0]) * f
        out.append({"e": eid, "v": round(v, 5)})
    return out


def roll_one_enchant(rng, def_id, q):
    """Dokładnie jedno zaklęcie (skrzynia, rozdz. 15.3): rodzaj z puli, znak dodatni 75%, moc jak przy 1 esencji.
    None, gdy przedmiot nie ma puli zaklęć."""
    pool = I.pool_of(I.DEFS[def_id])
    if not pool:
        return None
    eid = rng.choice(sorted(pool))
    _, pos, neg = I.enchant_range(eid, q)
    xb, f0, xs = rng.random(), rng.random(), rng.random()
    positive = xs < B.ENCHANT_POSITIVE
    lo, hi = B.ENCHANT_BANDS[_band(xb, B.ENCHANT_POWER[1]) - 1]
    rngv = pos if positive else neg
    return {"e": eid, "v": round(rngv[0] + (rngv[1] - rngv[0]) * (lo + (hi - lo) * f0), 5)}


# ------------------------------------------------------------------------------------------------
#  NAGRODY ZA ZDARZENIA
# ------------------------------------------------------------------------------------------------
def coins_for_xp(xp, rng):
    """Monety za wpis ćwiczenia (rozdz. 10.2): 0 poniżej 12 XP, inaczej max(1, round(floor(XP/12) x 0,8-1,2))."""
    if xp < B.COIN_XP_PER_COIN:
        return 0
    return max(1, int(round(math.floor(xp / B.COIN_XP_PER_COIN) * rng.uniform(*B.COIN_JITTER))))


def _egg(rng, q, src, since):
    goal = rng.choice(B.EGG_GOAL_TYPES)
    target = B.EGG_GOALS[q][B.EGG_GOAL_TYPES.index(goal)]
    return {"goal": goal, "target": target, "seed": rng.getrandbits(32), "since": since}


def _egg_contrib(h, kind, egg):
    """Wkład zdarzenia w cel wyklucia jajka (liczone tylko zdarzenia po zdobyciu jajka)."""
    g = egg["goal"]
    if kind == "dungeon":
        return 1.0 if g == "dungeons" else 0.0
    if kind != "exercise":
        return 0.0
    ex = C.EX_BY_ID.get(h.get("ex"))
    if ex is None:
        return 0.0
    sets = h.get("sets") or []
    if g == "reps":
        return float(sum(int(s.get("reps", 0) or 0) for s in sets)) if ex.mode == "R" else 0.0
    if g == "cardio":
        return sum((s.get("t", 0) or 0) / 60.0 for s in sets
                   if ex.mode in ("C", "D", "E") and (s.get("t", 0) or 0) >= B.EGG_CARDIO_MIN_SESSION)
    if g == "entries":
        return 1.0 if float(h.get("xp", 0) or 0) >= B.EGG_ENTRY_MIN_XP else 0.0
    return 0.0


def exercise_mat_count(xp, rng):
    """Surowce za wpis ćwiczenia (Beta 1.6): XP / 250 = część całkowita + rzut na resztę, maks. 3 (jeden rzut zawsze)."""
    x = max(0.0, float(xp)) / B.EXERCISE_MAT_XP
    n = int(math.floor(x))
    if rng.random() < x - n:
        n += 1
    return min(B.EXERCISE_MAT_MAX, n)


def _mats(rng, src, n, table, max_q=6, weights=None):
    """n jednostek surowców: każda z osobnym rzutem jakości; te same (surowiec, jakość) łączone w jedną partię.
    Od Bety 1.2 rodzaj surowca wg zapotrzebowania receptur, od Bety 1.6 tylko aktywne surowce i wagi z braków."""
    agg = {}
    for _ in range(n):
        mid = pick_material(rng, weights)
        q = min(max_q, pick_q(rng, table))
        agg[(mid, q)] = agg.get((mid, q), 0) + 1
    return [{"lot": "lt-" + R.h12(src, "m", k), "def": mid, "q": q, "n": c}
            for k, ((mid, q), c) in enumerate(sorted(agg.items()))]


def _quest_diff(data, h):
    qi = h.get("quest") or {}
    qs = (data.get("quests") or {}).get(qi.get("period"))
    if isinstance(qs, dict) and qs.get("start") == qi.get("start"):
        items = qs.get("items", [])
        i = qi.get("i")
        if isinstance(i, int) and 0 <= i < len(items):
            return int(items[i].get("diff", 1) or 1)
    return 1


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.13 (specyfikacja naprawcza, C1): DZIENNA PULA SUROWCÓW Z TRENINGU
#  1 szt. za każde 250 XP serii dnia (suma wpisów ćwiczeń zapisanych od wersji 1.13), maks. 3 dziennie. Każda sztuka
#  to osobna nagroda "mats:RRRR-MM-DD:k" z własnym ziarnem (ta sama sztuka przy ponownym zdobyciu - bez losowania od
#  nowa). Cofnięcie wpisu przelicza dzień: sztuki, na które dzień już nie zasługuje, są cofane (cofnięcie wpisu jest
#  zablokowane, jeśli taka sztuka została już zużyta albo sprzedana). Bez nagród wstecz: liczą się tylko wpisy zapisane
#  od chwili pierwszego uruchomienia 1.13 (rpg["dailyMatsFrom"]).
# ------------------------------------------------------------------------------------------------
def mat_budget(data, rpg):
    """{dzień: liczba należnych sztuk} z sumy XP serii wpisów ćwiczeń (od rpg["dailyMatsFrom"])."""
    since = max(rpg.get("dailyMatsFrom") or "", rpg.get("activatedAt") or "")
    arid = (((data.get("dungeons") or {}).get("active") or {}).get("id") or None)   # Beta 1.14: etapy trwającej
    xp = {}                                                                           # wyprawy - dopiero po rozliczeniu
    for h in data.get("history", []):
        if _kind(h) == "exercise" and R.after(h.get("ts"), since) and not h.get("dg_void") and \
                not (arid and h.get("run") == arid):
            d = h.get("date", "")
            xp[d] = xp.get(d, 0.0) + max(0.0, float(h.get("xp", 0) or 0))
    return {d: min(B.EXERCISE_MAT_DAILY_MAX, int(math.floor(x / B.EXERCISE_MAT_XP + 1e-9))) for d, x in xp.items()}


def mat_srcs(data, rpg):
    return {f"mats:{d}:{k}" for d, n in mat_budget(data, rpg).items() for k in range(1, n + 1)}


def make_mats_reward(data, rpg, src, st, gen=1, now=None):
    """Jedna sztuka dziennej puli surowców (src = "mats:RRRR-MM-DD:k")."""
    _, day, k = src.split(":")
    rng = random.Random(R.seed_for(rpg["uid"], src))
    rid = "rw:" + src + ("" if gen <= 1 else f":{gen}")
    ents = [h for h in data.get("history", []) if h.get("date") == day and _kind(h) == "exercise"]
    return dict(t="reward", id=rid, src=src, stype="training_mats", at=now or R.now_iso(), day=day, k=int(k),
                ts=max((h.get("ts") or "" for h in ents), default=""), coins=0, crystals=0,
                mats=_mats(rng, src, 1, B.EXERCISE_MAT_QUALITY, 3, mat_weights(st, rpg, 3)), items=[], hatch=[],
                bal=B.BALANCE_VERSION, rs=B.REWARD_SYSTEM_VERSION)


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.13 (specyfikacja naprawcza, F): SCHEMATY KOWALA - wiedza zapisana w profilu, nie przedmiot.
#  Zestaw startowy: 6 schematów (broń zgodna z klasą broni postaci + 5 części jednego aktywnego zestawu zbroi - tego,
#  który nosisz najczęściej). Próba przy kwalifikującym działaniu dnia (trening od 12 XP serii, zadanie, poprawnie
#  rozliczony dungeon): 35%, maks. 3 próby dziennie (licząc też cofnięte), maks. 1 nowy schemat dziennie. Pity: po
#  2 aktywnych dniach z rzędu bez schematu - pewny przy pierwszej próbie dnia; dodatkowo pewny, gdy inaczej komplet nie
#  zmieściłby się w 7 aktywnych dniach. Po komplecie: 5% przy pierwszej próbie dnia na inny schemat jakości Q1.
#  Schemat jest częścią nagrody wpisu (pole "sch") - cofnięcie wpisu zabiera schemat, jeśli nie ma innego źródła.
# ------------------------------------------------------------------------------------------------
_RECIPE_DEFS = None


def recipe_defs():
    """Definicje, które da się wytworzyć (aktywne wyposażenie z recepturą w jakości Q1)."""
    global _RECIPE_DEFS
    if _RECIPE_DEFS is None:
        _RECIPE_DEFS = sorted(d["id"] for d in I.DEFS.values() if I.is_equipment(d) and d.get("active", True)
                              and not d.get("legacy") and not d.get("nosell") and d.get("recipe")
                              and B.CRAFT_MAT_Q in d["qualities"])
    return _RECIPE_DEFS


def starter_pool(rpg, st):
    """6 schematów zestawu startowego zgodnych z wyposażeniem postaci (broń + 5 części zbroi jednego zestawu)."""
    rec = set(recipe_defs())
    eq = {slot: st["items"].get(iid) for slot, iid in (st.get("equipment") or {}).items()}
    main = eq.get("mainHand")
    md = I.DEFS.get(main["def"]) if main else None
    cls = md["cls"] if md and md["category"] == "weapon" else "miecz"
    weapons = [w for w in sorted(rec) if I.DEFS[w]["category"] == "weapon" and I.DEFS[w]["cls"] == cls]
    weapon = md["id"] if md and md["id"] in rec else (weapons[0] if weapons else
                                                      next(w for w in sorted(rec) if I.DEFS[w]["category"] == "weapon"))
    sets = {}
    for it in eq.values():
        d = I.DEFS.get(it["def"]) if it else None
        if d and d["category"] == "armor" and f"armor_{d['set']}_helm" in rec:
            sets[d["set"]] = sets.get(d["set"], 0) + 1
    if sets:
        sid = sorted(sets, key=lambda s: (-sets[s], s))[0]
    else:
        act = sorted({I.DEFS[a]["set"] for a in rec if I.DEFS[a]["category"] == "armor"})
        sid = act[int(R.h12("starter", rpg.get("uid", "")), 16) % len(act)]
    return [weapon] + [f"armor_{sid}_{slot}" for slot in B.ARMOR_SLOTS]


def known_schematics(st):
    """Poznane schematy: z nagród (niecofniętych) i z odkrytych przedmiotów (zgodność - dawne odkrycia też uczą)."""
    out = dict(st.get("schematics") or {})
    for did, q in st.get("discovered", ()):
        d = I.DEFS.get(did)
        if d and I.is_equipment(d) and did not in out:
            out[did] = {"src": "discovered", "at": ""}
    return out


def schematic_pool(rpg, st):
    """Pula startowa - ustalona przy pierwszej próbie (zapisana w zdarzeniu), dalej stała."""
    for e in rpg.get("events", []):
        if e.get("t") == "reward" and (e.get("sch") or {}).get("pool"):
            return list(e["sch"]["pool"])
    return starter_pool(rpg, st)


def _sch_tries(rpg):
    """{dzień: [próby]} - ze wszystkich zdarzeń nagród (także cofniętych), żeby cofanie nie dawało nowych prób."""
    out = {}
    for e in rpg.get("events", []):
        if e.get("t") == "reward" and e.get("sch") and e.get("day"):
            out.setdefault(e["day"], []).append(e["sch"])
    return out


def _entry_invalid(data, h):
    """Wpis technicznie niemożliwy (Beta 1.13, F3: nie liczy się do dni aktywnych): wartości ponad próg „niemożliwe”
    albo etap wyprawy rozliczonej jako invalid / unieważnionej."""
    import fitrpg_rzetelnosc as REL
    if h.get("dg_void"):                                     # Beta 1.14: etap przejścia rozliczonego jako invalid
        return True
    ex = C.EX_BY_ID.get(h.get("ex"))
    if ex is not None:
        ref, bw = REL._ref_engine(data.get("profile") or {})
        if REL.impossible(ex, REL._sets(h), ref, bw, REL.P["e_hard_x"]):
            return True
    rid = h.get("run")
    if rid:
        arch = ((data.get("dungeons") or {}).get("settled") or {}).get(rid) or {}
        if arch.get("status") == "invalid":
            return True
        return any(x.get("run") == rid and C.Engine.is_dungeon_bonus(x) and x.get("dg_status") == "invalid"
                   for x in data.get("history", []))
    return False


def _sch_qualifies(data, h, kind):
    if kind == "quest":
        return True
    if kind == "dungeon":
        return h.get("dg_status", "ok") in ("ok", "info")
    if kind == "exercise":
        return float(h.get("xp", 0) or 0) >= B.COIN_XP_PER_COIN and not _entry_invalid(data, h)
    return False


def schematic_pity_due(rpg, st, day, missing):
    """Czy pierwsza próba dnia `day` jest pewna: 2 poprzednie aktywne dni bez schematu albo termin 7 aktywnych dni."""
    tries = _sch_tries(rpg)
    got = {d for d, xs in tries.items() if any(x.get("def") for x in xs)}
    got_now = {e.get("day") for e in st["rewards"].values() if (e.get("sch") or {}).get("def")}
    days = sorted(d for d in tries if d < day and any(not x.get("late") for x in tries[d]))
    if len(days) >= B.SCH_PITY_DAYS and not any(d in got and d in got_now for d in days[-B.SCH_PITY_DAYS:]):
        return True
    n = len(days) + 1                                        # numer aktywnego dnia programu startowego
    return missing >= B.SCH_TARGET_DAYS - n + 1


def schematic_roll(data, rpg, h, kind, st):
    """Próba schematu dla nagrody wpisu h (albo None). Osobne ziarno - nie zmienia reszty łupu."""
    if not _sch_qualifies(data, h, kind):
        return None
    day = h.get("date", "")
    tries = _sch_tries(rpg).get(day, [])
    if any(e.get("day") == day and (e.get("sch") or {}).get("def") for e in st["rewards"].values()):
        return None                                          # maks. 1 nowy schemat dziennie
    if len(tries) >= B.SCH_TRIES_PER_DAY:
        return None
    known = known_schematics(st)
    pool = schematic_pool(rpg, st)
    missing = [d for d in pool if d not in known]
    rng = random.Random(R.seed_for(rpg["uid"], "sch|" + str(h.get("eid", ""))))
    first_ever = not any(e.get("t") == "reward" and (e.get("sch") or {}).get("pool") for e in rpg.get("events", []))
    if missing:
        sure = not tries and schematic_pity_due(rpg, st, day, len(missing))
        out = {"n": len(tries) + 1}
        if first_ever:
            out["pool"] = pool
        if sure or rng.random() < B.SCH_CHANCE:
            owned = {I.DEFS[it["def"]].get("slot") for it in st["items"].values()
                     if it.get("state") in ("inventory", "equipped") and it["def"] in I.DEFS}
            w = [2.0 if I.DEFS[d].get("slot") not in owned else 1.0 for d in missing]
            x, acc = rng.random() * sum(w), 0.0
            pick = missing[-1]
            for d, wt in zip(missing, w):
                acc += wt
                if x < acc:
                    pick = d
                    break
            out["def"] = pick
            if sure:
                out["pity"] = 1
        return out
    if tries:
        return None
    others = [d for d in recipe_defs() if d not in known]
    out = {"n": 1, "late": 1}
    if others and rng.random() < B.SCH_LATE_CHANCE:
        out["def"] = rng.choice(others)
    return out


def make_reward(data, rpg, h, kind, st):
    """Nagroda za jedno zdarzenie (deterministycznie z ziarna). Zwraca zdarzenie "reward" (jeszcze niedopisane)."""
    src = h["eid"]
    rng = random.Random(R.seed_for(rpg["uid"], src))
    day = h.get("date", "")
    ev = dict(t="reward", id="rw:" + src, src=src, stype=kind, at=R.now_iso(), day=day, ts=h.get("ts", ""),
              coins=0, mats=[], items=[], hatch=[], bal=B.BALANCE_VERSION, rs=B.REWARD_SYSTEM_VERSION)
    tid = target_iid(st, rpg)
    if tid:
        ev["target"] = tid                                   # Beta 1.6: cel ulepszania w chwili nagrody (do wglądu)
    if (kind == "exercise" and h.get("dg_void")) or (kind == "dungeon" and h.get("dg_status") == "invalid"):
        # Beta 1.14: etap albo ukończenie przejścia rozliczonego jako „technicznie niemożliwe” - pusta nagroda (bez
        # monet, schematu, XP peta i postępu jajek); zapisana, żeby wpis nie był rozpatrywany ponownie
        ev.update(void=1, xp=float(h.get("xp", 0) or 0))
        if kind == "dungeon":
            ev.update(tier=0, dungeon=h.get("dungeon"), rw=0.0, rare=0)
        return ev
    if kind == "exercise":
        ev["xp"] = float(h.get("xp", 0) or 0)
        ev["coins"] = coins_for_xp(ev["xp"], rng)
        # Beta 1.13 (C1): surowce z treningu nie są już liczone z pojedynczego wpisu - dzienna pula z sumy XP dnia
        # (make_mats_reward, nagrody "mats:RRRR-MM-DD:k"), więc podział sesji na wiele wpisów nic nie zmienia
    elif kind == "quest":
        period = (h.get("quest") or {}).get("period") or "daily"
        diff = max(1, min(3, _quest_diff(data, h)))
        coins, (lo, hi), table = B.QUEST_REWARDS["weekly" if period == "weekly" else "daily"][diff]
        ev.update(coins=coins, period=period, diff=diff)
        n = rng.randint(lo, hi)                              # Beta 1.14: bez dziennego limitu surowców z zadań (był 3)
        ev["mats"] = _mats(rng, src, n, table, B.QUEST_MAX_QUALITY, mat_weights(st, rpg, B.QUEST_MAX_QUALITY))
        rolled = any(e.get("stype") == "quest" and e.get("day") == day for e in st["rewards"].values())
        if not rolled:                                       # jeden rzut na jajko z zadań dziennie
            ev["eggRoll"] = True
            if rng.random() < B.QUEST_EGG_CHANCE:
                q = pick_q(rng, B.QUEST_EGG_QUALITY)
                ev["items"].append({"iid": "it-" + R.h12(src, "egg"), "def": "special_EGG", "q": q,
                                    "egg": _egg(rng, q, src, h.get("ts", ""))})
    elif kind == "dungeon":
        dg = C.DUNGEON_BY_ID.get(h.get("dungeon"))
        # Beta 1.11: własny dungeon - poziom obliczony dla profilu na starcie podejścia (zapisany we wpisie ukończenia)
        tier = dg["tier"] if dg else max(0, min(5, int(h.get("dg_tier", 0) or 0)))
        ev.update(tier=tier, dungeon=h.get("dungeon"))
        # Beta 1.13 (B4, C2, E4): część łupu (dg_rw) i rzadki łup (dg_rare) ustala rozliczenie wyprawy w rdzeniu.
        # Wpisy sprzed 1.13: pełna nagroda jak dotąd.
        rw = max(0.0, min(1.0, float(h.get("dg_rw", 1.0) or 0.0)))
        rare = bool(h.get("dg_rare", 1))
        ev["rw"], ev["rare"] = round(rw, 3), 1 if rare else 0
        if rw > 0:
            ev["coins"] = int(round(B.DUNGEON_COINS[tier] * rng.uniform(*B.DUNGEON_COIN_JITTER) * rw))
            n_m = rng.randint(*B.DG_MAT_COUNT[tier])
            n_m = n_m if rw >= 1 else max(1, int(round(n_m * rw)))
            ev["mats"] = _mats(rng, src, n_m, B.DG_MAT_QUALITY[tier] if rare else B.EXERCISE_MAT_QUALITY,
                               6 if rare else 3, mat_weights(st, rpg, _tier_max_q(tier) if rare else 3))
        if rw > 0 and rare:
            got_item = False
            wish = wish_ids(rpg)
            ev["wish"] = wish                                # Beta 1.6: lista z chwili dungeonu (liczniki z dziennika)
            if rng.random() < B.DG_EQUIP_CHANCE[tier] * rw:
                did, wp = _pick_drop(rng, st, wish)
                table, qb = equip_quality(tier, st)
                q = pick_q(rng, table)
                ench = roll_enchants(rng, did, q, 1, True) if rng.random() < B.DG_ENCHANT_CHANCE[tier] else []
                item = {"iid": "it-" + R.h12(src, "eq"), "def": did, "q": q, "lvl": 0, "ench": ench}
                if did in wish:
                    item["wish"] = True
                ev["items"].append(item)
                ev["luck"] = {"w": round(wp, 4), "q": qb}     # użyte szanse (ukryte, do kontroli)
                got_item = True
            treasure = rng.random() < B.DG_TREASURE_CHANCE[tier] * rw
            if treasure or (B.DG_GUARANTEE_ITEM and not got_item and rw >= 1):
                tid = rng.choice(TREASURE_DEFS)
                ev["mats"].append({"lot": "lt-" + R.h12(src, "tr"), "def": tid, "q": pick_q(rng, B.DG_MAT_QUALITY[tier]), "n": 1})
            if rng.random() < B.DG_URANIT_CHANCE[tier] * rw:
                ev["mats"].append({"lot": "lt-" + R.h12(src, "ur"), "def": "mat_URANIT", "q": B.URANIT_QUALITY,
                                   "n": rng.randint(*B.DG_URANIT_COUNT)})
            if rng.random() < B.DG_ESSENCE_CHANCE[tier] * rw:
                ev["mats"].append({"lot": "lt-" + R.h12(src, "es"), "def": "special_ESSENCE", "q": B.ESSENCE_QUALITY, "n": 1})
            first = not any(e.get("firstEgg") for e in st["rewards"].values())
            egg_roll = rng.random()
            quest_egg_today = any(e.get("stype") == "quest" and e.get("day") == day and
                                  any(it.get("egg") for it in e.get("items", [])) for e in st["rewards"].values())
            if first and rw >= 1:                            # rozdz. 11.8: pierwszy dungeon od aktywacji
                ev["firstEgg"] = True
                ev["items"].append({"iid": "it-" + R.h12(src, "egg"), "def": "special_EGG", "q": 1,
                                    "egg": _egg(rng, 1, src, h.get("ts", ""))})
            elif egg_roll < B.DG_EGG_CHANCE[tier] * rw and not quest_egg_today:
                q = pick_q(rng, B.DG_EQUIP_QUALITY[tier])
                ev["items"].append({"iid": "it-" + R.h12(src, "egg"), "def": "special_EGG", "q": q,
                                    "egg": _egg(rng, q, src, h.get("ts", ""))})
            if rw >= 1:
                ev["mats"] += _gear_mats(rng, st, rpg, src, tier)  # Beta 1.2/1.6: surowiec dla celu albo wyposażenia
    sch = schematic_roll(data, rpg, h, kind, st)             # Beta 1.13 (F): próba poznania schematu kowala
    if sch:
        ev["sch"] = sch
    # wkład w wyklucie posiadanych jajek (zdobytych wcześniej niż to zdarzenie)
    for it in st["items"].values():
        egg = it.get("egg")
        if not egg or it["state"] not in ("inventory", "equipped") or it.get("hatched"):
            continue
        if (egg.get("since") or "") >= (h.get("ts") or "") or it.get("src") == src:
            continue
        n = _egg_contrib(h, kind, egg)
        if n > 0:
            ev["hatch"].append({"egg": it["iid"], "n": round(n, 3)})
    # v3.0 Beta 1.4: XP peta (rozdz. 13.7, 31.1) - tylko dla peta aktywnego w chwili zdarzenia; dzienny limit 50 i limit
    # poziomu 30 nakłada dziennik (R._petxp), więc wynik jest ten sam także po połączeniu danych z dwóch telefonów
    pid = st.get("pet_active")
    if pid:
        n = P.xp_for(h, kind)
        if n > 0:
            ev["petxp"] = {"pet": pid, "n": n}
    return ev


def undo_sources(data, i):
    """Wpisy (eid), które znikną z historii po cofnięciu wpisu nr i - razem z kaskadą silnika (np. etap dungeonu
    cofa też ukończenie, a trening - nagrody za zadania, których warunek przestaje być spełniony). Liczone na kopii."""
    before = {h.get("eid") for h in data.get("history", []) if h.get("eid")}
    cp = {k: v for k, v in data.items() if k != "rpg"}
    eng = C.Engine(C.MemStore(__import__("copy").deepcopy(cp)))
    if eng.undo_entry(i, save=False) is None:
        return None
    after = {h.get("eid") for h in eng.s.data.get("history", []) if h.get("eid")}
    out = sorted(before - after)
    rpg = data.get("rpg")
    if isinstance(rpg, dict):                     # v3.0 Beta 1.3: dni z kryształami, które po cofnięciu przestałyby
        days = sorted(s for s in R.state(rpg)["rewards"] if s.startswith("day:"))     # się kwalifikować (rozdz. 31.3)
        if days:
            ok = set(crystal_days(eng.s.data, rpg.get("activatedAt")))
            out += [s for s in days if s[4:] not in ok]
        mats = sorted(s for s in R.state(rpg)["rewards"] if s.startswith("mats:"))   # Beta 1.13: dzienne surowce,
        if mats:                                                                     # których dzień już nie wypracuje
            ok = mat_srcs(eng.s.data, rpg)
            out += [s for s in mats if s not in ok]
    return out


def undo_check(data, i):
    """(True, None) albo (False, powód) - czy wpis nr i można cofnąć bez naruszania nagród RPG (rozdz. 16.3)."""
    if not isinstance(data.get("rpg"), dict):
        return True, None
    srcs = undo_sources(data, i)
    if srcs is None:
        return True, None
    return R.undo_lock(data["rpg"], srcs)


def _kind(h):
    if C.Engine.is_quest_bonus(h):
        return "quest"
    if C.Engine.is_dungeon_bonus(h):
        return "dungeon"
    if h.get("ex") in C.EX_BY_ID and h.get("sets"):
        return "exercise"
    return None


def crystal_days(data, act):
    """Dni z prawem do kryształów (rozdz. 15.1): dzień treningowy (min. REG_MIN_XP XP z samych ćwiczeń - ta sama
    definicja co w premii za regularność), od dnia aktywacji RPG, z co najmniej jednym wpisem ćwiczenia zapisanym po
    aktywacji (nowe zdarzenie, nie historia), i premia za regularność w tym dniu co najmniej x1.20.
    Premia liczona dokładnie jak w rdzeniu (regularity_state: dni treningowe z 60 dni przed dniem, train_chains) -
    tylko dni treningowe są wyliczone raz dla całej historii. XP ani premia za regularność się nie zmieniają."""
    hist = data.get("history", [])
    act = act or ""
    by = C.day_exercise_xp(hist)
    post = {h.get("date") for h in hist if h.get("ex") and (h.get("ts") or "") >= act}
    tdays = C.training_days(hist)
    out = []
    for d in sorted(by):
        if d < act[:10] or by[d] < C.REG_MIN_XP or d not in post:
            continue
        try:
            day = date.fromisoformat(d)
        except ValueError:
            continue
        lo = bisect.bisect_left(tdays, day - timedelta(days=60))
        hi = bisect.bisect_left(tdays, day)
        chains, alive, _ = C.train_chains(tdays[lo:hi], day - timedelta(days=1))
        n = chains[-1][2] if alive else 0
        if 1.0 + min(C.REG_MAX, C.REG_STEP * n) >= B.CRYSTAL_MIN_MULT - 1e-9:
            out.append(d)
    return out


def regularity_mult(hist, d):
    return C.regularity_state(hist, date.fromisoformat(d))["mult"]


def make_crystal_reward(data, rpg, d, gen=1, now=None):
    """Nagroda 5 kryształów za dzień d (rozdz. 31.3): data, wpisy dnia, wynik sprawdzenia regularności, kwota, partia."""
    hist = data.get("history", [])
    day_entries = [h for h in hist if h.get("ex") and h.get("date") == d and h.get("eid")]
    rid = "rw:day:" + d + ("" if gen <= 1 else f":{gen}")
    return dict(t="reward", id=rid, src="day:" + d, stype="regularity", at=now or R.now_iso(), day=d,
                ts=max((h.get("ts") or "" for h in day_entries), default=""), coins=0, crystals=B.CRYSTALS_PER_DAY,
                mats=[], items=[], hatch=[], bal=B.BALANCE_VERSION, entries=[h["eid"] for h in day_entries],
                xp=round(sum(float(h.get("xp", 0) or 0) for h in day_entries), 1), mult=round(regularity_mult(hist, d), 2))


def sync_rewards(data, now=None):
    """Nagrody RPG za nowe zdarzenia i cofnięcie nagród wpisów, których już nie ma. Zwraca listę nowych nagród.
    v3.0 Beta 1.3: także kryształy za dni treningowe przy regularności x1.20 (i ich cofnięcie, gdy dzień przestał się
    kwalifikować, a kryształy nie zostały wydane - rozdz. 31.3)."""
    rpg = R.ensure(data, now)
    act = rpg.get("activatedAt") or ""
    hist = data.get("history", [])
    eids = {h.get("eid") for h in hist if h.get("eid")}
    cdays = crystal_days(data, act)
    msrc = mat_srcs(data, rpg)                          # Beta 1.13: dzienne surowce z sumy XP dnia
    R.reverse_missing(rpg, eids | {"day:" + d for d in cdays} | msrc, now)
    st = R.state(rpg)
    known = set(st["rewards"]) | {e["src"] for e in rpg["events"] if e.get("t") == "reward"}
    new = []
    # Beta 1.14: nagrody za etapy trwającej wyprawy dopiero po jej rozliczeniu (wynik kontroli czasu decyduje o nagrodach)
    arid = (((data.get("dungeons") or {}).get("active") or {}).get("id") or None)
    for h in sorted((h for h in hist if h.get("eid") and R.after(h.get("ts"), act) and h["eid"] not in known
                     and not (arid and h.get("run") == arid)),
                    key=lambda h: (h.get("ts", ""), h["eid"])):
        k = _kind(h)
        if k is None:
            continue
        ev = make_reward(data, rpg, h, k, st)
        if R.add_event(rpg, ev):
            new.append(ev)
            st = R.state(rpg)
    for d in cdays:                                     # kryształy (po nagrodach za wpisy tego dnia)
        if "day:" + d in st["rewards"]:
            continue
        gen = 1 + sum(1 for e in rpg["events"] if e.get("t") == "reward" and e.get("src") == "day:" + d)
        ev = make_crystal_reward(data, rpg, d, gen, now)
        if R.add_event(rpg, ev):
            new.append(ev)
            st = R.state(rpg)
    for src in sorted(msrc):                            # Beta 1.13: kolejne sztuki dziennej puli surowców
        if src in st["rewards"]:
            continue
        gen = 1 + sum(1 for e in rpg["events"] if e.get("t") == "reward" and e.get("src") == src)
        ev = make_mats_reward(data, rpg, src, st, gen, now)
        if R.add_event(rpg, ev):
            new.append(ev)
            st = R.state(rpg)
    return new


# ------------------------------------------------------------------------------------------------
#  OPIS NAGRÓD (okno nagrody, szczegóły wpisu)
# ------------------------------------------------------------------------------------------------
def q_label(q):
    return B.QUALITY_NAMES[int(q)]


def plural(n, one, few, many):
    """Odmiana po polsku: 1 moneta, 2-4 monety (oprócz 12-14), 5+ monet."""
    n = abs(int(n))
    if n == 1:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def monet(n):
    return f"{n} {plural(n, 'moneta', 'monety', 'monet')}"


def krysztalow(n):
    return f"{n} {plural(n, 'kryształ', 'kryształy', 'kryształów')}"


def egg_goal_text(goal, target):
    one, few, many, extra = B.EGG_GOAL_NAMES[goal]
    return f"{target} {plural(target, one, few, many)}{extra}"


def merge_events(evs):
    """Kilka nagród naraz (np. dungeon + zadanie) jako jedna - do okna nagrody: monety razem, surowce zsumowane."""
    out, mats = {"coins": 0, "crystals": 0, "items": [], "mats": [], "schs": []}, {}
    for e in evs:
        if (e.get("sch") or {}).get("def"):
            out["schs"].append(e["sch"]["def"])
        out["coins"] += int(e.get("coins", 0) or 0)
        out["crystals"] += int(e.get("crystals", 0) or 0)
        out["items"] += e.get("items", [])
        for m in e.get("mats", []):
            k = (m["def"], m["q"], bool(m.get("gear")))
            if k in mats:
                mats[k]["n"] += m["n"]
            else:
                mats[k] = dict(m)
                out["mats"].append(mats[k])
    return out


def schematic_text(did):
    return (f"Poznajesz schemat: {I.DEFS[did]['name']}. Od teraz możesz wytworzyć ten przedmiot w jakości pospolitej "
            f"(Q1).")


def reward_lines(ev):
    """Linie nagrody RPG: [tekst, kolor]."""
    out = []
    if ev.get("coins"):
        out.append([f"+{monet(ev['coins'])}", "#f2c230"])
    for did in list(ev.get("schs") or []) + ([ev["sch"]["def"]] if (ev.get("sch") or {}).get("def") else []):
        if did in I.DEFS:                                    # Beta 1.13: schemat kowala (wiedza, nie przedmiot)
            out.append([schematic_text(did), "#7fe0a0"])
    if ev.get("crystals"):                               # v3.0 Beta 1.3
        out.append([f"+{krysztalow(ev['crystals'])} za regularny trening (premia ×1.20)", "#5ccfee"])
    if ev.get("stype") == "training_mats" and ev.get("mats"):  # Beta 1.13
        out.append([f"Dzienna pula surowców z treningu: {ev.get('k', 1)}/{B.EXERCISE_MAT_DAILY_MAX} (1 szt. za każde "
                    f"{int(B.EXERCISE_MAT_XP)} XP dnia)", "#c9d1dc"])
    for it in ev.get("items", []):
        d = I.DEFS[it["def"]]
        if it.get("egg"):
            eg = it["egg"]
            out.append([f"Jajko peta ({q_label(it['q'])}) - cel wyklucia: {egg_goal_text(eg['goal'], eg['target'])}",
                        B.QUALITY_COLOR[it["q"]]])
        else:
            extra = f", zaklęcia: {len(it['ench'])}" if it.get("ench") else ""
            head = "Poszukiwany przedmiot" if it.get("wish") else "Łup"       # Beta 1.6: trafienie z listy
            out.append([f"{head}: {d['name']} ({q_label(it['q'])}{extra})", B.QUALITY_COLOR[it["q"]]])
    for m in ev.get("mats", []):
        if m.get("gear"):
            who = "Dla celu ulepszania" if m.get("for") == "target" else "Dla Twojego wyposażenia"
            out.append([f"{who}: {I.DEFS[m['def']]['name']} ×{m['n']} ({q_label(m['q'])})",
                        B.QUALITY_COLOR[int(m["q"])]])
    mats = [m for m in ev.get("mats", []) if I.DEFS[m["def"]]["category"] == "material" and not m.get("gear")]
    others = [m for m in ev.get("mats", []) if I.DEFS[m["def"]]["category"] != "material"]
    for m in others:
        d = I.DEFS[m["def"]]
        nm = "Skarb" if d["category"] == "treasure" else "Przedmiot"
        out.append([f"{nm}: {d['name']} ({q_label(m['q'])})" + (f" ×{m['n']}" if m["n"] > 1 else ""), B.QUALITY_COLOR[m["q"]]])
    if mats:
        parts = [f"{I.DEFS[m['def']]['name']}" + (f" ×{m['n']}" if m["n"] > 1 else "") + f" ({q_label(m['q'])})"
                 for m in mats if m["def"] != "mat_URANIT"]
        if parts:
            out.append(["Surowce: " + ", ".join(parts), "#c9d1dc"])
        for m in mats:
            if m["def"] == "mat_URANIT":
                out.append([f"Uranit ×{m['n']} (Rzadki)", B.QUALITY_COLOR[3]])
    return out


# ------------------------------------------------------------------------------------------------
#  HANDLARZ (rozdz. 10.6, 10.7)
# ------------------------------------------------------------------------------------------------
def round5(x):
    return int(max(5, 5 * round(x / 5.0)))


def merchant_date(rpg, today=None):
    """Data ofert: dzisiejsza, ale nigdy wcześniejsza niż zapisana (cofnięcie zegara nie przywraca starych ofert)."""
    t = (today or date.today()).isoformat()
    last = (rpg.get("merchant") or {}).get("lastDate", "")
    d = max(t, last)
    if d != last:
        rpg.setdefault("merchant", {})["lastDate"] = d
        R.touch(rpg)
    return d


def _merchant_q(rng):
    if rng.random() < B.MERCHANT_Q4_CHANCE:
        return 4
    return pick_q(rng, B.MERCHANT_QUALITY)


_OTHER_MATS = [m for m in STANDARD_MATS if I.DEFS[m]["group"] in ("alchemy", "gem")]      # klejnoty i alchemia
_BASIC_MATS = [m for m in STANDARD_MATS if m not in _OTHER_MATS]                         # zwykłe surowce


def _pick_from(rng, pool):
    """Surowiec z puli wg zapotrzebowania receptur (te, których receptury potrzebują więcej - częściej)."""
    w = dict(zip(RECIPE_MATS, _BASE_P))
    return rng.choices(pool, [w[m] for m in pool])[0]


def _missing_offer(rng, st, rpg):
    """„Brakujący składnik” (Beta 1.6): rodzaj z braków celu ulepszania (ważony brakującą liczbą), jakość jak w
    recepturze, gdy to Q1-Q3 - inaczej zwykła pula handlarza. None bez celu albo bez braków."""
    tid = target_iid(st, rpg)
    if not tid:
        return None
    have = R.stacks(st, canon=True)
    miss = [x for x in _needs_of([st["items"][tid]], have) if x[2] > 0]
    if not miss:
        return None
    (mid, q), _, _ = rng.choices(miss, [x[2] for x in miss])[0]
    return mid, (q if q <= 3 else _merchant_q(rng))


def _gen_offers(rpg, d):
    """Oferty dnia (Beta 1.6): 3 zwykłe surowce, klejnot / alchemia, wyposażenie, skarb, specjalna, dodatkowa; tylko
    aktywny katalog; z szansą 50% jeden slot surowca to brakujący składnik celu ulepszania."""
    rng = random.Random(R.seed_for(rpg["uid"], f"handlarz:{d}:{B.MERCHANT_VERSION}"))
    mat_slots = [k for k, kind in enumerate(B.MERCHANT_SLOTS) if kind in ("basic_mat", "other_mat")]
    miss_on, miss_k = rng.random() < B.MERCHANT_MISSING_CHANCE, rng.choice(mat_slots)
    st = R.state(rpg)
    out = []
    for k, kind in enumerate(B.MERCHANT_SLOTS):
        oid = f"{d}:m{B.MERCHANT_VERSION}:{k}"
        slot_kind = kind
        if kind == "extra":
            kind = "equip" if rng.random() < B.MERCHANT_EXTRA_EQUIP else "any_mat"
        miss = _missing_offer(rng, st, rpg) if miss_on and k == miss_k else None
        tag = None
        if miss or kind in ("basic_mat", "other_mat", "any_mat"):
            if miss:
                (did, q), tag = miss, "missing"
            else:
                did = _pick_from(rng, _BASIC_MATS if kind == "basic_mat" else _OTHER_MATS if kind == "other_mat"
                                 else STANDARD_MATS)
                q = _merchant_q(rng)
            n = rng.randint(*B.MERCHANT_MAT_COUNT)
            price = round5(I.sell_value(did, q) * n * rng.uniform(*B.MERCHANT_PRICE_MULT))
        elif kind == "equip":
            did, q, n = pick_equipment(rng), _merchant_q(rng), 1
            price = round5(I.sell_value(did, q, 0) * rng.uniform(*B.MERCHANT_PRICE_MULT))
        elif kind == "treasure":
            did, q, n = rng.choice(TREASURE_DEFS), _merchant_q(rng), 1
            price = round5(I.sell_value(did, q) * rng.uniform(*B.MERCHANT_PRICE_MULT))
        else:                                               # oferta specjalna
            x = rng.random()
            if x < B.MERCHANT_ESSENCE_CHANCE:
                did, q, n = "special_ESSENCE", B.ESSENCE_QUALITY, 1
            elif x < 0.70:
                did, q, n = "mat_URANIT", B.URANIT_QUALITY, rng.randint(1, 2)
            else:
                did = rng.choice(_OTHER_MATS)
                q, n = min(3, _merchant_q(rng) + 1), rng.randint(1, 3)
            price = round5(I.sell_value(did, q) * n * rng.uniform(*B.MERCHANT_PRICE_MULT))
        o = dict(id=oid, kind=slot_kind, def_id=did, q=q, n=n, price=price)
        if tag:
            o["tag"] = tag
        out.append(o)
    return out


def offers(rpg, today=None):
    """8 ofert dnia. Beta 1.6: losowane raz dziennie i zapamiętane w rpg["merchant"] (brakujący składnik nie zmienia się,
    gdy zmieniają się braki); nowy dzień albo nowa wersja handlarza = nowe oferty. Kupione oferty oznaczone."""
    d = merchant_date(rpg, today)
    m = rpg.setdefault("merchant", {})
    if m.get("day") != d or m.get("v") != B.MERCHANT_VERSION or not isinstance(m.get("offers"), list):
        m.update(day=d, v=B.MERCHANT_VERSION, offers=_gen_offers(rpg, d))
        R.touch(rpg)
    bought = {e.get("offer") for e in rpg.get("events", []) if e.get("t") == "buy"}
    return d, [dict(o, bought=o["id"] in bought) for o in m["offers"]]


def buy(rpg, offer_id, today=None, now=None):
    d, offs = offers(rpg, today)
    o = next((x for x in offs if x["id"] == offer_id), None)
    if o is None:
        return False, "Ta oferta już wygasła - handlarz ma nowe towary."
    if o["bought"]:
        return False, "Ten towar został już kupiony."
    st = R.state(rpg)
    if st["coins"] < o["price"]:
        return False, f"Brakuje monet: masz {st['coins']}, potrzeba {o['price']}."
    dd = I.DEFS[o["def_id"]]
    if dd.get("stack"):
        out = {"lot": "lt-" + R.h12("buy", rpg["uid"], offer_id), "def": o["def_id"], "q": o["q"], "n": o["n"]}
    else:
        out = {"iid": "it-" + R.h12("buy", rpg["uid"], offer_id), "def": o["def_id"], "q": o["q"]}
    ok = R.add_event(rpg, dict(t="buy", id="by:" + offer_id, offer=offer_id, at=now or R.now_iso(), price=o["price"],
                                out=out))
    return (True, o) if ok else (False, "Ten towar został już kupiony.")


def item_sell_value(it):
    return I.sell_value(it["def"], it["q"], it.get("lvl", 0), len(it.get("ench", [])))


def sell_item(rpg, iid, now=None):
    st = R.state(rpg)
    it = st["items"].get(iid)
    if not it or it["state"] not in ("inventory", "equipped"):
        return False, "Nie masz tego przedmiotu."
    if it["state"] == "equipped":
        return False, "Najpierw zdejmij przedmiot (Zdejmij i sprzedaj)."
    if I.DEFS[it["def"]].get("nosell"):
        return False, "Skrzyni nie można sprzedać - otwórz ją (Handlarz → Skrzynie albo karta skrzyni)."
    if R.is_locked(rpg, iid):                            # Beta 1.8: kłódka chroni przed sprzedażą
        return False, LOCKED
    v = item_sell_value(it)
    R.add_event(rpg, dict(t="sale", id="sl:" + secrets.token_hex(6), at=now or R.now_iso(), iid=iid, coins=v))
    return True, v


LOCKED = "Ten przedmiot jest zablokowany (kłódka) - odblokuj go na karcie przedmiotu, jeśli naprawdę chcesz go sprzedać."


def sell_batch_plan(rpg, entries):
    """Sprzedaż zbiorcza (Beta 1.8, rozdz. 8.5): sprawdzenie listy {"key", "n"} - klucz egzemplarza (iid) albo stosu
    ("def|q"). Odrzuca całość, jeśli choć jedna pozycja jest niedozwolona (nie ma jej, założona, zablokowana, skrzynia,
    za mało sztuk, powtórzona). Kwota liczona tutaj, nie w interfejsie. (True, pozycje zdarzenia, kwota) albo
    (False, powód, 0)."""
    st = R.state(rpg)
    stk = R.stacks(st)
    out, total, seen = [], 0, set()
    if not entries:
        return False, "Nic nie zaznaczono.", 0
    for x in entries:
        key = str(x.get("key", ""))
        if key in seen:
            return False, "Ta sama pozycja jest zaznaczona dwa razy.", 0
        seen.add(key)
        if "|" in key:
            did, q = key.split("|", 1)
            q, n = int(q), int(x.get("n", 0) or 0)
            d = I.DEFS.get(did)
            if not d or d.get("nosell") or n <= 0 or n > stk.get((did, q), 0):
                return False, f"{d['name'] if d else 'Pozycja'}: nie masz tylu sztuk (masz {stk.get((did, q), 0)}).", 0
            out.append({"def": did, "q": q, "n": n})
            total += I.sell_value(did, q) * n
        else:
            it = st["items"].get(key)
            if not it or it["state"] not in ("inventory", "equipped"):
                return False, "Jednego z zaznaczonych przedmiotów już nie masz.", 0
            name = I.DEFS[it["def"]]["name"]
            if it["state"] == "equipped":
                return False, f"{name} jest założony - najpierw go zdejmij.", 0
            if I.DEFS[it["def"]].get("nosell"):
                return False, f"{name}: tego nie można sprzedać.", 0
            if R.is_locked(rpg, key):
                return False, f"{name} jest zablokowany (kłódka) - odznacz go albo odblokuj.", 0
            out.append({"iid": key})
            total += item_sell_value(it)
    return True, out, total


def sell_batch(rpg, entries, token, now=None):
    """Jedno zdarzenie "sale" z listą "batch" - wszystko albo nic; token z interfejsu = id zdarzenia (podwójne
    dotknięcie nie sprzeda drugi raz)."""
    ok, res, total = sell_batch_plan(rpg, entries)
    if not ok:
        return False, res
    ev = dict(t="sale", id="sl:b" + str(token), at=now or R.now_iso(), batch=res, coins=total)
    if not R.add_event(rpg, ev):
        return False, "Ta sprzedaż została już wykonana."
    if not next((s for s in R.state(rpg)["sales"] if s["id"] == ev["id"]), {}).get("ok"):
        rpg["events"] = [e for e in rpg["events"] if e.get("id") != ev["id"]]      # nie powinno się zdarzyć
        R.touch(rpg)
        return False, "Nie udało się sprzedać - nic się nie zmieniło."
    return True, ev


def sell_stack(rpg, def_id, q, n, now=None):
    st = R.state(rpg)
    have = R.stacks(st).get((def_id, int(q)), 0)
    n = int(n)
    if n <= 0 or n > have:
        return False, f"Masz tylko {have} szt."
    v = I.sell_value(def_id, q) * n
    R.add_event(rpg, dict(t="sale", id="sl:" + secrets.token_hex(6), at=now or R.now_iso(),
                          stack={"def": def_id, "q": int(q), "n": n}, coins=v))
    return True, v
