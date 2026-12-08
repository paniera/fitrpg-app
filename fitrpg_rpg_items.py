# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - PRZEDMIOTY I STATYSTYKI RPG (wspólne dla telefonu i komputera).

- DEFS: pełne definicje zbudowane z katalogu (fitrpg_rpg_katalog.py),
- wzory jakości i poziomu: M(q, l) = 1.70^(q-1) x (1 + 0.045 l), S = 1 + 0.25 (M - 1) (specyfikacja, rozdz. 3),
- statystyki egzemplarza (zawsze liczone od nowa z definicji, jakości, poziomu i zaklęć - bez kumulacji zaokrągleń),
- statystyki postaci: wyposażenie, profil archetypu zbroi, zestawy, capy (rozdz. 3.5, 4), combatPower (rozdz. 4.5),
- „Skąd pochodzą statystyki?” - wkład każdego źródła przed i po capach.

Statystyki bojowe nigdy nie wpływają na XP, poziomy, rekordy ani inne mechaniki treningowe.
"""
import math

import fitrpg_rpg_balans as B
import fitrpg_rpg_katalog as K


# ------------------------------------------------------------------------------------------------
#  WZORY JAKOŚCI I POZIOMU
# ------------------------------------------------------------------------------------------------
def Qm(q):
    return B.Q_BASE ** (int(q) - 1)


def Lm(level):
    return 1.0 + B.L_STEP * int(level)


def M(q, level=0):
    return Qm(q) * Lm(level)


def S(q, level=0):
    """S_TWO_HAND: od Bety 1.17 tylko do mnożnika broni dwuręcznej (two_hand_mult)."""
    return 1.0 + B.S_FACTOR * (M(q, level) - 1.0)


def SG(q, level=0):
    """Beta 1.17: S_GENERAL - zwykłe natywne cechy przedmiotów i szansa bloku tarczy."""
    return min(B.S_GEN_MAX, 1.0 + B.S_GEN_FACTOR * (M(q, level) - 1.0))


def SC(q, level=0):
    """Beta 1.17: S_CONDITIONAL - cechy sytuacyjne (B.COND_STATS)."""
    return min(B.S_COND_MAX, 1.0 + B.S_COND_FACTOR * (M(q, level) - 1.0))


def trait_scale(stat, q, level=0):
    """Mnożnik natywnej cechy wg jej rodzaju (Beta 1.17)."""
    return SC(q, level) if stat in B.COND_STATS else SG(q, level)


def MA(q, level=0):
    """Beta 1.16: mnożnik zbroi (pancerz i HP części zbroi, pancerz tarcz i biżuterii): M x (1 + ARMOR_GROWTH x (M - 1))."""
    m = M(q, level)
    return m * (1.0 + B.ARMOR_GROWTH * (m - 1.0))


def two_hand_mult(s):
    """Beta 1.16: mnożnik obrażeń broni dwuręcznej (s = S jakości i poziomu broni)."""
    return B.TWO_HAND_DMG + B.TWO_HAND_STEP * (s - 1.0)


def armor_red(armor, wm):
    """Beta 1.16: redukcja obrażeń fizycznych z pancerza wobec broni o mnożniku wm (jakość i poziom broni przeciwnika;
    pięści = 1): 0,70 x P / (P + K x wm)."""
    if not armor > 0:
        return 0.0
    return min(B.ARMOR_RED_MAX, B.ARMOR_RED_MAX * armor / (armor + B.ARMOR_RED_K * max(1e-9, wm)))


def expand(stats):
    """Rozwija skróty grup (resElem, resAll, resMagicAll) na pojedyncze statystyki."""
    out = []
    for k, v in stats:
        out += [(x, v) for x in B.STAT_GROUPS[k]] if k in B.STAT_GROUPS else [(k, v)]
    return out


# ------------------------------------------------------------------------------------------------
#  DEFINICJE
# ------------------------------------------------------------------------------------------------
MAT_BY_ID = {m[0]: m for m in K.MATERIALS}
MAT_BY_ID[K.URANIT[0]] = K.URANIT
DEFS = {}
SETS = {}


def _mat_color(mid, default="#888888"):
    m = MAT_BY_ID.get(mid)
    return m[4] if m else default


def _recipe(primary, support, units):
    tot = sum(r for _, r in primary) or 1.0
    return dict(primary=[(m, r / tot) for m, r in primary], support=support, units=units)


# motyw broni z nazwy: metal ostrza, drugi materiał, akcent koloru (receptura wg rozdz. 21.2 i wygląd ikony)
_THEMES = [
    (("srebrn", "księżyc", "biał"), "MET04", "#dfe4ec"), (("złot", "królew", "król"), "MET05", "#e7b53e"),
    (("tytan", "gigant", "olbrzym"), "MET06", "#9aa8b8"), (("lod", "mroź", "zimow", "szron"), "MET03", "#a6e8ff"),
    (("ogni", "popioł", "smocz", "płomien", "czerwon", "żar", "kuźni"), "MET03", "#ff6a3d"),
    (("burz", "grom", "wichr", "błyskaw", "nieb"), "MET03", "#a28bff"),
    (("cie", "cich", "noc", "złodziej", "krwaw", "bezszelest", "skorpion"), "MET03", "#5b4a7a"),
    (("runiczn",), "MET02", "#5ad1e6"), (("leśn", "dęb", "drwal", "myśliw", "wilk", "jele"), "MET02", "#5e8a4a"),
    (("kości", "kruszar"), "MET02", "#e9d6b0"),
]
_THEME_SECOND = {"#a6e8ff": "GEM16", "#ff6a3d": "GEM17", "#a28bff": "GEM15", "#5ad1e6": "GEM13", "#5b4a7a": "GEM07",
                 "#dfe4ec": "GEM10", "#e7b53e": "GEM09", "#e9d6b0": "BONE02", "#5e8a4a": "WOOD02", "#9aa8b8": "STONE09"}


def _theme(name):
    n = name.lower()
    for keys, metal, accent in _THEMES:
        if any(k in n for k in keys):
            return metal, accent
    return "MET03", "#b9c2cd"


def _weapon_recipe_v1(cls, name):
    """Receptura z Bet 1.0-1.5 - od Bety 1.6 tylko do kolorów ikony (wygląd broni się nie zmienia)."""
    metal, accent = _theme(name)
    gem = _THEME_SECOND.get(accent)
    if cls in ("miecz", "krotki_miecz", "rapier"):
        p, sup = [(metal, .7), ("WOOD02", .3)], "BIO05"
    elif cls in ("miecz_dlugi", "wielki_miecz"):
        p, sup = [(metal if metal != "MET02" else "MET03", .8), ("WOOD04", .2)], "TEX09"
    elif cls == "sztylet":
        p, sup = [(metal, .6), ("BIO02", .4)], "BIO01"
    elif cls in ("buzdygan", "mlot"):
        p, sup = [(metal if metal != "MET03" else "MET02", .8), ("WOOD02", .2)], "BIO03"
    elif cls == "katana":
        p, sup = [(metal if metal != "MET02" else "MET11", .6), ("TEX03", .4)], "TEX07"
    elif cls in ("wlocznia", "halabarda"):
        p, sup = [(metal, .6), ("WOOD03", .4)], "BIO05"
    elif cls in ("topor", "topor_bojowy"):
        p, sup = [(metal, .75), ("WOOD02", .25)], "BIO03"
    elif cls.startswith("luk"):
        p, sup = [("WOOD04" if cls != "luk_dlugi" else "WOOD05", .5), ("TEX04", .25), ("BIO14", .25)], "TEX01"
    elif cls.startswith("kusza"):
        p, sup = [(metal, .65), ("WOOD02", .25), ("TEX04", .10)], "MET03"
    else:                                                       # laska, różdżka
        p, sup = [("WOOD06", .5), (gem or "GEM13", .5)], "TEX09"
    if gem and cls not in ("laska", "rozdzka") and not cls.startswith("luk") and len(p) == 2:
        p = [p[0], (gem, p[1][1])]                              # motyw broni (np. kryształ mrozu zamiast drewna)
    return p, sup, accent


# v3.0 Beta 1.6: receptury tylko z 32 aktywnych surowców (rebalans, rozdz. 5.4). Motyw broni (z nazwy) wybiera drugi
# materiał i - dla żywiołów, srebra, złota i run - pomocniczy (pył / esencja).
_SECOND_V2 = {"#a6e8ff": "GEM04", "#ff6a3d": "GEM03", "#a28bff": "GEM13", "#5ad1e6": "GEM13", "#5b4a7a": "TEX03",
              "#dfe4ec": "GEM06", "#e7b53e": "GEM03", "#e9d6b0": "BONE01", "#5e8a4a": "WOOD02", "#9aa8b8": "STONE05"}
_SUPPORT_V2 = {"#a6e8ff": "ALC02", "#ff6a3d": "ALC01", "#a28bff": "ALC03", "#5ad1e6": "ALC13", "#dfe4ec": "ALC07",
               "#e7b53e": "ALC05"}


def _weapon_recipe(cls, name):
    metal, accent = _theme(name)
    gem = _SECOND_V2.get(accent)
    if cls in ("miecz", "krotki_miecz", "rapier"):
        p, sup = [(metal, .7), ("WOOD02", .3)], "BIO03"
    elif cls in ("miecz_dlugi", "wielki_miecz"):
        p, sup = [(metal if metal != "MET02" else "MET03", .8), ("WOOD06", .2)], "TEX09"
    elif cls == "sztylet":
        p, sup = [(metal, .6), ("BIO02", .4)], "BIO01"
    elif cls in ("buzdygan", "mlot"):
        p, sup = [(metal if metal != "MET03" else "MET02", .8), ("WOOD02", .2)], "BIO03"
    elif cls == "katana":
        p, sup = [(metal if metal != "MET02" else "MET03", .6), ("TEX03", .4)], "BIO02"
    elif cls in ("wlocznia", "halabarda"):
        p, sup = [(metal, .6), ("WOOD02", .4)], "BIO02"
    elif cls in ("topor", "topor_bojowy"):
        p, sup = [(metal, .75), ("WOOD02", .25)], "BIO03" if cls == "topor" else "BONE01"
    elif cls.startswith("luk"):
        p, sup = [("WOOD04" if cls != "luk_dlugi" else "WOOD06", .5), ("TEX03", .25), ("BIO15", .25)], "TEX01"
    elif cls.startswith("kusza"):
        p, sup = [(metal, .65), ("WOOD02", .25), ("TEX01", .10)], "MET02"
    else:                                                       # laska, różdżka
        p, sup = [("WOOD06", .5), (gem or "GEM13", .5)], "TEX09"
    if gem and cls not in ("laska", "rozdzka") and not cls.startswith("luk") and len(p) == 2:
        p = [p[0], (gem, p[1][1])]
    return p, _SUPPORT_V2.get(accent, sup)


def _canon_recipe(r):
    """Receptura w aktywnych surowcach: archiwalne id zamienione na odpowiedniki (te same pozycje zsumowane)."""
    acc = {}
    for m, ratio in r["primary"]:
        c = K.MATERIAL_ALIASES.get(m, m)
        acc[c] = acc.get(c, 0.0) + ratio
    return dict(primary=list(acc.items()), support=K.MATERIAL_ALIASES.get(r["support"], r["support"]), units=r["units"])


def _build():
    # surowce, Uranit, skarby, specjalne
    for mid, name, grp, val, col, lore in K.MATERIALS + [K.URANIT]:
        uran = mid == "URANIT"
        DEFS["mat_" + mid] = dict(id="mat_" + mid, name=name, desc=lore, category="material", group=grp, slot=None,
                                  stack=True, qualities=[B.URANIT_QUALITY] if uran else list(B.QUALITIES), sell=val,
                                  color=col, icon=("uranit" if uran else "mat_" + grp), mat=mid)
    for tid, name, val, col, lore in K.TREASURES:
        DEFS["treasure_" + tid] = dict(id="treasure_" + tid, name=name, desc=lore, category="treasure", slot=None,
                                       stack=True, qualities=list(B.QUALITIES), sell=val, color=col,
                                       icon="treasure_" + tid)
    for sid, name, lore in K.SPECIALS:
        d = dict(id="special_" + sid, name=name, desc=lore, category="special", slot=None, icon="special_" + sid.lower())
        if sid == "ESSENCE":
            d.update(stack=True, qualities=[B.ESSENCE_QUALITY], sell=B.ESSENCE_SELL, color="#a65cff")
        elif sid == "SCROLL":
            d.update(stack=False, qualities=list(B.QUALITIES), sell=B.SCROLL_SELL, color="#e8dcc0")
        elif sid == "CHEST":                             # v3.0 Beta 1.3: skrzynia za kryształy - nie do sprzedania
            d.update(stack=False, qualities=list(B.QUALITIES), sell=0, color="#a8703e", nosell=True)
        else:
            d.update(stack=False, qualities=list(B.QUALITIES), sell=B.EGG_SELL, color="#f3ead7")
        DEFS[d["id"]] = d
    # zbroje (24 zestawy x 5; od Bety 1.6 aktywne zestawy mają receptury z katalogu SET_RECIPES)
    for (sid, arch, sname, pieces, prim, sup, b2, b4, b5, flaw, pal, adj, lore) in K.ARMOR_SETS:
        prim, sup = K.SET_RECIPES.get(sid, (prim, sup))
        ids = []
        for slot, pname in zip(B.ARMOR_SLOTS, pieces):
            arm, hp = B.ARMOR_SLOT_BASE[slot]
            did = f"armor_{sid}_{slot}"
            ids.append(did)
            DEFS[did] = dict(id=did, name=pname, desc=f"{lore} {K.PIECE_LORE[arch][slot]}", category="armor",
                             slot=slot, set=sid, arch=arch, stack=False, qualities=list(B.QUALITIES),
                             base=dict(armor=arm * B.ARCHETYPES[arch]["armor"] + adj / 5.0, hp=hp),
                             traits=list(B.ARMOR_SLOT_TRAIT[slot]), pool=slot,
                             recipe=_recipe(prim, sup, B.UPGRADE_BASE_UNITS[slot]), sellKey=slot,
                             palette=pal, icon="armor_" + slot)
        SETS[sid] = dict(id=sid, name=f"Zestaw {sname}", arch=arch, pieces=ids, b2=b2, b4=b4,
                         b5=dict(id=b5[0], name=b5[1], text=b5[2]), flaw=flaw, armorAdj=adj, palette=pal, lore=lore)
    # broń
    for wid, name, cls, traits, lore in K.WEAPONS:
        cname, hands, dmg, aps, ranged, ctraits = B.WEAPON_CLASSES[cls]
        look, _, accent = _weapon_recipe_v1(cls, name)          # kolory ikony jak dotąd
        prim, sup = _weapon_recipe(cls, name)
        key = "weapon2" if hands == 2 else "weapon1"
        DEFS["weapon_" + wid] = dict(id="weapon_" + wid, name=name, desc=lore, category="weapon", slot="weapon",
                                     cls=cls, clsName=cname, hands=hands, ranged=ranged, stack=False,
                                     qualities=list(B.QUALITIES), base=dict(dmg=dmg, aps=aps),
                                     traits=list(ctraits) + list(traits), pool="weapon",
                                     recipe=_recipe(prim, sup, B.UPGRADE_BASE_UNITS[key]), sellKey=key,
                                     palette=(_mat_color(look[0][0]), _mat_color(look[1][0]) if len(look) > 1 else "#6b4a33",
                                              accent), icon="weapon_" + cls)
    # lewa ręka (Beta 1.6: tarcza - metal + skóra niedźwiedzia + granit, nić runiczna; katalizator - kryształ motywu +
    # srebro, pył motywu albo pył pradawnej magii; kolory ikon jak dotąd)
    for oid, name, kind, blk, red, arm, traits, lore in K.OFFHANDS:
        shield = kind == "shield"
        theme_metal, accent = _theme(name)
        n = name.lower()
        if shield:
            base_m = theme_metal if "drewnian" not in n else "WOOD02"
            look = [(base_m, .6), ("BIO03", .2), ("STONE02" if "runiczn" not in n else "GEM13", .2)]
            prim = [(base_m if base_m != "MET03" else "MET02", .6), ("BIO11" if "smocz" in n else "BIO03", .2),
                    ("STONE02" if "runiczn" not in n else "GEM13", .2)]
            sup = "TEX09"
        else:
            look = [(_THEME_SECOND.get(accent, "GEM13"), .6), ("MET04", .4)]
            prim, sup = [(_SECOND_V2.get(accent, "GEM13"), .6), ("MET04", .4)], _SUPPORT_V2.get(accent, "ALC13")
        base = dict(armor=arm, block=blk, blockRed=red or (B.SHIELD_DEFAULT_BLOCK_RED if shield else 0.0))
        DEFS["offhand_" + oid] = dict(id="offhand_" + oid, name=name, desc=lore, category="offhand", slot="offHand",
                                      cls=kind, stack=False, qualities=list(B.QUALITIES), base=base, traits=list(traits),
                                      pool="shield" if shield else "catalyst",
                                      recipe=_recipe(prim, sup, B.UPGRADE_BASE_UNITS["shield" if shield else "catalyst"]),
                                      sellKey="offhand",
                                      palette=(_mat_color(look[0][0]), _mat_color(look[1][0]), accent),
                                      icon=("shield_" if shield else "catalyst_") + oid)
    # biżuteria (Beta 1.6: klejnot najbliższy kolorem spośród aktywnych; naszyjnik - nić runiczna, pierścień - esencja
    # życia)
    for jid, name, kind, traits, gem, lore in K.JEWELRY:
        metal = "MET05" if any(x in name.lower() for x in ("smocz", "słońc", "siły", "krwaw")) else "MET04"
        gem_id = min((g for g in K.MATERIALS if g[2] == "gem" and g[0] in K.ACTIVE_MATERIAL_IDS),
                     key=lambda g: _cdist(g[4], gem))[0]
        prim = [(metal, .5 if kind == "neck" else .6), (gem_id, .5 if kind == "neck" else .4)]
        sup = "TEX09" if kind == "neck" else "ALC05"
        DEFS["jewel_" + jid] = dict(id="jewel_" + jid, name=name, desc=lore, category="jewelry",
                                    slot="neck" if kind == "neck" else "ring", stack=False, qualities=list(B.QUALITIES),
                                    base=dict(armor=B.JEWEL_ARMOR[kind]), traits=list(traits), pool=kind,
                                    recipe=_recipe(prim, sup, B.UPGRADE_BASE_UNITS[kind]), sellKey=kind,
                                    palette=(_mat_color(metal), gem, gem), icon=("neck_" if kind == "neck" else "ring_") + jid)


def _cdist(a, b):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return sum((x - y) ** 2 for x, y in zip(pa, pb))


_build()
CATEGORY_NAMES = {"armor": "Zbroje", "weapon": "Bronie", "offhand": "Tarcze i katalizatory", "jewelry": "Biżuteria",
                  "material": "Surowce", "treasure": "Skarby", "special": "Specjalne"}
EQUIP_CATEGORIES = ("armor", "weapon", "offhand", "jewelry")


def is_equipment(d):
    return d["category"] in EQUIP_CATEGORIES


# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.6: AKTYWNY KATALOG, ARCHIWUM I ODPOWIEDNIKI SUROWCÓW (rebalans, rozdz. 2)
# ------------------------------------------------------------------------------------------------
ACTIVE_MATS = ["mat_" + m for m in K.ACTIVE_MATERIAL_IDS]
MAT_CANON = {}                       # "mat_X" -> aktywny odpowiednik (aktywny surowiec -> on sam)
MAT_ALIASES_OF = {m: [m] for m in ACTIVE_MATS}       # aktywny surowiec -> on i jego archiwalne odpowiedniki
_ACTIVE_EQUIP = ({"armor_" + s for s in K.ACTIVE_SETS} | {"weapon_" + w for w in K.ACTIVE_WEAPONS} |
                 {"offhand_" + o for o in K.ACTIVE_OFFHANDS})


def _flags():
    for d in DEFS.values():
        if d["category"] == "material":
            if d["id"] == "mat_URANIT":
                d["active"] = True
                continue
            mid = d["mat"]
            c = "mat_" + K.MATERIAL_ALIASES.get(mid, mid)
            MAT_CANON[d["id"]] = c
            d["active"] = d["id"] == c
            if not d["active"]:
                d["legacy"], d["canon"] = True, c
                MAT_ALIASES_OF[c].append(d["id"])
        elif is_equipment(d):
            if d["category"] == "jewelry":
                d["active"] = True
            elif d["category"] == "armor":
                d["active"] = "armor_" + d["set"] in _ACTIVE_EQUIP
            else:
                d["active"] = d["id"] in _ACTIVE_EQUIP
            if not d["active"]:
                d["legacy"] = True
            d["recipe"] = _canon_recipe(d["recipe"])         # każda receptura (też archiwalna) w aktywnych surowcach
        else:
            d["active"] = True


_flags()
ACTIVE_EQUIPMENT = [d["id"] for d in DEFS.values() if is_equipment(d) and d["active"]]


def canon(def_id):
    """Aktywny odpowiednik surowca ("mat_MET12" -> "mat_MET06"); inne definicje bez zmian."""
    return MAT_CANON.get(def_id, def_id)


def alias_text(def_id):
    """„Archiwalny - może zastąpić: …” dla archiwalnego surowca (None dla aktywnych i innych definicji)."""
    d = DEFS.get(def_id)
    if not d or not d.get("legacy") or d["category"] != "material":
        return None
    return f"Archiwalny surowiec - może zastąpić: {DEFS[d['canon']]['name']} (w recepturach kowala)."


def slots_for(d):
    """Sloty postaci, do których pasuje definicja."""
    s = d.get("slot")
    if s == "weapon":
        return ["mainHand", "offHand"] if d["hands"] == 1 else ["mainHand"]
    if s == "ring":
        return ["ring1", "ring2"]
    return [s] if s in B.SLOTS else []


def pool_of(d):
    return B.ENCHANT_POOLS.get(d.get("pool"), [])


# ------------------------------------------------------------------------------------------------
#  STATYSTYKI EGZEMPLARZA
# ------------------------------------------------------------------------------------------------
def item_stats(def_id, q, level=0, enchants=()):
    """Statystyki jednego egzemplarza: obrażenia broni wg M, pancerz i HP wg MA (Beta 1.16), natywne procenty wg
    S_GENERAL albo S_CONDITIONAL (Beta 1.17; do 1.16 wg S), zaklęcia bez skalowania. Beta 1.16: broń dwuręczna x two_hand_mult; tarcza - blok i skuteczność jednakowe dla
    modeli (SHIELD_BLOCK / SHIELD_RED, blok rośnie wg S); katalizator - stałe wzmocnienie obrażeń (CATALYST_POWER).
    Zwraca dict: flat (armor, hp, dmg, dmgMin, dmgMax, aps, block, blockRed, power) i traits [(statystyka, wartość)]."""
    d = DEFS[def_id]
    m, s, ma = M(q, level), S(q, level), MA(q, level)
    b = d.get("base", {})
    flat = {}
    if "armor" in b and b["armor"]:
        flat["armor"] = b["armor"] * ma
    if b.get("hp"):
        flat["hp"] = b["hp"] * ma
    if "dmg" in b:
        base = b["dmg"] * (two_hand_mult(s) if d.get("hands") == 2 else 1.0)
        flat["dmg"] = base * m
        flat["dmgMin"], flat["dmgMax"] = base * .9 * m, base * 1.1 * m
        flat["aps"] = b["aps"]                                   # bazowe APS to cecha klasy broni (stałe)
    if b.get("block"):                                           # Beta 1.16: jednakowy blok każdej tarczy
        sg = SG(q, level)                                        # Beta 1.17: wg S_GENERAL, maks. SHIELD_BLOCK_MAX
        flat["block"] = min(B.SHIELD_BLOCK_MAX, B.SHIELD_BLOCK + B.SHIELD_BLOCK_STEP * (sg - 1.0))
        flat["blockRed"] = B.SHIELD_RED + B.SHIELD_RED_STEP * (sg - 1.0)
    if d.get("category") == "offhand" and d.get("cls") == "catalyst":
        flat["power"] = B.CATALYST_POWER
    sg, sc = SG(q, level), SC(q, level)                          # Beta 1.17: cechy zwykłe / sytuacyjne
    traits = [(k, v * (sc if k in B.COND_STATS else sg)) for k, v in d.get("traits", [])]
    traits += [(B.ENCHANTS[e["e"]][0], float(e["v"])) for e in enchants or ()]
    return dict(flat=flat, traits=traits)


def sell_value(def_id, q, level=0, n_ench=0):
    """Wartość sprzedaży (rozdz. 10.5): wyposażenie ceil(baza x M x (1 + 0.08 x zaklęcia)), surowiec / skarb
    ceil(baza x Q), specjalne wg reguł z balansu."""
    d = DEFS[def_id]
    if is_equipment(d):
        return int(math.ceil(B.SELL_BASE[d["sellKey"]] * M(q, level) * (1 + B.SELL_ENCHANT_BONUS * n_ench) - 1e-9))
    if d["id"] == "special_ESSENCE":
        return B.ESSENCE_SELL
    if d.get("nosell"):
        return 0
    if d["id"] == "mat_URANIT":
        return B.URANIT_SELL
    return int(math.ceil(d["sell"] * Qm(q) - 1e-9))


def split_units(total, primary):
    """Podział jednostek materiałów głównych wg proporcji receptury (rozdz. 12.3): deterministycznie, zaokrąglenie
    połówek w górę, ostatni materiał dostaje resztę - suma zawsze równa total (np. 50/50 z 5 = 3 + 2)."""
    out, left = [], int(total)
    for i, (mid, ratio) in enumerate(primary):
        n = left if i == len(primary) - 1 else int(math.floor(total * ratio + 0.5))
        n = max(0, min(n, left))
        left -= n
        out.append((mid, n))
    return out


def upgrade_cost(def_id, q, level):
    """Koszt ulepszenia u kowala (rozdz. 12.2, 12.4): kind "level" (poziom L -> L+1, materiały jakości przedmiotu),
    "quality" (przy L10: jakość Q -> Q+1, materiały jakości Q+1 i Uranit) albo "max" (Q6 / L10).
    mats: [(id surowca bez "mat_", jakość, sztuk)] - materiały główne i pomocniczy."""
    d = DEFS[def_id]
    r = d.get("recipe")
    if not r:
        return None
    u, SL, SQ = r["units"], B.SMITH_LEVEL, B.SMITH_QUALITY
    q, level = int(q), int(level)
    up = lambda x: max(1, int(math.ceil(x - 1e-9)))     # liczba całkowita, nigdy mniej niż 1 sztuka
    if level < B.LEVEL_MAX:                             # Beta 1.6: ceil(u(0,75 + 0,10 L)), ceil(u(0,15 + 0,04 L))
        main = up(u * (SL["main_base"] + SL["main_step"] * level))
        sup = up(u * (SL["sup_base"] + SL["sup_step"] * level))
        coins = up(SL["coin_base"] * (level + 1) ** SL["coin_exp"] * (1 + SL["coin_q"] * (q - 1)))
        mats = [(m, q, n) for m, n in split_units(main, r["primary"]) if n > 0] + [(r["support"], q, sup)]
        return dict(kind="level", mats=mats, uranit=0, coins=coins, to=(q, level + 1))
    if q < max(B.QUALITIES):                            # Beta 1.6: ceil(u(1,5 + 0,5 Q)), max(1, ceil(0,3 u))
        main = up(u * (SQ["main_base"] + SQ["main_q"] * q))
        sup = up(u * SQ["sup"])
        mats = [(m, q + 1, n) for m, n in split_units(main, r["primary"]) if n > 0] + [(r["support"], q + 1, sup)]
        return dict(kind="quality", mats=mats, uranit=up((q + 1) / SQ["uranit_div"]),
                    coins=up(SQ["coin_base"] * q ** SQ["coin_exp"]), to=(q + 1, 0))
    return dict(kind="max")


def craft_base(def_id):
    """v3.0 Beta 1.9 (P2, rozdz. 10.5): koszt wytworzenia z istniejącej receptury - ceil(units x CRAFT_MAIN) materiałów
    głównych wg udziałów (split_units), ceil(units x CRAFT_SUP) pomocniczego, ceil(units x CRAFT_COINS) monet; wszystko
    jakości CRAFT_MAT_Q. Osobna funkcja - upgrade_cost (poziom / jakość) się nie zmienia. None bez receptury."""
    d = DEFS.get(def_id)
    r = (d or {}).get("recipe")
    if not r:
        return None
    up = lambda x: int(math.ceil(x - 1e-9))              # noqa: E731
    u = r["units"]
    prim = [("mat_" + m, n) for m, n in split_units(up(u * B.CRAFT_MAIN), r["primary"]) if n > 0]
    return dict(primary=prim, support=("mat_" + r["support"], up(u * B.CRAFT_SUP)), coins=up(u * B.CRAFT_COINS),
                q=B.CRAFT_MAT_Q)


def dismantle_out(def_id, q):
    """v3.0 Beta 1.9 (P2, rozdz. 5.3): zwrot z rozłożenia - floor(DISMANTLE_MAIN x ilość materiału głównego) i
    floor(DISMANTLE_SUP x ilość pomocniczego z kosztu wytworzenia (craft_base), w jakości przedmiotu. Poziom i zaklęcia
    nic nie dodają; bez losowania. Gdy wszystko wyjdzie 0 - 1 sztuka pierwszego materiału głównego.
    [(id surowca z "mat_", jakość, sztuk)] - te same pozycje zsumowane."""
    b = craft_base(def_id)
    if not b:
        return []
    down = lambda x: int(math.floor(x + 1e-9))           # noqa: E731
    out = {}
    for m, n in [(m, down(n * B.DISMANTLE_MAIN)) for m, n in b["primary"]] + \
            [(b["support"][0], down(b["support"][1] * B.DISMANTLE_SUP))]:
        if n > 0:
            out[m] = out.get(m, 0) + n
    if not out and b["primary"]:
        out[b["primary"][0][0]] = 1
    return [(m, int(q), n) for m, n in out.items()]


def material_upgrade_cost(def_id, q):
    """Przemiana surowca Q -> Q+1 (rozdz. 12.5; Beta 1.6: 3 + (Q-1) sztuk jakości Q, bez Uranitu, 20 x Q monet).
    Archiwalny surowiec przetwarza się w swój aktywny odpowiednik (def - wynik), a do kosztu liczą się też inne
    odpowiedniki tego samego surowca. None, gdy niemożliwa (Uranit, nie-surowiec, Q6)."""
    d = DEFS.get(def_id)
    q = int(q)
    if not d or d["category"] != "material" or def_id == "mat_URANIT" or q >= max(B.QUALITIES):
        return None
    SM = B.SMITH_MATERIAL
    return dict(n=SM["base"] + (q - 1), uranit=SM["uranit"], coins=SM["coins"] * q, to=q + 1, out=canon(def_id))


def enchant_range(eid, q):
    """Zakres zaklęcia dla jakości q (rozdz. 14.5): przedział Q1 x mnożnik jakości."""
    stat, pos, neg = B.ENCHANTS[eid]
    m = B.ENCHANT_QUALITY_RANGE[int(q)]
    return stat, (pos[0] * m, pos[1] * m), (neg[0] * m, neg[1] * m)


def enchant_value_ok(eid, v, q):
    """Czy wartość mieści się w zakresie dodatnim albo ujemnym zaklęcia dla jakości q."""
    _, pos, neg = enchant_range(eid, q)
    return pos[0] - 1e-6 <= v <= pos[1] + 1e-6 or neg[1] - 1e-6 <= v <= neg[0] + 1e-6


def enchant_value_any_q(eid, v):
    """Beta 1.15: wartość osiągalna w grze dla zaklęcia na przedmiocie DOWOLNEJ jakości. Zaklęcie zostaje bez zmian, gdy
    kowal podnosi jakość przedmiotu (wartość z niższej jakości), a zwój z przedmiotu wyższej jakości wolno nałożyć na
    przedmiot niższej jakości (wartość z wyższej jakości). Zakresy kolejnych jakości zachodzą na siebie, więc dozwolony
    jest przedział od dolnej granicy jakości I do górnej granicy jakości VI."""
    _, p1, n1 = enchant_range(eid, min(B.QUALITIES))
    _, p6, n6 = enchant_range(eid, max(B.QUALITIES))
    return p1[0] - 1e-6 <= v <= p6[1] + 1e-6 or n6[1] - 1e-6 <= v <= n1[0] + 1e-6


def enchant_valid(ench, def_id, q, any_q=False):
    """v3.0 Beta 1.2: czy lista zaklęć jest poprawna dla definicji i jakości (rozdz. 14.1, 14.5, 14.7): maks. 3,
    rodzaje z puli slotu bez powtórzeń, każda wartość w zakresie dodatnim albo ujemnym tej jakości.
    any_q=True (Beta 1.15, dane przeciwnika w pojedynku): wartość z zakresu dowolnej jakości - przedmiot mógł zostać
    ulepszony po zaklęciu albo dostać zwój z przedmiotu wyższej jakości (enchant_value_any_q)."""
    pool = set(pool_of(DEFS[def_id]))
    if not isinstance(ench, list) or len(ench) > B.ENCHANT_MAX:
        return False
    seen = set()
    for x in ench:
        if not isinstance(x, dict) or x.get("e") not in pool or x["e"] in seen:
            return False
        seen.add(x["e"])
        try:
            v = float(x.get("v"))
        except (TypeError, ValueError):
            return False
        if not (enchant_value_any_q(x["e"], v) if any_q else enchant_value_ok(x["e"], v, q)):
            return False
    return True


def enchant_text(e):
    """„Atak +2,1%” - zaklęcie słownie (znak zawsze widoczny w tekście, nie tylko kolorem - rozdz. 14.5)."""
    stat = B.ENCHANTS[e["e"]][0]
    return f"{stat_label(stat)} {fmt_stat(stat, float(e['v']))}"


def enchantable(d):
    """Czy zaklinacz może pracować na definicji (tylko wyposażenie z pulą zaklęć - nie pety, jajka, surowce)."""
    return bool(d) and is_equipment(d) and bool(pool_of(d))


# ------------------------------------------------------------------------------------------------
#  STATYSTYKI POSTACI
# ------------------------------------------------------------------------------------------------
def _add(acc, k, v):
    acc[k] = acc.get(k, 0.0) + v


def char_stats(equipped, pet=None, tree=None):
    """equipped: {slot: egzemplarz (dict: def, q, lvl, ench)}. Zwraca końcowe statystyki postaci, wartości przed capami,
    źródła (wkład każdego przedmiotu, profilu archetypu, zestawów i aktywnego peta) oraz combatPower.
    pet (v3.0 Beta 1.4): aktywny pet z premiami już przeliczonymi wg jakości i poziomu (fitrpg_rpg_pets.stat_pet) -
    dochodzą do sumy przed globalnymi capami, tak jak premie wyposażenia. Drzewko umiejętności - kolejna beta."""
    flat = dict(armor=0.0, hp=0.0)
    pct = {}
    sources = []
    weapons = {}
    shield = None
    power = 0.0                                          # Beta 1.16: wzmocnienie obrażeń z katalizatora
    arm_base = arm_ref = 0.0                             # Beta 1.16: pancerz Q1/L0 i ten sam x mnożnik broni tej jakości
    arch_count, set_count = {}, {}
    for slot in B.SLOTS:
        it = equipped.get(slot)
        if not it:
            continue
        d = DEFS.get(it["def"])
        if d is None:
            continue
        st = item_stats(it["def"], it["q"], it.get("lvl", 0), it.get("ench", ()))
        contrib = {}
        for k in ("armor", "hp"):
            if st["flat"].get(k):
                flat[k] += st["flat"][k]
                contrib[k] = st["flat"][k]
        if st["flat"].get("armor"):
            a0 = st["flat"]["armor"] / MA(it["q"], it.get("lvl", 0))
            arm_base += a0
            arm_ref += a0 * M(it["q"], it.get("lvl", 0))
        if st["flat"].get("power"):
            power += st["flat"]["power"]
            contrib["power"] = st["flat"]["power"]
        for k, v in expand(st["traits"]):
            _add(pct, k, v)
            _add(contrib, k, v)
        if d["category"] == "weapon":
            weapons[slot] = (d, st)
            contrib.update(dmg=st["flat"]["dmg"], apsBase=st["flat"]["aps"])
        if d["category"] == "offhand" and d["cls"] == "shield":
            shield = st
            contrib.update(block=st["flat"]["block"], blockRed=st["flat"]["blockRed"])
        if d["category"] == "armor":
            arch_count[d["arch"]] = arch_count.get(d["arch"], 0) + 1
            set_count[d["set"]] = set_count.get(d["set"], 0) + 1
        sources.append(dict(src=B.SLOT_NAMES[slot], name=d["name"], q=it["q"], lvl=it.get("lvl", 0), stats=contrib))
    # profil archetypu zbroi (raz, od 3 z 5 części)
    for arch, n in arch_count.items():
        if n >= B.ARCHETYPE_MIN_PIECES:
            a = B.ARCHETYPES[arch]
            contrib = {}
            for k, v in expand(a["profile"] + a["flaw"]):
                _add(pct, k, v)
                _add(contrib, k, v)
            sources.append(dict(src="Profil zbroi", name=f"Zbroja {a['name'].lower()} ({n}/5)", stats=contrib))
    # zestawy: 2/5, 4/5, 5/5 (efekt specjalny do pojedynków), wada od 2/5 - liczone raz
    effects = []
    for sid, n in set_count.items():
        st_ = SETS[sid]
        if n < 2:
            continue
        contrib = {}
        bonus = list(st_["b2"]) + (list(st_["b4"]) if n >= 4 else [])
        for k, v in expand(bonus + list(st_["flaw"])):
            _add(pct, k, v)
            _add(contrib, k, v)
        if n >= 5:
            effects.append(dict(id=st_["b5"]["id"], name=st_["b5"]["name"], text=st_["b5"]["text"], set=st_["name"]))
        sources.append(dict(src="Zestaw", name=f"{st_['name']} ({n}/5)", stats=contrib))
    if pet:                                              # v3.0 Beta 1.4: aktywny pet (rozdz. 13.6)
        contrib = {}
        for k, v in pet["bonus"]:
            _add(pct, k, v)
            _add(contrib, k, v)
        sources.append(dict(src="Pet", name=f"{pet['name']} ({pet['spname']}, {B.QUALITY_NAMES[int(pet['q'])]}, "
                                            f"poziom {pet['lvl']})", stats=contrib))
    if tree:                                             # v3.0 Beta 1.5: aktywne umiejętności (już po limitach drzewka)
        contrib = {}
        for k, v in expand(tree):
            _add(pct, k, v)
            _add(contrib, k, v)
        sources.append(dict(src="Drzewko", name="Aktywne umiejętności", stats=contrib))
    # broń
    main = weapons.get("mainHand")
    off = weapons.get("offHand")
    if main:
        dmg, aps_base, ranged = main[1]["flat"]["dmg"], main[1]["flat"]["aps"], main[0]["ranged"]
        dmg_min, dmg_max = main[1]["flat"]["dmgMin"], main[1]["flat"]["dmgMax"]
        wname = main[0]["name"]
        mw = equipped["mainHand"]
        wm = M(mw["q"], mw.get("lvl", 0))                # Beta 1.16: mnożnik broni (przebicie pancerza przeciwnika)
    else:
        dmg, aps_base, ranged = B.FISTS["dmg"], B.FISTS["aps"], False
        dmg_min, dmg_max, wname = dmg * .9, dmg * 1.1, B.FISTS["name"]
        wm = 1.0
    raw = dict(pct)
    aps_bonus = pct.get("aps", 0.0) + (B.DUAL_WIELD_APS if main and off else 0.0)
    raw["apsTotal"] = aps_bonus
    caps = B.CAPS
    atk = min(caps["atk"], pct.get("atk", 0.0))
    aps_b = max(-0.5, min(caps["apsBonus"], aps_bonus))
    aps = aps_base * (1 + aps_b)
    dps = dmg * aps * (1 + atk) * (1 + (pct.get("dmgRanged", 0.0) if ranged else 0.0))
    if main and off:
        od = off[1]["flat"]
        dps += B.OFFHAND_WEAPON_DPS * od["dmg"] * od["aps"] * (1 + aps_b) * (1 + atk)
    dps *= 1 + power                                     # Beta 1.16: katalizator (stałe wzmocnienie, panel = pojedynek)
    elem = sum(pct.get(k, 0.0) for k in ("dmgFire", "dmgIce", "dmgPoison", "dmgLight", "dmgMagic", "dmgElem"))
    dps_total = dps * (1 + max(0.0, elem))
    max_hp = (B.BASE_CHAR["hp"] + flat["hp"]) * (1 + pct.get("hpPct", 0.0))
    armor = max(0.0, flat["armor"] * (1 + pct.get("armorPct", 0.0)))
    crit = min(caps["crit"], max(0.0, B.BASE_CHAR["crit"] + pct.get("crit", 0.0)))
    crit_dmg = min(caps["critDmg"], max(1.0, B.BASE_CHAR["critDmg"] + pct.get("critDmg", 0.0)))
    dodge = min(caps["dodge"], max(0.0, pct.get("dodge", 0.0)))
    block_raw = (shield["flat"]["block"] if shield else 0.0) + pct.get("block", 0.0) + \
        (pct.get("shieldBlock", 0.0) if shield else 0.0)
    block = min(caps["block"], max(0.0, block_raw))
    red_base = shield["flat"]["blockRed"] if shield else B.NO_SHIELD_BLOCK_RED
    block_red = min(caps["blockRed"], max(0.0, red_base + pct.get("blockRed", 0.0))) if block > 0 else 0.0
    res = {k: min(caps["res"], pct.get(k, 0.0)) for k in B.RES_KEYS}
    lifesteal = min(caps["lifesteal"], max(0.0, pct.get("lifesteal", 0.0)))
    cdr = min(caps["cdr"], max(0.0, pct.get("cdr", 0.0)))
    # Beta 1.16: redukcja w panelu - wobec broni tej samej jakości i poziomu co zbroja (w walce: broń przeciwnika)
    aref = arm_ref / arm_base if arm_base > 0 else 1.0
    armor_red_v = armor_red(armor, aref)
    phys_red = min(caps["totalRed"], 1 - (1 - armor_red_v) * (1 - max(0.0, res["resPhys"])))
    # Beta 1.16: Moc bojowa = pierwiastek z (obrażenia x przeżywalność) - rośnie razem z jakością broni i zbroi
    # Beta 1.18: obrażenia żywiołów omijają pancerz - w ocenie liczone jak fizyczne / (1 - typowa redukcja pancerza)
    off_v = (dps + max(0.0, dps_total - dps) / (1 - B.CP_EST["armor_red"])) * (1 + crit * (crit_dmg - 1))
    ehp = max_hp / max(0.05, 1 - phys_red) / max(0.05, 1 - dodge) / max(0.05, 1 - block * block_red)
    # Beta 1.17: + szacunek cech sytuacyjnych i efektu 5/5 (te same limity co w pojedynku)
    sp = {k: max(0.0, min(mx, pct.get(k, 0.0))) for k, mx in B.DUEL_SPECIAL_MAX.items()}
    e = B.CP_EST
    crit_mult = 1 + crit * (crit_dmg - 1)
    off_mult = (1 + e["heavy"] * sp["dmgHeavy"] + e["quick"] * sp["fastDmg"]
                + e["quick"] * sp["fastCrit"] * (crit_dmg - 1) / crit_mult + sp["firstAtk"] / e["rounds"]
                + e["vs_heavy"] * sp["vsHeavy"] + sp["armorPen"] * (dps / dps_total if dps_total > 0 else 1.0)
                + min(sp["accuracy"], e["dodge"]) / (1 - e["dodge"])
                + e["shield"] * e["shield_block"] * (1 - e["shield_red"]) * sp["dmgShield"])
    def_mult = 1 + sp["regen"] * e["regen_rounds"]
    fx = next((x["id"] for x in effects if x["id"] in B.FX_CP_PP), None)
    fx_pp, fx_kind = B.FX_CP_PP.get(fx, (0.0, "off"))
    fx_mult = 1 + max(0.0, fx_pp) * B.CP_PER_PP
    off_est, ehp_est = off_v * off_mult, ehp * def_mult
    cp = B.CP_SCALE * math.sqrt(max(0.0, off_est) * max(0.0, ehp_est)) * fx_mult
    final = dict(dps=dps_total, dpsPhys=dps, hit=dmg * (1 + atk), hitMin=dmg_min * (1 + atk), hitMax=dmg_max * (1 + atk),
                 aps=aps, apsBase=aps_base, crit=crit, critDmg=crit_dmg, hp=max_hp, armor=armor, armorRed=armor_red_v,
                 physRed=phys_red, block=block, blockRed=block_red, dodge=dodge, lifesteal=lifesteal, cdr=cdr,
                 atk=atk, cp=cp, weapon=wname, ranged=ranged, dual=bool(main and off), wm=wm, armorRef=aref,
                 power=power, offEst=off_est * (fx_mult if fx_kind == "off" else 1.0),
                 ehpEst=ehp_est * (fx_mult if fx_kind == "def" else 1.0), **res)
    specials = {k: v for k, v in pct.items() if B.STAT_META.get(k, ("", "", ""))[2] == "specjalne" and abs(v) > 1e-9}
    capped = {}
    for k, cap_key in (("crit", "crit"), ("dodge", "dodge"), ("atk", "atk"), ("lifesteal", "lifesteal"), ("cdr", "cdr")):
        v = pct.get(k, 0.0) + (B.BASE_CHAR.get(k, 0.0) if k == "crit" else 0.0)
        if v > caps[cap_key] + 1e-9:
            capped[k] = (v, caps[cap_key])
    if aps_bonus > caps["apsBonus"] + 1e-9:
        capped["aps"] = (aps_bonus, caps["apsBonus"])
    if B.BASE_CHAR["critDmg"] + pct.get("critDmg", 0.0) > caps["critDmg"] + 1e-9:
        capped["critDmg"] = (B.BASE_CHAR["critDmg"] + pct.get("critDmg", 0.0), caps["critDmg"])
    if block_raw > caps["block"] + 1e-9:
        capped["block"] = (block_raw, caps["block"])
    for k in B.RES_KEYS:
        if pct.get(k, 0.0) > caps["res"] + 1e-9:
            capped[k] = (pct[k], caps["res"])
    return dict(final=final, raw=raw, flat=flat, sources=sources, effects=effects, specials=specials, capped=capped,
                arch=dict(arch_count))


# ------------------------------------------------------------------------------------------------
#  PREZENTACJA
# ------------------------------------------------------------------------------------------------
def fmt_num(v, nd=1):
    s = f"{v:.{nd}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def fmt_stat(key, v, sign=True):
    """Tekst wartości statystyki wg jej rodzaju (pp, %, płaska)."""
    kind = B.STAT_META.get(key, ("", "pct", ""))[1]
    sg = "+" if sign and v > 0 else ("−" if v < 0 else "")
    av = abs(v)
    if kind == "pp":
        return f"{sg}{fmt_num(av * 100, 1)} pp"
    if kind == "flat":
        return f"{sg}{fmt_num(av, 1)}"
    return f"{sg}{fmt_num(av * 100, 1)}%"


def stat_label(key):
    return B.STAT_META.get(key, (key, "", ""))[0]


def _pc(v):
    return f"{fmt_num(v * 100, 0)}%"


def _build_stat_info():
    """v3.0 Beta 1.13 (specyfikacja naprawcza, H): opisy statystyk ze wspólnych stałych (B.CAPS, B.BASE_CHAR, pancerz,
    pojedynek) - żadna liczba nie jest wpisana ręcznie. Statystyki bazowe (panel postaci) i efektywne w pojedynku są
    opisane osobno."""
    c, b = B.CAPS, B.BASE_CHAR
    return {
        "dps": (f"Bazowy DPS (orientacyjny): średnie obrażenia broni × szybkość ataku × (1 + premia ataku); broń "
                f"dystansowa doda premię dystansową, obrażenia żywiołów - dodatkową część. Druga broń jednoręczna "
                f"dodaje {_pc(B.OFFHAND_WEAPON_DPS)} swojego DPS, katalizator +{_pc(B.CATALYST_POWER)} obrażeń, broń "
                f"dwuręczna ma obrażenia klasy ×{fmt_num(B.TWO_HAND_DMG, 2)}. W pojedynku liczą się dokładnie te "
                f"wartości. NIE uwzględnia: trafień krytycznych, obrony przeciwnika (pancerza, odporności, uniku, bloku), "
                f"umiejętności ani modyfikatorów sytuacyjnych."),
        "hit": "Średnie obrażenia jednego trafienia (losowane w walce od 90% do 110%), bez krytyka i obrony przeciwnika.",
        "aps": f"Ataki na sekundę: bazowa szybkość klasy broni × (1 + premie szybkości), premia maks. +{_pc(c['apsBonus'])}.",
        "crit": f"Szansa na trafienie krytyczne: bazowo {_pc(b['crit'])}, maks. {_pc(c['crit'])}.",
        "critDmg": (f"Mnożnik obrażeń krytycznych: bazowo ×{fmt_num(b['critDmg'], 2)} (czyli {_pc(b['critDmg'])} "
                    f"zwykłych obrażeń - nie dodatkowe +{_pc(b['critDmg'])}), maks. ×{fmt_num(c['critDmg'], 2)}."),
        "hp": (f"Punkty życia: {fmt_num(b['hp'], 0)} + HP z części zbroi (rośnie z jakością i poziomem zbroi tak jak "
               f"obrażenia broni), razy (1 + premie % HP)."),
        "armor": (f"Pancerz z wyposażenia razy (1 + premie % pancerza). Redukcja obrażeń fizycznych zależy od broni "
                  f"przeciwnika: {fmt_num(B.ARMOR_RED_MAX, 2)} × P / (P + {fmt_num(B.ARMOR_RED_K, 0)} × W), gdzie W "
                  f"rośnie z jakością i poziomem jego broni (Q1 poziom 0 = 1). Lepsza broń przebija słabszą zbroję, a przy "
                  f"tej samej jakości redukcja jest taka sama na każdym etapie gry. W panelu - wobec broni tej samej "
                  f"jakości i poziomu co Twoja zbroja. Maks. {_pc(B.ARMOR_RED_MAX)}, razem z odpornością fizyczną maks. "
                  f"{_pc(c['totalRed'])} - ten łączny limit dotyczy tylko obrażeń fizycznych."),
        "block": (f"Szansa bloku, głównie z tarczy (każda tarcza {fmt_num(B.SHIELD_BLOCK * 100, 1)}% przy jakości I, "
                  f"z jakością i poziomem więcej, z samej tarczy maks. {_pc(B.SHIELD_BLOCK_MAX)}; skuteczność bloku tarczą "
                  f"{_pc(B.SHIELD_RED)}), łącznie maks. {_pc(c['block'])}; losowana po uniku. Ta sama wartość w panelu "
                  f"i w pojedynku."),
        "blockRed": f"Jaką część obrażeń zatrzymuje udany blok (bez tarczy bazowo {_pc(B.NO_SHIELD_BLOCK_RED)}), maks. {_pc(c['blockRed'])}.",
        "dodge": f"Szansa uniknięcia ciosu, maks. {_pc(c['dodge'])}.",
        "res": (f"Odporność na dany rodzaj obrażeń, maks. {_pc(c['res'])} dla każdego żywiołu osobno. Obrażenia fizyczne: "
                f"redukcja z pancerza i odporności fizycznej razem maks. {_pc(c['totalRed'])} (ten limit nie obejmuje "
                f"żywiołów)."),
        "lifesteal": f"Część zadanych obrażeń, która wraca jako HP, maks. {_pc(c['lifesteal'])}.",
        "cp": ("Ocena mocy bojowej - orientacyjny wskaźnik do porównań: pierwiastek z iloczynu obrażeń (DPS × "
               "oczekiwany mnożnik krytyka) i przeżywalności (HP wzmocnione pancerzem, odpornością fizyczną, unikiem "
               "i blokiem), plus szacunek cech sytuacyjnych (np. mocny cios, przebicie pancerza) i efektu kompletu 5/5. "
               "O wyniku pojedynku decyduje walka, nie ta liczba."),
    }


STAT_INFO = _build_stat_info()


def panel_rows(final, duel=None):
    """Wiersze panelu statystyk (element 13 makiety). Beta 1.13: bazowy DPS nazwany orientacyjnym, mnożnik krytyka
    jako ×N. Beta 1.16: blok i obrażenia w pojedynku = panel (parametr duel nieużywany - zgodność wywołań)."""
    f = final
    p = lambda v: f"{fmt_num(v * 100, 1)}%"   # noqa: E731
    rows = [("dps", "Bazowy DPS (orientacyjny)", fmt_num(f["dps"], 1)),
            ("hit", "Obrażenia trafienia", f"{fmt_num(f['hit'], 1)} ({fmt_num(f['hitMin'], 1)}–{fmt_num(f['hitMax'], 1)})"),
            ("aps", "Szybkość ataku", f"{f['aps']:.2f}/s"),
            ("crit", "Szansa na krytyk", p(f["crit"])),
            ("critDmg", "Mnożnik obrażeń krytycznych", f"×{fmt_num(f['critDmg'], 2)}"),
            ("hp", "Punkty życia", str(int(round(f["hp"])))),
            ("armor", "Pancerz", f"{fmt_num(f['armor'], 1)} (redukcja fizyczna {p(f['armorRed'])} wobec broni tej "
                                 f"samej jakości)"),
            ("block", "Szansa bloku", p(f["block"])),
            ("blockRed", "Redukcja przy bloku", p(f["blockRed"]))]
    if f.get("power"):
        rows.append(("dps", "Wzmocnienie z katalizatora", f"+{fmt_num(f['power'] * 100, 1)}%"))
    rows += [("dodge", "Unik", p(f["dodge"])),
             ("res", "Odporność fizyczna", p(f["resPhys"])),
             ("res", "Odporność na ogień", p(f["resFire"])),
             ("res", "Odporność na lód", p(f["resIce"])),
             ("res", "Odporność na truciznę", p(f["resPoison"])),
             ("res", "Odporność na błyskawice", p(f["resLight"])),
             ("res", "Odporność na magię", p(f["resMagic"]))]
    if f["lifesteal"] > 0:
        rows.append(("lifesteal", "Kradzież życia", p(f["lifesteal"])))
    rows.append(("cp", "Moc bojowa", str(int(round(f["cp"])))))
    return [dict(key=k, label=l, value=v) for k, l, v in rows]


def upgrade_rows(def_id, q0, l0, q1, l1, enchants=()):
    """Podgląd „przed / po” ulepszenia u kowala (rozdz. 12.4): każda zmieniona statystyka egzemplarza.
    Zaklęcia nie zmieniają się przy ulepszeniu (zależą od jakości z chwili zaklęcia, nie od poziomu)."""
    d = DEFS[def_id]
    a, b = item_stats(def_id, q0, l0, enchants), item_stats(def_id, q1, l1, enchants)
    rows = []

    def add(label, va, vb, fmt):
        if abs(vb - va) > 1e-9 and fmt(va) != fmt(vb):          # bez zmian niewidocznych po zaokrągleniu
            rows.append(dict(label=label, before=fmt(va), after=fmt(vb), up=vb > va))
    fa, fb = a["flat"], b["flat"]
    num = lambda v: fmt_num(v, 1)   # noqa: E731
    pct = lambda v: f"{fmt_num(v * 100, 1)}%"   # noqa: E731
    if "dmg" in fa:
        add("Obrażenia (średnio)", fa["dmg"], fb["dmg"], num)
    for k, lab, f in (("armor", "Pancerz", num), ("hp", "Punkty życia", num), ("block", "Szansa bloku", pct),
                      ("blockRed", "Skuteczność bloku", pct)):
        if k in fa:
            add(lab, fa[k], fb[k], f)
    for i, (k, v) in enumerate(a["traits"][:len(d.get("traits", []))]):
        label = {"resElem": "Odporność na żywioły", "resAll": "Wszystkie odporności",
                 "resMagicAll": "Odporności magiczne i żywiołów"}.get(k, stat_label(k))
        add(label, v, b["traits"][i][1], lambda x, k=k: fmt_stat(k, x))
    add("Wartość u handlarza", sell_value(def_id, q0, l0, len(enchants or ())),
        sell_value(def_id, q1, l1, len(enchants or ())), lambda v: f"{int(v)}")
    return rows


def item_lines(def_id, q, level=0, enchants=()):
    """Linie statystyk egzemplarza do karty przedmiotu (wartości płaskie, cechy natywne, zaklęcia)."""
    d = DEFS[def_id]
    st = item_stats(def_id, q, level, enchants)
    f = st["flat"]
    out = []
    if "dmg" in f:
        out.append(dict(t="base", text=f"Obrażenia {fmt_num(f['dmgMin'], 1)}–{fmt_num(f['dmgMax'], 1)} "
                                         f"(średnio {fmt_num(f['dmg'], 1)})"))
        out.append(dict(t="base", text=f"Szybkość ataku {f['aps']:.2f}/s · {'dwuręczna' if d['hands'] == 2 else 'jednoręczna'}"
                                         f"{' · dystansowa' if d.get('ranged') else ''}"))
    if f.get("armor"):
        out.append(dict(t="base", text=f"Pancerz {fmt_num(f['armor'], 1)}"))
    if f.get("hp"):
        out.append(dict(t="base", text=f"Punkty życia +{fmt_num(f['hp'], 1)}"))
    if f.get("block"):
        out.append(dict(t="base", text=f"Szansa bloku {fmt_num(f['block'] * 100, 1)}% · skuteczność {fmt_num(f['blockRed'] * 100, 1)}%"))
    if f.get("power"):                                                   # Beta 1.16: katalizator
        out.append(dict(t="base", text=f"Wzmocnienie obrażeń postaci +{fmt_num(f['power'] * 100, 1)}%"))
    n_nat = len(d.get("traits", []))
    for i, (k, v) in enumerate(st["traits"]):
        label = {"resElem": "Odporność na żywioły", "resAll": "Wszystkie odporności",
                 "resMagicAll": "Odporności magiczne i żywiołów"}.get(k, stat_label(k))
        out.append(dict(t="native" if i < n_nat else "enchant", neg=v < 0, text=f"{label} {fmt_stat(k, v)}"))
    return out
