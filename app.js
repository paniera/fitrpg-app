/* FitRPG MOBILE - interfejs w przeglądarce (telefon z Androidem, iPhone, komputer).
   Logika gry: fitrpg_core.py (ten sam rdzeń co na komputerze) uruchamiany przez Pyodide; most: fitrpg_web.py.
   Rysunki (medale, sylwetka): rysunki.js. Dane (v2.1): IndexedDB, osobno dla każdego profilu, z automatycznymi
   kopiami; eksport / import plikiem, wymiana z komputerem (kod QR) i przekazanie profilu między telefonami
   (animowany kod QR - fitrpg_przekaz.py, odczyt aparatem: BarcodeDetector albo jsqr.js). Trwający dungeon jest
   zapamiętany osobno (można go dokończyć po zamknięciu aplikacji). */
"use strict";
const APP_VERSION = "3.0-mobile-20261208-25412adb";            // podmieniane przez zbuduj_mobile.py
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
const PY_FILES = ["fitrpg_core.py", "fitrpg_sync.py", "fitrpg_qrkod.py", "fitrpg_przekaz.py", "fitrpg_rpg_balans.py",
                  "fitrpg_rpg_katalog.py", "fitrpg_rpg_items.py", "fitrpg_rpg_grafika.py", "fitrpg_rpg_storage.py",
                  "fitrpg_rpg_economy.py", "fitrpg_rpg_blacksmith.py", "fitrpg_rpg_enchanting.py", "fitrpg_rpg_chests.py",
                  "fitrpg_rpg_dev.py", "fitrpg_rpg_dungeons.py", "fitrpg_rpg_pets.py", "fitrpg_rpg_skills.py", "fitrpg_rpg_duel.py", "fitrpg_rpg_builds.py", "fitrpg_rpg_style.py", "fitrpg_rpg_craft.py", "fitrpg_rzetelnosc.py", "fitrpg_web.py"];
/* v3.0 Beta: OSOBNA PRZESTRZEŃ DANYCH. Beta działa pod tym samym adresem co stabilna 2.3.3 (paniera.github.io), a
   przeglądarka dzieli pamięć (IndexedDB, localStorage, Cache) w obrębie adresu - dlatego beta ma własną bazę, własny
   magazyn, prefiks wszystkich kluczy i własny kanał między kartami. Nigdy nie czyta ani nie zmienia danych 2.3.3.
   v3.0 (pełna wersja, FITRPG_BETA = false - efekty.js): następca 2.3.3 pod jej adresem - te same klucze, baza "fitrpg"
   (magazyn "kv") i kanał "fitrpg". Po aktualizacji 3.0 od razu ma profile i dane z 2.3.3 (bez importu), a przy
   pierwszym starcie zachowuje ich kopię „sprzed 3.0” (keepPre30). */
const NS = FITRPG_NS;                                 // prefiks kluczy localStorage (efekty.js)
const DB_NAME = FITRPG_BETA ? "fitrpg_v3beta_db" : "fitrpg", DB_STORE = FITRPG_BETA ? "profiles_v3beta" : "kv";
const BC_NAME = FITRPG_BETA ? "fitrpg_v3beta" : "fitrpg";
const BETA_FORMAT = "FITRPG_V3BETA";                  // znacznik plików kopii bety (2.3.3 takiego pliku nie wczyta)
const BACKUP_FORMAT = "fitrpg-kopia-profili";         // kopia wszystkich profili w formacie 2.3.3 (pełna wersja 3.0)
const KEY = NS + "dane", KEY_PEND = NS + "serie", KEY_SYNC = NS + "sync", KEY_RUN = NS + "dungeon";
const KEY_LINK = NS + "komputer", KEY_LINK_PEND = NS + "komputer_wymiana";   // wymiana z komputerem (w becie wyłączona)
const KEY_BACKUP = NS + "kopia_pobrana", KEY_SNOOZE = NS + "kopia_przypomnij";   // przypomnienie o kopii (v2.0)
const PROFILE_KEYS = [KEY_PEND, KEY_RUN, KEY_LINK, KEY_BACKUP, KEY_SNOOZE];        // v2.1: osobno dla każdego profilu
const BACKUP_DAYS = 7, DAILY_COPIES = 5;
const SUPPORT_URL = "https://buycoffee.to/fitrpg";   // v2.3.2: link do wsparcia twórcy (pusty = „funkcja jeszcze niedostępna”)
const KEY_SW_DELAY = NS + "stoper_opoznienie";                                  // stoper: ostatnio wybrane opóźnienie startu
const PC_LINK = false;                                // v3.0: program na komputer zna tylko 2.3.3 - wymiana z komputerem ukryta
const IS_IOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const FORCE_NAV = localStorage.getItem(NS + "test_przekierowanie") === "1";    // test: zawsze przez przekierowanie

let W = null;                                        // moduł fitrpg_web (Python)
const S = { tab: "train", sub: null, ex: null, prefill: null, moreF: false,
            q: { text: "", partia: "", sprzet: "", gatunek: "", poziom: "", miejsce: "", obc: "", fav: false, done: false, sort: "" },
            pending: {}, filters: null, date: "", installEvt: null, T: null, saving: null,
            hview: "cal", calMonth: "", calSel: "", dg: null, dq: { text: "", cat: "", tier: "", sort: "", fav: false },
            bq: { text: "", cat: "", only: false }, bodySel: null, timer: null };
const $ = (s, el = document) => el.querySelector(s);
const main = () => $("#main");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
const norm = s => String(s || "").toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/\p{Mn}/gu, "");
const words = s => norm(s).split(/\s+/).filter(Boolean);
const pad2 = n => String(n).padStart(2, "0");
const fmtTime = sec => { sec = Math.max(0, Math.round(sec)); const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60; return h ? `${h}:${pad2(m)}:${pad2(s)}` : `${m}:${pad2(s)}`; };
const countdown = hours => { let s = Math.max(0, Math.round(hours * 3600)); const d = Math.floor(s / 86400); s %= 86400; return (d ? d + " d " : "") + `${pad2(Math.floor(s / 3600))}:${pad2(Math.floor(s % 3600 / 60))}:${pad2(s % 60)}`; };
const pl = tier => (tier === 4 ? "plat" : tier === 5 ? "elite" : "");   // platyna: opalizujący napis, elita: ognisty (style.css)
const cmp = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; };

function call(fn, ...args) {
  try { return JSON.parse(W[fn](...args)); }
  catch (e) { console.error(fn, e); toast("Błąd: " + String(e.message || e).split("\n").filter(Boolean).pop()); throw e; }
}
function toast(msg, ms = 2800) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), ms);
}
function savePending() { localStorage.setItem(pk(KEY_PEND), JSON.stringify(S.pending)); }
function every(ms, fn) { clearInterval(S.timer); S.timer = setInterval(fn, ms); }
const nowIso = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 19); };
const safeName = s => String(s || "profil").normalize("NFD").replace(/\p{Mn}/gu, "").replace(/ł/g, "l").replace(/Ł/g, "L").replace(/[^\w-]+/g, "_").slice(0, 30);

/* ---------------- zapis danych: IndexedDB + profile (v2.1) ----------------
   Baza "fitrpg", magazyn "kv": spis profili ("profile"), dane profilu ("dane:<id>"), poprzednia wersja danych
   ("poprz:<id>"), kopie dzienne ("kopia:<id>:<data>", 5 ostatnich), znane stany do przekazania ("znane:<id>").
   Małe ustawienia profilu (serie w toku, trwający dungeon, wymiana z komputerem, przypomnienie o kopii) - w
   localStorage z dopiskiem ":<id>". Dane przechodzą przez JavaScript tylko jako tekst (bez zamiany 80.0 na 80).
   Bez IndexedDB (rzadkie przeglądarki) - to samo w localStorage. */
const DB = { db: null, ls: false };
const P = { active: "", list: [], copies: {}, last: {}, pre30: new Set() };   // spis profili, daty kopii dziennych, ostatnio zapisane dane, profile z kopią sprzed 3.0
const bc = "BroadcastChannel" in window ? new BroadcastChannel(BC_NAME) : null;   // zmiany w innej karcie (tylko bety)
const pk = k => k + ":" + P.active;
const activeProfile = () => P.list.find(p => p.id === P.active) || P.list[0];
function newId() { const a = new Uint8Array(6); crypto.getRandomValues(a); return [...a].map(x => x.toString(16).padStart(2, "0")).join(""); }
function idbOpen() {
  return new Promise((ok, err) => {
    if (!("indexedDB" in window)) return err(new Error("brak IndexedDB"));
    const r = indexedDB.open(DB_NAME, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(DB_STORE);
    r.onsuccess = () => ok(r.result);
    r.onerror = () => err(r.error);
    r.onblocked = () => err(new Error("baza zablokowana"));
  });
}
async function kvInit() { try { DB.db = await idbOpen(); } catch (e) { console.warn("IndexedDB:", e); DB.ls = true; } }
const KV_LS = NS + "kv:";                            // zapasowo (bez IndexedDB) - w localStorage (pełna wersja: prefiks fitrpg_kv: jak w 2.3.3)
function kvGet(k) {
  if (DB.ls) return Promise.resolve(localStorage.getItem(KV_LS + k));
  return new Promise((ok, err) => { const r = DB.db.transaction(DB_STORE).objectStore(DB_STORE).get(k); r.onsuccess = () => ok(r.result ?? null); r.onerror = () => err(r.error); });
}
function kvKeys(prefix) {
  if (DB.ls) return Promise.resolve(Object.keys(localStorage).filter(x => x.startsWith(KV_LS + prefix)).map(x => x.slice(KV_LS.length)));
  return new Promise((ok, err) => { const r = DB.db.transaction(DB_STORE).objectStore(DB_STORE).getAllKeys(IDBKeyRange.bound(prefix, prefix + "￿")); r.onsuccess = () => ok(r.result); r.onerror = () => err(r.error); });
}
function kvWrite(puts, dels = []) {                  // jedna transakcja: zapisuje się wszystko albo nic
  if (DB.ls) {
    try { dels.forEach(k => localStorage.removeItem(KV_LS + k)); Object.entries(puts).forEach(([k, v]) => localStorage.setItem(KV_LS + k, v)); return Promise.resolve(); }
    catch (e) { return Promise.reject(e); }
  }
  return new Promise((ok, err) => {
    const tx = DB.db.transaction(DB_STORE, "readwrite"), st = tx.objectStore(DB_STORE);
    dels.forEach(k => st.delete(k));
    Object.entries(puts).forEach(([k, v]) => st.put(v, k));
    tx.oncomplete = () => ok(); tx.onerror = () => err(tx.error); tx.onabort = () => err(tx.error || new Error("przerwany zapis"));
  });
}
function persist(json) {                             // wywoływane z Pythona po każdej zmianie danych aktywnego profilu
  const id = P.active, prev = P.last[id], d = today(), puts = { ["dane:" + id]: json }, dels = [];
  if (prev && prev !== json) puts["poprz:" + id] = prev;
  const cs = (P.copies[id] = P.copies[id] || []);
  if (!cs.includes(d)) { puts[`kopia:${id}:${d}`] = json; cs.push(d); cs.sort(); while (cs.length > DAILY_COPIES) dels.push(`kopia:${id}:${cs.shift()}`); }
  P.last[id] = json;
  S.saving = kvWrite(puts, dels).then(() => { if (bc) bc.postMessage({ t: "dane", id }); })
    .catch(e => { console.error(e); S.saveFailed = true; toast("Nie udało się zapisać danych w pamięci telefonu - pobierz kopię (Ustawienia → Kopie zapasowe).", 7000); });   // v3.0 Beta 1.1: kowal wycofuje wtedy ulepszenie
}
function saveReg() {
  return kvWrite({ profile: JSON.stringify({ v: 1, active: P.active, list: P.list }) }).then(() => { if (bc) bc.postMessage({ t: "profile" }); });
}
async function loadProfiles() {
  await kvInit();
  let reg = null;
  try { reg = JSON.parse((await kvGet("profile")) || "null"); } catch (e) { reg = null; }
  if (!reg || !Array.isArray(reg.list) || !reg.list.length) reg = await (FITRPG_BETA ? freshRegistry() : migrateLegacy());
  P.list = reg.list;
  P.active = reg.list.some(p => p.id === reg.active) ? reg.active : reg.list[0].id;
  if (!FITRPG_BETA) await keepPre30();               // v3.0: kopia danych sprzed aktualizacji - zanim Python je zmieni
  for (const p of P.list) P.copies[p.id] = (await kvKeys(`kopia:${p.id}:`)).map(k => k.split(":")[2]).sort();
  const json = (await kvGet("dane:" + P.active)) || "";
  P.last[P.active] = json || null;
  S.pending = JSON.parse(localStorage.getItem(pk(KEY_PEND)) || "{}");
  return json;
}
/* v3.0 Beta: pierwsze uruchomienie = pusty magazyn bety z jednym nowym profilem. Bez migracji z v2.0 (ta czytała
   i sprzątała klucze stabilnej wersji). Dane z 2.3.3 trafiają do bety tylko świadomym importem kopii. */
async function freshRegistry() {
  const id = newId(), reg = { v: 1, active: id, list: [{ id, name: "Mój profil", links: [], created: today() }] };
  await kvWrite({ profile: JSON.stringify(reg) });
  return reg;
}
/* v3.0 (pełna wersja) - jak w 2.3.3: pierwsze uruchomienie bez spisu profili. Dane z v2.0 (localStorage) stają się
   pierwszym profilem; najpierw zapis w nowym miejscu (jedna transakcja), dopiero potem sprzątanie: stare kopie
   dzienne są usuwane, a same dane zostają jako kopia bezpieczeństwa pod nazwą fitrpg_dane_przed_v2.1. */
async function migrateLegacy() {
  const id = newId(), puts = {}, legacy = localStorage.getItem(KEY) || "";
  if (legacy) puts["dane:" + id] = legacy;
  const prev = localStorage.getItem("fitrpg_kopia_poprzednia");
  if (prev) puts["poprz:" + id] = prev;
  Object.keys(localStorage).filter(x => /^fitrpg_kopia_\d{4}-\d\d-\d\d$/.test(x)).forEach(x => (puts[`kopia:${id}:${x.slice(13)}`] = localStorage.getItem(x)));
  const reg = { v: 1, active: id, list: [{ id, name: "Mój profil", links: [], created: today() }] };
  puts.profile = JSON.stringify(reg);
  await kvWrite(puts);
  PROFILE_KEYS.forEach(k => { const v = localStorage.getItem(k); if (v !== null) { localStorage.setItem(k + ":" + id, v); localStorage.removeItem(k); } });
  Object.keys(localStorage).filter(x => /^fitrpg_kopia_(\d{4}-\d\d-\d\d|poprzednia)$/.test(x)).forEach(x => localStorage.removeItem(x));
  localStorage.removeItem("fitrpg_sync_baza");                  // dawna synchronizacja plikiem (nieużywana)
  if (legacy) {
    try { if (!DB.ls) localStorage.setItem("fitrpg_dane_przed_v2.1", legacy); localStorage.removeItem(KEY); } catch (e) { /* zostaje pod starą nazwą */ }
  }
  return reg;
}
/* v3.0: przy PIERWSZYM uruchomieniu pełnej wersji - kopia danych każdego profilu z chwili aktualizacji (dane z 2.3.3,
   jeszcze bez warstwy RPG), zanim aplikacja cokolwiek w nich zmieni. Zostaje na stałe ("przed30:<id>" - kopie dzienne
   znikają po 5 dniach); Ustawienia → Kopie zapasowe → „Kopia sprzed 3.0” zapisuje ją w pliku, który wczyta i 3.0,
   i 2.3.3. Znacznik "przed30" = {at, app, ids}: kopia powstaje tylko raz (także gdy zapis się nie udał - wtedy bez
   kopii, żeby późniejsze dane, już z 3.0, nie udawały danych sprzed aktualizacji). */
async function keepPre30() {
  let info = null;
  try { info = JSON.parse((await kvGet("przed30")) || "null"); } catch (e) { info = null; }
  if (!info) {
    const puts = {}, ids = [];
    for (const p of P.list) { const t = await kvGet("dane:" + p.id); if (t) { puts["przed30:" + p.id] = t; ids.push(p.id); } }
    info = { at: nowIso(), app: APP_VERSION, ids };
    puts.przed30 = JSON.stringify(info);
    try { await kvWrite(puts); }
    catch (e) {
      console.warn("kopia sprzed 3.0:", e);
      info = { at: info.at, app: APP_VERSION, ids: [], err: String(e && e.message || e) };
      try { await kvWrite({ przed30: JSON.stringify(info) }); } catch (e2) { /* spróbuje przy następnym starcie */ }
    }
  }
  P.pre30 = new Set(Array.isArray(info.ids) ? info.ids : []);
}
async function switchProfile(id) {
  if (!P.list.some(p => p.id === id)) return;
  notesFlush();                                     // notatnik zapisuje się jeszcze w dotychczasowym profilu
  if (id !== P.active) {
    await S.saving;                                // zapis bieżącego profilu skończony
    const json = (await kvGet("dane:" + id)) || "";
    P.active = id;
    await saveReg();
    P.last[id] = json || null;
    S.pending = JSON.parse(localStorage.getItem(pk(KEY_PEND)) || "{}");
    Object.assign(S, { link: null, ex: null, dg: null, calSel: "", calMonth: "", bodySel: null });
    call("switch", json);
    refreshHeader(); updateNavRun();
    const h = call("header");                      // informacja o wpisach wymagających weryfikacji (Beta 1.12/1.13)
    if (h.unrel) setTimeout(() => infoSheet("Profil zawiera wpisy wymagające weryfikacji", `Profil „${h.name}” ma wpisy wymagające weryfikacji (${h.unrel_n}, dni: ${h.unrel_days}) - wartości znacznie poza wzorcem referencyjnym albo dungeony przechodzone szybciej, niż da się wykonać ich etapy.\n\nCzerwone dni i wpisy znajdziesz w Historii. Oznaczenie zniknie po cofnięciu tych wpisów.\n\n${NOTE_REL}`), 300);
    return;
  }
  refreshHeader(); updateNavRun();
}
async function createProfile(name, dataJson = null, links = [], known = null) {
  const id = newId(), puts = { ["dane:" + id]: dataJson || W.new_profile_data(name) };
  if (known) puts["znane:" + id] = known;
  P.list.push({ id, name: String(name || "Nowy profil").slice(0, 60), links: links.slice(-50), created: today(), n: 0, xp: 0, last: "" });
  P.copies[id] = [];
  await kvWrite(puts);
  await saveReg();
  return id;
}
async function deleteProfile(id) {
  if (id === P.active) return;
  const keys = [...(await kvKeys(`kopia:${id}:`)), "dane:" + id, "poprz:" + id, "znane:" + id, "przed30:" + id];
  P.list = P.list.filter(p => p.id !== id);
  delete P.copies[id]; delete P.last[id]; P.pre30.delete(id);
  await kvWrite({}, keys);
  await saveReg();
  PROFILE_KEYS.forEach(k => localStorage.removeItem(k + ":" + id));
}
function addLink(p, uid) {
  if (!uid || uid === p.id || (p.links || []).includes(uid)) return false;
  p.links = [...(p.links || []), uid].slice(-50);
  return true;
}

/* ---------------- start ---------------- */
/* Start (v2.1.1): silnik Pythona (Pyodide, ok. 10 MB) pobiera się tylko za pierwszym razem - potem jest w pamięci
   telefonu, ale przy każdym otwarciu aplikacji musi się uruchomić (kilka sekund, zależnie od telefonu). Pliki gry
   i dane wczytują się w tym czasie równolegle. */
const KEY_ENGINE = NS + "silnik_gotowy";
async function engineCached() {
  if (!localStorage.getItem(KEY_ENGINE)) return false;
  try { return !("caches" in window) || !!(await caches.match(PYODIDE + "pyodide.asm.wasm")); } catch (e) { return true; }
}
/* Skompilowany kod gry (.pyc) zapamiętany po pierwszym uruchomieniu danej wersji: przy następnych startach Python nie
   kompiluje fitrpg_core.py (ok. 270 KB) od nowa. Tryb „unchecked-hash” - plik jest ważny bez porównywania dat, a
   przy nowej wersji aplikacji (inny APP_VERSION) kompiluje się raz od nowa. */
const pycName = (py, f) => `/home/pyodide/__pycache__/${f.replace(/\.py$/, "")}.${py.runPython("import sys; sys.implementation.cache_tag")}.pyc`;
async function pycRestore(py) {
  if (DB.ls) return false;
  try {
    const got = await Promise.all(PY_FILES.map(f => kvGet(`pyc:${APP_VERSION}:${f}`)));
    if (got.some(x => !x)) return false;
    py.FS.mkdirTree("/home/pyodide/__pycache__");
    PY_FILES.forEach((f, k) => py.FS.writeFile(pycName(py, f), got[k]));
    return true;
  } catch (e) { return false; }
}
async function pycSave(py) {
  if (DB.ls) return;
  try {
    py.runPython(`import py_compile, importlib.util\nfor f in ${JSON.stringify(PY_FILES)}:\n    p = "/home/pyodide/" + f\n` +
      `    py_compile.compile(p, cfile=importlib.util.cache_from_source(p), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)`);
    const puts = {}, old = (await kvKeys("pyc:")).filter(k => !k.startsWith(`pyc:${APP_VERSION}:`));
    PY_FILES.forEach(f => (puts[`pyc:${APP_VERSION}:${f}`] = py.FS.readFile(pycName(py, f))));
    await kvWrite(puts, old);
  } catch (e) { console.warn("pyc:", e); }
}
async function boot() {
  registerSW();
  const msg = t => ($("#loader-msg").textContent = t), t0 = performance.now(), T = {};
  const mark = k => (T[k] = Math.round(performance.now() - t0));
  try {
    const cached = await engineCached();
    msg(cached ? "Uruchamianie silnika gry…" : "Pobieranie silnika gry (ok. 10 MB)…");
    $("#loader-note").textContent = cached
      ? "Silnik gry jest już w telefonie - start trwa kilka sekund, zależnie od telefonu."
      : "Pierwsze uruchomienie może potrwać dłużej. Potem aplikacja startuje szybciej i działa także bez internetu.";
    const files = Promise.all(PY_FILES.map(async f => {                  // równolegle z silnikiem
      const r = await fetch(f, { cache: "no-cache" });   // zawsze sprawdź nowszą wersję (bez internetu odpowiada service worker)
      if (!r.ok) throw new Error("Brak pliku " + f);
      return [f, await r.text()];
    }));
    const data = loadProfiles();
    await new Promise((ok, err) => { const s = document.createElement("script"); s.src = PYODIDE + "pyodide.js"; s.onload = ok; s.onerror = () => err(new Error("Nie można pobrać silnika (brak internetu przy pierwszym uruchomieniu?)")); document.head.appendChild(s); });
    const py = await loadPyodide({ indexURL: PYODIDE });
    mark("silnik");
    msg("Wczytywanie logiki gry…");
    const json = await data;                                            // także: baza IndexedDB gotowa
    for (const [f, text] of await files) py.FS.writeFile("/home/pyodide/" + f, text);
    const fast = await pycRestore(py);
    py.runPython("import sys\nif '/home/pyodide' not in sys.path: sys.path.insert(0, '/home/pyodide')");
    W = py.pyimport("fitrpg_web");
    mark("logika");
    msg("Wczytywanie Twoich danych…");
    const r = JSON.parse(W.boot(json, persist));
    mark("dane");
    localStorage.setItem(KEY_ENGINE, "1");
    S.start = Object.assign(T, { kod: fast ? "z pamięci" : "kompilowany" });   // czasy startu (diagnostyka)
    console.info("FitRPG start (ms):", T);
    if (!fast) setTimeout(() => pycSave(py), 4000);                    // następny start szybszy
    S.filters = call("filters");
    S.T = S.filters.tiers;
    S.q.sort = S.filters.sorts[0];
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
    $("#loader").hidden = true;
    ["#top", "#main", "#nav"].forEach(s => ($(s).hidden = false));
    refreshHeader();
    updateNavRun();
    if (r.configured && getRun()) { S.tab = "rpg"; S.rsub = "dungeons"; toast("Trwa dungeon - możesz go dokończyć.", 4000); }
    const after = await handleLinkHash();
    render();
    if (after) after();
    else if (!r.configured) firstRunSheet();         // pierwsze uruchomienie: instalacja (v2.3.1), potem od czego zacząć
    document.addEventListener("click", navArm, true);   // strzałka „wstecz” cofa w aplikacji (po pierwszym dotknięciu)
    setInterval(tick, 30000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
    if (bc) bc.onmessage = e => { if (e.data && (e.data.t === "profile" || e.data.id === P.active)) location.reload(); };   // zmiany w innej karcie
  } catch (e) {
    console.error(e);
    msg("Nie udało się uruchomić: " + (e.message || e));
  }
}

function tick() {
  if (!W || getRun()) return;                       // w trakcie dungeonu nagrody dopiero po jego zakończeniu (jak na komputerze)
  const r = call("tick");
  refreshHeader();
  if (r.lines.length) reward({ xp: r.xp, lines: r.lines, head: "Nowe osiągnięcia!" });
  if (S.tab === "quests") render();
}

function refreshHeader() {
  const h = call("header");
  $("#lvl").textContent = h.lvl;
  $("#ring").style.background = `conic-gradient(${h.color} ${Math.round(100 * h.into / h.need)}%, #262b3a 0)`;
  $("#hname").textContent = h.name;
  $("#htitle").textContent = h.title.toUpperCase(); $("#htitle").style.color = h.color;
  $("#hbar").style.width = (100 * h.into / h.need) + "%"; $("#hbar").style.background = h.color;
  $("#hinfo").textContent = `${h.into} / ${h.need} XP · regularność ${h.reg} · seria ${h.streak} dni`;
  $("#htoday").textContent = "+" + h.today;
  $("#nq").textContent = h.quests;
  if (S.lastTotal != null && h.total > S.lastTotal && S.lastProfile === P.active)   // v2.3: przybyło XP - błysk paska i pierścienia
    ["#hbar", "#ring"].forEach(s => { const el = s === "#hbar" ? $(s).parentElement : $(s); el.classList.remove("gain"); void el.offsetWidth; el.classList.add("gain"); });
  S.lastTotal = h.total; S.lastProfile = P.active;
  // profil z wpisami wymagającymi weryfikacji - numer poziomu mocno czerwony (ukryta ocena, z historii)
  $("#ring").classList.toggle("unrel", !!h.unrel);
  $("#ring").title = h.unrel ? `Wpisy wymagające weryfikacji: ${h.unrel_n} (dni: ${h.unrel_days}) - zobacz czerwone dni w Historii` : "";
  const me = activeProfile();                       // spis profili: nazwa i podsumowanie aktywnego profilu
  if (me && (me.name !== h.name || me.n !== h.entries || me.xp !== h.total || me.last !== h.last || !!me.unrel !== !!h.unrel)) {
    Object.assign(me, { name: h.name, n: h.entries, xp: h.total, last: h.last, unrel: !!h.unrel });
    saveReg();
  }
}
/* v3.0 Beta 1.12: identyfikator tego telefonu (pomiar czasu dungeonów - nakładanie się przejść ocenia się tylko
   w obrębie jednego urządzenia; ten sam profil na dwóch telefonach to nie oszustwo) */
function devId() {
  let v = localStorage.getItem(NS + "devid");
  if (!v) { v = newId(); localStorage.setItem(NS + "devid", v); }
  return v;
}

/* ---------------- przycisk „wstecz” telefonu (v2.1.1) ----------------
   Systemowa strzałka Androida (i gest „wstecz”) cofa w aplikacji zamiast ją zamykać: zamyka okno, wraca z ćwiczenia
   do listy, z ekranu do menu Więcej, z innej zakładki do Treningu. Na ekranie głównym pierwsze naciśnięcie pokazuje
   podpowiedź, drugie (w ciągu 2 s) zamyka aplikację. Wpis w historii przeglądarki dodawany po dotknięciu ekranu -
   przeglądarka pomija wpisy dodane bez udziału użytkownika. */
const NAV = { armed: false, exitAt: 0 };
function navArm() { if (!NAV.armed) { NAV.armed = true; history.pushState({ fitrpg: 1 }, ""); } }
function goBack() {
  if (!$("#modal").hidden) { closeSheet(); return true; }
  if (S.tab === "train" && S.ex) { S.ex = null; render(); return true; }
  if (S.tab === "rpg" && S.rsub === "dungeons" && S.cdgEdit && !getRun()) { cdgEdClose(); return true; }   // Beta 1.13
  if (S.tab === "rpg" && S.rsub === "dungeons" && S.cdg && !getRun()) { S.cdg = null; render(); return true; }
  if (S.tab === "rpg" && S.rsub === "dungeons" && S.dg && !getRun()) { S.dg = null; render(); return true; }
  if (S.tab === "rpg" && S.rsub && S.rsub !== "char" && !getRun()) { S.rsub = "char"; render(); window.scrollTo(0, 0); return true; }
  if (S.tab === "more" && S.sub) { S.sub = SUB_PARENT[S.sub] || null; render(); window.scrollTo(0, 0); return true; }
  if (S.tab !== "train") { S.tab = "train"; S.sub = null; S.ex = null; S.dg = null; render(); window.scrollTo(0, 0); return true; }
  return false;
}
window.addEventListener("popstate", () => {
  if (!NAV.armed) return;
  NAV.armed = false;
  if (goBack()) return navArm();
  if (Date.now() - NAV.exitAt < 2000) return history.back();          // drugie naciśnięcie: wyjście z aplikacji
  NAV.exitAt = Date.now();
  toast("Naciśnij „wstecz” jeszcze raz, aby zamknąć aplikację.", 2000);
  navArm();
});

/* ---------------- nawigacja ---------------- */
// v2.2.1: ikony dolnego paska i przycisku w nagłówku - własne rysunki (rysunki.js: ic) zamiast emotek
document.querySelectorAll("[data-ic]").forEach(el => (el.innerHTML = ic(el.dataset.ic, +(el.dataset.sz || 24))));
/* v2.3: każde dotknięcie budzi dźwięk zanim padnie kliknięcie (bez opóźnienia); klik zakładki i Ustawień słychać
   już przy dotknięciu, nie dopiero po puszczeniu palca */
["pointerdown", "touchend"].forEach(ev => document.addEventListener(ev, () => FX.unlock(), { capture: true, passive: true }));
document.addEventListener("pointerdown", e => {
  const nb = e.target.closest("#nav button");
  if (e.target.closest("#hset") || (nb && nb.dataset.tab !== S.tab)) FX.play("tap");
}, { passive: true });
function openSub(sub) { S.tab = "more"; S.sub = sub; S.ex = null; S.dg = null; render(); window.scrollTo(0, 0); }
document.addEventListener("click", e => {
  if (e.target.closest("#hset")) return openSub("settings");                        // v2.3: Ustawienia w prawym górnym rogu
  const nb = e.target.closest("#nav button");
  if (nb) {
    const again = nb.dataset.tab === S.tab;
    S.tab = nb.dataset.tab; S.sub = null; if (S.tab !== "train") S.ex = null;
    if (S.tab !== "rpg") S.dg = null;
    if (S.tab === "rpg") S.rsub = getRun() ? "dungeons" : (again ? "char" : (S.rsub || "char"));   // v3.0: Dungeony są w RPG
    render(); window.scrollTo(0, 0); return;
  }
  if (e.target.closest("#top")) { S.tab = "more"; S.sub = "hero"; render(); window.scrollTo(0, 0); }
});
function render() {
  notesFlush();                                       // v2.2: niezapisany jeszcze notatnik - zapis przed zmianą ekranu
  clearInterval(S.timer);
  main().onclick = null;
  document.querySelectorAll("#nav button").forEach(b => b.classList.toggle("on", b.dataset.tab === S.tab));
  ({ train: renderTrain, quests: renderQuests, rpg: renderRPG, history: renderHistory, more: renderMore })[S.tab]();
  const view = [S.tab, S.sub, S.ex, S.dg, S.tab === "history" ? S.hview : "", S.tab === "rpg" ? S.rsub : ""].join("/");   // v2.3: łagodne wejście nowego ekranu
  /* v3.0 Beta 1.7: klasa animacji wejścia jest JEDNORAZOWA - zdejmowana po zakończeniu animacji (najpóźniej po 450 ms).
     Wcześniej zostawała na <main> na stałe, więc każde przerysowanie tej samej strony (filtr, założenie przedmiotu,
     zakup) odtwarzało animację wejścia - ekran „przeładowywał się”. */
  if (view !== S.view) {
    S.view = view;
    const m = main();
    clearTimeout(S.enterT);
    m.classList.remove("enter"); void m.offsetWidth; m.classList.add("enter");
    S.enterT = setTimeout(() => m.classList.remove("enter"), 450);
  }
  dgWarm();
}
/* v3.0 Beta 1.8: szacunki XP dungeonów liczone zawczasu w wolnych chwilach (po jednym dungeonie, gdy przeglądarka
   nic nie robi) - po zapisie treningu wejście w Dungeony nie liczy już 102 szacunków naraz. */
function dgWarm() {
  if (dgWarm.on || !window.W || !W.dungeons_warm) return;
  dgWarm.on = true;
  const idle = window.requestIdleCallback || (f => setTimeout(() => f({ timeRemaining: () => 8 }), 300));
  const step = dl => {
    let left = 1;
    try { while (left && dl.timeRemaining() > 6) left = JSON.parse(W.dungeons_warm(1)).left; } catch (e) { left = 0; }
    if (left) idle(step, { timeout: 4000 }); else dgWarm.on = false;
  };
  idle(step, { timeout: 4000 });
}

/* ---------------- TRENING: lista ---------------- */
function renderTrain() { S.ex ? renderExercise() : renderList(); }
function opts(list, cur, all) { return `<option value="">${all}</option>` + list.map(v => `<option ${v === cur ? "selected" : ""}>${esc(v)}</option>`).join(""); }
// filtry jak na komputerze: [klucz, etykieta "wszystkie"]; dwa pierwsze zawsze widoczne, reszta w "Więcej filtrów"
const EX_FILTERS = [["partia", "Partia: wszystkie"], ["sprzet", "Sprzęt: dowolny"], ["gatunek", "Rodzaj: każdy"],
  ["poziom", "Poziom: każdy"], ["miejsce", "Miejsce: każde"], ["obc", "Ciężar: dowolny"]];
/* przypomnienie o kopii (v2.0): dane są tylko na telefonie - gdy od ostatniej wymiany z komputerem albo pobrania
   kopii (a bez nich: od pierwszego wpisu) minęło BACKUP_DAYS dni, nad listą ćwiczeń pojawia się karta */
function backupDue() {
  const h = call("header");
  if (!h.configured || !h.first) return null;
  const now = Date.now(), snooze = Date.parse(localStorage.getItem(pk(KEY_SNOOZE)) || "") || 0;
  if (snooze > now) return null;
  const marks = [linkMeta().last, localStorage.getItem(pk(KEY_BACKUP))].map(x => Date.parse(x || "")).filter(x => x > 0);
  const last = marks.length ? Math.max(...marks) : null;
  const days = Math.floor((now - (last ?? Date.parse(h.first))) / 86400000);
  return days >= BACKUP_DAYS ? { days, never: last === null } : null;
}
function backupCard() {
  const b = backupDue();
  if (!b) return "";
  return `<div class="card backup"><b>${ic("disk", 18)} Zrób kopię danych</b>
    <div class="small" style="margin:4px 0 8px">${b.never ? "Nie było jeszcze kopii ani wymiany z komputerem." : `Ostatnia kopia lub wymiana z komputerem: ${b.days} dni temu.`}
      Twoje treningi są tylko na tym telefonie - kopia chroni je np. przy zgubieniu telefonu.</div>
    <div class="row"><button class="primary" id="bk_pc">Komputer</button><button id="bk_file">Pobierz kopię</button><button class="ghost" id="bk_later" style="flex:none">Później</button></div></div>`;
}
function bindBackupCard() {
  if (!$("#bk_pc")) return;
  const go = sub => { S.tab = "more"; S.sub = sub; render(); window.scrollTo(0, 0); };
  $("#bk_pc").onclick = () => go("pc");
  $("#bk_file").onclick = () => go("data");
  $("#bk_later").onclick = () => { localStorage.setItem(pk(KEY_SNOOZE), new Date(Date.now() + 3 * 86400000).toISOString()); $(".backup").remove(); };
}
function renderList() {
  const F = S.filters, q = S.q;
  const sel = ([k, all]) => `<select data-f="${k}" aria-label="${esc(all.split(":")[0])}">${opts(F[k], q[k], all)}</select>`;
  main().innerHTML = installCard() + backupCard() + `
  <div class="card">
    <input id="q" type="search" placeholder="Szukaj ćwiczenia (też: dips, bench, plank)…" value="${esc(q.text)}">
    <div class="row" style="margin-top:8px">${sel(EX_FILTERS[0])}${sel(EX_FILTERS[1])}</div>
    <div class="chips">
      <button class="chip ${q.sprzet === "Bez sprzętu" ? "on" : ""}" id="cbs">${ic("house", 15)}Bez sprzętu</button>
      <button class="chip ${q.fav ? "on" : ""}" data-chip="fav">${ic("fav", 15)}Ulubione</button>
      <button class="chip ${q.done ? "on" : ""}" data-chip="done">Wykonywane</button>
      <button class="chip" id="cmore"></button>
    </div>
    <div id="moref" ${S.moreF ? "" : "hidden"}>
      <div class="row">${sel(EX_FILTERS[2])}${sel(EX_FILTERS[3])}</div>
      <div class="row" style="margin-top:8px">${sel(EX_FILTERS[4])}${sel(EX_FILTERS[5])}</div>
      <div class="row" style="margin-top:8px"><select id="sort" aria-label="Sortowanie">${F.sorts.map(s => `<option ${s === q.sort ? "selected" : ""}>${s}</option>`).join("")}</select></div>
    </div>
    <div class="row small" style="margin-top:6px"><span class="muted grow" id="cnt"></span><button class="ghost small" id="fclr" style="flex:none;padding:4px 8px">${ic("close", 12)}Wyczyść filtry</button></div>
  </div>
  <div class="list" id="exlist"></div>`;
  $("#q").oninput = e => { q.text = e.target.value; updateList(); };
  main().querySelectorAll("[data-f]").forEach(s => (s.onchange = () => { q[s.dataset.f] = s.value; updateList(); }));
  $("#sort").onchange = e => { q.sort = e.target.value; updateList(); };
  $("#cbs").onclick = () => { q.sprzet = q.sprzet === "Bez sprzętu" ? "" : "Bez sprzętu"; $('[data-f="sprzet"]').value = q.sprzet; updateList(); };
  $("#cmore").onclick = () => { S.moreF = !S.moreF; $("#moref").hidden = !S.moreF; updateList(); };
  $("#fclr").onclick = () => { Object.assign(q, { text: "", partia: "", sprzet: "", gatunek: "", poziom: "", miejsce: "", obc: "", fav: false, done: false, sort: F.sorts[0] }); renderList(); };
  main().querySelectorAll("[data-chip]").forEach(b => (b.onclick = () => { q[b.dataset.chip] = !q[b.dataset.chip]; b.classList.toggle("on"); updateList(); }));
  $("#exlist").onclick = e => { const it = e.target.closest("[data-ex]"); if (it) openExercise(+it.dataset.ex); };
  bindBackupCard();
  bindInstallCard();
  updateList();
}
function updateList() {
  const q = S.q, items = call("exercises", JSON.stringify(q));
  const hidden = EX_FILTERS.slice(2).filter(([k]) => q[k]).length + (q.sort && q.sort !== S.filters.sorts[0] ? 1 : 0);
  $("#cmore").textContent = (S.moreF ? "▴ Mniej filtrów" : "▾ Więcej filtrów") + (hidden ? ` (${hidden})` : "");
  $("#cmore").classList.toggle("on", !!hidden);
  $("#cbs").classList.toggle("on", q.sprzet === "Bez sprzętu");
  $("#fclr").hidden = !(q.text || q.fav || q.done || hidden || EX_FILTERS.some(([k]) => q[k]));
  $("#cnt").textContent = `Znaleziono: ${items.length} ćwiczeń`;
  $("#exlist").innerHTML = items.map(x => `
    <div class="item tap" data-ex="${x.id}"><span class="star">${x.fav ? ic("fav", 16) : ""}</span>
      <div class="nm"><b>${S.pending[x.id] && S.pending[x.id].length ? ic("pencil", 15) + " " : ""}${esc(x.name)}</b>
      <span class="muted small">${esc(x.part)}${x.used ? " · " + x.used + "×" : ""}</span></div><span class="muted">›</span></div>`).join("")
    || `<div class="item muted">Brak ćwiczeń dla tych filtrów.</div>`;
}
function openExercise(id, prefill = null) { S.ex = id; S.prefill = prefill; S.tab = "train"; render(); window.scrollTo(0, 0); }

/* ---------------- TRENING: ćwiczenie ---------------- */
function renderExercise() {
  const x = call("exercise", S.ex), pre = Object.assign({}, x.prefill, S.prefill || {});
  S.prefill = null;
  const tfield = k => k === "t";
  main().innerHTML = `
  <button class="ghost back" id="back">‹ Lista ćwiczeń</button>
  <div class="card">
    <div class="row"><h2 class="grow">${esc(x.name)}</h2>
      <button class="ghost icbtn" id="fav" aria-label="Ulubione">${ic(x.fav ? "fav" : "fav0", 26)}</button></div>
    <div class="desc">${esc(x.desc)}</div>
    ${x.quests.map(q => `<div class="quest-banner">◆ Zadanie ${q.kind}: ${esc(q.text)} (postęp ${q.prog} / ${q.target})</div>`).join("")}
    <div class="muted small">${esc(x.tags)}</div>
    ${x.recs.length ? `<div class="small cyan" style="margin-top:6px">${ic("star", 14)} Rekordy: ${x.recs.map(r => esc(r.label) + ": " + esc(r.value)).join(" · ")}</div>` : `<div class="small muted" style="margin-top:6px">Brak rekordów - pierwszy zapis ustanowi punkt odniesienia.</div>`}
    ${x.medal ? `<div class="row small exmedal">${drawMedal(S.T, x.medal.tier, x.medal.icon, x.medal.earned, 12)}<span class="grow ${pl(x.medal.tier)}" style="color:${x.medal.color};font-weight:600">${esc(x.medal.text)}</span></div>` : ""}
  </div>
  <div class="card">
    <h3>DODAJ SERIE</h3>
    <div class="muted small">${esc(x.hint)}</div>
    <div class="fields">${x.fields.map(f => `<div><label for="f_${f.key}">${esc(f.label)}</label>
      <input id="f_${f.key}" inputmode="${tfield(f.key) ? "text" : "decimal"}" autocomplete="off" value="${esc(pre[f.key] ?? "")}"></div>`).join("")}</div>
    ${x.fields.some(f => f.key === "t") ? `<button class="wide sw-open" id="swopen">${ic("stopwatch", 20)}Stoper – zmierz czas</button>` : ""}
    <div class="row"><button class="primary" id="add">＋ Dodaj serie</button>
      <input type="date" id="exdate" value="${S.date || today()}" max="${today()}" style="flex:none;width:auto"></div>
  </div>
  <div class="list sets" id="sets"></div>
  <div class="card" id="prev" style="margin-top:10px"></div>
  <button class="primary wide" id="save">ZAKOŃCZ ĆWICZENIE – ZGARNIJ XP</button>`;
  $("#back").onclick = () => { S.ex = null; render(); };
  $("#fav").onclick = () => { call("toggle_fav", x.id); renderExercise(); };
  $("#add").onclick = () => addSets(x);
  if ($("#swopen")) $("#swopen").onclick = () => stopwatchSheet(sec => { $("#f_t").value = fmtTime(sec); });
  $("#exdate").onchange = e => { S.date = e.target.value; updateSets(); };
  main().querySelectorAll(".fields input").forEach(i => i.addEventListener("keydown", e => { if (e.key === "Enter") addSets(x); }));
  $("#sets").onclick = e => { const b = e.target.closest("[data-del]"); if (b) { S.pending[S.ex].splice(+b.dataset.del, 1); savePending(); updateSets(); } };
  $("#save").onclick = saveExercise;
  updateSets();
}
function addSets(x) {
  const vals = {};
  x.fields.forEach(f => (vals[f.key] = $("#f_" + f.key).value));
  const r = call("read_set", x.id, JSON.stringify(vals));
  if (!r.ok) return toast(r.error, 4000);
  const p = (S.pending[x.id] = S.pending[x.id] || []);
  for (let i = 0; i < r.n; i++) p.push(r.set);
  savePending();
  if ($("#f_n")) $("#f_n").value = "1";
  FX.play("add"); FX.vibrate(15);
  updateSets();
  const last = $("#sets .item:last-child"); if (last) last.classList.add("pop");
}
function updateSets() {
  const sets = S.pending[S.ex] || [];
  const r = call("preview", S.ex, JSON.stringify(sets), S.date || today());
  $("#sets").innerHTML = r.sets.map((s, i) => `<div class="item"><span class="muted" style="flex:none;width:22px">${i + 1}.</span>
    <div class="nm">${esc(s.text)}</div><b class="gold" style="flex:none">+${s.xp}</b>
    <button class="ghost icbtn" data-del="${i}" aria-label="Usuń serię">${ic("close", 15)}</button></div>`).join("");
  $("#sets").style.display = sets.length ? "" : "none";
  $("#prev").innerHTML = sets.length ? r.lines.map(l => `<div class="xpline ${l.startsWith("★") || l.startsWith("▲") ? "gold" : ""}">${esc(l)}</div>`).join("") +
      `<div class="xpline" style="font-weight:800;font-size:17px;margin-top:6px">RAZEM: ≈ ${r.total} XP</div>` : `<span class="muted">Dodaj serie, aby zobaczyć szacowane XP.</span>`;
  $("#save").disabled = !sets.length;
  $("#save").style.opacity = sets.length ? 1 : .45;
}
function saveExercise() {
  const sets = S.pending[S.ex] || [];
  if (!sets.length) return;
  const r = call("save", S.ex, JSON.stringify(sets), S.date || today());
  if (!r.ok) return toast(r.error, 4000);
  delete S.pending[S.ex]; savePending();
  refreshHeader();
  reward({ xp: r.xp, lines: r.lines, up: r.level_up });
  renderExercise();
}

/* ---------------- okna ---------------- */
function sheet(html, onReady) {
  $("#sheet").innerHTML = html; $("#modal").hidden = false;
  if (onReady) onReady($("#sheet"));
}
function closeSheet() { if (S.onClose) { const f = S.onClose; S.onClose = null; f(); } $("#modal").hidden = true; $("#sheet").innerHTML = ""; }
$("#modal").addEventListener("click", e => { if (e.target.id === "modal") closeSheet(); });
function infoSheet(title, text) {
  sheet(`<h2>${title === "Gotowe" ? ic("check", 22) : ""}${esc(title)}</h2><pre class="txt small">${esc(text)}</pre><div class="btns"><button id="c">OK</button></div>`, s => ($("#c", s).onclick = closeSheet));
}
/* v2.3: co przyniósł zapis (nowe odznaki z poziomem 0-5, rekord, zadanie) - do dźwięku, wibracji i cząsteczek */
function rewardKinds(lines) {
  const names = (S.T || []).map(t => t[0]), r = { tier: -1, rec: false, quest: false, tiers: [] };
  lines.forEach(([t], i) => {
    const m = /^★ Nowa odznaka: .* - (\S+)$/.exec(t);
    if (m && names.includes(m[1])) { r.tiers[i] = names.indexOf(m[1]); r.tier = Math.max(r.tier, r.tiers[i]); }
    if (/REKORD|★ Rekord/.test(t)) r.rec = true;
    if (t.startsWith("✔ Zadanie")) r.quest = true;
  });
  return r;
}
function reward({ xp, lines, up, head, loot, sub, again }) {
  const k = rewardKinds(lines);
  const snd = k.tier >= 0 ? "badge" + k.tier : up ? "level" : k.rec ? "record" : k.quest ? "quest" : "save";
  if (!again) {                                       // ponowne otwarcie (Beta 1.8) - bez dźwięków i wibracji
    FX.play(snd);                                     // v2.3: dźwięk przed rysowaniem okna (bez opóźnienia)
    FX.vibrate(k.tier >= 0 || up ? [60, 50, 140] : k.rec ? [40, 40, 90] : 30);
  }
  sheet(`<div class="muted" style="text-align:center">${esc(head || "Ćwiczenie zapisane!")}</div>
    ${sub ? `<div class="muted small" style="text-align:center">${esc(sub)}</div>` : ""}
    <div class="big" id="rxp">+${xp} XP</div>
    ${up ? `<div class="lvlup" style="color:${up.color}">▲ ${esc(up.text)}<div class="small">Ranga: ${esc(up.title)}</div></div>` : ""}
    ${lines.map(([t, c], i) => `<div class="xpline rline${k.tiers[i] >= 0 ? " bline " + pl(k.tiers[i]) : ""}" style="color:${c};--i:${Math.min(i, 12)}">${t.startsWith("✔ ") ? ic("check", 15) + " " + esc(t.slice(2)) : esc(t)}</div>`).join("")}
    ${loot && typeof lootHtml === "function" ? lootHtml(loot) : ""}
    <div class="btns"><button class="primary" id="ok">Super!</button></div>`, s => {
    $("#ok", s).onclick = closeSheet;
    if (loot && typeof lootBind === "function") lootBind(s, loot);
  });
  if (again) return;
  if (loot) {                                         // v3.0 Beta 1.8: jeden dźwięk monet i jeden łupu, bez serii
    if (loot.coins) setTimeout(() => FX.play("coin"), 450);
    if (loot.items.length || loot.eggs.length || loot.special.length) setTimeout(() => FX.play("loot"), 800);
  }
  FX.countUp($("#rxp"), xp);
  if (up && snd !== "level") setTimeout(() => FX.play("level"), 1000);
  if (lines.some(([t]) => t.startsWith("RPG:"))) setTimeout(() => FX.play("coin"), 450);          // v3.0: monety
  if (lines.some(([t]) => /^(Łup|Jajko|Skarb|Uranit)/.test(t))) setTimeout(() => FX.play("loot"), 800);   // v3.0: łup
  const petUp = lines.findIndex(([t]) => t.startsWith("▲ Pet "));                 // v3.0 Beta 1.4: awans peta
  if (petUp >= 0) setTimeout(() => {
    FX.play("petLevel");
    const el = document.querySelectorAll("#sheet .rline")[petUp];
    if (el) { el.classList.add("petup"); const rc = el.getBoundingClientRect(); FX.burst("pet", { x: rc.left + 40, y: rc.top + rc.height / 2 }); }
  }, 1250);
  setTimeout(() => {                                  // cząsteczki z miejsca „+XP” (po wysunięciu okna)
    const b = $("#rxp"); if (!b) return;
    const rc = b.getBoundingClientRect(), o = { x: rc.left + rc.width / 2, y: rc.top + rc.height / 2 };
    if (k.tier >= 0) FX.burst(k.tier, o);
    if (k.rec) FX.burst("record", o);
    if (up) FX.burst("level", Object.assign({ color: up.color }, o));
  }, 240);
}
function confirmSheet(title, text, okLabel, onOk, danger = true) {
  sheet(`<h2>${esc(title)}</h2><pre class="txt small">${esc(text)}</pre>
    <div class="btns"><button id="no">Anuluj</button><button class="${danger ? "danger" : "primary"}" id="yes">${esc(okLabel)}</button></div>`,
    s => { $("#no", s).onclick = closeSheet; $("#yes", s).onclick = () => { closeSheet(); onOk(); }; });
}

/* ---------------- ZADANIA ---------------- */
function renderQuests() {
  const groups = call("quests");
  main().innerHTML = groups.map(g => `
    <div class="dayhead"><span>${g.title.toUpperCase()}</span><span>⟳ ${esc(g.reset)}</span></div>
    ${g.items.map((q, i) => `<div class="card qcard ${q.done ? "done" : ""}" data-q="${g.kind}:${i}">
      <div class="qhead"><b>${q.done ? ic("check", 17) + " " : ""}${esc(q.text)}</b><span class="qxp">${q.claimed ? "ODEBRANO " : ""}+${q.xp} XP<br><span class="qstars">${ic("star", 13).repeat(q.diff)}${ic("star0", 13).repeat(3 - q.diff)}</span></span></div>
      <div class="pbar"><i style="width:${Math.min(100, 100 * q.prog / q.target)}%;background:${q.done ? "var(--green)" : "var(--cyan)"}"></i></div>
      <div class="muted small" style="margin-top:4px">${q.prog} / ${q.target}${q.ex && !q.done ? " · dotknij, aby przejść do ćwiczenia" : ""}</div></div>`).join("")}`).join("") +
    `<div class="muted small" style="padding:6px">Zadania z ćwiczeniami dotyczą Twoich najsłabszych partii ciała (najniższe poziomy w Postać → Atrybuty). Wymagania są dobierane do Twoich rekordów; seria będąca wielokrotnością wymogu liczy się kilka razy. Nagroda trafia na konto automatycznie.</div>`;
  main().onclick = e => {
    const c = e.target.closest("[data-q]"); if (!c) return;
    const [kind, i] = c.dataset.q.split(":"); const q = groups.find(g => g.kind === kind).items[+i];
    if (q.ex) openExercise(q.ex, q.done ? null : q.prefill); else { S.tab = "train"; S.ex = null; render(); }
  };
}

/* ---------------- HISTORIA: lista i kalendarz ---------------- */
/* v2.1.1: każda inna seria w osobnej linii (identyczne połączone: „3 × 8 powt. × 60 kg”), dotknięcie - szczegóły. */
const HIST_LINES = 5;
function histItem(x) {
  const ls = x.lines || [], more = ls.length > HIST_LINES ? ls.length - (HIST_LINES - 1) : 0;
  const shown = more ? ls.slice(0, HIST_LINES - 1) : ls;
  const sus = x.sus && x.sus.length;                // wpis wymagający weryfikacji - czerwony (Beta 1.13: nazewnictwo B5)
  return `<div class="item tap hitem${sus ? " sus" : ""}" data-i="${x.i}"><span class="muted small" style="flex:none;width:38px">${x.time || ""}</span>
    <div class="nm"><b>${x.dungeon ? ic("swords", 15) + " " : ""}${esc(x.name)}</b>${sus ? `<span class="small susTag">${x.st === "invalid" ? "wpis niemożliwy" : "do weryfikacji"}</span>` : x.st === "unverified" ? `<span class="small unvTag">czas niezweryfikowany</span>` : ""}
    ${shown.length ? `<div class="sets-lines">${shown.map(l => `<span>${esc(l)}</span>`).join("")}${more ? `<span class="muted">+ jeszcze ${more} (dotknij)</span>` : ""}</div>` : ""}
    ${x.recs.length ? `<span class="small gold">${ic("star", 13)} ${esc(x.recs.join(", "))}</span>` : ""}</div>
    <div style="flex:none;text-align:right"><b class="green">+${x.xp + x.bonus}</b>${x.bonus ? `<div class="muted small">bonus ${x.bonus}</div>` : ""}${x.nsets > 1 ? `<div class="muted small">${x.nsets} serii</div>` : ""}</div></div>`;
}
function entrySheet(i, after) {
  const e = call("entry", i);
  if (!e.ok) return infoSheet("Wpis", e.error);
  sheet(`<h2${e.sus && e.sus.length ? ' class="neg"' : ""}>${e.dungeon ? ic("swords", 20) : ""}${esc(e.name)}</h2><div class="muted small">${esc(e.date)}${e.time ? ", godz. " + esc(e.time) : ""}</div>
    ${e.sus && e.sus.length ? `<div class="susbox small"><b>${e.st === "invalid" ? "Wpis technicznie niemożliwy (invalid)" : "Wpis wymaga weryfikacji (review)"}</b>${e.sus.map(s => `<div>• ${esc(s)}</div>`).join("")}<div class="muted">Oznaczenie (czerwony dzień i czerwony numer poziomu) zniknie po cofnięciu tych wpisów. Jeśli to pomyłka we wpisie - cofnij go i wpisz ponownie. XP wpisu się nie zmienia.</div><div class="muted">${NOTE_REL}</div></div>` : ""}
    ${e.unv && e.unv.length ? `<div class="small softbox">${ic("info", 14)}${esc(e.unv.join(", "))} - premia ukończenia dungeonu i rzadki łup były wstrzymane, XP etapów zostaje. To nie jest zarzut.</div>` : ""}
    ${e.soft && e.soft.length ? `<div class="small softbox">${ic("info", 14)}Sprawdź, czy nie ma tu pomyłki: ${esc(e.soft.join(", "))}. To tylko podpowiedź (info) - nie oznacza wpisu na czerwono.</div>` : ""}
    ${e.sets.length ? `<div class="list sets" style="margin-top:10px">${e.sets.map((s, k) => `<div class="item"><span class="muted" style="flex:none;width:26px">${k + 1}.</span><div class="nm">${esc(s)}</div></div>`).join("")}</div>` : ""}
    ${e.summary.map(s => `<div class="small" style="margin-top:6px">${esc(s)}</div>`).join("")}
    <div class="card" style="margin-top:10px"><div class="row"><b class="grow">XP z tego wpisu</b><b class="green" style="flex:none">+${e.xp}</b></div>
      ${e.xp_rows.map(([l, v]) => `<div class="row small"><span class="grow muted">${esc(l)}</span><span style="flex:none">+${v}</span></div>`).join("")}</div>
    ${e.recs.length ? `<div class="small gold">${ic("star", 14)} Rekordy: ${esc(e.recs.join(", "))}</div>` : ""}
    ${e.rpg && e.rpg.length ? `<details class="rpgrw"><summary>${ic("rpg", 15)}Nagrody RPG</summary>${e.rpg.map(([t, c]) => `<div class="small" style="color:${c}">${esc(t)}</div>`).join("")}</details>` : ""}
    ${e.lock ? `<div class="small lockwhy">${ic("lock", 14)}${esc(e.lock)} Założenie przedmiotu nie blokuje cofania - blokuje je sprzedaż, zużycie albo wydanie nagrody.</div>` : ""}
    <div class="btns">${e.quest ? "" : `<button class="danger" id="eundo" ${e.lock ? "disabled" : ""}>Cofnij ten wpis…</button>`}<button id="ex">Zamknij</button></div>`, s => {
    $("#ex", s).onclick = closeSheet;
    if ($("#eundo", s) && !e.lock) $("#eundo", s).onclick = () => askUndo(i, after);
  });
}
function askUndo(i, after) {
  if (getRun()) return toast("Trwa dungeon - cofanie wpisów jest dostępne po jego zakończeniu.", 4000);
  const p = call("undo_preview", i);
  if (!p.ok) return infoSheet(p.locked ? "Nie można cofnąć" : "Wpis", p.error);
  confirmSheet(p.title, p.text, "Cofnij wpis", () => { const r = call("undo", i); if (r.ok) { toast("Wpis cofnięty."); refreshHeader(); after(); } });
}
function renderHistory() {
  const seg = `<div class="seg"><button data-hv="cal" class="${S.hview === "cal" ? "on" : ""}">Kalendarz</button><button data-hv="list" class="${S.hview === "list" ? "on" : ""}">Lista wpisów</button></div>`;
  if (S.hview === "cal") renderCalendar(seg); else renderHistList(seg);
  const inner = main().onclick;
  main().onclick = e => {
    const b = e.target.closest("[data-hv]");
    if (b) { S.hview = b.dataset.hv; render(); return; }
    if (inner) inner(e);
  };
}
function renderHistList(seg) {
  const h = call("history", 600);
  const days = [];
  h.items.forEach(x => { if (!days.length || days[days.length - 1].date !== x.date) days.push({ date: x.date, items: [], xp: 0 }); const d = days[days.length - 1]; d.items.push(x); d.xp += x.xp + x.bonus; });
  main().innerHTML = seg + `<div class="muted small" style="padding:0 4px 4px">Wpisów: ${h.total}. Dotknij wpisu, aby zobaczyć wszystkie serie (tam też cofniesz wpis).</div>` +
    days.map(d => `<div class="dayhead${d.items.some(x => x.sus && x.sus.length) ? " sus" : ""}"><span>${d.date}</span><span class="green">+${d.xp} XP</span></div><div class="list">` + d.items.map(histItem).join("") + `</div>`).join("");
  main().onclick = e => { const it = e.target.closest("[data-i]"); if (it) entrySheet(+it.dataset.i, renderHistory); };
}
const CAL_KIND_FG = { train: "var(--green)", light: "#8fd3b0", rest: "#86adff", off: "var(--muted)", future: "var(--muted)" };
function renderCalendar(seg) {
  const c = call("calendar", S.calMonth || "");
  S.calMonth = c.month;
  if (!S.calSel) S.calSel = today();
  const cells = [];
  c.days.forEach((d, k) => {
    const icons = (d.rec ? ic("star", 10) : "") + (d.dg ? ic("swords", 10) : "");
    cells.push(`<button class="cday k-${d.kind}${d.kind === "train" ? " l" + d.lvl : ""}${d.inm ? "" : " out"}${d.today ? " now" : ""}${d.d === S.calSel ? " sel" : ""}${d.sus ? " sus" : ""}" data-day="${d.d}">
      <b>${d.day}</b>${icons ? `<i>${icons}</i>` : ""}${d.xp > 0 ? `<small>+${d.xp}</small>` : d.kind === "rest" ? `<small class="rg">reg.</small>` : ""}</button>`);
    if (k % 7 === 6) { const n = c.weeks[(k - 6) / 7]; cells.push(`<div class="cweek ${n >= 3 ? "gold" : n ? "" : "muted"}"><b>${n}/7</b><small>tren.</small></div>`); }
  });
  main().innerHTML = seg + `<div class="card">
    <div class="calnav"><button data-cm="${c.prev}" aria-label="Poprzedni miesiąc">${ic("chevL", 16)}</button><h2>${esc(c.title)}</h2><button data-cm="${c.next}" aria-label="Następny miesiąc">${ic("chevR", 16)}</button><button data-cm="" class="ghost">Dziś</button></div>
    <div class="muted small" style="margin:4px 0 8px">${esc(c.summary)}</div>
    <div class="cal">${["Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"].map((w, i) => `<span class="${i > 4 ? "we" : ""}">${w}</span>`).join("")}<span>Tydz.</span>${cells.join("")}</div>
    <div class="legend small"><span><i class="k-train l0"></i><i class="k-train l1"></i><i class="k-train l2"></i><i class="k-train l3"></i> trening (jaśniej = więcej XP)</span>
      <span><i class="k-light"></i> lekka aktywność</span><span><i class="k-rest"></i> regeneracja</span><span><i class="k-off"></i> przerwa</span>
      <span class="gold">${ic("star", 13)} rekord · ${ic("swords", 13)} dungeon · złota ramka = dziś</span>${c.days.some(x => x.sus) ? `<span class="neg"><i class="sus"></i> czerwony dzień = wpisy do weryfikacji</span>` : ""}</div></div>
    <div id="cday"></div>`;
  showCalDay();
  main().onclick = e => {
    const m = e.target.closest("[data-cm]");
    if (m) { S.calMonth = m.dataset.cm; if (!m.dataset.cm) S.calSel = today(); render(); return; }
    const d = e.target.closest("[data-day]");
    if (d) { S.calSel = d.dataset.day; if (d.classList.contains("out")) S.calMonth = d.dataset.day.slice(0, 8) + "01"; render(); return; }
    const it = e.target.closest("[data-i]");
    if (it) entrySheet(+it.dataset.i, render);
  };
}
function showCalDay() {
  const d = call("calendar_day", S.calSel);
  $("#cday").innerHTML = `<div class="card${d.sus && d.sus.length ? " susday" : ""}"><h2>${esc(d.title)}</h2>
    <div style="color:${CAL_KIND_FG[d.kind]};font-weight:700">${esc(d.kind_text)}</div>
    <pre class="txt muted small" style="margin-top:4px">${esc(d.text)}</pre>
    ${d.sus && d.sus.length ? `<div class="susbox small"><b>Dzień z wpisami wymagającymi weryfikacji</b>${d.sus.map(s => `<div>• ${esc(s)}</div>`).join("")}<div class="muted">Czerwone wpisy poniżej - oznaczenie zniknie po ich cofnięciu. ${NOTE_REL}</div></div>` : ""}</div>` +
    (d.items.length ? `<div class="list">${d.items.map(histItem).join("")}</div><div class="muted small" style="padding:6px 4px">Dotknij wpisu, aby zobaczyć wszystkie serie albo go cofnąć.</div>` : "") +
    (d.recs.length ? `<div class="card gold small" style="margin-top:10px"><b>${ic("star", 14)} Rekordy tego dnia:</b>${d.recs.map(r => `<div>${esc(r)}</div>`).join("")}</div>` : "");
}

/* ---------------- DUNGEONY ---------------- */
const NOTE_REL = "Kontrola wykrywa anomalie w danych i nie potwierdza samodzielnie, czy trening został wykonany. Nietypowy wynik nie jest automatycznie dowodem oszustwa.";   // Beta 1.13 (B5)
function getRun() { try { return JSON.parse(localStorage.getItem(pk(KEY_RUN)) || "null"); } catch (e) { return null; } }
function setRun(o) { if (o) localStorage.setItem(pk(KEY_RUN), JSON.stringify(o)); else localStorage.removeItem(pk(KEY_RUN)); updateNavRun(); }
function updateNavRun() { const i = $("#ndg"); if (i) i.innerHTML = getRun() ? ic("stopwatch", 13) : ""; }
/* Beta 1.13: stan wyprawy trzyma profil (Python) - widok w localStorage tylko go pokazuje. Po odświeżeniu, na innym
   ekranie albo gdy wyprawę zamknięto gdzie indziej, widok jest uzgadniany z profilem. */
function runFromServer(a) { return a && a.run ? { run: a.run, xps: a.xps || [], kg: {}, stages: a.stages, name: a.name, color: a.color, tier: a.tier, cdg: a.custom } : null; }
function syncRun() {
  const a = call("dungeon_active"), R = getRun();
  if (!a.run) { if (R) setRun(null); return null; }
  if (!R || !R.run || R.run.rid !== a.run.rid) { const n = runFromServer(a); setRun(n); return n; }
  R.run = a.run; R.xps = a.xps || R.xps; return R;
}
let dgLock = null;
async function keepAwake(on) {                       /* Beta 1.13: ekran nie gaśnie w trakcie dungeonu (czas mierzy aplikacja) */
  try {
    if (on && !dgLock && document.visibilityState === "visible") { dgLock = await wakeLock(); if (dgLock) dgLock.addEventListener("release", () => { dgLock = null; }); }
    if (!on && dgLock) { const w = dgLock; dgLock = null; await w.release(); }
  } catch (e) { dgLock = null; }
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && getRun()) keepAwake(true); });
function renderDungeons() { const R = syncRun(); if (R) return renderRun(R); keepAwake(false); S.dg ? renderDgPreview() : renderDgList(); }
const DG_KEYS = (ci) => ({ "Kategoria": x => [ci(x), x.base, x.tier], "Trudność ↑": x => [x.tier, ci(x), x.base], "Trudność ↓": x => [-x.tier, ci(x), x.base],
  "Maks. XP ↓": x => [-x.est], "Rekord czasu": x => [x.rect ?? 1e12, x.name], "Nazwa": x => [x.name] });
function renderDgList() {
  const L = call("dungeons"), q = S.dq;
  if (!q.sort) q.sort = L.sorts[0];
  main().innerHTML = `<div class="card">
    <input id="dq" type="search" placeholder="Szukaj dungeonu…" value="${esc(q.text)}">
    <div class="row" style="margin-top:8px"><select id="dcat">${opts(L.cats, q.cat, "Kategoria: wszystkie")}</select><select id="dtier">${opts(L.tiers, q.tier, "Poziom: wszystkie")}</select></div>
    <div class="chips"><button class="chip ${q.fav ? "on" : ""}" id="dfav">${ic("fav", 15)}Ulubione</button>
      <select id="dsort" class="chip" style="width:auto">${L.sorts.map(s => `<option ${s === q.sort ? "selected" : ""}>${s}</option>`).join("")}</select></div>
    <div class="muted small" id="dcnt"></div></div>
    <div class="list" id="dlist"></div>
    <div class="muted small" style="padding:8px 4px">1 podejście dziennie na każdy dungeon. Ukończenie całości mnoży XP etapów (Brąz ×1.20 … Elita ×1.75), szybsze przejście bije rekord czasu.</div>`;
  const ci = x => L.cats.indexOf(x.cat);
  const fill = () => {
    const ws = words(q.text);
    const items = L.items.filter(x => (!q.cat || x.cat === q.cat) && (!q.tier || x.tname === q.tier) && (!q.fav || x.fav) && ws.every(w => x.search.includes(w)));
    const key = DG_KEYS(ci)[q.sort] || DG_KEYS(ci)["Kategoria"];
    items.sort((a, b) => cmp(key(a), key(b)));
    $("#dcnt").textContent = `Dungeonów: ${items.length}`;
    $("#dlist").innerHTML = items.map(x => `<div class="item tap" data-dg="${x.id}"><span class="star">${x.fav ? ic("fav", 16) : ""}</span>
      <div class="nm"><b class="${pl(x.tier)}" style="color:${x.color}">${esc(x.name)}</b><span class="muted small">${esc(x.cat)} · ${x.n} etapów · ~${x.xp} XP${x.rec ? " · rekord " + x.rec : ""}${x.clears ? " · pokonano " + x.clears + "×" : ""}</span></div>
      ${x.used ? `<span class="green small" style="flex:none">${ic("check", 14)} dziś</span>` : `<span class="muted">›</span>`}</div>`).join("") || `<div class="item muted">Brak dungeonów dla tych filtrów.</div>`;
  };
  $("#dq").oninput = e => { q.text = e.target.value; fill(); };
  $("#dcat").onchange = e => { q.cat = e.target.value; fill(); };
  $("#dtier").onchange = e => { q.tier = e.target.value; fill(); };
  $("#dsort").onchange = e => { q.sort = e.target.value; fill(); };
  $("#dfav").onclick = e => { q.fav = !q.fav; e.currentTarget.classList.toggle("on"); fill(); };
  $("#dlist").onclick = e => { const it = e.target.closest("[data-dg]"); if (it) { S.dg = it.dataset.dg; render(); window.scrollTo(0, 0); } };
  fill();
}
function renderDgPreview() {
  const p = call("dungeon", S.dg);
  if (!p.ok) { S.dg = null; return renderDgList(); }
  main().innerHTML = `<button class="ghost back" id="dback">‹ Dungeony</button>
  <div class="card"><div class="row"><h2 class="grow"><span class="${pl(p.tier)}" style="color:${p.color}">${esc(p.name)}</span></h2>
    <button class="ghost icbtn" id="dstar" aria-label="Ulubione">${ic(p.fav ? "fav" : "fav0", 26)}</button></div>
    <div class="small">${esc(p.cat)} · poziom <b class="${pl(p.tier)}" style="color:${p.color}">${esc(p.tname)}</b> · sprzęt: ${esc(p.gear)}</div></div>
  <div class="list">${p.stages.map((s, i) => `<div class="item tap" data-sx="${s.ex}"><span class="muted" style="flex:none;width:22px">${i + 1}.</span><div class="nm">${esc(s.name)}<span class="muted small exinfo">${ic("info", 13)} dotknij, aby zobaczyć opis</span></div><b style="flex:none">${esc(s.text)}</b></div>`).join("")}</div>
  <div class="card" style="margin-top:10px">${p.info.map(l => `<div class="small" style="margin:2px 0">${esc(l)}</div>`).join("")}</div>
  <button class="primary wide" id="dgo" ${p.used ? "disabled" : ""}>${p.used ? "PODEJŚCIE WYKORZYSTANE – RESET O PÓŁNOCY" : "WEJDŹ DO DUNGEONU"}</button>`;
  $("#dback").onclick = () => { S.dg = null; render(); };
  $("#dstar").onclick = () => { call("dungeon_fav", p.id); renderDgPreview(); };
  main().onclick = e => { const it = e.target.closest("[data-sx]"); if (it) exInfoSheet(+it.dataset.sx); };
  $("#dgo").onclick = () => {
    if (p.used) return;
    confirmSheet("Wejść do dungeonu?", `${p.name}\n\nPodejście liczy się od startu (1 dziennie). Czas będzie mierzony. Zaczynamy?`, "Wchodzę!", () => {
      const r = call("dungeon_start", p.id, devId());
      if (!r.ok) {
        if (r.active) { setRun(runFromServer(r.active)); S.dg = null; render(); window.scrollTo(0, 0); }
        return toast(r.error, 5000);
      }
      setRun(runFromServer(r));
      refreshHeader(); render(); window.scrollTo(0, 0);
    }, false);
  };
}
function renderRun(R) {
  const run = R.run, n = R.stages.length;
  main().innerHTML = `<div class="card runhead"><div class="muted small">DUNGEON W TOKU</div><h2><span class="${pl(R.tier)}" style="color:${R.color}">${esc(R.name)}</span></h2>
    <div class="stopwatch" id="sw">${fmtTime(Date.now() / 1000 - run.start)}</div>
    <div class="muted small">Etap ${Math.min(run.done + 1, n)} z ${n} · zdobyte XP w tym dungeonie: ${Math.round(run.total)}</div></div>
    <div class="list">${R.stages.map((s, i) => {
      const nm = `<b class="exname" data-sx="${s.ex}">${esc(s.name)} ${ic("info", 14)}</b>`;        // v2.3.1: opis ćwiczenia
      if (i < run.done) return `<div class="item"><span style="flex:none;width:22px">${ic("check", 18)}</span><div class="nm">${nm}<span class="muted small">${esc(s.text)}</span></div><b class="gold" style="flex:none">+${R.xps[i] ?? ""}</b></div>`;
      if (i > run.done) return `<div class="item fut"><span style="flex:none;width:22px">${i + 1}.</span><div class="nm">${nm}<span class="small">${esc(s.text)}</span></div></div>`;
      return `<div class="item cur"><span class="gold" style="flex:none;width:22px">${i + 1}.</span><div class="nm">${nm}<span class="gold">${esc(s.text)}</span>
        ${s.needs.length ? `<div class="fields">${s.needs.includes("kg") ? `<div><label for="dkg">Ciężar (kg)</label><input id="dkg" inputmode="decimal" value="${esc((R.kg || {})[i] ?? s.kg)}"></div>` : ""}
          ${s.needs.includes("t") ? `<div><label for="dt">Czas (m:ss)${s.req_t ? " *" : " – opcj."}</label><input id="dt" inputmode="text" placeholder="np. 25:30"></div>` : ""}</div>` : ""}
        <button class="primary" id="dstage" style="margin-top:8px">${ic("tick", 16)}Zrobione</button></div></div>`;
    }).join("")}</div>
    ${run.done >= n ? `<button class="primary wide" id="dfin" style="margin-top:10px">ZAKOŃCZ – ODBIERZ PREMIĘ</button><div class="muted small" style="padding:4px">Dotknij po wykonaniu ostatniego etapu - czas przejścia liczy się do tej chwili.</div>` : ""}
    <button class="danger wide" id="dgive" style="margin-top:10px">Poddaj się</button>
    <div class="muted small" style="padding:8px 4px">Zaznaczaj etapy na bieżąco - czas mierzy aplikacja (ekran nie gaśnie w trakcie dungeonu). Możesz przełączać zakładki, a nawet zamknąć aplikację - wyprawa poczeka w profilu, ale czasu po zamknięciu nie da się potwierdzić.</div>`;
  keepAwake(true);
  every(500, () => { const sw = $("#sw"); if (sw) sw.textContent = fmtTime(Date.now() / 1000 - run.start); });
  main().onclick = e => { const it = e.target.closest("[data-sx]"); if (it) exInfoSheet(+it.dataset.sx); };
  if ($("#dkg")) $("#dkg").oninput = e => { R.kg = R.kg || {}; R.kg[run.done] = e.target.value; setRun(R); };
  if ($("#dstage")) $("#dstage").onclick = () => {
    if (Date.now() - (renderRun.lastStage || 0) < 1200) return;   // Beta 1.13: podwójne dotknięcie nie zalicza kolejnego etapu
    const vals = {};
    if ($("#dkg")) vals.kg = $("#dkg").value;
    if ($("#dt")) vals.t = $("#dt").value;
    const r = call("dungeon_stage", JSON.stringify({ rid: run.rid }), run.done, JSON.stringify(vals));
    if (!r.ok) { if (r.gone) { syncRun(); render(); } return toast(r.error, 4000); }
    renderRun.lastStage = Date.now();
    R.run = r.run; R.xps.push(r.xp); setRun(R); refreshHeader();
    // Beta 1.13: ostatni etap też jest kontrolowany - wyprawa nie kończy się sama (można go zaznaczyć na zapas i zakończyć po wykonaniu)
    toast(r.last ? `Ostatni etap zapisany: +${r.xp} XP - dotknij „Zakończ”, gdy go wykonasz.` : `Etap ukończony: +${r.xp} XP`, r.last ? 4500 : 2500);
    FX.play("stage"); FX.vibrate(25); render();
  };
  if ($("#dfin")) $("#dfin").onclick = () => finishRun(true);
  $("#dgive").onclick = () => {
    if (run.done >= n) return finishRun(true);
    const t = run.done === 0 ? "Nie ukończono żadnego etapu - podejście przepadnie bez XP. Poddać się?" : "XP za ukończone etapy zostanie zachowane, ale bez mnożnika za całość. Poddać się?";
    confirmSheet("Poddać się?", t, "Poddaję się", () => finishRun(false));
  };
}
/* v2.3.1: opis ćwiczenia z etapu dungeonu (lista etapów i trwające przejście) - bez wychodzenia z dungeonu */
function exInfoSheet(id) {
  if (!id) return;
  const x = call("exercise", id);
  sheet(`<h2>${esc(x.name)}</h2><div class="desc">${esc(x.desc)}</div>
    <div class="muted small">${esc(x.tags)}</div>
    ${x.hint ? `<div class="small" style="margin-top:8px"><b>Jak wpisywać:</b> ${esc(x.hint)}</div>` : ""}
    ${x.recs.length ? `<div class="small cyan" style="margin-top:8px">${ic("star", 14)} Twoje rekordy: ${x.recs.map(r => esc(r.label) + ": " + esc(r.value)).join(" · ")}</div>` : ""}
    <div class="btns"><button class="primary" id="exok">Zamknij</button></div>`, s => ($("#exok", s).onclick = closeSheet));
}
function finishRun(cleared) {
  const R = getRun(); if (!R) return;
  const r = call("dungeon_finish", JSON.stringify({ rid: R.run.rid }), cleared);
  if (!r.ok) { toast(r.error, 5000); if (!syncRun()) { keepAwake(false); refreshHeader(); } if (S.tab === "rpg") render(); return; }
  setRun(null); refreshHeader(); keepAwake(false);
  if (R.cdg) { S.dg = null; S.cdg = typeof R.cdg === "string" ? R.cdg : String(R.run.dg || "").replace(/^cu:/, ""); } else S.dg = R.run.dg;   // własny dungeon - jego podgląd
  if (S.tab === "rpg") render();
  if (r.empty) infoSheet("Dungeon", "Brak ukończonych etapów - brak XP.");
  else {
    /* v3.0 Beta 1.8: ekran nagród z zapisanego już wyniku - zapamiętany w pamięci, żeby dało się go otworzyć ponownie
       (Dungeony → „Ostatnie nagrody”) bez żadnego ponownego losowania i wypłaty */
    const data = { xp: r.xp, lines: r.lines, up: r.level_up, head: r.head, loot: r.loot, sub: `${r.tname} · czas ${r.time}${r.bonus ? ` · premia za dungeon +${r.bonus} XP` : ""}` };
    if (r.loot && typeof RPG !== "undefined") RPG.lastReward = data;
    reward(data);
  }
}

/* ---------------- WERSJA BETA: informacja przy nowych funkcjach (stała zasada od v2.2) ----------------
   W wersji z „Beta” w nazwie nowa funkcja przy pierwszym wejściu mówi, że jest eksperymentalna. W pełnej wersji
   (bez „Beta”) okienko nie pojawia się wcale - bez zmian w kodzie.
   Beta 1.18 (decyzja użytkownika 08.12.2026, przygotowanie do pełnej 3.0): okienka wyłączone (BETA_INFO = false). */
const BETA_INFO = false;
function betaInfo(key, label, then) {
  const ver = String(call("header").version || ""), flag = `${NS}beta_info:${ver}:${key}`;
  if (!BETA_INFO || !/beta/i.test(ver) || localStorage.getItem(flag)) return then && then();
  if (S.bgRender && !$("#modal").hidden) return;     // Beta 1.10: odświeżanie pod oknem wyniku - bez zasłaniania go
  if (betaInfo.open === flag && !$("#modal").hidden && $("#sheet #bok")) return;   // to samo okienko już jest na ekranie
  betaInfo.open = flag;
  sheet(`<h2>${ic("flask", 22)}Funkcja eksperymentalna</h2>
    <div class="small">„${esc(label)}” to nowość w wersji testowej <b>${esc(ver)}</b>. Może jeszcze nie działać zgodnie z założeniami.</div>
    <div class="muted small" style="margin-top:8px">Jeśli wolisz pewne działanie, poczekaj na pełną wersję. Jeśli coś działa nie tak, daj znać twórcy aplikacji.</div>
    <div class="btns"><button class="primary" id="bok">Rozumiem</button></div>`, s => {
    $("#bok", s).onclick = () => { localStorage.setItem(flag, "1"); betaInfo.open = ""; closeSheet(); if (then) then(); };
  });
}

/* ---------------- STOPER (v2.2) ----------------
   Przy ćwiczeniach na czas: start (opcjonalnie po odliczaniu 2-10 s, żeby zdążyć się ustawić), stop i wpisanie czasu
   do pola serii. Czas liczony z zegara (dokładny także przy wygaszonym ekranie); ekran nie gaśnie w trakcie. */
/* v2.3: sygnały i wibracje stopera z efekty.js, z osobną głośnością i wibracjami (Ustawienia → Dźwięki i wibracje) */
function stopwatchSheet(onUse) {
  const delay = +(localStorage.getItem(KEY_SW_DELAY) || 0);
  const W_ = { st: "idle", t0: 0, el: 0, go: 0, timer: null, lock: null, last: -1 };
  sheet(`<h2>${ic("stopwatch", 22)}Stoper</h2>
    <div class="sw-big" id="swt">0:00.0</div>
    <div class="sw-info muted small" id="swi">Gotowy do startu</div>
    <div class="row" style="margin-top:10px"><label for="swd" class="small muted" style="flex:none">Opóźnienie startu</label>
      <select id="swd">${[0, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(v => `<option value="${v}" ${v === delay ? "selected" : ""}>${v ? v + " s" : "bez opóźnienia"}</option>`).join("")}</select></div>
    <div class="btns"><button class="primary sw-main" id="swgo">Start</button></div>
    <div class="btns" id="swafter" hidden><button class="primary" id="swuse">${ic("tick", 16)}Wpisz czas do serii</button><button id="swreset">Od nowa</button></div>
    <div class="btns"><button id="swx">Zamknij</button></div>
    <div class="muted small center" style="margin-top:8px">Głośność i wibracje stopera: ${ic("gear", 14)} Ustawienia → Dźwięki i wibracje.</div>`, s => {
    const T = $("#swt", s), I = $("#swi", s), GO = $("#swgo", s), AF = $("#swafter", s);
    const fmt = sec => { const m = Math.floor(sec / 60), r = sec - m * 60; return `${m}:${r < 10 ? "0" : ""}${r.toFixed(1)}`; };
    const stopTimer = () => { clearInterval(W_.timer); W_.timer = null; if (W_.lock) { W_.lock.release().catch(() => {}); W_.lock = null; } };
    const tick = () => {
      const now = Date.now();
      if (W_.st === "count") {
        const left = Math.ceil((W_.go - now) / 1000);
        if (left !== W_.last) { W_.last = left; if (left > 0 && left <= 3) { FX.play("swCount"); FX.vibrate(40, true); T.classList.remove("tickp"); void T.offsetWidth; T.classList.add("tickp"); } }
        if (now >= W_.go) { W_.st = "run"; W_.t0 = W_.go; FX.play("swGo"); FX.vibrate(200, true); I.textContent = "Mierzę czas…"; GO.textContent = "Stop"; GO.className = "danger sw-main"; }
        else { T.textContent = String(left); I.textContent = "Start za… (ustaw się)"; }
      }
      if (W_.st === "run") T.textContent = fmt((now - W_.t0) / 1000);
    };
    const start = async () => {
      const d = +$("#swd", s).value; localStorage.setItem(KEY_SW_DELAY, String(d));
      FX.unlock();                                    // odblokowanie dźwięku (dotknięcie)
      W_.lock = await wakeLock();
      AF.hidden = true; W_.last = -1;
      if (d > 0) { W_.st = "count"; W_.go = Date.now() + d * 1000; GO.textContent = "Anuluj odliczanie"; GO.className = "sw-main"; }
      else { W_.st = "run"; W_.t0 = Date.now(); GO.textContent = "Stop"; GO.className = "danger sw-main"; I.textContent = "Mierzę czas…"; FX.play("swGo"); FX.vibrate(80, true); }
      W_.timer = setInterval(tick, 100); tick();
    };
    const stop = () => {
      if (W_.st === "count") { stopTimer(); W_.st = "idle"; T.textContent = "0:00.0"; I.textContent = "Odliczanie przerwane"; GO.textContent = "Start"; GO.className = "primary sw-main"; return; }
      W_.el = (Date.now() - W_.t0) / 1000; stopTimer(); W_.st = "done";
      T.textContent = fmt(W_.el); I.textContent = `Wynik: ${fmtTime(W_.el)} (do serii trafi w pełnych sekundach)`;
      GO.hidden = true; AF.hidden = false; FX.play("swStop"); FX.vibrate([60, 60, 60], true);
    };
    GO.onclick = () => (W_.st === "idle" ? start() : stop());
    $("#swreset", s).onclick = () => { W_.st = "idle"; T.textContent = "0:00.0"; I.textContent = "Gotowy do startu"; GO.hidden = false; GO.textContent = "Start"; GO.className = "primary sw-main"; AF.hidden = true; };
    $("#swuse", s).onclick = () => { const sec = Math.round(W_.el); closeSheet(); if (onUse) onUse(sec); toast(`Czas ${fmtTime(sec)} wpisany - dodaj serię.`); };
    $("#swx", s).onclick = closeSheet;
    S.onClose = stopTimer;
  });
}

/* ---------------- NOTATNIK (v2.2) ----------------
   Jeden notatnik na profil, zapisuje się sam chwilę po każdej zmianie (i przy wyjściu z ekranu). Jest w danych
   profilu, więc przechodzi z profilem na komputer, drugi telefon i do kopii. Nie wpływa na XP ani nic innego. */
function notesFlush() {
  if (!S.noteDirty) return;
  clearTimeout(S.noteTimer); S.noteDirty = false;
  const ta = $("#notes"); if (!ta) return;
  const r = call("save_notes", ta.value);
  const st = $("#nstat"); if (st && r.updated) st.textContent = "Zapisano automatycznie · " + r.updated.slice(0, 16).replace("T", " ");
}
function renderNotes() {
  const n = call("notes"), max = S.filters.notes_max;
  main().innerHTML = backBtn() + `<div class="card"><h3>NOTATNIK</h3>
    <div class="muted small">Miejsce na drobne rzeczy: plan na jutro, ustawienia maszyn, uwagi trenera… Zapisuje się samo i należy do profilu „${esc(activeProfile().name)}”.</div>
    <textarea id="notes" class="notes" maxlength="${max}" placeholder="Napisz coś…">${esc(n.text)}</textarea>
    <div class="row small"><span class="muted grow" id="nstat">${n.updated ? "Zapisano automatycznie · " + esc(n.updated.slice(0, 16).replace("T", " ")) : "Notatnik jest pusty"}</span><span class="muted" style="flex:none" id="ncnt">${n.text.length} / ${max}</span></div></div>`;
  bindBack();
  const ta = $("#notes");
  ta.oninput = () => {
    S.noteDirty = true; $("#nstat").textContent = "Zapisywanie…"; $("#ncnt").textContent = `${ta.value.length} / ${max}`;
    clearTimeout(S.noteTimer); S.noteTimer = setTimeout(notesFlush, 700);
  };
  ta.onblur = notesFlush;
}
document.addEventListener("visibilitychange", () => { if (document.hidden) notesFlush(); });

/* ---------------- WESPRZYJ TWÓRCĘ (v2.2) ----------------
   Gdy będzie link (SUPPORT_URL), przycisk otworzy stronę wsparcia. Uwaga na przyszłość: w aplikacji ze Sklepu Play
   linki do płatności poza Google podlegają zasadom płatności - tam przycisk najlepiej ukryć (PLAN_SKLEP_PLAY_I_PRO.md). */
function supportSheet() {
  if (SUPPORT_URL) return sheet(`<h2>${ic("heart", 22)}Wesprzyj twórcę</h2><div class="small">FitRPG jest darmowe i bez reklam. Jeśli chcesz, możesz wesprzeć jego rozwój - dziękuję!</div>
    <div class="btns"><button class="primary" id="sgo">Przejdź do strony wsparcia</button></div><div class="btns"><button id="sx">Zamknij</button></div>`, s => {
    $("#sgo", s).onclick = () => { window.open(SUPPORT_URL, "_blank", "noopener"); closeSheet(); };
    $("#sx", s).onclick = closeSheet;
  });
  sheet(`<h2>${ic("heart", 22)}Wesprzyj twórcę</h2><div class="small">Ta funkcja jest jeszcze niedostępna.</div>
    <div class="muted small" style="margin-top:6px">Wkrótce pojawi się tu przycisk, którym wesprzesz rozwój FitRPG. Dziękuję, że korzystasz z aplikacji!</div>
    <div class="btns"><button id="sx">Zamknij</button></div>`, s => ($("#sx", s).onclick = closeSheet));
}

/* ---------------- LIMIT PROFILI (v2.2, przygotowanie pod wersję Pro) ---------------- */
function canAddProfile() {
  const max = S.filters.max_profiles;
  if (P.list.length < max) return true;
  infoSheet("Limit profili", `W tej wersji aplikacji można mieć najwyżej ${max} profile.\n\nUsuń nieużywany profil (Więcej → Profile), aby dodać nowy.`);
  return false;
}

/* ---------------- WIĘCEJ (v2.1: od najczęściej używanych do technicznych, każda pozycja z krótkim opisem) ----------------
   v2.2.1: przy każdej pozycji własna ikona (rysunki.js: ic) zamiast emotki. */
const MORE = () => [
  ["MOJE POSTĘPY", [["body", "battery", "Regeneracja mięśni", "które partie są gotowe do treningu"],
                    ["notes", "notes", "Notatnik", "Twoje notatki - zapisują się same"],
                    ["records", "trophy", "Rekordy", "Twoje najlepsze wyniki"],
                    ["badges", "medal", "Odznaki", "zdobyte medale i kolejne cele"],
                    ["hero", "crown", "Postać", "poziom, atrybuty, wzrost i waga"],
                    ["stats", "chart", "Statystyki", "podsumowanie całej historii"]]],
  ["PROFILE I PRZENOSZENIE DANYCH", [["profiles", "people", "Profile", `aktywny: ${activeProfile().name} · zmień albo dodaj`],
                    ["transfer", "phones", "Przekaż na inny telefon", "np. trener ↔ podopieczny, kodami QR"],
                    ...(PC_LINK ? [["pc", "monitor", "Komputer", "dane na komputer i z powrotem (kod QR)"]] : [])]],
  ["POLEĆ I WESPRZYJ", [["share", "share", "Poleć aplikację", "kod QR do zainstalowania FitRPG"],
                    ["support", "heart", "Wesprzyj twórcę", "pomóż w rozwoju aplikacji"]]],
  ["USTAWIENIA", [["settings", "gear", "Ustawienia", "dźwięki i wibracje, grafika, kopie zapasowe, wersja i aktualizacje"]]]];
function renderMore() {
  if (S.sub) return ({ hero: renderHero, pc: renderPC, body: renderBody, records: renderRecords, badges: renderBadges, stats: renderStats,
                       data: renderData, about: renderAbout, profiles: renderProfiles, transfer: renderTransfer, notes: renderNotes,
                       settings: renderSettings, sound: renderSound, gfx: renderGfx, dev: renderDev })[S.sub]();
  main().innerHTML = MORE().map(([title, items]) => `<div class="dayhead"><span>${title}</span></div><div class="list menu">
    ${items.map(([k, icn, t, sub]) => `<div class="item tap" data-sub="${k}"><span class="mic">${ic(icn, 26)}</span><div class="nm"><b>${t}</b><span class="muted small">${esc(sub)}</span></div><span class="muted">›</span></div>`).join("")}</div>`).join("");
  main().onclick = e => {
    const it = e.target.closest("[data-sub]"); if (!it) return;
    if (it.dataset.sub === "share") return shareApp();
    if (it.dataset.sub === "support") return supportSheet();
    S.sub = it.dataset.sub; render(); window.scrollTo(0, 0);
  };
}
/* v2.1.1: samoocena sprawności (1-5) - trudność pierwszych zadań, póki aplikacja nie pozna Twoich wyników. */
function fitnessSheet(onDone) {
  const T = call("profile").fit_texts;
  sheet(`<h2>Jak oceniasz swoją sprawność?</h2><div class="muted small">Dzięki temu pierwsze zadania nie będą za trudne ani za łatwe. Wybierasz raz - po kilkunastu treningach aplikacja sama dopasuje zadania do Twoich wyników.</div>
    <div class="list menu" style="margin-top:10px">${T.map((t, k) => `<div class="item tap" data-fit="${k + 1}"><span class="mic"><b>${k + 1}</b></span><div class="nm"><b>${esc(t)}</b></div><span class="muted">›</span></div>`).join("")}</div>`, s => {
    s.querySelector(".list").onclick = e => {
      const it = e.target.closest("[data-fit]"); if (!it) return;
      call("set_fitness", +it.dataset.fit); closeSheet(); refreshHeader();
      if (onDone) onDone();
    };
  });
}
/* Pierwsze uruchomienie (pusty profil): trzy proste drogi. */
function welcomeSheet() {
  sheet(`<h2>Witaj w FitRPG!</h2><div class="small">Od czego zaczynasz?</div>
    <div class="list menu" style="margin-top:10px">
      <div class="item tap" data-w="hero"><span class="mic">${ic("sprout", 26)}</span><div class="nm"><b>Zaczynam od zera</b><span class="muted small">uzupełnię dane postaci: płeć, wiek, wzrost, waga</span></div><span class="muted">›</span></div>
      <div class="item tap" data-w="import23"><span class="mic">${ic("disk", 26)}</span><div class="nm"><b>Mam dane w FitRPG 2.3.3</b><span class="muted small">skopiuję je do bety z pliku kopii (2.3.3 się nie zmieni)</span></div><span class="muted">›</span></div>
      <div class="item tap" data-w="transfer"><span class="mic">${ic("phones", 26)}</span><div class="nm"><b>Mam dane bety na innym telefonie</b><span class="muted small">przeniosę je kodami QR</span></div><span class="muted">›</span></div></div>
    <div class="btns"><button id="wx">Później</button></div>`, s => {
    s.querySelector(".list").onclick = e => {
      const it = e.target.closest("[data-w]"); if (!it) return; closeSheet();
      if (it.dataset.w === "hero") return fitnessSheet(() => openSub("hero"));
      if (it.dataset.w === "import23") { openSub("data"); return importFile(true); }
      openSub(it.dataset.w);
    };
    $("#wx", s).onclick = closeSheet;
  });
}
/* v2.3: ekrany w Ustawieniach wracają do Ustawień (przycisk „‹” i strzałka „wstecz” telefonu) */
const SUB_PARENT = { sound: "settings", gfx: "settings", data: "settings", about: "settings", dev: "settings" };
const backBtn = () => `<button class="ghost back" id="mback">‹ ${SUB_PARENT[S.sub] ? "Ustawienia" : "Więcej"}</button>`;
function bindBack() { $("#mback").onclick = () => { S.sub = SUB_PARENT[S.sub] || null; render(); window.scrollTo(0, 0); }; main().onclick = null; }

/* ---------------- USTAWIENIA (v2.3 Beta) ----------------
   Przycisk w prawym górnym rogu i Więcej → Ustawienia: dźwięki i wibracje, kopie zapasowe, aplikacja. */
function renderSettings() {
  const c = FX.cfg();
  const items = [["sound", "sound", "Dźwięki i wibracje", `dźwięki ${c.vol ? c.vol + "%" : "wyłączone"} · wibracje ${c.vib ? "wł." : "wył."} · stoper osobno`],
                 ["gfx", "sparkle", "Grafika i animacje", `animacje ${c.anim ? "wł." : "wył."} · RPG: ${({ full: "pełne", limited: "ograniczone", perf: "wydajność" })[FX.rpgMode()] || "pełne"}`],
                 ["data", "disk", "Kopie zapasowe", "zapisz dane w pliku albo je wczytaj"],
                 ["about", "info", "Aplikacja", "nazwa telefonu, wersja, aktualizacje, instalacja"]];
  if (FITRPG_BETA) items.push(["dev", "dev", "Tryb developerski", devOn() ? "WŁĄCZONY · dodawanie przedmiotów, symulacja dungeonów" : "wyłączony · narzędzia do testów RPG"]);   // v3.0: tylko w becie
  main().innerHTML = backBtn() + `<div class="dayhead"><span>USTAWIENIA</span></div><div class="list menu">
    ${items.map(([k, icn, t, sub]) => `<div class="item tap" data-sub="${k}"><span class="mic">${ic(icn, 26)}</span><div class="nm"><b>${t}</b><span class="muted small">${esc(sub)}</span></div><span class="muted">›</span></div>`).join("")}</div>
    <div class="muted small" style="padding:8px 4px">Profil zmienisz w <b>Więcej → Profile</b>.</div>`;
  bindBack();
  main().onclick = e => { const it = e.target.closest("[data-sub]"); if (it) openSub(it.dataset.sub); };
}
function renderSound() {
  const c = FX.cfg();
  const slider = (k, label, v) => `<div class="setrow"><div class="row"><label for="s_${k}" class="grow"><b>${label}</b></label><b class="setval" id="v_${k}">${v ? v + "%" : "wył."}</b></div>
    <input type="range" id="s_${k}" data-k="${k}" min="0" max="100" step="5" value="${v}" aria-label="${label}" style="--v:${v}%"></div>`;
  const toggle = (k, label, sub, on) => `<label class="setrow switch"><span class="grow"><b>${label}</b>${sub ? `<span class="muted small">${sub}</span>` : ""}</span>
    <input type="checkbox" data-k="${k}" ${on ? "checked" : ""}><i aria-hidden="true"></i></label>`;
  main().innerHTML = backBtn() + `<div class="card"><h3>${ic("sound", 18)}DŹWIĘKI I WIBRACJE</h3>
    <div class="muted small">Krótkie dźwięki przy dodaniu serii, zapisie ćwiczenia, zadaniach, rekordach, nowych odznakach i awansie. Nie zatrzymują muzyki odtwarzanej w tle (np. Spotify, YouTube Music) - grają razem z nią.</div>
    ${slider("vol", "Głośność dźwięków", c.vol)}
    ${toggle("vib", "Wibracje", "przy dodaniu serii, nagrodach i awansie", c.vib)}
    <div class="btns"><button id="tvol">Odtwórz próbkę</button></div></div>
  <div class="card"><h3>${ic("stopwatch", 18)}STOPER</h3>
    <div class="muted small">Osobne ustawienia sygnałów stopera: odliczanie przed startem, start i koniec pomiaru.</div>
    ${slider("swVol", "Głośność stopera", c.swVol)}
    ${toggle("swVib", "Wibracje stopera", "", c.swVib)}
    <div class="btns"><button id="tsw">Próbka odliczania</button></div></div>
  <div class="muted small" style="padding:4px 6px">${IS_IOS ? "iPhone: przełącznik wyciszenia z boku telefonu wycisza dźwięki aplikacji. Safari nie obsługuje wibracji." : "Ustawienia dotyczą tego telefonu i wszystkich profili."}</div>`;
  bindBack();
  main().querySelectorAll("input[type=range]").forEach(r => {
    r.oninput = () => { FX.set(r.dataset.k, +r.value); r.style.setProperty("--v", r.value + "%"); $("#v_" + r.dataset.k).textContent = +r.value ? r.value + "%" : "wył."; };
    r.onchange = () => FX.play(r.dataset.k === "swVol" ? "swCount" : "save");
  });
  main().querySelectorAll("input[type=checkbox]").forEach(b => (b.onchange = () => {
    FX.set(b.dataset.k, b.checked);
    if (b.checked) FX.vibrate(60, b.dataset.k === "swVib");
  }));
  $("#tvol").onclick = () => { FX.play("record"); FX.vibrate([40, 40, 90]); FX.burst("record", { y: innerHeight * .3 }); };
  $("#tsw").onclick = () => { [0, 1, 2].forEach(i => setTimeout(() => { FX.play("swCount"); FX.vibrate(40, true); }, i * 1000)); setTimeout(() => { FX.play("swGo"); FX.vibrate(200, true); }, 3000); };
}

/* v3.0 Beta 1.9: jakość animacji i efektów osobno od dźwięków i wibracji (prośba użytkownika) */
function renderGfx() {
  const c = FX.cfg();
  main().innerHTML = backBtn() + `<div class="card"><h3>${ic("sparkle", 18)}GRAFIKA I ANIMACJE</h3>
    <label class="setrow switch"><span class="grow"><b>Animacje i efekty</b><span class="muted small">cząsteczki przy nowych odznakach, rekordach i awansie, połysk medali, płynne przejścia</span></span>
      <input type="checkbox" id="g_anim" ${c.anim ? "checked" : ""}><i aria-hidden="true"></i></label>
    <div class="setrow"><div class="row"><span class="grow"><b>Animacje RPG</b><span class="muted small">Pełne - wszystkie efekty; Ograniczone - bez ciągłego blasku przedmiotów i ruchu petów; Wydajność - bez animacji ciągłych, kuźnia i skrzynie od razu z wynikiem (postać jest zawsze nieruchoma)</span></span></div>
      <div class="seg" id="rpgmode">${[["full", "Pełne"], ["limited", "Ograniczone"], ["perf", "Wydajność"]].map(([k, l]) => `<button data-rm="${k}" class="${FX.rpgMode() === k ? "on" : ""}">${l}</button>`).join("")}</div></div></div>
  <div class="muted small" style="padding:4px 6px">Na słabszym telefonie wybierz „Wydajność”. Ustawienia dotyczą tego telefonu i wszystkich profili.</div>`;
  bindBack();
  $("#g_anim").onchange = e => FX.set("anim", e.target.checked);
  $("#rpgmode").onclick = e => {                      // v3.0 Beta 1.7: tryb animacji RPG
    const b = e.target.closest("[data-rm]"); if (!b) return;
    FX.set("rpgMode", b.dataset.rm);
    $("#rpgmode").querySelectorAll("[data-rm]").forEach(x => x.classList.toggle("on", x === b));
  };
}

/* ---------------- TRYB DEVELOPERSKI (v3.0 Beta 1.3) ----------------
   Włącznik jest ustawieniem tego telefonu (nie trafia do danych profilu); od Bety 1.10 domyślnie wyłączony - osobno dla
   profilu i wersji (rpg.js: devOn / devSet). Narzędzia (rpg.js: devAddSheet, devSimSheet) zmieniają dane RPG
   aktywnego profilu - bez XP i bez wpisów w historii. */
function renderDev() {
  if (!FITRPG_BETA) { S.sub = "settings"; return renderSettings(); }   // v3.0: bez trybu developerskiego
  const on = devOn(), h = call("header");
  main().innerHTML = backBtn() + `<div class="card"><h3>${ic("dev", 18)}TRYB DEVELOPERSKI</h3>
    <div class="muted small">Narzędzia do testowania warstwy RPG: dodanie dowolnego przedmiotu, surowca, monet lub kryształów w wybranej ilości oraz symulacja przejścia dowolnej liczby dungeonów dowolnego poziomu jednym dotknięciem.</div>
    <label class="setrow switch"><span class="grow"><b>Tryb developerski</b><span class="muted small">przycisk ${ic("dev", 14)} pojawi się też na ekranie RPG → Postać · domyślnie wyłączony (osobno dla każdego profilu, po aktualizacji bety trzeba go włączyć ponownie)</span></span>
      <input type="checkbox" id="devsw" ${on ? "checked" : ""}><i aria-hidden="true"></i></label>
    ${on ? `<div class="btns"><button class="primary" id="deva">${ic("chest", 15)}Dodaj przedmiot</button><button class="primary" id="devs">${ic("swords", 15)}Symuluj dungeony</button></div>` : ""}</div>
  <div class="card small lockwhy">${ic("info", 14)}Zmiany trafiają do danych RPG profilu <b>${esc(h.name)}</b> i zostają na stałe (tak jak zwykły łup - można je sprzedać, ulepszyć albo zaklnąć). Nie dają XP i nie zmieniają poziomu, rekordów, odznak, zadań ani regularności. Przedmioty mają pochodzenie „Tryb developerski”. Do testów najlepiej użyj osobnego profilu (Więcej → Profile) albo najpierw pobierz kopię zapasową.</div>`;
  bindBack();
  $("#devsw").onchange = e => {
    devSet(e.target.checked);
    toast(e.target.checked ? "Tryb developerski włączony." : "Tryb developerski wyłączony.");
    renderDev();
  };
  if ($("#deva")) $("#deva").onclick = () => devAddSheet();
  if ($("#devs")) $("#devs").onclick = () => devSimSheet();
  betaInfo("dev", "Tryb developerski");
}

/* ---------------- POSTAĆ ---------------- */
function renderHero() {
  const p = call("profile"), h = call("header"), f = p.profile;
  main().innerHTML = backBtn() + `
  <div class="card" style="text-align:center">
    <div class="muted small">POZIOM</div><div style="font-size:40px;font-weight:800;color:${h.color}">${h.lvl}</div>
    <div style="color:${h.color};font-weight:800">${esc(h.title.toUpperCase())}</div>
    <div class="bar" style="height:10px"><i style="width:${100 * h.into / h.need}%;background:${h.color}"></i></div>
    <div class="muted small">${h.into} / ${h.need} XP do poziomu ${h.lvl + 1} · razem ${h.total} XP</div>
  </div>
  <div class="card">
    <h3>PROFIL BOHATERA</h3>
    <div class="fields">
      <div style="grid-column:1/-1"><label>Imię / pseudonim</label><input id="p_name" value="${esc(f.name)}"></div>
      <div><label>Płeć</label><select id="p_sex"><option value="M" ${f.sex === "M" ? "selected" : ""}>Mężczyzna</option><option value="K" ${f.sex === "K" ? "selected" : ""}>Kobieta</option></select></div>
      <div><label>Wiek</label><input id="p_age" inputmode="numeric" value="${esc(f.age)}"></div>
      <div><label>Wzrost (cm)</label><input id="p_height" inputmode="decimal" value="${esc(f.height)}"></div>
      <div><label>Waga (kg)</label><input id="p_weight" inputmode="decimal" value="${esc(f.weight)}"></div>
      <div><label>Tłuszcz % (opcj.)</label><input id="p_bodyfat" inputmode="decimal" value="${esc(f.bodyfat)}"></div>
      <div><label>Mięśnie % (opcj.)</label><input id="p_muscle" inputmode="decimal" value="${esc(f.muscle)}"></div>
    </div>
    <button class="primary wide" id="psave">Zapisz profil</button>
    <div class="muted small" style="margin-top:8px">${esc(p.refs)}</div>
    ${p.weights.length ? `<div class="muted small" style="margin-top:6px">Historia wagi: ${p.weights.map(esc).join(" · ")}</div>` : ""}
  </div>
  <div class="card"><h3>ATRYBUTY (XP PARTII)</h3>
    ${p.bars.map(b => `<div style="margin:7px 0 0 ${b.indent * 16}px"><div class="row small"><span class="grow">${esc(b.name)}</span><span class="muted" style="flex:none">${esc(b.text)}</span></div>
      <div class="pbar" style="margin-top:3px"><i style="width:${100 * b.frac}%"></i></div></div>`).join("")}
  </div>`;
  bindBack();
  $("#psave").onclick = () => {
    const v = {}; ["name", "sex", "age", "height", "weight", "bodyfat", "muscle"].forEach(k => (v[k] = $("#p_" + k).value));   // v2.2: samoocena tylko przy starcie
    const r = call("save_profile", JSON.stringify(v));
    if (!r.ok) return toast(r.error, 5000);
    toast("Profil zapisany."); refreshHeader(); renderHero();
  };
}

/* ---------------- MAPA CIAŁA ---------------- */
const WD3 = ["nie", "pon", "wto", "śro", "czw", "pią", "sob"];
/* v2.3.1: sylwetka męska albo żeńska (wg płci w Postaci) i 30 mięśni zamiast 11 plam. Lista: partie z rozwijanymi
   mięśniami; dotknięcie mięśnia (na sylwetce albo liście) pokazuje jego szczegóły, partii - całą partię. */
function renderBody() {
  const B = call("body_shapes"), st = call("body"), t0 = Date.now();
  const MS = B.muscles, GI = {}; B.groups.forEach(([g], i) => (GI[g] = i));
  S.bodyOpen = S.bodyOpen || {};
  const grad = B.stops.map(([a, c]) => `rgb(${c.join(",")}) ${a * 100}%`).join(",");
  const row = (attr, cls, label) => `<div class="brow tap ${cls}" ${attr}><i class="dot"></i><span class="bn">${esc(label)}</span><div class="pbar fbar"><i></i><span></span></div></div>`;
  main().innerHTML = backBtn() + `<div class="card"><h3>MAPA REGENERACJI MIĘŚNI</h3>
    <div class="muted small">Kolor pokazuje zmęczenie każdego mięśnia po ostatnich treningach: niebieski = wypoczęty, czerwony = mocno zmęczony. W miarę regeneracji kolor płynnie wraca do niebieskiego. Ćwiczenie męczy najmocniej mięśnie, na które działa najbardziej (np. skos dodatni - górną część klatki, unoszenie nóg - dolną część brzucha). To szacunek orientacyjny.</div>
    <div id="bsvg">${drawBody(B)}</div>
    <div class="fgrad" style="background:linear-gradient(90deg,${grad})"></div>
    <div class="row small"><span style="color:#9fc0ff">wypoczęte</span><span style="text-align:right;color:#ff8a8a">mocno zmęczone</span></div>
    <div class="bhint" id="bhint"></div></div>
    <div class="card"><h3>PARTIE I MIĘŚNIE</h3><div class="muted small">zmęczenie · czas do pełnej regeneracji. Dotknij partii, aby rozwinąć jej mięśnie.</div>
    <div id="brows">${B.groups.map(([g, lab], gi) => `<div class="bgrp">${row(`data-gi="${gi}"`, "grp", lab)}<span class="bchev ${S.bodyOpen[g] ? "open" : ""}">›</span>
      <div class="bsub" ${S.bodyOpen[g] ? "" : "hidden"}>${MS.map((m, mi) => (m[2] === g ? row(`data-mi="${mi}"`, "sub", m[3]) : "")).join("")}</div></div>`).join("")}</div>
    <pre class="txt small" id="bdetail" style="margin-top:10px"></pre><div class="muted small" id="bready" style="margin-top:8px;white-space:pre-line"></div></div>`;
  bindBack();
  const paths = [...main().querySelectorAll(".mus")];
  const grows = [...main().querySelectorAll(".brow.grp")], mrows = [...main().querySelectorAll(".brow.sub")];
  const now = s => { const rem = Math.max(0, s.rem - (Date.now() - t0) / 3.6e6); return { rem, frac: rem / s.tmax }; };
  const paint = (r, s) => {
    const { rem, frac } = now(s), col = fatigueColor(frac, B.stops);
    r.querySelector(".dot").style.background = col;
    r.querySelector(".fbar i").style.cssText = `width:${100 * frac}%;background:${col}`;
    r.querySelector(".fbar span").textContent = rem > 0 ? `${Math.round(frac * 100)}% · ${countdown(rem)}` : "wypoczęte ✓";
    return rem;
  };
  const upd = () => {
    const sel = S.bodySel, selG = sel ? (sel.t === "g" ? sel.id : MS.find(m => m[0] === sel.id)[2]) : null, ready = [], soon = [];
    paths.forEach(p => {
      const m = MS[+p.dataset.m], { frac } = now(st.muscles[m[0]]), col = fatigueColor(frac, B.stops);
      const hi = sel && (sel.t === "m" ? sel.id === m[0] : m[2] === sel.id);
      p.setAttribute("fill", col); p.setAttribute("stroke", hi ? "#ffffff" : mixColor(col, "#000000", .55)); p.setAttribute("stroke-width", hi ? 1.8 : .8);
    });
    grows.forEach(r => {
      const [g, lab] = B.groups[+r.dataset.gi], rem = paint(r, st.groups[g]);
      r.classList.toggle("on", g === selG);
      if (rem <= 0) ready.push(lab); else if (rem <= 12) soon.push(lab);
    });
    mrows.forEach(r => { const m = MS[+r.dataset.mi]; paint(r, st.muscles[m[0]]); r.classList.toggle("on", !!sel && sel.t === "m" && sel.id === m[0]); });
    if (sel) {
      const isM = sel.t === "m", s = isM ? st.muscles[sel.id] : st.groups[sel.id], name = isM ? MS.find(m => m[0] === sel.id)[1] : B.groups[GI[sel.id]][1];
      const { rem, frac } = now(s);
      $("#bhint").textContent = rem > 0 ? `${name}: zmęczenie ${Math.round(frac * 100)}% · pełna regeneracja za ${countdown(rem)}` : `${name}: wypoczęte - gotowe do treningu`;
      $("#bdetail").textContent = bodyDetail(name, s, rem, frac, isM ? "tego mięśnia" : "tej partii");
    } else { $("#bhint").textContent = "Dotknij mięśnia, aby zobaczyć szczegóły"; $("#bdetail").textContent = ""; }
    $("#bready").textContent = "Gotowe do treningu: " + (ready.join(", ") || "—") + (soon.length ? `\nPrawie gotowe (do 12 h): ${soon.join(", ")}` : "");
  };
  const open = (g, on) => {
    S.bodyOpen[g] = on;
    const box = grows[GI[g]].parentElement;
    box.querySelector(".bsub").hidden = !on; box.querySelector(".bchev").classList.toggle("open", on);
  };
  main().onclick = e => {
    const p = e.target.closest("[data-m],[data-mi]");
    if (p) {
      const m = MS[+(p.dataset.m ?? p.dataset.mi)];
      S.bodySel = S.bodySel && S.bodySel.t === "m" && S.bodySel.id === m[0] ? null : { t: "m", id: m[0] };
      if (S.bodySel) open(m[2], true);
      FX.play("tap"); upd();
      if (p.dataset.m != null && S.bodySel) $("#bdetail").scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    const r = e.target.closest(".brow.grp"); if (!r) return;
    const g = B.groups[+r.dataset.gi][0];
    const same = S.bodySel && S.bodySel.t === "g" && S.bodySel.id === g;
    S.bodySel = same ? null : { t: "g", id: g }; open(g, !same || !S.bodyOpen[g]);
    upd();
  };
  upd(); every(1000, upd);
}
function bodyDetail(name, s, rem, frac, what) {
  const L = [`${name}  -  zmęczenie ${Math.round(frac * 100)}%`];
  if (rem > 0) { const ra = new Date(Date.now() + rem * 3.6e6); L.push(`Pełna regeneracja za ${countdown(rem)}  (${WD3[ra.getDay()]}. ${pad2(ra.getDate())}.${pad2(ra.getMonth() + 1)}, ${pad2(ra.getHours())}:${pad2(ra.getMinutes())})`); }
  else L.push("Wypoczęte - gotowe do ciężkiego treningu.");
  if (s.last) L.push(`Ostatni trening ${what}: ${s.last}`);
  if (s.recent.length) { L.push("Obciążenie w oknie regeneracji (ciężkie serie):"); s.recent.forEach(([t, n, x]) => L.push(`  • ${t}  ${n}  -  ${x.toFixed(1)}`)); }
  L.push(`Maks. czas regeneracji ${what}: ${s.tmax} h (orientacyjnie).`);
  return L.join("\n");
}

/* ---------------- REKORDY ---------------- */
function renderRecords() {
  main().innerHTML = backBtn() + `<div class="card"><input id="rq" type="search" placeholder="Szukaj ćwiczenia…"></div><div id="rl"></div>`;
  bindBack();
  const fill = () => { const r = call("records", $("#rq").value);
    $("#rl").innerHTML = r.map(x => `<div class="card"><b>${esc(x.ex)}</b>${x.items.map(i => `<div class="row small"><span class="grow muted">${esc(i.label)}</span><b style="flex:none">${esc(i.value)}</b><span class="muted" style="flex:none">${esc(i.date)}</span></div>`).join("")}</div>`).join("") || `<div class="muted">Brak rekordów.</div>`; };
  $("#rq").oninput = fill; fill();
}

/* ---------------- ODZNAKI (medale) ---------------- */
function renderBadges() {
  const b = call("badges"), q = S.bq;
  main().innerHTML = backBtn() + `<div class="card">
    <div class="gold" style="font-weight:700">Zdobyte odznaki: ${b.earned} / ${b.possible} · rodziny: ${b.fam} / ${b.fams}</div>
    <div class="small" style="margin-top:3px">${b.per.map(([n, c, col], t) => `<span class="${pl(t)}" style="color:${col}">${n}: ${c}</span>`).join(" · ")}</div>
    <input id="bq" type="search" placeholder="Szukaj odznaki…" value="${esc(q.text)}" style="margin-top:8px">
    <div class="chips"><select id="bcat" class="chip" style="width:auto">${opts(b.cats, q.cat, "Kategoria: wszystkie")}</select>
      <button class="chip ${q.only ? "on" : ""}" id="bonly">Tylko zdobyte</button></div></div>
    <div id="blist"></div>`;
  bindBack();
  const fill = () => {
    const ws = words(q.text);
    const items = b.items.filter(x => (!q.cat || x.cat === q.cat) && (!q.only || x.best >= 0) && ws.every(w => x.search.includes(w)));
    $("#blist").innerHTML = items.map(x => `<div class="card bcard tap" data-b="${x.id}">${drawMedal(S.T, x.best >= 0 ? x.best : x.first, x.icon, x.best >= 0, 24)}
      <div class="grow"><b>${esc(x.name)}</b>
        <div class="small" style="font-weight:700">${x.best >= 0 ? `<span class="${pl(x.best)}" style="color:${x.color}">${esc(x.tier)}</span> <span style="color:${x.color}">· ${esc(x.date)}</span>` : `<span class="muted">Niezdobyta</span>`}</div>
        ${x.next ? `<div class="muted small">${esc(x.next)}</div><div class="pbar thin"><i style="width:${100 * x.frac}%;background:${x.ncolor}"></i></div>` : `<div class="gold small" style="font-weight:700">Ukończona - wszystkie poziomy!</div>`}
        <div class="row small" style="margin-top:6px"><div class="tiers grow" style="margin:0">${x.levels.map(l => `<i style="${l.got ? "background:" + l.color : ""}"></i>`).join("")}</div><span class="muted" style="flex:none">${esc(x.cat)}</span></div>
      </div></div>`).join("") || `<div class="muted">Brak odznak dla tych filtrów.</div>`;
  };
  $("#bq").oninput = e => { q.text = e.target.value; fill(); };
  $("#bcat").onchange = e => { q.cat = e.target.value; fill(); };
  $("#bonly").onclick = e => { q.only = !q.only; e.target.classList.toggle("on"); fill(); };
  $("#blist").onclick = e => {
    const c = e.target.closest("[data-b]"); if (!c) return;
    const x = b.items.find(i => i.id === c.dataset.b);
    sheet(`<h2>${esc(x.name)}</h2><div class="muted small">${esc(x.about)}</div>
      <div class="medals">${x.levels.map(l => `<div class="mcol">${drawMedal(S.T, l.t, x.icon, l.got, 20)}
        <b class="${l.got ? pl(l.t) : ""}" style="color:${l.got ? l.color : "var(--muted)"}">${esc(l.name)}</b><span>${esc(l.thr)}</span><span class="${l.got ? "gold" : "muted"}">${esc(l.date)}</span></div>`).join("")}</div>
      <div class="btns"><button id="ok">Zamknij</button></div>`, s => ($("#ok", s).onclick = closeSheet));
  };
  fill();
}

/* ---------------- STATYSTYKI ---------------- */
function renderStats() {
  main().innerHTML = backBtn() + `<div class="card"><input id="sq" type="search" placeholder="Szukaj statystyki…"></div><div class="list" id="sl"></div>
    <div class="card" style="margin-top:14px"><h3>STATYSTYKI ĆWICZENIA</h3><input id="sxq" type="search" placeholder="Szukaj ćwiczenia…">
      <div class="muted small" style="margin-top:6px">Tylko wykonane ćwiczenia - dotknij, aby zobaczyć szczegóły.</div></div>
    <div class="list" id="sxl"></div>`;
  bindBack();
  const fill = () => {
    let cat = "";
    $("#sl").innerHTML = call("stats", $("#sq").value).map(x => {
      const h = x.cat !== cat ? `<div class="item" style="background:var(--card)"><b class="gold">${esc(x.cat)}</b></div>` : ""; cat = x.cat;
      return h + `<div class="item"><div class="nm">${esc(x.name)}${x.badge !== "—" ? `<span class="muted small" style="display:block">Odznaka: ${esc(x.badge)}</span>` : ""}</div><b style="flex:none">${esc(x.val)}</b></div>`;
    }).join("") || `<div class="item muted">Brak statystyk dla tego wyszukiwania.</div>`;
  };
  const fillEx = () => {
    $("#sxl").innerHTML = call("ex_stats_list", $("#sxq").value).map(x => `<div class="item tap" data-sx="${x.id}"><div class="nm">${esc(x.name)}</div><span class="muted small" style="flex:none">${x.sets} serii</span><span class="muted">›</span></div>`).join("")
      || `<div class="item muted">Brak wykonanych ćwiczeń.</div>`;
  };
  $("#sq").oninput = fill; $("#sxq").oninput = fillEx;
  $("#sxl").onclick = e => { const it = e.target.closest("[data-sx]"); if (!it) return; const L = call("ex_stats", +it.dataset.sx); infoSheet(L[0], L.slice(2).join("\n")); };
  fill(); fillEx();
}

/* ---------------- DANE I SYNCHRONIZACJA ---------------- */
function syncMeta() {
  let m = JSON.parse(localStorage.getItem(KEY_SYNC) || "null");
  if (!m || !/^[0-9a-f]{12}$/.test(m.device || "")) {
    const a = new Uint8Array(6); crypto.getRandomValues(a);
    m = { device: [...a].map(x => x.toString(16).padStart(2, "0")).join(""), name: "Telefon", head: null, rev: 0, last: null };
    localStorage.setItem(KEY_SYNC, JSON.stringify(m));
  }
  return m;
}
function setSyncMeta(m) { localStorage.setItem(KEY_SYNC, JSON.stringify(m)); }
function pickFiles(multiple) {
  return new Promise(ok => {
    const i = document.createElement("input"); i.type = "file"; i.multiple = multiple; i.accept = ".json,application/json,text/plain";
    i.onchange = async () => ok(await Promise.all([...i.files].map(async f => ({ name: f.name, text: await f.text() }))));
    i.click();
  });
}
async function saveFile(name, text) {
  const file = new File([text], name, { type: "text/plain" });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: name }); return "share"; } catch (e) { if (e.name === "AbortError") return "abort"; }
  }
  const a = document.createElement("a"); a.href = URL.createObjectURL(file); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
  return "download";
}
function renderData() {
  const me = activeProfile(), pre = !FITRPG_BETA && P.pre30.has(me.id);
  main().innerHTML = backBtn() + `
  <div class="card"><h3>KOPIE ZAPASOWE</h3>
    <div class="muted small">Dane są zapisane w pamięci tej aplikacji, osobno dla każdego profilu, z automatycznymi kopiami z ostatnich ${DAILY_COPIES} dni. Co jakiś czas pobierz kopię i zachowaj ją poza telefonem, np. na Dysku Google - przyda się przy zmianie albo zgubieniu telefonu.</div>
    <div class="btns"><button id="exp">Kopia profilu „${esc(me.name)}”</button></div>
    ${P.list.length > 1 ? `<div class="btns"><button id="expall">Kopia wszystkich profili (${P.list.length})</button></div>` : ""}
    ${FITRPG_BETA ? `<div class="btns"><button id="imp">Wczytaj kopię bety z pliku…</button></div>
    <div class="muted small">„Wczytaj” rozpoznaje pliki FitRPG 3.0 Beta: kopię profilu (zastąpi aktywny profil albo zostanie nowym profilem), kopię wszystkich profili albo plik przekazanego profilu. Wygodniej i bez plików: <b>Więcej → Przekaż na inny telefon</b>.</div>`
    : `<div class="btns"><button id="imp">Wczytaj z pliku…</button></div>
    <div class="muted small">„Wczytaj” rozpoznaje plik: kopię profilu (z wersji 3.0 albo 2.3.3, także <b>fitrpg_dane.json</b> z programu na komputer - zastąpi aktywny profil albo zostanie nowym profilem), kopię wszystkich profili albo plik przekazanego profilu. Wygodniej i bez plików: <b>Więcej → Przekaż na inny telefon</b>.</div>`}
  </div>
  ${FITRPG_BETA ? `<div class="card"><h3>IMPORT Z FITRPG 2.3.3</h3>
    <div class="muted small">Skopiuj do bety dane z wersji 2.3.3: najpierw w 2.3.3 pobierz kopię (Ustawienia → Kopie zapasowe), potem wybierz ją tutaj. Plik z programu na komputer (<b>fitrpg_dane.json</b>) też się nada. Dane zostaną <b>skopiowane</b> do testowej wersji - aplikacja 2.3.3 i jej dane się nie zmienią.</div>
    <div class="btns"><button id="imp23">Importuj kopię z FitRPG 2.3.3 do środowiska Beta…</button></div>
  </div>` : ""}
  ${pre ? `<div class="card"><h3>KOPIA SPRZED 3.0</h3>
    <div class="muted small">Dane profilu „${esc(me.name)}” z chwili aktualizacji do wersji 3.0 - tak, jak zapisała je wersja 2.3.3 (bez warstwy RPG). Przydadzą się, gdyby trzeba było wrócić do starszej wersji: plik wczyta i 3.0, i 2.3.3.</div>
    <div class="btns"><button id="exp30">Pobierz kopię sprzed 3.0</button></div>
  </div>` : ""}
  <div class="muted small" id="stor" style="padding:4px 6px"></div>`;
  bindBack();
  storageInfo();
  $("#exp").onclick = () => exportProfile();
  if ($("#expall")) $("#expall").onclick = exportAll;
  $("#imp").onclick = () => importFile(false);
  if ($("#imp23")) $("#imp23").onclick = () => importFile(true);
  if ($("#exp30")) $("#exp30").onclick = exportPre30;
}
async function exportPre30() {                        // v3.0: dane profilu sprzed aktualizacji (format 2.3.3)
  const me = activeProfile(), t = await kvGet("przed30:" + me.id);
  if (!t) return toast("Ten profil nie ma kopii sprzed 3.0.");
  const r = await saveFile(P.list.length > 1 ? `fitrpg_dane_przed_3.0_${safeName(me.name)}.json` : "fitrpg_dane_przed_3.0.json", t);
  if (r !== "abort") toast("Kopia sprzed 3.0 gotowa.");
}
function storageInfo() {
  const el = $("#stor"); if (!el) return;
  const kb = Math.round((P.last[P.active] || "").length / 1024);
  const est = navigator.storage && navigator.storage.estimate ? navigator.storage.estimate() : Promise.resolve(null);
  est.then(e => { el.textContent = `Profili: ${P.list.length} · dane aktywnego profilu: ${kb} KB` + (e ? ` · pamięć aplikacji: ${(e.usage / 1048576).toFixed(1)} MB z ${(e.quota / 1048576).toFixed(0)} MB` : "") + (DB.ls ? " · tryb zapasowy (bez IndexedDB)" : ""); });
}
async function exportProfile() {
  await S.saving;
  const me = activeProfile();
  const r = FITRPG_BETA
    ? await saveFile(P.list.length > 1 ? `fitrpg_v3beta_profil_${safeName(me.name)}.json` : "fitrpg_v3beta_profil.json", W.export_beta(APP_VERSION))
    : await saveFile(P.list.length > 1 ? `fitrpg_dane_${safeName(me.name)}.json` : "fitrpg_dane.json", W.export_data());   // v3.0: jak w 2.3.3
  if (r !== "abort") { localStorage.setItem(pk(KEY_BACKUP), nowIso()); toast("Kopia profilu gotowa."); }
}
async function exportAll() {                          // dane jako gotowy tekst z pamięci - bez przetwarzania w JavaScripcie
  await S.saving;
  const parts = [];
  for (const p of P.list) {
    const t = await kvGet("dane:" + p.id);
    if (t) parts.push(`{"uid":${JSON.stringify(p.id)},"name":${JSON.stringify(p.name)},"links":${JSON.stringify(p.links || [])},"data":${t}}`);
  }
  const head = FITRPG_BETA ? `"format":${JSON.stringify(BETA_FORMAT)},"kind":"wszystkie_profile"` : `"format":${JSON.stringify(BACKUP_FORMAT)}`;   // v3.0: format 2.3.3
  const text = `{${head},"v":1,"created":${JSON.stringify(nowIso())},"app":${JSON.stringify(APP_VERSION)},"profiles":[${parts.join(",")}]}`;
  const r = await saveFile(FITRPG_BETA ? "fitrpg_v3beta_wszystkie_profile.json" : `fitrpg_profile_${today()}.json`, text);
  if (r !== "abort") { const t = nowIso(); P.list.forEach(p => localStorage.setItem(KEY_BACKUP + ":" + p.id, t)); toast("Kopia wszystkich profili gotowa."); }
}
/* v3.0 Beta: zwykłe „Wczytaj” przyjmuje tylko pliki bety (znacznik FITRPG_V3BETA). Kopia z 2.3.3 - wyłącznie przez
   świadomy import (stable = true), z ostrzeżeniem, że dane zostaną skopiowane do testowej wersji. */
async function importFile(stable = false) {
  if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
  const files = await pickFiles(false); if (!files.length) return;
  const f = files[0], info = call("inspect_file", f.text);
  if (!info.ok) return toast(info.error, 5000);
  if (!FITRPG_BETA) stable = false;                   // v3.0: kopie z 2.3.3 i 3.0 wczytuje zwykłe „Wczytaj z pliku”
  else if (!stable && info.origin === "stable") return infoSheet("Kopia z FitRPG 2.3.3", "To plik z wersji 2.3.3. Aby skopiować jego dane do bety, użyj przycisku „Importuj kopię z FitRPG 2.3.3 do środowiska Beta” (Ustawienia → Kopie zapasowe).");
  if (stable && info.origin !== "stable") return infoSheet("Import z FitRPG 2.3.3", "To nie jest kopia z wersji 2.3.3. Pliki bety wczytasz przyciskiem „Wczytaj kopię bety z pliku”.");
  if (info.kind === "profil") { const r = call("px_load", f.text, true); return r.ok ? pxDecide(r) : infoSheet("Plik profilu", r.error); }
  if (info.kind === "kopia_profili") return restoreSheet(f, info, stable);
  const me = activeProfile();
  sheet(`<h2>${stable ? "Importować kopię z 2.3.3?" : "Wczytać kopię?"}</h2><pre class="txt small">Plik: ${esc(f.name)}\nProfil: ${esc(info.name || "?")} · wpisów: ${info.entries} · XP: ${info.total}</pre>
    ${stable ? `<div class="small" style="margin:6px 0">Dane zostaną <b>skopiowane do testowej wersji 3.0 Beta</b>. Aplikacja 2.3.3 i jej dane się nie zmienią. Nagrody RPG (monety, przedmioty) przysługują dopiero za nowe treningi w becie - nie za historię z 2.3.3.</div>` : ""}
    <div class="btns"><button class="primary" id="i1">Dodaj jako nowy profil</button></div>
    <div class="btns"><button class="danger" id="i2">Zastąp profil „${esc(me.name)}”</button><button id="i0">Anuluj</button></div>
    <div class="muted small">Przy zastąpieniu poprzednie dane profilu zostają w kopii automatycznej.</div>`, s => {
    $("#i0", s).onclick = closeSheet;
    $("#i1", s).onclick = async () => {
      closeSheet();
      if (!canAddProfile()) return;
      const id = await createProfile(info.name || "Profil z kopii", W.file_data(f.text));
      await switchProfile(id); openSub("profiles"); toast(`Dodano profil „${activeProfile().name}” i przełączono na niego.`, 4000);
    };
    $("#i2", s).onclick = () => {
      closeSheet();
      call("import_replace", f.text);
      S.pending = {}; savePending(); refreshHeader(); toast("Dane wczytane."); render();
    };
  });
}
function restoreSheet(f, info, stable = false) {
  const have = new Set(P.list.map(p => p.id));
  sheet(`<h2>${stable ? "Importować profile z 2.3.3?" : "Przywrócić profile z kopii?"}</h2><pre class="txt small">Plik: ${esc(f.name)}${info.created ? "\nUtworzono: " + esc(info.created.replace("T", " ")) : ""}\n\n${info.profiles.map(p => `• ${p.name}: wpisów ${p.entries}, XP ${p.total}${have.has(p.uid) ? "  (zastąpi profil na tym telefonie)" : "  (nowy)"}`).join("\n")}</pre>
    ${stable ? `<div class="small" style="margin:6px 0">Dane zostaną <b>skopiowane do testowej wersji 3.0 Beta</b>. Aplikacja 2.3.3 i jej dane się nie zmienią.</div>` : ""}
    <div class="muted small">Profile, które już są na tym telefonie, dostaną dane z kopii (poprzednie zostają w kopii automatycznej). Pozostałe zostaną dodane.</div>
    <div class="btns"><button id="r0">Anuluj</button><button class="primary" id="r1">Przywróć</button></div>`, s => {
    $("#r0", s).onclick = closeSheet;
    $("#r1", s).onclick = async () => {
      closeSheet();
      await S.saving;
      const skipped = [];
      for (const p of call("backup_split", f.text)) {
        const ex = P.list.find(x => x.id === p.uid);
        if (ex) {
          if (p.uid === P.active) { call("switch", p.data); continue; }          // zapis przez persist()
          await kvWrite({ ["dane:" + p.uid]: p.data });
          for (const l of p.links) addLink(ex, l);
        } else if (P.list.length >= S.filters.max_profiles) {
          skipped.push(p.name);                                                 // v2.2: limit profili
        } else {
          const id = /^[0-9a-f]{12}$/.test(p.uid) ? p.uid : newId();
          await kvWrite({ ["dane:" + id]: p.data });
          P.list.push({ id, name: p.name, links: p.links, created: today() }); P.copies[id] = [];
        }
      }
      await saveReg(); S.pending = {}; savePending(); refreshHeader(); render();
      if (skipped.length) infoSheet("Limit profili", `Przywrócono profile z kopii, ale bez: ${skipped.join(", ")} - na telefonie może być najwyżej ${S.filters.max_profiles} profile.\n\nUsuń nieużywany profil i wczytaj kopię jeszcze raz, aby je dodać.`);
      else toast("Profile przywrócone z kopii.", 4000);
    };
  });
}

/* ---------------- KOMPUTER (KOD QR) ----------------
   Komputer (zakładka Telefon) pokazuje kod QR: adres w sieci domowej i 6-cyfrowy kod. Telefon wysyła dane,
   komputer odpowiada wynikiem (połączone / swoje / telefonu) - po wymianie oba urządzenia mają te same dane.
   Najpierw bezpośrednio (fetch); gdy przeglądarka nie pozwala aplikacji z https łączyć się z http w sieci domowej -
   przez stronę komputera: dane w części adresu po "#" (nie są wysyłane w sieci jako adres), powrót z wynikiem. */
function linkMeta() { try { return JSON.parse(localStorage.getItem(pk(KEY_LINK)) || "{}") || {}; } catch (e) { return {}; } }
function setLinkMeta(m) { localStorage.setItem(pk(KEY_LINK), JSON.stringify(m)); }
function parseLink(t) { const m = String(t || "").match(/polacz=([0-9.]+):(\d{2,5}):(\d{6})/); return m ? { addr: `${m[1]}:${m[2]}`, code: m[3] } : null; }
async function gzB64(text) {
  const st = new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"));
  const buf = new Uint8Array(await new Response(st).arrayBuffer());
  let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
async function unB64gz(s) {
  s = s.replace(/-/g, "+").replace(/_/g, "/"); s += "===".slice((s.length + 3) % 4);
  const bin = atob(s), buf = Uint8Array.from(bin, c => c.charCodeAt(0));
  return await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
}
async function handleLinkHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  if (!h.get("fitrpg_wynik") && !h.get("polacz")) return null;
  history.replaceState(null, "", location.pathname + location.search);      // dane i kod znikają z paska adresu
  if (!PC_LINK) return () => infoSheet("Komputer", FITRPG_BETA
    ? "W wersji 3.0 Beta wymiana danych z programem na komputer jest niedostępna (program na komputer zna tylko wersję 2.3.3). Dane bety przenosisz na inny telefon: Więcej → Przekaż na inny telefon."
    : "W wersji 3.0 wymiana danych z programem na komputer jest na razie niedostępna (program na komputer zna tylko wersję 2.3.3). Dane przenosisz na inny telefon: Więcej → Przekaż na inny telefon, a kopię zapiszesz w pliku: Ustawienia → Kopie zapasowe.");
  S.tab = "more"; S.sub = "pc";
  if (h.get("polacz")) { S.link = parseLink("polacz=" + h.get("polacz")); return null; }
  const p = JSON.parse(localStorage.getItem(KEY_LINK_PEND) || "null");
  localStorage.removeItem(KEY_LINK_PEND);
  if (p && p.pid && p.pid !== P.active) await switchProfile(p.pid);     // wymiana dotyczyła tego profilu
  if (p) { S.link = { addr: p.addr, code: p.code }; S.linkConfirm = !!p.confirm; }
  try { const text = await unB64gz(h.get("fitrpg_wynik")); return () => applyLink(call("link_result", text)); }
  catch (e) { return () => infoSheet("Komputer", "Nie udało się odczytać odpowiedzi komputera. Spróbuj ponownie."); }
}
function renderPC() {
  const lm = linkMeta(), L = S.link, me = activeProfile();
  const canScan = canCamera();
  main().innerHTML = backBtn() + `<div class="card"><h3>POŁĄCZENIE Z KOMPUTEREM</h3>
    <div class="muted small">Na komputerze otwórz FitRPG → zakładka <b>Telefon</b> → <b>Pokaż kod QR</b>. Telefon i komputer muszą być w tej samej sieci Wi-Fi - dane nie wychodzą poza Twoją sieć domową.</div>
    <div class="small" style="margin-top:6px">Profil: <b>${esc(me.name)}</b> - wymiana dotyczy tylko tego profilu.${P.list.length > 1 ? " Na komputerze wybierz profil tej samej osoby (zakładka Ustawienia)." : ""}</div>
    ${canScan ? `<div class="btns"><button class="primary" id="lscan">${ic("camera", 18)}Skanuj kod QR</button></div>`
      : `<div class="muted small" style="margin-top:8px">Zeskanuj kod zwykłym aparatem telefonu albo wpisz adres i kod widoczne pod kodem QR. (Skaner w aplikacji działa w zainstalowanej aplikacji.)</div>`}
    <div class="fields" style="margin-top:10px"><div><label for="laddr">Adres komputera</label><input id="laddr" inputmode="url" autocomplete="off" placeholder="np. 192.168.0.200:8766" value="${esc(L ? L.addr : lm.addr || "")}"></div>
      <div><label for="lcode">Kod (6 cyfr)</label><input id="lcode" inputmode="numeric" autocomplete="off" maxlength="6" value="${esc(L ? L.code : "")}"></div></div>
    <div class="btns"><button id="lgo">${L ? "Zmień" : "Połącz"}</button></div></div>
  ${L ? `<div class="card"><h3>KOMPUTER ${esc(L.addr)}</h3>
    <div class="btns"><button class="primary" data-lm="sync">⇄ Synchronizuj (zalecane)</button></div>
    <div class="muted small">Łączy zmiany z obu urządzeń - na telefonie i komputerze będą te same, najnowsze dane.</div>
    <div class="btns"><button data-lm="push">Telefon → komputer</button><button data-lm="pull">Komputer → telefon</button></div>
    <div class="muted small">Zastępują dane na jednym urządzeniu danymi z drugiego (np. pierwsze przeniesienie danych na nowy telefon).</div></div>` : ""}
  <div class="muted small" style="padding:6px 4px">${lm.last ? `Ostatnia wymiana: ${esc(lm.last.replace("T", " "))}${lm.pc ? ` z komputerem „${esc(lm.pc)}”` : ""}` : "Jeszcze nie było wymiany z komputerem."}</div>`;
  bindBack();
  if ($("#lscan")) $("#lscan").onclick = scanQR;
  $("#lgo").onclick = () => {
    let a = $("#laddr").value.trim().replace(/^https?:\/\//, "").replace(/\/.*$/, ""), c = $("#lcode").value.trim();
    const fromQR = parseLink(a); if (fromQR) { S.link = fromQR; return renderPC(); }
    if (/^[0-9.]+$/.test(a)) a += ":8766";
    if (!/^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$/.test(a)) return toast("Wpisz adres jak pod kodem QR, np. 192.168.0.200:8766.", 4000);
    if (!/^\d{6}$/.test(c)) return toast("Kod ma 6 cyfr - jest pod kodem QR na komputerze.", 4000);
    S.link = { addr: a, code: c }; renderPC();
  };
  main().onclick = e => {
    const b = e.target.closest("[data-lm]"); if (!b) return;
    const mode = b.dataset.lm;
    S.linkConfirm = false;
    if (mode === "sync") return linkExchange("sync");
    confirmSheet(mode === "push" ? "Telefon → komputer" : "Komputer → telefon",
      mode === "push" ? `Dane aktywnego profilu na komputerze zostaną zastąpione danymi profilu „${me.name}” z tego telefonu.\n(Komputer zachowa kopię poprzednich danych w pliku fitrpg_dane.przed_telefonem.bak.)`
        : `Dane profilu „${me.name}” na tym telefonie zostaną zastąpione danymi aktywnego profilu z komputera.\n(Poprzednie dane zostają w kopii w pamięci aplikacji.)`,
      "Zastąp dane", () => linkExchange(mode));
  };
}
function scanQR() {
  openScanner("Skanuj kod z komputera", "Skieruj aparat na kod QR w zakładce Telefon programu na komputerze.", t => {
    const L = parseLink(t); if (!L) return false;
    closeSheet(); S.link = L; if (navigator.vibrate) navigator.vibrate(60); renderPC(); return true;
  });
}

/* ---------------- aparat: odczyt kodów QR (v2.1) ----------------
   BarcodeDetector (Android / Chrome) albo dołączony jsQR (iPhone i przeglądarki bez BarcodeDetector) - bez internetu. */
let jsqrLoading = null;
const canCamera = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) && window.isSecureContext;
function loadJsQR() {
  if (window.jsQR) return Promise.resolve();
  return jsqrLoading || (jsqrLoading = new Promise((ok, err) => {
    const s = document.createElement("script"); s.src = "jsqr.js";
    s.onload = ok; s.onerror = () => { jsqrLoading = null; err(new Error("brak pliku skanera")); };
    document.head.appendChild(s);
  }));
}
/* Jasność + rozmycie 3x3: uśrednia ziarno matrycy aparatu, jsQR czyta wtedy pewniej i szybciej (v2.1: w teście
   obrazów jak z aparatu 30/30 odczytów zamiast 21/30). */
function smooth3(d, n) {
  const N = n * n, g = new Float32Array(N), h = new Float32Array(N), out = new Uint8ClampedArray(N * 4);
  for (let i = 0, p = 0; i < N; i++, p += 4) g[i] = d[p] * .299 + d[p + 1] * .587 + d[p + 2] * .114;
  for (let y = 0; y < n; y++) {
    const o = y * n;
    for (let x = 0; x < n; x++) h[o + x] = g[o + (x > 0 ? x - 1 : x)] + g[o + x] + g[o + (x < n - 1 ? x + 1 : x)];
  }
  for (let y = 0; y < n; y++) {
    const o = y * n, up = y > 0 ? o - n : o, dn = y < n - 1 ? o + n : o;
    for (let x = 0; x < n; x++) { const v = (h[up + x] + h[o + x] + h[dn + x]) / 9, p = (o + x) * 4; out[p] = out[p + 1] = out[p + 2] = v; out[p + 3] = 255; }
  }
  return out;
}
async function makeDetector(video, forceJs = false) {
  if ("BarcodeDetector" in window && !forceJs) {
    try {
      const f = await BarcodeDetector.getSupportedFormats();
      if (f.includes("qr_code")) { const det = new BarcodeDetector({ formats: ["qr_code"] }); return async () => (await det.detect(video)).map(c => c.rawValue); }
    } catch (e) { /* jsQR */ }
  }
  await loadJsQR();
  const cv = document.createElement("canvas"), cx = cv.getContext("2d", { willReadFrequently: true });
  let k = 0;
  return async () => {
    const w = video.videoWidth, h = video.videoHeight; if (!w || !h) return [];
    const side = Math.min(w, h), n = Math.round(side * Math.min(1, 800 / side));      // środkowy kwadrat kadru
    cv.width = cv.height = n;
    cx.drawImage(video, (w - side) / 2, (h - side) / 2, side, side, 0, 0, n, n);
    const d = cx.getImageData(0, 0, n, n).data;
    const r = jsQR(k++ % 4 === 3 ? d : smooth3(d, n), n, n, { inversionAttempts: "dontInvert" });   // co 4. próba bez wygładzania
    return r ? [r.data] : [];
  };
}
async function wakeLock() { try { return navigator.wakeLock ? await navigator.wakeLock.request("screen") : null; } catch (e) { return null; } }
/* Okno aparatu. onCode(tekst) zwraca true, gdy skanowanie się skończyło (zamyka okno samo). */
async function openScanner(title, hint, onCode, extra = "") {
  if (!canCamera()) return toast("Aparat działa w aplikacji otwartej z adresu https (zainstalowanej).", 5000);
  let stream, stop = false;
  try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false }); }
  catch (e) { return toast("Brak dostępu do aparatu - zezwól aplikacji na używanie aparatu.", 5000); }
  sheet(`<h2>${esc(title)}</h2><video id="cam" playsinline muted style="width:100%;border-radius:12px;background:#000"></video>
    <div class="muted small" style="margin-top:6px">${hint}</div>${extra}
    <div class="btns"><button id="cx">Anuluj</button></div>`);
  const lock = await wakeLock();
  S.onClose = () => { stop = true; stream.getTracks().forEach(t => t.stop()); if (lock) lock.release().catch(() => {}); };
  const v = $("#cam"); v.srcObject = stream; await v.play().catch(() => {});
  $("#cx").onclick = closeSheet;
  let detect;
  try { detect = await makeDetector(v); } catch (e) { closeSheet(); return toast("Nie udało się uruchomić skanera: " + e.message, 5000); }
  const loop = async () => {
    if (stop) return;
    try { for (const t of await detect()) if (onCode(t)) { stop = true; break; } } catch (e) { /* kolejna klatka */ }
    if (!stop) setTimeout(loop, 80);
  };
  loop();
}
async function linkExchange(mode, first = false) {
  const L = S.link; if (!L) return;
  if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
  const lm = linkMeta(), sm = syncMeta(), ret = location.origin + location.pathname, me = activeProfile();
  const body = W.link_body(JSON.stringify({ k: L.code, mode, base: lm.base || "", device: sm.device, name: sm.name,
                                            app_url: ret, first_merge: first, puid: me.id, plinks: me.links || [],
                                            pname: me.name, confirm_profile: !!S.linkConfirm }));   // tekst JSON z Pythona
  sheet(`<h2>Łączenie z komputerem…</h2><p class="muted">${esc(L.addr)}</p>`);
  let text = null;
  if (!FORCE_NAV) {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 20000);
    try {
      const resp = await fetch(`http://${L.addr}/api/wymiana`, { method: "POST", headers: { "Content-Type": "application/json" },
        body, signal: ctl.signal, targetAddressSpace: "local" });
      text = await resp.text();
    } catch (e) { text = null; }
    clearTimeout(t);
  }
  if (text) return applyLink(call("link_result", text));
  // przez stronę komputera (aplikacja z https nie może wysłać danych bezpośrednio na adres http w sieci domowej)
  localStorage.setItem(KEY_LINK_PEND, JSON.stringify({ mode, addr: L.addr, code: L.code, at: Date.now(), pid: P.active, confirm: !!S.linkConfirm }));
  await S.saving;
  const d = await gzB64(body);
  sheet(`<h2>Przechodzę na stronę komputera…</h2><p class="muted small">Po wymianie aplikacja wróci tu sama. Jeśli strona się nie otworzy, sprawdź, czy telefon jest w tej samej sieci Wi-Fi i czy kod QR jest nadal widoczny na komputerze.</p>`);
  setTimeout(() => { location.href = `http://${L.addr}/#k=${L.code}&ret=${encodeURIComponent(ret)}&d=${d}`; }, 500);
}
function applyLink(r) {
  closeSheet();
  if (r.need_choice) {
    const h = call("header"), me = activeProfile();
    const go = (mode, first) => { S.linkConfirm = S.linkConfirm || !!r.profile_mismatch; linkExchange(mode, first); };
    return sheet(`<h2>${r.profile_mismatch ? "Inny profil na komputerze?" : "Pierwsze połączenie"}</h2><pre class="txt small">${esc(r.error)}</pre>
      <div class="small" style="margin:8px 0">Komputer „${esc(r.pc)}”${r.pc_profile ? `, profil „${esc(r.pc_profile)}”` : ""}: wpisów ${r.pc_entries}, XP ${r.pc_total}<br>Ten telefon, profil „${esc(me.name)}”: wpisów ${h.entries}, XP ${h.total}</div>
      <div class="btns"><button class="primary" id="c1">Połącz dane z obu</button></div>
      <div class="btns"><button id="c2">Telefon → komputer</button><button id="c3">Komputer → telefon</button></div>
      <div class="btns"><button id="c0">Anuluj</button></div>`, s => {
        $("#c0", s).onclick = () => { S.linkConfirm = false; closeSheet(); };
        $("#c1", s).onclick = () => go("sync", true);
        $("#c2", s).onclick = () => go("push");
        $("#c3", s).onclick = () => go("pull");
      });
  }
  S.linkConfirm = false;
  if (!r.ok) return infoSheet("Połączenie z komputerem", r.error || "Nie udało się połączyć z komputerem.");
  const lm = linkMeta(), me = activeProfile();      // dane już na telefonie (link_result) - zapamiętaj wspólną bazę
  Object.assign(lm, { base: r.digest, last: nowIso(), pc: r.pc, pc_profile: r.pc_profile || "", addr: S.link ? S.link.addr : lm.addr });
  setLinkMeta(lm);
  if (r.pc_puid && addLink(me, r.pc_puid)) saveReg();
  refreshHeader(); render();
  infoSheet("Gotowe", `${r.summary}\n\nNa telefonie (profil „${me.name}”) i komputerze${r.pc_profile ? ` (profil „${r.pc_profile}”)` : ""} są teraz te same dane: wpisów ${r.entries}, XP ${r.total}.`);
}
/* Ustawienia → Aplikacja (v2.3; wcześniej „Ustawienia aplikacji”): nazwa telefonu, wersja, aktualizacje, instalacja. */
function renderAbout() {
  main().innerHTML = backBtn() + `<div class="card"><h3>TEN TELEFON</h3>
    <div class="fields"><div style="grid-column:1/-1"><label for="dname">Nazwa telefonu (widać ją na komputerze i na drugim telefonie przy przekazywaniu)</label><input id="dname" maxlength="40" value="${esc(syncMeta().name)}"></div></div></div>
  <div class="card"><h3>WERSJA I AKTUALIZACJE</h3>
    <div>FitRPG <b>v${esc(call("header").version)}</b></div>
    <div class="muted small">Wersja aplikacji: ${APP_VERSION}</div>
    <div class="muted small" style="margin-top:6px">Aplikacja działa bez internetu po pierwszym uruchomieniu i aktualizuje się sama: gdy pojawi się nowa wersja, u góry ekranu zobaczysz pasek - dotknij go. Twoje dane zostają.</div>
    <div class="btns"><button id="upd">Sprawdź aktualizację</button></div>
    ${STANDALONE ? `<div class="small green" style="margin-top:6px">${ic("check", 14)} Działa jako zainstalowana aplikacja.</div>`
      : S.installed ? `<div class="small green" style="margin-top:6px">${ic("check", 14)} Zainstalowana - otwieraj ją z ikony na ekranie głównym.</div>`
      : (S.installEvt || IS_IOS) ? `<div class="btns"><button class="primary" id="inst">${IS_IOS ? "Pokaż, jak zainstalować" : "Zainstaluj aplikację"}</button></div>` : ""}</div>
  <div class="card"><h3>INSTALACJA NA TELEFONIE</h3>
    <div class="muted small" style="${IS_IOS ? "color:var(--text)" : ""}"><b>iPhone:</b> otwórz adres aplikacji w Safari → przycisk <b>Udostępnij</b> (kwadrat ze strzałką) → <b>„Do ekranu początkowego”</b> → Dodaj. Kody QR (komputer, drugi telefon) skanuj aparatem w aplikacji - zwykły aparat otworzyłby Safari zamiast aplikacji.</div>
    <div class="muted small" style="margin-top:4px;${IS_IOS ? "" : "color:var(--text)"}"><b>Android:</b> Chrome → menu <b>⋮</b> → <b>„Zainstaluj aplikację”</b> (albo „Dodaj do ekranu głównego”).</div></div>
  <div class="muted small" style="padding:2px 6px">Ta sama logika co w programie na komputer (rdzeń w Pythonie uruchamiany w przeglądarce). Odczyt kodów QR na iPhonie: jsQR (licencja Apache 2.0, plik jsqr_LICENSE.txt).</div>
  <div class="muted small" id="stor" style="padding:6px"></div>`;
  bindBack();
  $("#dname").onchange = e => { const mm = syncMeta(); mm.name = e.target.value.trim().slice(0, 40) || "Telefon"; setSyncMeta(mm); toast("Nazwa telefonu zapisana."); };
  $("#upd").onclick = async () => { const r = await navigator.serviceWorker?.getRegistration(); if (r) { await r.update(); toast(r.installing || r.waiting ? "Pobieranie nowej wersji…" : "Masz najnowszą wersję."); } else toast("Aktualizacje działają po zainstalowaniu ze strony (https)."); };
  if ($("#inst")) $("#inst").onclick = () => installNow();
  storageInfo();
}

/* ---------------- PROFILE (v2.1) ----------------
   Profile są niezależne (np. podopieczni trenera personalnego): każdy ma własne dane, kopie, serie w toku, dungeon
   i wymianę z komputerem. Przekazanie i wymiana z komputerem dotyczą zawsze tylko AKTYWNEGO profilu.
   Przełączanie i zarządzanie: Więcej → Profile (v2.3: przycisk w nagłówku otwiera Ustawienia). */
const profStats = p => `${p.n ?? "?"} wpisów · ${p.xp ?? 0} XP${p.last ? " · ostatni trening " + p.last : ""}${p.unrel ? ` · <b class="neg">wpisy do weryfikacji</b>` : ""}`;
const profRows = (me, attr) => P.list.map(p => `<div class="item tap" ${attr}="${p.id}"><span class="mic">${ic(p.id === me.id ? "check" : "ring", 20)}</span>
  <div class="nm"><b>${esc(p.name)}${p.id === me.id ? ` <span class="pill on">aktywny</span>` : ""}</b><span class="muted small">${profStats(p)}</span></div><span class="muted">›</span></div>`).join("");
function renderProfiles() {
  const me = activeProfile();
  main().innerHTML = backBtn() + `<div class="card"><h3>PROFILE</h3>
    <div class="muted small">Każdy profil to osobna postać z własnymi treningami, XP, zadaniami i odznakami - np. dla każdego podopiecznego trenera. Dotknij profilu, aby się na niego przełączyć, zmienić nazwę albo go usunąć.</div></div>
    <div class="list">${profRows(me, "data-pid")}</div>
    <div class="btns"><button class="primary" id="pnew">＋ Nowy profil</button></div>`;
  bindBack();
  $("#pnew").onclick = newProfileSheet;
  main().onclick = e => { const p = e.target.closest("[data-pid]"); if (p) profileSheet(P.list.find(x => x.id === p.dataset.pid)); };
}
/* Przekaż na inny telefon: dwie duże decyzje (wysyła / odbiera) i instrukcja krok po kroku. */
function renderTransfer() {
  const me = activeProfile();
  main().innerHTML = backBtn() + `<div class="card"><h3>PRZEKAŻ NA INNY TELEFON</h3>
    <div class="small">Przekazywany jest tylko aktywny profil: <b>${esc(me.name)}</b>.</div>
    <div class="muted small" style="margin-top:4px">Np. po treningu prowadzonym przez trenera. Telefony nie potrzebują internetu ani Wi-Fi.</div></div>
    <div class="list menu">
      <div class="item tap" data-tx="send"><span class="mic">${ic("send", 26)}</span><div class="nm"><b>Ten telefon WYSYŁA</b><span class="muted small">pokaże kody QR do zeskanowania</span></div><span class="muted">›</span></div>
      <div class="item tap" data-tx="recv"><span class="mic">${ic("receive", 26)}</span><div class="nm"><b>Ten telefon ODBIERA</b><span class="muted small">włączy aparat i zeskanuje kody</span></div><span class="muted">›</span></div></div>
    <div class="card" style="margin-top:10px"><h3>JAK TO ZROBIĆ</h3>
      <div class="small">1. Na telefonie z nowymi treningami wybierz <b>Ten telefon WYSYŁA</b>.<br>2. Na drugim telefonie wybierz <b>Ten telefon ODBIERA</b> i skieruj aparat na ekran pierwszego.<br>3. Gdy drugi telefon pokaże „Gotowe”, na pierwszym dotknij <b>„Drugi telefon odebrał”</b>.<br>4. Żeby oba telefony miały wszystko, powtórz to w drugą stronę.</div>
      <div class="muted small" style="margin-top:6px">Za pierwszym razem przechodzą całe dane, potem tylko zmiany - wtedy wystarczy kilka kodów.</div></div>
    <div class="card"><h3>BEZ APARATU - PRZEZ PLIK</h3>
      <div class="muted small">Gdy aparat nie łapie kodów albo danych jest bardzo dużo: wyślij plik (np. przez AirDrop, Quick Share albo komunikator) i wczytaj go na drugim telefonie.</div>
      <div class="btns"><button id="pxfs">${ic("file", 18)}Wyślij plik</button><button id="pxfl">${ic("folder", 18)}Wczytaj plik</button></div></div>`;
  bindBack();
  $("#pxfs").onclick = pxFileSend;
  $("#pxfl").onclick = importFile;
  main().onclick = e => { const t = e.target.closest("[data-tx]"); if (t) (t.dataset.tx === "send" ? pxSend(false) : pxReceive()); };
}
function newProfileSheet() {
  if (!canAddProfile()) return;
  sheet(`<h2>Nowy profil</h2><div class="muted small">Np. imię podopiecznego. Nowy profil zaczyna od zera - po utworzeniu uzupełnij dane bohatera (płeć, wiek, wzrost, waga): XP jest liczone względem możliwości.</div>
    <div class="fields"><div style="grid-column:1/-1"><label for="pnm">Nazwa profilu</label><input id="pnm" maxlength="60" autocomplete="off"></div>
      <div style="grid-column:1/-1"><label for="pfit">Sprawność tej osoby (samoocena)</label><select id="pfit">${call("profile").fit_texts.map((t, k) => `<option value="${k + 1}" ${k === 2 ? "selected" : ""}>${k + 1} – ${esc(t)}</option>`).join("")}</select></div></div>
    <div class="btns"><button id="n0">Anuluj</button><button class="primary" id="n1">Utwórz i przełącz</button></div>`, s => {
    $("#pnm", s).focus();
    $("#n0", s).onclick = closeSheet;
    $("#n1", s).onclick = async () => {
      const name = $("#pnm", s).value.trim();
      if (!name) return toast("Wpisz nazwę profilu.");
      const fit = +$("#pfit", s).value;
      closeSheet();
      const id = await createProfile(name);
      await switchProfile(id);
      call("set_fitness", fit);                     // trudność pierwszych zadań tej osoby
      openSub("hero");
      toast(`Profil „${name}” utworzony - uzupełnij dane bohatera.`, 4500);
    };
  });
}
function profileSheet(p) {
  if (!p) return;
  const act = p.id === P.active;
  sheet(`<h2>${esc(p.name)}</h2><div class="muted small">${profStats(p)}${act ? " · aktywny profil" : ""}</div>
    ${act ? `<div class="fields"><div style="grid-column:1/-1"><label for="pren">Nazwa profilu (imię bohatera)</label><input id="pren" maxlength="60" value="${esc(p.name)}"></div></div>
             <div class="btns"><button class="primary" id="psave">Zapisz nazwę</button></div>
             <div class="muted small">Aktywnego profilu nie można usunąć - najpierw przełącz na inny.</div>`
          : `<div class="btns"><button class="primary" id="psw">Przełącz na ten profil</button></div>
             <div class="btns"><button class="danger" id="pdel">Usuń profil…</button></div>`}
    <div class="btns"><button id="pcl">Zamknij</button></div>`, s => {
    $("#pcl", s).onclick = closeSheet;
    if (act) $("#psave", s).onclick = () => {
      const r = call("rename", $("#pren", s).value);
      if (!r.ok) return toast(r.error);
      closeSheet(); refreshHeader(); render(); toast("Nazwa zmieniona.");
    };
    else {
      $("#psw", s).onclick = async () => { closeSheet(); await switchProfile(p.id); S.tab = "train"; S.sub = null; render(); window.scrollTo(0, 0); toast(`Profil: ${activeProfile().name}`); };
      $("#pdel", s).onclick = () => deleteSheet(p);
    }
  });
}
function deleteSheet(p) {
  sheet(`<h2>Usunąć profil „${esc(p.name)}”?</h2><pre class="txt small">Wszystkie dane tego profilu (treningi, XP, odznaki, kopie automatyczne) zostaną usunięte z tego telefonu. Tego nie da się cofnąć.\n\nNajpierw możesz pobrać kopię - wczytasz ją później w Ustawienia → Kopie zapasowe.</pre>
    <div class="btns"><button class="primary" id="d1">Pobierz kopię i usuń</button></div>
    <div class="btns"><button class="danger" id="d2">Usuń bez kopii</button><button id="d0">Anuluj</button></div>`, s => {
    const del = async () => { await deleteProfile(p.id); closeSheet(); render(); toast(`Profil „${p.name}” usunięty.`); };
    $("#d0", s).onclick = closeSheet;
    $("#d1", s).onclick = async () => {
      const t = await kvGet("dane:" + p.id);
      const r = FITRPG_BETA
        ? await saveFile(`fitrpg_v3beta_profil_${safeName(p.name)}.json`,
          `{"format":${JSON.stringify(BETA_FORMAT)},"kind":"profil","v":1,"created":${JSON.stringify(nowIso())},"app":${JSON.stringify(APP_VERSION)},"data":${t || "{}"}}`)
        : await saveFile(`fitrpg_dane_${safeName(p.name)}.json`, t || "{}");      // v3.0: jak w 2.3.3
      if (r === "abort") return toast("Kopia nie została zapisana - profil nie został usunięty.", 4000);
      del();
    };
    $("#d2", s).onclick = del;
  });
}

/* ---------------- PODZIEL SIĘ APLIKACJĄ (v2.1) ---------------- */
function drawQR(cv, rows, quiet = 4) {
  const n = rows.length + quiet * 2, ctx = cv.getContext("2d"), px = Math.floor(cv.width / n), off = Math.floor((cv.width - px * n) / 2);
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.fillStyle = "#000";
  rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) if (r[x] === "1") ctx.fillRect(off + (x + quiet) * px, off + (y + quiet) * px, px, px); });
}
function shareApp() {
  const url = location.origin + location.pathname;
  sheet(`<h2>Podziel się aplikacją</h2><div class="muted small">Druga osoba skanuje ten kod zwykłym aparatem telefonu i otwiera stronę FitRPG.</div>
    <div class="qrbox"><canvas id="shcv" width="592" height="592"></canvas></div>
    <div class="small center" style="word-break:break-all">${esc(url)}</div>
    <div class="small" style="margin-top:8px"><b>Instalacja:</b> Android - Chrome → ⋮ → „Zainstaluj aplikację”. iPhone - Safari → Udostępnij → „Do ekranu początkowego”.</div>
    <div class="muted small" style="margin-top:6px">Udostępniasz tylko aplikację - Twoje treningi i profile zostają na tym telefonie.</div>
    <div class="btns">${navigator.share ? `<button class="primary" id="shs">Wyślij link</button>` : ""}<button id="shc">Kopiuj link</button></div>
    <div class="btns"><button id="shx">Zamknij</button></div>`, s => {
    $("#shx", s).onclick = closeSheet;
    if ($("#shs", s)) $("#shs", s).onclick = () => navigator.share({ title: "FitRPG", text: "FitRPG - trening jako gra RPG. Otwórz i zainstaluj aplikację:", url }).catch(() => {});
    $("#shc", s).onclick = async () => {
      try { await navigator.clipboard.writeText(url); toast("Link skopiowany."); } catch (e) { toast(url, 6000); }
    };
  });
  drawQR($("#shcv"), call("qr_rows", url, "M"));
}

/* ---------------- PRZEKAZANIE PROFILU MIĘDZY TELEFONAMI (v2.1) ----------------
   Wyślij: animowany kod QR (fitrpg_przekaz.py: całe dane albo tylko zmiany od stanu znanego drugiemu telefonowi).
   Odbierz: aparat zbiera ramki, Python odtwarza dane nadawcy i łączy je z AKTYWNYM profilem tego telefonu. */
const pxMeta = () => { const me = activeProfile(), sm = syncMeta(); return JSON.stringify({ uid: me.id, name: me.name, links: me.links || [], device: sm.device, device_name: sm.name, app: APP_VERSION }); };
async function pxSend(full) {
  if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
  await S.saving;
  const me = activeProfile();
  const r = call("px_make", pxMeta(), (await kvGet("znane:" + me.id)) || "", !!full);
  if (!r.ok) return infoSheet("Przekazanie profilu", r.error);
  await kvWrite({ ["znane:" + me.id]: r.known });
  const fr = r.frames, cache = {};
  let i = 0, timer = null;
  sheet(`<h2>Wyślij profil „${esc(me.name)}”</h2>
    <div class="muted small">Na drugim telefonie: <b>Więcej → Przekaż na inny telefon → Ten telefon ODBIERA</b> i skieruj aparat na ten ekran.${fr.length > 1 ? " Kody zmieniają się same - trzymaj aparat, aż zbierze wszystkie." : ""}</div>
    <div class="qrbox"><canvas id="pxcv" width="595" height="595"></canvas></div>
    <div class="row small"><span class="grow" id="pxi"></span><span class="muted" style="flex:none">${r.delta ? "tylko zmiany" : "całe dane"} · ${r.entries} wpisów</span></div>
    ${r.delta ? `<div class="btns"><button id="pxfull">Wyślij całość</button></div><div class="muted small">„Wyślij całość”, gdy drugi telefon napisze, że brakuje wspólnego stanu.</div>` : ""}
    <div class="btns"><button class="primary" id="pxok">${ic("tick", 16)}Drugi telefon odebrał</button><button id="pxx">Zamknij</button></div>`);
  const lock = await wakeLock();
  const draw = () => {
    const cv = $("#pxcv"); if (!cv) return;
    drawQR(cv, cache[i] || (cache[i] = call("px_qr", fr[i], r.ver, r.ecl)));
    $("#pxi").textContent = fr.length > 1 ? `Kod ${i + 1} z ${fr.length}` : "Jeden kod";
    i = (i + 1) % fr.length;
  };
  draw();
  if (fr.length > 1) timer = setInterval(draw, 450);
  S.onClose = () => { clearInterval(timer); if (lock) lock.release().catch(() => {}); };
  $("#pxx").onclick = closeSheet;
  $("#pxok").onclick = async () => {
    await kvWrite({ ["znane:" + me.id]: W.px_confirm((await kvGet("znane:" + me.id)) || "", r.dig) });
    closeSheet(); toast("Zapamiętano - następnym razem wystarczą same zmiany.", 4000);
  };
  if ($("#pxfull")) $("#pxfull").onclick = () => { closeSheet(); pxSend(true); };
}
async function pxFileSend() {
  await S.saving;
  const me = activeProfile();
  const r = call("px_file", pxMeta(), (await kvGet("znane:" + me.id)) || "");
  await kvWrite({ ["znane:" + me.id]: r.known });
  const res = await saveFile(r.name, r.text);
  if (res !== "abort") toast("Plik profilu gotowy. Na drugim telefonie: Więcej → Przekaż na inny telefon → Wczytaj plik.", 5000);
}
function pxReceive() {
  if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
  const got = {};
  let tid = null, n = 0;
  openScanner("Odbierz profil", "Na drugim telefonie: <b>Więcej → Przekaż na inny telefon → Ten telefon WYSYŁA</b>. Skieruj aparat na zmieniające się kody - zbieram je po kolei.", t => {
    const m = (FITRPG_BETA ? /^FB3([0-9A-Z]{4})(\d{3})(\d{3})([\s\S]*)\.$/ : /^FP1([0-9A-Z]{4})(\d{3})(\d{3})([\s\S]*)\.$/).exec(t);   // beta: ramki FB3; 3.0: FP1 jak 2.3.3
    if (!m) return false;
    const k = +m[2], N = +m[3];
    if (m[1] !== tid) { tid = m[1]; n = N; Object.keys(got).forEach(x => delete got[x]); }   // nowy przekaz (np. „Wyślij całość”)
    if (k < 1 || k > n) return false;
    if (!got[k]) { got[k] = m[4]; if (navigator.vibrate) navigator.vibrate(15); }
    const c = Object.keys(got).length, el = $("#pxprog");
    if (el) el.innerHTML = `Odebrano kodów: <b>${c} / ${n}</b><div class="pxgrid">${Array.from({ length: n }, (_, j) => `<i class="${got[j + 1] ? "on" : ""}"></i>`).join("")}</div>`;
    if (c < n) return false;
    closeSheet();
    pxLoaded(call("px_load", Array.from({ length: n }, (_, j) => got[j + 1]).join(""), false));
    return true;
  }, `<div id="pxprog" class="small" style="margin-top:8px">Czekam na pierwszy kod…</div>`);
}
function pxLoaded(info) {
  if (navigator.vibrate) navigator.vibrate(80);
  if (!info.ok) return infoSheet("Odbiór profilu", info.error);
  pxDecide(info);
}
async function pxDecide(info, forced = false) {
  const me = activeProfile();
  const mine = p => p.id === info.uid || (p.links || []).includes(info.uid) || (info.links || []).includes(p.id);
  const other = P.list.find(p => p.id !== me.id && mine(p));
  if (!forced && other && !mine(me)) {             // ta osoba ma na tym telefonie inny (nieaktywny) profil
    return sheet(`<h2>Profil „${esc(info.name)}”</h2><div class="small">Odebrany profil jest połączony z profilem <b>${esc(other.name)}</b> na tym telefonie, a aktywny jest „${esc(me.name)}”.</div>
      <div class="btns"><button class="primary" id="c1">Przełącz na „${esc(other.name)}” i odbierz</button></div>
      <div class="btns"><button id="c2">Odbierz do „${esc(me.name)}”</button><button id="c0">Anuluj</button></div>`, s => {
      $("#c0", s).onclick = closeSheet;
      $("#c1", s).onclick = async () => { closeSheet(); await switchProfile(other.id); render(); pxDecide(info, true); };
      $("#c2", s).onclick = () => { closeSheet(); pxDecide(info, true); };
    });
  }
  const a = call("px_analyze", (await kvGet("znane:" + me.id)) || "", me.id, JSON.stringify(me.links || []));
  if (!a.ok) return infoSheet("Odbiór profilu", a.error);
  const head = `<div class="small" style="margin:6px 0 10px">Odebrano profil <b>${esc(a.name)}</b> z telefonu „${esc(a.devn)}”: wpisów ${a.n}, XP ${a.xp}.<br>Aktywny profil na tym telefonie: <b>${esc(me.name)}</b> (wpisów ${a.local_n}, XP ${a.local_xp}).</div>`;
  const ask = (title, body, buttons) => sheet(`<h2>${esc(title)}</h2>${head}${body}${buttons}<div class="btns"><button id="c0">Anuluj</button></div>`, s => {
    $("#c0", s).onclick = closeSheet;
    s.querySelectorAll("[data-px]").forEach(b => (b.onclick = () => {
      const ch = b.dataset.px;
      if (ch === "replace") return confirmSheet("Zastąpić dane?", `Dane profilu „${me.name}” na tym telefonie zostaną zastąpione danymi profilu „${a.name}”.\n(Poprzednie dane zostają w kopii automatycznej.)`, "Zastąp dane", () => pxFinish(me, ch, a));
      closeSheet(); pxFinish(me, ch, a);
    }));
  });
  const canNew = P.list.length < S.filters.max_profiles;                  // v2.2: limit profili
  const btnNew = canNew ? `<div class="btns"><button data-px="new">Zapisz jako nowy profil „${esc(a.name)}”</button></div>`
    : `<div class="muted small" style="margin-top:6px">Nowego profilu nie da się dodać - osiągnięto limit ${S.filters.max_profiles} profili.</div>`;
  switch (a.situation) {
    case "need_full":
      return infoSheet("Brakuje wspólnego stanu", "Drugi telefon wysłał tylko zmiany od wcześniejszego przekazania, którego ten telefon nie zna.\n\nNa telefonie nadawcy dotknij „Wyślij całość” i zeskanuj kody jeszcze raz.");
    case "same":
      await pxFinish(me, "none", a);
      return infoSheet("Odbiór profilu", `Profil „${me.name}” ma już dokładnie te same dane co drugi telefon.`);
    case "nothing":
      await pxFinish(me, "none", a);
      return infoSheet("Odbiór profilu", `Drugi telefon nie ma nowych danych - profil „${me.name}” na tym telefonie jest nowszy.\n\nAby przekazać zmiany na drugi telefon, tutaj wybierz „Ten telefon WYSYŁA”, a tam „Ten telefon ODBIERA”.`);
    case "pull":
      if (!a.linked && a.local_empty && !forced && canNew)
        return ask("Odebrano profil", `<div class="muted small">Aktywny profil „${esc(me.name)}” nie ma jeszcze treningów.</div>`,
          `<div class="btns"><button class="primary" data-px="new">Zapisz jako nowy profil „${esc(a.name)}”</button></div><div class="btns"><button data-px="merge">Zapisz w profilu „${esc(me.name)}”</button></div>`);
      return ask("Odebrano zmiany", `<div class="muted small">Ten telefon nie miał nowych zmian w tym profilu - zapisane zostaną dane z drugiego telefonu.</div>`,
        `<div class="btns"><button class="primary" data-px="merge">Zapisz dane</button></div>`);
    case "merge":
      return ask("Odebrano zmiany", `<div class="muted small">Oba telefony mają nowe treningi - zostaną połączone (bez podwójnych nagród).</div>`,
        `<div class="btns"><button class="primary" data-px="merge">Połącz zmiany</button></div>`);
    default:                                          // choice: pierwsze przekazanie, oba profile mają treningi
      return ask("Pierwsze przekazanie", `<div class="muted small">Te profile nie wymieniały jeszcze danych. Jeśli to ta sama osoba - połącz dane (suma treningów z obu telefonów). Jeśli nie - zapisz jako nowy profil.</div>`,
        `<div class="btns"><button class="primary" data-px="merge">Połącz z profilem „${esc(me.name)}”</button></div>${btnNew}<div class="btns"><button class="danger" data-px="replace">Zastąp dane profilu „${esc(me.name)}”</button></div>`);
  }
}
async function pxFinish(me, choice, a) {
  if (choice === "new" && !canAddProfile()) return;   // v2.2: limit profili (odebrane dane czekają - można wybrać Połącz)
  const r = call("px_apply", choice, (await kvGet("znane:" + me.id)) || "");
  if (!r.ok) return infoSheet("Odbiór profilu", r.error);
  if (choice === "new") {
    const id = await createProfile(r.name, r.new_data, a.uid ? [a.uid] : [], r.known);
    await switchProfile(id);
    S.tab = "train"; S.sub = null; render();
    return infoSheet("Gotowe", `Zapisano nowy profil „${r.name}” i przełączono na niego.`);
  }
  addLink(me, a.uid);
  await kvWrite({ ["znane:" + me.id]: r.known });
  await saveReg();
  if (choice === "none") return;
  refreshHeader(); render();
  infoSheet("Gotowe", `${r.summary}\n\nProfil „${me.name}”: wpisów ${r.entries}, XP ${r.total}.`);
}

/* ---------------- instalacja i aktualizacje (PWA) ----------------
   v2.3.1: instalacja jednym przyciskiem. Android / komputer (Chrome, Edge): przeglądarka zgłasza gotowość do
   instalacji (beforeinstallprompt) - przycisk „Zainstaluj aplikację” otwiera jej systemowe okno; po instalacji
   ikona jest na ekranie głównym, a na komputerze aplikacja sama otwiera się w osobnym oknie. Przeglądarka na
   telefonie nie pozwala stronie zamknąć karty ani samej uruchomić aplikacji - pokazujemy, co zrobić. iPhone (Safari)
   nie ma przycisku instalacji - instrukcja krok po kroku (dane z Safari nie przechodzą do aplikacji, więc najpierw
   instalacja). */
const STANDALONE = (window.matchMedia && matchMedia("(display-mode: standalone)").matches) || navigator.standalone === true;
const KEY_INSTALL_LATER = NS + "instalacja_pozniej";
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); S.installEvt = e; refreshInstallUI(); });
window.addEventListener("appinstalled", () => { S.installEvt = null; S.installed = true; refreshInstallUI(); installedSheet(); });
if (!STANDALONE && navigator.getInstalledRelatedApps)                  // aplikacja już zainstalowana (Chrome, Android)
  navigator.getInstalledRelatedApps().then(a => { if (a && a.length) { S.installed = true; refreshInstallUI(); } }).catch(() => {});
const canInstall = () => !STANDALONE && (S.installEvt || IS_IOS || S.installed);
function installCard() {
  if (!canInstall()) return "";
  const later = Date.parse(localStorage.getItem(KEY_INSTALL_LATER) || "") || 0;
  if (later > Date.now() && !S.installed) return "";
  if (S.installed) return `<div class="card install" id="instcard"><b>${ic("check", 18)} FitRPG jest zainstalowana</b>
    <div class="small" style="margin-top:4px">Otwieraj ją z ikony na ekranie głównym - działa w pełnym oknie i bez internetu, z tymi samymi danymi. Tę kartę przeglądarki możesz zamknąć.</div></div>`;
  return `<div class="card install" id="instcard"><b>${ic("phone", 18)} Zainstaluj FitRPG</b>
    <div class="small" style="margin:4px 0 8px">Ikona na ekranie głównym, pełny ekran i działanie bez internetu.${IS_IOS ? " Na iPhonie zrób to przed pierwszym treningiem - dane z Safari nie przechodzą do zainstalowanej aplikacji." : ""}</div>
    <div class="row"><button class="primary" id="inst_go">${IS_IOS ? "Pokaż, jak zainstalować" : "Zainstaluj aplikację"}</button><button class="ghost" id="inst_later" style="flex:none">Nie teraz</button></div></div>`;
}
function bindInstallCard() {
  if ($("#inst_go")) $("#inst_go").onclick = () => installNow();
  if ($("#inst_later")) $("#inst_later").onclick = () => { localStorage.setItem(KEY_INSTALL_LATER, new Date(Date.now() + 3 * 86400000).toISOString()); $("#instcard").remove(); };
}
function refreshInstallUI() {                       // przycisk pojawia się, gdy przeglądarka będzie gotowa
  if (!W || !S.filters) return;
  if (S.tab === "train" && !S.ex) {
    const c = $("#instcard"), h = installCard();
    if (c) c.outerHTML = h; else if (h) main().insertAdjacentHTML("afterbegin", h);
    bindInstallCard();
  }
  if (S.tab === "more" && S.sub === "about") render();
}
async function installNow(after) {
  if (STANDALONE) return toast("Aplikacja jest już uruchomiona jako zainstalowana.");
  if (S.installed) return installedSheet();
  if (IS_IOS) return iosInstallSheet(after);
  if (!S.installEvt) {
    return infoSheet("Instalacja", "Przeglądarka nie zgłosiła jeszcze gotowości do instalacji (zdarza się przy pierwszym otwarciu).\n\nZainstaluj ręcznie: menu przeglądarki (⋮ w prawym górnym rogu) → „Zainstaluj aplikację” (albo „Dodaj do ekranu głównego”).");
  }
  const ev = S.installEvt;
  try {
    ev.prompt();
    const { outcome } = await ev.userChoice;
    S.installEvt = null;
    if (outcome === "accepted") { S.installed = true; refreshInstallUI(); installedSheet(); }
    else { toast("Instalację możesz dokończyć później: Ustawienia → Aplikacja.", 4000); if (after) after(); }
  } catch (e) { console.warn(e); toast("Nie udało się otworzyć instalacji - spróbuj z menu przeglądarki (⋮).", 4000); }
}
function installedSheet() {
  // na komputerze Chrome po instalacji sam przenosi stronę do okna aplikacji - wtedy okienko jest zbędne
  if (STANDALONE || (window.matchMedia && matchMedia("(display-mode: standalone)").matches)) return;
  sheet(`<h2>${ic("check", 22)}Zainstalowano FitRPG</h2>
    <div class="small">Ikona FitRPG jest na ekranie głównym telefonu (czasem pojawia się po kilku sekundach). Otwieraj aplikację z ikony - działa w pełnym oknie i bez internetu. Twoje dane są te same.</div>
    <div class="muted small" style="margin-top:8px">Przeglądarka nie pozwala stronie samej przełączyć się do aplikacji. Zamknij tę kartę i dotknij ikony FitRPG.</div>
    <div class="btns"><button class="primary" id="ic_close">Zamknij kartę przeglądarki</button></div>
    <div class="btns"><button id="ic_stay">Zostań w przeglądarce</button></div>`, s => {
    $("#ic_close", s).onclick = () => { window.close(); setTimeout(() => toast("Przeglądarka nie pozwala zamknąć karty ze strony - zamknij ją ręcznie i otwórz FitRPG z ikony.", 5000), 400); };
    $("#ic_stay", s).onclick = closeSheet;
  });
}
function iosInstallSheet(after) {
  sheet(`<h2>Zainstaluj na iPhonie</h2>
    <div class="list menu" style="margin-top:8px">
      <div class="item"><span class="mic"><b>1</b></span><div class="nm"><b>Dotknij „Udostępnij”</b><span class="muted small">kwadrat ze strzałką w górę - na dole ekranu Safari</span></div></div>
      <div class="item"><span class="mic"><b>2</b></span><div class="nm"><b>Wybierz „Do ekranu początkowego”</b><span class="muted small">przewiń listę w dół, jeśli jej nie widać</span></div></div>
      <div class="item"><span class="mic"><b>3</b></span><div class="nm"><b>Dotknij „Dodaj”</b><span class="muted small">potem otwieraj FitRPG z ikony na ekranie</span></div></div></div>
    <div class="muted small" style="margin-top:8px">Safari nie pozwala zainstalować aplikacji jednym przyciskiem. Zainstaluj ją przed pierwszym treningiem - dane wpisane w Safari nie przechodzą do zainstalowanej aplikacji (gdyby już były: przenieś je przez Więcej → Przekaż na inny telefon → Wyślij plik).</div>
    <div class="btns"><button class="primary" id="ios_ok">Rozumiem</button></div>`, s => ($("#ios_ok", s).onclick = () => { closeSheet(); if (after) after(); }));
}
/* pierwsze uruchomienie w przeglądarce: najpierw propozycja instalacji, potem zwykłe powitanie */
function firstRunSheet() {
  if (!canInstall() || S.installed) return welcomeSheet();
  sheet(`<h2>Witaj w FitRPG!</h2><div class="small">Zacznij od instalacji - aplikacja trafi na ekran główny, otworzy się w pełnym oknie i będzie działać bez internetu.</div>
    <div class="btns"><button class="primary wide" id="fr_inst">${ic("phone", 20)}${IS_IOS ? "Pokaż, jak zainstalować" : "Zainstaluj aplikację"}</button></div>
    <div class="btns"><button class="ghost" id="fr_skip">Na razie używaj w przeglądarce</button></div>`, s => {
    $("#fr_inst", s).onclick = () => { closeSheet(); installNow(welcomeSheet); };
    $("#fr_skip", s).onclick = () => { closeSheet(); welcomeSheet(); };
  });
}
function registerSW() {
  if (!("serviceWorker" in navigator)) return;
  let reloading = false, requested = false;
  navigator.serviceWorker.register("sw.js").then(reg => {
    const offer = w => { const u = $("#update"); u.hidden = false; u.onclick = () => { requested = true; w.postMessage("skipWaiting"); }; };
    if (reg.waiting && navigator.serviceWorker.controller) offer(reg.waiting);
    reg.addEventListener("updatefound", () => { const w = reg.installing; w.addEventListener("statechange", () => { if (w.state === "installed" && navigator.serviceWorker.controller) offer(w); }); });
    setInterval(() => reg.update(), 3600 * 1000);
    // v3.0 Beta: 2.3.3 (ten sam adres) przy swojej aktualizacji kasuje cudze pamięci podręczne - poproś service worker
    // bety o sprawdzenie i uzupełnienie plików, gdy jest internet (dane w IndexedDB nie są zagrożone). W pełnej wersji
    // 3.0 to samo zabezpiecza przed pamięcią skasowaną z zewnątrz (np. przez starą kartę 2.3.3 w tle).
    const check = () => { const w = reg.active || navigator.serviceWorker.controller; if (w && navigator.onLine) w.postMessage("sprawdz"); };
    navigator.serviceWorker.ready.then(check);
    window.addEventListener("online", check);
  }).catch(e => console.warn("SW:", e));
  // przeładowanie tylko po dotknięciu paska „Dostępna nowa wersja” (v2.1.1). Wcześniej przy PIERWSZYM uruchomieniu
  // świeżo zainstalowany service worker przejmował stronę i aplikacja sama się przeładowywała - wyglądało to jak
  // ponowne pobieranie silnika zaraz po pierwszym przełączeniu zakładek.
  navigator.serviceWorker.addEventListener("controllerchange", () => { if (requested && !reloading) { reloading = true; location.reload(); } });
}

boot();
