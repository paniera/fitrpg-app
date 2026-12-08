# -*- coding: utf-8 -*-
"""
FitRPG MOBILE - most między interfejsem w przeglądarce (telefon z Androidem, komputer) a rdzeniem gry.

Rdzeń (fitrpg_core.py) i synchronizacja (fitrpg_sync.py) są TE SAME co w programie na komputer - działają w przeglądarce
przez Pyodide (Python w WebAssembly), więc XP, rekordy, zadania, odznaki i cofanie liczą się identycznie. Ten moduł
tylko zamienia wywołania z JavaScriptu na operacje rdzenia i zwraca wyniki jako JSON. Zapis danych: JavaScript
(pamięć przeglądarki + kopie), przez funkcję przekazaną do boot().

v2.1: profile - w Pythonie są zawsze dane AKTYWNEGO profilu (switch() podmienia je przy przełączeniu; spis profili
i zapis prowadzi app.js w IndexedDB). Przekazanie profilu między telefonami: fitrpg_przekaz.py (px_*), kody QR:
fitrpg_qrkod.py. Dane (także znane stany profilu) przechodzą do JavaScriptu tylko jako gotowy tekst JSON.
"""
import copy
import json
import time
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta

import fitrpg_core as C
import fitrpg_przekaz as PX
import fitrpg_qrkod as QK
import fitrpg_rpg_balans as RB
import fitrpg_rpg_blacksmith as RK
import fitrpg_rpg_builds as RBD
import fitrpg_rpg_chests as RC
import fitrpg_rpg_craft as RCR
import fitrpg_rpg_dev as RD
import fitrpg_rpg_dungeons as RDN
import fitrpg_rpg_duel as RV
import fitrpg_rpg_economy as RE
import fitrpg_rpg_enchanting as RN
import fitrpg_rpg_grafika as RG
import fitrpg_rpg_items as RI
import fitrpg_rpg_pets as RP
import fitrpg_rpg_skills as RT
import fitrpg_rpg_storage as RS
import fitrpg_rpg_style as RST
import fitrpg_rzetelnosc as REL
import fitrpg_sync as SY

GREEN, GOLD, CYAN, MUTED, TEXT, RED = "#4fd88a", "#f6bd47", "#5ccfee", "#8e95ad", "#eceef5", "#f26d6d"
_persist = None
S = {"store": None, "engine": None, "px": None}          # px: odebrana paczka profilu (v2.1)


class WebStore(C.MemStore):
    """Dane w pamięci; save() przekazuje JSON do JavaScriptu (zapis w przeglądarce)."""

    def save(self):
        if _persist is not None:
            _persist(json.dumps(self.data, ensure_ascii=False))


def _d():
    return S["store"].data


def _en():
    return S["engine"]


def _j(o):
    return json.dumps(o, ensure_ascii=False)


def _load(raw):
    base = copy.deepcopy(C.DEFAULT_DATA)
    if isinstance(raw, dict):
        prof = raw.get("profile", {})
        for k, v in raw.items():
            base[k] = v
        base["profile"] = {**C.DEFAULT_DATA["profile"], **prof}
    return base


def _install(data, rpg=True):
    """Ustawia dane jako bieżące (z migracją starszych wersji) i zapisuje.
    v3.0: rpg=True - aktywacja warstwy RPG i uzgodnienie nagród. rpg=False tylko dla ścieżek wymiany z programem na
    komputer (dane mają zostać identyczne z komputerem; w becie ta wymiana jest wyłączona)."""
    if S["store"] is None:
        S["store"] = WebStore(data)
        S["engine"] = C.Engine(S["store"])
    else:
        d = S["store"].data
        d.clear()
        d.update(data)
        S["engine"]._reset_caches()
    d, en, note = S["store"].data, S["engine"], None
    C.migrate_data(d)
    if d.get("version", 1) < C.DATA_VERSION:
        ver = d.get("version", 1)
        note = C.convert_history(S["store"], en, ver) if ver < 5 else C.migrate_v6(S["store"], en)
    C.purge_undo_traces(d)
    C.ensure_quests(d, date.today(), en)
    if rpg:
        RE.sync_rewards(d)        # v3.0: aktywacja RPG profilu (bez nagród wstecz) i uzgodnienie nagród z historią
    S["store"].save()
    return note


def boot(data_json, persist):
    global _persist
    _persist = persist
    raw = None
    if data_json:
        try:
            raw = json.loads(data_json)
        except ValueError:
            raw = None
    _install(_load(raw))
    return _j({"ok": True, "configured": bool(_d()["profile"].get("configured")), "version": C.APP_VERSION,
               "exercises": len(C.EXERCISES)})


# --------------------------------------------------------------------------------------
#  NAGŁÓWEK
# --------------------------------------------------------------------------------------
def _quest_counts():
    d, today, dn, tot = _d(), date.today(), 0, 0
    for kind in ("daily", "weekly"):
        qs = (d.get("quests") or {}).get(kind)
        if not isinstance(qs, dict):
            continue
        a, b = C.quest_bounds(kind, qs.get("start", today.isoformat()))
        for q in qs.get("items", []):
            tot += 1
            dn += bool(q.get("claimed")) or C.quest_progress(q, d, a, b) >= q["target"]
    return dn, tot


def header():
    d = _d()
    lvl, into, need = C.level_info(d["total_xp"])
    title, color = C.title_for(lvl)
    today = date.today().isoformat()
    tx = sum(h["xp"] + h.get("bonus", 0) for h in d["history"] if h["date"] == today)
    rg = C.regularity_state(d["history"], date.today())
    dn, tot = _quest_counts()
    first = min((h["date"] for h in d["history"]), default="")      # pierwszy wpis (przypomnienie o kopii)
    last = max((h["date"] for h in d["history"]), default="")       # v2.1: lista profili w Ustawieniach
    rel = _rel()                                          # v3.0 Beta 1.12: ocena rzetelności (ukryta, z historii)
    return _j(dict(name=d["profile"].get("name", "Bohater"), lvl=lvl, into=int(into), need=int(need), title=title, first=first,
                   last=last, entries=len(d["history"]),
                   color=color, total=int(d["total_xp"]), today=int(tx), reg=f"×{rg['mult']:.2f}", streak=rg["n"],
                   rest=f"{rg['rest']}/{C.REG_REST}", quests=f"{dn}/{tot}", version=C.APP_VERSION_NAME,
                   configured=bool(d["profile"].get("configured")),
                   unrel=rel["unreliable"], unrel_n=rel["n_entries"], unrel_days=rel["n_days"]))


def _rel():
    """v3.0 Beta 1.12: ocena rzetelności wpisów (fitrpg_rzetelnosc.py) - liczona z historii, pamiętana do jej zmiany."""
    return REL.analyze(_d())


def tick():
    """Odznaki i zadania jak po treningu (wywoływane cyklicznie). Zwraca linie nagród (jeśli coś odblokowano)."""
    lines, xp = _progress()
    return _j(dict(lines=lines, xp=xp))


def _progress():
    d, en = _d(), _en()
    lines = []
    for b, t in C.eval_badges(d, date.today().isoformat()):
        lines.append([f"★ Nowa odznaka: {b['name']} - {C.TIERS[t][0]}", C.TIERS[t][1] if t != 5 else "#ff4d55"])
    ql, qxp = C.award_quests(en, d, date.today())
    lines += [[t, c] for t, c in ql]
    r = RS.ensure(d)
    before = RP.levels_snapshot(RS.state(r))   # v3.0 Beta 1.4: poziomy petów przed nagrodami (awans w oknie nagrody)
    disc0 = set(RS.state(r)["discovered"])     # v3.0 Beta 1.8: odkrycia przed nagrodą (ekran nagród: „nowe w Kolekcji”)
    new = RE.sync_rewards(d)      # v3.0: nagrody RPG za nowe wpisy (XP i dotychczasowe nagrody bez zmian)
    rl = _rpg_lines(new)
    lines += rl
    lines += RP.reward_lines(r, new, before)
    _LAST.update(new=new, disc0=disc0, rl=rl)
    if lines or new:
        S["store"].save()
    return lines, qxp


_LAST = {"new": [], "disc0": set(), "rl": []}            # Beta 1.8: nagrody ostatniej operacji (tylko w pamięci)


def _loot_view(new, disc0):
    """Beta 1.8 (rozdz. 9): łup z JUŻ ZAPISANYCH nagród - wyposażenie (z oznaczeniem nowości w Kolekcji, listy
    poszukiwanych i planowanych buildów), surowce wg rodzaju i jakości (z najbliższą jakością do wytworzenia u kowala),
    rzeczy specjalne, jajka z postępem. Nic nie losuje i nic nie wypłaca."""
    r = _rpg()
    st = RS.state(r)
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    m = RE.merge_events(new)
    disc_defs = {d for d, _ in disc0}
    items, eggs = [], []
    for x in m["items"]:
        it = st["items"].get(x["iid"])
        if not it:
            continue
        e = _inv_entry_item(it, slot_of)
        if it.get("egg"):
            eggs.append(e)
            continue
        e.update(new_def=it["def"] not in disc_defs, new_q=(it["def"], int(it["q"])) not in disc0, wish=bool(x.get("wish")),
                 builds=RBD.plan_matches(r, it["def"]), rows=_ench_rows(it.get("ench")), can_equip=bool(RI.slots_for(RI.DEFS[it["def"]])))
        items.append(e)
    mats, special = [], []
    for x in m["mats"]:
        d = RI.DEFS[x["def"]]
        row = dict(def_id=x["def"], name=d["name"], n=x["n"], gear=bool(x.get("gear")), new=(x["def"], int(x["q"])) not in disc0,
                   **_qinfo(x["q"]))
        if d["category"] == "material" and x["def"] != "mat_URANIT":
            row["smith"] = RI.canon(x["def"])            # „Pokaż w Kowalu”: jakość docelowa o jeden wyżej
            row["smith_q"] = int(x["q"]) + 1 if int(x["q"]) < max(RB.QUALITIES) else 0
            mats.append(row)
        else:
            special.append(row)
    mats.sort(key=lambda e: (not e["gear"], -e["q"], e["name"]))
    hatch = []
    for ev in new:
        for h in ev.get("hatch") or []:
            egg = st["items"].get(h["egg"])
            if egg and egg.get("egg") and not egg.get("hatched"):
                hatch.append(dict(name=RI.DEFS[egg["def"]]["name"], q=int(egg["q"]), n=h["n"], progress=round(egg.get("eggProgress", 0), 1),
                                  target=egg["egg"]["target"], ready=RP.egg_ready(egg), key=egg["iid"]))
    schs = [dict(def_id=x, name=RI.DEFS[x]["name"], text=RE.schematic_text(x)) for x in m.get("schs", []) if x in RI.DEFS]
    return dict(coins=m["coins"], crystals=m["crystals"], items=items, eggs=eggs, mats=mats, special=special, hatch=hatch,
                schs=schs)


def _rpg_lines(new):
    """Linie nagród RPG do okna nagrody: wszystkie nowe nagrody razem (monety i surowce zsumowane)."""
    if not new:
        return []
    lines = RE.reward_lines(RE.merge_events(new))
    if lines and lines[0][0].startswith("+"):
        lines[0][0] = "RPG: " + lines[0][0]
    return lines


# --------------------------------------------------------------------------------------
#  ĆWICZENIA
# --------------------------------------------------------------------------------------
def filters():
    return _j(dict(partia=C.PARTIE, sprzet=C.F_SPRZET, gatunek=C.F_GATUNKI, miejsce=C.MIEJSCA, obc=C.OBCIAZENIE,
                   poziom=list(C.POZIOMY.values()), sorts=C.EX_SORTS, tiers=[list(t) for t in C.TIERS],
                   max_profiles=C.MAX_PROFILES, notes_max=C.NOTES_MAX))           # v2.2: limit profili, notatnik


# --------------------------------------------------------------------------------------
#  NOTATNIK PROFILU (v2.2) - w danych profilu: przechodzi z profilem (komputer, drugi telefon, kopie)
# --------------------------------------------------------------------------------------
def notes():
    n = _d().get("notes") or {}
    return _j(dict(text=str(n.get("text") or ""), updated=str(n.get("updated") or "")))


def save_notes(text):
    """Autozapis notatnika (wywoływany po chwili od ostatniej zmiany). Nie wpływa na XP ani nic innego w grze."""
    d = _d()
    if not C.set_notes(d, text):                     # v2.3: wspólna funkcja z programem na komputer
        return _j(dict(ok=True, changed=False, updated=(d.get("notes") or {}).get("updated", "")))
    S["store"].save()
    return _j(dict(ok=True, changed=True, updated=d["notes"]["updated"]))


def exercises(query_json):
    q = json.loads(query_json or "{}")
    d = _d()
    words = C.norm(q.get("text", "")).split()
    sel = {k: q.get(k) for k in ("partia", "sprzet", "gatunek", "miejsce", "poziom", "obc") if q.get(k)}
    use, last = Counter(), {}
    for h in d["history"]:
        if h.get("ex") in C.EX_BY_ID:
            use[h["ex"]] += 1
            last[h["ex"]] = max(last.get(h["ex"], ""), h["date"] + h.get("ts", ""))
    favs = set(d.get("favorites", []))
    found = []
    for pos, ex in enumerate(C.EXERCISES):
        if words and not all(w in ex.search for w in words):
            continue
        if any(v not in ex.ftags[k] for k, v in sel.items()):            # tagi wyszukiwania (v2.0)
            continue
        if q.get("fav") and ex.id not in favs:
            continue
        if q.get("done") and not use[ex.id]:
            continue
        found.append((0 if (not words or all(w in ex.name_n for w in words)) else 1, pos, ex))
    mode = q.get("sort") or C.EX_SORTS[0]
    if mode == C.EX_SORTS[1]:
        found.sort(key=lambda r: r[2].name_n)
    elif mode == C.EX_SORTS[2]:
        found.sort(key=lambda r: -use[r[2].id])
    elif mode == C.EX_SORTS[3]:
        found.sort(key=lambda r: last.get(r[2].id, ""), reverse=True)
    found.sort(key=lambda r: r[0])
    return _j([dict(id=ex.id, name=ex.name, part=ex.primary, fav=ex.id in favs, used=use[ex.id]) for _, _, ex in found])


def set_text(ex, s):
    f, ft, fd = C.fmt, C.fmt_time, C.fmt_dist
    if ex.mode == "E":
        txt = f"{ft(s['t'])} · {fd(s['d'])}"
        if s["d"] > 0 and s["t"] > 0:
            txt += f" · {ft(s['t'] / (s['d'] / 1000.0))}/km" if ex.dunit == "km" else f" · {ft(s['t'] / s['d'] * 100)}/100 m"
        return txt
    if ex.mode == "R":
        return f"{s['reps']} powt." + (f" × {f(s['kg'])} kg" if s["kg"] else " (własna masa)")
    if ex.mode == "H":
        return ft(s["t"]) + (f"  (+{f(s['kg'])} kg)" if s["kg"] else "")
    if ex.mode == "D":
        x = f"{f(s['d'])} m" + (f" × {f(s['kg'])} kg" if s["kg"] else "")
        return x + (f"  w {ft(s['t'])}" if s["t"] else "")
    return ft(s["t"]) + (f",  {f(s['d'])} m" if s["d"] else "")


def _fields(ex):
    vis = {"R": ["reps", "kg", "n"], "H": ["t", "kg", "n"], "D": ["d"] + (["kg"] if ex.wref > 0 else []) + ["t", "n"],
           "C": ["t", "d", "n"], "E": ["t", "d", "n"]}[ex.mode]
    lab = {"n": "Liczba serii", "reps": "Powtórzenia", "kg": ex.wlabel,
           "t": {"H": "Czas (s lub m:ss)", "D": "Czas (opcj., s lub m:ss)", "C": "Czas (min lub m:ss)",
                 "E": "Czas (min lub m:ss)"}.get(ex.mode, "Czas"),
           "d": "Dystans (m)" if ex.mode == "D" else f"Dystans ({ex.dunit})" if ex.mode == "E" else "Dystans (m, opcj.)"}
    return [dict(key=k, label=lab[k]) for k in vis]


def _ex_quests(ex):
    d, out = _d(), []
    for kind in ("daily", "weekly"):
        qs = (d.get("quests") or {}).get(kind)
        if not isinstance(qs, dict) or not qs.get("start"):
            continue
        a, b = C.quest_bounds(kind, qs["start"])
        for q in qs.get("items", []):
            if q.get("kind") == "ex_sets" and q.get("ex") == ex.id and not q.get("claimed"):
                out.append(dict(text=C.rename_text(q["text"]), prog=int(C.quest_progress(q, d, a, b)), target=q["target"],
                                kind="dzienne" if kind == "daily" else "tygodniowe"))
    return out


def exercise(ex_id):
    d = _d()
    ex = C.EX_BY_ID[int(ex_id)]
    last = next((h for h in reversed(d["history"]) if h.get("ex") == ex.id and h.get("sets")), None)
    pre = {"n": "1"}
    if last:
        s = last["sets"][-1]
        if ex.mode == "R":
            pre["reps"] = str(s.get("reps", ""))
        if s.get("kg"):
            pre["kg"] = C.fmt(s["kg"])
    recs = [dict(label=C.rec_label(k), value=C.rec_value(k, r["value"]), date=r.get("date", ""))
            for k, r in d["records"].get(str(ex.id), {}).items()]
    bb = C.best_badge_for_ex(d, ex.id)
    if bb:                                  # medal jak na komputerze: najlepsza odznaka albo odznaka do zdobycia
        medal = dict(icon=bb[0]["icon"], tier=bb[1], earned=True, color=_tier_color(bb[1]),
                     text=f"Najlepsza odznaka: {bb[0]['name']} - {C.TIERS[bb[1]][0]}")
    else:
        rel = [b for b in C.BADGES if ex.id in b["exs"]]
        medal = dict(icon=rel[0]["icon"], tier=rel[0]["levels"][0][0], earned=False, color=MUTED,
                     text=f"Odznaka do zdobycia: {rel[0]['name']} (od {C.fmt_unit(rel[0]['levels'][0][1], rel[0]['unit'])})"
                     ) if rel else None
    t = ex.ftags
    return _j(dict(id=ex.id, name=ex.name, desc=ex.desc, hint=ex.hint, mode=ex.mode, fields=_fields(ex), prefill=pre,
                   tags=f"{', '.join(t['partia'])} · {', '.join(t['sprzet'])} · {', '.join(t['gatunek'][:3])} · "
                        f"{t['poziom'][0]} · {', '.join(t['miejsce'])}",
                   recs=recs, badge=(f"{bb[0]['name']} - {C.TIERS[bb[1]][0]}" if bb else ""), medal=medal,
                   quests=_ex_quests(ex), fav=ex.id in d.get("favorites", [])))


def toggle_fav(ex_id):
    fav = _d().setdefault("favorites", [])
    ex_id = int(ex_id)
    fav.remove(ex_id) if ex_id in fav else fav.append(ex_id)
    S["store"].save()
    return _j(dict(fav=ex_id in fav))


def read_set(ex_id, vals_json):
    """Seria z pól formularza (te same zasady co na komputerze). {"ok", "set", "n", "text"} albo {"ok": False, "error"}."""
    ex = C.EX_BY_ID[int(ex_id)]
    v = json.loads(vals_json or "{}")
    g = lambda k: str(v.get(k, "") or "")
    st = dict(reps=0, kg=0.0, t=0.0, d=0.0)
    try:
        if ex.mode == "R":
            st["reps"] = int(C.parse_num(g("reps")))
            st["kg"] = C.parse_num(g("kg")) if g("kg").strip() else 0.0
            if not 1 <= st["reps"] <= 500:
                raise C.InputError("Powtórzenia: podaj liczbę od 1 do 500.")
            if st["kg"] < 0 or st["kg"] > 1000 or (ex.f == 0 and st["kg"] <= 0):
                raise C.InputError("Podaj ciężar większy od 0 kg (maks. 1000).")
        elif ex.mode == "H":
            st["t"] = C.parse_time(g("t"), "s")
            st["kg"] = C.parse_num(g("kg")) if g("kg").strip() else 0.0
            if not 1 <= st["t"] <= 36000 or not 0 <= st["kg"] <= 500:
                raise C.InputError("Podaj czas utrzymania (1 s - 10 h) i ciężar 0-500 kg.")
        elif ex.mode == "D":
            st["d"] = C.parse_num(g("d"))
            st["t"] = C.parse_time(g("t"), "s") if g("t").strip() else 0.0
            st["kg"] = (C.parse_num(g("kg")) if g("kg").strip() else 0.0) if ex.wref > 0 else 0.0
            if not 1 <= st["d"] <= 100000:
                raise C.InputError("Podaj dystans w metrach (1 - 100000).")
            if ex.wref > 0 and st["kg"] <= 0:
                raise C.InputError("To ćwiczenie wymaga podania ciężaru (kg).")
        elif ex.mode == "E":
            st["t"] = C.parse_time(g("t"), "min")
            dd = C.parse_num(g("d"))
            st["d"] = dd * 1000.0 if ex.dunit == "km" else dd
            if not 30 <= st["t"] <= 86400 or st["d"] <= 0:
                raise C.InputError("Podaj czas (min. 30 s) i dystans większy od 0.")
        else:
            st["t"] = C.parse_time(g("t"), "min")
            st["d"] = C.parse_num(g("d")) if g("d").strip() else 0.0
            if not 10 <= st["t"] <= 36000 or st["d"] < 0:
                raise C.InputError("Podaj czas trwania (min. 10 s).")
        n = int(C.parse_num(g("n") or "1"))
        if not 1 <= n <= 50:
            raise C.InputError("Liczba serii: 1-50.")
    except ValueError as e:
        return _j(dict(ok=False, error=str(e) if isinstance(e, C.InputError) else
                       "Wpisz poprawne liczby (np. 12 lub 62,5; czas jako sekundy albo m:ss)."))
    return _j(dict(ok=True, set=st, n=n, text=set_text(ex, st)))


def _day(day):
    try:
        dd = date.fromisoformat(str(day))
        return dd if dd <= date.today() else date.today()
    except ValueError:
        return date.today()


def preview(ex_id, sets_json, day=""):
    ex = C.EX_BY_ID[int(ex_id)]
    sets = C.norm_sets(json.loads(sets_json or "[]"))
    if not sets:
        return _j(dict(sets=[], lines=[], total=0))
    res = _en().evaluate(ex, sets, _day(day))
    pre = res["base"] / res["m_reg"]
    lines = [f"Serie: {pre:.0f} XP × {res['m_reg']:.2f} (regularność) = {res['base']:.0f} XP" if res["m_reg"] > 1
             else f"Serie: {res['base']:.0f} XP"]
    for it in res["records"]:
        if it["ok"]:
            lines.append(f"★ Rekord! {C.rec_label(it['key'])}: {C.rec_value(it['key'], it['new'])} "
                         f"(było {C.rec_value(it['key'], it['old'])})  +{it['bonus']} XP")
    lines += C.progress_lines(res)
    if any(r["m_ex"] < 1 for r in res["sets"]):
        lines.append("Kolejne serie tego ćwiczenia tego dnia dają mniej XP.")
    return _j(dict(sets=[dict(text=set_text(ex, s), xp=round(r["xp"])) for s, r in zip(sets, res["sets"])],
                   lines=lines, total=round(res["total"])))


def save(ex_id, sets_json, day=""):
    """Zapis ćwiczenia (jak "Zakończ ćwiczenie - zgarnij XP" na komputerze) + odznaki i zadania."""
    d, en = _d(), _en()
    ex = C.EX_BY_ID[int(ex_id)]
    sets = C.norm_sets(json.loads(sets_json or "[]"))
    if not sets:
        return _j(dict(ok=False, error="Dodaj co najmniej jedną serię."))
    if not d["profile"].get("configured"):
        return _j(dict(ok=False, error="Najpierw uzupełnij profil (zakładka Postać)."))
    dd = _day(day)
    res = en.evaluate(ex, sets, dd)
    lvl0 = C.level_info(d["total_xp"])[0]
    if not en.commit(ex, sets, dd, res):
        return _j(dict(ok=False, error="Ten wpis jest już zapisany."))
    pre = res["base"] / res["m_reg"]
    lines = [[f"Serie ({len(sets)}): {pre:.0f} XP × {res['m_reg']:.2f} (regularność) = {res['base']:.0f} XP"
              if res["m_reg"] > 1 else f"Serie ({len(sets)}): {res['base']:.0f} XP", TEXT]]
    for it in res["records"]:
        if it["ok"]:
            lines.append([f"★ NOWY REKORD - {C.rec_label(it['key'])}: {C.rec_value(it['key'], it['new'])} "
                          f"(poprzednio {C.rec_value(it['key'], it['old'])})  +{it['bonus']} XP", GOLD])
    for txt in C.progress_lines(res):
        lines.append([txt, GOLD if txt.startswith("▲") else MUTED])
    pl, pxp = _progress()
    lines += pl
    lvl1 = C.level_info(d["total_xp"])[0]
    up = None
    if lvl1 > lvl0:
        title, color = C.title_for(lvl1)
        up = dict(text=f"AWANS NA POZIOM {lvl1}!", title=title, color=color)
    return _j(dict(ok=True, xp=round(res["total"] + pxp), lines=lines, level_up=up))


# --------------------------------------------------------------------------------------
#  ZADANIA
# --------------------------------------------------------------------------------------
def _req_prefill(ex, q, left):
    req, p = q.get("req") or {}, {"n": str(min(max(1, left), 50))}
    if ex.mode == "R":
        if req.get("reps"):
            p["reps"] = str(int(req["reps"]))
        if req.get("kg"):
            p["kg"] = C.fmt(req["kg"])
    elif ex.mode == "H" and req.get("t"):
        p["t"] = str(int(req["t"]))
    elif ex.mode == "D" and req.get("d"):
        p["d"] = C.fmt(req["d"])
        if req.get("kg"):
            p["kg"] = C.fmt(req["kg"])
    elif ex.mode == "E" and req.get("d"):
        p["d"] = C.fmt(req["d"] / 1000.0) if ex.dunit == "km" else C.fmt(req["d"])
    elif ex.mode == "C" and req.get("t"):
        p["t"] = C.fmt(req["t"] / 60.0)
    return p


def quests():
    d, en, today = _d(), _en(), date.today()
    if C.ensure_quests(d, today, en):
        S["store"].save()
    now, out = datetime.now(), []
    cardio = Counter(h["ex"] for h in d["history"] if h.get("ex") in C.EX_BY_ID and C.EX_BY_ID[h["ex"]].mode in ("C", "D", "E"))
    for kind, title in (("daily", "Zadania dzienne"), ("weekly", "Zadania tygodniowe")):
        a, b = C.quest_period(kind, today)
        left = datetime.combine(date.fromisoformat(b) + timedelta(days=1), datetime.min.time()) - now
        h, m = divmod(int(left.total_seconds()) // 60, 60)
        reset = f"reset za {left.days} d {h % 24} h" if left.days else f"reset za {h} h {m} min"
        items = []
        for q in d["quests"][kind]["items"]:
            prog = C.quest_progress(q, d, a, b)
            ex = C.EX_BY_ID.get(q.get("ex")) if q.get("kind") == "ex_sets" else \
                (C.EX_BY_ID[cardio.most_common(1)[0][0]] if cardio else C.EX_BY_ID[341]) if q.get("kind") == "minutes" else None
            pre = _req_prefill(ex, q, int(q["target"] - prog)) if (ex and q.get("kind") == "ex_sets") else {}
            items.append(dict(text=C.rename_text(q["text"]), prog=int(prog), target=q["target"], xp=q["xp"],
                              diff=q.get("diff", 1), claimed=bool(q.get("claimed")),
                              done=bool(q.get("claimed")) or prog >= q["target"], ex=ex.id if ex else None, prefill=pre))
        out.append(dict(kind=kind, title=title, reset=reset, items=items))
    return _j(out)


# --------------------------------------------------------------------------------------
#  HISTORIA I COFANIE
# --------------------------------------------------------------------------------------
def _set_groups(ex, sets):
    """Serie wpisu po kolei, identyczne serie obok siebie połączone: ["3 × 8 powt. × 60 kg", "10 powt. × 50 kg"]."""
    out = []
    for s in C.norm_sets(sets):
        t = set_text(ex, s)
        if out and out[-1][1] == t:
            out[-1][0] += 1
        else:
            out.append([1, t])
    return [(f"{n} × {t}" if n > 1 else t) for n, t in out]


def _hist_item(i, h):
    """Wpis historii do listy (Historia, dzień w kalendarzu). v2.1.1: każda inna seria w osobnej linii."""
    ex = C.EX_BY_ID.get(h.get("ex"))
    lines = _set_groups(ex, h["sets"]) if ex else []
    t = h.get("ts", "")
    rel = _rel()
    sus = rel["entries"].get(i)                          # wpis wymagający weryfikacji (czerwony); 1.13: status wpisu
    return dict(i=i, date=h["date"], time=t[11:16] if t[:10] == h["date"] else "", name=C.entry_name(h),
                lines=lines, nsets=len(h["sets"]), sets="; ".join(lines), xp=round(h.get("xp", 0)),
                bonus=int(h.get("bonus", 0)), recs=h.get("records", []),
                dungeon=bool(h.get("dungeon")), quest=C.Engine.is_quest_bonus(h), sus=REL.texts(sus) if sus else [],
                st=rel.get("status", {}).get(i, "ok"))


def entry(i):
    """Szczegóły wpisu (dotknięcie w Historii / kalendarzu): każda seria osobno, podsumowanie, skąd XP."""
    i, hist = int(i), _d()["history"]
    if not 0 <= i < len(hist):
        return _j(dict(ok=False, error="Brak takiego wpisu."))
    h = hist[i]
    ex = C.EX_BY_ID.get(h.get("ex"))
    sets = C.norm_sets(h["sets"]) if ex else []
    rows = [set_text(ex, s) for s in sets]
    summ = []
    if ex and sets:
        f = C.fmt
        if ex.mode == "R":
            reps = sum(s["reps"] for s in sets)
            vol = sum(s["reps"] * s["kg"] for s in sets)
            summ.append(f"Serii: {len(sets)} · powtórzeń razem: {reps}")
            if vol:
                summ.append(f"Objętość: {f(vol)} kg (powtórzenia × ciężar) · największy ciężar: {f(max(s['kg'] for s in sets))} kg")
        elif ex.mode == "H":
            summ.append(f"Serii: {len(sets)} · czas razem: {C.fmt_time(sum(s['t'] for s in sets))}")
        else:
            d_, t_ = sum(s["d"] for s in sets), sum(s["t"] for s in sets)
            summ.append(f"Serii: {len(sets)}" + (f" · dystans razem: {C.fmt_dist(d_)}" if d_ else "") +
                        (f" · czas razem: {C.fmt_time(t_)}" if t_ else ""))
    src = h.get("xp_src") or {}
    xp_rows = [[lab, int(round(src.get(k, 0) or 0))] for k, lab in (("set", "za serie"), ("pr", "rekordy"),
                                                                       ("progress", "progres"), ("discovery", "nowe ćwiczenie"))
               if src.get(k)]
    if not ex:
        xp_rows = [["nagroda", int(h.get("bonus", 0))]]
    elif not xp_rows:
        xp_rows = [["za serie", round(h.get("xp", 0))]] + ([["premie", int(h.get("bonus", 0))]] if h.get("bonus") else [])
    t = h.get("ts", "")
    # v3.0: nagrody RPG tego wpisu (rozwijane „Nagrody RPG”) i czy cofnięcie jest możliwe
    rpg, lock = [], None
    if isinstance(_d().get("rpg"), dict) and h.get("eid"):
        st = RS.state(_d()["rpg"])
        e = st["rewards"].get(h["eid"])
        if e:
            rpg = RE.reward_lines(e) or [["bez nagrody RPG (mniej niż 12 XP z serii)", MUTED]]
        if not C.Engine.is_quest_bonus(h):
            ok, why = RE.undo_check(_d(), i)
            lock = None if ok else why
    rel = _rel()                                         # Beta 1.12: powody oznaczenia (bez progów - system jest ukryty)
    return _j(dict(ok=True, i=i, name=C.entry_name(h), date=h["date"], time=t[11:16] if t[:10] == h["date"] else "",
                   sets=rows, summary=summ, xp=round(h.get("xp", 0)) + int(h.get("bonus", 0)), xp_rows=xp_rows,
                   recs=h.get("records", []), dungeon=bool(h.get("dungeon")), quest=C.Engine.is_quest_bonus(h),
                   rpg=rpg, lock=lock, sus=REL.texts(rel["entries"].get(i, [])), soft=REL.texts(rel["soft"].get(i, [])),
                   st=rel.get("status", {}).get(i, "ok"), unv=REL.texts(rel.get("unverified", {}).get(i, []))))


def history(limit=400):
    hist = _d()["history"]
    out = [_hist_item(i, hist[i]) for i in range(len(hist) - 1, max(-1, len(hist) - 1 - int(limit)), -1)]
    return _j(dict(items=out, total=len(hist)))


# --------------------------------------------------------------------------------------
#  KALENDARZ (podzakładka Historii - jak na komputerze)
# --------------------------------------------------------------------------------------
def calendar(month_iso=""):
    """Miesiąc w siatce 6 x 7 (od poniedziałku): rodzaj dnia, poziom jasności dnia treningowego (kwartyle XP z
    ćwiczeń), XP, ikony; liczba dni treningowych w każdym tygodniu i podsumowanie miesiąca."""
    d, today = _d(), date.today()
    try:
        m = date.fromisoformat(str(month_iso)[:10]).replace(day=1)
    except ValueError:
        m = today.replace(day=1)
    first = m - timedelta(days=m.weekday())
    info = C.calendar_days(d, first, first + timedelta(days=41), today)
    txp = sorted(v for v in C.day_exercise_xp(d["history"]).values() if v >= C.REG_MIN_XP)
    qs = [C.quantile(txp, q) for q in (.25, .5, .75)] if txp else []
    red = _rel()["days"]                                  # dni z wpisami wymagającymi weryfikacji - czerwone
    days = [dict(d=dd.isoformat(), day=dd.day, inm=dd.month == m.month, kind=i["kind"], today=dd == today,
                 lvl=sum(1 for q in qs if i["xp_ex"] > q) if i["kind"] == "train" else 0, xp=round(i["xp"]),
                 rec=bool(i["records"]), dg=bool(i["dungeon"]), sus=dd.isoformat() in red) for dd, i in info.items()]
    mon = [i for dd, i in info.items() if dd.month == m.month and dd.year == m.year]
    cnt = Counter(i["kind"] for i in mon)
    weeks = [sum(1 for k in range(7) if info[first + timedelta(days=r * 7 + k)]["kind"] == "train") for r in range(6)]
    nxt = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    prv = (m - timedelta(days=1)).replace(day=1)
    return _j(dict(title=f"{C.MONTHS_NOM[m.month - 1]} {m.year}", month=m.isoformat(), prev=prv.isoformat(),
                   next=nxt.isoformat(), days=days, weeks=weeks,
                   summary=f"Dni treningowe {cnt['train']} · lekka aktywność {cnt['light']} · regeneracja {cnt['rest']} · "
                           f"przerwa {cnt['off']} · XP {sum(i['xp'] for i in mon):.0f} · serii {sum(i['sets'] for i in mon)}"))


def calendar_day(day_iso):
    """Szczegóły dnia: rodzaj, opis, wpisy (z indeksami do cofania) i rekordy."""
    d = _d()
    dd = date.fromisoformat(str(day_iso)[:10])
    info = C.calendar_days(d, dd, dd)[dd]
    es = info["entries"]
    if es:
        txt = (f"XP: +{info['xp']:.0f}  (ćwiczenia {info['xp_ex']:.0f}, bonusy {info['xp'] - info['xp_ex']:.0f})"
               f" · serii: {info['sets']} · ćwiczeń: {info['exercises']}")
        if info["kind"] == "light":
            txt += f"\nDzień treningowy liczy się od {C.REG_MIN_XP} XP z samych ćwiczeń."
    else:
        txt = {"rest": "Dzień bez treningu, który nie przerwał serii (do 3 dni regeneracji w każdych 7 dniach).",
               "off": "Brak treningu.", "future": "Ten dzień jeszcze nie nadszedł."}.get(info["kind"], "")
    pos = {id(x): k for k, x in enumerate(d["history"])}
    items = [_hist_item(pos[id(h)], h) for h in es if id(h) in pos]
    recs = [f"{r} - {C.entry_name(h)}" for h in es for r in h.get("records", [])]
    sus = _rel()["days"].get(dd.isoformat(), [])
    return _j(dict(title=f"{C.WEEKDAYS[dd.weekday()]}, {dd.day} {C.MONTHS_GEN[dd.month - 1]} {dd.year}",
                   kind=info["kind"], kind_text=C.DAY_KINDS[info["kind"]], text=txt, items=items, recs=recs,
                   sus=REL.texts(sus)))


# --------------------------------------------------------------------------------------
#  MAPA CIAŁA (zmęczenie i regeneracja mięśni - ten sam model co na komputerze)
# --------------------------------------------------------------------------------------
def body_shapes():
    """Sylwetka (przód / tył) wg płci profilu - ten sam model co na komputerze (v2.3.1: 30 mięśni, wersja męska i
    żeńska); JavaScript rysuje ją w SVG. Mięśnie: [id, nazwa, partia]; partie: [nazwa, etykieta]."""
    sex = "K" if _d()["profile"].get("sex") == "K" else "M"
    M = C.body_model(sex)
    side = lambda L: [[k, r, list(p) if k == "oval" else [list(x) for x in p], n] for k, r, p, n in L]   # noqa: E731
    return _j(dict(sex=sex, front=side(M["front"]), back=side(M["back"]),
                   muscles=[[m[0], m[1], m[2], C.MUSCLE_SHORT.get(m[0], m[1])] for m in C.MUSCLES],
                   groups=[[g, C.GROUP_LABEL.get(g, g)] for g in C.BODY_GROUPS],
                   stops=[[a, list(c)] for a, c in C.FATIGUE_STOPS]))


def _regen_json(s, now):
    rem, _ = C.recovery_at(s, now)
    L = s["last"]
    return dict(rem=rem, tmax=s["tmax"], last=f"{L.day:02d}.{L.month:02d} {L.hour:02d}:{L.minute:02d}" if L else "",
                recent=[[f"{t.day:02d}.{t.month:02d} {t.hour:02d}:{t.minute:02d}", n[:44], round(x, 1)]
                        for t, n, x in reversed([r for r in s["recent"]
                                                 if (now - r[0]).total_seconds() / 3600.0 <= s["tmax"]][-6:])])


def body():
    """Stan partii i mięśni teraz: pozostałe godziny regeneracji (JavaScript odlicza dalej co sekundę), maks. czas,
    ostatni trening i obciążenie w oknie regeneracji (ciężkie serie)."""
    now = datetime.now()
    groups, muscles = C.body_recovery(_d(), _en(), now)
    return _j(dict(groups={g: _regen_json(s, now) for g, s in groups.items()},
                   muscles={m: _regen_json(s, now) for m, s in muscles.items()}))


def undo_preview(i):
    i, hist = int(i), _d()["history"]
    if not 0 <= i < len(hist):
        return _j(dict(ok=False, error="Brak takiego wpisu."))
    if C.Engine.is_quest_bonus(hist[i]):
        return _j(dict(ok=False, error="To nagroda za wykonane zadanie - nie cofa się jej osobno. Cofnij trening, dzięki "
                                       "któremu zadanie zostało zaliczone - nagroda zniknie razem z nim."))
    act = _active_run_block(i)
    if act:
        return _j(dict(ok=False, error=act))
    ok, why = RE.undo_check(_d(), i)              # v3.0: nagrody RPG z wpisu muszą być nienaruszone (rozdz. 16)
    if not ok:
        return _j(dict(ok=False, locked=True, error=why + " Założenie przedmiotu nie blokuje cofania - blokuje je "
                                                         "sprzedaż, zużycie albo wydanie nagrody."))
    res = _en().preview_undo(i)
    if not res:
        return _j(dict(ok=False, error="Tego wpisu nie można cofnąć."))
    text = C.undo_summary_text(res)
    rpg_txt = _undo_rpg_text(i)
    if rpg_txt:
        text += "\n\n" + rpg_txt
    return _j(dict(ok=True, title="Cofnąć całe przejście dungeonu?" if res["dungeon_run"] else "Cofnąć wpis?", text=text))


def _undo_rpg_text(i):
    """Nagrody RPG, które znikną razem z cofniętym wpisem (i z kaskadą silnika)."""
    d = _d()
    srcs = RE.undo_sources(d, i) or []
    st = RS.state(RS.ensure(d))
    evs = [st["rewards"][s] for s in srcs if s in st["rewards"]]
    lines = ["   • " + t for t, _ in RE.reward_lines(RE.merge_events(evs))] if evs else []
    return ("Nagrody RPG, które też znikną (także założone przedmioty):\n" + "\n".join(lines)) if lines else ""


def _active_run_block(i):
    """Beta 1.13: wpisów trwającej wyprawy nie cofa się w trakcie (stan wyprawy musi zgadzać się z historią)."""
    d = _d()
    a = C.dg_active(d)
    if a is not None and 0 <= i < len(d["history"]) and d["history"][i].get("run") == a["id"]:
        return "Trwa ta wyprawa - wpis można cofnąć po jej zakończeniu albo poddaniu się."
    return None


def undo(i):
    i = int(i)
    act = _active_run_block(i)
    if act:
        return _j(dict(ok=False, error=act))
    ok, why = RE.undo_check(_d(), i)
    if not ok:
        return _j(dict(ok=False, error=why))
    res = _en().undo_entry(i)
    if res:
        RE.sync_rewards(_d())                     # nagrody RPG cofniętych wpisów znikają (były nienaruszone)
        S["store"].save()
    return _j(dict(ok=bool(res)))


# --------------------------------------------------------------------------------------
#  POSTAĆ, REKORDY, ODZNAKI, STATYSTYKI
# --------------------------------------------------------------------------------------
def profile():
    d = _d()
    p = d["profile"]
    bars = []
    for g, ind in C.PROFILE_BARS:
        lvl, into, need = C.level_info(C.group_total(d, g), .6 if g == "Nogi" else .3)
        bars.append(dict(name=g, indent=ind, lvl=lvl, frac=into / need, text=f"poz. {lvl}  ({int(into)} / {need} XP)"))
    en = _en()
    refs = (f"Wzorcowe maksimum: wyciskanie leżąc ≈ {en.ref_1rm(C.EX_BY_ID[1]):.0f} kg · przysiad ≈ "
            f"{en.ref_1rm(C.EX_BY_ID[201]):.0f} kg · pompki ≈ {en.model_reps(C.EX_BY_ID[26]):.0f} powt. · "
            f"podciąganie ≈ {en.model_reps(C.EX_BY_ID[75]):.0f} powt.")
    trainings = sum(1 for h in d["history"] if h.get("ex") in C.EX_BY_ID)
    return _j(dict(profile=dict(name=p.get("name"), sex=p.get("sex"), age=p.get("age"), height=p.get("height"),
                                weight=p.get("weight"), bodyfat=p.get("bodyfat") or "", muscle=p.get("muscle") or "",
                                configured=bool(p.get("configured")), fitness=C.fitness_level(d)),
                   trainings=trainings, fit_fade=C.FIT_FADE, fit_texts=[C.FIT_TEXT[k] for k in range(1, 6)], bars=bars, refs=refs,
                   weights=[f"{w['date']}: {C.fmt(w['weight'])} kg" for w in d.get("weight_log", [])[-6:]]))


def save_profile(vals_json):
    v, d = json.loads(vals_json), _d()
    try:
        age, height, weight = int(C.parse_num(str(v["age"]))), C.parse_num(str(v["height"])), C.parse_num(str(v["weight"]))
        if not (10 <= age <= 100 and 100 <= height <= 250 and 30 <= weight <= 300):
            raise ValueError
        bf, mu = C.parse_opt(str(v.get("bodyfat") or ""), 3, 60), C.parse_opt(str(v.get("muscle") or ""), 15, 65)
    except (ValueError, KeyError):
        return _j(dict(ok=False, error="Wiek: 10-100, wzrost: 100-250 cm, waga: 30-300 kg. Tkanka tłuszczowa (3-60%) i "
                                       "mięśnie (15-65%) są opcjonalne."))
    p = d["profile"]
    if not p.get("configured") or abs(weight - float(p["weight"])) > 1e-9:
        d["weight_log"].append({"date": date.today().isoformat(), "weight": weight})
    fit_old, was_conf = C.fitness_level(d), bool(p.get("configured"))
    p.update(name=str(v.get("name") or "").strip() or "Bohater", sex="K" if v.get("sex") == "K" else "M", age=age,
             height=height, weight=weight, bodyfat=bf, muscle=mu, configured=True,
             updated=datetime.now().isoformat(timespec="seconds"))
    if str(v.get("fitness") or "") in ("1", "2", "3", "4", "5"):       # v2.1.1: samoocena sprawności (początek)
        p["fitness"] = int(v["fitness"])
    _en().rebaseline_profile()
    if C.fitness_level(d) != fit_old or not was_conf:                 # nowa samoocena / pierwszy profil bohatera:
        C.regen_quests_if_fresh(d, date.today(), _en())               # zadania od nowa, ale tylko bez treningów
    S["store"].save()
    return _j(dict(ok=True))


def set_fitness(level):
    """Samoocena sprawności 1-5 (powitanie / nowy profil): trudność pierwszych zadań, póki aplikacja nie pozna Twoich
    wyników. Zadania losowane od nowa tylko wtedy, gdy profil nie ma jeszcze treningów."""
    d = _d()
    d["profile"]["fitness"] = min(5, max(1, int(level)))
    d["profile"]["updated"] = datetime.now().isoformat(timespec="seconds")
    regen = C.regen_quests_if_fresh(d, date.today(), _en())
    S["store"].save()
    return _j(dict(ok=True, regen=regen))


def records(text=""):
    d, words, out = _d(), C.norm(text or "").split(), []
    for ex in C.EXERCISES:
        recs = d["records"].get(str(ex.id))
        if not recs or (words and not all(w in ex.search for w in words)):
            continue
        out.append(dict(ex=ex.name, items=[dict(label=C.rec_label(k), value=C.rec_value(k, r["value"]),
                                                date=r.get("date", "")) for k, r in recs.items()]))
    return _j(out)


def _tier_color(t):
    return C.TIER_TEXT[t]                 # v2.0: kolory napisów rang (platyna wyraźnie inna niż srebro)


def badges():
    """Wszystkie odznaki (jak na komputerze): medal (ikona, najlepszy poziom), postęp do następnego progu, poziomy
    z progami i datami zdobycia; liczniki zdobytych poziomów, rodzin i poziomów wg rangi."""
    d = _d()
    S_ = C.compute_stats(d)
    out, earned, possible, fam, per = [], 0, 0, 0, [0] * 6
    for b in C.BADGES:
        rec = d["badges"].get(b["id"], {})
        possible += len(b["levels"])
        earned += len(rec)
        fam += 1 if rec else 0
        for t in rec:
            per[int(t)] += 1
        v = b["fn"](S_, d)
        best = max((int(t) for t in rec), default=-1)
        nxt = next(((t, thr) for t, thr in b["levels"] if str(t) not in rec), None)
        nthr = nxt[1] if nxt else b["levels"][-1][1]
        item = dict(id=b["id"], name=b["name"], cat=b["cat"], icon=b["icon"], best=best, n=len(rec),
                    tier=C.TIERS[best][0] if best >= 0 else "", date=rec.get(str(best), "") if best >= 0 else "",
                    color=_tier_color(best) if best >= 0 else MUTED, first=b["levels"][0][0],
                    search=C.norm(b["name"] + " " + b["desc"] + " " + b["cat"]),
                    about=f"{b['cat']} · {b['desc'].format(n=C.fmt_unit(nthr, b['unit']))} · teraz: {C.fmt_unit(v, b['unit'])}",
                    levels=[dict(t=t, name=C.TIERS[t][0], thr=C.fmt_unit(thr, b["unit"]), got=str(t) in rec,
                                 date=rec.get(str(t), "—"), color=_tier_color(t)) for t, thr in b["levels"]])
        if nxt:
            t, thr = nxt
            lo = max([x for tt, x in b["levels"] if str(tt) in rec], default=0)
            item.update(next=f"{C.TIERS[t][0]}: {C.fmt(min(v, thr))} / {C.fmt(thr)} {b['unit']}",
                        frac=max(0.0, min(1.0, (v - lo) / (thr - lo))) if thr > lo else 0.0,
                        ncolor=_tier_color(t))
        else:
            item.update(next="", frac=1.0, ncolor="")
        out.append(item)
    out.sort(key=lambda x: (0 if x["best"] >= 0 else 1, -x["best"], -x["n"], C.BCATS.index(x["cat"]), x["name"]))
    return _j(dict(items=out, earned=earned, possible=possible, fam=fam, fams=len(C.BADGES), cats=C.BCATS,
                   per=[[C.TIERS[i][0], per[i], _tier_color(i)] for i in range(6)],
                   tiers=[list(t) for t in C.TIERS]))


def stats(text=""):
    """Statystyki gracza - te same wiersze co na komputerze (z powiązaną odznaką), z wyszukiwaniem."""
    d = _d()
    S_ = C.compute_stats(d)
    q = C.norm(text or "").split()
    out = []
    for cat, name, val, link in C.stat_rows(d, S_):
        if q and not all(w in C.norm(cat + " " + name) for w in q):
            continue
        out.append(dict(cat=cat, name=name, val=str(val), badge=C.stat_link_text(d, link)))
    return _j(out)


def ex_stats_list(text=""):
    """Wykonane ćwiczenia (do statystyk ćwiczenia) z liczbą serii."""
    d = _d()
    S_ = C.compute_stats(d)
    q = C.norm(text or "").split()
    return _j([dict(id=ex.id, name=ex.name, sets=S_["per_ex"][ex.id]["sets"]) for ex in C.EXERCISES
               if ex.id in S_["per_ex"] and (not q or all(w in ex.search for w in q))])


def ex_stats(ex_id):
    return _j(C.exercise_stats_lines(_d(), int(ex_id)) or [])


# --------------------------------------------------------------------------------------
#  DUNGEONY (przebieg liczony w rdzeniu - tak samo jak na komputerze; stan przejścia trzyma JavaScript,
#  więc po zamknięciu aplikacji w trakcie dungeonu można go dokończyć)
# --------------------------------------------------------------------------------------
_DG = {"key": None, "est": {}}


def _dg_cache():
    d = _d()
    key = (len(d["history"]), round(d["total_xp"], 3), json.dumps(d["profile"], sort_keys=True))
    if key != _DG["key"]:
        _DG.update(key=key, est={})
    return _DG["est"]


def _dg_est(dg):
    """Szacowane XP etapów (pamięć podręczna do zmiany danych - jak na komputerze po odświeżeniu)."""
    est = _dg_cache()
    if dg["id"] not in est:
        est[dg["id"]] = C.dg_max_base(_d(), _en(), dg)
    return est[dg["id"]]


def dungeons_warm(n=1):
    """v3.0 Beta 1.8: szacunki XP dungeonów liczone zawczasu, po kilka naraz, w wolnych chwilach (app.js: dgWarm) -
    po zapisie treningu lista Dungeonów otwiera się od razu, bez liczenia 102 szacunków przy wejściu. Te same wartości
    co dotąd (ten sam klucz pamięci), tylko wcześniej. Zwraca, ile zostało."""
    est = _dg_cache()
    todo = [dg for dg in C.DUNGEONS if dg["id"] not in est]
    for dg in todo[:max(0, int(n))]:
        _dg_est(dg)
    return _j(dict(left=max(0, len(todo) - int(n))))


def dungeons():
    d, today = _d(), date.today()
    dd = d["dungeons"]
    favs = set(dd.get("favs", []))
    out = []
    for dg in C.DUNGEONS:
        r = dd["records"].get(dg["id"])
        est = _dg_est(dg)
        out.append(dict(id=dg["id"], name=dg["name"], base=dg["base"], cat=dg["cat"], gear=dg["gear"], tier=dg["tier"],
                        tname=C.TIER_NAMES[dg["tier"]], color=_tier_color(dg["tier"]), n=len(dg["stages"]), est=est,
                        xp=int(est * C.DG_MULT[dg["tier"]]), rec=C.fmt_time(r["time"]) if r else "",
                        rect=r["time"] if r else None, used=C.dg_used_today(d, dg["id"], today), fav=dg["id"] in favs,
                        clears=dd["runs"].get(dg["id"], {}).get("clears", 0),
                        search=C.norm(dg["name"] + " " + dg["cat"] + " " + dg["gear"])))
    return _j(dict(items=out, cats=C.DG_CATS, tiers=C.TIER_NAMES, sorts=C.DG_SORTS))


def _dg_stages_ui(d, en, dg):
    stages = []
    for st in dg["stages"]:
        ex = C.EX_BY_ID[st["ex"]]
        needs = C.dg_stage_needs(ex)
        stages.append(dict(ex=ex.id, name=ex.name, text=C.stage_text(st), needs=needs, req_t=ex.mode == "E",
                           kg=C.fmt(C.dg_guess_kg(d, en, ex)) if "kg" in needs else ""))
    return stages


def dungeon(dg_id):
    """Podgląd dungeonu: etapy (z polami do wpisania i proponowanym ciężarem) i informacje jak na komputerze."""
    d, en = _d(), _en()
    dg = C.DUNGEON_BY_ID.get(str(dg_id))
    if dg is None:
        return _j(dict(ok=False, error="Nie ma takiego dungeonu."))
    xp, mult = _dg_est(dg), C.DG_MULT[dg["tier"]]
    r = d["dungeons"]["records"].get(dg["id"])
    runs = d["dungeons"]["runs"].get(dg["id"], {})
    used = C.dg_used_today(d, dg["id"])
    cap = int(RB.DG_DAILY_FULL_REWARD_CAP)
    full = C.dg_full_rewards(d, date.today().isoformat())
    info = [f"Maks. XP: ~{int(xp * mult)}  (etapy ~{xp} × {mult:.2f} za ukończenie całości)",
            f"Rekord czasu: {C.fmt_time(r['time']) + '  (' + r['date'] + ')' if r else 'brak'}",
            f"Pokonano: {runs.get('clears', 0)} razy",
            "Status: dziś już wykorzystano podejście (reset o północy)" if used else "Status: dostępny",
            f"Pełne nagrody za dungeony dziś: {min(full, cap)}/{cap}" + (" - kolejne przejścia dziś bez premii i łupu"
                                                                          if full >= cap else ""),
            "Zasady: 1 podejście dziennie; poddanie się zachowuje zwykłe XP za ukończone etapy, ale bez mnożnika.",
            "Czas mierzy aplikacja: zaznaczaj etapy na bieżąco - przejście zbyt szybkie albo z niepotwierdzonym czasem "
            "nie daje premii ukończenia, a etapy technicznie niemożliwe tracą też rekordy i nagrody RPG."]
    return _j(dict(ok=True, id=dg["id"], name=dg["name"], cat=dg["cat"], gear=dg["gear"], tier=dg["tier"],
                   tname=C.TIER_NAMES[dg["tier"]], color=_tier_color(dg["tier"]), stages=_dg_stages_ui(d, en, dg),
                   info=info, used=used, fav=dg["id"] in d["dungeons"].get("favs", [])))


def dungeon_fav(dg_id):
    favs = _d()["dungeons"].setdefault("favs", [])
    favs.remove(dg_id) if dg_id in favs else favs.append(dg_id)
    S["store"].save()
    return _j(dict(fav=dg_id in favs))


def _rid_of(run_json):
    """Beta 1.13 (A5): z danych interfejsu brany jest tylko identyfikator wyprawy - reszta to widok, ignorowany."""
    o = run_json
    if isinstance(o, str):
        try:
            o = json.loads(o)
        except ValueError:
            return o.strip()[:32]
    if isinstance(o, dict):
        return str(o.get("rid") or "")[:32]
    return str(o or "")[:32]


def _active_ui(d, a):
    """Wyprawa w toku dla interfejsu - z danych profilu (przywracanie po odświeżeniu aplikacji)."""
    dg = C._snap_def(a)
    xps = []
    for h in sorted((h for h in d["history"] if h.get("run") == a["id"] and h.get("ex")), key=lambda h: h.get("stage", 0)):
        xps.append(round(float((h.get("undo") or {}).get("total", (h.get("xp") or 0) + (h.get("bonus") or 0)))))
    return dict(run=C.run_view(d, a), stages=_dg_stages_ui(d, _en(), dg), name=dg["name"], color=_tier_color(dg["tier"]),
                tier=dg["tier"], custom=bool(dg["custom"]), xps=xps)


def dungeon_active():
    """Beta 1.13: aktywna wyprawa zapisana w profilu (albo run=None)."""
    d = _d()
    a = C.dg_active(d)
    if a is None:
        return _j(dict(ok=True, run=None))
    return _j(dict(ok=True, **_active_ui(d, a)))


def dungeon_start(dg_id, dev=""):
    """Wejście do dungeonu (zużywa dzisiejsze podejście). Stan wyprawy zapisuje rdzeń w danych profilu (A1); interfejs
    dostaje widok i identyfikator. Gdy trwa inna wyprawa - odmowa z jej danymi (active)."""
    d = _d()
    run, err = C.dungeon_start(d, dg_id, dev=dev)
    if err:
        a = C.dg_active(d)
        return _j(dict(ok=False, error=err, active=_active_ui(d, a) if a else None))
    S["store"].save()
    return _j(dict(ok=True, **_active_ui(d, C.dg_active(d))))


def dungeon_stage(run_json, i, vals_json):
    """Ukończenie etapu i (pola: kg / t). Z danych interfejsu tylko run_id i wpisane wartości; reszta z profilu."""
    d = _d()
    rid = _rid_of(run_json)
    a = C.dg_active(d)
    if a is None or a["id"] != rid:
        return _j(dict(ok=False, error="Ta wyprawa nie jest już aktywna (zakończona albo rozliczona).", gone=True))
    try:
        v = json.loads(vals_json or "{}")
        i = int(i)
    except (TypeError, ValueError):
        return _j(dict(ok=False, error="Nieprawidłowe dane etapu."))
    dg = C._snap_def(a)
    if not 0 <= i < len(dg["stages"]):
        return _j(dict(ok=False, error="Brak takiego etapu."))
    needs = C.dg_stage_needs(C.EX_BY_ID[dg["stages"][i]["ex"]])
    run = {"rid": rid}
    try:
        kg = C.parse_num(str(v.get("kg", ""))) if "kg" in needs else 0.0
        t = C.parse_time(str(v.get("t", "")), "s") if "t" in needs else 0.0
        res = C.dungeon_stage(_en(), run, i, kg, t)
    except ValueError as e:
        return _j(dict(ok=False, error=str(e) if isinstance(e, C.InputError) else "Wpisz poprawne liczby (czas jako m:ss)."))
    return _j(dict(ok=True, run=run, xp=round(res["total"]), last=run["done"] >= len(dg["stages"])))


def dungeon_finish(run_json, cleared):
    """Koniec przejścia: rozliczenie w rdzeniu (jednorazowe, z historii i stanu wyprawy), potem odznaki i zadania."""
    d = _d()
    run = {"rid": _rid_of(run_json)}
    try:
        lines, bonus = C.dungeon_finish(_en(), run, bool(cleared))
    except C.InputError as e:
        S["store"].save()
        return _j(dict(ok=False, error=str(e)))
    elapsed = run.get("elapsed", 0.0)
    _LAST.update(new=[], disc0=set(), rl=[])
    pl, pxp = _progress()
    loot = _loot_view(_LAST["new"], _LAST["disc0"]) if _LAST["new"] else None   # Beta 1.8: rozbudowany ekran nagród
    if loot:
        rl = {id(x) for x in _LAST["rl"]}
        pl = [x for x in pl if id(x) not in rl]           # łup RPG pokazuje ekran nagród (bez zdublowanych linii)
    lines += pl
    S["store"].save()
    lvl1 = C.level_info(d["total_xp"])[0]
    up = None
    if lvl1 > run.get("lvl0", lvl1):
        title, color = C.title_for(lvl1)
        up = dict(text=f"AWANS NA POZIOM {lvl1}!", title=title, color=color)
    tier = int(run.get("tier", 0))
    return _j(dict(ok=True, empty=run.get("done", 0) == 0, xp=round(run.get("total", 0.0) + bonus + pxp), lines=lines,
                   level_up=up, head=("Dungeon ukończony!" if cleared else "Dungeon przerwany") + f" · {run.get('name', '')}",
                   tier=tier, tname=C.TIER_NAMES[tier], time=C.fmt_time(elapsed), bonus=round(bonus), loot=loot,
                   status=run.get("status", ""), dg=run.get("dg", ""), custom=bool(run.get("cdg"))))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.13 - WŁASNE DUNGEONY (specyfikacja naprawcza, rozdz. E). Logika i ocena: fitrpg_rpg_dungeons.py,
#  przejście: rdzeń (dungeon_start z kopią definicji, rangą i wynikiem na starcie; dungeon_stage, dungeon_finish).
#  Ocena dla aktualnego profilu - pamięć podręczna w RAM do zmiany danych treningowych.
# --------------------------------------------------------------------------------------
_CDG = {"key": None, "ev": {}}


def _cdg_ev(t):
    """Ocena szablonu dla profilu (wynik, ranga, czas, XP) - zapamiętana do zmiany danych treningowych."""
    key = _hist_ver()
    if _CDG["key"] != key:
        _CDG.update(key=key, ev={})
    h = t.get("h") or RDN.content_hash(t["n"], t.get("d", ""), t["c"], t["s"])
    ev = _CDG["ev"].get(h)
    if ev is None:
        ev = _CDG["ev"][h] = RDN.personal(_d(), _en(), t["s"])
    return ev


def _cdg_stage(s):
    d, en = _d(), _en()
    ex = C.EX_BY_ID[int(s[0])]
    st = RDN.stage_dict(s)
    needs = C.dg_stage_needs(ex)
    return dict(ex=ex.id, name=ex.name, text=C.stage_text(st), needs=needs, req_t=ex.mode == "E", sets=st["sets"],
                amt=st["amt"], unit=RDN.unit(ex), fixed=RDN.fixed_sets(ex),
                kg=C.fmt(C.dg_guess_kg(d, en, ex)) if "kg" in needs else "")


def _cdg_rows():
    d, today = _d(), date.today().isoformat()
    runs, recs = d["dungeons"]["runs"], d["dungeons"]["records"]
    rows = []
    for tid, t in RDN.active(_rpg()).items():
        cid, bad = "cu:" + tid, RDN.broken(t)
        fix = RDN.problems(t)
        r = recs.get(cid)
        names = " ".join(C.EX_BY_ID[int(s[0])].name for s in t["s"] if C.EX_BY_ID.get(int(s[0])))
        rows.append(dict(key=tid, id=tid, name=t["n"], desc=t.get("d", ""), cat=t["c"], src=t.get("src", "own"),
                         n=len(t["s"]), min=0 if bad else RDN.minutes(t["s"]), broken=bool(bad), fix=fix, at=t.get("at", ""),
                         reeval=int(t.get("v", 1) or 1) < RB.CDG_VERSION,
                         rec=C.fmt_time(r["time"]) if r else "", used=(runs.get(cid) or {}).get("last") == today,
                         clears=(runs.get(cid) or {}).get("clears", 0),
                         _s=_norm(f"{t['n']} {t.get('d', '')} {t['c']} {names}")))
    return rows


_CDG_SORTS = {"new": lambda e: e["at"], "name": lambda e: e["_s"], "min": lambda e: e["min"], "n": lambda e: e["n"]}


def rpg_cdg_list(query_json="", offset=0, limit=30):
    """Lista własnych dungeonów porcjami (wirtualizacja): filtr {src: own/imp/"", cat, text, sort}. Ocena liczona
    tylko dla widocznej porcji."""
    q = json.loads(query_json or "{}")
    ws = tuple(_norm(q.get("text")).split())
    rows = [e for e in _cdg_rows() if (not q.get("src") or e["src"] == q["src"]) and (not q.get("cat") or e["cat"] == q["cat"])
            and all(w in e["_s"] for w in ws)]
    sort = q.get("sort") or "new"
    rows.sort(key=_CDG_SORTS.get(sort, _CDG_SORTS["new"]), reverse=sort == "new")
    o, n = max(0, int(offset or 0)), max(1, min(200, int(limit or 30)))
    page = rows[o:o + n]
    r = _rpg()
    for e in page:
        e.pop("_s", None)
        if not e["broken"] and not e["fix"]:
            ev = _cdg_ev(RDN.get(r, e["id"]))
            e.update(tier=ev["tier"], tname=ev["tname"], color=_tier_color(ev["tier"]), xp=ev["xp"], score=ev["score"],
                     prelim=ev["est_share"] > 0)
    return _j(dict(total=len(rows), offset=o, rows=page))


def rpg_cdg_info():
    """Nagłówek zakładki: liczba szablonów, limity, czy dzisiejsza pełna nagroda za własny dungeon jest dostępna."""
    a = RDN.active(_rpg())
    d, today = _d(), date.today().isoformat()
    return _j(dict(own=sum(1 for t in a.values() if t.get("src", "own") == "own"), imp=sum(1 for t in a.values() if t.get("src") == "imp"),
                   total=len(a), max=RB.CDG_MAX, reward=not C.custom_reward_used(d, today),
                   full=C.dg_full_rewards(d, today), cap=RB.DG_DAILY_FULL_REWARD_CAP,
                   edits=RDN.edits_today(_rpg()), edits_max=RB.CDG_EDITS_PER_DAY,
                   cats=RB.CDG_CATS, tiers=C.TIER_NAMES))


def _cdg_eval_view(ev):
    return dict(tier=ev["tier"], tname=ev["tname"], color=_tier_color(ev["tier"]), xp=ev["xp"], base=ev["base"],
                minutes=ev["minutes"], prelim=ev["est_share"] > 0, score=ev["score"], volume=ev["volume"],
                intensity=ev["intensity"], duration=ev["duration"], est=ev["est"], why=ev["why"], xp_k=ev["xp_k"],
                mult=C.DG_MULT[ev["tier"]],
                loot=int(round(100 * C.custom_loot_fraction(ev["exp_min"] * 60))))


def rpg_cdg_get(tid):
    """Podgląd szablonu: etapy, ocena dla aktualnego profilu, rekord i stan dzisiejszego podejścia."""
    d, r = _d(), _rpg()
    t = RDN.get(r, tid)
    if t is None:
        return _j(dict(ok=False, error="Tego dungeonu już nie ma (usunięty, także na drugim telefonie)."))
    bad = RDN.broken(t)
    cid = "cu:" + t["id"]
    rec = d["dungeons"]["records"].get(cid)
    run = d["dungeons"]["runs"].get(cid) or {}
    out = dict(ok=True, id=t["id"], name=t["n"], desc=t.get("d", ""), cat=t["c"], src=t.get("src", "own"), owner=t.get("o", ""),
               s=t["s"], broken=bad, fix=RDN.problems(t), reeval=int(t.get("v", 1) or 1) < RB.CDG_VERSION,
               used=run.get("last") == date.today().isoformat(), clears=run.get("clears", 0),
               rec=f"{C.fmt_time(rec['time'])} ({rec['date']})" if rec else "",
               reward=not C.custom_reward_used(d, date.today().isoformat()))
    if bad or out["fix"]:
        nm = lambda s: C.EX_BY_ID[int(s[0])].name if C.EX_BY_ID.get(int(s[0])) else f"nieznane ćwiczenie nr {s[0]}"   # noqa: E731
        out["stages"] = [dict(ex=int(s[0]), name=nm(s), text="", needs=[], bad=(k + 1) in bad) for k, s in enumerate(t["s"])]
        return _j(out)
    out.update(stages=[_cdg_stage(s) for s in t["s"]], **_cdg_eval_view(_cdg_ev(t)))
    return _j(out)


def rpg_cdg_preview(tpl_json):
    """Kreator: walidacja na bieżąco i ocena dla profilu (bez zapisu)."""
    raw = json.loads(tpl_json or "{}")
    t, errs = RDN.clean(raw)
    out = dict(errors=errs, stages=[])
    for s in (raw.get("s") if isinstance(raw.get("s"), list) else []):          # każdy wpisany etap osobno (też błędny)
        try:
            out["stages"].append(_cdg_stage(RDN.clean_stage(s)))
        except RDN.TemplateError as e:
            ex = C.EX_BY_ID.get(int(s[0])) if str(s[0]).isdigit() else None
            out["stages"].append(dict(ex=ex.id if ex else 0, name=ex.name if ex else "nieznane ćwiczenie", text="",
                                      needs=[], req_t=False, unit=RDN.unit(ex) if ex else "", fixed=bool(ex and RDN.fixed_sets(ex)),
                                      error=str(e)))
    if t and not errs:
        out.update(_cdg_eval_view(_cdg_ev(dict(t, h=RDN.content_hash(t["n"], t["d"], t["c"], t["s"])))))
    elif t and t.get("s"):
        out["minutes"] = RDN.minutes(t["s"])
    return _j(out)


def rpg_cdg_ex(text="", offset=0):
    """Wybór ćwiczenia do etapu: istniejąca baza ćwiczeń (bez wpisywania własnych id) - porcja wyników wyszukiwania."""
    ws = C.norm(text or "").split()
    hits = [ex for ex in C.EXERCISES if all(w in ex.search for w in ws)]
    o = max(0, int(offset or 0))
    return _j(dict(total=len(hits), rows=[dict(id=ex.id, name=ex.name, group=(ex.groups or [""])[0], unit=RDN.unit(ex),
                                               default=RDN.stage_default(ex), fixed=RDN.fixed_sets(ex))
                                          for ex in hits[o:o + 40]]))


def rpg_cdg_stage_new(ex_id):
    """Nowy etap z domyślną ilością dla trybu ćwiczenia."""
    ex = C.EX_BY_ID.get(int(ex_id))
    if ex is None:
        return _j(dict(ok=False, error="Nie ma takiego ćwiczenia."))
    return _j(dict(ok=True, s=RDN.stage_default(ex)))


def rpg_cdg_save(tpl_json, tid=""):
    ok, res = RDN.save(_rpg(), json.loads(tpl_json or "{}"), tid or None)
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, id=res if ok else None, error=None if ok else res))


def rpg_cdg_delete(tid):
    ok, res = RDN.delete(_rpg(), tid)
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=None if ok else res))


def rpg_cdg_copy(tid):
    ok, res = RDN.duplicate(_rpg(), tid)
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, id=res if ok else None, error=None if ok else res))


def rpg_cdg_export(tid):
    """Udostępnienie: kod QR (tylko definicja szablonu) i treść pliku."""
    t = RDN.get(_rpg(), tid)
    if t is None:
        return _j(dict(ok=False, error="Tego dungeonu już nie ma."))
    code = RDN.export_qr(t)
    safe = "".join(ch if ch.isalnum() else "_" for ch in _norm(t["n"]))[:30].strip("_") or "dungeon"
    return _j(dict(ok=True, code=code, rows=QK.qr_rows(code, "L"), file=RDN.export_file(t), fname=f"fitrpg_dungeon_{safe}.json"))


def rpg_cdg_import(text):
    res = RDN.import_text(_rpg(), text)
    if res.get("ok") and not res.get("dup"):
        S["store"].save()
    if res.get("ok"):
        t = RDN.get(_rpg(), res["id"])
        res["name"] = t["n"] if t else ""
    return _j(res)


def rpg_cdg_start(tid, dev=""):
    """Wejście do własnego dungeonu: ocena dla profilu w tej chwili = snapshot rangi i wyniku dla całej wyprawy."""
    d = _d()
    t = RDN.get(_rpg(), tid)
    if t is None:
        return _j(dict(ok=False, error="Tego dungeonu już nie ma."))
    fix = RDN.problems(t)
    if fix:
        return _j(dict(ok=False, error="Szablon trzeba poprawić (nowe zasady 1.13): " + fix[0]))
    ev = RDN.personal(d, _en(), t["s"])                  # świeża ocena na starcie (bez pamięci podręcznej)
    run, err = C.dungeon_start(d, "cu:" + t["id"], dev=dev, cdg=RDN.run_def(t, ev))
    if err:
        a = C.dg_active(d)
        return _j(dict(ok=False, error=err, active=_active_ui(d, a) if a else None))
    S["store"].save()
    return _j(dict(ok=True, tid=t["id"], **_active_ui(d, C.dg_active(d))))


# --------------------------------------------------------------------------------------
#  DANE: EKSPORT / IMPORT / SYNCHRONIZACJA PLIKIEM (protokół FITRPG-SYNC 1)
# --------------------------------------------------------------------------------------
def export_data():
    return _j(_d())


BETA_FORMAT = "FITRPG_V3BETA"          # v3.0 Beta: znacznik plików kopii bety (2.3.3 takiego pliku nie wczyta)
# v3.0: pełna wersja (nazwa bez „Beta”) - kopie w formatach 2.3.3 (export_data, „fitrpg-kopia-profili”), wczytuje kopie
# z 2.3.3 i 3.0 zwykłym „Wczytaj z pliku”, bez trybu developerskiego. Beta - jak dotąd (osobne formaty bety).
BETA = "beta" in C.APP_VERSION_NAME.lower()


def export_beta(app=""):
    """v3.0 Beta: kopia aktywnego profilu w opakowaniu bety (format FITRPG_V3BETA, rodzaj „profil”). Wersja 2.3.3 nie
    rozpozna takiego pliku jako danych FitRPG, więc dane RPG nie zginą przy przypadkowym wczytaniu w starszej wersji."""
    return json.dumps(dict(format=BETA_FORMAT, kind="profil", v=1, created=datetime.now().isoformat(timespec="seconds"),
                           app=str(app or C.APP_VERSION), data=_d()), ensure_ascii=False)


def _is_beta(o, kind=None):
    return isinstance(o, dict) and o.get("format") == BETA_FORMAT and (kind is None or o.get("kind") == kind)


def _profiles_info(o, origin):
    profs = [p for p in o.get("profiles", []) if isinstance(p, dict) and PX._valid_data(p.get("data"))]
    if not profs:
        return _j(dict(ok=False, error="Kopia nie zawiera poprawnych profili."))
    return _j(dict(ok=True, kind="kopia_profili", origin=origin, created=o.get("created", ""),
                   profiles=[dict(uid=p.get("uid"), name=p.get("name") or p["data"]["profile"].get("name"),
                                  entries=len(p["data"]["history"]), total=int(p["data"].get("total_xp", 0)))
                             for p in profs]))


def inspect_file(text):
    """Co jest w wybranym pliku: zapis (fitrpg_dane.json) albo migawka synchronizacji.
    v3.0 Beta: pole origin - "beta" (pliki z FitRPG 3.0 Beta) albo "stable" (kopie z 2.3.3 i plik z komputera). Dane z
    2.3.3 interfejs przyjmuje wyłącznie przez świadomy import („Importuj kopię z FitRPG 2.3.3”)."""
    try:
        o = json.loads(text)
    except ValueError:
        return _j(dict(ok=False, error="To nie jest plik danych FitRPG (niepoprawny JSON)."))
    if isinstance(o, dict) and o.get("f") in (PX.FORMAT_BETA, PX.FORMAT_STABLE):   # v2.1: plik profilu (przekazanie)
        try:
            PX.check(o)
        except PX.TransferError as e:
            return _j(dict(ok=False, error=str(e)))
        return _j(dict(ok=True, kind="profil", origin="beta" if BETA else "stable", name=o.get("name"), devn=o.get("devn"),
                       entries=o.get("n"), total=o.get("xp")))
    if not BETA and _is_beta(o):                         # v3.0: kopie z testowej bety - nie (dane z narzędzi testowych)
        return _j(dict(ok=False, error="To kopia z testowej wersji FitRPG 3.0 Beta - pełna wersja 3.0 wczytuje kopie z wersji "
                                       "3.0 i 2.3.3."))
    if _is_beta(o, "wszystkie_profile"):
        return _profiles_info(o, "beta")
    if isinstance(o, dict) and o.get("format") == BACKUP_FORMAT:        # v2.1: kopia wszystkich profili (2.3.3)
        return _profiles_info(o, "stable")
    origin = "stable"
    if _is_beta(o, "profil"):
        data, kind, origin = o.get("data"), "data", "beta"
    elif isinstance(o, dict) and o.get("format") == SY.FORMAT:
        data, kind = o.get("data"), "snapshot"
    else:
        data, kind = o, "data"
    if not isinstance(data, dict) or not isinstance(data.get("history"), list):
        return _j(dict(ok=False, error="Plik nie zawiera danych FitRPG."))
    if int(data.get("version", 0)) > C.DATA_VERSION:
        return _j(dict(ok=False, error="Dane pochodzą z nowszej wersji programu - zaktualizuj aplikację."))
    name = str((data.get("profile") or {}).get("name") or "")[:60]
    return _j(dict(ok=True, kind=kind, origin=origin, entries=len(data["history"]), total=int(data.get("total_xp", 0)),
                   name=name, rev=o.get("rev") if kind == "snapshot" else None,
                   device=o.get("device_name") if kind == "snapshot" else None,
                   head=SY.head_name(o["rev"], o["device"]) if kind == "snapshot" else None))


def _file_data(text):
    o = json.loads(text)
    if _is_beta(o, "profil"):
        return o["data"]
    return o["data"] if isinstance(o, dict) and o.get("format") == SY.FORMAT else o


def import_replace(text):
    """Zastąpienie danych na tym urządzeniu danymi z pliku (np. pierwsze przeniesienie z komputera)."""
    _install(_load(copy.deepcopy(_file_data(text))))
    return _j(dict(ok=True, entries=len(_d()["history"])))


def merge_file(text, base_json=""):
    """Połączenie z danymi innego urządzenia (plik / migawka) - tym samym silnikiem co synchronizacja na komputerze.
    base_json: dane z poprzednio połączonej migawki (wspólna baza) - bez niej suma wpisów (bez propagacji cofnięć)."""
    remote = _file_data(text)
    base = json.loads(base_json) if base_json else None
    local = copy.deepcopy(_d())
    if base is None and SY.digest(local) == SY.digest(remote):
        return _j(dict(ok=True, action="none", summary="Dane są identyczne - nic do połączenia.", base=_j(remote)))
    if base is not None and SY.digest(local) == SY.digest(base):
        merged, action, summary = copy.deepcopy(remote), "pull", "Pobrano zmiany z drugiego urządzenia."
    else:
        merged, rep = SY.merge3(base, local, remote, date.today())
        action, summary = "merge", "Połączono zmiany z obu urządzeń.\n" + SY.merge_summary(rep)
    _install(_load(merged), rpg=False)
    return _j(dict(ok=True, action=action, summary=summary.strip(), base=_j(remote)))


def _link_apply(data):
    if not isinstance(data, dict) or not isinstance(data.get("history"), list):
        return dict(ok=False, error="Komputer przysłał niepoprawne dane.")
    if int(data.get("version", 0) or 0) > C.DATA_VERSION:
        return dict(ok=False, error="Dane z komputera są z nowszej wersji programu - zaktualizuj aplikację.")
    dig = SY.digest(data)
    _install(_load(copy.deepcopy(data)), rpg=False)
    return dict(ok=True, digest=dig, entries=len(_d()["history"]), total=int(_d()["total_xp"]))


def link_body(meta_json):
    """Treść zapytania wymiany z komputerem (kod QR, fitrpg_qr.py). Dane telefonu nie przechodzą przez JavaScript
    (zamieniłby np. 80.0 na 80 i skrót wspólnej bazy nie zgadzałby się z komputerem)."""
    m = json.loads(meta_json)
    body = {k: m.get(k) for k in ("k", "mode", "base", "device", "name", "app_url", "first_merge",
                                  "puid", "plinks", "pname", "confirm_profile")}      # v2.1: aktywny profil telefonu
    body["data"] = None if m.get("mode") == "pull" else _d()
    return json.dumps(body, ensure_ascii=False)


def link_result(resp_text):
    """Odpowiedź komputera (tekst JSON): przy powodzeniu dane wspólne trafiają na telefon. Zwraca opis dla interfejsu."""
    try:
        r = json.loads(resp_text)
    except ValueError:
        r = None
    if not isinstance(r, dict):
        return _j(dict(ok=False, error="Komputer odpowiedział niezrozumiale - czy to na pewno FitRPG?"))
    if not r.get("ok"):
        return _j({k: r.get(k) for k in ("ok", "error", "need_choice", "pc", "pc_entries", "pc_total", "profile_mismatch",
                                         "pc_profile", "phone_profile")})
    a = _link_apply(r.get("data"))
    if not a["ok"]:
        return _j(a)
    return _j(dict(a, summary=r.get("summary", ""), action=r.get("action"), pc=r.get("pc", ""),
                   pc_puid=r.get("pc_puid", ""), pc_profile=r.get("pc_profile", "")))


def export_snapshot(device, device_name, parent, rev):
    """Migawka w formacie FITRPG-SYNC 1 do zapisania we wspólnym folderze (komputer pobierze ją sam)."""
    data = copy.deepcopy(_d())
    rev = int(rev or 0) + 1
    snap = dict(format=SY.FORMAT, protocol=SY.PROTOCOL, rev=rev, device=device, device_name=device_name,
                parent=parent or None, created=SY.now_iso(), app=C.APP_VERSION + "-mobile",
                data_version=data.get("version"), digest=SY.digest(data), data=data)
    return _j(dict(name=f"fitrpg_sync_{SY.head_name(rev, device)}.json", text=json.dumps(snap, ensure_ascii=False),
                   head=SY.head_name(rev, device), rev=rev))


# --------------------------------------------------------------------------------------
#  PROFILE (v2.1) - spis profili i zapis: app.js (IndexedDB); tutaj zawsze dane aktywnego profilu
# --------------------------------------------------------------------------------------
BACKUP_FORMAT = "fitrpg-kopia-profili"


def switch(data_json):
    """Przełączenie profilu: dane innego profilu stają się bieżące (app.js wcześniej ustawia aktywny profil, więc
    zapis po migracji trafia do właściwego profilu)."""
    raw = None
    if data_json:
        try:
            raw = json.loads(data_json)
        except ValueError:
            raw = None
    _DG.update(key=None, est={})                 # odebrana paczka (S["px"]) zostaje: odbiór po przełączeniu profilu
    _install(_load(raw))
    p = _d()["profile"]
    return _j(dict(ok=True, configured=bool(p.get("configured")), name=p.get("name", "")))


def new_profile_data(name):
    """Dane nowego, pustego profilu (imię = nazwa profilu; reszta do uzupełnienia w Postać i profil)."""
    d = copy.deepcopy(C.DEFAULT_DATA)
    d["profile"]["name"] = str(name or "").strip()[:60] or "Nowy profil"
    return _j(d)


def rename(name):
    name = str(name or "").strip()[:60]
    if not name:
        return _j(dict(ok=False, error="Wpisz nazwę profilu."))
    p = _d()["profile"]
    p["name"] = name
    p["updated"] = datetime.now().isoformat(timespec="seconds")
    S["store"].save()
    return _j(dict(ok=True, name=name))


def file_data(text):
    """Dane z pliku kopii (fitrpg_dane.json albo migawka) jako tekst JSON - np. do nowego profilu."""
    return json.dumps(_file_data(text), ensure_ascii=False)


def backup_split(text):
    """Kopia wszystkich profili -> lista profili (dane jako tekst JSON)."""
    o = json.loads(text)
    out = []
    for p in o.get("profiles", []) if isinstance(o, dict) else []:
        d = p.get("data") if isinstance(p, dict) else None
        if PX._valid_data(d):
            out.append(dict(uid=str(p.get("uid") or ""), name=str(p.get("name") or d["profile"].get("name") or "Profil")[:60],
                            links=[str(x) for x in (p.get("links") or [])][:50], data=json.dumps(d, ensure_ascii=False)))
    return _j(out)


def qr_rows(text, ecl="M"):
    """Kod QR (np. adres aplikacji) jako wiersze "0101…" do narysowania."""
    return _j(QK.qr_rows(str(text), ecl))


# --------------------------------------------------------------------------------------
#  PRZEKAZANIE PROFILU MIĘDZY TELEFONAMI (v2.1, fitrpg_przekaz.py) - tylko aktywny profil
#  known_text: znane stany aktywnego profilu (tekst JSON z IndexedDB) - wraca zmieniony do zapisania
# --------------------------------------------------------------------------------------
def px_make(meta_json, known_text, full=False, ver=PX.FRAME_VER, ecl=PX.FRAME_ECL):
    """Kody QR z danymi aktywnego profilu: tylko zmiany od stanu znanego drugiemu telefonowi albo całe dane."""
    try:
        pkg, known = PX.build(_d(), json.loads(meta_json), PX.known_load(known_text), bool(full))
        text = PX.encode(pkg)
        frames = PX.to_frames(text, int(ver), ecl)
    except PX.TransferError as e:
        return _j(dict(ok=False, error=str(e)))
    return _j(dict(ok=True, frames=frames, delta="patch" in pkg, chars=len(text), dig=pkg["dig"], entries=pkg["n"],
                   ver=int(ver), ecl=ecl, known=json.dumps(known, ensure_ascii=False)))


def px_qr(frame, ver=PX.FRAME_VER, ecl=PX.FRAME_ECL):
    return _j(QK.qr_rows(str(frame), ecl, min_ver=int(ver), mode="alnum"))


def px_confirm(known_text, dig):
    """Drugi telefon odebrał wysłany stan (przycisk „Odebrano”) - następnym razem wystarczą zmiany od niego."""
    return json.dumps(PX.known_confirm(PX.known_load(known_text), dig), ensure_ascii=False)


def px_file(meta_json, known_text):
    """Plik profilu (całe dane aktywnego profilu) do wysłania np. przez Udostępnij."""
    pkg, known = PX.build(_d(), json.loads(meta_json), PX.known_load(known_text), full=True)
    safe = "".join(c if c.isalnum() else "_" for c in (pkg["name"] or "profil"))[:30]
    return _j(dict(name=f"FitRPG_profil_{safe}_{PX.stamp()}.json", text=PX.to_file(pkg),
                   known=json.dumps(known, ensure_ascii=False)))


def px_load(text, is_file=False):
    """Odebrane kody (połączone fragmenty) albo plik profilu: odczyt i sprawdzenie paczki."""
    try:
        pkg = PX.from_file(text) if is_file else PX.decode(text)
        if pkg is None:
            raise PX.TransferError("To nie jest plik profilu FitRPG.")
    except PX.TransferError as e:
        return _j(dict(ok=False, error=str(e)))
    S["px"] = {"pkg": pkg, "ana": None}
    return _j(dict(ok=True, uid=pkg.get("uid"), name=pkg.get("name"), links=pkg.get("links", []), devn=pkg.get("devn"),
                   n=pkg.get("n"), xp=pkg.get("xp"), delta="patch" in pkg, dig=pkg.get("dig")))


def px_analyze(known_text, uid, links_json):
    """Co zrobić z odebranym profilem na AKTYWNYM profilu tego telefonu (sytuacje: fitrpg_przekaz.analyze)."""
    px = S.get("px")
    if not px:
        return _j(dict(ok=False, error="Najpierw odbierz dane z drugiego telefonu."))
    try:
        ana = PX.analyze(px["pkg"], _d(), PX.known_load(known_text), str(uid or ""), json.loads(links_json or "[]"))
    except PX.TransferError as e:
        return _j(dict(ok=False, error=str(e)))
    px["ana"] = ana
    return _j({k: v for k, v in ana.items() if k not in ("R", "B")})


def px_apply(choice, known_text):
    """Wynik odbioru: merge / replace / new (nowy profil) / none (bez zmian danych, tylko zapamiętanie stanu)."""
    px = S.get("px")
    ana = px.get("ana") if px else None
    if not ana or ana.get("R") is None:
        return _j(dict(ok=False, error="Najpierw odbierz dane z drugiego telefonu."))
    R, known = ana["R"], PX.known_load(known_text)
    if choice == "none":
        S["px"] = None
        return _j(dict(ok=True, summary="Bez zmian.", known=json.dumps(PX.known_add(known, R, ok=True), ensure_ascii=False)))
    try:
        data, summary = PX.apply(ana, _d(), choice)
    except PX.TransferError as e:
        return _j(dict(ok=False, error=str(e)))
    S["px"] = None
    if choice == "new":
        return _j(dict(ok=True, summary=summary, new_data=json.dumps(data, ensure_ascii=False),
                       name=str(data["profile"].get("name") or ana.get("name") or "Profil")[:60],
                       known=json.dumps(PX.known_add([], R, ok=True), ensure_ascii=False)))
    _install(_load(copy.deepcopy(data)))
    return _j(dict(ok=True, summary=summary, entries=len(_d()["history"]), total=int(_d()["total_xp"]),
                   known=json.dumps(PX.known_add(known, R, ok=True), ensure_ascii=False)))


# --------------------------------------------------------------------------------------
#  v3.0 BETA - WARSTWA RPG (postać, ekwipunek, kolekcja, handlarz). Wzory i stałe: fitrpg_rpg_*.py - tutaj tylko
#  zamiana na JSON dla interfejsu. Statystyki bojowe nie wpływają na XP ani na trening.
# --------------------------------------------------------------------------------------
def _rpg():
    return RS.ensure(_d())


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.7 - WYDAJNOŚĆ (specyfikacja wybranych funkcji, rozdz. 2.4-2.5)
#  Pamięć podręczna tylko w RAM (nie trafia do danych profilu). Klucz = wersja stanu RPG (RS.version: id i uid profilu,
#  liczba i ostatnie zdarzenie, licznik zmian touch) + - gdzie trzeba - wersja historii treningów (drzewko). Każda
#  mutacja (zdarzenie, wyposażenie, cel, pet, łączenie, cofnięcie) zmienia wersję, więc stare wyniki nie są używane.
#  Zmiana filtra, wyszukiwania, przewijanie i otwarcie karty niczego nie unieważniają.
# --------------------------------------------------------------------------------------
_MEMO = {}
_MEMO_MAX = 24                                           # LRU: kilka list i statystyk, także dla 2-3 profili


def _memo(key, fn):
    if key in _MEMO:
        v = _MEMO.pop(key)
        _MEMO[key] = v
        return v
    v = fn()
    while len(_MEMO) >= _MEMO_MAX:
        _MEMO.pop(next(iter(_MEMO)))
    _MEMO[key] = v
    return v


def _hist_ver():
    """Wersja historii treningów (drzewko liczy premie z historii) - bez przeglądania całej historii."""
    d = _d()
    h = d.get("history") or []
    return (len(h), h[-1].get("eid") if h else "", round(float(d.get("total_xp", 0) or 0), 3))


def _char(r):
    """Statystyki postaci (RI.char_stats z petem i drzewkiem) - liczone raz na wersję stanu i historii."""
    def build():
        st = RS.state(r)
        tree = RT.state(_d(), r)["bonus"]
        return RI.char_stats(RS.equipped_map(r), RP.stat_pet(st), tree), tree
    return _memo(("char", RS.version(r), _hist_ver()), build)


def _norm(s):
    """Jak norm() w app.js: małe litery, ł -> l, bez znaków diakrytycznych (wyszukiwanie po polsku bez ogonków)."""
    s = str(s or "").lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _qinfo(q):
    q = int(q)
    return dict(q=q, qname=RB.QUALITY_NAMES[q], qcolor=RB.QUALITY_COLOR[q], qsym=RB.QUALITY_SYMBOL[q])


def _inv_entry_item(it, slot_of):
    d = RI.DEFS[it["def"]]
    e = dict(key=it["iid"], kind="item", def_id=d["id"], name=d["name"], cat=d["category"], lvl=it.get("lvl", 0),
             ench=len(it.get("ench", [])), equipped=slot_of.get(it["iid"], ""), value=RE.item_sell_value(it),
             fits=RI.slots_for(d), **_qinfo(it["q"]))
    if it.get("egg"):
        eg = it["egg"]
        e["egg"] = dict(goal=RE.egg_goal_text(eg["goal"], eg["target"]), target=eg["target"],
                        progress=round(it.get("eggProgress", 0), 1), ready=RP.egg_ready(it))
    if it.get("scroll"):                                 # v3.0 Beta 1.2: Magiczny Zwój - zaklęcie w nazwie
        sc = it["scroll"]
        e["scroll"] = dict(text=RI.enchant_text(sc), neg=float(sc["v"]) < 0, e=sc["e"])
        e["name"] = f"{d['name']}: {RI.enchant_text(sc)}"
    if d["id"] == RC.CHEST:                              # v3.0 Beta 1.3: skrzynia - nazwa wg jakości, nie do sprzedania
        e["name"], e["chest"] = RB.CHEST_NAMES[int(it["q"])], True
    if d.get("nosell"):
        e["nosell"] = True
    if it.get("dev"):
        e["dev"] = True
    if d.get("legacy"):                                  # v3.0 Beta 1.6: archiwalne wyposażenie (nie wypada już z łupu)
        e["legacy"] = True
    r = _d().get("rpg") or {}
    if it["iid"] == (r.get("target") or {}).get("iid"):
        e["target"] = True                               # v3.0 Beta 1.6: cel ulepszania
    m = (r.get("itemMeta") or {}).get(it["iid"])         # v3.0 Beta 1.8: ulubiony / zablokowany
    if m:
        if m.get("f"):
            e["fav"] = True
        if m.get("l"):
            e["lock"] = True
    return e


def _inventory(st):
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    out = [_inv_entry_item(it, slot_of) for it in RS.owned_items(st).values()]
    for (did, q), n in RS.stacks(st).items():
        d = RI.DEFS[did]
        out.append(dict(key=f"{did}|{q}", kind="stack", def_id=did, name=d["name"], cat=d["category"], n=n,
                        group=d.get("group", ""), value=RI.sell_value(did, q), legacy=bool(d.get("legacy")), **_qinfo(q)))
    order = {c: i for i, c in enumerate(("weapon", "offhand", "armor", "jewelry", "special", "material", "treasure"))}
    out.sort(key=lambda e: (order.get(e["cat"], 9), -e["q"], e["name"]))
    return out


def _equipped_defs(st):
    return {slot: RI.DEFS[st["items"][iid]["def"]] for slot, iid in st["equipment"].items() if iid in st["items"]}


def _look(r, st):
    """Beta 1.9: (wygląd do rysowania - tylko odblokowane opcje, {slot: definicja wyglądu z transmogu}). Raz na wersję
    stanu (odkrycia zmieniają się tylko ze zdarzeniami)."""
    return _memo(("look", RS.version(r)), lambda: (RST.effective_cos(r, st), RST.appearance(r, st)))


def _smith_items(r, st):
    """Lista kowala: wyposażenie z następnym krokiem. Beta 1.7: stosy surowców liczone raz dla całej listy (wcześniej
    dwa razy na każdy przedmiot - przy 3000 przedmiotach ok. 0,3 s w CPythonie)."""
    stk = RK.stocks(st)
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    items = []
    for it in RS.owned_items(st).values():
        if not RI.is_equipment(RI.DEFS[it["def"]]):
            continue
        p = RK.item_plan(r, it["iid"], stk)
        items.append(dict(_inv_entry_item(it, slot_of), action=_smith_label(p), can=p["ok"], max=p.get("kind") == "max"))
    items.sort(key=lambda e: (not e.get("target"), not e["equipped"], not e["can"], e["max"], -e["q"], -e["lvl"], e["name"]))
    return items


def _list_all(kind):
    """Pełna, posortowana lista danego rodzaju - raz na wersję stanu: "inv" (ekwipunek), "sell" (do sprzedaży u
    handlarza: bez skrzyń), "smith" (wyposażenie u kowala)."""
    r = _rpg()

    def build():
        st = RS.state(r)
        if kind == "ench":                               # Beta 1.8: zaklinacz - wyposażenie z zaklęciami
            slot_of = {iid: s for s, iid in st["equipment"].items()}
            rows = [_ench_entry(it, slot_of) for it in RS.owned_items(st).values()
                    if not it.get("scroll") and RI.enchantable(RI.DEFS[it["def"]])]
            rows.sort(key=lambda e: (not e["equipped"], -e["q"], -e["ench"], e["name"]))
        elif kind == "craft":                            # Beta 1.9 (P2): odblokowane receptury wyposażenia
            stk = RK.stocks(st)
            rows = []
            for d in RI.DEFS.values():
                if not RI.is_equipment(d) or not RCR.craftable(d, st)[0]:   # Beta 1.13: schemat albo odkrycie
                    continue
                p = RCR.craft_plan(r, d["id"], stk, st)
                rows.append(dict(key=d["id"], def_id=d["id"], name=d["name"], cat=d["category"], fits=RI.slots_for(d),
                                 can=p["can"], coins=p["coins"], value=p["coins"], **_qinfo(RB.CRAFT_MAT_Q)))
            rows.sort(key=lambda e: (not e["can"], e["name"]))
        elif kind == "dism":                             # Beta 1.9 (P2): wyposażenie do rozłożenia
            slot_of = {iid: s for s, iid in st["equipment"].items()}
            rows = []
            for it in RS.owned_items(st).values():
                d = RI.DEFS[it["def"]]
                if not RI.is_equipment(d) or d.get("nosell"):
                    continue
                e = _inv_entry_item(it, slot_of)
                e["dm_n"] = sum(n for *_, n in RI.dismantle_out(d["id"], it["q"]))
                rows.append(e)
            rows.sort(key=lambda e: (bool(e["equipped"]), bool(e.get("lock")), e["q"], e["name"]))
        else:
            rows = _smith_items(r, st) if kind == "smith" else _inventory(st)
        if kind == "sell":
            rows = [e for e in rows if not e.get("nosell")]
        for e in rows:                                   # Beta 1.8: szukanie po nazwie i typie (miecz, hełm, pierścień…)
            e["_s"] = _norm(e["name"] + " " + _def_head(RI.DEFS[e["def_id"]]))
        return rows
    return _memo(("list", kind, RS.version(r)), build)


_EQUIP_CATS = ("weapon", "armor", "offhand", "jewelry")
_SORTS = {                                               # Beta 1.8: sortowanie list (Handlarz i inne)
    "name": lambda e: (e["_s"], -e["q"]), "q": lambda e: (-e["q"], e["_s"]),
    "value_desc": lambda e: (-e.get("value", 0), e["_s"]), "value_asc": lambda e: (e.get("value", 0), e["_s"]),
    "n": lambda e: (-(e.get("n") or 1), e["_s"]),
}


def _keep(e, cat, slot, flt):
    if slot:
        if slot not in (e.get("fits") or []):
            return False
    elif cat == "fav":                                   # Beta 1.8: ulubione
        if not e.get("fav"):
            return False
    elif cat == "equip":                                 # Beta 1.8: całe wyposażenie (filtr Handlarza)
        if e["cat"] not in _EQUIP_CATS:
            return False
    elif cat and e["cat"] != cat:
        return False
    if flt == "ready":                                   # Beta 1.8: filtry Kowala
        return bool(e.get("can"))
    if flt == "eq":
        return bool(e.get("equipped"))
    if flt == "uneq":
        return not e.get("equipped")
    if flt == "free":                                    # Beta 1.9: rozkładanie - niezałożone i bez kłódki
        return not e.get("equipped") and not e.get("lock")
    return True


def rpg_list(kind, query_json="", offset=0, limit=60):
    """Beta 1.7: lista porcjami (wirtualizacja w rpg.js) - filtr {cat, slot, text, f, sort}, wynik {total, offset,
    rows}. Filtrowanie, wyszukiwanie i sortowanie po stronie Pythona na zapamiętanej liście; do JavaScriptu trafia
    tylko widoczny fragment. Beta 1.8: cat "fav" (ulubione) i "equip" (wyposażenie), f = ready / eq / uneq (Kowal),
    sort = name / q / value_desc / value_asc / n; filtr "keys" - tylko te klucze (podsumowanie zaznaczenia).
    Beta 1.13: rodzaj "cdg" - własne dungeony (rpg_cdg_list)."""
    if kind == "cdg":
        return rpg_cdg_list(query_json, offset, limit)
    q = json.loads(query_json or "{}")
    r = _rpg()
    rows = _list_all(kind)
    cat, slot, ws = q.get("cat") or "", q.get("slot") or "", tuple(_norm(q.get("text")).split())
    flt, sort = q.get("f") or "", q.get("sort") or ""
    if cat or slot or ws or flt or sort in _SORTS:
        base = rows

        def build():
            out = [e for e in base if _keep(e, cat, slot, flt) and all(w in e["_s"] for w in ws)]
            if sort in _SORTS:
                out.sort(key=_SORTS[sort])
            return out
        rows = _memo(("flt", kind, RS.version(r), cat, slot, ws, flt, sort), build)
    o, n = max(0, int(offset or 0)), max(1, min(500, int(limit or 60)))
    return _j(dict(total=len(rows), offset=o, rows=[{k: v for k, v in e.items() if k != "_s"} for e in rows[o:o + n]]))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.8 - ULUBIONE / BLOKADA, SPRZEDAŻ ZBIORCZA (specyfikacja wybranych funkcji, rozdz. 4 i 8)
# --------------------------------------------------------------------------------------
def rpg_meta_set(iid, field, value):
    """Gwiazdka (fav) albo kłódka (lock) egzemplarza - bez zdarzenia w dzienniku (mała mapa itemMeta)."""
    r = _rpg()
    ok, why = RS.set_meta(r, str(iid), str(field), bool(value))
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=why, **RS.meta(r, str(iid))))


def rpg_sell_batch_plan(entries_json):
    """Podsumowanie zaznaczenia (kwota liczy Python) - bez sprzedaży."""
    ok, res, total = RE.sell_batch_plan(_rpg(), json.loads(entries_json or "[]"))
    return _j(dict(ok=ok, error=None if ok else res, total=total, n=len(res) if ok else 0))


def rpg_sell_batch(entries_json, token):
    """Sprzedaż zaznaczonych pozycji jednym zdarzeniem - wszystko albo nic (token = podwójne dotknięcie nic nie zmienia)."""
    r = _rpg()
    ok, res = RE.sell_batch(r, json.loads(entries_json or "[]"), token)
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:                              # zapis nieudany - sprzedaż wycofana
        RK.rollback(r, res["id"])
        return _j(dict(ok=False, error=f"Nie udało się zapisać danych - sprzedaż anulowana ({e})."))
    n = len(res["batch"])
    return _j(dict(ok=True, coins=res["coins"], n=n,
                   text=f"Sprzedano {n} {RE.plural(n, 'pozycję', 'pozycje', 'pozycji')} za {RE.monet(res['coins'])}."))


def rpg_meta():
    """Stałe do wyświetlania (kolory i symbole jakości) - z balansu, nie z interfejsu."""
    return _j(dict(qualities=[_qinfo(q) for q in RB.QUALITIES]))


def rpg_state():
    """Ekran postaci (makieta 1-14): wyposażenie w 10 slotach, postać (warstwy), statystyki, ekwipunek, waluta."""
    r = _rpg()
    st = RS.state(r)
    eq = RS.equipped_map(r)
    cs = _char(r)[0]                                     # Beta 1.7: z pamięci podręcznej
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    slots = {}
    for s in RB.SLOTS:
        it = eq.get(s)
        slots[s] = _inv_entry_item(it, slot_of) if it else None
    lock = RS.two_handed_lock(r)
    ap = RP.active(st)
    cos, look = _look(r, st)                             # Beta 1.9: odblokowany wygląd i transmog (tylko rysunek)
    return _j(dict(coins=st["coins"], crystals=st["crystals"], activated=r.get("activatedAt", ""), flags=r.get("flags", {}),
                   pet=_pet_entry(ap, st) if ap else None,
                   pets_n=sum(1 for p in st["pets"].values() if p["state"] == "ok"),
                   eggs_ready=sum(1 for it in RS.owned_items(st).values() if RP.egg_ready(it)),
                   cosmetics=cos, transmog={s: d["name"] for s, d in look.items()},
                   slots=slots, slot_names=RB.SLOT_NAMES, lock2h=lock,
                   stats=RI.panel_rows(cs["final"], _duel_block(r)), cp=int(round(cs["final"]["cp"])), effects=cs["effects"],
                   character=RG.character(cos, _equipped_defs(st), look),
                   inv_total=len(_list_all("inv")),     # Beta 1.7: sam ekwipunek porcjami - rpg_list("inv", …)
                   conflicts=r.get("conflicts", []) + [
                       dict(src=c["src"], why=c["why"], text="cofnięcie nagrody z drugiego telefonu nie zostało wykonane, "
                                                             "bo " + c["why"]) for c in st.get("reverse_conflicts", [])],
                   cats=[[k, v] for k, v in RI.CATEGORY_NAMES.items()]))


def _pet_icon(def_id):
    """v3.0 Beta 1.4: pet jako ikona (lista [[punkty], kolor]) - id „pet_P01” … „pet_P09”."""
    return [[x["p"], x["c"]] for x in RG.pet_icon(def_id[4:])["parts"]]


def rpg_icons(ids_json):
    """Geometria ikon low-poly (pole 64 x 64) dla listy definicji - JavaScript buduje z niej SVG i zapamiętuje."""
    out = {}
    for i in dict.fromkeys(json.loads(ids_json or "[]")):          # Beta 1.7: bez powtórzeń; błąd jednej ikony
        try:                                                       # nie blokuje pozostałych (pusta ikona)
            if i in RI.DEFS:
                out[i] = RG.icon(i)
            elif str(i).startswith("pet_") and i[4:] in RB.PET_BONUS:
                out[i] = _pet_icon(i)
        except Exception:
            out[i] = []
    return _j(out)


def rpg_icons_all():
    """v3.0 Beta 1.0.1: wszystkie ikony naraz (ok. 0,3 MB, raz na uruchomienie) - przewijanie Kolekcji i ekwipunku nie
    wywołuje już Pythona dla każdej nowej ikony. Od Bety 1.4 także 9 petów."""
    out = {i: RG.icon(i) for i in RI.DEFS}
    out.update({"pet_" + sp: _pet_icon("pet_" + sp) for sp in RB.PET_SPECIES})
    return _j(out)


def _set_info(d, eq_counts):
    s = RI.SETS.get(d.get("set"))
    if not s:
        return None
    n = eq_counts.get(s["id"], 0)
    fmt = lambda L: ", ".join(f"{RI.stat_label(k) if k not in RB.STAT_GROUPS else {'resElem': 'Odporność na żywioły', 'resAll': 'Wszystkie odporności'}.get(k, k)} {RI.fmt_stat(k, v)}" for k, v in L)   # noqa: E731
    return dict(name=s["name"], arch=RB.ARCHETYPES[s["arch"]]["name"], have=n,
                tiers=[dict(n=2, text=fmt(s["b2"]), on=n >= 2), dict(n=4, text=fmt(s["b4"]), on=n >= 4),
                       dict(n=5, text=f"{s['b5']['name']}: {s['b5']['text']}", on=n >= 5)],
                flaw=fmt(s["flaw"]) if s["flaw"] else ("−4 pancerza bazowego na całym zestawie" if s["armorAdj"] else ""),
                flaw_on=n >= RB.SET_FLAW_FROM, pieces=[RI.DEFS[p]["name"] for p in s["pieces"]])


def _def_head(d):
    sub = {"weapon": lambda: f"{d['clsName']} · {'dwuręczna' if d['hands'] == 2 else 'jednoręczna'}" + (" · dystansowa" if d.get("ranged") else ""),
           "armor": lambda: f"{RB.SLOT_NAMES[d['slot']]} · zbroja {RB.ARCHETYPES[d['arch']]['name'].lower()}",
           "offhand": lambda: "Tarcza · lewa ręka" if d["cls"] == "shield" else "Katalizator · lewa ręka",
           "jewelry": lambda: "Naszyjnik" if d["slot"] == "neck" else "Pierścień",
           "material": lambda: "Surowiec · " + {"metal": "metal", "gem": "kamień / kryształ", "bio": "materiał zwierzęcy",
                                                "bone": "kość", "textile": "tkanina / nić", "wood": "drewno / roślina",
                                                "stone": "kamień / budulec", "alchemy": "materiał alchemiczny",
                                                "special": "specjalny"}.get(d.get("group"), ""),
           "treasure": lambda: "Skarb - do sprzedaży u handlarza",
           "special": lambda: "Przedmiot specjalny"}
    return sub.get(d["category"], lambda: "")()


def _compare(r, iid, slot):
    """Różnica statystyk postaci po założeniu egzemplarza w slocie (rozdz. 2.3: porównanie przed założeniem)."""
    st = RS.state(r)
    it = st["items"].get(iid)
    if not it:
        return []
    cur = RS.equipped_map(r)
    new = {k: v for k, v in cur.items() if v["iid"] != iid}
    new[slot] = it
    d = RI.DEFS[it["def"]]
    if slot == "mainHand" and d.get("hands") == 2:
        new.pop("offHand", None)
    cs, tree = _char(r)                                  # Beta 1.7: obecne statystyki z pamięci podręcznej
    a, b = cs["final"], RI.char_stats(new, RP.stat_pet(st), tree)["final"]     # z petem i drzewkiem po obu stronach
    return _delta_rows(a, b)


def _delta_rows(a, b):
    """Różnice statystyk końcowych a -> b (porównanie przy zakładaniu, rekomendator, buildy)."""
    rows = []
    for k, lab, kind in (("dps", "DPS", "n"), ("hp", "Punkty życia", "n"), ("armor", "Pancerz", "n"), ("aps", "Szybkość ataku", "a"),
                         ("crit", "Szansa krytyczna", "p"), ("critDmg", "Obrażenia krytyczne", "p"), ("dodge", "Unik", "p"),
                         ("block", "Szansa bloku", "p"), ("blockRed", "Redukcja przy bloku", "p"),
                         ("resPhys", "Odporność fizyczna", "p"), ("resFire", "Odp. na ogień", "p"), ("resIce", "Odp. na lód", "p"),
                         ("resPoison", "Odp. na truciznę", "p"), ("resLight", "Odp. na błyskawice", "p"),
                         ("resMagic", "Odp. na magię", "p"), ("lifesteal", "Kradzież życia", "p"), ("cp", "Moc bojowa", "n")):
        dv = b[k] - a[k]
        if abs(dv) < 1e-6:
            continue
        txt = (f"{dv:+.1f}" if kind == "n" else f"{dv:+.2f}/s" if kind == "a" else f"{dv * 100:+.1f}%").replace("-", "−")
        rows.append(dict(label=lab, text=txt, good=dv > 0))
    return rows


def rpg_item(key):
    """Karta przedmiotu: egzemplarz (iid) albo stos ("def|jakość")."""
    r = _rpg()
    st = RS.state(r)
    if "|" in str(key):
        did, q = str(key).split("|")
        d, q = RI.DEFS[did], int(q)
        n = RS.stacks(st).get((did, q), 0)
        return _j(dict(ok=True, kind="stack", key=key, def_id=did, name=d["name"], desc=d["desc"], head=_def_head(d), n=n,
                       value=RI.sell_value(did, q), total=RI.sell_value(did, q) * n, legacy=bool(d.get("legacy")),
                       alias=RI.alias_text(did), **_qinfo(q)))
    it = st["items"].get(key)
    if not it or it["state"] not in ("inventory", "equipped"):
        return _j(dict(ok=False, error="Nie masz już tego przedmiotu."))
    d = RI.DEFS[it["def"]]
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    eq_counts = {}
    for iid in st["equipment"].values():
        dd = RI.DEFS[st["items"][iid]["def"]]
        if dd.get("set"):
            eq_counts[dd["set"]] = eq_counts.get(dd["set"], 0) + 1
    src = next((h for h in _d()["history"] if h.get("eid") == it.get("src")), None)
    s0 = str(it.get("src", ""))
    origin = (f"{C.entry_name(src)} · {src['date']}" if src else
              "Zakup u handlarza" if s0.startswith("by:") else
              "Zaklinacz - zaklęcie wyciągnięte z przedmiotu" if s0.startswith("en:") else
              "Zakup za kryształy" if s0.startswith("cb:") else
              "Zawartość skrzyni" if s0.startswith("co:") else
              "Wytworzony u kowala" if s0.startswith("cf:") else
              "Tryb developerski" if s0.startswith("dv:") else "nagroda RPG")
    allowed = RI.slots_for(d)
    target = slot_of.get(key) or (allowed[0] if allowed else None)
    if d.get("slot") == "ring" and not slot_of.get(key):
        target = "ring1" if "ring1" not in st["equipment"] else ("ring2" if "ring2" not in st["equipment"] else "ring1")
    chest = d["id"] == RC.CHEST
    return _j(dict(ok=True, kind="item", key=key, def_id=d["id"], name=RB.CHEST_NAMES[int(it["q"])] if chest else d["name"],
                   desc=d["desc"], head=_def_head(d), chest=chest, nosell=bool(d.get("nosell")),
                   chest_info=_chest_info(it["q"]) if chest else None,
                   lvl=it.get("lvl", 0), lines=RI.item_lines(d["id"], it["q"], it.get("lvl", 0), it.get("ench", ())),
                   value=RE.item_sell_value(it), equipped=slot_of.get(key, ""), slots=allowed,
                   slot_names={s: RB.SLOT_NAMES[s] for s in allowed}, set=_set_info(d, eq_counts), origin=origin,
                   compare=_compare(r, key, target) if target and not slot_of.get(key) else [],
                   compare_slot=RB.SLOT_NAMES.get(target, "") if target else "",
                   egg=_inv_entry_item(it, slot_of).get("egg"), equipable=bool(allowed),
                   enchantable=RI.enchantable(d), scroll=_scroll_info(it), legacy=bool(d.get("legacy")),
                   is_target=key == (r.get("target") or {}).get("iid"), wish=d["id"] in RE.wish_ids(r),
                   can_wish=RI.is_equipment(d) and bool(d.get("active")), meta=RS.meta(r, key),       # Beta 1.8
                   builds=RBD.plan_matches(r, d["id"]), **_qinfo(it["q"])))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.6 - CEL ULEPSZANIA I LISTA POSZUKIWANYCH (rebalans, rozdz. 3.3-3.4, 4.3)
# --------------------------------------------------------------------------------------
def rpg_target(iid=""):
    """Ustawienie (iid) albo zdjęcie ("") celu ulepszania - surowce z łupu częściej uzupełniają jego braki."""
    r = _rpg()
    ok, why = RE.set_target(r, iid or None)
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=why))


def rpg_wish(def_id):
    """Dodanie / usunięcie definicji z listy poszukiwanych (maks. 3)."""
    r = _rpg()
    ok, res = RE.toggle_wish(r, def_id)
    if not ok:
        return _j(dict(ok=False, error=res))
    S["store"].save()
    return _j(dict(ok=True, on=def_id in res, n=len(res), max=RB.WISHLIST_MAX))


def rpg_hunt():
    """Karta „Poszukiwane i cel ulepszania” (Dungeony, Kowal): lista poszukiwanych bez procentów, cel z brakami."""
    r = _rpg()
    st = RS.state(r)
    ws = RE.wish_status(r)
    wish = [dict(def_id=d, name=RI.DEFS[d]["name"], head=_def_head(RI.DEFS[d]), owned=d in ws["owned"]) for d in ws["ids"]]
    tid = RE.target_iid(st, r)
    target = None
    if tid:
        it = st["items"][tid]
        plan = RK.item_plan(r, tid)
        target = dict(key=tid, def_id=it["def"], name=RI.DEFS[it["def"]]["name"], lvl=it.get("lvl", 0),
                      ench=len(it.get("ench", [])), kind=plan.get("kind"), ok=plan.get("ok", False),
                      missing=[f"{RI.DEFS[x['def_id']]['name']} ×{x['need'] - x['have']} ({RB.QUALITY_NAMES[x['q']]})"
                               for x in plan.get("lines", []) if not x["ok"]], **_qinfo(it["q"]))
    return _j(dict(wish=wish, max=ws["max"], hint=ws["hint"], target=target))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.8 - REKOMENDATOR ZESTAWU I BUILDY (specyfikacja wybranych funkcji, rozdz. 3 i 6). Logika: fitrpg_rpg_builds
# --------------------------------------------------------------------------------------
def _pet_tree(r):
    return RP.stat_pet(RS.state(r)), _char(r)[1]


def _slot_item(st, iid, slot_of):
    it = st["items"].get(iid) if iid else None
    return _inv_entry_item(it, slot_of) if it else None


def _set_counts(st, slots):
    c = {}
    for s in RB.ARMOR_SLOTS:
        it = st["items"].get(slots.get(s)) if slots.get(s) else None
        sid = RI.DEFS[it["def"]].get("set") if it else None
        if sid:
            c[sid] = c.get(sid, 0) + 1
    return c


def rpg_reco(mode="cp"):
    """„Znajdź najlepszy zestaw” - tylko po kliknięciu; wynik zapamiętany do zmiany danych (wersja stanu, historia
    - drzewko, tryb). Zwraca obecną i rekomendowaną Moc bojową, zmienione sloty, różnice statystyk i krótkie powody.
    Nic nie zakłada."""
    r = _rpg()
    mode = mode if mode in RBD.MODES else "cp"

    def build():
        pet, tree = _pet_tree(r)
        return RBD.recommend(r, mode, pet, tree)
    res = _memo(("reco", RS.version(r), _hist_ver(), mode), build)
    st = RS.state(r)
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    a, b = res["cur"]["cs"]["final"], res["best"]["cs"]["final"]
    changes = []
    for s, old, new in res["changes"]:
        changes.append(dict(slot=s, slot_name=RB.SLOT_NAMES[s], old=_slot_item(st, old, slot_of),
                            new=_slot_item(st, new, slot_of), locked=bool(new and RS.is_locked(r, new))))
    why = []
    ca, cb = _set_counts(st, dict(st["equipment"])), _set_counts(st, res["best"]["slots"])
    for sid, n in cb.items():
        for k in (5, 4, 2):
            if n >= k > ca.get(sid, 0):
                why.append(f"{RI.SETS[sid]['name']}: aktywuje premię {k}/5")
                break
    for row in _delta_rows(a, b)[:4]:
        if row["label"] != "Moc bojowa":
            why.append(f"{row['label']} {row['text']}")
    return _j(dict(mode=mode, modes=RBD.MODES, cur_cp=int(round(a["cp"])), best_cp=int(round(b["cp"])),
                   better=res["best"]["score"] > res["cur"]["score"] + 1e-9, changes=changes, rows=_delta_rows(a, b),
                   why=why, slots=res["best"]["slots"],
                   note="Tryb Obrażenia i Przeżywalność porównuje zestawy wewnętrzną oceną (DPS z krytykami / "
                        "efektywne HP) - to nie są statystyki postaci." if mode != "cp" else ""))


def rpg_reco_apply(slots_json):
    """Założenie zestawu z rekomendacji albo buildu - po potwierdzeniu; egzemplarze sprawdzane jeszcze raz."""
    r = _rpg()
    ok, why = RBD.apply_set(r, json.loads(slots_json or "{}"))
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=why))


def _plan_slot_view(p):
    if not p:
        return None
    d = RI.DEFS[p["def_id"]]
    path = p.get("path")
    cost = None
    if path:
        cost = dict(mats=[f"{RI.DEFS['mat_' + m]['name']} ×{n} ({RB.QUALITY_NAMES[q]})" for (m, q), n in sorted(path["mats"].items())],
                    uranit=path["uranit"], coins=path["coins"])
    return dict(p, name=d["name"], path=None, cost=cost, tq=_qinfo(p["q"]), set=d.get("set"))


def rpg_builds():
    """Ekran Buildy: zapisane (egzemplarze) i planowane (definicje z docelową jakością i poziomem)."""
    r = _rpg()
    st = RS.state(r)
    pet, tree = _pet_tree(r)
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    out = []
    for bid, b in RBD.builds(r):
        x = dict(id=bid, kind=b.get("kind"), name=b.get("name", ""), note=b.get("note", ""), fav=bool(b.get("fav")))
        if b.get("kind") == "saved":
            v = RBD.saved_view(r, b, pet, tree)
            x.update(cp=int(round(v["cp"])), worn=v["worn"], missing=[RB.SLOT_NAMES[s] for s in v["missing"]],
                     slots={s: (_slot_item(st, i["iid"], slot_of) if i["ok"] else (dict(missing=True) if i["iid"] else None))
                            for s, i in v["slots"].items()},
                     pet=RP.INFO[st["pets"][b["pet"]]["species"]]["name"] if b.get("pet") in st["pets"] else None)
        else:
            v = RBD.plan_view(r, b, pet, tree)
            x.update(cp_est=int(round(v["cp_est"])), slots={s: _plan_slot_view(p) for s, p in v["slots"].items()},
                     done=sum(1 for p in v["slots"].values() if p and p["done"]),
                     total=sum(1 for p in v["slots"].values() if p))
        out.append(x)
    return _j(dict(builds=out, max=RB.BUILDS_MAX, cur_cp=int(round(_char(r)[0]["final"]["cp"])), slot_names=RB.SLOT_NAMES,
                   name_max=RB.BUILD_NAME_MAX, note_max=RB.BUILD_NOTE_MAX))


def _build_result(ok, res):
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=None if ok else res, id=res if ok and isinstance(res, str) else None))


def rpg_build_save(name, note="", bid=""):
    return _build_result(*RBD.save_current(_rpg(), name, note, bid or None))


def rpg_build_plan_new(name, note=""):
    return _build_result(*RBD.new_plan(_rpg(), name, note))


def rpg_build_edit(bid, name=None, note=None, fav=None):
    return _build_result(*RBD.edit(_rpg(), bid, name, note, None if fav is None else bool(fav)))


def rpg_build_delete(bid):
    return _build_result(*RBD.delete(_rpg(), bid))


def rpg_build_slot(bid, slot, def_id="", q=1, lvl=0):
    return _build_result(*RBD.plan_slot(_rpg(), bid, slot, def_id or None, int(q), int(lvl)))


def rpg_build_equip(bid, partial=False):
    """Załóż zapisany build - brak egzemplarza: {ok: False, missing: [...]} (interfejs pyta o założenie dostępnych)."""
    r = _rpg()
    ok, res = RBD.equip_saved(r, bid, bool(partial))
    if not ok and res == "missing":
        b = (r.get("builds") or {}).get(bid) or {}
        v = RBD.saved_view(r, b)
        return _j(dict(ok=False, missing=[RB.SLOT_NAMES[s] for s in v["missing"]]))
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=None if ok else res))


def rpg_build_defs(slot, text=""):
    """Wybór definicji do slotu planowanego buildu: aktywne i odkryte archiwalne, wyszukiwanie po nazwie."""
    r = _rpg()
    disc = RS.state(r)["discovered"]
    ws = _norm(text).split()
    out = []
    for d in RI.DEFS.values():
        if not RI.is_equipment(d) or slot not in RI.slots_for(d) or not RS.in_collection(d, disc):
            continue
        if ws and not all(w in _norm(d["name"]) for w in ws):
            continue
        out.append(dict(def_id=d["id"], name=d["name"], head=_def_head(d), found=any((d["id"], q) in disc for q in d["qualities"]),
                        legacy=bool(d.get("legacy"))))
    out.sort(key=lambda x: (not x["found"], x["legacy"], x["name"]))
    return _j(dict(slot=slot, slot_name=RB.SLOT_NAMES.get(slot, slot), items=out[:200], total=len(out)))


def _scroll_info(it):
    """Opis Magicznego Zwoju: zaklęcie (ze znakiem), jakość i nazwa przedmiotu źródłowego, pasujące rodzaje wyposażenia."""
    sc = it.get("scroll")
    if not sc:
        return None
    kinds = [n for k, n in (("weapon", "broń"), ("helm", "hełmy"), ("chest", "napierśniki"), ("gloves", "rękawice"),
                            ("legs", "nogawice"), ("boots", "buty"), ("shield", "tarcze"), ("catalyst", "katalizatory"),
                            ("neck", "naszyjniki"), ("ring", "pierścienie")) if sc["e"] in RB.ENCHANT_POOLS.get(k, [])]
    return dict(text=RI.enchant_text(sc), neg=float(sc["v"]) < 0, src=RI.DEFS.get(sc.get("srcDef"), {}).get("name", ""),
                fits=", ".join(kinds), qmax=f"{RB.QUALITY_SYMBOL[int(it['q'])]} ({RB.QUALITY_NAMES[int(it['q'])]})")


def rpg_equip(iid, slot=""):
    ok, res = RS.equip(_rpg(), iid, slot or None)
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=None if ok else res, slot=res if ok else None))


def rpg_unequip(slot):
    RS.unequip(_rpg(), slot)
    S["store"].save()
    return _j(dict(ok=True))


def rpg_sources():
    """„Skąd pochodzą statystyki?” - wkład każdego źródła (przedmioty, profil zbroi, zestawy, aktywny pet) i capy."""
    r = _rpg()
    cs = _char(r)[0]
    src = []
    for s in cs["sources"]:
        stats = []
        for k, v in s["stats"].items():
            if k == "dmg":
                stats.append(f"Obrażenia broni {RI.fmt_num(v, 1)}")
            elif k == "apsBase":
                stats.append(f"Szybkość bazowa {v:.2f}/s")
            elif k in ("armor", "hp"):
                stats.append(f"{'Pancerz' if k == 'armor' else 'Punkty życia'} +{RI.fmt_num(v, 1)}")
            elif k in ("block", "blockRed"):
                stats.append(f"{'Szansa bloku' if k == 'block' else 'Skuteczność bloku'} {RI.fmt_num(v * 100, 1)}%")
            else:
                stats.append(f"{RI.stat_label(k)} {RI.fmt_stat(k, v)}")
        src.append(dict(src=s["src"], name=s["name"], q=s.get("q"), stats=stats))
    capped = [f"{RI.stat_label(k)}: {RI.fmt_num(a * 100, 1)}% → limit {RI.fmt_num(b * 100, 1)}%" for k, (a, b) in cs["capped"].items()]
    specials = [f"{RI.stat_label(k)} {RI.fmt_stat(k, v)}" for k, v in sorted(cs["specials"].items())]
    return _j(dict(sources=src, capped=capped, specials=specials, effects=cs["effects"],
                   base=f"Postać bez wyposażenia: {RI.fmt_num(RB.BASE_CHAR['hp'], 0)} HP (resztę HP daje zbroja), szansa "
                        f"krytyczna 5%, obrażenia krytyczne 150%, pięści 4 obrażeń, 1 atak/s. Premie dają też aktywny pet "
                        f"i aktywne umiejętności z drzewka."))


def _duel_block(r):
    """Beta 1.13 (H): osobny wiersz „blok w pojedynku”. Beta 1.16: blok w pojedynku = blok z panelu - brak wiersza."""
    return None


def rpg_stat_info(key):
    return _j(dict(text=RI.STAT_INFO.get(key, "")))


def rpg_cosmetic(vals_json):
    """Zapis wyglądu postaci. Beta 1.9: opcje z Kolekcji tylko po odblokowaniu (sprawdza rdzeń, nie interfejs)."""
    r = _rpg()
    ok, why = RST.set_cos(r, json.loads(vals_json or "{}"))
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=why))


def rpg_cosmetic_options():
    """Opcje wyglądu; Beta 1.9: tło i ramka podglądu oraz blokady opcji z Kolekcji ({pole: {indeks: wymaganie}})."""
    r = _rpg()
    done = RST.done_ids(r)
    locks = {}
    for (k, i) in RST.LOCKS:
        if not RST.is_unlocked(k, i, done):
            locks.setdefault(k, {})[str(i)] = RST.lock_label(k, i)
    names = {f"{k}:{i}": RST.reward_label(k, i) for (k, i) in RST.LOCKS}
    return _j(dict(skin=RB.SKIN_TONES, hairColor=RB.HAIR_COLORS, hair=RB.HAIR_STYLES, outfit=RB.OUTFITS, accent=RB.ACCENTS,
                   bg=RB.HERO_BACKGROUNDS, frame=RB.HERO_FRAMES, locks=locks, names=names,
                   defaults=RST.DEFAULTS, current=RST.effective_cos(r, None, done)))


def rpg_preview(cos_json):
    """Postać z podanym wyglądem i obecnym wyposażeniem (podgląd w personalizacji, bez zapisu). Beta 1.9: z transmogiem."""
    r = _rpg()
    st = RS.state(r)
    cos = dict(_look(r, st)[0], **json.loads(cos_json or "{}"))
    return _j(RG.character(cos, _equipped_defs(st), _look(r, st)[1]))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.9 (P2) - TRANSMOG (specyfikacja wybranych funkcji, rozdz. 11). Tylko rysunek postaci - statystyki, Moc
#  bojowa, zestawy i sloty wyposażenia liczy się zawsze z prawdziwych przedmiotów. Logika: fitrpg_rpg_style.py.
# --------------------------------------------------------------------------------------
def rpg_transmog():
    r = _rpg()
    st = RS.state(r)
    real, look = _equipped_defs(st), _look(r, st)[1]
    eq = RS.equipped_map(r)
    rows = []
    for s in RB.TRANSMOG_SLOTS:
        it = eq.get(s)
        rows.append(dict(slot=s, slot_name=RB.SLOT_NAMES[s],
                         real=dict(def_id=it["def"], name=real[s]["name"], lvl=it.get("lvl", 0), **_qinfo(it["q"])) if it else None,
                         look=dict(def_id=look[s]["id"], name=look[s]["name"]) if s in look else None))
    return _j(dict(rows=rows))


def rpg_transmog_options(slot, text=""):
    r = _rpg()
    real, opts = RST.options(r, str(slot), text)
    return _j(dict(slot=slot, slot_name=RB.SLOT_NAMES.get(slot, slot), real=real["name"] if real else None,
                   items=[dict(def_id=d["id"], name=d["name"], head=_def_head(d), legacy=bool(d.get("legacy")),
                               q=max(q for q in d["qualities"] if (d["id"], q) in RS.state(r)["discovered"]))
                          for d in opts[:200]], total=len(opts)))


def rpg_transmog_set(slot, def_id=""):
    r = _rpg()
    ok, why = RST.set_look(r, str(slot), str(def_id or ""))
    if ok:
        S["store"].save()
    return _j(dict(ok=ok, error=why))


def rpg_transmog_clear():
    r = _rpg()
    RST.clear_all(r)
    S["store"].save()
    return _j(dict(ok=True))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.9 (P2) - NAGRODY KOLEKCJI (rozdz. 12): kamienie milowe z odkryć, nagrody tylko kosmetyczne
# --------------------------------------------------------------------------------------
def rpg_col_milestones():
    r = _rpg()
    ms, p = RST.milestones(r)
    return _j(dict(items=ms, progress=p))


def rpg_col_new():
    return _j(dict(items=RST.new_unlocks(_rpg())))


def rpg_col_seen(ids_json):
    r = _rpg()
    RST.mark_seen(r, json.loads(ids_json or "[]"))
    S["store"].save()
    return _j(dict(ok=True))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.9 (P2) - WYTWARZANIE I ROZKŁADANIE (rozdz. 5, 10). Logika: fitrpg_rpg_craft.py
# --------------------------------------------------------------------------------------
def rpg_craft_plan(def_id):
    r = _rpg()
    d = RI.DEFS.get(str(def_id))
    if not d:
        return _j(dict(ok=False, error="Nieznany przedmiot."))
    p = RCR.craft_plan(r, d["id"])
    return _j(dict(ok=p["ok"], can=p["can"], why=p.get("why"), def_id=d["id"], name=d["name"], head=_def_head(d),
                   lines=_smith_lines(p), coins=p.get("coins", 0), coins_have=RS.state(r)["coins"],
                   coins_ok=p.get("coins_ok", False), out=_qinfo(RB.CRAFT_MAT_Q), dup=p.get("dup", 0),
                   rows=RI.item_lines(d["id"], RB.CRAFT_MAT_Q, 0)))


def rpg_schematics():
    """Beta 1.13 (F7): schematy kowala - poznane / nieznane / możliwe do wytworzenia, postęp zestawu startowego."""
    r = _rpg()
    st = RS.state(r)
    v = RCR.schematics_view(r, st)
    stk = RK.stocks(st)
    known = set(v["known"])
    rows = []
    for did in v["all"]:
        d = RI.DEFS[did]
        k = did in known
        can = RCR.craft_plan(r, did, stk, st)["can"] if k else False
        rows.append(dict(def_id=did, name=d["name"], head=_def_head(d), known=k, can=can, starter=did in v["pool"],
                         icon=_icon_of(d) if "_icon_of" in globals() else None))
    rows.sort(key=lambda e: (not e["starter"], not e["known"], not e["can"], e["name"]))
    return _j(dict(ok=True, rows=rows, pool_known=v["pool_known"], pool_n=v["pool_n"],
                   pool=[dict(def_id=x, name=RI.DEFS[x]["name"], known=x in known) for x in v["pool"]]))


def rpg_craft_do(def_id, token):
    """Wytworzenie (po potwierdzeniu). Zwraca id zdarzenia - JavaScript wycofa je (rpg_smith_rollback), gdy zapis w
    pamięci telefonu się nie uda."""
    r = _rpg()
    ok, res = RCR.craft(r, str(def_id), token)
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:                              # zapis nieudany - nic nie zostaje zużyte
        RK.rollback(r, res["id"])
        return _j(dict(ok=False, error=f"Nie udało się zapisać danych - wytwarzanie anulowane, nic nie zostało zużyte ({e})."))
    d = RI.DEFS[res["def"]]
    return _j(dict(ok=True, id=res["id"], iid=res["iid"], def_id=d["id"], name=d["name"], lvl=0, **_qinfo(res["q"])))


def rpg_dismantle_plan(iid):
    r = _rpg()
    p = RCR.dismantle_plan(r, str(iid))
    if not p["ok"]:
        return _j(dict(ok=False, error=p["why"]))
    d = RI.DEFS[p["def_id"]]
    return _j(dict(ok=True, iid=p["iid"], def_id=d["id"], name=d["name"], head=_def_head(d), lvl=p["lvl"], ench=p["ench"],
                   out=[dict(def_id=x["def_id"], name=RI.DEFS[x["def_id"]]["name"], n=x["n"], **_qinfo(x["q"]))
                        for x in p["out"]],
                   value=RE.item_sell_value(RS.state(r)["items"][p["iid"]]), **_qinfo(p["q"])))


def rpg_dismantle_do(iid, token):
    r = _rpg()
    ok, res = RCR.dismantle(r, str(iid), token)
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:
        RK.rollback(r, res["id"])
        return _j(dict(ok=False, error=f"Nie udało się zapisać danych - rozkładanie anulowane, przedmiot został ({e})."))
    it = RS.state(r)["items"][res["iid"]]               # rozłożony egzemplarz (do animacji kuźni)
    return _j(dict(ok=True, id=res["id"], def_id=it["def"], q=int(it["q"]),
                   out=[dict(def_id=x["def"], name=RI.DEFS[x["def"]]["name"], n=x["n"], **_qinfo(x["q"])) for x in res["out"]]))


def rpg_flag(name, value=True):
    r = _rpg()
    r.setdefault("flags", {})[str(name)] = bool(value)
    RS.touch(r)
    S["store"].save()
    return _j(dict(ok=True))


def rpg_collection():
    """Kolekcja: wszystkie definicje (szare, dopóki nie zdobyte), postęp odkryć."""
    r = _rpg()
    st = RS.state(r)
    disc = st["discovered"]
    items = []
    wish = set(RE.wish_ids(r))
    for d in RI.DEFS.values():
        if not RS.in_collection(d, disc):                # v3.0 Beta 1.6: archiwum tylko, gdy już odkryte
            continue
        items.append(dict(id=d["id"], name=d["name"], cat=d["category"],
                          sub=d.get("slot") or d.get("group") or "", qs=d["qualities"],
                          found=[q for q in d["qualities"] if (d["id"], q) in disc],
                          legacy=bool(d.get("legacy")), wish=d["id"] in wish))
    for sp in RB.PET_SPECIES:                            # v3.0 Beta 1.4: pety - odkryte przy wykluciu
        items.append(dict(id="pet_" + sp, name=RP.INFO[sp]["name"], cat="pet", sub="", qs=list(RB.QUALITIES),
                          found=[q for q in RB.QUALITIES if (sp, q) in st["pets_found"]]))
    sm = RS.collection_summary(r)
    return _j(dict(items=items, summary=dict(defs=sm["defs"], defs_found=sm["defs_found"], q=sm["q"], q_found=sm["q_found"],
                                              pct=round(sm["pct"], 1),
                                              cats=[dict(cat=k, name=RI.CATEGORY_NAMES.get(k, "Pety"), **v)
                                                    for k, v in sm["cats"].items()]),
                   qualities=[_qinfo(q) for q in RB.QUALITIES]))


def rpg_def(def_id, q=1, lvl=0):
    """Karta w kolekcji: dowolny z 66 stanów (jakość x poziom) bez posiadania przedmiotu - statystyki, cechy, koszty
    ulepszenia u kowala, pula zaklęć z zakresami dla jakości, bonusy zestawu, opis."""
    d = RI.DEFS[def_id]
    q = int(q) if int(q) in d["qualities"] else d["qualities"][0]
    lvl = max(0, min(RB.LEVEL_MAX, int(lvl)))
    r = _rpg()
    disc = RS.state(r)["discovered"]
    out = dict(def_id=def_id, name=d["name"], desc=d["desc"], head=_def_head(d), qualities=d["qualities"],
               found=[x for x in d["qualities"] if (def_id, x) in disc], equip=RI.is_equipment(d),
               legacy=bool(d.get("legacy")), alias=RI.alias_text(def_id), wish=def_id in RE.wish_ids(r),
               can_wish=RI.is_equipment(d) and bool(d.get("active")), **_qinfo(q))
    if RI.is_equipment(d):
        out["lvl"] = lvl
        out["lines"] = RI.item_lines(def_id, q, lvl)
        out["value"] = RI.sell_value(def_id, q, lvl)
        out["m"] = round(RI.M(q, lvl), 3)
        cost = RI.upgrade_cost(def_id, q, lvl)
        if cost and cost["kind"] != "max":
            mats = [f"{RI.DEFS['mat_' + m]['name']} ×{n} ({RB.QUALITY_NAMES[qq]})" for m, qq, n in cost["mats"]]
            out["upgrade"] = dict(kind="Kolejny poziom" if cost["kind"] == "level" else "Kolejna jakość (od poziomu 10)",
                                  mats=mats + ([f"Uranit ×{cost['uranit']} (Rzadki)"] if cost["uranit"] else []),
                                  coins=cost["coins"])
        rec = d.get("recipe") or {}
        out["recipe"] = [f"{RI.DEFS['mat_' + m]['name']} {int(round(r_ * 100))}%" for m, r_ in rec.get("primary", [])] + \
            ([f"pomocniczo: {RI.DEFS['mat_' + rec['support']]['name']}"] if rec.get("support") else [])
        st_c = RS.state(r)
        cr_ok, cr_why = RCR.craftable(d, st_c)           # Beta 1.9 (P2): receptura u kowala; 1.13: ze schematu
        out["craft"] = dict(ok=cr_ok, unlocked=RCR.recipe_unlocked(d, st_c), why=cr_why)
        pool = []
        for eid in RI.pool_of(d):
            stat, pos, neg = RI.enchant_range(eid, q)
            pool.append(f"{RI.stat_label(stat)}: {RI.fmt_stat(stat, pos[0])} do {RI.fmt_stat(stat, pos[1])} "
                        f"(ujemne {RI.fmt_stat(stat, neg[0])} do {RI.fmt_stat(stat, neg[1])})")
        out["pool"] = pool
        out["set"] = _set_info(d, {})
    else:
        out["value"] = RI.sell_value(def_id, q)
    return _j(out)


def rpg_merchant():
    r = _rpg()
    day, offs = RE.offers(r)
    st = RS.state(r)
    now = datetime.now()
    left = datetime.combine(date.fromisoformat(day) + timedelta(days=1), datetime.min.time()) - now
    mins = max(0, int(left.total_seconds() // 60))
    out = []
    for o in offs:
        d = RI.DEFS[o["def_id"]]
        out.append(dict(id=o["id"], def_id=o["def_id"], name=d["name"], head=_def_head(d), n=o["n"], price=o["price"],
                        bought=o["bought"], can=st["coins"] >= o["price"], missing=o.get("tag") == "missing",
                        **_qinfo(o["q"])))
    S["store"].save()
    return _j(dict(day=day, coins=st["coins"], crystals=st["crystals"], offers=out,
                   reset=f"{mins // 60} h {mins % 60:02d} min",
                   sell_total=len(_list_all("sell"))))   # Beta 1.7: lista sprzedaży porcjami - rpg_list("sell", …)


def rpg_buy(offer_id):
    r = _rpg()
    ok, res = RE.buy(r, offer_id)
    if not ok:
        return _j(dict(ok=False, error=res))
    S["store"].save()
    d = RI.DEFS[res["def_id"]]
    return _j(dict(ok=True, text=f"Kupiono: {d['name']}" + (f" ×{res['n']}" if res["n"] > 1 else "") +
                   f" ({RB.QUALITY_NAMES[res['q']]}) za {RE.monet(res['price'])}."))


def rpg_sell(key, n=1, unequip=False):
    r = _rpg()
    if "|" in str(key):
        did, q = str(key).split("|")
        ok, res = RE.sell_stack(r, did, int(q), int(n))
    else:
        st = RS.state(r)
        if RS.is_locked(r, key):                         # Beta 1.8: kłódka - nie zdejmujemy i nie sprzedajemy
            return _j(dict(ok=False, error=RE.LOCKED))
        if unequip:
            for slot, iid in st["equipment"].items():
                if iid == key:
                    RS.unequip(r, slot)
        ok, res = RE.sell_item(r, key)
    if not ok:
        return _j(dict(ok=False, error=res))
    S["store"].save()
    return _j(dict(ok=True, coins=res, text=f"Sprzedano za {RE.monet(res)}."))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.1 - KOWAL (rozdz. 12). Logika i wzory: fitrpg_rpg_blacksmith.py, fitrpg_rpg_items.upgrade_cost.
# --------------------------------------------------------------------------------------
def _smith_label(plan):
    if plan.get("kind") == "level":
        return f"Poziom {plan['frm'][1]} → {plan['to'][1]}"
    if plan.get("kind") == "quality":
        return f"Jakość {RB.QUALITY_SYMBOL[plan['frm'][0]]} → {RB.QUALITY_SYMBOL[plan['to'][0]]} (poziom 10 → 0)"
    if plan.get("kind") == "max":
        return "Najwyższa jakość i poziom"
    return ""


def _smith_lines(plan):
    """Składniki: masz / potrzeba; alias - ile z „masz” to archiwalne odpowiedniki (Beta 1.6)."""
    return [dict(def_id=x["def_id"], name=RI.DEFS[x["def_id"]]["name"], need=x["need"], have=x["have"], ok=x["ok"],
                 alias=x.get("alias", 0), **_qinfo(x["q"])) for x in plan.get("lines", [])]


def _smith_conflicts(r):
    out = []
    for u in RK.conflicts(r):
        if u.get("kind") == "material":
            what = f"przemiana surowca {RI.DEFS.get(u.get('mats', [[None]])[0][0], {}).get('name', '')}"
        else:
            it = RS.state(r)["items"].get(u.get("iid"))
            what = (RI.DEFS[it["def"]]["name"] if it else "przedmiot") + f" ({_smith_label(dict(kind=u['kind'], frm=u['frm'], to=u['to']))})"
        out.append(dict(id=u["id"], text=f"{what} z {str(u.get('at', ''))[:16].replace('T', ' ')} nie zostało wykonane: "
                                         f"{u['why']}. Monety i surowce z tego ulepszenia zostały w ekwipunku."))
    st = RS.state(r)
    for x in RCR.conflicts(r):                           # Beta 1.9: wytworzenie / rozłożenie z drugiego telefonu
        if x["t"] == "craft":
            what, rest = f"wytworzenie: {RI.DEFS.get(x.get('def'), {}).get('name', 'przedmiot')}", "Monety i surowce zostały w ekwipunku."
        else:
            it = st["items"].get(x.get("iid"))
            what, rest = f"rozłożenie: {RI.DEFS[it['def']]['name'] if it else 'przedmiot'}", "Nic nie zostało odzyskane ani zużyte."
        out.append(dict(id=x["id"], text=f"{what} z {str(x.get('at', ''))[:16].replace('T', ' ')} nie zostało wykonane: "
                                         f"{x['why']}. {rest}"))
    return out


def rpg_smith():
    """Ekran kowala: wyposażenie (najpierw założone) z następnym krokiem ulepszenia, surowce do przemiany jakości."""
    r = _rpg()
    st = RS.state(r)
    items = _list_all("smith")                           # Beta 1.7: lista porcjami (rpg_list("smith")), tu tylko liczba
    stacks, raw = RS.stacks(st, canon=True), RS.stacks(st)   # Beta 1.6: archiwalne liczą się do aktywnego odpowiednika
    # Beta 1.8 (rozdz. 7): jeden wiersz na rodzaj surowca (32 aktywne - także te, których teraz nie masz), ilości I-VI
    # razem z archiwalnymi odpowiednikami; jakość docelową wybiera się w karcie (rpg_smith_material_target).
    mats = []
    for did in RI.ACTIVE_MATS:
        d = RI.DEFS[did]
        counts = [stacks.get((did, q), 0) for q in RB.QUALITIES]
        best = max((q + 1 for q in RB.QUALITIES[:-1] if (c := RI.material_upgrade_cost(did, q)) and
                    stacks.get((did, q), 0) >= c["n"] and st["coins"] >= c["coins"]), default=0)
        aliases = [RI.DEFS[a]["name"] for a in RI.MAT_ALIASES_OF.get(did, []) if a != did]
        mats.append(dict(def_id=did, name=d["name"], counts=counts, best=best, total=sum(counts),
                         alias=sum(stacks.get((did, q), 0) - raw.get((did, q), 0) for q in RB.QUALITIES),
                         search=_norm(" ".join([d["name"]] + aliases))))
    mats.sort(key=lambda e: _norm(e["name"]))
    return _j(dict(coins=st["coins"], uranit=stacks.get(RK.URANIT, 0), items_total=len(items), mats=mats,
                   conflicts=_smith_conflicts(r)))


def rpg_smith_material_target(def_id, target_q, k=1):
    """Beta 1.8 (rozdz. 7.3): przemiana surowca wg jakości DOCELOWEJ (II-VI). Wejście = jakość docelowa - 1; koszt i
    sprawdzenie robi dotychczasowe RK.material_plan (bez zmiany wzorów). Odpowiedź jawnie podaje source_q i target_q."""
    tq = int(target_q)
    if tq not in RB.QUALITIES or tq < 2:
        return _j(dict(ok=False, error="Wybierz jakość docelową od II do VI (jakości I nie da się wytworzyć z niższej)."))
    sq = tq - 1
    r = _rpg()
    p = RK.material_plan(r, str(def_id), sq, int(k))
    did = p.get("def_id") or str(def_id)
    d = RI.DEFS.get(did, {})
    stacks = RS.stacks(RS.state(r), canon=True)
    return _j(dict(ok="per" in p, error=None if "per" in p else p.get("why"), def_id=did, name=d.get("name", ""),
                   source_q=sq, target_q=tq, k=p.get("k", 1), kmax=p.get("kmax", 0), per=p.get("per"), can=p["ok"],
                   why=p.get("why"), lines=_smith_lines(p), coins=p.get("coins", 0), coins_have=RS.state(r)["coins"],
                   coins_ok=p.get("coins_ok", False), uranit=p.get("uranit", 0),
                   counts=[stacks.get((did, q), 0) for q in RB.QUALITIES], src=_qinfo(sq), dst=_qinfo(tq)))


def rpg_smith_material_target_do(def_id, target_q, k, token):
    """Wykonanie przemiany wg jakości docelowej - jedno miejsce mapowania target_q -> source_q."""
    tq = int(target_q)
    if tq not in RB.QUALITIES or tq < 2:
        return _j(dict(ok=False, error="Nieprawidłowa jakość docelowa."))
    return rpg_smith_mat_do(f"{def_id}|{tq - 1}", int(k), token)


def rpg_smith_item(iid):
    """Karta kowala dla egzemplarza: krok (poziom / jakość), składniki (masz / potrzeba), monety, „przed / po”."""
    r = _rpg()
    st = RS.state(r)
    it = st["items"].get(iid)
    p = RK.item_plan(r, iid)
    if not it or p.get("kind") is None:
        return _j(dict(ok=False, error=p.get("why") or "Nie masz już tego przedmiotu."))
    d = RI.DEFS[it["def"]]
    rows = RI.upgrade_rows(d["id"], p["frm"][0], p["frm"][1], p["to"][0], p["to"][1], it.get("ench", ())) \
        if p["kind"] != "max" else []
    return _j(dict(ok=True, iid=iid, def_id=d["id"], name=d["name"], head=_def_head(d), kind=p["kind"],
                   label=_smith_label(p), frm=p["frm"], to=p["to"], can=p["ok"], why=p.get("why"),
                   lines=_smith_lines(p), coins=p.get("coins", 0), coins_have=st["coins"], coins_ok=p.get("coins_ok", True),
                   rows=rows, ench=len(it.get("ench", [])), equipped=bool(st["equipment"] and iid in st["equipment"].values()),
                   is_target=iid == (r.get("target") or {}).get("iid"), legacy=bool(d.get("legacy")),
                   to_q=_qinfo(p["to"][0]), **_qinfo(p["frm"][0])))


def rpg_smith_do(iid, token, expect_json=""):
    """Ulepszenie egzemplarza (po potwierdzeniu w interfejsie). Zwraca id zdarzenia - JavaScript cofnie je
    (rpg_smith_rollback), jeśli zapis w pamięci telefonu się nie powiedzie."""
    r = _rpg()
    expect = json.loads(expect_json) if expect_json else None
    ok, res = RK.upgrade_item(r, iid, token, expect)
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:                              # zapis nieudany - nic nie zostaje zużyte
        RK.rollback(r, res["id"])
        return _j(dict(ok=False, error=f"Nie udało się zapisać danych - ulepszenie anulowane, nic nie zostało zużyte ({e})."))
    it = RS.state(r)["items"][iid]
    d = RI.DEFS[it["def"]]
    return _j(dict(ok=True, id=res["id"], kind=res["kind"], name=d["name"], def_id=d["id"],
                   rows=RI.upgrade_rows(d["id"], res["frm"][0], res["frm"][1], res["to"][0], res["to"][1], it.get("ench", ())),
                   label=_smith_label(res), lvl=it["lvl"], **_qinfo(it["q"])))


def rpg_smith_rollback(event_id):
    """Wycofanie ulepszenia, którego nie udało się zapisać w pamięci telefonu (stan sprzed czynności)."""
    r = _rpg()
    RK.rollback(r, str(event_id))
    S["store"].save()
    return _j(dict(ok=True))


def rpg_smith_mat(key, k=1):
    did, q = str(key).split("|")
    r = _rpg()
    p = RK.material_plan(r, did, int(q), int(k))
    did = p.get("def_id") or did                       # Beta 1.6: wynik = aktywny odpowiednik
    d = RI.DEFS.get(did, {})
    return _j(dict(ok=p["kind"] == "material" and "per" in p, key=key, def_id=did, name=d.get("name", ""), k=p.get("k", 1),
                   kmax=p.get("kmax", 0), per=p.get("per"), can=p["ok"], why=p.get("why"), lines=_smith_lines(p),
                   coins=p.get("coins", 0), coins_have=RS.state(r)["coins"], coins_ok=p.get("coins_ok", False),
                   to_q=_qinfo(int(q) + 1) if int(q) < 6 else None, **_qinfo(int(q))))


def rpg_smith_mat_do(key, k, token):
    did, q = str(key).split("|")
    r = _rpg()
    ok, res = RK.upgrade_material(r, did, int(q), int(k), token)
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:
        RK.rollback(r, res["id"])
        return _j(dict(ok=False, error=f"Nie udało się zapisać danych - przemiana anulowana, nic nie zostało zużyte ({e})."))
    d = RI.DEFS[res["out"]["def"]]
    return _j(dict(ok=True, id=res["id"], name=d["name"], def_id=d["id"], n=res["k"], **_qinfo(int(q) + 1)))


def rpg_smith_ack(event_id):
    """Konflikt ulepszenia przyjęty do wiadomości (znika z listy)."""
    return rpg_flag("ack:" + str(event_id), True)


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.2 - ZAKLINACZ (rozdz. 14). Logika: fitrpg_rpg_enchanting.py, losowanie: fitrpg_rpg_economy.roll_enchants.
# --------------------------------------------------------------------------------------
def _ench_rows(ench):
    return [dict(i=i, e=x["e"], text=RI.enchant_text(x), neg=float(x["v"]) < 0) for i, x in enumerate(ench or [])]


def _ench_conflicts(r):
    names = {"reroll": "przelosowanie zaklęć", "extract": "wyciągnięcie zaklęcia do zwoju", "apply": "nałożenie zwoju"}
    out = []
    for x in RN.conflicts(r):
        it = RS.state(r)["items"].get(x.get("iid"))
        what = f"{names.get(x.get('kind'), 'zaklinanie')} ({RI.DEFS[it['def']]['name'] if it else 'przedmiot'})"
        out.append(dict(id=x["id"], text=f"{what} z {str(x.get('at', ''))[:16].replace('T', ' ')} nie zostało wykonane: "
                                         f"{x['why']}. Esencje i monety z tej czynności zostały w ekwipunku."))
    return out


def _ench_entry(it, slot_of):
    return dict(_inv_entry_item(it, slot_of), rows=_ench_rows(it.get("ench")))


def rpg_ench():
    """Ekran zaklinacza: esencje, monety, wyposażenie (najpierw założone) z zaklęciami, zwoje."""
    r = _rpg()
    st = RS.state(r)

    def build_scrolls():                             # Beta 1.8: raz na wersję stanu (zwój sprawdza wszystkie przedmioty)
        slot_of = {iid: s for s, iid in st["equipment"].items()}
        out = []
        for it in RS.owned_items(st).values():
            if it.get("scroll"):
                sc = _inv_entry_item(it, slot_of)
                _, targets = RN.scroll_targets(r, it["iid"])
                sc["targets"] = sum(1 for _, why in targets if why is None)
                out.append(sc)
        out.sort(key=lambda e: (-e["q"], e["name"]))
        return out
    scrolls = _memo(("scrolls", RS.version(r)), build_scrolls)
    # Beta 1.8: wyposażenie porcjami (rpg_list("ench")) - tu tylko liczba
    return _j(dict(coins=st["coins"], essences=RN.essences(st), items_total=len(_list_all("ench")), scrolls=scrolls,
                   conflicts=_ench_conflicts(r)))


def rpg_ench_item(iid, k=1):
    """Karta zaklinacza dla przedmiotu: obecne zaklęcia, pula z zakresami dla jakości, koszt przelosowania za k esencji,
    rozkład mocy rzutu."""
    r = _rpg()
    p = RN.reroll_plan(r, iid, k)
    if "frm" not in p:
        return _j(dict(ok=False, error=p["why"]))
    st = RS.state(r)
    it = st["items"][iid]
    d = RI.DEFS[it["def"]]
    return _j(dict(ok=True, iid=iid, def_id=d["id"], name=d["name"], head=_def_head(d), lvl=it.get("lvl", 0),
                   rows=_ench_rows(p["frm"]), frm=p["frm"], pool=RN.pool_rows(d["id"], p["q"]), k=p["k"], kmax=p["kmax"],
                   coins=p["coins"], coins_have=p["coins_have"], coins_ok=p["coins_ok"], ess_have=p["ess_have"],
                   ess_ok=p["ess_ok"], can=p["ok"], why=p["why"], power=[int(round(x * 100)) for x in p["power"]],
                   per_ess=RB.ENCHANT_COINS * p["q"], extract_coins=RB.EXTRACT_COINS * p["q"],
                   equipped=next((s for s, x in st["equipment"].items() if x == iid), ""), **_qinfo(p["q"])))


def _ench_save(r, ok, res, what):
    if not ok:
        return None, _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:                              # zapis nieudany - nic nie zostaje zużyte
        RN.rollback(r, res["id"])
        return None, _j(dict(ok=False, error=f"Nie udało się zapisać danych - {what} anulowane, nic nie zostało zużyte ({e})."))
    return res, None


def rpg_ench_reroll(iid, k, token, expect_json=""):
    """Pełne przelosowanie zaklęć (po potwierdzeniu). Zwraca nowe zaklęcia i id zdarzenia (do wycofania, gdy zapis
    w pamięci telefonu się nie uda)."""
    r = _rpg()
    expect = json.loads(expect_json) if expect_json else None
    ok, res = RN.reroll(r, iid, int(k), token, expect)
    res, err = _ench_save(r, ok, res, "zaklinanie")
    if err:
        return err
    d = RI.DEFS[RS.state(r)["items"][iid]["def"]]
    return _j(dict(ok=True, id=res["id"], op="reroll", def_id=d["id"], name=d["name"], frm=_ench_rows(res["frm"]),
                   rows=_ench_rows(res["to"]), k=res["k"], key=iid, **_qinfo(res["q"])))


def rpg_ench_extract(iid, idx=0):
    r = _rpg()
    p = RN.extract_plan(r, iid, idx)
    if "frm" not in p:
        return _j(dict(ok=False, error=p["why"]))
    d = RI.DEFS[RS.state(r)["items"][iid]["def"]]
    return _j(dict(ok=True, iid=iid, def_id=d["id"], name=d["name"], idx=p["idx"], rows=_ench_rows(p["frm"]),
                   pick=RI.enchant_text(p["pick"]), pick_neg=float(p["pick"]["v"]) < 0, frm=p["frm"], coins=p["coins"],
                   coins_have=p["coins_have"], coins_ok=p["coins_ok"], ess_have=p["ess_have"], ess_ok=p["ess_ok"],
                   can=p["ok"], why=p["why"], equipped=p["equipped"], value=RE.item_sell_value(RS.state(r)["items"][iid]),
                   **_qinfo(p["q"])))


def rpg_ench_extract_do(iid, idx, token, expect_json=""):
    r = _rpg()
    expect = json.loads(expect_json) if expect_json else None
    ok, res = RN.extract(r, iid, int(idx), token, expect)
    res, err = _ench_save(r, ok, res, "wyciąganie zaklęcia")
    if err:
        return err
    sc = RS.state(r)["items"][res["out"]["iid"]]
    return _j(dict(ok=True, id=res["id"], op="extract", def_id="special_SCROLL", name=RI.DEFS["special_SCROLL"]["name"],
                   anim=res["out"]["srcDef"], src=RI.DEFS[res["out"]["srcDef"]]["name"], scroll=_scroll_info(sc),
                   key=sc["iid"], **_qinfo(sc["q"])))


def rpg_ench_scroll(scroll_iid):
    """Zwój: zaklęcie i lista przedmiotów - pasujące (można nałożyć) i niepasujące z powodem."""
    r = _rpg()
    st = RS.state(r)
    sc, targets = RN.scroll_targets(r, scroll_iid)
    if not sc:
        return _j(dict(ok=False, error="Nie masz już tego zwoju."))
    slot_of = {iid: s for s, iid in st["equipment"].items()}
    out = [dict(_ench_entry(it, slot_of), why=why) for it, why in targets]
    out.sort(key=lambda e: (e["why"] is not None, not e["equipped"], -e["q"], e["name"]))
    return _j(dict(ok=True, key=scroll_iid, def_id="special_SCROLL", scroll=_scroll_info(sc), targets=out,
                   essences=RN.essences(st), coins=st["coins"], **_qinfo(sc["q"])))


def rpg_ench_apply(scroll_iid, target_iid, replace=-1):
    r = _rpg()
    p = RN.apply_plan(r, scroll_iid, target_iid, int(replace))
    if "frm" not in p:
        return _j(dict(ok=False, error=p["why"]))
    st = RS.state(r)
    it, sc = st["items"][target_iid], st["items"][scroll_iid]
    d = RI.DEFS[it["def"]]
    return _j(dict(ok=True, scroll=scroll_iid, iid=target_iid, def_id=d["id"], name=d["name"], lvl=it.get("lvl", 0),
                   rows=_ench_rows(p["frm"]), after=_ench_rows(p["to"]), replace=p["replace"], same=p["same"],
                   need_replace=p["need_replace"], frm=p["frm"], sc=_scroll_info(sc), coins=p["coins"],
                   coins_have=p["coins_have"], coins_ok=p["coins_ok"], ess_have=p["ess_have"], ess_ok=p["ess_ok"],
                   can=p["ok"], why=p["why"], **_qinfo(p["q"])))


def rpg_ench_apply_do(scroll_iid, target_iid, replace, token, expect_json=""):
    r = _rpg()
    expect = json.loads(expect_json) if expect_json else None
    ok, res = RN.apply_scroll(r, scroll_iid, target_iid, int(replace), token, expect)
    res, err = _ench_save(r, ok, res, "nakładanie zwoju")
    if err:
        return err
    d = RI.DEFS[RS.state(r)["items"][target_iid]["def"]]
    return _j(dict(ok=True, id=res["id"], op="apply", def_id=d["id"], name=d["name"], frm=_ench_rows(res["frm"]),
                   rows=_ench_rows(res["to"]), key=target_iid, **_qinfo(res["q"])))


def rpg_ench_rollback(event_id):
    """Wycofanie czynności zaklinacza, której nie udało się zapisać w pamięci telefonu."""
    return rpg_smith_rollback(event_id)


def rpg_ench_ack(event_id):
    return rpg_flag("ack:" + str(event_id), True)


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.3 - KRYSZTAŁY I SKRZYNIE (rozdz. 15). Logika: fitrpg_rpg_chests.py, naliczanie: fitrpg_rpg_economy.
# --------------------------------------------------------------------------------------
def _chest_info(q):
    q = int(q)
    lo, hi = RB.CHEST_MAT_COUNT[q]
    return dict(q=q, name=RB.CHEST_NAMES[q], price=RB.CHEST_PRICE[q], mats=f"{lo}-{hi}",
                equip=int(round(RB.CHEST_EQUIP_CHANCE * 100)), ench=int(round(RB.CHEST_ENCHANT_CHANCE * 100)))


def _save_or_rollback(r, ok, res, what):
    """Zapis po czynności; gdy zapis w pamięci telefonu się nie uda - wycofanie zdarzenia (nic nie zużyte)."""
    if not ok:
        return None, _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception as e:
        RK.rollback(r, res["id"])
        return None, _j(dict(ok=False, error=f"Nie udało się zapisać danych - {what} anulowane, nic nie zostało zużyte ({e})."))
    return res, None


def rpg_chests():
    """Ekran skrzyń: saldo i zasady kryształów (dzisiejsza premia za regularność), 6 skrzyń do kupienia, posiadane
    skrzynie, ostatnie nagrody kryształowe, konflikty po połączeniu danych."""
    r = _rpg()
    st = RS.state(r)
    cs = RC.crystal_status(_d(), r)
    slot_of = {}
    owned = [_inv_entry_item(it, slot_of) for it in RC.owned_chests(st)]
    shop = [dict(_chest_info(q), can=st["crystals"] >= RB.CHEST_PRICE[q], **_qinfo(q)) for q in RB.QUALITIES]
    conf = [dict(id=x["id"], text=f"{'zakup' if x.get('kind') == 'buy' else 'otwarcie'} skrzyni z "
                                  f"{str(x.get('at', ''))[:16].replace('T', ' ')} nie zostało wykonane: {x['why']}.")
            for x in RC.conflicts(r)]
    return _j(dict(crystals=st["crystals"], coins=st["coins"], status=dict(cs, mult=f"×{cs['mult']:.2f}"),
                   shop=shop, owned=owned, conflicts=conf))


def rpg_chest_buy(q, token):
    r = _rpg()
    ok, res = RC.buy(r, int(q), token)
    res, err = _save_or_rollback(r, ok, res, "zakup skrzyni")
    if err:
        return err
    return _j(dict(ok=True, id=res["id"], key=res["out"]["iid"], price=res["price"], crystals=RS.state(r)["crystals"],
                   name=RB.CHEST_NAMES[res["q"]], **_qinfo(res["q"])))


def rpg_chest_open(iid):
    """Otwarcie skrzyni - zawartość (zapisana w zdarzeniu) do animacji: surowce i ewentualny przedmiot."""
    r = _rpg()
    ok, res = RC.open_chest(r, iid)
    res, err = _save_or_rollback(r, ok, res, "otwieranie skrzyni")
    if err:
        return err
    st = RS.state(r)
    mats = [dict(def_id=m["def"], name=RI.DEFS[m["def"]]["name"], n=m["n"], **_qinfo(m["q"])) for m in res["mats"]]
    items = []
    for it in res["items"]:
        d = RI.DEFS[it["def"]]
        items.append(dict(key=it["iid"], def_id=d["id"], name=d["name"], head=_def_head(d), lvl=0,
                          rows=_ench_rows(it.get("ench")), ench=len(it.get("ench") or []), **_qinfo(it["q"])))
    return _j(dict(ok=True, id=res["id"], name=RB.CHEST_NAMES[res["q"]], mats=mats, items=items,
                   crystals=st["crystals"], **_qinfo(res["q"])))


def rpg_chest_rollback(event_id):
    return rpg_smith_rollback(event_id)


def rpg_chest_ack(event_id):
    return rpg_flag("ack:" + str(event_id), True)


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.3 - TRYB DEVELOPERSKI (prośba użytkownika). Włącznik jest ustawieniem telefonu (app.js), czynności
#  zapisują zdarzenia "dev" w danych RPG aktywnego profilu. Bez XP, bez wpisów w historii (fitrpg_rpg_dev.py).
# --------------------------------------------------------------------------------------
_DEV_OFF = json.dumps(dict(ok=False, error="Tryb developerski jest dostępny tylko w wersji beta."), ensure_ascii=False)


def dev_info():
    if not BETA:                                         # v3.0: bez narzędzi testowych w pełnej wersji
        return _DEV_OFF
    return _j(dict(catalog=RD.catalog(), tiers=[dict(i=i, name=n, color=C.TIER_TEXT[i]) for i, n in enumerate(C.TIER_NAMES)],
                   max_n=RB.DEV_MAX_COUNT, max_coins=RB.DEV_MAX_COINS, max_dg=RB.DEV_MAX_DUNGEONS,
                   qualities=[_qinfo(q) for q in RB.QUALITIES], cats=[[k, v] for k, v in RI.CATEGORY_NAMES.items()]))


def _dev_result(r, ev):
    sm = RD.summary(ev)
    sm["mats_q"] = [dict(n=sm["mats_q"][q], **_qinfo(q)) for q in sorted(sm["mats_q"])]
    sm["equip_q"] = [dict(n=sm["equip_q"][q], **_qinfo(q)) for q in sorted(sm["equip_q"])]
    st = RS.state(r)
    return dict(ok=True, id=ev["id"], kind=ev["kind"], summary=sm, coins=st["coins"], crystals=st["crystals"])


def dev_add(def_id, q, n, lvl=0, enchants="none", token="", ready=False):
    if not BETA:
        return _DEV_OFF
    r = _rpg()
    before = RP.levels_snapshot(RS.state(r))
    ok, res = RD.grant(r, str(def_id), int(q or 1), int(n or 1), int(lvl or 0), str(enchants or "none"), token or None,
                       ready=bool(ready))
    res, err = _save_or_rollback(r, ok, res, "dodawanie")
    if err:
        return err
    out = _dev_result(r, res)
    if str(def_id) == RD.PETXP:                          # v3.0 Beta 1.4
        st = RS.state(r)
        pid, got = RP.granted(st, res["id"])
        p = st["pets"].get(pid) if pid else RP.active(st)
        name = p["name"] if p else "pet"
        out["text"] = (f"Dodano: {got} XP peta ({name}) - poziom {p['lvl']}" +
                       (f" (było {before.get(p['id'], p['lvl'])})" if p and p["lvl"] > before.get(p["id"], p["lvl"]) else "") +
                       ("." if got else ". Pet ma już poziom maksymalny.")) if p else "Dodano XP peta."
        out["pet_up"] = bool(p and p["lvl"] > before.get(p["id"], p["lvl"]))
    elif str(def_id) in (RD.COINS, RD.CRYSTALS):
        out["text"] = f"Dodano: {RE.monet(res['coins'])}." if res["coins"] else f"Dodano: {RE.krysztalow(res['crystals'])}."
    else:
        d = RI.DEFS[str(def_id)]
        nm = RB.CHEST_NAMES[res["q"]] if d["id"] == RC.CHEST else d["name"]
        out["text"] = f"Dodano: {nm} ×{res['count']} ({RB.QUALITY_NAMES[res['q']]})" + \
            (f", poziom {res['lvl']}" if RI.is_equipment(d) and res.get("lvl") else "") + \
            (", z losowymi zaklęciami" if RI.is_equipment(d) and res.get("enchants") == "random" else "") + \
            (", gotowe do wyklucia (RPG → Pety)" if res.get("ready") else "") + "."
    return _j(out)


def dev_sim(tier, n, token=""):
    if not BETA:
        return _DEV_OFF
    r = _rpg()
    t0 = time.time()
    ok, res = RD.simulate(_d(), r, int(tier), int(n), token or None)
    res, err = _save_or_rollback(r, ok, res, "symulacja")
    if err:
        return err
    out = _dev_result(r, res)
    out.update(tier=C.TIER_NAMES[res["tier"]], n=res["count"], secs=round(time.time() - t0, 2))
    return _j(out)


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.4 - PETY (rozdz. 13). Logika: fitrpg_rpg_pets.py, dziennik: fitrpg_rpg_storage.py, grafika:
#  fitrpg_rpg_grafika.pet (części ruchome z punktami obrotu - animację dodaje interfejs).
# --------------------------------------------------------------------------------------
_PET_PREV = {}                   # id zdarzenia -> aktywny pet sprzed czynności (do wycofania po nieudanym zapisie)


def _pet_bonus_rows(sp, q, lvl):
    return [dict(text=f"{RI.stat_label(k)} {RI.fmt_stat(k, v)}", neg=v < 0) for k, v in RP.bonuses(sp, q, lvl)]


def _pet_entry(p, st):
    info, li, ab = RP.INFO[p["species"]], RP.level_info(p), RB.PET_ABILITY[p["species"]]
    return dict(id=p["id"], name=p["name"], species=p["species"], spname=info["name"], spec=info["spec"],
                desc=info["desc"], lvl=li["lvl"], xp=li["xp"], cost=li["cost"], max=li["max"], lvl_max=RB.PET_LEVEL_MAX,
                mult=f"×{RP.mult(p['q'], p['lvl']):.2f}".replace(".", ","), bonus=_pet_bonus_rows(p["species"], p["q"], p["lvl"]),
                ability=dict(name=ab[0], text=ab[1], cd=ab[2]), active=st["pet_active"] == p["id"], dev=bool(p.get("dev")),
                at=str(p.get("at", ""))[:10], art=RG.pet_icon(p["species"]), **_qinfo(p["q"]))


def _egg_entry(it):
    e = _inv_entry_item(it, {})
    e["egg"]["text"] = f"{RP.fmt_progress(it.get('eggProgress', 0))} / {it['egg']['target']}"
    return e


def rpg_pets():
    """Ekran Pety: posiadane pety (aktywny na górze), jajka z postępem wyklucia, dzisiejsze XP peta, zasady."""
    r = _rpg()
    st = RS.state(r)
    pets = [_pet_entry(p, st) for p in st["pets"].values() if p["state"] == "ok"]
    pets.sort(key=lambda x: (not x["active"], -x["q"], -x["lvl"], x["name"]))
    eggs = [_egg_entry(it) for it in RS.owned_items(st).values() if it.get("egg")]
    eggs.sort(key=lambda e: (not e["egg"]["ready"], -e["q"], -e["egg"]["progress"] / max(1, e["egg"]["target"])))
    conf = [dict(id=x["id"], text=f"{'wyklucie jajka' if x.get('kind') == 'hatch' else 'zmiana peta'} z "
                                  f"{str(x.get('at', ''))[:16].replace('T', ' ')} nie zostało wykonane: {x['why']}.")
            for x in RP.conflicts(r)]
    return _j(dict(pets=pets, eggs=eggs, active=st["pet_active"], xp_today=RP.today_xp(st, date.today().isoformat()),
                   xp_cap=RB.PET_XP_DAY_CAP, conflicts=conf,
                   rules=dict(ex=RB.PET_XP_EXERCISE_DIV, dg=RB.PET_XP_DUNGEON, quest=RB.PET_XP_QUEST,
                              lvl_max=RB.PET_LEVEL_MAX, cost0=RS.pet_level_cost(0), step=RB.PET_LEVEL_COST[1])))


def rpg_pet(pid):
    st = RS.state(_rpg())
    p = st["pets"].get(str(pid))
    if not p or p["state"] != "ok":
        return _j(dict(ok=False, error="Nie masz tego peta."))
    return _j(dict(ok=True, **_pet_entry(p, st)))


def _pet_save(r, ok, res, what, prev):
    out, err = _save_or_rollback(r, ok, res, what)
    if err:
        r["pet"] = prev                                  # zapis się nie udał - aktywny pet jak przed czynnością
        RS.touch(r)
    elif ok:
        _PET_PREV[res["id"]] = prev
    return out, err


def rpg_pet_hatch(egg_iid):
    """Wyklucie gotowego jajka - nowy pet (do animacji pękania i karty nowego peta)."""
    r = _rpg()
    prev = copy.deepcopy(r.get("pet") or {"id": None, "at": ""})
    ok, res = RP.hatch(r, str(egg_iid))
    res, err = _pet_save(r, ok, res, "wyklucie", prev)
    if err:
        return err
    st = RS.state(r)
    return _j(dict(ok=True, id=res["id"], activated=bool(res.get("activated")), egg_q=res["q"],
                   pet=_pet_entry(st["pets"][res["pet"]], st)))


def rpg_pet_rollback(event_id):
    """Nieudany zapis w telefonie (sprawdzane po stronie interfejsu) - wycofanie zdarzenia i aktywnego peta."""
    r = _rpg()
    RK.rollback(r, str(event_id))
    prev = _PET_PREV.pop(str(event_id), None)
    if prev is not None:
        r["pet"] = prev
        RS.touch(r)
    try:
        S["store"].save()
    except Exception:
        pass
    return _j(dict(ok=True))


def rpg_pet_active(pid=""):
    """Ustawia aktywnego peta (pusty = zdejmij). Bez kosztu - tylko aktywny pet daje premie i zdobywa XP."""
    r = _rpg()
    ok, why = RP.set_active(r, str(pid) or None)
    if not ok:
        return _j(dict(ok=False, error=why))
    S["store"].save()
    st = RS.state(r)
    return _j(dict(ok=True, active=st["pet_active"]))


def rpg_pet_rename(pid, name, token=""):
    r = _rpg()
    prev = copy.deepcopy(r.get("pet") or {"id": None, "at": ""})
    ok, res = RP.rename(r, str(pid), str(name or ""), token or None)
    res, err = _pet_save(r, ok, res, "zmiana imienia", prev)
    if err:
        return err
    return _j(dict(ok=True, id=res["id"], name=res["name"]))


def rpg_pet_delete(pid):
    r = _rpg()
    prev = copy.deepcopy(r.get("pet") or {"id": None, "at": ""})
    ok, res = RP.delete(r, str(pid))
    res, err = _pet_save(r, ok, res, "usuwanie", prev)
    if err:
        return err
    return _j(dict(ok=True, id=res["id"]))


def rpg_pet_ack(event_id):
    return rpg_flag("ack:" + str(event_id), True)


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.5 - DRZEWKO UMIEJĘTNOŚCI (rozdz. 18). Logika: fitrpg_rpg_skills.py
# --------------------------------------------------------------------------------------
_GROUP_LABEL = {"resElem": "Odporność na żywioły", "resAll": "Wszystkie odporności"}


def _bonus_text(bonus):
    return ", ".join(f"{_GROUP_LABEL.get(k) or RI.stat_label(k)} {RI.fmt_stat(k, v)}" for k, v in bonus)


def _prog_text(p):
    v, t = p["value"], p["target"]
    if p["key"].startswith("node:"):
        return f"{p['unit']} {'✓' if p['ok'] else '✗'}"
    if "masy" in p["unit"]:
        return f"{v:.2f} / {t:.2f} {p['unit']}".replace(".", ",")
    fv = int(v) if abs(v - round(v)) < 1e-6 or v >= 100 else round(v, 1)
    return f"{fv} / {t:g} {p['unit']}".replace(".", ",")


def rpg_tree():
    r = _rpg()
    ts = RT.state(_d(), r)
    on = RS.state(r)["tree"]["on"]
    names = {n["id"]: n["name"] for n in RT.NODES}
    branches = []
    for bid, bname, icon in RT.BRANCHES:
        nodes = []
        for n in (x for x in RT.NODES if x["branch"] == bid):
            nid = n["id"]
            if nid in ts["active"]:
                status, why = "active", "aktywna"
            elif nid in ts["inactive"]:
                status, why = "off", ts["inactive"][nid]
            elif not ts["met"][nid]:
                status, why = "locked", "warunek jeszcze niespełniony"
            elif not RT.deps_ok(n, ts["active"]):
                status, why = "deps", ("najpierw aktywuj jedną z: " if n["any_dep"] else "najpierw aktywuj: ") + \
                    ", ".join(names[d] for d in n["deps"])
            elif ts["free"] < 1:
                status, why = "nopoints", "warunek spełniony - brak wolnego punktu"
            else:
                status, why = "ready", "można aktywować"
            prog = ts["prog"][nid]
            b = RC_BADGE(n.get("badge"))
            nodes.append(dict(id=nid, name=n["name"], cond=n["cond"], bonus=_bonus_text(n["bonus"]), status=status, why=why,
                              met=ts["met"][nid], queued=nid in on, deps=[names[d] for d in n["deps"]], any_dep=n["any_dep"],
                              prog=[dict(text=_prog_text(p), ok=p["ok"], frac=min(1.0, p["value"] / p["target"])) for p in prog],
                              badge=b))
        branches.append(dict(id=bid, name=bname, icon=icon, nodes=nodes,
                             active=sum(1 for x in nodes if x["status"] == "active")))
    pts = ts["points"]
    return _j(dict(total=pts["total"], free=ts["free"], used=len(ts["active"]), lvl_now=pts["lvl_now"], lvl_act=pts["lvl_act"],
                   next_lvl=pts["next_lvl"], max=RB.TREE_POINTS_MAX, resets=ts["resets"], reset_cost=RT.reset_cost(ts["resets"]),
                   coins=RS.state(r)["coins"], bonus=_bonus_text(ts["bonus"]), branches=branches,
                   caps=_bonus_text(sorted((k, v) for k, v in RB.TREE_CAPS.items() if k in ("atk", "hpPct", "armorPct", "crit", "dodge")))))


def RC_BADGE(bid):
    b = C.BADGE_BY_ID.get(bid) if bid else None
    if not b:
        return None
    t = C.best_tier(_d(), bid)
    return dict(name=b["name"], tier=C.TIERS[t][0] if t is not None and t >= 0 else None)


def rpg_tree_on(nid, token=""):
    r = _rpg()
    ok, res = RT.activate(_d(), r, str(nid), token or None)
    res, err = _save_or_rollback(r, ok, res, "aktywacja")
    if err:
        return err
    return _j(dict(ok=True, id=res["id"], name=RT.NODE[res["node"]]["name"]))


def rpg_tree_reset(token=""):
    r = _rpg()
    ok, res = RT.reset(_d(), r, token or None)
    res, err = _save_or_rollback(r, ok, res, "reset")
    if err:
        return err
    return _j(dict(ok=True, id=res["id"], cost=res["coins"]))


# --------------------------------------------------------------------------------------
#  v3.0 Beta 1.5 - POJEDYNKI (rozdz. 4.6-4.8, 19). Silnik: fitrpg_rpg_duel.py. Połączenie (WebRTC / kody QR) i
#  prezentacja - w rpg.js; tu tylko dane do wymiany, sprawdzanie, rundy i zapis wyniku.
# --------------------------------------------------------------------------------------
def _duel_card(snap):
    eq = {s: RI.DEFS[v[0]] for s, v in snap["eq"].items()}
    pet = None
    if snap.get("pet"):
        sp, q, lvl, name = snap["pet"]
        pet = dict(name=name, spname=RP.INFO[sp]["name"], lvl=lvl, art=RG.pet_icon(sp),
                   ability=RB.PET_ABILITY[sp][0], **_qinfo(q))
    f = RV.fighter(snap)
    # Beta 1.16: pojedynek = statystyki postaci; w opisie tylko to, co działa wyłącznie w walce (efekty i cechy specjalne)
    notes = []
    if f.get("fx"):                                                     # Beta 1.14: efekty specjalne
        t = RV.FX_INFO[f["fx"]].rstrip(".")
        notes.append(f"efekt kompletu 5/5 „{RV.FX_NAMES[f['fx']]}”: {t[0].lower()}{t[1:]}")
    for k, v in (f.get("sp") or {}).items():
        if v > 1e-9:
            notes.append(f"{RV.SPECIAL_INFO[k]} ({RI.fmt_stat(k, v)})")
    return dict(name=snap["name"], uid=snap.get("uid", ""), cp=int(round(f["cp"])), hp=int(round(f["hp"])), unrel=bool(snap.get("u")),
                dps=round(f["dps"], 1), duel_dps=round(f["duel_dps"], 1), duel_notes=notes,
                character=RG.character(snap["cos"], eq), pet=pet,
                gear=[f"{RI.DEFS[v[0]]['name']} {RB.QUALITY_SYMBOL[v[1]]}" + (f" +{v[2]}" if v[2] else "") for v in snap["eq"].values()])


def _my_snap(name):
    return RV.snapshot(_d(), _rpg(), name)


def duel_info(name=""):
    r = _rpg()
    hist, rank = RV.history(r)
    today = date.today().isoformat()
    names = {"win": "Wygrana", "loss": "Przegrana", "draw": "Remis"}
    return _j(dict(me=_duel_card(_my_snap(name)), today=RV.rewarded_today(r, today), per_day=RB.DUEL_REWARDED_PER_DAY,
                   rewards=RB.DUEL_REWARD, rounds=RB.DUEL_ROUNDS, secs=RB.DUEL_ACTION_SECONDS, session=RB.DUEL_SESSION_SECONDS,
                   actions=[dict(id=a, name=RV.ACTION_NAMES[a], info=RV.ACTION_INFO[a], cost=RB.DUEL_COST[a])
                            for a in RV.ACTIONS],
                   focus=dict(start=RB.DUEL_FOCUS_START, max=RB.DUEL_FOCUS_MAX, regen=RB.DUEL_FOCUS_REGEN),
                   hist=[dict(day=h.get("day", ""), opp=h.get("oname", ""), res=names.get(h.get("result"), ""), r=h.get("result"),
                              coins=h.get("coins", 0), mode=h.get("mode"), why=h.get("why") or "") for h in hist],
                   rank=rank))


def duel_hello(name="", mode="rank"):
    return _j(RV.hello(_my_snap(name), mode))


def duel_bot_hello(name=""):
    s = _my_snap(name)
    return _j(dict(RV.hello(dict(s, name="Cień", uid="cien", u=0), "bot"), m="bot"))


def duel_check(hello_json, my_hello_json=""):
    """Sprawdzenie kodu / wiadomości przeciwnika: wersja gry, zakresy liczb; karta przeciwnika i ostrzeżenie o mocy."""
    try:
        h = json.loads(hello_json)
    except (TypeError, ValueError):
        return _j(dict(ok=False, error="Nieczytelny kod pojedynku."))
    ok, res = RV.validate_hello(h)
    if not ok:
        return _j(dict(ok=False, error=res))
    card = _duel_card(res["s"])
    warn = ""
    if my_hello_json:
        mine = RV.cp_of(json.loads(my_hello_json)["s"])
        hi, lo = max(mine, card["cp"]), max(1.0, min(mine, card["cp"]))
        if hi / lo - 1 > RB.DUEL_CP_WARN:
            warn = f"Duża różnica mocy bojowej: {int(round(mine))} kontra {card['cp']} - walka może być nierówna."
    if card.get("unrel"):                                # ostrzeżenie (Beta 1.13: nazewnictwo B5)
        warn = ("Uwaga: profil przeciwnika zawiera wpisy wymagające weryfikacji (wartości znacznie poza wzorcem "
                "referencyjnym albo dungeony przechodzone szybciej, niż da się wykonać ich etapy). " + REL.NOTE + " "
                + warn).strip()
    return _j(dict(ok=True, card=card, warn=warn, mode=res.get("m"), hello=res))


def duel_begin(host_json, guest_json, mode=""):
    """Nowy mecz: gracz 0 = zakładający (A), 1 = dołączający (B). Oba telefony liczą to samo."""
    hs = []
    for h in (json.loads(host_json), json.loads(guest_json)):
        if h.get("m") == "bot":                          # cień = kopia własnej postaci (walka treningowa)
            hs.append(h)
            continue
        ok, res = RV.validate_hello(h)
        if not ok:
            return _j(dict(ok=False, error=res))
        hs.append(res)
    st = RV.new_match(hs[0], hs[1], mode or hs[0].get("m", "rank"))
    return _j(dict(ok=True, state=st, cards=[_duel_card(hs[0]["s"]), _duel_card(hs[1]["s"])]))


def _side_lines(state, i, o, who):
    pet = state["snaps"][i].get("pet")
    act = RB.PET_ABILITY[pet[0]][0] if o["act"] == "pet" and pet else RV.ACTION_NAMES[o["act"]]
    if o.get("req"):                                     # Beta 1.6: za mało Skupienia albo zdolność niedostępna
        act += f" (zamiast: {RV.ACTION_NAMES[o['req']]} - za mało Skupienia)"
    if o.get("boost"):
        act += " - przygotowany atak"
    L = [f"{who}: {act}"]
    for key, label in (("hit", ""), ("counter", "Kontra: ")):
        h = o.get(key)
        if not h:
            continue
        if h.get("fx"):                                  # Beta 1.14: efekty specjalne napastnika
            L.append("efekt: " + ", ".join(h["fx"]))
        if h["dodge"]:
            L.append(f"{label}cios chybia - unik!")
        else:
            L.append(f"{label}{'Krytyczne trafienie! ' if h['crit'] else ''}{int(round(h['dmg']))} obrażeń"
                     + (" (tarcza zablokowała część)" if h["block"] else ""))
        if h.get("dfx"):                                 # efekty obrońcy przy tym trafieniu
            L.append("rywal: " + ", ".join(h["dfx"]))
    if o.get("fx"):
        L.append("efekt: " + ", ".join(o["fx"]))
    if o.get("heal"):
        L.append(f"odzyskuje {int(round(o['heal']))} HP")
    return L


def duel_round(state_json, act_a, act_b, my_side=0):
    st = RV.resolve(json.loads(state_json), str(act_a), str(act_b))
    last = st["log"][-1]
    me = int(my_side)
    names = ["Ty" if me == 0 else st["snaps"][0]["name"], "Ty" if me == 1 else st["snaps"][1]["name"]]
    lines = _side_lines(st, me, last["out"][me], names[me]) + _side_lines(st, 1 - me, last["out"][1 - me], names[1 - me])
    return _j(dict(state=st, out=last["out"], lines=lines, avail=RV.available(st, me)))


def duel_bot_act(state_json, side=1):
    return _j(dict(a=RV.bot_action(json.loads(state_json), int(side))))


def duel_commit(action):
    salt = RV.new_salt()
    return _j(dict(c=RV.commit(str(action), salt), s=salt))


def duel_verify(action, salt, c):
    return _j(dict(ok=RV.commit(str(action), str(salt)) == str(c) and str(action) in RV.ACTIONS))


def duel_finish(state_json, side=0):
    r = _rpg()
    st = json.loads(state_json)
    ok, res = RV.finish(r, st, int(side))
    if not ok:
        return _j(dict(ok=False, error=res))
    try:
        S["store"].save()
    except Exception:
        pass
    names = {"win": "Wygrana!", "loss": "Przegrana", "draw": "Remis"}
    note = "" if res["coins"] else ("walka treningowa - bez nagrody" if res.get("mode") == "bot" else res.get("why") or "")
    return _j(dict(ok=True, result=res["result"], title=names[res["result"]], coins=res["coins"], note=note,
                   hp=res["hp"], rounds=res["rounds"]))


def rpg_pet_def(species, q=1, lvl=0):
    """Karta peta w kolekcji: dowolna jakość i poziom 0-30 bez posiadania (premie liczy rdzeń)."""
    sp = str(species)
    if sp not in RB.PET_BONUS:
        return _j(dict(ok=False, error="Nie ma takiego peta."))
    st = RS.state(_rpg())
    found = [x for x in RB.QUALITIES if (sp, x) in st["pets_found"]]
    q = int(q) if int(q or 0) in RB.QUALITIES else (max(found) if found else 1)     # 0 = najlepsza odkryta jakość
    lvl = max(0, min(RB.PET_LEVEL_MAX, int(lvl)))
    info, ab = RP.INFO[sp], RB.PET_ABILITY[sp]
    return _j(dict(ok=True, species=sp, id="pet_" + sp, name=info["name"], spec=info["spec"], desc=info["desc"], lvl=lvl,
                   lvl_max=RB.PET_LEVEL_MAX, mult=f"×{RP.mult(q, lvl):.2f}".replace(".", ","),
                   bonus=_pet_bonus_rows(sp, q, lvl), ability=dict(name=ab[0], text=ab[1], cd=ab[2]),
                   found=found, qualities=list(RB.QUALITIES),
                   **_qinfo(q)))
