# -*- coding: utf-8 -*-
"""
FitRPG - SYNCHRONIZACJA DANYCH MIĘDZY URZĄDZENIAMI (protokół FITRPG-SYNC 1), wersja 1.2 TEST.

Zasada: urządzenia (komputer, w przyszłości telefon z Androidem) wymieniają dane przez WSPÓLNY FOLDER - np. folder
Google Drive / OneDrive / Dropbox na dysku albo folder Syncthing. Nie ma serwera ani konta: każda synchronizacja
zapisuje do folderu nową, niezmienną migawkę całego zapisu:

    fitrpg_sync_r000012_3f9a1c22b7d0.json      (numer wersji r + identyfikator urządzenia)
    { "format": "fitrpg-sync", "protocol": 1, "rev": 12, "device": "...", "parent": "r000011_...", "data": {...} }

* Najnowsza migawka = najwyższy numer (przy remisie - większy identyfikator urządzenia), więc wynik jest zawsze ten
  sam na każdym urządzeniu, także gdy dwa urządzenia zapiszą tę samą wersję jednocześnie (pliki nie nadpisują się).
* Każde urządzenie pamięta lokalnie BAZĘ = stan z ostatniej udanej synchronizacji. Porównanie: baza / moje dane /
  najnowsza migawka mówi, co zmieniło się tutaj, a co na innym urządzeniu (połączenie trójstronne, jak w git):
    - zmiany tylko tutaj           -> wysłanie nowej migawki,
    - zmiany tylko na innym        -> pobranie (dane zastąpione migawką),
    - zmiany tu i tam              -> POŁĄCZENIE: od migawki innego urządzenia ten sam silnik gry ponownie zapisuje
                                      treningi dodane tutaj (z tym samym identyfikatorem i czasem) i cofa wpisy cofnięte
                                      tutaj; XP, rekordy, progres, zadania, odznaki i dungeony liczą się więc spójnie,
                                      a jednorazowe nagrody nie mogą zostać wypłacone dwa razy.
* Cofnięty wpis nie zostawia śladu w danych - urządzenie wie o cofnięciu z porównania z bazą.
* Lokalne pliki synchronizacji (obok fitrpg_dane.json): fitrpg_sync_urzadzenie.json (identyfikator, nazwa, folder,
  dziennik), fitrpg_sync_baza.json (baza), fitrpg_sync_wyslane.json (wysłana, jeszcze niepotwierdzona migawka).

Moduł nie używa interfejsu - ten sam kod (albo jego przeniesienie 1:1) obsłuży wersję na Androida.
Opis dla przyszłej aplikacji mobilnej: SYNC_PROTOKOL.md.
"""
import copy
import hashlib
import json
import os
import platform
import re
import shutil
import uuid
from datetime import date, datetime
from pathlib import Path

import fitrpg_core as core

PROTOCOL = 1
FORMAT = "fitrpg-sync"
SNAP_RE = re.compile(r"^fitrpg_sync_r(\d{6,})_([0-9a-f]{12})\.json$")
KEEP_SNAPSHOTS = 40                 # tyle najnowszych migawek zostaje w folderze (starsze są usuwane)
META_FILE, BASE_FILE, SENT_FILE = "fitrpg_sync_urzadzenie.json", "fitrpg_sync_baza.json", "fitrpg_sync_wyslane.json"
LOCAL_BACKUP = "fitrpg_dane.przed_sync.bak"


class SyncError(Exception):
    """Błąd synchronizacji z czytelnym komunikatem (dane lokalne pozostają nietknięte)."""


def canon(d):
    return json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(d):
    return hashlib.sha1(canon(d).encode("utf-8")).hexdigest()[:16]


def head_name(rev, device):
    return f"r{rev:06d}_{device}"


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------------------
#  FOLDER SYNCHRONIZACJI
# --------------------------------------------------------------------------------------
class SyncFolder:
    """Wspólny folder z migawkami. Migawki są niezmienne - zapisywane atomowo pod nową nazwą."""

    def __init__(self, path):
        self.path = Path(path)
        self._cache = {}

    def heads(self):
        """{nazwa: (rev, urządzenie, ścieżka)} - tylko poprawnie nazwane pliki (kopie konfliktów chmury są pomijane)."""
        out = {}
        if not self.path.is_dir():
            return out
        for p in self.path.iterdir():
            m = SNAP_RE.match(p.name)
            if m and p.is_file():
                out[head_name(int(m.group(1)), m.group(2))] = (int(m.group(1)), m.group(2), p)
        return out

    def latest(self):
        hs = self.heads()
        return max(hs, key=lambda h: hs[h][:2]) if hs else None

    def read(self, head):
        if head in self._cache:
            return self._cache[head]
        hs = self.heads()
        if head not in hs:
            raise SyncError(f"Brak migawki {head} w folderze synchronizacji.")
        try:
            snap = json.loads(hs[head][2].read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise SyncError(f"Nie można odczytać migawki {head}: {e}")
        if snap.get("format") != FORMAT or not isinstance(snap.get("data"), dict):
            raise SyncError(f"Plik {hs[head][2].name} nie jest migawką FitRPG.")
        if int(snap.get("protocol", 0)) > PROTOCOL:
            raise SyncError("Dane w folderze zapisała nowsza wersja programu (nowszy protokół synchronizacji) - "
                            "zaktualizuj FitRPG na tym urządzeniu.")
        if int(snap["data"].get("version", 0)) > core.DATA_VERSION:
            raise SyncError("Dane w folderze pochodzą z nowszej wersji programu - zaktualizuj FitRPG na tym urządzeniu.")
        if snap.get("digest") and snap["digest"] != digest(snap["data"]):
            raise SyncError(f"Migawka {head} jest niekompletna lub uszkodzona (np. jeszcze się pobiera) - spróbuj później.")
        self._cache[head] = snap
        return snap

    def ancestors(self, head):
        """Migawka i wszystkie jej poprzedniczki dostępne w folderze (po wskaźnikach parent)."""
        seen, cur, hs = set(), head, self.heads()
        while cur and cur in hs and cur not in seen:
            seen.add(cur)
            try:
                cur = self.read(cur).get("parent")
            except SyncError:
                break
        return seen

    def write(self, data, device, device_name, parent):
        self.path.mkdir(parents=True, exist_ok=True)
        hs = self.heads()
        rev = max([v[0] for v in hs.values()] + [0]) + 1
        head = head_name(rev, device)
        snap = dict(format=FORMAT, protocol=PROTOCOL, rev=rev, device=device, device_name=device_name, parent=parent,
                    created=now_iso(), app=core.APP_VERSION, data_version=data.get("version"), digest=digest(data),
                    data=data)
        final = self.path / f"fitrpg_sync_{head}.json"
        tmp = self.path / f".fitrpg_sync_{head}.tmp"
        tmp.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, final)
        self._cache[head] = snap
        return head

    def prune(self, keep=KEEP_SNAPSHOTS, protect=()):
        hs = self.heads()
        order = sorted(hs, key=lambda h: hs[h][:2], reverse=True)
        for h in order[keep:]:
            if h in protect:
                continue
            try:
                hs[h][2].unlink()
            except OSError:
                pass


# --------------------------------------------------------------------------------------
#  POŁĄCZENIE TRÓJSTRONNE (baza / dane tego urządzenia / najnowsza migawka)
# --------------------------------------------------------------------------------------
def _eid(h):
    return h.get("eid")


def _merge_list(base, local, remote):
    """Zbiór z kolejnością (ulubione): zmiany tego urządzenia (dodane / usunięte od bazy) nałożone na migawkę."""
    b, l_ = set(base), set(local)
    removed, added = b - l_, [x for x in local if x not in b]
    out = [x for x in remote if x not in removed]
    return out + [x for x in added if x not in out]


def _run_keys(hist):
    return {(h["dungeon"], h["date"]) for h in hist if h.get("dungeon")}


def merge3(base, local, remote, today=None):
    """Łączy zmiany tego urządzenia (local względem base) z migawką innego urządzenia (remote). base=None: brak
    wspólnej historii - suma wpisów bez propagowania usunięć. Zwraca (połączone dane, raport)."""
    today = today or date.today()
    B = base if base is not None else {"history": [], "profile": {}, "favorites": [], "badges": {},
                                       "dungeons": {"runs": {}, "records": {}, "favs": []}}
    M = copy.deepcopy(remote)
    eng = core.Engine(core.MemStore(M))
    rep = dict(added=[], removed=[], quests=[], skipped=[], profile=False, xp_local=0.0, xp_merged=0.0)
    base_e = {_eid(h) for h in B.get("history", [])}
    loc_e = {_eid(h) for h in local.get("history", [])}
    rem_e = {_eid(h) for h in M.get("history", [])}
    # 1. wpisy cofnięte na tym urządzeniu (były w bazie, są w migawce, nie ma ich tutaj) - cofnięcie z pełną kaskadą
    if base is not None:
        for e in [_eid(h) for h in B["history"] if _eid(h) in rem_e and _eid(h) not in loc_e]:
            idx = next((i for i, h in enumerate(M["history"]) if _eid(h) == e), None)
            if idx is None or core.Engine.is_quest_bonus(M["history"][idx]):
                continue                     # już cofnięty kaskadą / nagroda za zadanie wraca sama
            res = eng.undo_entry(idx, save=False)
            if res:
                rep["removed"] += [x["name"] for x in res["entries"]]
    # 2. wpisy dodane na tym urządzeniu - zapis tym samym silnikiem na danych innego urządzenia (kolejność zapisu)
    for h in [h for h in local.get("history", []) if _eid(h) not in base_e and _eid(h) not in rem_e]:
        rep["xp_local"] += float((h.get("undo") or {}).get("total", h.get("xp", 0) + h.get("bonus", 0)))
        before = len(M["history"])
        ex = core.EX_BY_ID.get(h.get("ex"))
        day = date.fromisoformat(h["date"])
        extra = {"ts": h.get("ts") or now_iso(), "eid": _eid(h)}
        if ex is not None and h.get("sets"):
            sets = core.norm_sets(h["sets"])
            extra.update({k: h[k] for k in ("dungeon", "stage") if k in h})
            eng.bw_override = eng.weight_at(core.commit_day(h))
            try:
                res = eng.evaluate(ex, sets, day)
            finally:
                eng.bw_override = None
            eng.commit(ex, sets, day, res, extra=extra, save=False)
        elif core.Engine.is_dungeon_bonus(h):
            did, t = h["dungeon"], h.get("dg_time")
            dd = M.setdefault("dungeons", {"runs": {}, "records": {}, "favs": []})
            prev = copy.deepcopy(dd.setdefault("records", {}).get(did))
            set_rec = t is not None and (prev is None or t < prev["time"])
            if set_rec:
                dd["records"][did] = {"time": t, "date": h["date"]}
            run = dd.setdefault("runs", {}).setdefault(did, {"last": "", "clears": 0, "attempts": 0})
            run["clears"] = run.get("clears", 0) + 1
            extra.update(dungeon=did, **({"dg_time": t} if t is not None else {}))
            eng.award_bonus(h.get("name", ""), h.get("bonus", 0), day, (h.get("undo") or {}).get("groups") or None,
                            extra=extra, save=False,
                            undo_extra={"dungeon": dict(cleared=True, set_record=set_rec, prev_record=prev)})
        elif core.Engine.is_quest_bonus(h):
            qi = h.get("quest") or {}
            q = qi.get("q")

            def same_quest(x):           # ta sama nagroda jest już w danych drugiego urządzenia
                if not core.Engine.is_quest_bonus(x):
                    return False
                xq = x.get("quest") or {}
                if q:
                    return (xq.get("q") or {}).get("text") == q.get("text") and xq.get("start") == qi.get("start")
                return x.get("name") == h.get("name") and x.get("date") == h.get("date")
            dup = any(same_quest(x) for x in M["history"])
            ok = (not q) or core.quest_progress(q, M, qi["start"], qi["until"]) >= q["target"]
            if dup or not ok:
                rep["skipped"].append(h.get("name", ""))
                continue
            eng.award_bonus(h.get("name", ""), h.get("bonus", 0), day, (h.get("undo") or {}).get("groups") or None,
                            extra=dict(extra, **({"quest": qi} if qi else {})), save=False)
            qs = (M.get("quests") or {}).get(qi.get("period"))
            if q and isinstance(qs, dict) and qs.get("start") == qi.get("start"):
                for mq in qs.get("items", []):
                    if mq.get("text") == q.get("text") and not mq.get("claimed"):
                        mq["claimed"] = h["date"]
            rep["quests"].append(h.get("name", ""))
            continue
        else:
            if any(_eid(x) == _eid(h) for x in M["history"]):
                continue
            eng.award_bonus(h.get("name", ""), h.get("bonus", 0), day, (h.get("undo") or {}).get("groups") or None,
                            extra=extra, save=False)
        if len(M["history"]) > before:
            new = M["history"][-1]
            rep["xp_merged"] += float(new["undo"]["total"])
            rep["added"].append(core.entry_name(new))
    # 3. profil (nowsza zmiana wygrywa) i historia wagi (suma)
    lp, rp, bp = local.get("profile", {}), M.get("profile", {}), B.get("profile", {})
    if lp != bp and lp != rp:
        if (base is not None and rp == bp) or lp.get("updated", "") > rp.get("updated", "") or \
                (lp.get("configured") and not rp.get("configured")):
            M["profile"] = copy.deepcopy(lp)
            rep["profile"] = True
    wl = {(w["date"], float(w["weight"])) for w in M.get("weight_log", []) + local.get("weight_log", [])}
    M["weight_log"] = [{"date": d_, "weight": w_} for d_, w_ in sorted(wl)]
    # v2.2: notatnik profilu - zmiana z tego urządzenia wygrywa, gdy drugie go nie zmieniało albo zmiana tutaj jest nowsza
    ln, rn, bn = local.get("notes"), M.get("notes"), B.get("notes")
    if isinstance(ln, dict) and ln != bn and ln != rn:
        if not isinstance(rn, dict) or (base is not None and rn == bn) or ln.get("updated", "") > rn.get("updated", ""):
            M["notes"] = copy.deepcopy(ln)
            rep["notes"] = True
    # 4. ulubione ćwiczenia i dungeony
    M["favorites"] = _merge_list(B.get("favorites", []), local.get("favorites", []), M.get("favorites", []))
    ld, md, bd = local.get("dungeons", {}), M.setdefault("dungeons", {"runs": {}, "records": {}, "favs": []}), \
        B.get("dungeons", {"runs": {}, "records": {}, "favs": []})
    md["favs"] = _merge_list(bd.get("favs", []), ld.get("favs", []), md.get("favs", []))
    # v3.0 Beta 1.13: rozliczone wyprawy - suma archiwów (rozliczenia nie da się powtórzyć z drugiego telefonu);
    # wyprawa w toku - ta z tego urządzenia, jeśli jest (i nie została już rozliczona)
    settled = dict(md.get("settled") or {})
    settled.update(ld.get("settled") or {})
    if settled:
        md["settled"] = settled
    la = ld.get("active")
    if isinstance(la, dict) and la.get("id") and la["id"] not in settled:
        md["active"] = copy.deepcopy(la)
    elif isinstance(md.get("active"), dict) and md["active"].get("id") in settled:
        md.pop("active", None)
    # 5. podejścia do dungeonów rozpoczęte tutaj (także bez ukończonego etapu)
    if base is not None:
        gone = _run_keys(B["history"]) - _run_keys(local.get("history", []))       # przejścia cofnięte tutaj
        for did, lr in ld.get("runs", {}).items():
            br = bd.get("runs", {}).get(did, {})
            starts = lr.get("attempts", 0) - br.get("attempts", 0) + sum(1 for g in gone if g[0] == did)
            if starts > 0 or lr.get("last", "") > br.get("last", ""):
                mr = md.setdefault("runs", {}).setdefault(did, {"last": "", "clears": 0, "attempts": 0})
                mr["attempts"] = mr.get("attempts", 0) + max(0, starts)
                mr["last"] = max(mr.get("last", ""), lr.get("last", ""))
    for did, r in ld.get("records", {}).items():          # rekordy czasu bez zapisanego czasu przejścia (starsze wpisy)
        if r != bd.get("records", {}).get(did) and (did not in md.get("records", {}) or r["time"] < md["records"][did]["time"]) \
                and any(core.Engine.is_dungeon_bonus(x) and x["dungeon"] == did for x in M["history"]):
            md.setdefault("records", {})[did] = copy.deepcopy(r)
    # 6. zadania i odznaki - jak po treningu (zadania z migawki; daty odznak - najwcześniejsze)
    core.award_quests(eng, M, today)
    core.eval_badges(M, today.isoformat())
    for bid, tiers in (local.get("badges") or {}).items():
        mb = (M.get("badges") or {}).get(bid)
        if isinstance(mb, dict) and isinstance(tiers, dict):
            for t, dt in tiers.items():
                if t in mb and dt < mb[t]:
                    mb[t] = dt
    # 7. dziennik audytu - suma
    seen, audit = set(), []
    for a in sorted(M.get("xp_audit", []) + local.get("xp_audit", []), key=lambda a: a.get("at", "")):
        k = canon(a)
        if k not in seen:
            seen.add(k)
            audit.append(a)
    M["xp_audit"] = audit[-500:]
    # 8. v3.0: warstwa RPG - suma zdarzeń po id (te same nagrody i zakupy raz, sprzedaż wygrywa ze starszym widokiem),
    #    wyposażenie i wygląd - nowsza zmiana. Nagrody wpisów cofniętych tutaj zdejmuje potem sync_rewards (_install).
    if isinstance(local.get("rpg"), dict) or isinstance(M.get("rpg"), dict):
        import fitrpg_rpg_storage as RS
        M["rpg"] = RS.merge(local.get("rpg"), M.get("rpg"))
        rep["rpg"] = True
    return M, rep


# --------------------------------------------------------------------------------------
#  MENEDŻER SYNCHRONIZACJI (jedno urządzenie)
# --------------------------------------------------------------------------------------
class SyncManager:
    def __init__(self, data_dir, store):
        self.dir, self.store = Path(data_dir), store
        self.meta_path = self.dir / META_FILE
        self.meta = self._load_meta()

    # ---- pliki lokalne
    def _load_json(self, name, default=None):
        p = self.dir / name
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default
        except (OSError, ValueError):
            return default

    def _save_json(self, name, obj):
        p = self.dir / name
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)

    def _load_meta(self):
        m = self._load_json(META_FILE, {}) or {}
        changed = False
        if not re.fullmatch(r"[0-9a-f]{12}", str(m.get("device_id", ""))):
            m["device_id"] = uuid.uuid4().hex[:12]
            changed = True
        m.setdefault("device_name", platform.node() or "Komputer")
        for k, v in (("folder", ""), ("auto", True), ("confirmed", None), ("sent", None), ("last_sync", None),
                     ("log", [])):
            m.setdefault(k, v)
        self.meta = m
        if changed:
            self.save_meta()
        return m

    def save_meta(self):
        self._save_json(META_FILE, self.meta)

    def log(self, text):
        self.meta["log"] = (self.meta.get("log") or [])[-49:] + [f"{now_iso()}  {text}"]

    # ---- ustawienia
    @property
    def configured(self):
        return bool(self.meta.get("folder"))

    def set_folder(self, path):
        """Nowy folder = nowa wspólna historia: baza jest zerowana (pierwsza synchronizacja połączy dane)."""
        self.meta.update(folder=str(path) if path else "", confirmed=None, sent=None)
        for f in (BASE_FILE, SENT_FILE):
            try:
                (self.dir / f).unlink()
            except OSError:
                pass
        self.save_meta()

    def set_option(self, **kw):
        self.meta.update(kw)
        self.save_meta()

    # ---- stan
    def folder(self):
        if not self.configured:
            raise SyncError("Nie wybrano folderu synchronizacji.")
        return SyncFolder(self.meta["folder"])

    def dirty(self):
        base = self._load_json(BASE_FILE)
        return base is None or digest(self.store.data) != digest(base)

    def status(self):
        st = dict(device=self.meta["device_id"], name=self.meta.get("device_name"), folder=self.meta.get("folder"),
                  auto=self.meta.get("auto"), last=self.meta.get("last_sync"), dirty=self.dirty(), remote=None)
        if self.configured:
            try:
                f = self.folder()
                hd = f.latest()
                if hd:
                    s = f.read(hd)
                    st["remote"] = dict(head=hd, rev=s["rev"], device=s["device"], name=s.get("device_name"),
                                        created=s.get("created"), mine=s["device"] == self.meta["device_id"],
                                        count=len(f.heads()))
            except SyncError as e:
                st["error"] = str(e)
        return st

    # ---- synchronizacja
    def _replace_local(self, new):
        """Dane tego urządzenia zastąpione wynikiem (w miejscu - interfejs trzyma referencję), z kopią poprzednich."""
        try:
            if self.store.path and Path(self.store.path).is_file():
                shutil.copy2(self.store.path, self.dir / LOCAL_BACKUP)
        except OSError:
            pass
        d = self.store.data
        d.clear()
        d.update(copy.deepcopy(new))
        self.store.save()

    def _push(self, f, data, parent):
        head = f.write(copy.deepcopy(data), self.meta["device_id"], self.meta.get("device_name", ""), parent)
        self._save_json(SENT_FILE, data)
        self.meta["sent"] = head
        f.prune(protect={head, parent, self.meta.get("confirmed")})
        return head

    def sync(self, today=None):
        """Jedna synchronizacja. Zwraca raport: action = none | push | pull | merge | init, changed = dane lokalne się
        zmieniły (odśwież interfejs), oraz szczegóły połączenia. Przy błędzie: SyncError (dane lokalne bez zmian)."""
        f = self.folder()
        if not f.path.exists():
            try:
                f.path.mkdir(parents=True)
            except OSError as e:
                raise SyncError(f"Nie można utworzyć folderu synchronizacji: {e}")
        local = self.store.data
        latest = f.latest()
        out = dict(action="none", changed=False, head=latest, merge=None)
        # potwierdzenie wysłanej migawki (trafiła do wspólnej historii) albo jej odrzucenie (inne urządzenie wygrało)
        if self.meta.get("sent"):
            if latest and self.meta["sent"] in f.ancestors(latest):
                sent = self._load_json(SENT_FILE)
                if sent is not None:
                    self._save_json(BASE_FILE, sent)
                    self.meta["confirmed"] = self.meta["sent"]
            self.meta["sent"] = None
            try:
                (self.dir / SENT_FILE).unlink()
            except OSError:
                pass
        base = self._load_json(BASE_FILE)
        conf = self.meta.get("confirmed")
        if base is None:
            conf = None
        if latest is None:                                          # pusty folder - pierwsze wysłanie
            out.update(action="init", head=self._push(f, local, None))
        elif conf == latest:                                        # nikt inny nic nie zmienił
            if digest(local) != digest(base):
                out.update(action="push", head=self._push(f, local, latest))
        else:
            remote = f.read(latest)["data"]
            common = conf is not None and conf in f.ancestors(latest)
            if common and digest(local) == digest(base):            # tylko zmiany innego urządzenia - pobranie
                self._replace_local(remote)
                self._save_json(BASE_FILE, remote)
                self.meta["confirmed"] = latest
                out.update(action="pull", changed=True, head=latest)
            elif not common and digest(local) == digest(remote):    # te same dane (np. kopia) - tylko wspólna baza
                self._save_json(BASE_FILE, remote)
                self.meta["confirmed"] = latest
                out.update(action="none", head=latest)
            elif not common and not local.get("history") and not local.get("profile", {}).get("configured"):
                self._replace_local(remote)                         # nowe urządzenie bez danych - pobranie
                self._save_json(BASE_FILE, remote)
                self.meta["confirmed"] = latest
                out.update(action="pull", changed=True, head=latest)
            else:                                                   # zmiany tu i tam - połączenie
                merged, rep = merge3(base if common else None, local, remote, today)
                self._replace_local(merged)
                self._save_json(BASE_FILE, remote)
                self.meta["confirmed"] = latest
                out.update(action="merge", changed=True, merge=rep, head=self._push(f, merged, latest))
        self.meta["last_sync"] = now_iso()
        self.log({"init": "Pierwsze wysłanie danych do folderu", "push": "Wysłano zmiany z tego urządzenia",
                  "pull": "Pobrano zmiany z innego urządzenia", "none": "Bez zmian",
                  "merge": "Połączono zmiany z obu urządzeń"}[out["action"]] + f"  ({out['head']})")
        self.save_meta()
        return out


def merge_summary(rep):
    """Opis połączenia dla interfejsu."""
    if not rep:
        return ""
    L = []
    if rep["added"]:
        d = rep["xp_merged"] - rep["xp_local"]
        L.append(f"Dołączone wpisy z tego urządzenia: {len(rep['added'])}" +
                 (f" (XP po przeliczeniu z danymi drugiego urządzenia: {d:+.0f})" if abs(d) >= .5 else ""))
    if rep["removed"]:
        L.append(f"Cofnięte także na drugim urządzeniu: {len(rep['removed'])}")
    if rep["quests"]:
        L.append(f"Nagrody za zadania zachowane: {len(rep['quests'])}")
    if rep["skipped"]:
        L.append(f"Pominięte nagrody (już odebrane albo warunek niespełniony po połączeniu): {len(rep['skipped'])}")
    if rep["profile"]:
        L.append("Profil: zachowano nowszą zmianę z tego urządzenia")
    if rep.get("notes"):
        L.append("Notatnik: zachowano nowszą wersję z tego urządzenia")
    return "\n".join(L)
