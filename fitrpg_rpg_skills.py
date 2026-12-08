# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - DRZEWKO UMIEJĘTNOŚCI (Beta 1.5, specyfikacja v3.0 rozdz. 18, 24.9, 31.5).

60 węzłów w 6 gałęziach. Warunek węzła to realne osiągnięcie zapisane w historii treningów (rekord serii, czas, dystans,
1RM względem masy ciała z dnia wpisu, regularność...). Warunki są liczone z historii przy każdym odczycie - cofnięcie
wpisu, który był jedynym dowodem, sprawia, że węzeł przestaje działać i punkt wraca (rozdz. 31.5). Nic tu nie zmienia
XP, rekordów, zadań ani silnika treningowego - drzewko tylko czyta historię.

Punkty: 1 startowy + 1 za każde 2 poziomy postaci (od poziomu 1, z całego XP - Beta 1.15, wcześniej tylko poziomy zdobyte
od aktywacji RPG; maks. 30). Warunki węzłów też liczone z całej historii (Beta 1.15). Węzeł kosztuje 1 punkt i wymaga
spełnionego warunku oraz aktywnych węzłów poprzednich. Aktywacja i reset to zdarzenia dziennika RPG („tree”); reset
zwraca wszystkie punkty (pierwszy bezpłatny, kolejne 500 x liczba wcześniejszych resetów monet). Premie aktywnych
węzłów sumują się, są obcinane limitami drzewka (rozdz. 18.10), a potem globalnymi capami postaci.
"""
import re
import secrets
from datetime import date, timedelta

import fitrpg_core as C
import fitrpg_rpg_balans as B
import fitrpg_rpg_items as I
import fitrpg_rpg_storage as R


def _ids(pattern, modes="R"):
    p = re.compile(pattern, re.I)
    return frozenset(e.id for e in C.EXERCISES if p.search(e.name) and e.mode in modes)


# Grupy ćwiczeń do warunków (identyfikatory jak w odznakach 2.3.3 + jednoznaczne odpowiedniki po nazwie)
G = dict(push=frozenset(C.PUSHUPS), pull=frozenset(C.PULLUPS), dip=frozenset({31}), dipx=frozenset({31, 178, 184, 185}),
         hang=frozenset({196, 197, 198}), farmer=frozenset({194, 195, 310}), plank=frozenset({285, 286, 289}),
         side=frozenset({287}), lsit=frozenset({292, 293}), hand=frozenset({132}), pistol=frozenset({243, 244, 245}),
         mup=frozenset({97, 98}), hollow=frozenset({290}), run=frozenset(C.RUN), walk=frozenset(C.WALK),
         bike=frozenset(C.BIKE), swim=frozenset(C.SWIM),
         squat=_ids(r"^przysiad ze sztangą|^przysiad przedni") | {201, 202, 203}, bench=frozenset({1}),
         dl=frozenset({46, 47, 48, 49, 50}), ohp=frozenset({99, 100}),
         lunge=_ids(r"wykrok|zakrok|bułgarski|step-up"), scap=_ids(r"łopat|face pull|odwrotne rozpiętki|scapula"),
         legr=frozenset({272, 275}) | _ids(r"toes-to-bar"), wipers=frozenset({294}), dragon=frozenset({296}))
REL = ("squat", "bench", "dl", "ohp")

BRANCHES = [("ST", "Siła", "dumbbell"), ("EN", "Wytrzymałość", "heart"), ("CA", "Kalistenika", "medal"),
            ("PR", "Kontrola i precyzja", "stopwatch"), ("DI", "Wytrwałość i dyscyplina", "calendar"),
            ("VE", "Wszechstronność", "star")]


def N(nid, name, cond, bonus, reqs, deps=(), any_dep=False, badge=None):
    return dict(id=nid, branch=nid[:2], name=name, cond=cond, bonus=list(bonus), reqs=reqs, deps=list(deps),
                any_dep=any_dep, badge=badge)


def A(*parts):
    """Jedna droga spełnienia warunku: wszystkie części naraz (metryka, próg, jednostka)."""
    return list(parts)


NODES = [
    # I. SIŁA
    N("ST01", "Podstawowa siła", "10 pompek w jednej serii", [("atk", .01)], [A(("reps:push", 10, "pompek"))], badge="pushup_max"),
    N("ST02", "Mocny chwyt", "zwis na drążku 20 s albo spacer farmera 20 m", [("armorPct", .01)],
      [A(("hold:hang", 20, "s zwisu")), A(("dist:farmer", 20, "m spaceru"))], badge="hang"),
    N("ST03", "Siła przyciągania", "5 podciągnięć w jednej serii", [("atk", .015)], [A(("reps:pull", 5, "podciągnięć"))], ["ST02"], badge="pullup_max"),
    N("ST04", "Siła wypychania", "10 dipów w jednej serii (także na ławce i maszynie)", [("atk", .015)], [A(("reps:dipx", 10, "dipów"))], ["ST02"], badge="dip_max"),
    N("ST05", "Fundament nóg", "przysiad ze sztangą: 1RM co najmniej 1,0 × masa ciała", [("hpPct", .02)], [A(("rel:squat", 1.0, "× masy ciała"))], badge="squat_bw"),
    N("ST06", "Siła klatki", "wyciskanie leżąc: 1RM co najmniej 0,75 × masa ciała", [("atk", .02)], [A(("rel:bench", .75, "× masy ciała"))], badge="bench_bw"),
    N("ST07", "Siła pleców", "martwy ciąg: 1RM co najmniej 1,25 × masa ciała", [("armorPct", .02)], [A(("rel:dl", 1.25, "× masy ciała"))], badge="dl_bw"),
    N("ST08", "Siła nad głową", "wyciskanie nad głowę: 1RM co najmniej 0,5 × masa ciała", [("block", .01)], [A(("rel:ohp", .5, "× masy ciała"))], badge="ohp"),
    N("ST09", "Mistrz przysiadu", "przysiad ze sztangą: 1RM co najmniej 1,5 × masa ciała", [("atk", .025)], [A(("rel:squat", 1.5, "× masy ciała"))], ["ST05", "ST06", "ST07"], True, "squat_bw"),
    N("ST10", "Tytaniczna siła", "martwy ciąg: 1RM co najmniej 2,0 × masa ciała", [("atk", .03)], [A(("rel:dl", 2.0, "× masy ciała"))], ["ST09"], badge="dl_bw"),
    # II. WYTRZYMAŁOŚĆ
    N("EN01", "Pierwszy oddech", "10 minut cardio w jednej sesji", [("hpPct", .02)], [A(("cardio", 10, "min"))], badge="cardio_min"),
    N("EN02", "Stabilny rytm", "1 km biegu albo 3 km rowerem, 2 km marszu lub 250 m pływania", [("resPhys", .01)],
      [A(("dist:run", 1000, "m biegu")), A(("dist:bike", 3000, "m rowerem")), A(("dist:walk", 2000, "m marszu")), A(("dist:swim", 250, "m pływania"))], ["EN01"]),
    N("EN03", "Dłuższy wysiłek", "20 minut cardio w jednej sesji", [("hpPct", .02)], [A(("cardio", 20, "min"))], ["EN01"]),
    N("EN04", "Biegacz", "bieg na 5 km", [("aps", .01)], [A(("dist:run", 5000, "m"))], badge="run_long"),
    N("EN05", "Długi marsz", "5 km marszu z zapisem dystansu", [("resPhys", .02)], [A(("dist:walk", 5000, "m"))], badge="walk_tot"),
    N("EN06", "Wytrzymałe serce", "45 minut cardio w jednej sesji", [("hpPct", .02)], [A(("cardio", 45, "min"))], ["EN03"]),
    N("EN07", "Pływak", "500 m pływania", [("resMagic", .02)], [A(("dist:swim", 500, "m"))], badge="swim_tot"),
    N("EN08", "Dystansowiec", "bieg na 10 km albo 30 km rowerem", [("hpPct", .02)],
      [A(("dist:run", 10000, "m biegu")), A(("dist:bike", 30000, "m rowerem"))], ["EN04", "EN05"], True, "run_long"),
    N("EN09", "Długi dystans", "półmaraton (21,1 km) albo 60 km rowerem", [("resElem", .01)],
      [A(("dist:run", 21097, "m biegu")), A(("dist:bike", 60000, "m rowerem"))], ["EN08"], badge="run_long"),
    N("EN10", "Niezłomny oddech", "90 minut cardio w jednej sesji albo bieg 25 km lub 90 km rowerem", [("hpPct", .03)],
      [A(("cardio", 90, "min")), A(("dist:run", 25000, "m biegu")), A(("dist:bike", 90000, "m rowerem"))], ["EN09"]),
    # III. KALISTENIKA
    N("CA01", "Pierwsza pompka", "20 pompek w jednej serii", [("dodge", .01)], [A(("reps:push", 20, "pompek"))], badge="pushup_max"),
    N("CA02", "Wytrwałe pompki", "40 pompek w jednej serii", [("atk", .01)], [A(("reps:push", 40, "pompek"))], ["CA01"], badge="pushup_max"),
    N("CA03", "Podciąganie", "5 podciągnięć w jednej serii", [("crit", .01)], [A(("reps:pull", 5, "podciągnięć"))], badge="pullup_max"),
    N("CA04", "Mocny drążek", "10 podciągnięć w jednej serii", [("atk", .02)], [A(("reps:pull", 10, "podciągnięć"))], ["CA03"], badge="pullup_max"),
    N("CA05", "Dipy", "15 dipów na poręczach w jednej serii", [("aps", .01)], [A(("reps:dip", 15, "dipów"))], badge="dip_max"),
    N("CA06", "Deska", "deska (plank) 90 s", [("hpPct", .02)], [A(("hold:plank", 90, "s"))], badge="plank"),
    N("CA07", "L-sit", "L-sit 10 s", [("dodge", .01)], [A(("hold:lsit", 10, "s"))], ["CA06"], badge="lsit"),
    N("CA08", "Stanie na rękach", "stanie na rękach 20 s", [("resMagic", .02)], [A(("hold:hand", 20, "s"))], ["CA06"], badge="handstand"),
    N("CA09", "Pistolet", "5 przysiadów na jednej nodze w serii", [("aps", .02)], [A(("reps:pistol", 5, "powtórzeń"))], ["CA04", "CA05", "CA07"], badge="pistol"),
    N("CA10", "Muscle-up", "1 muscle-up w serii", [("atk", .03)], [A(("reps:mup", 1, "muscle-up"))], ["CA09"], badge="muscleup"),
    # IV. KONTROLA I PRECYZJA
    N("PR01", "Stabilny korpus", "deska (plank) 45 s", [("armorPct", .01)], [A(("hold:plank", 45, "s"))], badge="plank"),
    N("PR02", "Równowaga boczna", "deska bokiem 30 s", [("dodge", .01)], [A(("hold:side", 30, "s"))], ["PR01"]),
    N("PR03", "Kontrola oddechu", "dowolne ćwiczenie izometryczne 60 s", [("hpPct", .01)], [A(("hold:any", 60, "s"))], ["PR01"]),
    N("PR04", "Precyzyjny ruch", "3 różne ćwiczenia izometryczne jednego dnia", [("crit", .01)], [A(("iso_day", 3, "ćwiczeń"))], ["PR03"]),
    N("PR05", "Pełny zakres", "10 wykroków (lub innego ćwiczenia na jedną nogę) w serii", [("dodge", .01)], [A(("reps:lunge", 10, "powtórzeń"))]),
    N("PR06", "Kontrola łopatki", "10 powtórzeń ćwiczenia na łopatki (np. face pull)", [("armorPct", .01)], [A(("reps:scap", 10, "powtórzeń"))]),
    N("PR07", "Twardy brzuch", "15 unoszeń nóg w zwisie albo 10 wycieraczek lub 3 smocze flagi", [("resPhys", .01)],
      [A(("reps:legr", 15, "unoszeń")), A(("reps:wipers", 10, "wycieraczek")), A(("reps:dragon", 3, "smoczych flag"))], ["PR05", "PR06"], True),
    N("PR08", "Stabilność zaawansowana", "hollow body albo L-sit 30 s", [("block", .01)],
      [A(("hold:hollow", 30, "s hollow")), A(("hold:lsit", 30, "s L-sit"))], ["PR07"], badge="lsit"),
    N("PR09", "Techniczna wszechstronność", "5 różnych partii mięśni jednego dnia", [("hpPct", .02)], [A(("grp_day", 5, "partii"))]),
    N("PR10", "Mistrz kontroli", "spełnione warunki PR04, PR08 i PR09", [("dodge", .02)],
      [A(("node:PR04", 1, "PR04"), ("node:PR08", 1, "PR08"), ("node:PR09", 1, "PR09"))], ["PR04", "PR08", "PR09"]),
    # V. WYTRWAŁOŚĆ I DYSCYPLINA (cel tygodniowy = min. 3 dni treningowe w tygodniu kalendarzowym)
    N("DI01", "Pierwszy tydzień", "2 dni treningowe w jednym tygodniu kalendarzowym", [("hpPct", .01)], [A(("week2", 2, "dni w tygodniu"))]),
    N("DI02", "Regularny rytm", "cel tygodniowy (3 dni treningowe) 2 tygodnie z rzędu", [("armorPct", .01)], [A(("goal_run", 2, "tygodnie z rzędu"))], ["DI01"], badge="weeks"),
    N("DI03", "Konsekwencja", "cel tygodniowy 4 tygodnie z rzędu", [("hpPct", .01)], [A(("goal_run", 4, "tygodnie z rzędu"))], ["DI02"], badge="weeks"),
    N("DI04", "Powrót", "trening po co najmniej 7 dniach bez treningu", [("resPhys", .01)], [A(("comeback", 1, "powrót"))], ["DI01"]),
    N("DI05", "Systematyczność", "20 dni treningowych", [("armorPct", .01)], [A(("tdays", 20, "dni"))]),
    N("DI06", "Miesiąc pracy", "cel tygodniowy w 4 z 5 kolejnych tygodni", [("hpPct", .02)], [A(("goal5", 4, "tygodnie z 5"))], ["DI05"]),
    N("DI07", "Równowaga", "4 rodzaje aktywności (góra, dół, core / całe ciało, cardio) w ciągu 14 dni", [("resElem", .01)], [A(("reg14", 4, "rodzaje"))]),
    N("DI08", "Długofalowa konsekwencja", "50 dni treningowych", [("hpPct", .02)], [A(("tdays", 50, "dni"))], ["DI06"], badge="days"),
    N("DI09", "Weteran regularności", "cel tygodniowy w 10 z 12 kolejnych tygodni", [("armorPct", .02)], [A(("goal12", 10, "tygodni z 12"))], ["DI07"], badge="weeks"),
    N("DI10", "Niezłomna wola", "100 dni treningowych i spełniony warunek DI09", [("hpPct", .02), ("resPhys", .01)],
      [A(("tdays", 100, "dni"), ("node:DI09", 1, "DI09"))], ["DI09"], badge="days"),
    # VI. WSZECHSTRONNOŚĆ (kategorie = rodzaje ćwiczeń: siłowe, kalistenika, izometria, wytrzymałość...)
    N("VE01", "Różnorodność", "ćwiczenia z 3 różnych kategorii", [("resMagic", .01)], [A(("kinds_all", 3, "kategorie"))], badge="explorer"),
    N("VE02", "Góra i dół", "trening góry i nóg w ciągu 7 dni", [("hpPct", .01)], [A(("ve02", 1, "tydzień"))], ["VE01"]),
    N("VE03", "Siła i cardio", "ćwiczenie siłowe i cardio w ciągu 7 dni", [("aps", .01)], [A(("ve03", 1, "tydzień"))], ["VE01"]),
    N("VE04", "Całe ciało", "5 partii mięśni w jednym tygodniu kalendarzowym", [("armorPct", .01)], [A(("grp_week", 5, "partii"))], ["VE02", "VE03"]),
    N("VE05", "Wszechstronny", "5 kategorii ćwiczeń", [("crit", .01)], [A(("kinds_all", 5, "kategorii"))], ["VE01"]),
    N("VE06", "Łącznik", "ćwiczenia siłowe, izometryczne i cardio w ciągu 14 dni", [("hpPct", .01)], [A(("ve06", 1, "okres"))], ["VE05"]),
    N("VE07", "Osiągnięcia", "5 zdobytych poziomów odznak", [("resMagic", .01)], [A(("badges", 5, "odznak"))], ["VE04"]),
    N("VE08", "Odkrywca", "ukończone dungeony 3 różnych poziomów", [("atk", .01)], [A(("dg_tiers", 3, "poziomy"))], ["VE04"], badge="dg_var"),
    N("VE09", "Mistrz wielu dróg", "8 kategorii ćwiczeń i 8 partii mięśni w treningach", [("resElem", .02)],
      [A(("kinds_all", 8, "kategorii"), ("groups_all", 8, "partii"))], ["VE07", "VE08"]),
    N("VE10", "Bohater wszechstronny", "spełnione warunki VE05, VE06, VE08 i DI07", [("atk", .02), ("hpPct", .02)],
      [A(("node:VE05", 1, "VE05"), ("node:VE06", 1, "VE06"), ("node:VE08", 1, "VE08"), ("node:DI07", 1, "DI07"))], ["VE09"]),
]
NODE = {n["id"]: n for n in NODES}


# ------------------------------------------------------------------------------------------------
#  METRYKI Z HISTORII (rozdz. 18.3) - tylko zapisane, poprawne wpisy, bez dat z przyszłości
# ------------------------------------------------------------------------------------------------
def _bw(data, day):
    """Masa ciała z dnia wpisu (historia wagi), inaczej obecna z profilu."""
    log = sorted((e for e in data.get("weight_log", []) if e.get("weight")), key=lambda e: e["date"])
    w = None
    for e in log:
        if e["date"] <= day:
            w = e["weight"]
        else:
            break
    try:
        return max(30.0, float(w or (log[0]["weight"] if log else data.get("profile", {}).get("weight") or 80)))
    except (TypeError, ValueError):
        return 80.0


def _windows(dmap, n):
    """Zbiory z okien n kolejnych dni kalendarzowych (kończących się na każdym dniu z wpisem)."""
    ds = sorted(dmap)
    for i, d in enumerate(ds):
        start = (date.fromisoformat(d) - timedelta(days=n - 1)).isoformat()
        u = set()
        for d2 in reversed(ds[:i + 1]):
            if d2 < start:
                break
            u |= dmap[d2]
        yield u


def _monday(d):
    return d - timedelta(days=d.weekday())


def metrics(data, act, today=None):
    today = (today or date.today()).isoformat()
    act = act or ""
    aday = act[:10]
    hist = [h for h in data.get("history", []) if (h.get("date") or "9999") <= today]
    m = {}

    def up(k, v):
        if v > m.get(k, 0):
            m[k] = v

    d_iso, d_grp, d_reg, d_typ = {}, {}, {}, {}
    k_all, g_all = set(), set()
    for h in hist:
        ex = C.EX_BY_ID.get(h.get("ex"))
        sets = h.get("sets") or []
        if ex is None or not sets or h.get("dg_void"):    # Beta 1.15: etap przejścia „niemożliwego” nie jest dowodem
            continue
        d = h.get("date", "")
        k_all |= set(ex.tags.get("gatunek", []))
        g_all.add(ex.primary)
        reps = max((int(s.get("reps", 0) or 0) for s in sets), default=0)
        hold = max((float(s.get("t", 0) or 0) for s in sets), default=0.0) if ex.mode == "H" else 0.0
        dist = sum(float(s.get("d", 0) or 0) for s in sets)
        for g, ids in G.items():
            if ex.id in ids:
                up("reps:" + g, reps)
                up("hold:" + g, hold)
                up("dist:" + g, dist)
                if g in REL:
                    bw = _bw(data, d)
                    for s in sets:
                        kg, r = float(s.get("kg", 0) or 0), int(s.get("reps", 0) or 0)
                        if kg > 0 and 1 <= r <= 12:
                            up("rel:" + g, round(kg * (1 + r / 30.0 if r > 1 else 1) / bw, 3))
        if ex.mode in ("C", "E"):
            up("cardio", sum(float(s.get("t", 0) or 0) for s in sets) / 60.0)
        if ex.mode == "H":
            up("hold:any", hold)
            d_iso.setdefault(d, set()).add(ex.id)
        d_grp.setdefault(d, set()).add(ex.primary)
        d_reg.setdefault(d, set()).add("cardio" if ex.mode in ("C", "E") else ("core" if ex.region in ("core", "full") else ex.region))
        d_typ.setdefault(d, set()).add({"C": "cardio", "E": "cardio", "H": "iso", "R": "str"}.get(ex.mode, "inne"))
    m["iso_day"] = max((len(v) for v in d_iso.values()), default=0)
    m["grp_day"] = max((len(v) for v in d_grp.values()), default=0)
    m["reg14"] = max((len(u) for u in _windows(d_reg, 14)), default=0)
    m["ve02"] = int(any({"upper", "lower"} <= u for u in _windows(d_reg, 7)))
    m["ve03"] = int(any({"str", "cardio"} <= u for u in _windows(d_typ, 7)))
    m["ve06"] = int(any({"str", "iso", "cardio"} <= u for u in _windows(d_typ, 14)))
    wk = {}
    for d, gs in d_grp.items():
        wk.setdefault(_monday(date.fromisoformat(d)), set()).update(gs)
    m["grp_week"] = max((len(v) for v in wk.values()), default=0)
    m["kinds_all"], m["groups_all"] = len(k_all), len(g_all)
    # regularność: dni treningowe (min. 150 XP z ćwiczeń - jak w kalendarzu i premii za regularność). Beta 1.15: z całej
    # historii (wcześniej część warunków liczyła tylko dni od aktywacji RPG)
    tdays = [x for x in C.training_days(hist) if x.isoformat() <= today]
    m["tdays"] = len(tdays)
    m["comeback"] = int(any(i > 0 and (x - tdays[i - 1]).days >= 8 for i, x in enumerate(tdays)))
    per_week = {}
    for x in tdays:
        per_week[_monday(x)] = per_week.get(_monday(x), 0) + 1
    m["week2"] = max(per_week.values(), default=0)
    goal = {w for w, n in per_week.items() if n >= B.TREE_WEEK_GOAL}
    run = best = 0
    if per_week:
        w, last = min(per_week), max(per_week)
        weeks = []
        while w <= last:
            weeks.append(w in goal)
            w += timedelta(days=7)
        for ok in weeks:
            run = run + 1 if ok else 0
            best = max(best, run)
        m["goal5"] = max(sum(weeks[i:i + 5]) for i in range(len(weeks)))
        m["goal12"] = max(sum(weeks[i:i + 12]) for i in range(len(weeks)))
    m["goal_run"] = best
    m["badges"] = sum(1 for rec in (data.get("badges") or {}).values() for dt in (rec or {}).values()
                      if isinstance(dt, str) and dt[:10] <= today)
    m["dg_tiers"] = len({C.DUNGEON_BY_ID[h["dungeon"]]["tier"] for h in hist
                         if C.Engine.is_dungeon_bonus(h) and h.get("dungeon") in C.DUNGEON_BY_ID})
    return m


# ------------------------------------------------------------------------------------------------
#  STAN DRZEWKA
# ------------------------------------------------------------------------------------------------
def _num(x):
    try:
        v = float(x or 0)
    except (TypeError, ValueError):
        return 0.0
    return v if v == v and abs(v) != float("inf") else 0.0


def points(data, rpg):
    """Punkty: 1 startowy + 1 za każde 2 poziomy postaci ponad poziom 1 (maks. 30). Beta 1.15 (decyzja użytkownika):
    z aktualnego, całego XP postaci - jedyna część RPG, która uwzględnia dawne treningi (wcześniej tylko poziomy
    zdobyte od aktywacji RPG). Liczone z obecnego XP, więc cofnięcie wpisu od razu zmniejsza liczbę punktów, a ten
    sam poziom nigdy nie daje punktu dwa razy."""
    lvl_now = C.level_info(max(0.0, _num(data.get("total_xp"))))[0]
    earned = max(0, lvl_now - 1) // B.TREE_LEVELS_PER_POINT
    return dict(total=min(B.TREE_POINTS_MAX, B.TREE_POINTS_START + earned), lvl_act=1, lvl_now=lvl_now,
                next_lvl=1 + (earned + 1) * B.TREE_LEVELS_PER_POINT)


def _req_state(alt, m, met):
    parts = []
    for key, target, unit in alt:
        v = float(met.get(key[5:], False)) if key.startswith("node:") else float(m.get(key, 0))
        parts.append(dict(key=key, value=v, target=target, unit=unit, ok=v >= target - 1e-9))
    return parts


def state(data, rpg, today=None):
    """Pełny stan: warunki (z postępem), punkty, aktywne węzły (z kolejności aktywacji), premie po limitach."""
    m = metrics(data, rpg.get("activatedAt"), today)
    met, prog = {}, {}
    for phase in (0, 1):                                  # najpierw zwykłe warunki, potem „spełnione węzły X, Y”
        for n in NODES:
            has_node = any(k.startswith("node:") for alt in n["reqs"] for k, _, _ in alt)
            if has_node != bool(phase):
                continue
            alts = [_req_state(alt, m, met) for alt in n["reqs"]]
            met[n["id"]] = any(all(p["ok"] for p in a) for a in alts)
            prog[n["id"]] = max(alts, key=lambda a: sum(min(1.0, p["value"] / p["target"]) for p in a) / len(a))
    tr = R.state(rpg)["tree"]
    pts = points(data, rpg)
    active, why = [], {}
    for nid in tr["on"]:
        n = NODE.get(nid)
        if not n:
            continue
        if not met[nid]:
            why[nid] = "warunek nie jest już spełniony (np. cofnięty wpis) - punkt wrócił"
        elif not deps_ok(n, active):
            why[nid] = "nieaktywny węzeł poprzedni - punkt wrócił"
        elif len(active) >= pts["total"]:
            why[nid] = "brak punktów (mniej poziomów niż przy aktywacji) - punkt wrócił"
        else:
            active.append(nid)
    return dict(metrics=m, met=met, prog=prog, points=pts, active=active, inactive=why, resets=tr["resets"],
                free=pts["total"] - len(active), bonus=bonus(active))


def deps_ok(n, active):
    if not n["deps"]:
        return True
    have = [d in active for d in n["deps"]]
    return any(have) if n["any_dep"] else all(have)


def bonus(active):
    """Suma premii aktywnych węzłów po limitach drzewka (rozdz. 18.10): [(statystyka, wartość)]."""
    acc = {}
    for nid in active:
        for k, v in I.expand(NODE[nid]["bonus"]):
            acc[k] = acc.get(k, 0.0) + v
    return [(k, round(min(v, B.TREE_CAPS.get(k, v)), 6)) for k, v in sorted(acc.items())]


def reset_cost(resets):
    return B.TREE_RESET_COST * int(resets)


# ------------------------------------------------------------------------------------------------
#  CZYNNOŚCI (zdarzenia „tree” w dzienniku RPG)
# ------------------------------------------------------------------------------------------------
def activate(data, rpg, nid, token=None, now=None):
    st = state(data, rpg)
    n = NODE.get(nid)
    if not n:
        return False, "Nie ma takiej umiejętności."
    if nid in st["active"]:
        return False, "Ta umiejętność jest już aktywna."
    if nid in R.state(rpg)["tree"]["on"]:
        return False, "Umiejętność czeka na spełnienie warunku albo wolny punkt - aktywuje się sama."
    if not st["met"][nid]:
        return False, "Warunek nie jest jeszcze spełniony."
    if not deps_ok(n, st["active"]):
        return False, "Najpierw aktywuj umiejętność poprzednią."
    if st["free"] < 1:
        return False, "Brak wolnych punktów - kolejny dostaniesz za 2 nowe poziomy postaci."
    ev = dict(t="tree", kind="on", id="tr:" + str(token or secrets.token_hex(8)), node=nid, at=now or R.now_iso())
    if not R.add_event(rpg, ev):
        return False, "Ta umiejętność została już aktywowana."
    return True, ev


def reset(data, rpg, token=None, now=None):
    st = state(data, rpg)
    tr = R.state(rpg)["tree"]
    if not tr["on"]:
        return False, "Nie masz aktywnych umiejętności."
    cost = reset_cost(st["resets"])
    if R.state(rpg)["coins"] < cost:
        return False, f"Reset kosztuje {cost} monet."
    ev = dict(t="tree", kind="reset", id="tz:" + str(token or secrets.token_hex(8)), coins=cost, n_reset=st["resets"],
              at=now or R.now_iso())
    if not R.add_event(rpg, ev):
        return False, "Ten reset został już wykonany."
    x = next((y for y in R.state(rpg)["tree_events"] if y["id"] == ev["id"]), None)
    if not x or not x["ok"]:
        RK_rollback(rpg, ev["id"])
        return False, "Nie udało się: " + ((x or {}).get("why") or "brak monet") + "."
    return True, ev


def RK_rollback(rpg, event_id):
    rpg["events"] = [e for e in rpg["events"] if e.get("id") != event_id]
    R.touch(rpg)
