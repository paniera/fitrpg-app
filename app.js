/* FitRPG MOBILE - interfejs w przeglądarce (telefon z Androidem / komputer).
   Logika gry: fitrpg_core.py (ten sam rdzeń co na komputerze) uruchamiany przez Pyodide; most: fitrpg_web.py.
   Rysunki (medale, sylwetka): rysunki.js. Dane: pamięć przeglądarki (localStorage) + automatyczne kopie;
   eksport / import / synchronizacja plikiem. Trwający dungeon jest zapamiętany osobno (można go dokończyć po
   zamknięciu aplikacji). */
"use strict";
const APP_VERSION = "2.0-mobile-20261129-3bff3f7d";            // podmieniane przez zbuduj_mobile.py
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
const PY_FILES = ["fitrpg_core.py", "fitrpg_sync.py", "fitrpg_web.py"];
const KEY = "fitrpg_dane", KEY_PEND = "fitrpg_serie", KEY_SYNC = "fitrpg_sync", KEY_BASE = "fitrpg_sync_baza", KEY_RUN = "fitrpg_dungeon";
const KEY_LINK = "fitrpg_komputer", KEY_LINK_PEND = "fitrpg_komputer_wymiana";   // wymiana z komputerem (kod QR)
const KEY_BACKUP = "fitrpg_kopia_pobrana", KEY_SNOOZE = "fitrpg_kopia_przypomnij";   // przypomnienie o kopii (v2.0)
const BACKUP_DAYS = 7;
const IS_IOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const FORCE_NAV = localStorage.getItem("fitrpg_test_przekierowanie") === "1";    // test: zawsze przez przekierowanie

let W = null;                                        // moduł fitrpg_web (Python)
const S = { tab: "train", sub: null, ex: null, prefill: null, moreF: false,
            q: { text: "", partia: "", sprzet: "", gatunek: "", poziom: "", miejsce: "", obc: "", fav: false, done: false, sort: "" },
            pending: JSON.parse(localStorage.getItem(KEY_PEND) || "{}"), filters: null, date: "", installEvt: null, T: null,
            hview: "cal", calMonth: "", calSel: "", dg: null, dq: { text: "", cat: "", tier: "", sort: "", fav: false },
            bq: { text: "", cat: "", only: false }, bodySel: null, shapes: null, timer: null };
const $ = (s, el = document) => el.querySelector(s);
const main = () => $("#main");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
const norm = s => String(s || "").toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/\p{Mn}/gu, "");
const words = s => norm(s).split(/\s+/).filter(Boolean);
const pad2 = n => String(n).padStart(2, "0");
const fmtTime = sec => { sec = Math.max(0, Math.round(sec)); const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60; return h ? `${h}:${pad2(m)}:${pad2(s)}` : `${m}:${pad2(s)}`; };
const countdown = hours => { let s = Math.max(0, Math.round(hours * 3600)); const d = Math.floor(s / 86400); s %= 86400; return (d ? d + " d " : "") + `${pad2(Math.floor(s / 3600))}:${pad2(Math.floor(s % 3600 / 60))}:${pad2(s % 60)}`; };
const pl = tier => (tier === 4 ? "plat" : "");                  // platyna: opalizujący napis (style.css)
const cmp = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; };

function call(fn, ...args) {
  try { return JSON.parse(W[fn](...args)); }
  catch (e) { console.error(fn, e); toast("Błąd: " + String(e.message || e).split("\n").filter(Boolean).pop()); throw e; }
}
function toast(msg, ms = 2800) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (t.hidden = true), ms);
}
function savePending() { localStorage.setItem(KEY_PEND, JSON.stringify(S.pending)); }
function every(ms, fn) { clearInterval(S.timer); S.timer = setInterval(fn, ms); }

/* ---------------- zapis danych w przeglądarce (+ kopie) ---------------- */
function persist(json) {
  try {
    const prev = localStorage.getItem(KEY);
    if (prev && prev !== json) localStorage.setItem("fitrpg_kopia_poprzednia", prev);
    localStorage.setItem(KEY, json);
    const k = "fitrpg_kopia_" + today();
    if (!localStorage.getItem(k)) {
      localStorage.setItem(k, json);
      Object.keys(localStorage).filter(x => /^fitrpg_kopia_\d{4}-/.test(x)).sort().slice(0, -5).forEach(x => localStorage.removeItem(x));
    }
  } catch (e) {
    toast("Brak miejsca w pamięci przeglądarki - pobierz kopię danych (Więcej → Dane).", 6000);
  }
}

/* ---------------- start ---------------- */
async function boot() {
  registerSW();
  const msg = t => ($("#loader-msg").textContent = t);
  try {
    msg("Pobieranie silnika Python…");
    await new Promise((ok, err) => { const s = document.createElement("script"); s.src = PYODIDE + "pyodide.js"; s.onload = ok; s.onerror = () => err(new Error("Nie można pobrać silnika (brak internetu przy pierwszym uruchomieniu?)")); document.head.appendChild(s); });
    const py = await loadPyodide({ indexURL: PYODIDE });
    msg("Wczytywanie logiki gry…");
    for (const f of PY_FILES) {
      const r = await fetch(f, { cache: "no-cache" });   // zawsze sprawdź nowszą wersję (bez internetu odpowiada service worker)
      if (!r.ok) throw new Error("Brak pliku " + f);
      py.FS.writeFile("/home/pyodide/" + f, await r.text());
    }
    py.runPython("import sys\nif '/home/pyodide' not in sys.path: sys.path.insert(0, '/home/pyodide')");
    W = py.pyimport("fitrpg_web");
    msg("Wczytywanie Twoich danych…");
    const r = JSON.parse(W.boot(localStorage.getItem(KEY) || "", persist));
    S.filters = call("filters");
    S.T = S.filters.tiers;
    S.q.sort = S.filters.sorts[0];
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
    $("#loader").hidden = true;
    ["#top", "#main", "#nav"].forEach(s => ($(s).hidden = false));
    refreshHeader();
    updateNavRun();
    if (!r.configured) { S.tab = "more"; S.sub = "pc"; toast("Witaj! Przenieś dane z komputera (kod QR) albo uzupełnij profil (Więcej → Postać).", 6000); }
    else if (getRun()) { S.tab = "dungeons"; toast("Trwa dungeon - możesz go dokończyć.", 4000); }
    const after = await handleLinkHash();
    render();
    if (after) after();
    setInterval(tick, 30000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
    window.addEventListener("storage", e => { if (e.key === KEY) location.reload(); });   // dane zmienione w innej karcie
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
}

/* ---------------- nawigacja ---------------- */
document.addEventListener("click", e => {
  const nb = e.target.closest("#nav button");
  if (nb) { S.tab = nb.dataset.tab; S.sub = null; if (S.tab !== "train") S.ex = null; if (S.tab !== "dungeons") S.dg = null; render(); window.scrollTo(0, 0); return; }
  if (e.target.closest("#top")) { S.tab = "more"; S.sub = "hero"; render(); window.scrollTo(0, 0); }
});
function render() {
  clearInterval(S.timer);
  main().onclick = null;
  document.querySelectorAll("#nav button").forEach(b => b.classList.toggle("on", b.dataset.tab === S.tab));
  ({ train: renderTrain, quests: renderQuests, dungeons: renderDungeons, history: renderHistory, more: renderMore })[S.tab]();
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
  const now = Date.now(), snooze = Date.parse(localStorage.getItem(KEY_SNOOZE) || "") || 0;
  if (snooze > now) return null;
  const marks = [linkMeta().last, localStorage.getItem(KEY_BACKUP)].map(x => Date.parse(x || "")).filter(x => x > 0);
  const last = marks.length ? Math.max(...marks) : null;
  const days = Math.floor((now - (last ?? Date.parse(h.first))) / 86400000);
  return days >= BACKUP_DAYS ? { days, never: last === null } : null;
}
function backupCard() {
  const b = backupDue();
  if (!b) return "";
  return `<div class="card backup"><b>💾 Zrób kopię danych</b>
    <div class="small" style="margin:4px 0 8px">${b.never ? "Nie było jeszcze kopii ani wymiany z komputerem." : `Ostatnia kopia lub wymiana z komputerem: ${b.days} dni temu.`}
      Twoje treningi są tylko na tym telefonie - kopia chroni je np. przy zgubieniu telefonu.</div>
    <div class="row"><button class="primary" id="bk_pc">📲 Komputer</button><button id="bk_file">Pobierz kopię</button><button class="ghost" id="bk_later" style="flex:none">Później</button></div></div>`;
}
function bindBackupCard() {
  if (!$("#bk_pc")) return;
  const go = sub => { S.tab = "more"; S.sub = sub; render(); window.scrollTo(0, 0); };
  $("#bk_pc").onclick = () => go("pc");
  $("#bk_file").onclick = () => go("data");
  $("#bk_later").onclick = () => { localStorage.setItem(KEY_SNOOZE, new Date(Date.now() + 3 * 86400000).toISOString()); $(".backup").remove(); };
}
function renderList() {
  const F = S.filters, q = S.q;
  const sel = ([k, all]) => `<select data-f="${k}" aria-label="${esc(all.split(":")[0])}">${opts(F[k], q[k], all)}</select>`;
  main().innerHTML = backupCard() + `
  <div class="card">
    <input id="q" type="search" placeholder="Szukaj ćwiczenia (też: dips, bench, plank)…" value="${esc(q.text)}">
    <div class="row" style="margin-top:8px">${sel(EX_FILTERS[0])}${sel(EX_FILTERS[1])}</div>
    <div class="chips">
      <button class="chip ${q.sprzet === "Bez sprzętu" ? "on" : ""}" id="cbs">🏠 Bez sprzętu</button>
      <button class="chip ${q.fav ? "on" : ""}" data-chip="fav">★ Ulubione</button>
      <button class="chip ${q.done ? "on" : ""}" data-chip="done">Wykonywane</button>
      <button class="chip" id="cmore"></button>
    </div>
    <div id="moref" ${S.moreF ? "" : "hidden"}>
      <div class="row">${sel(EX_FILTERS[2])}${sel(EX_FILTERS[3])}</div>
      <div class="row" style="margin-top:8px">${sel(EX_FILTERS[4])}${sel(EX_FILTERS[5])}</div>
      <div class="row" style="margin-top:8px"><select id="sort" aria-label="Sortowanie">${F.sorts.map(s => `<option ${s === q.sort ? "selected" : ""}>${s}</option>`).join("")}</select></div>
    </div>
    <div class="row small" style="margin-top:6px"><span class="muted grow" id="cnt"></span><button class="ghost small" id="fclr" style="flex:none;padding:4px 8px">✕ Wyczyść filtry</button></div>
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
    <div class="item tap" data-ex="${x.id}"><span class="star">${x.fav ? "★" : ""}</span>
      <div class="nm"><b>${S.pending[x.id] && S.pending[x.id].length ? "✎ " : ""}${esc(x.name)}</b>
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
      <button class="ghost" id="fav" style="flex:none;font-size:22px;color:${x.fav ? "var(--green)" : "var(--muted)"}">${x.fav ? "★" : "☆"}</button></div>
    <div class="desc">${esc(x.desc)}</div>
    ${x.quests.map(q => `<div class="quest-banner">◆ Zadanie ${q.kind}: ${esc(q.text)} (postęp ${q.prog} / ${q.target})</div>`).join("")}
    <div class="muted small">${esc(x.tags)}</div>
    ${x.recs.length ? `<div class="small cyan" style="margin-top:6px">★ Rekordy: ${x.recs.map(r => esc(r.label) + ": " + esc(r.value)).join(" · ")}</div>` : `<div class="small muted" style="margin-top:6px">Brak rekordów - pierwszy zapis ustanowi punkt odniesienia.</div>`}
    ${x.medal ? `<div class="row small exmedal">${drawMedal(S.T, x.medal.tier, x.medal.icon, x.medal.earned, 12)}<span class="grow" style="color:${x.medal.color};font-weight:600">${esc(x.medal.text)}</span></div>` : ""}
  </div>
  <div class="card">
    <h3>DODAJ SERIE</h3>
    <div class="muted small">${esc(x.hint)}</div>
    <div class="fields">${x.fields.map(f => `<div><label for="f_${f.key}">${esc(f.label)}</label>
      <input id="f_${f.key}" inputmode="${tfield(f.key) ? "text" : "decimal"}" autocomplete="off" value="${esc(pre[f.key] ?? "")}"></div>`).join("")}</div>
    <div class="row"><button class="primary" id="add">＋ Dodaj serie</button>
      <input type="date" id="exdate" value="${S.date || today()}" max="${today()}" style="flex:none;width:auto"></div>
  </div>
  <div class="list sets" id="sets"></div>
  <div class="card" id="prev" style="margin-top:10px"></div>
  <button class="primary wide" id="save">ZAKOŃCZ ĆWICZENIE – ZGARNIJ XP</button>`;
  $("#back").onclick = () => { S.ex = null; render(); };
  $("#fav").onclick = () => { call("toggle_fav", x.id); renderExercise(); };
  $("#add").onclick = () => addSets(x);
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
  updateSets();
}
function updateSets() {
  const sets = S.pending[S.ex] || [];
  const r = call("preview", S.ex, JSON.stringify(sets), S.date || today());
  $("#sets").innerHTML = r.sets.map((s, i) => `<div class="item"><span class="muted" style="flex:none;width:22px">${i + 1}.</span>
    <div class="nm">${esc(s.text)}</div><b class="gold" style="flex:none">+${s.xp}</b>
    <button class="ghost" data-del="${i}" style="flex:none;padding:4px 10px">✕</button></div>`).join("");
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
  sheet(`<h2>${esc(title)}</h2><pre class="txt small">${esc(text)}</pre><div class="btns"><button id="c">OK</button></div>`, s => ($("#c", s).onclick = closeSheet));
}
function reward({ xp, lines, up, head }) {
  sheet(`<div class="muted" style="text-align:center">${esc(head || "Ćwiczenie zapisane!")}</div>
    <div class="big">+${xp} XP</div>
    ${up ? `<div class="lvlup" style="color:${up.color}">▲ ${esc(up.text)}<div class="small">Ranga: ${esc(up.title)}</div></div>` : ""}
    ${lines.map(([t, c]) => `<div class="xpline" style="color:${c}">${esc(t)}</div>`).join("")}
    <div class="btns"><button class="primary" id="ok">Super!</button></div>`, s => ($("#ok", s).onclick = closeSheet));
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
      <div class="qhead"><b>${q.done ? "✔ " : ""}${esc(q.text)}</b><span class="qxp">${q.claimed ? "ODEBRANO " : ""}+${q.xp} XP<br>${"★".repeat(q.diff)}${"☆".repeat(3 - q.diff)}</span></div>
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
function histItem(x) {
  return `<div class="item tap" data-i="${x.i}"><span class="muted small" style="flex:none;width:38px">${x.time || ""}</span>
    <div class="nm"><b>${x.dungeon ? "⚔ " : ""}${esc(x.name)}</b><span class="muted small">${esc(x.sets)}</span>
    ${x.recs.length ? `<span class="small gold">★ ${esc(x.recs.join(", "))}</span>` : ""}</div>
    <div style="flex:none;text-align:right"><b class="green">+${x.xp + x.bonus}</b>${x.bonus ? `<div class="muted small">bonus ${x.bonus}</div>` : ""}</div></div>`;
}
function askUndo(i, after) {
  if (getRun()) return toast("Trwa dungeon - cofanie wpisów jest dostępne po jego zakończeniu.", 4000);
  const p = call("undo_preview", i);
  if (!p.ok) return infoSheet("Wpis", p.error);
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
  main().innerHTML = seg + `<div class="muted small" style="padding:0 4px 4px">Wpisów: ${h.total}. Dotknij wpisu, aby go cofnąć (znika bez śladu: XP, rekordy, odznaki, zadania).</div>` +
    days.map(d => `<div class="dayhead"><span>${d.date}</span><span class="green">+${d.xp} XP</span></div><div class="list">` + d.items.map(histItem).join("") + `</div>`).join("");
  main().onclick = e => { const it = e.target.closest("[data-i]"); if (it) askUndo(+it.dataset.i, renderHistory); };
}
const CAL_KIND_FG = { train: "var(--green)", light: "#8fd3b0", rest: "#86adff", off: "var(--muted)", future: "var(--muted)" };
function renderCalendar(seg) {
  const c = call("calendar", S.calMonth || "");
  S.calMonth = c.month;
  if (!S.calSel) S.calSel = today();
  const cells = [];
  c.days.forEach((d, k) => {
    const icons = (d.rec ? "★" : "") + (d.dg ? "⚔" : "");
    cells.push(`<button class="cday k-${d.kind}${d.kind === "train" ? " l" + d.lvl : ""}${d.inm ? "" : " out"}${d.today ? " now" : ""}${d.d === S.calSel ? " sel" : ""}" data-day="${d.d}">
      <b>${d.day}</b>${icons ? `<i>${icons}</i>` : ""}${d.xp > 0 ? `<small>+${d.xp}</small>` : d.kind === "rest" ? `<small class="rg">reg.</small>` : ""}</button>`);
    if (k % 7 === 6) { const n = c.weeks[(k - 6) / 7]; cells.push(`<div class="cweek ${n >= 3 ? "gold" : n ? "" : "muted"}"><b>${n}/7</b><small>tren.</small></div>`); }
  });
  main().innerHTML = seg + `<div class="card">
    <div class="calnav"><button data-cm="${c.prev}" aria-label="Poprzedni miesiąc">◀</button><h2>${esc(c.title)}</h2><button data-cm="${c.next}" aria-label="Następny miesiąc">▶</button><button data-cm="" class="ghost">Dziś</button></div>
    <div class="muted small" style="margin:4px 0 8px">${esc(c.summary)}</div>
    <div class="cal">${["Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"].map((w, i) => `<span class="${i > 4 ? "we" : ""}">${w}</span>`).join("")}<span>Tydz.</span>${cells.join("")}</div>
    <div class="legend small"><span><i class="k-train l0"></i><i class="k-train l1"></i><i class="k-train l2"></i><i class="k-train l3"></i> trening (jaśniej = więcej XP)</span>
      <span><i class="k-light"></i> lekka aktywność</span><span><i class="k-rest"></i> regeneracja</span><span><i class="k-off"></i> przerwa</span>
      <span class="gold">★ rekord · ⚔ dungeon · złota ramka = dziś</span></div></div>
    <div id="cday"></div>`;
  showCalDay();
  main().onclick = e => {
    const m = e.target.closest("[data-cm]");
    if (m) { S.calMonth = m.dataset.cm; if (!m.dataset.cm) S.calSel = today(); render(); return; }
    const d = e.target.closest("[data-day]");
    if (d) { S.calSel = d.dataset.day; if (d.classList.contains("out")) S.calMonth = d.dataset.day.slice(0, 8) + "01"; render(); return; }
    const it = e.target.closest("[data-i]");
    if (it) askUndo(+it.dataset.i, render);
  };
}
function showCalDay() {
  const d = call("calendar_day", S.calSel);
  $("#cday").innerHTML = `<div class="card"><h2>${esc(d.title)}</h2>
    <div style="color:${CAL_KIND_FG[d.kind]};font-weight:700">${esc(d.kind_text)}</div>
    <pre class="txt muted small" style="margin-top:4px">${esc(d.text)}</pre></div>` +
    (d.items.length ? `<div class="list">${d.items.map(histItem).join("")}</div><div class="muted small" style="padding:6px 4px">Dotknij wpisu, aby go cofnąć.</div>` : "") +
    (d.recs.length ? `<div class="card gold small" style="margin-top:10px"><b>★ Rekordy tego dnia:</b>${d.recs.map(r => `<div>${esc(r)}</div>`).join("")}</div>` : "");
}

/* ---------------- DUNGEONY ---------------- */
function getRun() { try { return JSON.parse(localStorage.getItem(KEY_RUN) || "null"); } catch (e) { return null; } }
function setRun(o) { if (o) localStorage.setItem(KEY_RUN, JSON.stringify(o)); else localStorage.removeItem(KEY_RUN); updateNavRun(); }
function updateNavRun() { const i = $("#ndg"); if (i) i.textContent = getRun() ? "⏱" : ""; }
function renderDungeons() { const R = getRun(); if (R) return renderRun(R); S.dg ? renderDgPreview() : renderDgList(); }
const DG_KEYS = (ci) => ({ "Kategoria": x => [ci(x), x.base, x.tier], "Trudność ↑": x => [x.tier, ci(x), x.base], "Trudność ↓": x => [-x.tier, ci(x), x.base],
  "Maks. XP ↓": x => [-x.est], "Rekord czasu": x => [x.rect ?? 1e12, x.name], "Nazwa": x => [x.name] });
function renderDgList() {
  const L = call("dungeons"), q = S.dq;
  if (!q.sort) q.sort = L.sorts[0];
  main().innerHTML = `<div class="card">
    <input id="dq" type="search" placeholder="Szukaj dungeonu…" value="${esc(q.text)}">
    <div class="row" style="margin-top:8px"><select id="dcat">${opts(L.cats, q.cat, "Kategoria: wszystkie")}</select><select id="dtier">${opts(L.tiers, q.tier, "Poziom: wszystkie")}</select></div>
    <div class="chips"><button class="chip ${q.fav ? "on" : ""}" id="dfav">★ Ulubione</button>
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
    $("#dlist").innerHTML = items.map(x => `<div class="item tap" data-dg="${x.id}"><span class="star">${x.fav ? "★" : ""}</span>
      <div class="nm"><b class="${pl(x.tier)}" style="color:${x.color}">${esc(x.name)}</b><span class="muted small">${esc(x.cat)} · ${x.n} etapów · ~${x.xp} XP${x.rec ? " · rekord " + x.rec : ""}${x.clears ? " · pokonano " + x.clears + "×" : ""}</span></div>
      ${x.used ? `<span class="green small" style="flex:none">✓ dziś</span>` : `<span class="muted">›</span>`}</div>`).join("") || `<div class="item muted">Brak dungeonów dla tych filtrów.</div>`;
  };
  $("#dq").oninput = e => { q.text = e.target.value; fill(); };
  $("#dcat").onchange = e => { q.cat = e.target.value; fill(); };
  $("#dtier").onchange = e => { q.tier = e.target.value; fill(); };
  $("#dsort").onchange = e => { q.sort = e.target.value; fill(); };
  $("#dfav").onclick = e => { q.fav = !q.fav; e.target.classList.toggle("on"); fill(); };
  $("#dlist").onclick = e => { const it = e.target.closest("[data-dg]"); if (it) { S.dg = it.dataset.dg; render(); window.scrollTo(0, 0); } };
  fill();
}
function renderDgPreview() {
  const p = call("dungeon", S.dg);
  main().innerHTML = `<button class="ghost back" id="dback">‹ Dungeony</button>
  <div class="card"><div class="row"><h2 class="grow"><span class="${pl(p.tier)}" style="color:${p.color}">${esc(p.name)}</span></h2>
    <button class="ghost" id="dstar" style="flex:none;font-size:22px;color:${p.fav ? "var(--green)" : "var(--muted)"}">${p.fav ? "★" : "☆"}</button></div>
    <div class="small">${esc(p.cat)} · poziom <b class="${pl(p.tier)}" style="color:${p.color}">${esc(p.tname)}</b> · sprzęt: ${esc(p.gear)}</div></div>
  <div class="list">${p.stages.map((s, i) => `<div class="item"><span class="muted" style="flex:none;width:22px">${i + 1}.</span><div class="nm">${esc(s.name)}</div><b style="flex:none">${esc(s.text)}</b></div>`).join("")}</div>
  <div class="card" style="margin-top:10px">${p.info.map(l => `<div class="small" style="margin:2px 0">${esc(l)}</div>`).join("")}</div>
  <button class="primary wide" id="dgo" ${p.used ? "disabled" : ""}>${p.used ? "PODEJŚCIE WYKORZYSTANE – RESET O PÓŁNOCY" : "WEJDŹ DO DUNGEONU"}</button>`;
  $("#dback").onclick = () => { S.dg = null; render(); };
  $("#dstar").onclick = () => { call("dungeon_fav", p.id); renderDgPreview(); };
  $("#dgo").onclick = () => {
    if (p.used) return;
    confirmSheet("Wejść do dungeonu?", `${p.name}\n\nPodejście liczy się od startu (1 dziennie). Czas będzie mierzony. Zaczynamy?`, "Wchodzę!", () => {
      const r = call("dungeon_start", p.id);
      if (!r.ok) return toast(r.error, 4000);
      setRun({ run: r.run, xps: [], kg: {}, stages: p.stages, name: p.name, color: p.color, tier: p.tier });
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
      if (i < run.done) return `<div class="item"><span class="green" style="flex:none;width:22px">✔</span><div class="nm"><b>${esc(s.name)}</b><span class="muted small">${esc(s.text)}</span></div><b class="gold" style="flex:none">+${R.xps[i] ?? ""}</b></div>`;
      if (i > run.done) return `<div class="item fut"><span style="flex:none;width:22px">${i + 1}.</span><div class="nm"><b>${esc(s.name)}</b><span class="small">${esc(s.text)}</span></div></div>`;
      return `<div class="item cur"><span class="gold" style="flex:none;width:22px">${i + 1}.</span><div class="nm"><b>${esc(s.name)}</b><span class="gold">${esc(s.text)}</span>
        ${s.needs.length ? `<div class="fields">${s.needs.includes("kg") ? `<div><label for="dkg">Ciężar (kg)</label><input id="dkg" inputmode="decimal" value="${esc((R.kg || {})[i] ?? s.kg)}"></div>` : ""}
          ${s.needs.includes("t") ? `<div><label for="dt">Czas (m:ss)${s.req_t ? " *" : " – opcj."}</label><input id="dt" inputmode="text" placeholder="np. 25:30"></div>` : ""}</div>` : ""}
        <button class="primary" id="dstage" style="margin-top:8px">Zrobione ✓</button></div></div>`;
    }).join("")}</div>
    ${run.done >= n ? `<button class="primary wide" id="dfin" style="margin-top:10px">ZAKOŃCZ – ODBIERZ PREMIĘ</button>` : ""}
    <button class="danger wide" id="dgive" style="margin-top:10px">Poddaj się</button>
    <div class="muted small" style="padding:8px 4px">Możesz przełączać zakładki, a nawet zamknąć aplikację - stoper liczy od startu, a dungeon poczeka na dokończenie.</div>`;
  every(500, () => { const sw = $("#sw"); if (sw) sw.textContent = fmtTime(Date.now() / 1000 - run.start); });
  if ($("#dkg")) $("#dkg").oninput = e => { R.kg = R.kg || {}; R.kg[run.done] = e.target.value; setRun(R); };
  if ($("#dstage")) $("#dstage").onclick = () => {
    const vals = {};
    if ($("#dkg")) vals.kg = $("#dkg").value;
    if ($("#dt")) vals.t = $("#dt").value;
    const r = call("dungeon_stage", JSON.stringify(run), run.done, JSON.stringify(vals));
    if (!r.ok) return toast(r.error, 4000);
    R.run = r.run; R.xps.push(r.xp); setRun(R); refreshHeader();
    if (r.last) finishRun(true); else { toast(`Etap ukończony: +${r.xp} XP`); render(); }
  };
  if ($("#dfin")) $("#dfin").onclick = () => finishRun(true);
  $("#dgive").onclick = () => {
    if (run.done >= n) return finishRun(true);
    const t = run.done === 0 ? "Nie ukończono żadnego etapu - podejście przepadnie bez XP. Poddać się?" : "XP za ukończone etapy zostanie zachowane, ale bez mnożnika za całość. Poddać się?";
    confirmSheet("Poddać się?", t, "Poddaję się", () => finishRun(false));
  };
}
function finishRun(cleared) {
  const R = getRun(); if (!R) return;
  const r = call("dungeon_finish", JSON.stringify(R.run), cleared);
  setRun(null); S.dg = R.run.dg; refreshHeader();
  if (S.tab === "dungeons") render();
  if (r.empty) infoSheet("Dungeon", "Brak ukończonych etapów - brak XP.");
  else reward({ xp: r.xp, lines: r.lines, up: r.level_up, head: r.head });
}

/* ---------------- WIĘCEJ ---------------- */
const MORE = [["POSTAĆ I POSTĘPY", [["hero", "👑", "Postać i profil"], ["body", "💪", "Mapa ciała (regeneracja)"], ["badges", "🛡️", "Odznaki"],
                                    ["stats", "⚡", "Statystyki"], ["records", "🏆", "Rekordy"]]],
              ["DANE I APLIKACJA", [["pc", "📲", "Komputer (kod QR)"], ["data", "💾", "Dane i kopie"], ["about", "ℹ️", "O aplikacji i aktualizacje"]]]];
function renderMore() {
  if (S.sub) return ({ hero: renderHero, pc: renderPC, body: renderBody, records: renderRecords, badges: renderBadges, stats: renderStats, data: renderData, about: renderAbout })[S.sub]();
  main().innerHTML = MORE.map(([title, items]) => `<div class="dayhead"><span>${title}</span></div><div class="list menu">
    ${items.map(([k, ic, t]) => `<div class="item tap" data-sub="${k}"><span class="mic">${ic}</span><div class="nm">${t}</div><span class="muted">›</span></div>`).join("")}</div>`).join("");
  main().onclick = e => { const it = e.target.closest("[data-sub]"); if (it) { S.sub = it.dataset.sub; render(); window.scrollTo(0, 0); } };
}
const backBtn = () => `<button class="ghost back" id="mback">‹ Więcej</button>`;
function bindBack() { $("#mback").onclick = () => { S.sub = null; render(); }; main().onclick = null; }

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
    const v = {}; ["name", "sex", "age", "height", "weight", "bodyfat", "muscle"].forEach(k => (v[k] = $("#p_" + k).value));
    const r = call("save_profile", JSON.stringify(v));
    if (!r.ok) return toast(r.error, 5000);
    toast("Profil zapisany."); refreshHeader(); renderHero();
  };
}

/* ---------------- MAPA CIAŁA ---------------- */
const WD3 = ["nie", "pon", "wto", "śro", "czw", "pią", "sob"];
function renderBody() {
  if (!S.shapes) S.shapes = call("body_shapes");
  const B = S.shapes, st = call("body").groups, t0 = Date.now();
  const grad = B.stops.map(([a, c]) => `rgb(${c.join(",")}) ${a * 100}%`).join(",");
  main().innerHTML = backBtn() + `<div class="card"><h3>MAPA REGENERACJI MIĘŚNI</h3>
    <div class="muted small">Kolor pokazuje zmęczenie partii po ostatnich treningach: niebieski = wypoczęta, czerwony = mocno zmęczona. W miarę regeneracji kolor płynnie wraca do niebieskiego. Czas zależy od liczby ciężkich serii (blisko upadku), zaangażowania mięśnia i jego wielkości - to szacunek orientacyjny.</div>
    <div id="bsvg">${drawBody(B)}</div>
    <div class="fgrad" style="background:linear-gradient(90deg,${grad})"></div>
    <div class="row small"><span style="color:#9fc0ff">wypoczęte</span><span style="text-align:right;color:#ff8a8a">mocno zmęczone</span></div>
    <div class="bhint" id="bhint"></div></div>
    <div class="card"><h3>PARTIE MIĘŚNI</h3><div class="muted small">zmęczenie · czas do pełnej regeneracji (dotknij, aby zobaczyć szczegóły)</div>
    <div id="brows">${B.groups.map((g, i) => `<div class="brow tap" data-gi="${i}"><i class="dot"></i><span class="bn">${esc(g)}</span><div class="pbar fbar"><i></i><span></span></div></div>`).join("")}</div>
    <pre class="txt small" id="bdetail" style="margin-top:10px"></pre><div class="muted small" id="bready" style="margin-top:8px;white-space:pre-line"></div></div>`;
  bindBack();
  const paths = [...main().querySelectorAll(".mus")], rows = [...main().querySelectorAll(".brow")];
  const state = () => B.groups.map(g => { const s = st[g], rem = Math.max(0, s.rem - (Date.now() - t0) / 3.6e6); return { g, s, rem, frac: rem / s.tmax }; });
  const upd = () => {
    const now = state(), ready = [], soon = [];
    now.forEach(({ g, rem, frac }, gi) => {
      const col = fatigueColor(frac, B.stops), hi = S.bodySel === g;
      paths.filter(p => +p.dataset.g === gi).forEach(p => { p.setAttribute("fill", col); p.setAttribute("stroke", hi ? "#ffffff" : mixColor(col, "#000000", .55)); p.setAttribute("stroke-width", hi ? 2 : 1); });
      const r = rows[gi];
      r.querySelector(".dot").style.background = col;
      r.querySelector(".fbar i").style.cssText = `width:${100 * frac}%;background:${col}`;
      r.querySelector(".fbar span").textContent = rem > 0 ? `${Math.round(frac * 100)}% · ${countdown(rem)}` : "wypoczęte ✓";
      r.classList.toggle("on", hi);
      if (rem <= 0) ready.push(g); else if (rem <= 12) soon.push(g);
    });
    const sel = now.find(x => x.g === S.bodySel);
    $("#bhint").textContent = sel ? (sel.rem > 0 ? `${sel.g}: zmęczenie ${Math.round(sel.frac * 100)}% · pełna regeneracja za ${countdown(sel.rem)}` : `${sel.g}: wypoczęte - gotowe do treningu`) : "Dotknij mięśnia, aby zobaczyć szczegóły";
    $("#bdetail").textContent = sel ? bodyDetail(sel) : "";
    $("#bready").textContent = "Gotowe do treningu: " + (ready.join(", ") || "—") + (soon.length ? `\nPrawie gotowe (do 12 h): ${soon.join(", ")}` : "");
  };
  main().onclick = e => {
    const m = e.target.closest("[data-g],[data-gi]"); if (!m) return;
    const g = B.groups[+(m.dataset.g ?? m.dataset.gi)];
    S.bodySel = S.bodySel === g ? null : g; upd();
  };
  upd(); every(1000, upd);
}
function bodyDetail({ g, s, rem, frac }) {
  const L = [`${g}  -  zmęczenie ${Math.round(frac * 100)}%`];
  if (rem > 0) { const ra = new Date(Date.now() + rem * 3.6e6); L.push(`Pełna regeneracja za ${countdown(rem)}  (${WD3[ra.getDay()]}. ${pad2(ra.getDate())}.${pad2(ra.getMonth() + 1)}, ${pad2(ra.getHours())}:${pad2(ra.getMinutes())})`); }
  else L.push("Partia wypoczęta - gotowa do ciężkiego treningu.");
  if (s.last) L.push(`Ostatni trening tej partii: ${s.last}`);
  if (s.recent.length) { L.push("Obciążenie w oknie regeneracji (ciężkie serie):"); s.recent.forEach(([t, n, x]) => L.push(`  • ${t}  ${n}  -  ${x.toFixed(1)}`)); }
  L.push(`Maks. czas regeneracji tej partii: ${s.tmax} h (orientacyjnie).`);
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
    <div class="small" style="margin-top:3px">${b.per.map(([n, c, col]) => `<span style="color:${col}">${n}: ${c}</span>`).join(" · ")}</div>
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
  const m = syncMeta();
  main().innerHTML = backBtn() + `
  <div class="card"><h3>KOPIA ZAPASOWA</h3>
    <div class="muted small">Dane są zapisane w pamięci tej przeglądarki (z automatycznymi kopiami z ostatnich dni). Co jakiś czas pobierz kopię i zachowaj ją np. na Dysku Google.</div>
    <div class="btns"><button id="exp">Pobierz kopię danych</button></div>
    <div class="btns"><button id="imp">Wczytaj dane z pliku (zastąp wszystko)</button></div>
    <div class="muted small">„Wczytaj” zastępuje dane na tym telefonie danymi z pliku kopii (np. <b>fitrpg_dane.json</b> z folderu programu na komputerze). Wygodniej i bez plików: <b>Więcej → Komputer (kod QR)</b>.</div>
  </div>
  <div class="card"><h3>TO URZĄDZENIE</h3>
    <div class="fields"><div><label>Nazwa telefonu (widoczna na komputerze)</label><input id="dname" value="${esc(m.name)}"></div></div>
    <div class="muted small">Przenoszenie danych między telefonem a komputerem: Więcej → Komputer (kod QR).</div>
  </div>`;
  bindBack();
  $("#dname").onchange = e => { const mm = syncMeta(); mm.name = e.target.value.trim() || "Telefon"; setSyncMeta(mm); };
  $("#exp").onclick = async () => {
    const r = await saveFile("fitrpg_dane.json", W.export_data());
    if (r !== "abort") { localStorage.setItem(KEY_BACKUP, new Date().toISOString().slice(0, 19)); toast("Kopia danych gotowa."); }
  };
  $("#imp").onclick = async () => {
    if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
    const files = await pickFiles(false); if (!files.length) return;
    const info = call("inspect_file", files[0].text);
    if (!info.ok) return toast(info.error, 5000);
    confirmSheet("Zastąpić dane na tym urządzeniu?", `Plik: ${files[0].name}\nWpisów: ${info.entries} · XP: ${info.total}\n\nObecne dane na tym urządzeniu zostaną zastąpione (kopia poprzednich zostaje w pamięci przeglądarki).`, "Zastąp dane", () => {
      call("import_replace", files[0].text);
      const mm = syncMeta();
      if (info.kind === "snapshot") { mm.head = info.head; mm.rev = info.rev; localStorage.setItem(KEY_BASE, JSON.stringify(JSON.parse(files[0].text).data)); }
      else { mm.head = null; mm.rev = 0; localStorage.removeItem(KEY_BASE); }
      setSyncMeta(mm); S.pending = {}; savePending(); refreshHeader(); toast("Dane wczytane."); renderData();
    });
  };
}

/* ---------------- KOMPUTER (KOD QR) ----------------
   Komputer (zakładka Telefon) pokazuje kod QR: adres w sieci domowej i 6-cyfrowy kod. Telefon wysyła dane,
   komputer odpowiada wynikiem (połączone / swoje / telefonu) - po wymianie oba urządzenia mają te same dane.
   Najpierw bezpośrednio (fetch); gdy przeglądarka nie pozwala aplikacji z https łączyć się z http w sieci domowej -
   przez stronę komputera: dane w części adresu po "#" (nie są wysyłane w sieci jako adres), powrót z wynikiem. */
function linkMeta() { try { return JSON.parse(localStorage.getItem(KEY_LINK) || "{}") || {}; } catch (e) { return {}; } }
function setLinkMeta(m) { localStorage.setItem(KEY_LINK, JSON.stringify(m)); }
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
  S.tab = "more"; S.sub = "pc";
  if (h.get("polacz")) { S.link = parseLink("polacz=" + h.get("polacz")); return null; }
  const p = JSON.parse(localStorage.getItem(KEY_LINK_PEND) || "null");
  localStorage.removeItem(KEY_LINK_PEND);
  if (p) S.link = { addr: p.addr, code: p.code };
  try { const text = await unB64gz(h.get("fitrpg_wynik")); return () => applyLink(call("link_result", text)); }
  catch (e) { return () => infoSheet("Komputer", "Nie udało się odczytać odpowiedzi komputera. Spróbuj ponownie."); }
}
function renderPC() {
  const lm = linkMeta(), L = S.link;
  const canScan = "BarcodeDetector" in window && !!navigator.mediaDevices && window.isSecureContext;
  main().innerHTML = backBtn() + `<div class="card"><h3>POŁĄCZENIE Z KOMPUTEREM</h3>
    <div class="muted small">Na komputerze otwórz FitRPG → zakładka <b>Telefon</b> → <b>Pokaż kod QR</b>. Telefon i komputer muszą być w tej samej sieci Wi-Fi - dane nie wychodzą poza Twoją sieć domową.</div>
    ${canScan ? `<div class="btns"><button class="primary" id="lscan">📷 Skanuj kod QR</button></div>`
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
    if (mode === "sync") return linkExchange("sync");
    confirmSheet(mode === "push" ? "Telefon → komputer" : "Komputer → telefon",
      mode === "push" ? "Dane na komputerze zostaną zastąpione danymi z tego telefonu.\n(Komputer zachowa kopię poprzednich danych w pliku fitrpg_dane.przed_telefonem.bak.)"
        : "Dane na tym telefonie zostaną zastąpione danymi z komputera.\n(Poprzednie dane zostają w kopii w pamięci aplikacji.)",
      "Zastąp dane", () => linkExchange(mode));
  };
}
async function scanQR() {
  let stream, iv;
  try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }); }
  catch (e) { return toast("Brak dostępu do aparatu - wpisz adres i kod ręcznie.", 4000); }
  const det = new BarcodeDetector({ formats: ["qr_code"] });
  sheet(`<h2>Skanuj kod z komputera</h2><video id="cam" playsinline muted style="width:100%;border-radius:12px;background:#000"></video>
    <div class="muted small" style="margin-top:6px">Skieruj aparat na kod QR w zakładce Telefon programu na komputerze.</div>
    <div class="btns"><button id="cx">Anuluj</button></div>`);
  S.onClose = () => { clearInterval(iv); stream.getTracks().forEach(t => t.stop()); };
  const v = $("#cam"); v.srcObject = stream; await v.play().catch(() => {});
  $("#cx").onclick = closeSheet;
  iv = setInterval(async () => {
    try {
      const codes = await det.detect(v);
      const L = codes.map(c => parseLink(c.rawValue)).find(Boolean);
      if (L) { closeSheet(); S.link = L; if (navigator.vibrate) navigator.vibrate(60); renderPC(); }
    } catch (e) { /* kolejna klatka */ }
  }, 300);
}
async function linkExchange(mode, first = false) {
  const L = S.link; if (!L) return;
  if (getRun()) return toast("Najpierw zakończ trwający dungeon.", 4000);
  const lm = linkMeta(), sm = syncMeta(), ret = location.origin + location.pathname;
  const body = W.link_body(JSON.stringify({ k: L.code, mode, base: lm.base || "", device: sm.device, name: sm.name,
                                            app_url: ret, first_merge: first }));   // tekst JSON z Pythona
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
  localStorage.setItem(KEY_LINK_PEND, JSON.stringify({ mode, addr: L.addr, code: L.code, at: Date.now() }));
  const d = await gzB64(body);
  sheet(`<h2>Przechodzę na stronę komputera…</h2><p class="muted small">Po wymianie aplikacja wróci tu sama. Jeśli strona się nie otworzy, sprawdź, czy telefon jest w tej samej sieci Wi-Fi i czy kod QR jest nadal widoczny na komputerze.</p>`);
  setTimeout(() => { location.href = `http://${L.addr}/#k=${L.code}&ret=${encodeURIComponent(ret)}&d=${d}`; }, 500);
}
function applyLink(r) {
  closeSheet();
  if (r.need_choice) {
    const me = call("header");
    return sheet(`<h2>Pierwsze połączenie</h2><pre class="txt small">${esc(r.error)}</pre>
      <div class="small" style="margin:8px 0">Komputer „${esc(r.pc)}”: wpisów ${r.pc_entries}, XP ${r.pc_total}<br>Ten telefon: XP ${me.total}</div>
      <div class="btns"><button class="primary" id="c1">Połącz dane z obu</button></div>
      <div class="btns"><button id="c2">Telefon → komputer</button><button id="c3">Komputer → telefon</button></div>
      <div class="btns"><button id="c0">Anuluj</button></div>`, s => {
        $("#c0", s).onclick = closeSheet;
        $("#c1", s).onclick = () => linkExchange("sync", true);
        $("#c2", s).onclick = () => linkExchange("push");
        $("#c3", s).onclick = () => linkExchange("pull");
      });
  }
  if (!r.ok) return infoSheet("Połączenie z komputerem", r.error || "Nie udało się połączyć z komputerem.");
  const lm = linkMeta();                              // dane już na telefonie (link_result) - zapamiętaj wspólną bazę
  Object.assign(lm, { base: r.digest, last: new Date().toISOString().slice(0, 19), pc: r.pc, addr: S.link ? S.link.addr : lm.addr });
  setLinkMeta(lm);
  refreshHeader(); render();
  infoSheet("Gotowe ✔", `${r.summary}\n\nNa telefonie i komputerze są teraz te same dane: wpisów ${r.entries}, XP ${r.total}.`);
}
function renderAbout() {
  main().innerHTML = backBtn() + `<div class="card"><h3>FITRPG v${esc(call("header").version).toUpperCase()}</h3>
    <div>Wersja aplikacji: <b>${APP_VERSION}</b></div>
    <div class="muted small" style="margin-top:6px">Ta sama logika co w programie na komputer (rdzeń w Pythonie uruchamiany w przeglądarce). Aplikacja działa bez internetu po pierwszym uruchomieniu i aktualizuje się sama, gdy pojawi się nowa wersja.</div>
    <div class="btns"><button id="upd">Sprawdź aktualizację</button></div>
    ${S.installEvt ? `<div class="btns"><button class="primary" id="inst">Zainstaluj aplikację</button></div>` : ""}
    <div class="small" style="margin-top:10px"><b>Instalacja na telefonie</b></div>
    <div class="muted small" style="${IS_IOS ? "color:var(--text)" : ""}">📱 <b>iPhone:</b> otwórz adres aplikacji w Safari → przycisk <b>Udostępnij</b> (kwadrat ze strzałką) → <b>„Do ekranu początkowego”</b> → Dodaj. Na iPhonie dane przenoś z komputerem, wpisując ręcznie adres i kod spod kodu QR (nie skanuj go aparatem - otworzyłby Safari zamiast aplikacji).</div>
    <div class="muted small" style="margin-top:4px;${IS_IOS ? "" : "color:var(--text)"}">🤖 <b>Android:</b> Chrome → menu <b>⋮</b> → <b>„Zainstaluj aplikację”</b> (albo „Dodaj do ekranu głównego”).</div>
    <div class="muted small" id="stor" style="margin-top:8px"></div></div>`;
  bindBack();
  $("#upd").onclick = async () => { const r = await navigator.serviceWorker?.getRegistration(); if (r) { await r.update(); toast(r.installing || r.waiting ? "Pobieranie nowej wersji…" : "Masz najnowszą wersję."); } else toast("Aktualizacje działają po zainstalowaniu ze strony (https)."); };
  if ($("#inst")) $("#inst").onclick = async () => { S.installEvt.prompt(); S.installEvt = null; };
  if (navigator.storage && navigator.storage.estimate) navigator.storage.estimate().then(e => ($("#stor").textContent = `Pamięć: ${(e.usage / 1048576).toFixed(1)} MB z ${(e.quota / 1048576).toFixed(0)} MB · dane: ${((localStorage.getItem(KEY) || "").length / 1024).toFixed(0)} KB`));
}

/* ---------------- instalacja i aktualizacje (PWA) ---------------- */
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); S.installEvt = e; });
function registerSW() {
  if (!("serviceWorker" in navigator)) return;
  let reloading = false;
  navigator.serviceWorker.register("sw.js").then(reg => {
    const offer = w => { const u = $("#update"); u.hidden = false; u.onclick = () => w.postMessage("skipWaiting"); };
    if (reg.waiting && navigator.serviceWorker.controller) offer(reg.waiting);
    reg.addEventListener("updatefound", () => { const w = reg.installing; w.addEventListener("statechange", () => { if (w.state === "installed" && navigator.serviceWorker.controller) offer(w); }); });
    setInterval(() => reg.update(), 3600 * 1000);
  }).catch(e => console.warn("SW:", e));
  navigator.serviceWorker.addEventListener("controllerchange", () => { if (!reloading) { reloading = true; location.reload(); } });
}

boot();
