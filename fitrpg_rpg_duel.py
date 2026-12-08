# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - POJEDYNKI (Beta 1.5, specyfikacja v3.0 rozdz. 4.6-4.8, 19, 24.11).

Turowa walka: maks. 8 rund, w każdej obaj gracze wybierają akcję (Atak, Mocny cios, Szybki atak, Obrona, Kontratak,
zdolność peta; od Bety 1.6 także Parowanie, Zwód, Przełamanie gardy i Skupienie - akcje kosztują Skupienie: start 2,
maks. 4, +1 po każdej rundzie, protokół 2). Akcje są ujawniane razem, a oba telefony liczą ten sam wynik: wspólne ziarno z dwóch jednorazowych
liczb (nonce) i deterministyczny generator na każdą rundę. Statystyki przeciwnika telefon liczy SAM z przesłanych
definicji (wyposażenie, pet, premie drzewka) - przesłana moc bojowa nie jest brana na wiarę; wszystkie liczby są
sprawdzane (zakresy, katalog, limity). Wymieniane są tylko dane do walki: pseudonim, wygląd, wyposażenie, pet,
premie drzewka - bez historii treningów, masy ciała ani innych danych profilu.

Pojedynek nie zmienia XP, rekordów, ekwipunku ani petów. Wynik trafia do dziennika RPG jako zdarzenie „duel” (raz na
mecz); nagroda (tryb rankingowy): wygrana 30, przegrana 10, remis 15 monet, maks. 3 nagradzane walki dziennie i tylko
pierwsza walka dnia z tym samym przeciwnikiem.
"""
import copy
import hashlib
import json
import math
import random
import secrets

import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_pets as P
import fitrpg_rpg_skills as SK
import fitrpg_rpg_storage as R
import fitrpg_rpg_style as ST
import fitrpg_rzetelnosc as REL

ACTIONS = ["atk", "heavy", "quick", "def", "counter", "parry", "feint", "guard", "focus", "pet"]
ACTION_NAMES = {"atk": "Atak", "heavy": "Mocny cios", "quick": "Szybki atak", "def": "Obrona", "counter": "Kontratak",
                "parry": "Parowanie", "feint": "Zwód", "guard": "Przełamanie gardy", "focus": "Skupienie",
                "pet": "Zdolność peta"}
ACTION_INFO = {"atk": "zwykłe obrażenia", "heavy": "obrażenia ×1,45, ale przeciwnik ma +10 pp uniku",
               "quick": "obrażenia ×0,75 i +10 pp szansy krytycznej", "def": "nie atakujesz, otrzymujesz o 45% mniej",
               "counter": "na mocny cios: −55% obrażeń i kontra ×0,7; inaczej −20% obrażeń",
               "parry": "bez ataku: na Atak i Mocny cios −65% i kontra ×0,5; na Szybki atak −30%",
               "feint": "×0,55; na Obronę i Kontratak ×0,90 i omija połowę ich osłony",
               "guard": "×1,05, ignoruje połowę bloku tarczy i 25% pancerza",
               "focus": "+2 Skupienia; następny atak w ciągu 2 rund +15% obrażeń i +5 pp krytyka", "pet": ""}
COST = B.DUEL_COST
_STRIKES = ("atk", "heavy", "quick")                     # ataki wzmacniane przez Skupienie


# ------------------------------------------------------------------------------------------------
#  ZGODNOŚĆ I DANE GRACZA
# ------------------------------------------------------------------------------------------------
def catalog_hash():
    s = "|".join(sorted(I.DEFS)) + f"|{B.CATALOG_VERSION}|" + ",".join(B.PET_SPECIES)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def snapshot(data, rpg, name):
    """Dane do walki (rozdz. 19.4) - bez historii, masy ciała i danych profilu."""
    st = R.state(rpg)
    eq = {slot: [it["def"], int(it["q"]), int(it.get("lvl", 0)), [[x["e"], round(float(x["v"]), 5)] for x in it.get("ench", [])]]
          for slot, it in R.equipped_map(rpg).items()}
    p = P.active(st)
    cos = ST.effective_cos(rpg, st)                      # Beta 1.9: opcje z Kolekcji tylko, gdy odblokowane
    return dict(name=R.clean_name(name) or "Gracz", uid=R.h12("duel", rpg.get("uid", "")),
                cos={k: int(cos.get(k, v)) for k, v in B.COSMETIC_DEFAULT.items()},
                eq=eq, pet=[p["species"], int(p["q"]), int(p["lvl"]), p["name"]] if p else None,
                tn=list(SK.state(data, rpg)["active"]),   # Beta 1.13: węzły drzewka (premie liczy przeciwnik sam)
                u=1 if REL.analyze(data)["unreliable"] else 0)   # profil z wpisami wymagającymi weryfikacji


def hello(snap, mode="rank"):
    return dict(t="hello", p=B.DUEL_PROTOCOL, b=B.BALANCE_VERSION, c=catalog_hash(), n=secrets.token_hex(8),
                m="friend" if mode == "friend" else "rank", s=snap)


def _num(x, lo, hi, kind=float):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError("to nie liczba")
    if isinstance(x, float) and not math.isfinite(x):
        raise ValueError("NaN / nieskończoność")
    if kind is int and isinstance(x, float) and x != int(x):
        raise ValueError("niecałkowita")
    v = kind(x)
    if not lo <= v <= hi:
        raise ValueError("liczba poza zakresem")
    return v


def validate_loadout(eq):
    """Beta 1.13 (specyfikacja naprawcza, G1): zestaw jako całość - broń dwuręczna wyklucza cokolwiek w lewej ręce
    (broń, tarczę, katalizator); lewa ręka: broń jednoręczna, tarcza albo katalizator; prawa ręka: tylko broń; każdy
    przedmiot w slocie zgodnym z definicją. Niezgodny zestaw = odrzucenie całych danych (bez cichych poprawek)."""
    m, o = eq.get("mainHand"), eq.get("offHand")
    md = I.DEFS[m[0]] if m else None
    od = I.DEFS[o[0]] if o else None
    if md and md["category"] != "weapon":
        raise ValueError("prawa ręka")
    if md and md.get("hands") == 2 and od:
        raise ValueError("broń dwuręczna z drugim przedmiotem")
    if od and not ((od["category"] == "weapon" and od.get("hands") == 1) or od["category"] == "offhand"):
        raise ValueError("lewa ręka")
    for slot, v in eq.items():
        if slot not in I.slots_for(I.DEFS[v[0]]):
            raise ValueError("slot")


def validate_tree(nodes):
    """Beta 1.13 (G2): węzły drzewka - znane, bez powtórzeń, z zależnościami spełnionymi wcześniej na liście
    (kolejność aktywacji), nie więcej niż limit punktów. Premie liczone lokalnie (SK.bonus - te same limity co
    w statystykach); przesłane premie nie są przyjmowane."""
    if not isinstance(nodes, list) or len(nodes) > B.TREE_POINTS_MAX:
        raise ValueError("drzewko: liczba węzłów")
    seen = []
    for nid in nodes:
        n = SK.NODE.get(nid) if isinstance(nid, str) else None
        if n is None or nid in seen or not SK.deps_ok(n, seen):
            raise ValueError("drzewko: węzeł")
        seen.append(nid)
    return seen


def validate_hello(h):
    """(True, czysty hello) albo (False, powód). Sprawdza wersje i każdą liczbę (rozdz. 19.2, 19.4)."""
    try:
        if not isinstance(h, dict) or h.get("t") != "hello":
            return False, "To nie jest kod pojedynku FitRPG."
        if h.get("p") != B.DUEL_PROTOCOL or h.get("b") != B.BALANCE_VERSION or h.get("c") != catalog_hash():
            return False, "Wymagana ta sama wersja gry - zaktualizujcie oba telefony do tej samej wersji FitRPG."
        s = h.get("s") or {}
        if not isinstance(s, dict) or "tree" in s:      # Beta 1.13: premie drzewka nie są przyjmowane od przeciwnika
            raise ValueError("drzewko")
        out = dict(name=R.clean_name(s.get("name")) or "Gracz", uid=str(s.get("uid", ""))[:16], cos={}, eq={}, pet=None, tree=[],
                   u=1 if s.get("u") else 0)            # przeciwnik ma wpisy wymagające weryfikacji
        lims = dict(skin=len(B.SKIN_TONES), hairColor=len(B.HAIR_COLORS), hair=len(B.HAIR_STYLES), outfit=len(B.OUTFITS),
                    accent=len(B.ACCENTS))
        for k, n in lims.items():
            out["cos"][k] = _num((s.get("cos") or {}).get(k, 0), 0, n - 1, int)
        for slot, v in (s.get("eq") or {}).items():
            if slot not in B.SLOTS:
                raise ValueError("slot")
            did, q, lvl, ench = v
            d = I.DEFS[str(did)]
            if not I.slots_for(d) or (slot not in I.slots_for(d)):
                raise ValueError("slot przedmiotu")
            q = _num(q, 1, 6, int)
            if q not in d["qualities"]:
                raise ValueError("jakość")
            lvl = _num(lvl, 0, B.LEVEL_MAX, int)
            en = [dict(e=str(e), v=_num(x, -1e6, 1e6)) for e, x in (ench or [])]
            if en and not I.enchant_valid(en, d["id"], q, any_q=True):     # Beta 1.15: ulepszone / ze zwoju
                raise ValueError("zaklęcia")
            out["eq"][slot] = [d["id"], q, lvl, [[x["e"], x["v"]] for x in en]]
        validate_loadout(out["eq"])
        if s.get("pet"):
            sp, q, lvl, name = s["pet"]
            if sp not in B.PET_BONUS:
                raise ValueError("pet")
            out["pet"] = [sp, _num(q, 1, 6, int), _num(lvl, 0, B.PET_LEVEL_MAX, int), R.clean_name(name) or sp]
        out["tn"] = validate_tree(s.get("tn") or [])
        out["tree"] = [[k, v] for k, v in SK.bonus(out["tn"])]
        return True, dict(h, s=out, n=str(h.get("n", ""))[:32], m="friend" if h.get("m") == "friend" else "rank")
    except (ValueError, TypeError, KeyError):
        return False, "Dane przeciwnika są nieprawidłowe (uszkodzony kod albo inna wersja gry)."


# ------------------------------------------------------------------------------------------------
#  STATYSTYKI DO WALKI (liczone z definicji, rozdz. 4)
# ------------------------------------------------------------------------------------------------
def _stats(snap):
    eq = {s: {"def": v[0], "q": v[1], "lvl": v[2], "ench": [{"e": e, "v": x} for e, x in v[3]]} for s, v in snap["eq"].items()}
    pet = None
    if snap.get("pet"):
        sp, q, lvl, name = snap["pet"]
        pet = dict(name=name, species=sp, spname=P.INFO[sp]["name"], q=q, lvl=lvl, bonus=P.bonuses(sp, q, lvl))
    tree = snap.get("tree") if "tree" in snap else SK.bonus([n for n in snap.get("tn") or [] if n in SK.NODE])
    return I.char_stats(eq, pet, [tuple(x) for x in tree or []])


_FCACHE = {}


def fighter(snap):
    """Statystyki walki z danych gracza (wynik zapamiętany - te same dane w każdej rundzie; tylko do odczytu)."""
    key = json.dumps(snap, sort_keys=True, ensure_ascii=False)
    f = _FCACHE.get(key)
    if f is None:
        if len(_FCACHE) > 64:
            _FCACHE.clear()
        f = _FCACHE[key] = _fighter(snap)
    return f


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def has_shield(snap):
    """Tarcza w lewej ręce (Beta 1.16: tylko do opisu i efektu Mistrzowskie nitowanie - blok tarczy jest statystyką)."""
    o = (snap.get("eq") or {}).get("offHand")
    if not o:
        return False
    d = I.DEFS[o[0]]
    return d["category"] == "offhand" and d.get("cls") == "shield"


def _fighter(snap):
    """Statystyki walki = statystyki postaci z panelu (Beta 1.16: bez mnożników i limitów tylko dla pojedynku); w walce
    dochodzą tylko efekty kompletu 5/5 i cechy specjalne (Beta 1.14)."""
    cs = _stats(snap)
    f, raw = cs["final"], cs["raw"]
    phys, elem_total = f["dpsPhys"], max(0.0, f["dps"] - f["dpsPhys"])
    sh = {"resFire": raw.get("dmgFire", 0.0), "resIce": raw.get("dmgIce", 0.0), "resPoison": raw.get("dmgPoison", 0.0),
          "resLight": raw.get("dmgLight", 0.0), "resMagic": raw.get("dmgMagic", 0.0)}
    for k in B.ELEM_RES:
        sh[k] += raw.get("dmgElem", 0.0) / 4
    tot = sum(max(0.0, v) for v in sh.values())
    elem = {k: elem_total * max(0.0, v) / tot for k, v in sh.items()} if tot > 0 and elem_total > 0 else {}
    block, block_red, shield = f["block"], f["blockRed"], has_shield(snap)
    # Beta 1.14: efekt kompletu 5/5 i cechy specjalne (tylko pojedynek)
    fx = next((e["id"] for e in cs.get("effects", []) if e.get("id") in B.DUEL_SET_FX), None)
    sp = {k: _clamp(raw.get(k, 0.0), 0.0, mx) for k, mx in B.DUEL_SPECIAL_MAX.items()}
    if fx == "runiczny_rezonans":
        elem = {k: v * (1 + B.DUEL_SET_FX[fx]) for k, v in elem.items()}
        elem_total = sum(elem.values())
    if fx == "mistrzowskie_nitowanie" and shield and block > 0:
        block_red = min(B.DUEL_BLOCK_RED_MAX + B.DUEL_SET_FX[fx], block_red + B.DUEL_SET_FX[fx])
    return dict(hp=f["hp"], phys=phys, elem=elem, crit=f["crit"], critDmg=f["critDmg"], dodge=f["dodge"], block=block,
                blockRed=block_red, armor=f["armor"], res={k: f[k] for k in B.RES_KEYS}, lifesteal=f["lifesteal"],
                cp=f["cp"], dps=f["dps"], pet=snap["pet"][0] if snap.get("pet") else None,
                duel_dps=phys + elem_total, wm=f["wm"], shield=shield, fx=fx, sp=sp, ranged=bool(f.get("ranged")),
                heavyArmor=(cs.get("arch") or {}).get("heavy", 0) >= B.ARCHETYPE_MIN_PIECES)


def cp_of(snap):
    return fighter(snap)["cp"]


# ------------------------------------------------------------------------------------------------
#  WALKA
# ------------------------------------------------------------------------------------------------
def match_id(nonce_a, nonce_b):
    return hashlib.sha1(f"{nonce_a}|{nonce_b}|{B.DUEL_PROTOCOL}".encode("utf-8")).hexdigest()[:16]


def new_match(hello_a, hello_b, mode=None):
    """Gracz 0 = zakładający pojedynek (A), 1 = dołączający (B). Tryb wybiera A."""
    fa, fb = fighter(hello_a["s"]), fighter(hello_b["s"])
    mid = match_id(hello_a["n"], hello_b["n"])
    st = B.DUEL_FOCUS_START
    return dict(v=B.DUEL_PROTOCOL, id=mid, seed=int(hashlib.sha256(mid.encode()).hexdigest()[:15], 16),
                mode=mode or hello_a.get("m", "rank"), snaps=[hello_a["s"], hello_b["s"]],
                max=[round(fa["hp"], 3), round(fb["hp"], 3)], hp=[round(fa["hp"], 3), round(fb["hp"], 3)],
                cd=[0, 0], shield=[0.0, 0.0], slow=[0, 0], evade=[0, 0], focus=[st, st], buff=[0, 0], r=0,
                done=False, winner=None, log=[])


def available(state, side):
    """Akcje możliwe w tej rundzie: koszt Skupienia nie większy niż saldo, zdolność peta - pet bez odnowienia."""
    s = state["snaps"][side]
    f = state.get("focus", [B.DUEL_FOCUS_START] * 2)[side]
    return [a for a in ACTIONS if COST[a] <= f and (a != "pet" or (s.get("pet") and state["cd"][side] == 0))]


def _plan(act, species):
    p = dict(mult=0.0, crit=0.0, ign=0.0, fire=0.0, heal=0.0, shield=0.0, red=0.0)
    if act in B.DUEL_MULT:
        p["mult"] = B.DUEL_MULT[act]
        if act == "quick":
            p["crit"] = B.DUEL_QUICK_CRIT
        if act == "guard":                               # Przełamanie gardy: 25% pancerza mniej
            p["ign"] = B.DUEL_GUARD_ARMOR
    elif act == "def":
        p["red"] = B.DUEL_DEFEND
    elif act == "pet":
        p.update({"P01": dict(mult=1.20, crit=0.20), "P02": dict(red=0.25, shield=0.04), "P03": dict(mult=1.30),
                  "P04": dict(mult=0.80), "P05": dict(mult=1.45), "P06": dict(heal=0.05, mult=0.50), "P07": dict(heal=0.07),
                  "P08": dict(mult=1.25, ign=0.20), "P09": dict(mult=1.20, fire=0.12)}[species])
    return p


def _strike(rng, X, Y, mult, crit_bonus, dodge_bonus, ign, fire, block_mult=1.0, opt=None):
    """Jedno trafienie X w Y. opt (Beta 1.14, efekty specjalne): conv - część obrażeń fizycznych zamieniona w ogień,
    light - dodatkowe obrażenia od błyskawic (część obrażeń fizycznych), quick_full - krytyczny Szybki atak bez kary.
    Cechy specjalne X (sp): armorPen (obrażenia fizyczne przeciw pancerzowi), accuracy (mniej uniku Y), dmgShield
    (obrażenia mimo bloku); Srebrna pieczęć Y osłabia obrażenia żywiołów i magii X."""
    o = opt or {}
    sp, fy = X.get("sp") or {}, Y.get("fx")
    r_dodge, r_var, r_crit, r_block = rng.random(), rng.random(), rng.random(), rng.random()
    if r_dodge < min(B.DUEL_DODGE_MAX, max(0.0, Y["dodge"] + dodge_bonus - sp.get("accuracy", 0.0))):
        return dict(dmg=0.0, dodge=True, crit=False, block=False, magic=False)
    lo, hi = B.DUEL_HIT_SPREAD
    crit = r_crit < min(B.DUEL_CRIT_MAX, X["crit"] + crit_bonus)
    if crit and o.get("quick_full"):                     # Prąd powietrza: krytyczny Szybki atak bez kary ×0,75
        mult /= B.DUEL_MULT["quick"]
    k = mult * (lo + (hi - lo) * r_var) * (X["critDmg"] if crit else 1.0)
    armor_red = I.armor_red(Y["armor"] * (1 - ign), X.get("wm", 1.0))     # Beta 1.16: wobec broni napastnika
    cap = B.CAPS["totalRed"]
    phys = X["phys"] * (1 + (sp.get("armorPen", 0.0) if Y["armor"] > 0 else 0.0))
    conv = _clamp(o.get("conv", 0.0), 0.0, 1.0)
    emul = 1 - (B.DUEL_SET_FX["srebrna_pieczec"] if fy == "srebrna_pieczec" else 0.0)
    dmg = phys * (1 - conv) * k * (1 - min(cap, 1 - (1 - armor_red) * (1 - max(0.0, Y["res"]["resPhys"]))))
    for rk, v in X["elem"].items():
        dmg += v * k * (1 - min(cap, max(0.0, Y["res"][rk]))) * emul
    fire_all = fire + conv * (1 + (sp.get("armorPen", 0.0) if Y["armor"] > 0 else 0.0))
    if fire_all:
        dmg += X["phys"] * fire_all * k * (1 - min(cap, max(0.0, Y["res"]["resFire"]))) * emul
    if o.get("light"):
        dmg += X["phys"] * o["light"] * k * (1 - min(cap, max(0.0, Y["res"]["resLight"]))) * emul
    magic = bool(X["elem"]) or fire_all > 0 or bool(o.get("light"))
    block = Y["block"] > 0 and r_block < Y["block"]
    if block:
        dmg *= min(1.0, (1 - Y["blockRed"] * block_mult) * (1 + sp.get("dmgShield", 0.0)))
    # Beta 1.16: bez normalizacji trafień (Beta 1.9-1.15: limit 40% HP celu przy Q5-Q6) - pełne obrażenia
    return dict(dmg=max(0.0, dmg), dodge=False, crit=crit, block=block, magic=magic)


def _reduction(act_i, act_j, plan_j, fx_j=None):
    """Osłona obrońcy j przed akcją napastnika i (Beta 1.6: Parowanie, Zwód omija połowę Obrony / Kontrataku).
    Beta 1.14: Postawa strażnika / Miedziany mur wzmacniają Obronę."""
    red = plan_j["red"]
    if act_j == "def" and fx_j in ("postawa_straznika", "miedziany_mur"):
        red = min(0.90, red + B.DUEL_SET_FX[fx_j])
    if act_j == "counter":
        red = B.DUEL_COUNTER_RED if act_i == "heavy" else B.DUEL_COUNTER_ELSE
    elif act_j == "parry":
        red = B.DUEL_PARRY_RED if act_i in ("atk", "heavy") else B.DUEL_PARRY_RED_QUICK if act_i == "quick" else 0.0
    if act_i == "feint" and act_j in ("def", "counter"):
        red *= 1 - B.DUEL_FEINT_IGNORE
    return red


# ------------------------------------------------------------------------------------------------
#  Beta 1.14: EFEKTY SPECJALNE (komplety 5/5, cechy specjalne broni, biżuterii i zaklęć) - tylko pojedynek.
#  Stan efektów jest częścią stanu meczu (s["fx"][strona]), więc oba telefony liczą to samo.
# ------------------------------------------------------------------------------------------------
FX = B.DUEL_SET_FX
FX_NAMES = {st["b5"]["id"]: st["b5"]["name"] for st in I.SETS.values()}
FX_INFO = {st["b5"]["id"]: st["b5"]["text"] for st in I.SETS.values()}
SPECIAL_INFO = {
    "dmgHeavy": "mocny cios zadaje więcej obrażeń",
    "fastDmg": "szybki atak zadaje więcej obrażeń",
    "fastCrit": "szybki atak ma większą szansę krytyczną",
    "firstAtk": "ataki w pierwszej rundzie zadają więcej obrażeń",
    "vsHeavy": "więcej obrażeń przeciw rywalowi w ciężkiej zbroi (min. 3 części)",
    "armorPen": "więcej obrażeń fizycznych przeciw rywalowi z pancerzem",
    "accuracy": "rywal ma mniejszą szansę uniku",
    "dmgShield": "zablokowany cios traci mniej obrażeń",
    "regen": "po każdej rundzie odzyskujesz część maks. HP",
}


def _arm(x, fid):
    """Premia do następnego ataku (Lekki krok, Zaprawiony w boju, Równowaga) - nie sumuje się, liczy się większa."""
    if FX[fid] >= x.get("nx", 0.0):
        x["nx"], x["nxf"] = FX[fid], fid


def _attack_fx(s, x, Fi, Fj, act, p):
    """Mnożnik, premia krytyka, ogień, opcje trafienia i lista wyzwolonych efektów napastnika."""
    fid, sp = Fi.get("fx"), Fi.get("sp") or {}
    m, crit_b, fire, opt, got = p["mult"], p["crit"], p["fire"], {}, []
    if act == "heavy":
        m *= 1 + sp.get("dmgHeavy", 0.0)
        if fid == "tytanowa_sila" or (fid == "celownik_ksiezyca" and Fi.get("ranged")):
            m *= 1 + FX[fid]
            got.append(fid)
        if fid == "serce_smoka" and int(x.get("smok", 0)) <= 0:
            fire += FX[fid][1]
            x["smok"] = FX[fid][0]
            got.append(fid)
    if act == "quick":
        m *= 1 + sp.get("fastDmg", 0.0)
        crit_b += sp.get("fastCrit", 0.0)
        if fid == "prad_powietrza":
            opt["quick_full"] = True
    if s["r"] == 0:
        m *= 1 + sp.get("firstAtk", 0.0)
    if Fj.get("heavyArmor"):
        m *= 1 + sp.get("vsHeavy", 0.0)
    if x.get("nx"):                                      # przygotowana premia z poprzedniej rundy
        m *= 1 + float(x["nx"])
        got.append(x.get("nxf", ""))
        x["nx"], x["nxf"] = 0.0, ""
    if fid == "instynkt_lowcy" and not x.get("h1"):
        crit_b += FX[fid]
        got.append(fid)
    x["h1"] = 1
    if fid == "zarzacy_slad" and act == "atk":
        opt["conv"] = FX[fid]
        got.append(fid)
    if fid == "wyladowanie":
        x["n"] = int(x.get("n", 0)) + 1
        if x["n"] % FX[fid][0] == 0:
            opt["light"] = FX[fid][1]
            got.append(fid)
    return m, crit_b, fire, opt, [g for g in got if g]


def _defend_fx(rng, x, Fj, act_j, hit, max_hp):
    """Efekty obrońcy przy otrzymanym trafieniu (także kontrze) - zmieniają hit na miejscu; zwracają wyzwolone."""
    fid, got = Fj.get("fx"), []
    if hit["dodge"]:
        if fid == "lekki_krok":
            _arm(x, fid)
            got.append(fid)
        return got
    if fid == "znikniecie" and not x.get("zn"):
        x["zn"] = 1
        if rng.random() < FX[fid]:
            hit.update(dmg=0.0, dodge=True, crit=False, block=False)
            return [fid]
    if fid == "nieugiety" and not x.get("nu"):
        x["nu"] = 1
        hit["dmg"] *= 1 - FX[fid]
        got.append(fid)
    if fid == "aegis" and not x.get("ae") and hit["dmg"] >= FX[fid][0] * max_hp:
        x["ae"] = 1
        hit["dmg"] *= 1 - FX[fid][1]
        got.append(fid)
    if fid == "krysztalowa_bariera" and not x.get("kb") and hit.get("magic"):
        x["kb"] = 1
        hit["dmg"] *= 1 - FX[fid]
        got.append(fid)
    if fid == "czarna_skala" and act_j == "def" and hit["crit"]:
        hit["dmg"] *= 1 - FX[fid]
        got.append(fid)
    if fid == "zaprawiony" and hit["crit"]:
        _arm(x, fid)
        got.append(fid)
    return got


def _passive_fx(Fj, act_j, hit):
    """Stałe efekty obrońcy, które zadziałały przy tym trafieniu (tylko do opisu rundy - liczone w _strike/_reduction)."""
    fid = Fj.get("fx")
    if hit["dodge"] or not fid:
        return []
    if (fid in ("postawa_straznika", "miedziany_mur") and act_j == "def") or \
            (fid == "srebrna_pieczec" and hit.get("magic")) or (fid == "mistrzowskie_nitowanie" and hit["block"]):
        return [fid]
    return []


def _after_hit_fx(s, x, Fi, i):
    """Po odjęciu obrażeń: Popiół odrodzenia (raz, HP do zera -> 8%), Kościany kolos (raz, poniżej 30% -> tarcza)."""
    fid, mx = Fi.get("fx"), s["max"][i]
    if fid == "popiol_odrodzenia" and s["hp"][i] <= 0 and not x.get("po"):
        x["po"] = 1                                      # jednorazowa rezerwa: cios z większym zapasem nadal zabija
        s["hp"][i] += FX[fid] * mx
        return [FX_NAMES[fid]] if s["hp"][i] > 0 else []
    if fid == "koscianny_kolos" and 0 < s["hp"][i] < FX[fid][0] * mx and not x.get("ko"):
        x["ko"] = 1
        s["shield"][i] += FX[fid][1] * mx
        return [FX_NAMES[fid]]
    return []


def _heal_fx(s, Fi, act, crit, x):
    """Koniec rundy: leczenie z efektów (część maks. HP) i Równowaga po Obronie. Zwraca (część HP, nazwy)."""
    fid, sp = Fi.get("fx"), Fi.get("sp") or {}
    heal, got = sp.get("regen", 0.0), []
    if fid == "zar_otchlani" and crit:
        heal += FX[fid]
        got.append(FX_NAMES[fid])
    if fid == "zielona_regeneracja" and (s["r"] + 1) % FX[fid][0] == 0:
        heal += FX[fid][1]
        got.append(FX_NAMES[fid])
    if fid == "rownowaga" and act == "def":
        _arm(x, fid)
    return heal, got


def resolve(state, act_a, act_b):
    """Jedna runda: obie akcje naraz. Nieprawidłowa / niedostępna (za droga) akcja albo brak wyboru = Obrona.
    Beta 1.6: koszt Skupienia pobierany przy rozstrzygnięciu (saldo nigdy ujemne), Skupienie +2, po rundzie +1 (maks. 4);
    przygotowany atak (Skupienie) wzmacnia następny Atak / Mocny / Szybki w ciągu 2 rund."""
    s = copy.deepcopy(state)
    if s["done"]:
        return s
    s.setdefault("focus", [B.DUEL_FOCUS_START] * 2)
    s.setdefault("buff", [0, 0])
    s.setdefault("evade", s.pop("feint", [0, 0]))
    F = [fighter(s["snaps"][0]), fighter(s["snaps"][1])]
    acts = [a if a in available(s, i) else "def" for i, a in enumerate((act_a, act_b))]
    rng = random.Random(f"{s['seed']}:{s['r']}")
    plans = [_plan(acts[i], F[i]["pet"]) for i in (0, 1)]
    f0 = list(s["focus"])
    for i in (0, 1):
        s["focus"][i] = max(0, s["focus"][i] - COST[acts[i]])
        if acts[i] == "focus":
            s["focus"][i] = min(B.DUEL_FOCUS_MAX, s["focus"][i] + B.DUEL_FOCUS_GAIN)
    used = [acts[i] in _STRIKES and s["buff"][i] > 0 for i in (0, 1)]
    for i in (0, 1):
        if used[i]:
            plans[i]["mult"] *= 1 + B.DUEL_FOCUS_BUFF_DMG
            plans[i]["crit"] += B.DUEL_FOCUS_BUFF_CRIT
        if acts[i] == "feint" and acts[1 - i] in ("def", "counter"):
            plans[i]["mult"] = B.DUEL_FEINT_VS_DEF
    slow, s["slow"] = list(s["slow"]), [0, 0]
    req = (act_a, act_b)
    out = [dict(act=acts[i], hit=None, counter=None, taken=0.0, heal=0.0, f0=f0[i], f1=s["focus"][i], boost=used[i],
                req=req[i] if req[i] in ACTIONS and req[i] != acts[i] else None) for i in (0, 1)]
    dmg, dealt = [0.0, 0.0], [0.0, 0.0]
    X = s.setdefault("fx", [{}, {}])                     # Beta 1.14: stan efektów specjalnych (liczniki, jednorazowe)
    crit_by = [False, False]
    for i in (0, 1):                                     # tarcza Wiernej osłony działa już w tej rundzie
        s["shield"][i] += plans[i]["shield"] * s["max"][i]
    for i in (0, 1):
        j, p = 1 - i, plans[i]
        if p["mult"] <= 0:
            continue
        mult, crit_b, fire, opt, hfx = _attack_fx(s, X[i], F[i], F[j], acts[i], p)
        hit = _strike(rng, F[i], F[j], mult * (0.9 if slow[i] else 1.0), crit_b,
                      (B.DUEL_HEAVY_DODGE if acts[i] == "heavy" else 0.0) + (0.20 if s["evade"][j] else 0.0), p["ign"],
                      fire, (1 - B.DUEL_GUARD_BLOCK) if acts[i] == "guard" else 1.0, opt)
        s["evade"][j] = 0                                # Akrobacja (pet) działa do najbliższego otrzymanego ataku
        hit["dmg"] *= 1 - _reduction(acts[i], acts[j], plans[j], F[j].get("fx"))
        dfx = _defend_fx(rng, X[j], F[j], acts[j], hit, s["max"][j]) + _passive_fx(F[j], acts[j], hit)
        if not hit["dodge"] and ((opt.get("quick_full") and hit["crit"]) or
                                 (F[i].get("fx") == "runiczny_rezonans" and F[i]["elem"])):
            hfx.append(F[i]["fx"])
        if hfx:                                          # efekty napastnika / obrońcy (do opisu rundy)
            hit["fx"] = [FX_NAMES.get(x, x) for x in hfx]
        if dfx:
            hit["dfx"] = [FX_NAMES.get(x, x) for x in dfx]
        crit_by[i] = crit_by[i] or hit["crit"]
        dmg[j] += hit["dmg"]
        dealt[i] += hit["dmg"]
        out[i]["hit"] = hit
    for j in (0, 1):                                     # kontratak na mocny cios, parowanie ataku / mocnego ciosu
        i = 1 - j
        k = (B.DUEL_COUNTER_HIT if acts[j] == "counter" and acts[i] == "heavy" else
             B.DUEL_PARRY_HIT if acts[j] == "parry" and acts[i] in ("atk", "heavy") else 0.0)
        if k > 0:
            hit = _strike(rng, F[j], F[i], k, 0.0, 0.0, 0.0, 0.0)
            dfx = _defend_fx(rng, X[i], F[i], acts[i], hit, s["max"][i]) + _passive_fx(F[i], acts[i], hit)
            if dfx:
                hit["dfx"] = [FX_NAMES.get(x, x) for x in dfx]
            crit_by[j] = crit_by[j] or hit["crit"]
            dmg[i] += hit["dmg"]
            dealt[j] += hit["dmg"]
            out[j]["counter"] = hit
    for i in (0, 1):
        d = dmg[i]
        if s["shield"][i] > 0:
            a = min(s["shield"][i], d)
            s["shield"][i] -= a
            d -= a
        s["hp"][i] -= d
        out[i]["taken"] = round(d, 2)
        rfx = _after_hit_fx(s, X[i], F[i], i)            # Popiół odrodzenia, Kościany kolos
        if rfx:
            out[i]["fx"] = out[i].get("fx", []) + rfx
    for i in (0, 1):
        if s["hp"][i] > 0:
            heal = plans[i]["heal"] * s["max"][i] + F[i]["lifesteal"] * dealt[i]
            heal_fx, names = _heal_fx(s, F[i], acts[i], crit_by[i], X[i])
            heal += heal_fx * s["max"][i]
            if names:
                out[i]["fx"] = out[i].get("fx", []) + names
            if heal > 0:
                before = s["hp"][i]
                s["hp"][i] = min(s["max"][i], s["hp"][i] + heal)
                out[i]["heal"] = round(s["hp"][i] - before, 2)
        X[i]["smok"] = max(0, int(X[i].get("smok", 0)) - 1)
        if acts[i] == "pet":
            sp = F[i]["pet"]
            s["cd"][i] = B.PET_ABILITY[sp][2]
            if sp == "P03":
                s["slow"][1 - i] = 1                     # Szarża: przeciwnik wolniejszy w następnej rundzie
            if sp == "P04":
                s["evade"][i] = 1
    for i in (0, 1):                                     # przygotowany atak: zużyty, nowy (2 rundy) albo mija
        s["buff"][i] = 0 if used[i] else B.DUEL_FOCUS_BUFF_ROUNDS if acts[i] == "focus" else max(0, s["buff"][i] - 1)
        s["focus"][i] = min(B.DUEL_FOCUS_MAX, s["focus"][i] + B.DUEL_FOCUS_REGEN)    # +1 na następną rundę
    s["cd"] = [max(0, c - 1) for c in s["cd"]]
    s["hp"] = [round(x, 3) for x in s["hp"]]
    s["shield"] = [round(x, 3) for x in s["shield"]]
    s["r"] += 1
    s["log"].append(dict(r=s["r"], out=out, hp=list(s["hp"]), focus=list(s["focus"])))
    if min(s["hp"]) <= 0 or s["r"] >= B.DUEL_ROUNDS:
        s["done"] = True
        s["winner"] = _winner(s)
    return s


def _winner(s):
    ra, rb = (max(0.0, s["hp"][i]) / s["max"][i] for i in (0, 1))
    if s["hp"][0] <= 0 and s["hp"][1] <= 0:
        return None
    if s["hp"][1] <= 0:
        return 0
    if s["hp"][0] <= 0:
        return 1
    if abs(ra - rb) < 1e-9:
        return None
    return 0 if ra > rb else 1


def result_for(state, side):
    if state["winner"] is None:
        return "draw"
    return "win" if state["winner"] == side else "loss"


BOT_W = {"atk": 22, "heavy": 16, "quick": 14, "def": 9, "counter": 8, "parry": 8, "feint": 7, "guard": 7, "focus": 8,
         "pet": 16}


def bot_action(state, side):
    """Ruch przeciwnika w walce treningowej (z cieniem) - losowy, ale powtarzalny i rozsądny (Beta 1.6): tylko akcje,
    na które stać go Skupieniem, oszczędza przy niskim saldzie, wykorzystuje przygotowany atak, odpowiada na ostatnie
    ruchy przeciwnika (Zwód na obronę, Kontratak / Parowanie na ciężkie ciosy) i Przełamanie gardy na tarczę."""
    rng = random.Random(f"{state['seed']}:bot:{side}:{state['r']}")
    opts = available(state, side)
    f = state.get("focus", [B.DUEL_FOCUS_START] * 2)[side]
    w = dict(BOT_W)
    if state.get("buff", [0, 0])[side] > 0:
        for a, m in (("atk", 2.0), ("heavy", 2.2), ("quick", 1.5), ("focus", 0.2), ("def", 0.5), ("parry", 0.5)):
            w[a] *= m
    if f <= 1:
        w["focus"] *= 2.2
    elif f >= 3:
        w["focus"] *= 0.3
        w["heavy"] *= 1.3
        w["guard"] *= 1.3
    o = 1 - side
    last = [x["out"][o]["act"] for x in state.get("log", [])[-2:]]
    rep = 2.2 if len(last) == 2 and last[0] == last[1] else 1.0        # przeciwnik powtarza ruch - bot to karze
    for a in set(last):
        if a in ("def", "counter", "parry"):
            w["feint"] *= 1.8 * rep
            w["guard"] *= 1.2 * rep
        elif a == "heavy":
            w["counter"] *= 1.7 * rep
            w["parry"] *= 1.5 * rep
        elif a in ("atk", "guard"):
            w["parry"] *= 1.5 * rep
            w["counter"] *= 1.1 * rep if a == "guard" else 1.0
        elif a == "quick":
            w["def"] *= 1.4 * rep
            w["atk"] *= 1.2
        elif a == "feint":
            w["atk"] *= 1.4 * rep
            w["heavy"] *= 1.2 * rep
        elif a == "focus":
            w["def"] *= 1.6
            w["parry"] *= 1.4
    if state["snaps"][o].get("eq", {}).get("offHand") and fighter(state["snaps"][o])["block"] > 0:
        w["guard"] *= 1.4
    mine, theirs = (max(0.0, state["hp"][i]) / state["max"][i] for i in (side, o))
    if mine < 0.35:
        w["def"] *= 1.5
        w["parry"] *= 1.3
    if theirs < 0.25:
        w["heavy"] *= 1.5
        w["atk"] *= 1.3
    return rng.choices(opts, [w[a] for a in opts])[0]


# ------------------------------------------------------------------------------------------------
#  TRYB QR (rozdz. 19.3): zobowiązanie do akcji - przeciwnik nie widzi ruchu przed wybraniem swojego
# ------------------------------------------------------------------------------------------------
def commit(action, salt):
    return hashlib.sha256(f"{action}|{salt}".encode("utf-8")).hexdigest()[:16]


def new_salt():
    return secrets.token_hex(6)


# ------------------------------------------------------------------------------------------------
#  WYNIK I HISTORIA (rozdz. 19.6)
# ------------------------------------------------------------------------------------------------
def finish(rpg, state, side, now=None):
    """Zapis wyniku w dzienniku RPG (raz na mecz). Walka treningowa (tryb „bot”) też trafia do historii, bez nagrody."""
    if not state.get("done"):
        return False, "Pojedynek jeszcze trwa."
    opp = state["snaps"][1 - side]
    at = now or R.now_iso()
    ev = dict(t="duel", id="du:" + state["id"], mode=state.get("mode", "rank"), result=result_for(state, side),
              side=side, opp=opp.get("uid", ""), oname=opp.get("name", ""), day=at[:10], rounds=state["r"],
              hp=[round(max(0.0, state["hp"][i]) / state["max"][i], 3) for i in (0, 1)], seed=state["seed"],
              acts=[[x["out"][0]["act"], x["out"][1]["act"]] for x in state["log"]], proto=B.DUEL_PROTOCOL, at=at)
    if not R.add_event(rpg, ev):
        return False, "Ten pojedynek jest już zapisany."
    return True, next(d for d in R.state(rpg)["duels"] if d["id"] == ev["id"])


def history(rpg, limit=30):
    ds = sorted(R.state(rpg)["duels"], key=lambda d: d.get("at", ""), reverse=True)
    rank = {}
    for d in ds:
        if d.get("mode") == "bot":
            continue
        x = rank.setdefault(d.get("opp", ""), dict(name=d.get("oname", ""), win=0, loss=0, draw=0))
        x[d["result"]] = x.get(d["result"], 0) + 1
    return ds[:limit], sorted(rank.values(), key=lambda x: (-x["win"], x["loss"], x["name"]))


def rewarded_today(rpg, day):
    return sum(1 for d in R.state(rpg)["duels"] if d.get("day") == day and d.get("coins"))
