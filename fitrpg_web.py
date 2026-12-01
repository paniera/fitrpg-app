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
from collections import Counter
from datetime import date, datetime, timedelta

import fitrpg_core as C
import fitrpg_przekaz as PX
import fitrpg_qrkod as QK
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


def _install(data):
    """Ustawia dane jako bieżące (z migracją starszych wersji) i zapisuje."""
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
    return _j(dict(name=d["profile"].get("name", "Bohater"), lvl=lvl, into=int(into), need=int(need), title=title, first=first,
                   last=last, entries=len(d["history"]),
                   color=color, total=int(d["total_xp"]), today=int(tx), reg=f"×{rg['mult']:.2f}", streak=rg["n"],
                   rest=f"{rg['rest']}/{C.REG_REST}", quests=f"{dn}/{tot}", version=C.APP_VERSION_NAME,
                   configured=bool(d["profile"].get("configured"))))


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
    if lines:
        S["store"].save()
    return lines, qxp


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
    return dict(i=i, date=h["date"], time=t[11:16] if t[:10] == h["date"] else "", name=C.entry_name(h),
                lines=lines, nsets=len(h["sets"]), sets="; ".join(lines), xp=round(h.get("xp", 0)),
                bonus=int(h.get("bonus", 0)), recs=h.get("records", []),
                dungeon=bool(h.get("dungeon")), quest=C.Engine.is_quest_bonus(h))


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
    return _j(dict(ok=True, i=i, name=C.entry_name(h), date=h["date"], time=t[11:16] if t[:10] == h["date"] else "",
                   sets=rows, summary=summ, xp=round(h.get("xp", 0)) + int(h.get("bonus", 0)), xp_rows=xp_rows,
                   recs=h.get("records", []), dungeon=bool(h.get("dungeon")), quest=C.Engine.is_quest_bonus(h)))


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
    days = [dict(d=dd.isoformat(), day=dd.day, inm=dd.month == m.month, kind=i["kind"], today=dd == today,
                 lvl=sum(1 for q in qs if i["xp_ex"] > q) if i["kind"] == "train" else 0, xp=round(i["xp"]),
                 rec=bool(i["records"]), dg=bool(i["dungeon"])) for dd, i in info.items()]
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
    return _j(dict(title=f"{C.WEEKDAYS[dd.weekday()]}, {dd.day} {C.MONTHS_GEN[dd.month - 1]} {dd.year}",
                   kind=info["kind"], kind_text=C.DAY_KINDS[info["kind"]], text=txt, items=items, recs=recs))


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
    res = _en().preview_undo(i)
    if not res:
        return _j(dict(ok=False, error="Tego wpisu nie można cofnąć."))
    return _j(dict(ok=True, title="Cofnąć całe przejście dungeonu?" if res["dungeon_run"] else "Cofnąć wpis?",
                   text=C.undo_summary_text(res)))


def undo(i):
    res = _en().undo_entry(int(i))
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


def _dg_est(dg):
    """Szacowane XP etapów (pamięć podręczna do zmiany danych - jak na komputerze po odświeżeniu)."""
    d = _d()
    key = (len(d["history"]), round(d["total_xp"], 3), json.dumps(d["profile"], sort_keys=True))
    if key != _DG["key"]:
        _DG.update(key=key, est={})
    if dg["id"] not in _DG["est"]:
        _DG["est"][dg["id"]] = C.dg_max_base(d, _en(), dg)
    return _DG["est"][dg["id"]]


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


def dungeon(dg_id):
    """Podgląd dungeonu: etapy (z polami do wpisania i proponowanym ciężarem) i informacje jak na komputerze."""
    d, en = _d(), _en()
    dg = C.DUNGEON_BY_ID[dg_id]
    xp, mult = _dg_est(dg), C.DG_MULT[dg["tier"]]
    r = d["dungeons"]["records"].get(dg["id"])
    runs = d["dungeons"]["runs"].get(dg["id"], {})
    used = C.dg_used_today(d, dg["id"])
    stages = []
    for st in dg["stages"]:
        ex = C.EX_BY_ID[st["ex"]]
        needs = C.dg_stage_needs(ex)
        stages.append(dict(ex=ex.id, name=ex.name, text=C.stage_text(st), needs=needs, req_t=ex.mode == "E",
                           kg=C.fmt(C.dg_guess_kg(d, en, ex)) if "kg" in needs else ""))
    info = [f"Maks. XP: ~{int(xp * mult)}  (etapy ~{xp} × {mult:.2f} za ukończenie całości)",
            f"Rekord czasu: {C.fmt_time(r['time']) + '  (' + r['date'] + ')' if r else 'brak'}",
            f"Pokonano: {runs.get('clears', 0)} razy",
            "Status: dziś już wykorzystano podejście (reset o północy)" if used else "Status: dostępny",
            "Zasady: 1 podejście dziennie; poddanie się zachowuje zwykłe XP za ukończone etapy, ale bez mnożnika."]
    return _j(dict(id=dg["id"], name=dg["name"], cat=dg["cat"], gear=dg["gear"], tier=dg["tier"], tname=C.TIER_NAMES[dg["tier"]],
                   color=_tier_color(dg["tier"]), stages=stages, info=info, used=used,
                   fav=dg["id"] in d["dungeons"].get("favs", [])))


def dungeon_fav(dg_id):
    favs = _d()["dungeons"].setdefault("favs", [])
    favs.remove(dg_id) if dg_id in favs else favs.append(dg_id)
    S["store"].save()
    return _j(dict(fav=dg_id in favs))


def dungeon_start(dg_id):
    """Wejście do dungeonu (zużywa dzisiejsze podejście). Zwraca stan przejścia do zapamiętania przez JavaScript."""
    run, err = C.dungeon_start(_d(), dg_id)
    if err:
        return _j(dict(ok=False, error=err))
    S["store"].save()
    return _j(dict(ok=True, run=run))


def dungeon_stage(run_json, i, vals_json):
    """Ukończenie etapu i (pola: kg / t jak na komputerze). Zwraca nowy stan przejścia albo błąd."""
    run = json.loads(run_json)
    v = json.loads(vals_json or "{}")
    i = int(i)
    dg = C.DUNGEON_BY_ID[run["dg"]]
    if not 0 <= i < len(dg["stages"]):
        return _j(dict(ok=False, error="Brak takiego etapu."))
    needs = C.dg_stage_needs(C.EX_BY_ID[dg["stages"][i]["ex"]])
    try:
        kg = C.parse_num(str(v.get("kg", ""))) if "kg" in needs else 0.0
        t = C.parse_time(str(v.get("t", "")), "s") if "t" in needs else 0.0
        res = C.dungeon_stage(_en(), run, i, kg, t)
    except ValueError as e:
        return _j(dict(ok=False, error=str(e) if isinstance(e, C.InputError) else "Wpisz poprawne liczby (czas jako m:ss)."))
    return _j(dict(ok=True, run=run, xp=round(res["total"]), last=run["done"] >= len(dg["stages"])))


def dungeon_finish(run_json, cleared):
    """Koniec przejścia: premia za ukończenie / rekord czasu (rdzeń), potem odznaki i zadania - jak na komputerze."""
    d = _d()
    run = json.loads(run_json)
    dg = C.DUNGEON_BY_ID[run["dg"]]
    elapsed = time.time() - float(run["start"])
    lines, bonus = C.dungeon_finish(_en(), run, bool(cleared), elapsed)
    pl, pxp = _progress()
    lines += pl
    S["store"].save()
    lvl1 = C.level_info(d["total_xp"])[0]
    up = None
    if lvl1 > run["lvl0"]:
        title, color = C.title_for(lvl1)
        up = dict(text=f"AWANS NA POZIOM {lvl1}!", title=title, color=color)
    return _j(dict(ok=True, empty=run["done"] == 0, xp=round(run["total"] + bonus + pxp), lines=lines, level_up=up,
                   head=("Dungeon ukończony!" if cleared else "Dungeon przerwany") + f" · {dg['name']}"))


# --------------------------------------------------------------------------------------
#  DANE: EKSPORT / IMPORT / SYNCHRONIZACJA PLIKIEM (protokół FITRPG-SYNC 1)
# --------------------------------------------------------------------------------------
def export_data():
    return _j(_d())


def inspect_file(text):
    """Co jest w wybranym pliku: zapis (fitrpg_dane.json) albo migawka synchronizacji."""
    try:
        o = json.loads(text)
    except ValueError:
        return _j(dict(ok=False, error="To nie jest plik danych FitRPG (niepoprawny JSON)."))
    if isinstance(o, dict) and o.get("f") == PX.FORMAT:                # v2.1: plik profilu (przekazanie)
        try:
            PX.check(o)
        except PX.TransferError as e:
            return _j(dict(ok=False, error=str(e)))
        return _j(dict(ok=True, kind="profil", name=o.get("name"), devn=o.get("devn"), entries=o.get("n"), total=o.get("xp")))
    if isinstance(o, dict) and o.get("format") == BACKUP_FORMAT:        # v2.1: kopia wszystkich profili
        profs = [p for p in o.get("profiles", []) if isinstance(p, dict) and PX._valid_data(p.get("data"))]
        if not profs:
            return _j(dict(ok=False, error="Kopia nie zawiera poprawnych profili."))
        return _j(dict(ok=True, kind="kopia_profili", created=o.get("created", ""),
                       profiles=[dict(uid=p.get("uid"), name=p.get("name") or p["data"]["profile"].get("name"),
                                      entries=len(p["data"]["history"]), total=int(p["data"].get("total_xp", 0)))
                                 for p in profs]))
    if isinstance(o, dict) and o.get("format") == SY.FORMAT:
        data, kind = o.get("data"), "snapshot"
    else:
        data, kind = o, "data"
    if not isinstance(data, dict) or not isinstance(data.get("history"), list):
        return _j(dict(ok=False, error="Plik nie zawiera danych FitRPG."))
    if int(data.get("version", 0)) > C.DATA_VERSION:
        return _j(dict(ok=False, error="Dane pochodzą z nowszej wersji programu - zaktualizuj aplikację."))
    name = str((data.get("profile") or {}).get("name") or "")[:60]
    return _j(dict(ok=True, kind=kind, entries=len(data["history"]), total=int(data.get("total_xp", 0)), name=name,
                   rev=o.get("rev") if kind == "snapshot" else None, device=o.get("device_name") if kind == "snapshot" else None,
                   head=SY.head_name(o["rev"], o["device"]) if kind == "snapshot" else None))


def _file_data(text):
    o = json.loads(text)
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
    _install(_load(merged))
    return _j(dict(ok=True, action=action, summary=summary.strip(), base=_j(remote)))


def _link_apply(data):
    if not isinstance(data, dict) or not isinstance(data.get("history"), list):
        return dict(ok=False, error="Komputer przysłał niepoprawne dane.")
    if int(data.get("version", 0) or 0) > C.DATA_VERSION:
        return dict(ok=False, error="Dane z komputera są z nowszej wersji programu - zaktualizuj aplikację.")
    dig = SY.digest(data)
    _install(_load(copy.deepcopy(data)))
    return dict(ok=True, digest=dig, entries=len(_d()["history"]), total=int(_d()["total_xp"]))


def link_apply(result_json):
    """Dane wspólne dla obu urządzeń (wynik wymiany) zastępują dane telefonu. Zwraca skrót tych danych - przy
    następnej wymianie komputer rozpozna wspólną bazę (przenoszenie cofnięć)."""
    return _j(_link_apply(json.loads(result_json)))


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
