/* FitRPG 3.0 BETA - zakładka RPG (postać, ekwipunek, wygląd, kolekcja, handlarz; Dungeony jako podstrona).
   Wszystkie wzory, ceny, szanse i statystyki liczy rdzeń w Pythonie (fitrpg_rpg_*.py przez fitrpg_web.py) - tutaj
   tylko wyświetlanie. Grafika low-poly: geometria z fitrpg_rpg_grafika.py, rysowana przez lowPoly() (rysunki.js).
   Warstwa RPG nie wpływa na XP, poziomy, rekordy ani trening. Specyfikacja v3.0, rozdz. 2, 10, 16, 17, 20. */
"use strict";
const RPG = { icons: {}, inv: { cat: "", text: "", slot: "" }, col: { cat: "", text: "", only: false }, mtab: "buy",
              infoShown: false };
const RSLOTS_L = ["helm", "chest", "gloves", "legs", "boots"], RSLOTS_R = ["mainHand", "offHand", "neck", "ring1", "ring2"];
const SLOT_PH = { helm: "armor_M09_helm", chest: "armor_M09_chest", gloves: "armor_M09_gloves", legs: "armor_M09_legs",
                  boots: "armor_M09_boots", mainHand: "weapon_W01", offHand: "offhand_OH02", neck: "jewel_J05",
                  ring1: "jewel_J16", ring2: "jewel_J16" };
const INV_CATS = [["", "Wszystko"], ["weapon", "Broń"], ["armor", "Zbroje"], ["offhand", "Lewa ręka"], ["jewelry", "Biżuteria"],
                  ["material", "Surowce"], ["treasure", "Skarby"], ["special", "Specjalne"]];
/* odmiana: 1 moneta, 2-4 monety (oprócz 12-14), 5+ monet */
const plW = (n, a, b, c) => { n = Math.abs(n | 0); return n === 1 ? a : (n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14)) ? b : c; };
const monetW = n => plW(n, "moneta", "monety", "monet");
const monet = n => `${n} ${monetW(n)}`;

/* ---------------- ikony przedmiotów (low-poly, ramka jakości) ---------------- */
/* v3.0 Beta 1.7: ikony ładowane leniwie - bez generowania całego katalogu przy wejściu do RPG. rpgIcons(ids) pobiera
   brakujące ikony jednym wywołaniem (bez powtórzeń); ikona, której nie ma jeszcze w pamięci, rysuje się pusta z
   data-icd i jest dociągana zbiorczo zaraz po wstawieniu kodu strony (mikrozadanie + następna klatka) - odświeżany
   jest wtedy tylko jej własny rysunek. Geometria jest tylko w pamięci JavaScriptu (RPG.icons), nie w danych profilu. */
function rpgIcons(ids) {
  const miss = [...new Set(ids)].filter(i => i && !RPG.icons[i]);
  if (!miss.length) return;
  let got = {};
  try { got = call("rpg_icons", JSON.stringify(miss)); } catch (e) { /* błąd - ikony zostaną puste */ }
  miss.forEach(i => { RPG.icons[i] = got[i] || []; });  // nieznana / błędna ikona: pusta, bez ponawiania
}
const ICQ = { ids: new Set(), on: false };
function icFlush() {
  ICQ.on = false;
  const els = document.querySelectorAll("svg[data-icd]");
  rpgIcons([...ICQ.ids, ...[...els].map(s => s.dataset.icd)]);
  ICQ.ids.clear();
  els.forEach(s => { const g = RPG.icons[s.dataset.icd]; if (g) { s.innerHTML = lowPoly(g); s.removeAttribute("data-icd"); } });
}
function icQueue(def) {
  ICQ.ids.add(def);
  if (ICQ.on) return;
  ICQ.on = true;
  queueMicrotask(icFlush);
  requestAnimationFrame(() => { if (document.querySelector("svg[data-icd]")) icFlush(); });
}
function itemIcon(def, q, o = {}) {
  const qc = (S.rq || {})[q] || "#9aa1ad";
  /* v3.0 Beta 1.3: zaklęte przedmioty świecą mocniej - tym silniej, im więcej zaklęć (e1-e3) */
  const en = o.ench === true ? 1 : Math.min(3, o.ench | 0);
  const g = RPG.icons[def];
  if (!g && def) icQueue(def);
  return `<span class="qi q${q}${o.gray ? " gray" : ""}${en && !o.gray ? ` ench e${en}` : ""}${o.cls ? " " + o.cls : ""}" style="--qc:${qc}">
    <svg viewBox="0 0 64 64" aria-hidden="true"${g ? "" : ` data-icd="${esc(def)}"`}>${g ? lowPoly(g) : ""}</svg>
    ${o.nosym ? "" : `<b class="qs">${["", "I", "II", "III", "IV", "V", "VI"][q] || ""}</b>`}
    ${o.lvl ? `<i class="ql">+${o.lvl}</i>` : ""}${o.n > 1 ? `<i class="qn">×${o.n}</i>` : ""}${o.lock ? `<i class="qlock">${ic("lock", 13)}</i>` : ""}</span>`;
}
/* ---------------- v3.0 Beta 1.7: WSPÓLNA WIRTUALIZACJA LIST (wzorzec z Kolekcji) ----------------
   W DOM są tylko wiersze widoczne na ekranie + 2 wiersze zapasu, rysowanie najwyżej raz na klatkę. Jeden odbiornik
   przewijania i zmiany rozmiaru dla wszystkich list (lista znika z rejestru, gdy jej pojemnik zniknie z dokumentu).
   Źródło danych: vArr(tablica) albo vPy(rodzaj, filtr) - porcje po 120 pozycji z Pythona (rpg_list), więc przy 3000
   przedmiotów do JavaScriptu trafia tylko widoczny fragment, a filtr i wyszukiwanie liczy Python. */
const VL = { lists: new Set(), raf: 0 };
function vlTick() {
  VL.raf = 0;
  for (const l of [...VL.lists]) { if (!document.body.contains(l.box)) VL.lists.delete(l); else l.draw(); }
}
function vlSchedule() {                                 // najwyżej raz na klatkę; zapasowo po 120 ms (gdy klatki stoją)
  if (VL.raf) return;
  VL.raf = 1;
  const go = () => { if (VL.raf) vlTick(); };
  requestAnimationFrame(go); setTimeout(go, 120);
}
window.addEventListener("scroll", vlSchedule, { passive: true });
window.addEventListener("resize", () => { VL.lists.forEach(l => (l.last = "")); vlSchedule(); }, { passive: true });
function vArr(arr) {
  return { total: arr.length, get: (a, b) => arr.slice(a, b), find: k => arr.find(x => (x.key || x.id) === k) };
}
function vPy(kind, q, PAGE = 120) {                    // Beta 1.11: rozmiar porcji (domyślnie 120)
  const qs = JSON.stringify(q || {}), pages = {}, byKey = new Map();
  const load = p => pages[p] || (pages[p] = call("rpg_list", kind, qs, p * PAGE, PAGE), pages[p].rows.forEach(r => byKey.set(r.key, r)), pages[p]);
  const total = load(0).total;
  return {
    total,
    get(a, b) {
      const p0 = Math.floor(a / PAGE), out = [];
      for (let p = p0; p * PAGE < b; p++) out.push(...load(p).rows);
      return out.slice(a - p0 * PAGE, b - p0 * PAGE);
    },
    find: k => byKey.get(k),
  };
}
/* o: rowH (wysokość wiersza), cols (stała liczba kolumn) albo colW (min. szerokość kolumny), cell(x, i, styl),
   icons(x) -> id ikony (ładowane razem dla widocznego fragmentu), empty (HTML pustej listy) */
function vlist(box, o) {
  box.innerHTML = `<div class="vin"></div>`;
  const L = { box, inner: box.firstChild, last: "", gen: 0, src: vArr([]) };
  L.draw = () => {
    const n = L.src.total, cols = o.cols || Math.max(o.minCols || 3, Math.floor(box.clientWidth / o.colW)), rows = Math.ceil(n / cols);
    L.inner.style.height = n ? rows * o.rowH + "px" : "";   // Beta 1.10: pusta lista - wysokość wg komunikatu (był ucięty)
    const top = -box.getBoundingClientRect().top;
    const r0 = Math.max(0, Math.floor(top / o.rowH) - 2), r1 = Math.min(rows, Math.ceil((top + innerHeight) / o.rowH) + 2);
    const key = [cols, r0, r1, n, L.gen].join("/");
    if (key === L.last) return;
    L.last = key;
    if (!n) { L.inner.innerHTML = o.empty || ""; return; }
    const i0 = r0 * cols, vis = L.src.get(i0, Math.min(n, r1 * cols));
    if (o.icons) rpgIcons(vis.map(o.icons));
    L.inner.innerHTML = vis.map((x, k) => {
      const i = i0 + k;
      return o.cell(x, i, `top:${Math.floor(i / cols) * o.rowH}px;left:${(i % cols) * (100 / cols)}%;width:${100 / cols}%;height:${o.rowH}px`);
    }).join("");
    animWatch(L.inner);
  };
  /* nowe dane: reset=true (filtr, wyszukiwanie, sortowanie) - widok wraca na początek listy; false - zostaje (np. po
     założeniu przedmiotu albo sprzedaży) */
  L.set = (src, reset) => {
    L.src = src; L.gen++; L.last = "";
    const t = box.getBoundingClientRect().top;
    if (reset && t < 0) window.scrollTo(0, window.scrollY + t - 70);
    L.draw();
  };
  VL.lists.add(L);
  return L;
}

/* ---------------- v3.0 Beta 1.7: TRYBY ANIMACJI I PAUZA POZA EKRANEM ----------------
   Animacje cykliczne (poświata przedmiotów Q5/Q6 i zaklętych, pety) są wstrzymywane, gdy element jest poza ekranem
   (IntersectionObserver - obserwowane są tylko elementy bieżącej strony) albo aplikacja jest w tle. */
const AIO = "IntersectionObserver" in window ? new IntersectionObserver(es => es.forEach(e => e.target.classList.toggle("offs", !e.isIntersecting))) : null;
const AW = new Set();                                   // obserwowane elementy (usuniętych z DOM przestajemy obserwować)
function animWatch(root) {
  if (!AIO || document.documentElement.classList.contains("norpganim")) return;
  AW.forEach(el => { if (!el.isConnected) { AIO.unobserve(el); AW.delete(el); } });
  (root || main()).querySelectorAll(".qi.q5:not(.gray), .qi.q6:not(.gray), .qi.ench, svg.pet, .rbg, .rfr").forEach(el => {
    if (!AW.has(el)) { AIO.observe(el); AW.add(el); }
  });
}
document.addEventListener("visibilitychange", () => document.documentElement.classList.toggle("apause", document.hidden));
/* v3.0 Beta 1.0.1: postać i założone wyposażenie bez animacji (statyczny rysunek) */
function charSvg(layers) {
  return `<svg class="char" viewBox="0 0 160 220" aria-label="Postać">${lowPoly(layers.map(l => [l.p, l.c]))}</svg>`;
}
/* v3.0 Beta 1.4: pet (pole 64 x 64) - części ruchome (ogon, skrzydło, oczy, ucho, dym) w osobnych grupach z punktem
   obrotu; subtelną animację dodaje CSS (.pet .pg-*), wyłączaną z animacjami RPG i systemowym „Ogranicz ruch”. */
function petSvg(art, cls = "", label = "Pet") {
  const piv = art.pivots || {};
  let o = "", cur = null, buf = [];
  const flush = () => {
    if (!buf.length) return;
    const pv = piv[cur];
    o += cur === "body" ? lowPoly(buf) : `<g class="pg pg-${cur}"${pv ? ` style="transform-origin:${pv[0]}px ${pv[1]}px"` : ""}>${lowPoly(buf)}</g>`;
    buf = [];
  };
  for (const x of art.parts) { if (x.g !== cur) { flush(); cur = x.g; } buf.push([x.p, x.c]); }
  flush();
  return `<svg class="pet ${cls}" viewBox="0 0 64 64" role="img" aria-label="${esc(label)}">${o}</svg>`;
}

/* ---------------- RPG: wejście, podstrony ---------------- */
/* v3.0 Beta 1.5: 5 zakładek głównych (było 7 i robiło się ciasno) - Bohater (postać, pety, drzewko) i Miasto (kowal,
   zaklinacz, handlarz) mają drugi, mały pasek z podstronami. Każda grupa pamięta ostatnio otwartą podstronę. */
const RGROUPS = [["hero", "rpg", "Bohater", [["char", "Postać"], ["builds", "Buildy"], ["pets", "Pety"], ["tree", "Drzewko"]]],
                 ["dungeons", "swords", "Dungeony", [["dungeons", "Dungeony"]]],
                 ["city", "shop", "Miasto", [["smith", "Kowal"], ["ench", "Zaklinacz"], ["merchant", "Handlarz"]]],
                 ["duel", "duel", "Pojedynki", [["duel", "Pojedynki"]]],
                 ["collection", "book", "Kolekcja", [["collection", "Kolekcja"]]]];
const rGroup = sub => RGROUPS.find(g => g[3].some(s => s[0] === sub)) || RGROUPS[0];
function rpgNav() {
  const cur = S.rsub || "char", g = rGroup(cur);
  RPG.last = RPG.last || {};
  RPG.last[g[0]] = cur;
  const top = RGROUPS.map(x => `<button data-rs="${x === g ? cur : (RPG.last[x[0]] || x[3][0][0])}" class="${x === g ? "on" : ""}">${ic(x[1], 18)}${x[2]}</button>`).join("");
  const sub = g[3].length > 1 ? `<div class="rsub">${g[3].map(([k, l]) => `<button data-rs="${k}" class="${k === cur ? "on" : ""}">${l}</button>`).join("")}</div>` : "";
  return `<div class="rnav" id="rnav">${top}${sub}</div>`;
}
/* v3.0 Beta 1.0.1: zakładki RPG obsługuje jeden stały odbiornik kliknięć na całym dokumencie - nie zależy
   od tego, czy podstrona narysowała się bez błędu, i nie da się go „zgubić” przy przerysowaniu ekranu.
   Wcześniej odbiornik był przypinany do paska po każdym narysowaniu podstrony: gdy podstrona przerwała rysowanie
   błędem, pasek zostawał bez obsługi i zakładki przestawały reagować. */
function rpgNavGo(b) {
  if (getRun() && b.dataset.rs !== "dungeons") return toast("Trwa dungeon - dokończ go albo się poddaj.", 3000);
  if (b.dataset.rs === S.rsub && !S.dg && !S.cdg) return;
  S.rsub = b.dataset.rs; if (S.rsub !== "dungeons") { S.dg = null; S.cdg = null; }   // szkic kreatora (cdgEdit) zostaje
  render(); window.scrollTo(0, 0);
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("#rnav [data-rs]");
  if (b && S.tab === "rpg") rpgNavGo(b);
});
function bindRpgNav() { /* zgodność: obsługa jest stała (rpgNavGo) */ }
function renderRPG() {
  try {
    if (!S.rq) S.rq = Object.fromEntries(call("rpg_meta").qualities.map(x => [x.q, x.qcolor]));
    // v3.0 Beta 1.7: bez generowania wszystkich ikon katalogu na wejściu (ok. 0,4 MB) - ikony dociągane leniwie
    const sub = getRun() ? "dungeons" : (S.rsub || "char");
    S.rsub = sub;
    if (sub === "dungeons") {
      const run = syncRun();                            // Beta 1.13: wyprawa w toku zawsze z profilu
      // Beta 1.13: własne dungeony (nowa ocena względem profilu) - Moje / Zaimportowane, podgląd i kreator
      if (!run && !S.dg && (S.cdgEdit || S.cdg || (S.dgsrc && S.dgsrc !== "builtin"))) {
        if (S.cdgEdit) cdgEditor(); else if (S.cdg) cdgPreview(); else renderCdgList();   // każdy ekran z paskiem RPG
        return;
      }
      renderDungeons(); main().insertAdjacentHTML("afterbegin", rpgNav());
      if (!run && !S.dg) {                              // v3.0 Beta 1.6: poszukiwane i cel ulepszania nad listą dungeonów
        $("#rnav").insertAdjacentHTML("afterend", dgSrcSeg() + huntCard());
        bindHunt($("#hunt"));
        $("#dgsrc").onclick = e => { const b = e.target.closest("[data-ds]"); if (b) { S.dgsrc = b.dataset.ds; render(); } };
      }
      return;
    }
    ({ char: renderRpgChar, builds: renderBuilds, smith: renderSmith, ench: renderEnch, merchant: renderMerchant, pets: renderPets, tree: renderTree,
       duel: renderDuel, collection: renderCollection })[sub]();
    animWatch(main());
    rpgFirstEntry(sub);
    if (sub === "char" || sub === "collection") setTimeout(colNewCheck, 60);   // Beta 1.9: nowe nagrody Kolekcji
  } catch (e) {                                       // podstrona się nie narysowała - zakładki nadal działają
    console.error("RPG", e);
    main().innerHTML = rpgNav() + `<div class="card small lockwhy">${ic("info", 14)}Nie udało się wyświetlić tej zakładki. Wybierz inną zakładkę albo uruchom aplikację ponownie.<div class="muted small" style="margin-top:4px">${esc(String(e && e.message || e).split("\n").filter(Boolean).pop() || "")}</div></div>`;
  }
}
/* Rozdz. 1.5: przy pierwszym wejściu - informacja o warstwie RPG i cofaniu wpisów (można wyłączyć na stałe),
   krótkie wprowadzenie do pominięcia. Wersja Beta: okienko „Funkcja eksperymentalna” przy każdej nowej podstronie. */
function rpgFirstEntry(sub) {
  if (S.bgRender) return;                              // Beta 1.10: odświeżenie pod oknem wyniku (rpgSync)
  const labels = { builds: "Buildy", char: "RPG - postać i ekwipunek", smith: "Kowal", ench: "Zaklinacz", merchant: "Handlarz", pets: "Pety",
                   tree: "Drzewko umiejętności", duel: "Pojedynki", collection: "Kolekcja" };
  betaInfo("rpg_" + sub, labels[sub] || "RPG", () => {
    // Beta 1.3: okienko Handlarza zastępuje okienko skrzyń - po „Rozumiem” pokaż też to drugie
    if (sub === "merchant" && RPG.mtab === "chest") return betaInfo("rpg_chests", "Kryształy i skrzynie");
    if (sub !== "char" || RPG.infoShown) return;
    const st = RPG.st || call("rpg_state");
    if ((st.flags || {}).infoNever) return;
    RPG.infoShown = true;
    sheet(`<h2>${ic("rpg", 22)}RPG w FitRPG</h2>
      <div class="small">RPG w FitRPG to dodatkowa warstwa gry. Dotychczasowe treningi, XP, poziomy i osiągnięcia pozostają bez zmian. Nowe monety, surowce i przedmioty zdobywasz od teraz.</div>
      <div class="small" style="margin-top:8px">Nagrody RPG otrzymane za trening lub dungeon można cofnąć tylko wtedy, gdy wszystkie nagrodzone przedmioty i surowce nadal posiadasz i nie zostały sprzedane, zużyte, przekształcone ani użyte do ulepszenia. Założenie przedmiotu nie blokuje cofania. Sprzedaż, ulepszenie, zaklęcie lub zużycie nagrody blokuje cofnięcie wpisu, z którego pochodziła.</div>
      <div class="small" style="margin-top:8px"><a href="#" id="rihow">Jak działa cofanie wpisów?</a></div>
      <div class="btns"><button id="rinev">Nie pokazuj ponownie</button><button class="primary" id="riok">Rozumiem</button></div>`, s => {
      const next = () => { closeSheet(); if (!(st.flags || {}).tutorial) rpgTutorial(); };
      $("#riok", s).onclick = next;
      $("#rinev", s).onclick = () => { call("rpg_flag", "infoNever", true); next(); };
      $("#rihow", s).onclick = ev => { ev.preventDefault(); infoSheet("Cofanie wpisów", "Każdy wpis w Historii nadal można cofnąć jak w wersji 2.3.3. Jeżeli wpis dał nagrody RPG, cofnięcie usuwa też te nagrody - dlatego jest możliwe tylko, gdy wszystkie są nienaruszone:\n\n• monety z tej nagrody nie zostały wydane (wydawanie zużywa najpierw najstarsze monety),\n• przedmioty i surowce nie zostały sprzedane ani zużyte.\n\nZałożony przedmiot zostanie przy cofnięciu zdjęty i usunięty. Gdy cofnięcie jest zablokowane, szczegóły wpisu pokazują konkretny powód."); };
    });
  });
}
function rpgTutorial() {
  const steps = [["rpg", "Postać i ekwipunek", "Postać ma 10 miejsc na wyposażenie: zbroję (5 części), broń w prawej i lewej ręce, naszyjnik i dwa pierścienie. Dotknij pustego miejsca, żeby zobaczyć pasujące przedmioty, albo przedmiotu - żeby go założyć, zdjąć lub porównać."],
                 ["coin", "Monety i łup", "Każdy trening daje monety (1 za ok. 12 XP z serii) i surowce (średnio 1 za 250 XP, maks. 3 z jednego wpisu). Zadania dają monety i surowce, a ukończony dungeon - monety, surowce i szansę na wyposażenie, skarb, Uranit, Magiczną Esencję lub jajko. Pierwszy dungeon od teraz daje jajko na pewno. Regularny trening (premia ×1.20) daje też 5 kryształów dziennie - na skrzynie."],
                 ["paw", "Pety", "Jajko wykluwa się, gdy wykonasz zapisany na nim cel (powtórzenia, minuty cardio, treningi albo dungeony) - liczą się treningi po zdobyciu jajka. Aktywny pet daje premie bojowe i rośnie razem z Twoimi treningami (maks. 50 XP peta dziennie, poziom do 30)."],
                 ["shop", "Handlarz i kolekcja", "Handlarz codziennie o północy ma 8 nowych towarów i skupuje wszystko z ekwipunku, a w zakładce Skrzynie sprzedaje skrzynie za kryształy. Kolekcja pokazuje każdy przedmiot gry w 6 jakościach i 11 poziomach - zdobyte w kolorze, pozostałe w szarości."]];
  let k = 0;
  const show = () => {
    const [icn, t, txt] = steps[k];
    sheet(`<h2>${ic(icn, 22)}${t}</h2><div class="small">${txt}</div><div class="muted small" style="margin-top:6px">${k + 1} / ${steps.length}</div>
      <div class="btns"><button id="tskip">Pomiń</button><button class="primary" id="tnext">${k < steps.length - 1 ? "Dalej" : "Zaczynam"}</button></div>`, s => {
      $("#tskip", s).onclick = () => { call("rpg_flag", "tutorial", true); closeSheet(); };
      $("#tnext", s).onclick = () => { if (++k < steps.length) show(); else { call("rpg_flag", "tutorial", true); closeSheet(); } };
    });
  };
  show();
}

/* ---------------- POSTAĆ: makieta 1-14 ---------------- */
function slotBtn(st, s) {
  const it = st.slots[s];
  if (s === "offHand" && st.lock2h && st.slots.mainHand) {
    const m = st.slots.mainHand;
    return `<button class="rslot lock" data-slot="${s}" title="Zajęte przez broń dwuręczną">${itemIcon(m.def_id, m.q, { gray: true, nosym: true, lock: true })}<span>Zajęte przez broń dwuręczną</span></button>`;
  }
  const tm = (st.transmog || {})[s];                  // Beta 1.9: na postaci inny wygląd (pędzel) - slot = prawdziwy przedmiot
  if (it) return `<button class="rslot" data-slot="${s}">${itemIcon(it.def_id, it.q, { lvl: it.lvl, ench: it.ench })}${tm ? `<i class="tmog" title="Wygląd na postaci: ${esc(tm)}">${ic("brush", 12)}</i>` : ""}<span>${esc(st.slot_names[s])}</span></button>`;
  return `<button class="rslot empty" data-slot="${s}">${itemIcon(SLOT_PH[s], 1, { gray: true, nosym: true, cls: "ph" })}<span>${esc(st.slot_names[s])}</span></button>`;
}
/* v3.0 Beta 1.7: ekran Postaci ma stały szkielet - założenie / zdjęcie przedmiotu odświeża tylko górny pasek, sloty,
   postać i statystyki (charRefresh), filtr i wyszukiwanie - tylko listę ekwipunku (wirtualizowaną, porcjami z
   Pythona). Nawigacja, wyszukiwarka i filtry nie są tworzone od nowa. Kliknięcia - jeden odbiornik na całym ekranie. */
const charTop = st => `<span class="coins">${ic("coin", 20)}<b>${st.coins}</b> ${monetW(st.coins)}</span><button class="ghost crys" id="rcrys" title="Kryształy - skrzynie u handlarza">${ic("crystal", 18)}<b>${st.crystals}</b></button><span class="cp">Moc bojowa <b>${st.cp}</b></span>${devOn() ? `<button class="ghost devbtn" id="rdev" aria-label="Tryb developerski">${ic("dev", 20)}</button>` : ""}`;
const charConf = st => st.conflicts && st.conflicts.length ? `<div class="card small lockwhy">${ic("lock", 14)}Po połączeniu danych z drugim telefonem: ${esc(st.conflicts.map(c => c.text || ("nagroda wpisu nie mogła zostać cofnięta - " + c.why)).join("; "))}.</div>` : "";
const charFig = st => `<div class="rslots">${RSLOTS_L.map(s => slotBtn(st, s)).join("")}</div>
    <div class="rprev ${prevCls(st.cosmetics || {})}">${stageDeco(st.cosmetics || {})}<button class="rcust" id="rcust" aria-label="Wygląd postaci i wyposażenia" title="Wygląd postaci i wyposażenia">${ic("brush", 20)}</button>${charSvg(st.character)}
      ${st.pet ? `<button class="rpetfig" id="rpet" style="--qc:${st.pet.qcolor}" aria-label="Pet: ${esc(st.pet.name)}">${petSvg(st.pet.art, "", st.pet.name)}<span class="pnm">${esc(st.pet.name)} · ${st.pet.lvl}</span></button>`
        : `<button class="rpetslot" id="rpet" aria-label="Miejsce na peta">${ic("paw", 20)}${st.eggs_ready ? `<i class="dot"></i>` : ""}</button>`}</div>
    <div class="rslots">${RSLOTS_R.map(s => slotBtn(st, s)).join("")}</div>`;
const charStats = st => `<h3>STATYSTYKI BOJOWE</h3>
    <div class="muted small">Tylko do walki w RPG - nie wpływają na XP ani na trening.</div>
    <div class="rstats">${st.stats.map(r => `<div class="row small"><span class="grow">${esc(r.label)}</span><b>${esc(r.value)}</b><button class="ghost icbtn rinfo" data-k="${r.key}" data-l="${esc(r.label)}" aria-label="Jak to liczone?">${ic("info", 15)}</button></div>`).join("")}</div>
    ${st.effects.length ? `<div class="small gold" style="margin-top:6px">${st.effects.map(x => `${esc(x.name)} (${esc(x.set)}, komplet 5/5 - działa w pojedynkach): ${esc(x.text)}`).join("<br>")}</div>` : ""}
    <div class="btns"><button id="rsrc">Skąd pochodzą statystyki?</button><button id="rreco">${ic("star", 15)}Znajdź najlepszy zestaw</button></div>`;
const INV_CHIPS = [INV_CATS[0], ["fav", "Ulubione"], ...INV_CATS.slice(1)];   // Beta 1.8: filtr Ulubione
const charChips = st => { const f = RPG.inv; return INV_CHIPS.map(([k, l]) => `<button class="chip ${f.cat === k && !f.slot ? "on" : ""}" data-ic2="${k}">${l}</button>`).join("") +
  (f.slot ? `<button class="chip on" id="rislot">${ic("close", 12)}${esc(st.slot_names[f.slot])}</button>` : ""); };
const favLock = e => `${e.fav ? `<i class="cfav">${ic("star", 13)}</i>` : ""}${e.lock ? `<i class="clock">${ic("lock", 12)}</i>` : ""}`;
const invCell = (e, i, pos) => `<div class="vc" style="${pos}"><button class="rcell${e.equipped ? " eq" : ""}" data-key="${esc(e.key)}">${favLock(e)}${itemIcon(e.def_id, e.q, { lvl: e.lvl, ench: e.ench, n: e.n })}
      <span class="nm">${esc(e.name)}</span>${e.egg ? (e.egg.ready ? `<span class="eqm ready">gotowe!</span>` : `<span class="pbar thin"><i style="width:${Math.min(100, 100 * e.egg.progress / e.egg.target)}%"></i></span>`) : ""}${e.target ? `<span class="eqm tgt">cel ulepszania</span>` : e.equipped ? `<span class="eqm">założone</span>` : ""}${e.legacy ? `<span class="eqm arch">archiwalny</span>` : ""}</button></div>`;
function invReload(reset) {
  const f = RPG.inv;
  if (RPG.invL) RPG.invL.set(vPy("inv", { cat: f.cat, slot: f.slot, text: f.text }), reset);
}
function renderRpgChar() {
  const st = RPG.st = call("rpg_state"), f = RPG.inv;
  main().innerHTML = rpgNav() + `
  <div class="rtop" id="rtop">${charTop(st)}</div><div id="rconf">${charConf(st)}</div>
  <div class="rchar" id="rfig">${charFig(st)}</div>
  <div class="card" id="rstatc">${charStats(st)}</div>
  <div class="card" id="rinv"><h3>EKWIPUNEK</h3>
    <input id="riq" type="search" placeholder="Szukaj w ekwipunku…" value="${esc(f.text)}">
    <div class="chips" id="richips">${charChips(st)}</div>
    <div class="vgrid" id="rig"></div></div>`;
  RPG.invL = vlist($("#rig"), { colW: 88, rowH: 150, cell: invCell, icons: e => e.def_id,
    empty: `<div class="muted small" style="padding:8px">Brak przedmiotów dla tych filtrów. Monety dostajesz za każdy trening, a przedmioty i surowce - za treningi, zadania i dungeony. Wyposażenie kupisz też u handlarza.</div>` });
  invReload(false);
  let t = 0;
  $("#riq").oninput = e => { f.text = e.target.value; clearTimeout(t); t = setTimeout(() => invReload(true), 120); };
  main().onclick = e => {
    const st = RPG.st;
    const c = e.target.closest("[data-ic2]");
    if (c) { f.cat = c.dataset.ic2; f.slot = ""; $("#richips").innerHTML = charChips(st); return invReload(true); }
    if (e.target.closest("#rislot")) { f.slot = ""; $("#richips").innerHTML = charChips(st); return invReload(true); }
    const sl = e.target.closest("[data-slot]");
    if (sl) {
      const s = sl.dataset.slot, it = st.slots[s];
      if (s === "offHand" && st.lock2h) return infoSheet("Lewa ręka", "Zajęte przez broń dwuręczną. Zdejmij broń dwuręczną z prawej ręki, aby założyć tarczę, katalizator albo drugą broń jednoręczną.");
      if (it) return itemSheet(it.key);
      f.slot = s; f.cat = ""; $("#richips").innerHTML = charChips(st); invReload(false);
      $("#rinv").scrollIntoView({ behavior: "smooth", block: "start" }); return;
    }
    const k = e.target.closest("[data-key]");
    if (k) return itemSheet(k.dataset.key, f.slot);
    const inf = e.target.closest(".rinfo");
    if (inf) return infoSheet(inf.dataset.l, call("rpg_stat_info", inf.dataset.k).text);
    if (e.target.closest("#rsrc")) return sourcesSheet();
    if (e.target.closest("#rreco")) return recoSheet(RPG.recoMode || "cp");
    if (e.target.closest("#rcust")) return customSheet();
    if (e.target.closest("#rpet")) return st.pet ? petSheet(st.pet.id) : (S.rsub = "pets", render(), window.scrollTo(0, 0));
    if (e.target.closest("#rcrys")) { S.rsub = "merchant"; RPG.mtab = "chest"; render(); return window.scrollTo(0, 0); }
    if (e.target.closest("#rdev")) return devMenu();
  };
}
/* częściowe odświeżenie Postaci (po założeniu / zdjęciu / zmianie danych) - bez nawigacji, wyszukiwarki i filtrów */
function charRefresh() {
  const st = RPG.st = call("rpg_state");
  $("#rtop").innerHTML = charTop(st);
  $("#rconf").innerHTML = charConf(st);
  $("#rfig").innerHTML = charFig(st);
  $("#rstatc").innerHTML = charStats(st);
  $("#richips").innerHTML = charChips(st);
  invReload(false);
  animWatch($("#rfig"));
}
/* po zmianie danych z karty przedmiotu: na Postaci tylko potrzebne sekcje, gdzie indziej - zwykłe przerysowanie */
function rpgAfter() {
  if (S.tab === "rpg" && S.rsub === "char" && $("#rig")) charRefresh(); else render();
}
/* v3.0 Beta 1.10: widok POD oknem wyniku odświeżany od razu po wykonaniu czynności (zaklinanie, ulepszenie, rozłożenie,
   otwarcie skrzyni, wyklucie...) - przycisk, który wykonuje czynność, odświeża ekran. Okno wyniku można zamknąć
   „Dalej”, „Zamknij” albo dotknięciem obok - widok jest już aktualny. W trakcie nie pokazuje się żadne inne okienko. */
function rpgSync() {
  S.bgRender = true;
  try { rpgAfter(); } catch (e) { console.error("rpgSync", e); } finally { S.bgRender = false; }
}
function itemSheet(key, wantSlot = "") {
  const x = call("rpg_item", key);
  if (!x.ok) return toast(x.error, 3500);
  rpgIcons([x.def_id]);
  const lines = (x.lines || []).map(l => `<div class="small ${l.t === "base" ? "" : l.neg ? "neg" : "pos"}">${l.t === "enchant" ? ic("sparkle", 12) : ""}${esc(l.text)}</div>`).join("");
  const set = x.set ? `<div class="card rset"><b>${esc(x.set.name)}</b> <span class="muted small">(zbroja ${esc(x.set.arch.toLowerCase())}, założone ${x.set.have}/5)</span>
      ${x.set.tiers.map(t => `<div class="small ${t.on ? "pos" : "muted"}">${t.n}/5: ${esc(t.text)}</div>`).join("")}
      ${x.set.flaw ? `<div class="small ${x.set.flaw_on ? "neg" : "muted"}">Wada (od 2/5): ${esc(x.set.flaw)}</div>` : ""}</div>` : "";
  const cmp = x.compare && x.compare.length ? `<div class="card"><b class="small">Po założeniu (${esc(x.compare_slot)}):</b>
      ${x.compare.map(r => `<div class="row small"><span class="grow">${esc(r.label)}</span><b class="${r.good ? "pos" : "neg"}">${esc(r.text)}</b></div>`).join("")}</div>` : "";
  const egg = x.egg ? `<div class="card small">Cel wyklucia: <b>${esc(x.egg.goal)}</b> · postęp ${x.egg.progress} / ${x.egg.target}
      <div class="pbar"><i style="width:${Math.min(100, 100 * x.egg.progress / x.egg.target)}%"></i></div>
      <div class="muted">${x.egg.ready ? `<b class="pos">Jajko jest gotowe do wyklucia!</b> Gatunek peta poznasz przy wykluciu, a jego jakość będzie taka jak jakość jajka.` : "Liczą się tylko treningi po zdobyciu jajka. Gdy osiągniesz cel, jajko będzie gotowe do wyklucia."}</div>
      ${x.egg.ready ? `<div class="btns"><button class="primary" id="ihatch">${ic("paw", 16)}Wykluj peta</button></div>` : ""}</div>` : "";
  const scr = x.scroll ? `<div class="card small"><div class="${x.scroll.neg ? "neg" : "pos"}">${ic("sparkle", 12)}<b>${esc(x.scroll.text)}</b></div>
      <div class="muted">Z przedmiotu: ${esc(x.scroll.src)} · można nałożyć na przedmiot jakości ${esc(x.scroll.qmax)} albo niższej.</div>
      <div class="muted">Pasuje do: ${esc(x.scroll.fits)}.</div></div>` : "";
  let acts = "";
  if (x.kind === "item" && x.equipable) {
    if (x.equipped) acts += `<button id="iun">Zdejmij</button>`;
    else if (x.slots.length > 1) acts += x.slots.map(s => `<button class="primary" data-eq="${s}">${s === "offHand" ? "Do lewej ręki" : s === "mainHand" ? "Do prawej ręki" : "Załóż: " + esc(x.slot_names[s])}</button>`).join("");
    else acts += `<button class="primary" data-eq="${x.slots[0]}">Załóż</button>`;
  }
  const nEnch = (x.lines || []).filter(l => l.t === "enchant").length;
  const chest = x.chest ? `<div class="card small">${ic("chest", 16)}<b>Zawartość:</b> ${esc(x.chest_info.mats)} szt. surowców jakości ${x.qsym} (${esc(x.qname)}) na pewno, ${x.chest_info.equip}% szans na jeden przedmiot wyposażenia tej jakości (poziom 0, ${x.chest_info.ench}% na zaklęcie).
      <div class="muted">Skrzynia nie zawiera esencji, jajek ani petów. Nie można jej sprzedać.</div></div>` : "";
  /* v3.0 Beta 1.6: archiwum, cel ulepszania, lista poszukiwanych */
  const arch = x.legacy ? `<div class="card small archive">${ic("lock", 13)}${x.alias ? esc(x.alias) : "Archiwalny przedmiot - nie wypada już z łupu, skrzyń ani u handlarza, ale możesz go nosić, ulepszać, zaklinać i sprzedać."}${x.alias ? `<div class="muted">Sprzedaż - po własnej wartości. Nic nie zamienia się samo.</div>` : ""}</div>` : "";
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.q, { lvl: x.lvl, ench: nEnch, cls: "big" })}<div class="grow">
      <h2 style="color:${x.qcolor}">${esc(x.name)}${x.kind === "stack" && x.n > 1 ? ` <span class="muted">×${x.n}</span>` : ""}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b>${x.kind === "item" && x.equipable ? ` · poziom ${x.lvl}/10` : ""}${x.equipped ? ` · <span class="pos">założone</span>` : ""}${x.is_target ? ` · <span class="gold">cel ulepszania</span>` : ""}${x.legacy ? ` · <span class="muted">archiwalny</span>` : ""}</div>
      <div class="muted small">${esc(x.head)}</div></div></div>
    ${arch}${lines ? `<div class="card">${lines}</div>` : ""}${set}${cmp}${egg}${scr}${chest}
    <div class="lore small">${esc(x.desc)}</div>
    <div class="muted small">${x.nosell ? "Nie do sprzedania" : `Wartość u handlarza: ${monet(x.value)}${x.kind === "stack" ? " za sztukę" : ""}`}${x.origin ? ` · pochodzenie: ${esc(x.origin)}` : ""}</div>
    ${acts ? `<div class="btns">${acts}</div>` : ""}
    ${x.chest ? `<div class="btns"><button class="primary" id="iopen">${ic("chest", 16)}Otwórz skrzynię</button></div>` : ""}
    <div class="btns">${x.equipable ? `<button id="iup">${ic("hammer", 15)}Ulepsz</button>` : ""}${x.enchantable ? `<button id="ien">${ic("enchant", 15)}Zaklnij</button>` : ""}${x.scroll ? `<button id="isc">${ic("enchant", 15)}Nałóż u zaklinacza</button>` : ""}<button id="icol">${ic("book", 15)}Pokaż w kolekcji</button></div>
    ${x.kind === "item" && x.meta ? `<div class="btns metab"><button id="ifav" class="${x.meta.fav ? "on" : ""}">${ic(x.meta.fav ? "star" : "star0", 15)}${x.meta.fav ? "Ulubiony" : "Do ulubionych"}</button><button id="ilock" class="${x.meta.lock ? "on" : ""}">${ic("lock", 15)}${x.meta.lock ? "Zablokowany" : "Zablokuj"}</button></div>
    ${x.meta.lock ? `<div class="muted small">Kłódka chroni przed sprzedażą i wyciągnięciem zaklęcia (zniszczeniem). Zakładać, ulepszać i zaklinać można normalnie.</div>` : ""}` : ""}
    ${x.builds && x.builds.length ? `<div class="small gold">Pasuje do planowanego buildu: ${esc(x.builds.join(", "))}</div>` : ""}
    ${x.equipable || x.can_wish ? `<div class="btns">${x.equipable ? `<button id="itg">${ic("hammer", 15)}${x.is_target ? "Usuń cel ulepszania" : "Cel ulepszania"}</button>` : ""}${x.can_wish ? `<button id="iws">${ic(x.wish ? "star" : "star0", 15)}${x.wish ? "Już nie szukam" : "Szukam takiego"}</button>` : ""}</div>` : ""}
    ${x.kind === "item" && x.equipable && !x.equipped && !(x.meta && x.meta.lock) ? `<div class="btns"><button id="idm">${ic("hammer", 15)}Rozłóż na surowce</button></div>` : ""}
    <div class="btns"><button id="ix">Zamknij</button></div>`, s => {
    $("#ix", s).onclick = closeSheet;
    const meta = (fld, v) => {                        // Beta 1.8: ulubiony / blokada (bez zdarzenia w dzienniku)
      const r = call("rpg_meta_set", key, fld, v);
      if (!r.ok) return toast(r.error, 3500);
      FX.play("tap");
      if (S.tab === "rpg" && S.rsub === "char" && $("#rig")) invReload(false);
      itemSheet(key, wantSlot);
    };
    if ($("#ifav", s)) $("#ifav", s).onclick = () => meta("fav", !x.meta.fav);
    if ($("#ilock", s)) $("#ilock", s).onclick = () => meta("lock", !x.meta.lock);
    if ($("#itg", s)) $("#itg", s).onclick = () => huntTarget(x.is_target ? "" : key, () => itemSheet(key, wantSlot));
    if ($("#iws", s)) $("#iws", s).onclick = () => huntWish(x.def_id, () => itemSheet(key, wantSlot));
    s.querySelectorAll("[data-eq]").forEach(b => (b.onclick = () => {
      const r = call("rpg_equip", key, b.dataset.eq);
      if (!r.ok) return toast(r.error, 4000);
      FX.play("equip"); FX.vibrate(20); closeSheet(); RPG.inv.slot = ""; rpgAfter();   // Beta 1.7: tylko potrzebne sekcje
    }));
    if ($("#iun", s)) $("#iun", s).onclick = () => { call("rpg_unequip", x.equipped); FX.play("equip"); closeSheet(); rpgAfter(); };
    $("#icol", s).onclick = () => { closeSheet(); S.rsub = "collection"; render(); defSheet(x.def_id, x.q, x.lvl || 0); };
    if ($("#iup", s)) $("#iup", s).onclick = () => smithSheet(key);
    if ($("#idm", s)) $("#idm", s).onclick = () => dismSheet(key);       // Beta 1.9 (P2)
    if ($("#ien", s)) $("#ien", s).onclick = () => enchSheet(key, 1);
    if ($("#isc", s)) $("#isc", s).onclick = () => scrollSheet(key);
    if ($("#iopen", s)) $("#iopen", s).onclick = () => chestOpen(key);
    if ($("#ihatch", s)) $("#ihatch", s).onclick = () => petHatch(key);
  });
}
function sourcesSheet() {
  const r = call("rpg_sources");
  sheet(`<h2>Skąd pochodzą statystyki?</h2><div class="muted small">${esc(r.base)}</div>
    ${r.sources.map(x => `<div class="card"><b class="small">${esc(x.src)}: ${esc(x.name)}</b>${x.stats.map(t => `<div class="small">${esc(t)}</div>`).join("")}</div>`).join("") || `<div class="muted small" style="margin:8px 0">Nic nie jest założone.</div>`}
    ${r.specials.length ? `<div class="card"><b class="small">Efekty specjalne</b><div class="muted small">Obrażenia od żywiołów, obrażenia dystansowe i blok tarczą są wliczone w statystyki. Pozostałe efekty działają w pojedynkach: mocny i szybki cios, pierwsza runda, obrażenia przeciw pancerzowi i ciężkiej zbroi, pewność ataku, obrażenia mimo bloku, regeneracja po rundzie. Regeneracja po walce nie działa w pojedynku.</div>${r.specials.map(t => `<div class="small">${esc(t)}</div>`).join("")}</div>` : ""}
    ${r.capped.length ? `<div class="card"><b class="small">Ograniczone limitem</b>${r.capped.map(t => `<div class="small neg">${esc(t)}</div>`).join("")}</div>` : ""}
    <div class="btns"><button id="sx">Zamknij</button></div>`, s => ($("#sx", s).onclick = closeSheet));
}
/* Element 11 makiety: wygląd postaci (bez wpływu na statystyki) - podgląd na żywo, zapis jednym przyciskiem. */
/* Wygląd postaci. v3.0 Beta 1.9 (P2): dwie zakładki - „Postać” (skóra, włosy, ubranie, akcent, tło i ramka; opcje
   z Kolekcji z kłódką i wymaganiem) i „Wyposażenie” (transmog - tylko rysunek, nigdy statystyki). */
const cTabs = t => `<div class="seg" id="ctab"><button data-ct="me" class="${t === "me" ? "on" : ""}">Postać</button><button data-ct="gear" class="${t === "gear" ? "on" : ""}">${ic("brush", 14)}Wyposażenie</button></div>`;
const prevCls = c => `bg${c.bg | 0} fr${c.frame | 0}`;
/* ---------------- v3.0 Beta 1.10: TŁA I RAMKI POSTACI (nagrody Kolekcji) ----------------
   Sceneria low-poly w SVG (Kuźnia, Las, Zamek, Gwiazdy) z ruchem w CSS (ogień i iskry, świetliki i mgła, chorągwie
   i pochodnie, migoczące gwiazdy i runiczny krąg) oraz ramki z animowanym połyskiem i klejnotami w rogach. Tryby
   „Ograniczone” i „Wydajność” zatrzymują ruch, poza ekranem animacje są wstrzymane (animWatch). Tylko wygląd. */
const prand = (i, k) => { const x = Math.sin(i * 127.1 + k * 311.7 + 1.3) * 43758.5453; return x - Math.floor(x); };
const f1 = v => (+v).toFixed(1);
const BG_ART = {
  1: () => {                                           // Kuźnia: ceglana ściana, palenisko z ogniem, iskry, kowadło
    let bricks = "";
    for (let r = 0; r < 10; r++) for (let c = -1; c < 6; c++) {
      const x = c * 40 + (r % 2) * 20, y = 8 + r * 22, t = prand(r, c);
      bricks += `<polygon points="${x + 1},${y + 1} ${x + 39},${f1(y + 1 + t * 2)} ${x + 38},${y + 21} ${x + 2},${y + 20}" fill="${["#2b1a12", "#331e14", "#25160f", "#3b2317"][Math.floor(t * 4)]}"/>`;
    }
    const em = Array.from({ length: 18 }, (_, i) => `<circle class="em" cx="${f1(68 + prand(i, 1) * 64)}" cy="${f1(200 + prand(i, 2) * 24)}" r="${f1(.8 + prand(i, 3) * 1.6)}" fill="${["#ffd447", "#ff8a1f", "#fff1c2"][i % 3]}" style="--d:${(-prand(i, 4) * 3.4).toFixed(2)}s;--x:${Math.round((prand(i, 5) - .5) * 70)}px;--t:${(2.4 + prand(i, 6) * 1.8).toFixed(2)}s"/>`).join("");
    return `<defs><radialGradient id="bgk1" cx=".5" cy=".6" r=".6"><stop offset="0" stop-color="#ff9a3a" stop-opacity=".6"/><stop offset=".55" stop-color="#8a2e12" stop-opacity=".22"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
      <linearGradient id="bgk2" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#fff3b0"/><stop offset=".35" stop-color="#ffb52e"/><stop offset=".75" stop-color="#e2531a"/><stop offset="1" stop-color="#7a1d0c"/></linearGradient></defs>
      <rect width="200" height="300" fill="#1a0f0a"/>${bricks}
      <path d="M50 234 V148 Q100 88 150 148 V234 Z" fill="#3b2418"/><path d="M50 148 Q100 88 150 148 L144 150 Q100 98 56 150 Z" fill="#5a3522"/>
      <path d="M58 234 V152 Q100 102 142 152 V234 Z" fill="#0d0604"/>
      <g class="kfire"><path d="M62 234 C64 204 76 198 80 178 C88 194 92 170 100 148 C106 172 114 188 120 168 C126 190 138 204 138 234 Z" fill="url(#bgk2)"/>
        <path d="M78 234 C80 214 90 208 95 190 C100 206 108 210 110 196 C116 212 122 222 122 234 Z" fill="#fff3b0" fill-opacity=".85"/></g>
      <rect class="kglow" width="200" height="300" fill="url(#bgk1)"/>
      <polygon points="0,238 200,232 200,300 0,300" fill="#140b07"/><polygon points="0,238 200,232 200,240 0,246" fill="#2e180e"/>
      <ellipse class="kglow" cx="100" cy="262" rx="88" ry="17" fill="#ff8a2a" fill-opacity=".2"/>
      <g transform="translate(4,226)"><polygon points="0,6 38,6 33,12 24,14 24,24 31,28 6,28 13,24 13,14 4,12" fill="#3e444f"/><polygon points="0,6 38,6 36,9 2,9" fill="#8c96a3"/></g>
      <g transform="translate(164,112)"><rect width="32" height="5" fill="#4a2e1c"/><rect x="5" y="5" width="3" height="36" fill="#6e7785"/><rect x="1" y="39" width="11" height="8" fill="#8c96a3"/><rect x="19" y="5" width="2.6" height="42" fill="#7a5230"/><polygon points="14,46 27,46 25,53 16,53" fill="#9aa4b2"/></g>
      ${em}`;
  },
  2: () => {                                           // Las: księżyc, promienie, trzy warstwy świerków, mgła, świetliki
    const tree = (x, y, h, w, c) => `<polygon points="${f1(x)},${f1(y - h)} ${f1(x + w)},${f1(y - h * .38)} ${f1(x - w)},${f1(y - h * .38)}" fill="${c}"/><polygon points="${f1(x)},${f1(y - h * .72)} ${f1(x + w * 1.3)},${f1(y)} ${f1(x - w * 1.3)},${f1(y)}" fill="${c}"/>`;
    const row = (n, y, h, w, c, k, skip) => Array.from({ length: n }, (_, i) => { const x = i * 200 / (n - 1) + (prand(i, k) - .5) * 14; return skip && x > 62 && x < 138 ? "" : tree(x, y + prand(i, k + 1) * 6, h * (.8 + prand(i, k + 2) * .4), w, c); }).join("");
    const ff = Array.from({ length: 14 }, (_, i) => `<g class="ff" style="--d:${(-prand(i, 7) * 5).toFixed(2)}s;--d2:${(-prand(i, 8) * 2.3).toFixed(2)}s;--t:${(4 + prand(i, 9) * 4).toFixed(2)}s;--x:${Math.round((prand(i, 10) - .5) * 40)}px;--y:${Math.round((prand(i, 11) - .5) * 30)}px"><circle cx="${f1(10 + prand(i, 12) * 180)}" cy="${f1(150 + prand(i, 13) * 100)}" r="3.2" fill="#d8ff7a" fill-opacity=".25"/><circle cx="${f1(10 + prand(i, 12) * 180)}" cy="${f1(150 + prand(i, 13) * 100)}" r="1.1" fill="#f4ffc4"/></g>`).join("");
    return `<defs><linearGradient id="bgl1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b2533"/><stop offset=".55" stop-color="#143d31"/><stop offset="1" stop-color="#0a1a14"/></linearGradient>
      <linearGradient id="bgl2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe9da" stop-opacity="0"/><stop offset=".5" stop-color="#cfe9da" stop-opacity=".22"/><stop offset="1" stop-color="#cfe9da" stop-opacity="0"/></linearGradient></defs>
      <rect width="200" height="300" fill="url(#bgl1)"/>
      <circle cx="152" cy="46" r="34" fill="#e9f7d8" fill-opacity=".08"/><circle cx="152" cy="46" r="15" fill="#f2f8e6"/><circle cx="147" cy="42" r="3" fill="#d9e6cc"/><circle cx="157" cy="51" r="2" fill="#d9e6cc"/>
      <polygon class="ray" points="140,40 30,300 80,300" fill="#e8ffe0" fill-opacity=".07"/><polygon class="ray r2" points="146,44 96,300 130,300" fill="#e8ffe0" fill-opacity=".06"/><polygon class="ray" points="150,48 160,300 196,300" fill="#e8ffe0" fill-opacity=".05"/>
      ${row(9, 214, 118, 15, "#1b4a35", 1)}
      <rect class="mist" x="-40" y="176" width="280" height="64" fill="url(#bgl2)"/>
      ${row(8, 236, 132, 17, "#113426", 4)}
      <polygon points="0,244 200,238 200,300 0,300" fill="#0a1d13"/><ellipse cx="100" cy="262" rx="80" ry="12" fill="#1f4a2c" fill-opacity=".7"/>
      ${row(6, 300, 190, 24, "#061510", 9, true)}
      ${ff}`;
  },
  3: () => {                                           // Zamek: niebo o zmierzchu, chmury, mury z wieżami, chorągwie, pochodnie
    const bat = (x0, x1, y) => { let s = ""; for (let x = x0; x < x1; x += 10) s += `<rect x="${x}" y="${y - 7}" width="6" height="7" fill="#241d33"/>`; return s; };
    const win = (x, y) => `<rect class="win" x="${x}" y="${y}" width="5" height="8" rx="2.5" fill="#ffcf6a"/>`;
    const flag = x => `<rect x="${x}" y="40" width="1.6" height="34" fill="#c9b48e"/><polygon class="flag" points="${x + 1.6},41 ${x + 22},45 ${x + 1.6},52" fill="#c8303c"/>`;
    const torch = x => `<rect x="${x - 1.5}" y="196" width="3" height="12" fill="#4a2e1c"/><g class="torch"><path d="M${x - 4} 196 Q${x} 180 ${x + 4} 196 Z" fill="#ff8a1f"/><path d="M${x - 2} 196 Q${x} 186 ${x + 2} 196 Z" fill="#fff1c2"/></g><circle class="win" cx="${x}" cy="192" r="14" fill="#ffb347" fill-opacity=".18"/>`;
    return `<defs><linearGradient id="bgz1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1c1840"/><stop offset=".5" stop-color="#5a3560"/><stop offset=".78" stop-color="#e8834a"/><stop offset="1" stop-color="#f6bd6a"/></linearGradient></defs>
      <rect width="200" height="300" fill="url(#bgz1)"/>
      <circle class="win" cx="100" cy="134" r="50" fill="#ffd27a" fill-opacity=".22"/><circle cx="100" cy="134" r="24" fill="#ffd98c"/><circle cx="100" cy="134" r="17" fill="#ffe7b0"/>
      <g class="cloud"><ellipse cx="40" cy="62" rx="30" ry="7" fill="#fff" fill-opacity=".14"/><ellipse cx="58" cy="57" rx="18" ry="6" fill="#fff" fill-opacity=".12"/></g>
      <g class="cloud c2"><ellipse cx="120" cy="104" rx="34" ry="6" fill="#ffd9c0" fill-opacity=".16"/><ellipse cx="138" cy="99" rx="16" ry="5" fill="#ffd9c0" fill-opacity=".14"/></g>
      <rect x="0" y="150" width="200" height="90" fill="#241d33"/>${bat(0, 200, 150)}
      <rect x="4" y="84" width="44" height="156" fill="#2c2440"/>${bat(4, 48, 84)}<polygon points="0,84 26,46 52,84" fill="#3a2440"/>
      <rect x="152" y="84" width="44" height="156" fill="#2c2440"/>${bat(152, 196, 84)}<polygon points="148,84 174,46 200,84" fill="#3a2440"/>
      ${flag(25)}${flag(173)}${win(18, 104)}${win(33, 124)}${win(160, 112)}${win(176, 132)}${win(24, 170)}${win(170, 176)}
      <path d="M66 240 V182 Q100 148 134 182 V240 Z" fill="#120e1c"/><path d="M66 182 Q100 148 134 182" fill="none" stroke="#3d3352" stroke-width="3"/>
      ${torch(58)}${torch(142)}
      <polygon points="0,240 200,240 200,300 0,300" fill="#2d2a36"/>
      <path d="M0 252 H200 M0 268 H200 M0 286 H200 M40 240 L20 300 M80 240 L72 300 M120 240 L128 300 M160 240 L180 300" stroke="#3d3948" stroke-width="1.2"/>`;
  },
  4: () => {                                           // Gwiazdy: mgławice, zorza, migoczące gwiazdy, spadająca gwiazda, krąg runiczny
    const st = Array.from({ length: 36 }, (_, i) => `<circle class="st" cx="${f1(prand(i, 1) * 200)}" cy="${f1(prand(i, 2) * 230)}" r="${f1(.4 + prand(i, 3) * 1.1)}" fill="${prand(i, 4) > .8 ? "#c9e4ff" : "#ffffff"}" style="--d:${(-prand(i, 5) * 4).toFixed(2)}s;--t:${(2 + prand(i, 6) * 3).toFixed(2)}s"/>`).join("");
    const sp = [[34, 40], [168, 78], [24, 150], [178, 168], [120, 26]].map(([x, y], i) => `<polygon class="sp" points="${x},${y - 6} ${x + 1.4},${y - 1.4} ${x + 6},${y} ${x + 1.4},${y + 1.4} ${x},${y + 6} ${x - 1.4},${y + 1.4} ${x - 6},${y} ${x - 1.4},${y - 1.4}" fill="#fff8d6" style="--d:${(-i * .8).toFixed(1)}s"/>`).join("");
    const runes = Array.from({ length: 12 }, (_, i) => { const a = i * Math.PI / 6, x = 64 * Math.cos(a), y = 64 * Math.sin(a); return `<polygon points="${f1(x)},${f1(y - 5)} ${f1(x + 4)},${f1(y)} ${f1(x)},${f1(y + 5)} ${f1(x - 4)},${f1(y)}" fill="${i % 2 ? "#5ccfee" : "#c79bff"}"/>`; }).join("");
    return `<defs><linearGradient id="bgg1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05040f"/><stop offset=".6" stop-color="#140b33"/><stop offset="1" stop-color="#2a1250"/></linearGradient>
      <radialGradient id="bgg2"><stop offset="0" stop-color="#8b4ff0" stop-opacity=".55"/><stop offset="1" stop-color="#8b4ff0" stop-opacity="0"/></radialGradient>
      <radialGradient id="bgg3"><stop offset="0" stop-color="#2f8de0" stop-opacity=".45"/><stop offset="1" stop-color="#2f8de0" stop-opacity="0"/></radialGradient>
      <radialGradient id="bgg4"><stop offset="0" stop-color="#e0479e" stop-opacity=".35"/><stop offset="1" stop-color="#e0479e" stop-opacity="0"/></radialGradient>
      <linearGradient id="bgg5" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#4fd88a" stop-opacity="0"/><stop offset=".4" stop-color="#4fd88a" stop-opacity=".5"/><stop offset=".7" stop-color="#5ccfee" stop-opacity=".45"/><stop offset="1" stop-color="#5ccfee" stop-opacity="0"/></linearGradient>
      <linearGradient id="bgg6" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>
      <rect width="200" height="300" fill="url(#bgg1)"/>
      <ellipse class="neb" cx="56" cy="92" rx="70" ry="44" fill="url(#bgg2)"/><ellipse class="neb n2" cx="150" cy="150" rx="64" ry="40" fill="url(#bgg3)"/><ellipse class="neb" cx="120" cy="50" rx="50" ry="28" fill="url(#bgg4)"/>
      <path class="aur" d="M-20 70 Q30 40 70 66 T150 58 T230 70 L230 96 Q180 80 140 92 T60 90 T-20 98 Z" fill="url(#bgg5)"/>
      ${st}${sp}
      <line class="shoot" x1="20" y1="34" x2="44" y2="44" stroke="url(#bgg6)" stroke-width="1.6" stroke-linecap="round"/>
      <ellipse class="rglow" cx="100" cy="262" rx="84" ry="22" fill="#9b7bff" fill-opacity=".22"/>
      <g transform="translate(100,262) scale(1,.3)"><g class="rune"><circle r="74" fill="none" stroke="#9b7bff" stroke-width="3"/><circle r="56" fill="none" stroke="#5ccfee" stroke-width="2" stroke-dasharray="7 6"/>
        <polygon points="0,-50 43,25 -43,25" fill="none" stroke="#c79bff" stroke-width="2"/><polygon points="0,50 43,-25 -43,-25" fill="none" stroke="#c79bff" stroke-width="2"/>${runes}</g></g>`;
  },
};
function stageDeco(c) {
  const bg = (c && c.bg) | 0, fr = (c && c.frame) | 0;
  return (BG_ART[bg] ? `<div class="rbg rbg${bg}" aria-hidden="true"><svg viewBox="0 0 200 300" preserveAspectRatio="xMidYMid slice">${BG_ART[bg]()}</svg></div>` : "") +
    (fr ? `<div class="rfr rfr${fr}" aria-hidden="true"><i class="c1"></i><i class="c2"></i><i class="c3"></i><i class="c4"></i></div>` : "");
}
function customSheet(start) {
  const o = call("rpg_cosmetic_options"), cur = Object.assign({}, start || o.current);
  const lk = (k, i) => (o.locks[k] || {})[String(i)];
  const sw = (k, list) => `<div class="swatches" data-k="${k}">${list.map((c, i) => `<button class="sw ${cur[k] === i ? "on" : ""}${lk(k, i) ? " locked" : ""}" data-v="${i}" style="background:${c}" aria-label="${esc(lk(k, i) || k + " " + (i + 1))}">${lk(k, i) ? ic("lock", 12) : ""}</button>`).join("")}</div>`;
  const chips = (k, list) => `<div class="chips" data-k="${k}">${list.map((t, i) => `<button class="chip ${cur[k] === i ? "on" : ""}${lk(k, i) ? " locked" : ""}" data-v="${i}">${lk(k, i) ? ic("lock", 11) : ""}${esc(t)}</button>`).join("")}</div>`;
  /* Beta 1.10: zablokowaną opcję można PODEJRZEĆ na postaci (z wymaganiem) - zapis jest wtedy niemożliwy */
  const peeks = () => Object.keys(cur).filter(k => lk(k, cur[k]));
  sheet(`<h2>${ic("brush", 22)}Wygląd</h2>${cTabs("me")}<div class="muted small">Wygląd nie zmienia statystyk ani danych treningowych.</div>
    <div class="rprev small-prev ${prevCls(cur)}" id="cprev">${stageDeco(cur)}${charSvg(call("rpg_preview", JSON.stringify(cur)))}</div>
    <div class="small lockwhy cpeek" id="cpeek" hidden></div>
    <div class="small"><b>Skóra</b></div>${sw("skin", o.skin)}
    <div class="small"><b>Kolor włosów</b></div>${sw("hairColor", o.hairColor)}
    <div class="small"><b>Fryzura</b></div>${chips("hair", o.hair)}
    <div class="small"><b>Ubranie</b></div>${chips("outfit", o.outfit)}
    <div class="small"><b>Akcent</b></div>${sw("accent", o.accent)}
    <div class="small" style="margin-top:6px"><b>Tło</b></div>${chips("bg", o.bg)}
    <div class="small"><b>Ramka</b></div>${chips("frame", o.frame)}
    <div class="muted small">${ic("lock", 11)} - nagroda Kolekcji, jeszcze zablokowana. Dotknij, żeby zobaczyć ją na postaci (podgląd) i wymaganie.</div>
    <div class="btns"><button id="cdef">Domyślny wygląd</button></div>
    <div class="btns"><button id="cx">Anuluj</button><button class="primary" id="cok">Zapisz wygląd</button></div>`, s => {
    const peekInfo = () => {
      const pk = peeks(), box = $("#cpeek", s), ok = $("#cok", s);
      box.hidden = !pk.length;
      box.innerHTML = pk.length ? `${ic("lock", 14)}<b>Podgląd zablokowanej nagrody.</b> ${pk.map(k => esc(lk(k, cur[k]))).join("; ")}. Wybierz odblokowaną opcję, żeby zapisać wygląd.` : "";
      ok.disabled = !!pk.length;
      ok.textContent = pk.length ? "Tylko podgląd" : "Zapisz wygląd";
    };
    s.onclick = e => {
      const t = e.target.closest("[data-ct]");
      if (t) return t.dataset.ct === "gear" ? transmogSheet() : null;
      const b = e.target.closest("[data-v]"); if (!b) return;
      const k = b.parentElement.dataset.k;
      cur[k] = +b.dataset.v;
      b.parentElement.querySelectorAll("[data-v]").forEach(x => { x.classList.toggle("on", x === b); x.classList.toggle("peek", x === b && !!lk(k, b.dataset.v)); });
      const p = $("#cprev", s);
      p.className = `rprev small-prev ${prevCls(cur)}`;
      p.innerHTML = stageDeco(cur) + charSvg(call("rpg_preview", JSON.stringify(cur)));
      peekInfo();
      if (lk(k, b.dataset.v)) FX.play("tap");
    };
    peekInfo();
    $("#cdef", s).onclick = () => customSheet(Object.assign({}, o.defaults));
    $("#cx", s).onclick = closeSheet;
    $("#cok", s).onclick = () => {
      if (peeks().length) return toast("To tylko podgląd - ta opcja jest jeszcze zablokowana.", 3500);
      const r = call("rpg_cosmetic", JSON.stringify(cur));
      if (!r.ok) return toast(r.error, 4000);
      closeSheet(); toast("Wygląd zapisany."); rpgAfter();
    };
  });
}
/* v3.0 Beta 1.9 (P2, rozdz. 11): transmog - każdy slot osobno: „Założony” (prawdziwy przedmiot) i „Wygląd na postaci” */
function transmogSheet() {
  betaInfo("rpg_transmog", "Wygląd wyposażenia (transmog)", () => {
    const x = call("rpg_transmog");
    rpgIcons(x.rows.flatMap(r => [r.real && r.real.def_id, r.look && r.look.def_id]).filter(Boolean));
    sheet(`<h2>${ic("brush", 22)}Wygląd</h2>${cTabs("gear")}
      <div class="card small tmhead"><b>WYGLĄD – nie zmienia statystyk</b><div class="muted">Zmienia tylko rysunek postaci. Sloty, statystyki, Moc bojowa i zestawy zawsze pochodzą z założonych przedmiotów. Wygląd wybierasz spośród przedmiotów odkrytych choć raz - także sprzedanych.</div></div>
      <div class="rprev small-prev ${prevCls(RPG.st ? RPG.st.cosmetics : {})}" id="cprev">${stageDeco(RPG.st ? RPG.st.cosmetics : {})}${charSvg(call("rpg_preview", "{}"))}</div>
      <div class="list">${x.rows.map(r => `<div class="item${r.real ? " tap" : ""}" data-ts="${r.slot}">${r.real ? itemIcon(r.real.def_id, r.real.q, { lvl: r.real.lvl, cls: "tiny" }) : `<span class="tinyc muted">${ic("close", 14)}</span>`}
        <div class="nm"><b>${esc(r.slot_name)}</b><span class="small blk">Założony: ${r.real ? `${esc(r.real.name)} <span class="muted">(${esc(r.real.qname)}, poziom ${r.real.lvl})</span>` : `<span class="muted">pusto - wygląd działa tylko na założonym przedmiocie</span>`}</span>
        <span class="small blk ${r.look ? "gold" : "muted"}">${r.look ? `${ic("brush", 12)}Wygląd na postaci: ${esc(r.look.name)}` : "Wygląd na postaci: jak założony"}</span></div>${r.real ? `<span class="muted">›</span>` : ""}</div>`).join("")}</div>
      <div class="muted small">Biżuterii nie widać na postaci, więc nie ma dla niej wyglądu.</div>
      <div class="btns"><button id="tclr">Przywróć wygląd z wyposażenia</button></div>
      <div class="btns"><button class="primary" id="tx">Gotowe</button></div>`, s => {
      s.onclick = e => {
        const t = e.target.closest("[data-ct]");
        if (t) return t.dataset.ct === "me" ? customSheet() : null;
        const r = e.target.closest("[data-ts]");
        if (r && x.rows.find(y => y.slot === r.dataset.ts).real) transmogPick(r.dataset.ts);
      };
      $("#tclr", s).onclick = () => { call("rpg_transmog_clear"); rpgSync(); FX.play("tap"); toast("Wygląd przywrócony z wyposażenia."); transmogSheet(); };
      $("#tx", s).onclick = closeSheet;                // Beta 1.10: postać odświeżona już przy każdej zmianie
    });
  });
}
function transmogPick(slot) {
  let text = "";
  const first = call("rpg_transmog_options", slot, "");
  sheet(`<h2>${ic("brush", 22)}${esc(first.slot_name)} - wygląd</h2>
    <div class="muted small">Założony: <b>${esc(first.real || "")}</b>. Wybierz rysunek spośród odkrytych przedmiotów - statystyki zostają z założonego.</div>
    <input id="tmq" type="search" placeholder="Szukaj…">
    <div class="list" id="tml" style="max-height:46vh;overflow:auto"></div>
    <div class="btns"><button id="tm0">Wróć</button><button id="tm1">Jak założony</button></div>`, s => {
    const fill = x => {
      rpgIcons(x.items.map(i => i.def_id));
      $("#tml", s).innerHTML = x.items.map(i => `<div class="item tap" data-td="${esc(i.def_id)}">${itemIcon(i.def_id, i.q, { nosym: true, cls: "tiny" })}
        <div class="nm"><b>${esc(i.name)}</b><span class="muted small">${esc(i.head)}${i.legacy ? " · archiwalny" : ""}</span></div></div>`).join("") ||
        `<div class="item muted">Brak odkrytych wyglądów pasujących do tego przedmiotu.</div>`;
    };
    fill(first);
    let t = 0;
    $("#tmq", s).oninput = e => { text = e.target.value; clearTimeout(t); t = setTimeout(() => fill(call("rpg_transmog_options", slot, text)), 150); };
    const set = def => { const r = call("rpg_transmog_set", slot, def); if (!r.ok) return toast(r.error, 4000); rpgSync(); FX.play("tap"); transmogSheet(); };
    $("#tml", s).onclick = e => { const d = e.target.closest("[data-td]"); if (d) set(d.dataset.td); };
    $("#tm1", s).onclick = () => set("");
    $("#tm0", s).onclick = transmogSheet;
  });
}
/* v3.0 Beta 1.9 (P2, rozdz. 12): okno „Nowo odblokowano” - nagrody Kolekcji (tylko wygląd), każda pokazana raz */
function colNewCheck(tries = 0) {
  if (S.tab !== "rpg" || !["char", "collection"].includes(S.rsub)) return;
  if (!$("#modal").hidden) {                          // inne okno (np. „Funkcja eksperymentalna”) - spróbuj po jego zamknięciu
    if (tries < 40) setTimeout(() => colNewCheck(tries + 1), 1500);
    return;
  }
  const n = call("rpg_col_new").items;
  if (!n.length) return;
  call("rpg_col_seen", JSON.stringify(n.map(m => m.id)));
  sheet(`<h2>${ic("sparkle", 22)}Nowo odblokowano!</h2><div class="muted small">Nagrody Kolekcji - tylko wygląd, bez wpływu na statystyki.</div>
    <div class="list">${n.map(m => `<div class="item">${ic("star", 22)}<div class="nm"><b>${esc(m.reward)}</b><span class="muted small blk">za: ${esc(m.name)}</span></div></div>`).join("")}</div>
    <div class="btns"><button id="nu0">Później</button><button class="primary" id="nu1">${ic("brush", 15)}Wypróbuj w wyglądzie</button></div>`, s => {
    $("#nu0", s).onclick = closeSheet;
    $("#nu1", s).onclick = () => customSheet();
  });
  FX.play("badge2");
}

/* ---------------- v3.0 Beta 1.6: CEL ULEPSZANIA I LISTA POSZUKIWANYCH (rebalans) ----------------
   Cel ulepszania: surowce z łupu częściej uzupełniają jego braki, dungeon daje porcje dokładnie potrzebnego surowca,
   a handlarz czasem ma brakujący składnik. Lista poszukiwanych (maks. 3): wyraźnie większa szansa na te przedmioty
   w dungeonach - bez gwarancji i bez pokazywania procentów (ukryta ochrona przed pechem liczy rdzeń). */
function huntTarget(iid, after) {
  betaInfo("rpg_hunt", "Cel ulepszania i lista poszukiwanych", () => {
    const r = call("rpg_target", iid);
    if (!r.ok) return toast(r.error, 3500);
    FX.play("tap");
    toast(iid ? "Cel ulepszania ustawiony - łup częściej uzupełni jego braki." : "Cel ulepszania usunięty.", 3500);
    if (S.tab === "rpg" && S.rsub === "char" && $("#rig")) charRefresh();   // znacznik „cel ulepszania” na liście
    if (after) after();
  });
}
function huntWish(def, after) {
  betaInfo("rpg_hunt", "Cel ulepszania i lista poszukiwanych", () => {
    const r = call("rpg_wish", def);
    if (!r.ok) return toast(r.error, 4000);
    FX.play("tap");
    toast(r.on ? `Dodano do poszukiwanych (${r.n}/${r.max}) - częściej trafi się w dungeonach.` : `Usunięto z poszukiwanych (${r.n}/${r.max}).`, 3500);
    if (after) after();
  });
}
function huntCard(opts = {}) {
  const h = call("rpg_hunt");
  rpgIcons([...h.wish.map(w => w.def_id), ...(h.target ? [h.target.def_id] : [])]);
  const t = h.target;
  return `<div class="card hunt" id="hunt"><h3>${ic("star", 15)}POSZUKIWANE I CEL ULEPSZANIA</h3>
    ${h.wish.length ? `<div class="hwish">${h.wish.map(w => `<button class="rcell" data-hw="${w.def_id}">${itemIcon(w.def_id, 1, { nosym: true, gray: !w.owned })}<span class="nm">${esc(w.name)}</span></button>`).join("")}</div>`
      : `<div class="muted small">Nic nie szukasz. W Kolekcji albo na karcie przedmiotu dotknij „Szukam takiego” (maks. ${h.max}).</div>`}
    ${h.hint ? `<div class="small gold" style="margin-top:4px">${ic("sparkle", 12)}${esc(h.hint)}</div>` : ""}
    ${t ? `<div class="item tap" data-ht="${esc(t.key)}" style="margin-top:6px">${itemIcon(t.def_id, t.q, { lvl: t.lvl, ench: t.ench })}<div class="nm"><b>${esc(t.name)}</b><span class="muted small">cel ulepszania · ${t.ok ? `<span class="pos">gotowe do ulepszenia u kowala</span>` : t.missing.length ? "brakuje: " + esc(t.missing.slice(0, 3).join(", ")) + (t.missing.length > 3 ? "…" : "") : esc(t.kind === "max" ? "najwyższy poziom i jakość" : "brakuje monet")}</span></div></div>`
      : `<div class="muted small" style="margin-top:6px">Brak celu ulepszania - łup uzupełnia braki założonego wyposażenia. Cel ustawisz na karcie przedmiotu (także niezałożonego).</div>`}
    ${opts.note ? `<div class="muted small" style="margin-top:4px">${opts.note}</div>` : ""}
    ${RPG.lastReward ? `<div class="btns"><button id="lastrw">${ic("chest", 15)}Ostatnie nagrody z dungeonu</button></div>` : ""}</div>`;
}
function bindHunt(root) {
  root.addEventListener("click", e => {
    const w = e.target.closest("[data-hw]"); if (w) { e.stopPropagation(); return defSheet(w.dataset.hw, null, 0); }
    const t = e.target.closest("[data-ht]"); if (t) { e.stopPropagation(); return itemSheet(t.dataset.ht); }
    if (e.target.closest("#lastrw") && RPG.lastReward) { e.stopPropagation(); return reward(Object.assign({}, RPG.lastReward, { again: true })); }
  });
}

/* ---------------- v3.0 Beta 1.8: ROZBUDOWANY EKRAN NAGRÓD PO DUNGEONIE (specyfikacja wybranych funkcji, rozdz. 9) ----
   Pokazuje JUŻ ZAPISANY wynik (dungeon_finish -> loot): wyposażenie z akcjami (Szczegóły i porównanie, Załóż,
   ulubiony, kłódka), surowce wg rodzaju i jakości („Kowal” - karta wytwarzania o jakość wyżej), rzeczy specjalne,
   jajka i postęp wyklucia. Nic tu nie losuje ani nie wypłaca. Wejście kafelków - krótka kolejka (maks. 8, ok. 0,5 s),
   „Pokaż wszystko” ją pomija; w trybie Wydajność wszystko od razu. */
function lootHtml(L) {
  const tag = (t, cls = "") => `<span class="ltag ${cls}">${esc(t)}</span>`;
  const items = L.items.map((e, i) => `<div class="lcard lappear" style="animation-delay:${Math.min(i, 8) * 60}ms" data-lk="${esc(e.key)}">
      ${itemIcon(e.def_id, e.q, { lvl: e.lvl, ench: e.ench })}
      <div class="grow"><b style="color:${e.qcolor}">${esc(e.name)}</b><div class="small muted">${esc(e.qname)} · poziom 0</div>
        <div>${e.wish ? tag("poszukiwany", "gold") : ""}${e.new_def ? tag("nowy w Kolekcji", "pos") : e.new_q ? tag("nowa jakość w Kolekcji", "pos") : ""}${(e.builds || []).map(b => tag("pasuje do buildu " + b, "gold")).join("")}</div>
        ${e.rows && e.rows.length ? `<div class="small">${enchInline(e.rows)}</div>` : ""}
        <div class="lbtns"><button data-la="info">Szczegóły</button>${e.can_equip ? `<button data-la="eq">Załóż</button>` : ""}
          <button data-la="fav" class="${e.fav ? "on" : ""}">${ic(e.fav ? "star" : "star0", 14)}</button><button data-la="lock" class="${e.lock ? "on" : ""}">${ic("lock", 14)}</button></div></div></div>`).join("");
  const mats = L.mats.map(m => `<div class="row small lmat${m.smith_q ? " tap" : ""}" ${m.smith_q ? `data-lm="${m.smith}" data-lq="${m.smith_q}"` : ""}>${itemIcon(m.def_id, m.q, { nosym: true, cls: "tiny" })}
      <span class="grow">${esc(m.name)} ×${m.n} <span style="color:${m.qcolor}">(${esc(m.qname)})</span>${m.gear ? ` <span class="gold">· do ulepszenia</span>` : ""}${m.new ? ` <span class="pos">· nowe</span>` : ""}</span>${m.smith_q ? `<span class="muted">Kowal ›</span>` : ""}</div>`).join("");
  const spec = L.special.map(m => `<div class="row small">${itemIcon(m.def_id, m.q, { nosym: true, cls: "tiny" })}<span class="grow">${esc(m.name)} ×${m.n} <span style="color:${m.qcolor}">(${esc(m.qname)})</span></span></div>`).join("");
  const eggs = L.eggs.map(e => `<div class="row small tap" data-lk="${esc(e.key)}">${itemIcon(e.def_id, e.q, { cls: "tiny" })}<span class="grow">${esc(e.name)} (${esc(e.qname)}) - cel: ${esc(e.egg.goal)}</span></div>`).join("") +
    L.hatch.map(h => `<div class="row small"><span class="grow">${esc(h.name)} ${["", "I", "II", "III", "IV", "V", "VI"][h.q]}: +${h.n} → ${h.progress}/${h.target}${h.ready ? ` <b class="pos">gotowe do wyklucia!</b>` : ""}</span></div>`).join("");
  const schs = (L.schs || []).map(x => `<div class="row small schline">${ic("book", 16)}<span class="grow">${esc(x.text)}</span></div>`).join("");   // Beta 1.13
  return `<div class="loot">
    ${L.coins || L.crystals ? `<div class="row lcur">${L.coins ? `<span class="coins">${ic("coin", 18)}<b>+${L.coins}</b></span>` : ""}${L.crystals ? `<span class="coins">${ic("crystal", 16)}<b>+${L.crystals}</b></span>` : ""}</div>` : ""}
    ${schs ? `<div class="lsec"><b class="small">SCHEMATY KOWALA</b>${schs}</div>` : ""}
    ${items ? `<div class="lsec"><div class="row"><b class="grow small">WYPOSAŻENIE (${L.items.length})</b>${L.items.length > 3 ? `<button class="ghost small" id="lall">Pokaż wszystko</button>` : ""}</div>${items}</div>` : ""}
    ${mats ? `<div class="lsec"><b class="small">SUROWCE</b>${mats}</div>` : ""}
    ${spec ? `<div class="lsec"><b class="small">SPECJALNE</b>${spec}</div>` : ""}
    ${eggs ? `<div class="lsec"><b class="small">JAJKA I WYKLUWANIE</b>${eggs}</div>` : ""}</div>`;
}
function lootBind(s, L) {
  const box = s.querySelector(".loot");                 // odbiornik na zawartości okna (znika razem z nią)
  if (!box) return;
  box.onclick = e => {
    if (e.target.closest("#lall")) { s.querySelectorAll(".lappear").forEach(x => { x.style.animation = "none"; x.style.opacity = 1; }); return; }
    const m = e.target.closest("[data-lm]");
    if (m) { S.tab = "rpg"; S.rsub = "smith"; RPG.stab = "mat"; render(); return matTargetSheet(m.dataset.lm, +m.dataset.lq); }
    const card = e.target.closest("[data-lk]"); if (!card) return;
    const key = card.dataset.lk, a = e.target.closest("[data-la]");
    const it = L.items.find(x => x.key === key);
    if (!a) return itemSheet(key);
    const act = a.dataset.la;
    if (act === "info") return itemSheet(key);
    if (act === "eq") {
      const r = call("rpg_equip", key, "");
      if (!r.ok) return toast(r.error, 4000);
      FX.play("equip"); a.textContent = "Założone"; a.disabled = true; toast("Założono.");
      if (S.tab === "rpg") RPG.st = null;
      return;
    }
    if (act === "fav" || act === "lock") {
      const v = !(it && it[act]);
      const r = call("rpg_meta_set", key, act, v);
      if (!r.ok) return toast(r.error, 3500);
      if (it) it[act] = v;
      a.classList.toggle("on", v);
      if (act === "fav") a.innerHTML = ic(v ? "star" : "star0", 14);
      FX.play("tap");
      toast(act === "fav" ? (v ? "Dodano do ulubionych." : "Usunięto z ulubionych.") : (v ? "Zablokowano - nie sprzedasz go przypadkiem." : "Odblokowano."));
    }
  };
}

/* ---------------- v3.0 Beta 1.8: REKOMENDATOR ZESTAWU (specyfikacja wybranych funkcji, rozdz. 3) ----------------
   Liczy rdzeń (fitrpg_rpg_builds - prawdziwe statystyki postaci); tu tylko podgląd i założenie po potwierdzeniu. */
const RECO_MODES = [["cp", "Uniwersalny"], ["dmg", "Obrażenia"], ["surv", "Przeżywalność"]];
const slotRow = (name, a, b, extra = "") => `<div class="row small rchg"><span class="rsl">${esc(name)}</span>
  ${a ? itemIcon(a.def_id, a.q, { lvl: a.lvl, ench: a.ench, cls: "tiny" }) : `<span class="muted">—</span>`}<span class="muted">→</span>
  ${b ? itemIcon(b.def_id, b.q, { lvl: b.lvl, ench: b.ench, cls: "tiny" }) : `<span class="muted">pusto</span>`}<span class="grow">${b ? esc(b.name) : ""}${extra}</span></div>`;
function recoSheet(mode) {
  RPG.recoMode = mode;
  sheet(`<h2>${ic("star", 22)}Najlepszy zestaw</h2>
    <div class="seg" id="rmode">${RECO_MODES.map(([k, l]) => `<button data-rm="${k}" class="${k === mode ? "on" : ""}">${l}</button>`).join("")}</div>
    <div id="rbody" class="muted small" style="padding:10px 2px">Szukam najlepszego zestawu spośród Twoich przedmiotów…</div>`, s => {
    $("#rmode", s).onclick = e => { const b = e.target.closest("[data-rm]"); if (b) recoSheet(b.dataset.rm); };
  });
  setTimeout(() => {                                  // najpierw napis „Szukam…”, potem obliczenia
    const r = call("rpg_reco", mode), box = $("#rbody");
    if (!box) return;
    const d = r.best_cp - r.cur_cp;
    box.className = "";
    box.innerHTML = `<div class="card"><div class="row"><span class="grow">Moc bojowa teraz</span><b>${r.cur_cp}</b></div>
        <div class="row"><span class="grow">Z rekomendowanym zestawem</span><b class="${d > 0 ? "pos" : d < 0 ? "neg" : ""}">${r.best_cp} (${d >= 0 ? "+" : "−"}${Math.abs(d)})</b></div>
        ${r.note ? `<div class="muted small">${esc(r.note)}</div>` : ""}</div>
      ${!r.better ? `<div class="card small pos">${ic("check", 14)}Masz już najlepszy zestaw dla tego trybu.</div>` : `
      <div class="card"><b class="small">Zmiany (${r.changes.length})</b>${r.changes.map(c => slotRow(c.slot_name, c.old, c.new, c.locked ? ` <span class="muted">${ic("lock", 11)}zablokowany</span>` : "")).join("")}</div>
      ${r.why.length ? `<div class="card small"><b>Dlaczego?</b>${r.why.map(w => `<div>• ${esc(w)}</div>`).join("")}</div>` : ""}
      ${r.rows.length ? `<details class="card small"><summary><b>Wszystkie różnice statystyk</b></summary>${r.rows.map(x => `<div class="row"><span class="grow">${esc(x.label)}</span><b class="${x.good ? "pos" : "neg"}">${esc(x.text)}</b></div>`).join("")}</details>` : ""}`}
      <div class="muted small">Nic nie zostanie założone bez Twojego potwierdzenia.</div>
      <div class="btns"><button id="r0">Anuluj</button>${r.better ? `<button class="primary" id="r1">Załóż cały zestaw</button>` : ""}</div>`;
    $("#r0").onclick = closeSheet;
    if ($("#r1")) $("#r1").onclick = () => {
      const go = () => {
        const a = call("rpg_reco_apply", JSON.stringify(r.slots));
        if (!a.ok) return toast(a.error, 4500);
        FX.play("equip"); FX.vibrate(20); closeSheet(); toast("Zestaw założony."); rpgAfter();
      };
      const locked = r.changes.filter(c => c.locked).map(c => c.new.name);
      if (locked.length) return confirmSheet("Zablokowane przedmioty", `W zestawie są zablokowane przedmioty: ${locked.join(", ")}.\nKłódka nie zabrania zakładania - założyć cały zestaw?`, "Załóż", go, false);
      go();
    };
  }, 40);
}

/* ---------------- v3.0 Beta 1.8: BUILDY (specyfikacja wybranych funkcji, rozdz. 6) ----------------
   Zapisany build = identyfikatory Twoich przedmiotów (zakładany naraz albo wcale); planowany = definicje z Kolekcji z
   docelową jakością i poziomem. Dane w rpg["builds"] (bez dziennika), logika w fitrpg_rpg_builds.py. */
function nameSheet(title, name, note, max, onOk) {
  sheet(`<h2>${esc(title)}</h2><div class="fields"><div style="grid-column:1/-1"><label for="bn">Nazwa</label><input id="bn" maxlength="${max.name}" value="${esc(name || "")}" autocomplete="off"></div>
    <div style="grid-column:1/-1"><label for="bno">Notatka (opcjonalnie)</label><input id="bno" maxlength="${max.note}" value="${esc(note || "")}" autocomplete="off"></div></div>
    <div class="btns"><button id="b0">Anuluj</button><button class="primary" id="b1">Zapisz</button></div>`, s => {
    $("#bn", s).focus();
    $("#b0", s).onclick = closeSheet;
    $("#b1", s).onclick = () => onOk($("#bn", s).value, $("#bno", s).value);
  });
}
const buildRes = (r, msg) => { if (!r.ok) { toast(r.error, 4000); return false; } FX.play("save"); closeSheet(); if (msg) toast(msg); renderBuilds(); return true; };
function buildCard(b, names) {
  const head = `<div class="row"><b class="grow">${b.fav ? ic("star", 14) : ""}${esc(b.name)}</b><span class="muted small">${b.kind === "saved" ? "zapisany" : "planowany"}</span></div>
    ${b.note ? `<div class="muted small">${esc(b.note)}</div>` : ""}`;
  if (b.kind === "saved") {
    const icons = Object.entries(b.slots).map(([s, x]) => x && x.missing ? `<span class="bmiss" title="${esc(names[s])}">${ic("close", 12)}</span>` : x ? itemIcon(x.def_id, x.q, { lvl: x.lvl, ench: x.ench, cls: "tiny" }) : "").join("");
    return `<div class="card buildc" data-b="${b.id}">${head}
      <div class="small">Moc bojowa <b>${b.cp}</b>${b.worn ? ` · <span class="pos">założony</span>` : ""}${b.pet ? ` · pet: ${esc(b.pet)}` : ""}</div>
      <div class="bicons">${icons}</div>
      ${b.missing.length ? `<div class="small neg">Brakuje: ${esc(b.missing.join(", "))}</div>` : ""}
      <div class="btns"><button class="primary" data-bx="equip">Załóż</button><button data-bx="resave">Zapisz obecny</button><button data-bx="edit">Zmień</button><button data-bx="del">Usuń</button></div></div>`;
  }
  const rows = Object.entries(b.slots).map(([s, p]) => `<div class="row small bslot tap" data-bs="${s}"><span class="rsl">${esc(names[s])}</span>
      ${p ? `${itemIcon(p.def_id, p.q, { lvl: p.lvl, cls: "tiny", gray: !p.have })}<span class="grow">${esc(p.name)} <span style="color:${p.tq.qcolor}">${p.tq.qsym}</span> +${p.lvl}
        <span class="muted blk">${p.done ? `<span class="pos">${ic("check", 11)}masz (${["", "I", "II", "III", "IV", "V", "VI"][p.have_q]} +${p.have_lvl})</span>` : p.have ? `masz ${["", "I", "II", "III", "IV", "V", "VI"][p.have_q]} +${p.have_lvl}${p.cost ? ` · do celu: ${monet(p.cost.coins)}${p.cost.uranit ? `, Uranit ×${p.cost.uranit}` : ""}, ${esc(p.cost.mats.slice(0, 2).join(", "))}${p.cost.mats.length > 2 ? "…" : ""}` : ""}` : p.discovered ? "jeszcze nie masz" : "jeszcze nieodkryty"}</span></span>`
        : `<span class="grow muted">wybierz…</span>`}</div>`).join("");
  return `<div class="card buildc" data-b="${b.id}">${head}
    <div class="small">Szacunek (bez zaklęć): Moc bojowa <b>${b.cp_est}</b> · zebrane ${b.done}/${b.total}</div>
    <div class="bplan">${rows}</div>
    <div class="btns"><button data-bx="edit">Zmień</button><button data-bx="del">Usuń</button></div></div>`;
}
function renderBuilds() {
  const x = RPG.builds = call("rpg_builds"), max = { name: x.name_max, note: x.note_max };
  main().innerHTML = rpgNav() + `<div class="card"><h3>${ic("star", 15)}BUILDY</h3>
    <div class="muted small">Zapisany build to Twoje przedmioty (i aktywny pet) - zakładasz je jednym dotknięciem. Planowany build to cel z Kolekcji z docelową jakością i poziomem: pokazuje, co już masz i ile kosztują ulepszenia. Najwyżej ${x.max} buildów. Obecna Moc bojowa: <b>${x.cur_cp}</b>.</div>
    <div class="btns"><button class="primary" id="bsave">Zapisz obecny ekwipunek</button><button id="bplan">Nowy planowany</button></div></div>
    ${x.builds.map(b => buildCard(b, x.slot_names)).join("") || `<div class="card muted small">Nie masz jeszcze buildów.</div>`}`;
  main().onclick = e => {
    if (e.target.closest("#bsave")) return nameSheet("Zapisz obecny ekwipunek", "", "", max, (n, no) => buildRes(call("rpg_build_save", n, no, ""), "Build zapisany."));
    if (e.target.closest("#bplan")) return nameSheet("Nowy planowany build", "", "", max, (n, no) => buildRes(call("rpg_build_plan_new", n, no), "Dotknij slotu, żeby wybrać przedmiot."));
    const card = e.target.closest("[data-b]"); if (!card) return;
    const b = RPG.builds.builds.find(y => y.id === card.dataset.b);
    const slot = e.target.closest("[data-bs]");
    if (slot) return planSlotSheet(b, slot.dataset.bs);
    const act = e.target.closest("[data-bx]"); if (!act) return;
    const a = act.dataset.bx;
    if (a === "edit") return nameSheet("Zmień build", b.name, b.note, max, (n, no) => buildRes(call("rpg_build_edit", b.id, n, no, null)));
    if (a === "del") return confirmSheet("Usunąć build?", `„${b.name}” - przedmioty zostają w ekwipunku, znika tylko zapis buildu.`, "Usuń", () => buildRes(call("rpg_build_delete", b.id), "Build usunięty."));
    if (a === "resave") return confirmSheet("Zapisać obecny ekwipunek?", `Build „${b.name}” zostanie nadpisany tym, co masz teraz założone.`, "Zapisz", () => buildRes(call("rpg_build_save", b.name, b.note, b.id), "Build zapisany."), false);
    if (a === "equip") {
      const done = r => { if (!r.ok) return toast(r.error, 4000); FX.play("equip"); FX.vibrate(20); toast("Build założony."); renderBuilds(); };
      const r = call("rpg_build_equip", b.id, false);
      if (!r.ok && r.missing) return confirmSheet("Brakuje przedmiotów", `Nie masz już: ${r.missing.join(", ")}.\nZałożyć tylko dostępne części? (Domyślnie nic się nie zmienia.)`, "Załóż dostępne", () => done(call("rpg_build_equip", b.id, true)), false);
      done(r);
    }
  };
}
function planSlotSheet(b, slot) {
  const cur = b.slots[slot] || null;
  let sel = cur ? cur.def_id : "", q = cur ? cur.q : 1, lvl = cur ? cur.lvl : 0, text = "";
  sheet(`<h2>${esc(RPG.builds.slot_names[slot])} - planowany przedmiot</h2>
    <input id="pq" type="search" placeholder="Szukaj w Kolekcji…">
    <div class="list" id="pl" style="max-height:38vh;overflow:auto"></div>
    <div class="small" style="margin-top:8px"><b>Docelowa jakość</b></div><div class="chips" id="pqq">${[1, 2, 3, 4, 5, 6].map(k => `<button class="chip ${k === q ? "on" : ""}" data-q="${k}">${["", "I", "II", "III", "IV", "V", "VI"][k]}</button>`).join("")}</div>
    <div class="setrow"><div class="row"><span class="grow">Docelowy poziom</span><b id="plv">${lvl}</b></div><input type="range" id="plr" min="0" max="10" value="${lvl}" style="--v:${lvl * 10}%"></div>
    <div class="btns"><button id="p0">Anuluj</button>${cur ? `<button id="pc">Wyczyść slot</button>` : ""}<button class="primary" id="p1">Ustaw</button></div>`, s => {
    const fill = () => {
      const r = call("rpg_build_defs", slot, text);
      rpgIcons(r.items.map(x => x.def_id));
      $("#pl", s).innerHTML = r.items.map(x => `<div class="item tap${x.def_id === sel ? " on" : ""}" data-d="${x.def_id}">${itemIcon(x.def_id, q, { nosym: true, gray: !x.found, cls: "tiny" })}
        <div class="nm"><b>${esc(x.name)}</b><span class="muted small">${esc(x.head)}${x.found ? "" : " · nieodkryty"}${x.legacy ? " · archiwalny" : ""}</span></div></div>`).join("") || `<div class="item muted">Brak pasujących przedmiotów.</div>`;
    };
    fill();
    let t = 0;
    $("#pq", s).oninput = e => { text = e.target.value; clearTimeout(t); t = setTimeout(fill, 150); };
    $("#pl", s).onclick = e => { const d = e.target.closest("[data-d]"); if (d) { sel = d.dataset.d; fill(); } };
    $("#pqq", s).onclick = e => { const c = e.target.closest("[data-q]"); if (!c) return; q = +c.dataset.q; $("#pqq", s).querySelectorAll("[data-q]").forEach(x => x.classList.toggle("on", x === c)); };
    const r = $("#plr", s);
    r.oninput = () => { lvl = +r.value; $("#plv", s).textContent = r.value; r.style.setProperty("--v", lvl * 10 + "%"); };
    $("#p0", s).onclick = closeSheet;
    if ($("#pc", s)) $("#pc", s).onclick = () => buildRes(call("rpg_build_slot", b.id, slot, "", 1, 0));
    $("#p1", s).onclick = () => { if (!sel) return toast("Wybierz przedmiot z listy."); buildRes(call("rpg_build_slot", b.id, slot, sel, q, lvl)); };
  });
}

/* ---------------- KOLEKCJA (rozdz. 17) - siatka z wirtualizacją: w DOM tylko widoczne wiersze ---------------- */
function renderCollection() {
  const c = call("rpg_collection"), f = RPG.col, sm = c.summary;
  main().innerHTML = rpgNav() + `<div class="card">
    <div class="row"><b class="grow">Odkryto ${sm.defs_found} z ${sm.defs} przedmiotów</b><b class="gold">${sm.pct}%</b></div>
    <div class="muted small">Jakości: ${sm.q_found} z ${sm.q} · przedmiot w kolorze = zdobyty w danej jakości, w szarości - jeszcze nie</div>
    ${sm.cats.map(x => `<div class="row small" style="margin-top:4px"><span class="grow">${esc(x.name)}</span><span class="muted">${x.q_found}/${x.q}</span></div><div class="pbar thin"><i style="width:${x.q ? 100 * x.q_found / x.q : 0}%"></i></div>`).join("")}
    <input id="cq" type="search" placeholder="Szukaj w kolekcji…" value="${esc(f.text)}" style="margin-top:8px">
    <div class="chips" id="cchips">${colChips()}</div></div>
    ${colMilestones()}
    <div class="vgrid" id="cgrid"></div>`;
  /* v3.0 Beta 1.7: wspólna wirtualizacja (vlist) - wcześniej własne odbiorniki przewijania tej strony */
  const cell = (x, i, pos) => {
    const best = x.found.length ? Math.max(...x.found) : x.qs[0];
    return `<button class="ccell" data-def="${x.id}" style="${pos}">${itemIcon(x.id, best, { gray: !x.found.length, nosym: true })}
        ${x.wish ? `<i class="cwish">${ic("star", 14)}</i>` : ""}<span class="nm">${esc(x.name)}${x.legacy ? ` <span class="muted">(arch.)</span>` : ""}</span><span class="qdots">${x.qs.map(q => `<i class="${x.found.includes(q) ? "on" : ""}" style="--qc:${S.rq[q]}"></i>`).join("")}</span></button>`;
  };
  const L = vlist($("#cgrid"), { colW: 96, rowH: 136, cell, icons: x => x.id,
    empty: `<div class="muted small" style="padding:14px">Brak przedmiotów dla tych filtrów.</div>` });
  const filt = reset => {
    const ws = words(f.text);
    L.set(vArr(c.items.filter(x => (!f.cat || x.cat === f.cat) && (!f.only || x.found.length) && ws.every(w => norm(x.name).includes(w)))), reset);
  };
  const chips = () => { $("#cchips").innerHTML = colChips(); };
  $("#cq").oninput = e => { f.text = e.target.value; filt(true); };
  main().onclick = e => {
    if (e.target.closest("#cmsgo")) return customSheet();
    const cc = e.target.closest("[data-cc]");
    if (cc) { f.cat = cc.dataset.cc; chips(); return filt(true); }
    if (e.target.closest("#conly")) { f.only = !f.only; chips(); return filt(true); }
    const d = e.target.closest("[data-def]");
    if (d) return d.dataset.def.startsWith("pet_") ? petDefSheet(d.dataset.def.slice(4), null, 0) : defSheet(d.dataset.def, null, 0);
  };
  filt(false);
}
/* v3.0 Beta 1.9 (P2, rozdz. 12): kamienie milowe Kolekcji (z odkryć, bez zdarzeń) - nagrody wyłącznie kosmetyczne */
function colMilestones() {
  const m = call("rpg_col_milestones"), done = m.items.filter(x => x.done).length;
  return `<details class="card" id="cms"><summary><b>${ic("star", 15)}Nagrody Kolekcji</b> <span class="muted small">${done}/${m.items.length} · tylko wygląd</span></summary>
    ${m.items.map(x => `<div class="row small cms"><span class="grow">${x.done ? `<span class="pos">${ic("check", 13)}</span>` : ic("lock", 12)} ${esc(x.name)}<span class="muted blk">${esc(x.reward)}</span></span><b class="${x.done ? "pos" : "muted"}">${x.have}/${x.need}</b></div>`).join("")}
    <div class="muted small">Postęp liczy się z odkryć (przedmiot zdobyty choć raz - sprzedaż go nie zabiera). Nagrody nie dają statystyk, monet ani przedmiotów.</div>
    <div class="btns"><button id="cmsgo">${ic("brush", 15)}Wygląd postaci</button></div></details>`;
}
const colChips = () => { const f = RPG.col; return [...INV_CATS, ["pet", "Pety"]].map(([k, l]) => `<button class="chip ${f.cat === k ? "on" : ""}" data-cc="${k}">${l}</button>`).join("") +
  `<button class="chip ${f.only ? "on" : ""}" id="conly">Tylko odkryte</button>`; };
/* Karta w kolekcji: dowolny z 66 stanów (jakość x poziom) bez posiadania przedmiotu - wartości liczy rdzeń. */
function defSheet(id, q, lvl) {
  const x = call("rpg_def", id, q || 0, lvl || 0);
  rpgIcons([id]);
  const gray = !x.found.includes(x.q);
  sheet(`<div class="ihead">${itemIcon(id, x.q, { gray, lvl: x.lvl, cls: "big" })}<div class="grow"><h2 style="color:${x.qcolor}">${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b>${x.equip ? ` · poziom ${x.lvl}/10 · mnożnik ×${x.m}` : ""}</div>
      <div class="muted small">${esc(x.head)}${gray ? " · jeszcze nie zdobyty w tej jakości" : ""}</div></div></div>
    ${x.legacy ? `<div class="card small archive">${ic("lock", 13)}${x.alias ? esc(x.alias) : "Archiwalny przedmiot - nie wypada już z łupu, skrzyń ani u handlarza. Zdobyte egzemplarze możesz nosić, ulepszać, zaklinać i sprzedać."}</div>` : ""}
    ${x.craft ? `<div class="small ${x.craft.unlocked ? "pos" : "muted"}">${ic(x.craft.unlocked ? "hammer" : "lock", 13)}${x.craft.ok ? "Receptura odblokowana - możesz wytworzyć u kowala (jakość I)" : esc(x.craft.why || "")}</div>` : ""}
    ${x.can_wish || (x.craft && x.craft.ok) ? `<div class="btns">${x.can_wish ? `<button id="dws" class="${x.wish ? "" : "primary"}">${ic(x.wish ? "star" : "star0", 15)}${x.wish ? "Już nie szukam" : "Szukam takiego"}</button>` : ""}${x.craft && x.craft.ok ? `<button id="dcr">${ic("hammer", 15)}Wytwórz u kowala</button>` : ""}</div>` : ""}
    <div class="chips">${x.qualities.map(qq => `<button class="chip ${qq === x.q ? "on" : ""}" data-q="${qq}" style="--qc:${S.rq[qq]}"><i class="qdot" style="background:${S.rq[qq]}"></i>${["", "I", "II", "III", "IV", "V", "VI"][qq]}</button>`).join("")}</div>
    ${x.equip ? `<div class="setrow"><div class="row"><span class="grow">Poziom</span><b id="dl">${x.lvl}</b></div><input type="range" id="dlv" min="0" max="10" step="1" value="${x.lvl}" style="--v:${x.lvl * 10}%"></div>` : ""}
    ${x.lines ? `<div class="card">${x.lines.map(l => `<div class="small ${l.t === "base" ? "" : l.neg ? "neg" : "pos"}">${esc(l.text)}</div>`).join("")}</div>` : ""}
    ${x.set ? `<div class="card rset"><b>${esc(x.set.name)}</b> <span class="muted small">(zbroja ${esc(x.set.arch.toLowerCase())})</span>${x.set.tiers.map(t => `<div class="small">${t.n}/5: ${esc(t.text)}</div>`).join("")}${x.set.flaw ? `<div class="small neg">Wada (od 2/5): ${esc(x.set.flaw)}</div>` : ""}<div class="muted small">Części: ${esc(x.set.pieces.join(", "))}</div></div>` : ""}
    <div class="lore small">${esc(x.desc)}</div>
    <div class="muted small">Wartość u handlarza: ${monet(x.value)}${x.equip ? "" : " za sztukę"}</div>
    ${x.upgrade ? `<details class="card"><summary class="small"><b>${esc(x.upgrade.kind)}</b> - koszt u kowala</summary><div class="small">${esc(x.upgrade.mats.join(", "))} · ${monet(x.upgrade.coins)}</div><div class="muted small">Receptura: ${esc(x.recipe.join(", "))}</div></details>` : ""}
    ${x.pool && x.pool.length ? `<details class="card"><summary class="small"><b>Możliwe zaklęcia</b> (zakresy dla tej jakości)</summary>${x.pool.map(t => `<div class="small">${esc(t)}</div>`).join("")}</details>` : ""}
    <div class="btns"><button id="dx">Zamknij</button></div>`, s => {
    $("#dx", s).onclick = closeSheet;
    if ($("#dcr", s)) $("#dcr", s).onclick = () => { closeSheet(); S.tab = "rpg"; S.rsub = "smith"; RPG.stab = "craft"; render(); craftSheet(id); };
    if ($("#dws", s)) $("#dws", s).onclick = () => huntWish(id, () => {
      if (S.tab === "rpg" && (S.rsub === "collection" || S.rsub === "dungeons")) render();   // gwiazdka / karta poszukiwanych
      defSheet(id, x.q, x.lvl || 0);
    });
    s.querySelectorAll("[data-q]").forEach(b => (b.onclick = () => defSheet(id, +b.dataset.q, x.lvl || 0)));
    const r = $("#dlv", s);
    if (r) { r.oninput = () => { $("#dl", s).textContent = r.value; r.style.setProperty("--v", r.value * 10 + "%"); }; r.onchange = () => defSheet(id, x.q, +r.value); }
  });
}

/* ---------------- HANDLARZ (rozdz. 10.6-10.7) ---------------- */
const mSeg = t => `<div class="seg"><button data-mt="buy" class="${t === "buy" ? "on" : ""}">Kup</button><button data-mt="sell" class="${t === "sell" ? "on" : ""}">Sprzedaj</button><button data-mt="chest" class="${t === "chest" ? "on" : ""}">${ic("chest", 15)}Skrzynie</button></div>`;
/* v3.0 Beta 1.7: stały szkielet Handlarza - przełączenie Kup / Sprzedaj, zakup i sprzedaż odświeżają tylko saldo i
   panel; lista sprzedaży wirtualizowana (porcje z Pythona - rpg_list("sell")). */
const mTop = m => `<span class="coins">${ic("coin", 20)}<b>${m.coins}</b> ${monetW(m.coins)}</span><span class="muted small">nowe towary za ${esc(m.reset)}</span>`;
/* v3.0 Beta 1.8 (rozdz. 8): filtry kategorii, sortowanie i ręczne zaznaczanie (jak przy usuwaniu zdjęć) - zaznaczenie
   po kluczach przetrwa przewijanie, filtr i sortowanie; sprzedaż zaznaczonych jednym zdarzeniem (wszystko albo nic,
   kwotę liczy rdzeń). Stos zaznacza się w całości. */
const SELL_CATS = [["", "Wszystko"], ["equip", "Wyposażenie"], ["material", "Surowce"], ["treasure", "Skarby"], ["special", "Specjalne"]];
const SELL_SORTS = [["value_desc", "Cena: od najwyższej"], ["value_asc", "Cena: od najniższej"], ["q", "Jakość: od najwyższej"], ["name", "Nazwa A-Z"], ["n", "Liczba w stosie"]];
const SELL = { cat: "", sort: localStorage.getItem(FITRPG_NS + "msort") || "value_desc", on: false, sel: new Map() };
const sellRow = (e, i, pos) => { const on = SELL.sel.has(e.key); return `<div class="item tap vrow${i % 2 ? " odd" : ""}${on ? " sel" : ""}" data-se="${esc(e.key)}" style="${pos}">${SELL.on ? `<span class="selbox${on ? " on" : ""}">${on ? ic("check", 14) : ""}</span>` : ""}${itemIcon(e.def_id, e.q, { n: e.n, lvl: e.lvl })}
      <div class="nm"><b>${e.lock ? ic("lock", 12) : ""}${e.fav ? ic("star", 12) : ""}${esc(e.name)}</b><span class="muted small">${esc(e.qname)}${e.n > 1 ? ` · ×${e.n}` : ""}${e.equipped ? " · założone" : ""}${e.lock ? " · zablokowany" : ""}</span></div>
      <b class="gold" style="flex:none">${e.value}${e.n > 1 ? "/szt." : ""}</b></div>`; };
function selBar() {
  const bar = $("#selbar"); if (!bar) return;
  let n = 0, sum = 0;
  SELL.sel.forEach(x => { n += 1; sum += x.value * (x.n || 1); });
  bar.hidden = !SELL.on;
  bar.innerHTML = `<span class="grow">Zaznaczono <b>${n}</b> ${plW(n, "pozycję", "pozycje", "pozycji")} · <b class="gold">${monet(sum)}</b></span>
    <button id="sb0">Anuluj</button><button class="primary" id="sb1" ${n ? "" : "disabled"}>Sprzedaj zaznaczone</button>`;
}
function sellReload(reset) {
  if (RPG.sellL) RPG.sellL.set(RPG.sellSrc = vPy("sell", { cat: SELL.cat, sort: SELL.sort }), reset);
}
function sellSelected() {
  const entries = [...SELL.sel.entries()].map(([key, x]) => ({ key, n: x.n || 1 }));
  const p = call("rpg_sell_batch_plan", JSON.stringify(entries));
  if (!p.ok) return toast(p.error, 4500);
  const token = smithToken();
  confirmSheet("Sprzedać zaznaczone?", `${p.n} ${plW(p.n, "pozycja", "pozycje", "pozycji")} za ${monet(p.total)}.\nSprzedaż blokuje cofnięcie wpisów, z których pochodzą te nagrody.`, "Sprzedaj", () => {
    const r = call("rpg_sell_batch", JSON.stringify(entries), token);
    if (!r.ok) return toast(r.error, 4500);
    FX.play("coin"); FX.vibrate(20); toast(r.text, 3000);
    SELL.sel.clear(); SELL.on = false;
    merchantRefresh(false);
  }, false);
}
function merchantPanel(m, keep) {
  const box = $("#mpanel");
  if (RPG.mtab === "buy") {
    box.innerHTML = `<div class="rgrid offers">${m.offers.map(o => `<button class="rcell offer${o.bought ? " sold" : ""}" data-of="${o.id}">${itemIcon(o.def_id, o.q, { n: o.n })}
      <span class="nm">${esc(o.name)}</span>${o.missing ? `<span class="eqm tgt">do celu</span>` : ""}<span class="price${o.can || o.bought ? "" : " neg"}">${o.bought ? "kupione" : `${ic("coin", 13)}${o.price}`}</span></button>`).join("")}</div>
    <div class="muted small" style="padding:6px">Towary zmieniają się codziennie o północy. Cena zakupu to ok. 2-3 razy wartość sprzedaży. „Do celu” - składnik, którego brakuje Twojemu celowi ulepszania.</div>`;
  } else if (keep && RPG.sellL && box.contains(RPG.sellL.box)) {
    sellReload(false);
    selBar();
  } else {
    box.innerHTML = `<div class="chips" id="msc">${SELL_CATS.map(([k, l]) => `<button class="chip ${SELL.cat === k ? "on" : ""}" data-mc="${k}">${l}</button>`).join("")}</div>
    <div class="row msrow"><select id="msort" aria-label="Sortowanie">${SELL_SORTS.map(([k, l]) => `<option value="${k}" ${SELL.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select>
      <button id="msel" class="${SELL.on ? "on" : ""}">${ic("check", 14)}${SELL.on ? "Zaznaczanie włączone" : "Zaznacz"}</button></div>
    <div class="list vlist" id="msell"></div>
    <div class="selbar" id="selbar" hidden></div>
    <div class="muted small" style="padding:6px">Dotknij pozycji, żeby ją sprzedać, albo „Zaznacz”, żeby wybrać kilka i sprzedać je razem. Zablokowanych (kłódka) i założonych przedmiotów nie da się sprzedać. Sprzedaż przedmiotu albo surowca z nagrody blokuje cofnięcie wpisu, z którego pochodzi.</div>`;
    RPG.sellL = vlist($("#msell"), { cols: 1, rowH: 64, cell: sellRow, icons: e => e.def_id, empty: `<div class="item muted">Nie masz nic do sprzedania w tej kategorii.</div>` });
    sellReload(false);
    selBar();
    $("#msort").onchange = e => { SELL.sort = e.target.value; localStorage.setItem(FITRPG_NS + "msort", SELL.sort); sellReload(true); };
  }
  animWatch(box);
}
function merchantRefresh(keep) {
  if (!$("#mpanel")) return render();
  const m = RPG.merch = call("rpg_merchant");
  $("#mtop").innerHTML = mTop(m);
  merchantPanel(m, keep);
}
function renderMerchant() {
  if (RPG.mtab === "chest") return renderChests();
  const m = RPG.merch = call("rpg_merchant");
  main().innerHTML = rpgNav() + `
  <div class="rtop" id="mtop">${mTop(m)}</div>
  <div id="mseg">${mSeg(RPG.mtab)}</div>
  <div id="mpanel"></div>`;
  merchantPanel(m);
  main().onclick = e => {
    const m = RPG.merch;
    const t = e.target.closest("[data-mt]");
    if (t) {
      RPG.mtab = t.dataset.mt;
      if (RPG.mtab === "chest") return renderMerchant();
      $("#mseg").innerHTML = mSeg(RPG.mtab);
      return merchantPanel(m);
    }
    const of = e.target.closest("[data-of]");
    if (of) {
      const o = m.offers.find(x => x.id === of.dataset.of);
      if (o.bought) return toast("Ten towar został już kupiony.");
      if (!o.can) return toast(`Brakuje monet: masz ${m.coins}, potrzeba ${o.price}.`, 3500);
      return confirmSheet("Kupić?", `${o.name}${o.n > 1 ? " ×" + o.n : ""} (${o.qname})\nCena: ${monet(o.price)}\nPo zakupie zostanie: ${monet(m.coins - o.price)}`, "Kup", () => {
        const r = call("rpg_buy", o.id);
        if (!r.ok) return toast(r.error, 4000);
        FX.play("coin"); FX.vibrate(20); toast(r.text, 3000); merchantRefresh();
      }, false);
    }
    const mc = e.target.closest("[data-mc]");
    if (mc) { SELL.cat = mc.dataset.mc; $("#msc").querySelectorAll("[data-mc]").forEach(x => x.classList.toggle("on", x === mc)); return sellReload(true); }
    if (e.target.closest("#msel")) { SELL.on = !SELL.on; if (!SELL.on) SELL.sel.clear(); const b = $("#msel"); b.classList.toggle("on", SELL.on); b.innerHTML = `${ic("check", 14)}${SELL.on ? "Zaznaczanie włączone" : "Zaznacz"}`; RPG.sellL.last = ""; RPG.sellL.gen++; RPG.sellL.draw(); return selBar(); }
    if (e.target.closest("#sb0")) { SELL.sel.clear(); SELL.on = false; return merchantPanel(RPG.merch); }
    if (e.target.closest("#sb1")) return sellSelected();
    const se = e.target.closest("[data-se]");
    if (se && RPG.sellSrc) {
      const x = RPG.sellSrc.find(se.dataset.se);
      if (!SELL.on) return sellSheet(x);
      if (SELL.sel.has(x.key)) SELL.sel.delete(x.key);
      else if (x.lock) return toast("Ten przedmiot jest zablokowany (kłódka) - nie można go sprzedać.", 3000);
      else if (x.equipped) return toast("Przedmiot jest założony - najpierw go zdejmij.", 3000);
      else SELL.sel.set(x.key, { n: x.n || 1, value: x.value });
      FX.play("tap");
      RPG.sellL.last = ""; RPG.sellL.gen++; RPG.sellL.draw();
      return selBar();
    }
  };
}function sellSheet(e) {
  const special = e.cat === "special" || e.def_id === "mat_URANIT";
  const max = e.n || 1;
  sheet(`<div class="ihead">${itemIcon(e.def_id, e.q, { n: e.n, lvl: e.lvl, cls: "big" })}<div class="grow"><h2 style="color:${e.qcolor}">${esc(e.name)}</h2><div class="small">${esc(e.qname)}${max > 1 ? ` · masz ${max} szt.` : ""}</div></div></div>
    ${max > 1 ? `<div class="setrow"><div class="row"><span class="grow">Ile sprzedać</span><b id="sn">${max}</b></div><input type="range" id="snr" min="1" max="${max}" value="${max}" style="--v:100%"></div>` : ""}
    <div class="card"><div class="row"><span class="grow">Otrzymasz</span><b class="gold" id="stot">${monet(e.value * max)}</b></div></div>
    ${special ? `<div class="small lockwhy">${ic("lock", 14)}Uwaga: sprzedajesz ${esc(e.name)} (${max > 1 ? "wybrana liczba sztuk" : "1 szt."}). ${e.def_id === "special_EGG" ? "Sprzedane jajko nie wykluje peta." : e.def_id === "mat_URANIT" ? "Uranit będzie potrzebny kowalowi do podnoszenia jakości." : "Esencje i zwoje będą potrzebne zaklinaczowi."}</div>` : ""}
    <div class="muted small">Sprzedaż blokuje cofnięcie wpisu, z którego pochodzi ta nagroda.</div>
    ${e.lock ? `<div class="small lockwhy">${ic("lock", 14)}Przedmiot jest zablokowany - odblokuj go na karcie przedmiotu, jeśli naprawdę chcesz go sprzedać.</div>` : ""}
    <div class="btns"><button id="s0">Anuluj</button><button class="primary" id="s1" ${e.lock ? "disabled" : ""}>${e.equipped ? "Zdejmij i sprzedaj" : "Sprzedaj"}</button></div>`, s => {
    const r = $("#snr", s);
    const n = () => (r ? +r.value : 1);
    if (r) r.oninput = () => { $("#sn", s).textContent = r.value; $("#stot", s).textContent = monet(e.value * n()); r.style.setProperty("--v", (100 * (n() - 1) / Math.max(1, max - 1)) + "%"); };
    $("#s0", s).onclick = closeSheet;
    $("#s1", s).onclick = () => {
      const res = call("rpg_sell", e.key, n(), !!e.equipped);
      if (!res.ok) return toast(res.error, 4000);
      FX.play("coin"); FX.vibrate(20); closeSheet(); toast(res.text); merchantRefresh(true);   // Beta 1.7: saldo i lista
    };
  });
}

/* ---------------- KRYSZTAŁY I SKRZYNIE (v3.0 Beta 1.3, rozdz. 15) ----------------
   Naliczanie kryształów, ceny i zawartość skrzyń liczy rdzeń (fitrpg_rpg_chests.py) - tu wyświetlanie, potwierdzenie
   i animacja. Zakup od razu zużywa kryształy; otwarcie to osobna czynność: najpierw zapis wyniku, dopiero potem
   animacja (zamknięcie aplikacji w trakcie nie zmienia wyniku - skrzynia jest już otwarta, zawartość w ekwipunku). */
const crysW = n => plW(n, "kryształ", "kryształy", "kryształów");
function renderChests() {
  const c = call("rpg_chests"), s = c.status;
  rpgIcons(["special_CHEST"]);
  const today = s.got_today ? `<span class="pos">Dzisiaj kryształy już są (+${s.per_day}).</span>`
    : !s.mult_ok ? `Premia za regularność dzisiaj: <b>${esc(s.mult)}</b> (seria ${s.n} ${plW(s.n, "dzień", "dni", "dni")}). Kryształy dostaniesz, gdy premia dojdzie do ×1.20 - jeszcze ${s.missing} ${plW(s.missing, "dzień treningowy", "dni treningowe", "dni treningowych")} w serii.`
    : s.xp_today >= s.xp_need ? `Premia ×1.20 i dzień treningowy - kryształy pojawią się po zapisaniu ćwiczenia.`
    : `Premia za regularność: <b class="pos">${esc(s.mult)}</b>. Zrób dzisiaj jeszcze <b>${Math.ceil(s.xp_need - s.xp_today)} XP</b> z ćwiczeń (dzień treningowy = ${s.xp_need} XP), a dostaniesz <b>+${s.per_day}</b> ${crysW(s.per_day)}.`;
  const conf = c.conflicts.map(x => `<div class="card small lockwhy">${ic("info", 14)}Po połączeniu danych z drugim telefonem: ${esc(x.text)}
      <div class="btns"><button data-cack="${esc(x.id)}">Rozumiem</button></div></div>`).join("");
  main().innerHTML = rpgNav() + `
  <div class="rtop"><span class="coins">${ic("crystal", 20)}<b class="crysv">${c.crystals}</b> ${crysW(c.crystals)}</span><span class="coins">${ic("coin", 18)}<b>${c.coins}</b></span></div>
  ${mSeg("chest")}${conf}
  <div class="card small crysinfo">${ic("crystal", 16)}<b>Kryształy za regularność</b> - ${s.per_day} za każdy dzień treningowy (min. ${s.xp_need} XP z ćwiczeń) przy pełnej premii za regularność ×1.20, raz dziennie. Nie da się ich kupić.
    <div style="margin-top:6px">${today}</div></div>
  ${c.owned.length ? `<div class="card"><h3>TWOJE SKRZYNIE (${c.owned.length})</h3><div class="list">${c.owned.map(e => `<div class="item tap" data-co="${esc(e.key)}">${itemIcon(e.def_id, e.q)}
      <div class="nm"><b style="color:${e.qcolor}">${esc(e.name)}</b><span class="muted small blk">${esc(e.qsym)} · ${esc(e.qname)}${e.dev ? " · tryb developerski" : ""}</span></div><button class="primary small-btn" data-co="${esc(e.key)}">Otwórz</button></div>`).join("")}</div></div>` : ""}
  <div class="rgrid offers chests">${c.shop.map(o => `<button class="rcell offer" data-cb="${o.q}">${itemIcon("special_CHEST", o.q)}
      <span class="nm" style="color:${o.qcolor}">${esc(o.name)}</span><span class="price${o.can ? " crys" : " neg"}">${ic("crystal", 13)}${o.price}</span></button>`).join("")}</div>
  <div class="muted small" style="padding:6px">Każda skrzynia zawiera na pewno surowce dokładnie swojej jakości (od 2-4 szt. w Pospolitej do 5-8 w Elitarnej) i z szansą 50% jeden przedmiot wyposażenia tej jakości (poziom 0, 5% na zaklęcie). Bez esencji, jajek i petów. Kupioną skrzynię otwierasz osobno - możesz ją zachować na później.</div>
  ${s.recent.length ? `<details class="card small pool"><summary>Ostatnie kryształy (${s.recent.length})</summary>${s.recent.map(r => `<div class="row"><span class="grow">${esc(r.day)} · ${Math.round(r.xp || 0)} XP · premia ×${(r.mult || 1.2).toFixed(2)}</span><b>+${r.n}</b>${r.spent ? `<span class="muted" style="margin-left:6px">wydane</span>` : ""}</div>`).join("")}
    <div class="muted" style="margin-top:4px">Kryształy wydane na skrzynię blokują cofnięcie wpisów, bez których dzień nie dawałby kryształów.</div></details>` : ""}`;
  main().onclick = e => {
    const t = e.target.closest("[data-mt]");
    if (t) { RPG.mtab = t.dataset.mt; return renderMerchant(); }
    const a = e.target.closest("[data-cack]");
    if (a) { call("rpg_chest_ack", a.dataset.cack); return renderChests(); }
    const op = e.target.closest("[data-co]");
    if (op) return op.tagName === "BUTTON" ? chestOpen(op.dataset.co) : itemSheet(op.dataset.co);
    const b = e.target.closest("[data-cb]");
    if (b) return chestBuy(c.shop.find(o => o.q === +b.dataset.cb), c.crystals);
  };
  betaInfo("rpg_chests", "Kryształy i skrzynie");
}
function chestBuy(o, have) {
  if (!o.can) return toast(`Brakuje kryształów: masz ${have}, potrzeba ${o.price}.`, 3500);
  const token = smithToken();
  confirmSheet("Kupić skrzynię?", `${o.name} (${o.qname})\nCena: ${o.price} ${crysW(o.price)}\nPo zakupie zostanie: ${have - o.price} ${crysW(have - o.price)}\n\nZawartość: ${o.mats} szt. surowców jakości ${o.qsym} i ${o.equip}% szans na przedmiot wyposażenia.`, "Kup", async () => {
    S.saveFailed = false;
    const r = call("rpg_chest_buy", o.q, token);
    if (!r.ok) return toast(r.error, 4500);
    try { await S.saving; } catch (e) { S.saveFailed = true; }
    if (S.saveFailed) { call("rpg_chest_rollback", r.id); return infoSheet("Nie udało się zapisać", "Zakup został anulowany - kryształy nie zostały zużyte."); }
    FX.play("crystal"); FX.vibrate(20); renderChests();
    sheet(`<h2>${ic("chest", 22)}Kupiono skrzynię</h2><div class="ihead">${itemIcon("special_CHEST", r.q, { cls: "big" })}<div class="grow"><b style="color:${r.qcolor}">${esc(r.name)}</b>
      <div class="muted small">Zostało ${r.crystals} ${crysW(r.crystals)}. Skrzynia czeka w ekwipunku - otwórz ją teraz albo później.</div></div></div>
      <div class="btns"><button id="k0">Później</button><button class="primary" id="k1">${ic("chest", 15)}Otwórz teraz</button></div>`, s2 => {
      $("#k0", s2).onclick = () => { closeSheet(); renderChests(); };
      $("#k1", s2).onclick = () => chestOpen(r.key);
    });
  }, false);
}
async function chestOpen(iid) {
  if (RPG.opening) return;                             // podwójne dotknięcie w trakcie - nic
  RPG.opening = true;
  try {
    S.saveFailed = false;
    const r = call("rpg_chest_open", iid);
    if (!r.ok) return toast(r.error, 4000);
    try { await S.saving; } catch (e) { S.saveFailed = true; }
    if (S.saveFailed) { call("rpg_chest_rollback", r.id); return infoSheet("Nie udało się zapisać", "Otwarcie zostało anulowane - skrzynia jest nadal zamknięta."); }
    rpgSync();                                         // Beta 1.10: ekwipunek pod oknem od razu aktualny
    rpgIcons([...r.mats.map(m => m.def_id), ...r.items.map(x => x.def_id)]);
    chestAnim(r.q, () => chestDone(r));
  } finally { RPG.opening = false; }
}
/* Skrzynia potrząsa się, wieko się unosi, wybucha blask (ok. 1,5 s). Bez „Animacji RPG” - wynik od razu. */
function chestAnim(q, then) {
  if (!smithAnimOK()) { FX.play("chestOpen"); return then(); }
  sheet(`<div class="chestanim" aria-label="Otwieranie skrzyni" style="--qc:${(S.rq || {})[q] || "#f6bd47"}"><svg viewBox="0 0 200 170" aria-hidden="true">
      <g class="rays">${Array.from({ length: 10 }, (_, i) => `<polygon points="100,96 ${(100 + 95 * Math.cos(i * Math.PI / 5)).toFixed(1)},${(96 + 95 * Math.sin(i * Math.PI / 5)).toFixed(1)} ${(100 + 95 * Math.cos(i * Math.PI / 5 + .18)).toFixed(1)},${(96 + 95 * Math.sin(i * Math.PI / 5 + .18)).toFixed(1)}" fill="var(--qc)" opacity=".35"/>`).join("")}</g>
      <g class="box">${lowPoly([[[38, 92, 162, 92, 157, 150, 43, 150], "#8a5a32"], [[38, 92, 162, 92, 162, 103, 38, 103], "#d6a845"],
                             [[56, 92, 68, 92, 68, 150, 56, 150], "#c79a3c"], [[132, 92, 144, 92, 144, 150, 132, 150], "#c79a3c"]])}
        <g class="lid">${lowPoly([[[38, 92, 46, 62, 154, 62, 162, 92], "#a8703e"], [[56, 62, 68, 62, 68, 92, 56, 92], "#c79a3c"], [[132, 62, 144, 62, 144, 92, 132, 92], "#c79a3c"],
                                 [[88, 82, 112, 82, 112, 104, 88, 104], "#f2c230"]])}</g></g>
    </svg><div class="muted small">Otwieranie…</div></div>`);
  const svg = $("#sheet .chestanim svg");
  [120, 380, 640].forEach(t => setTimeout(() => { FX.play("knock"); FX.vibrate(15); }, t));
  setTimeout(() => {
    FX.play("chestOpen"); FX.vibrate([20, 30, 40]);
    if (svg) { const b = svg.getBoundingClientRect(); FX.burst("chest", { x: b.left + b.width / 2, y: b.top + b.height * .5, color: (S.rq || {})[q] }); }
  }, 950);
  setTimeout(then, 1550);
}
function chestDone(r) {
  const anim = smithAnimOK(), d0 = 120, step = 260;
  const rows = [...r.items.map(x => ({ x, it: true })), ...r.mats.map(x => ({ x }))];
  const html = rows.map(({ x, it }, i) => `<div class="item lootrow${anim ? " lappear" : ""}${it ? " tap" : ""}" ${it ? `data-lk="${esc(x.key)}"` : ""} style="animation-delay:${d0 + i * step}ms">${itemIcon(x.def_id, x.q, { n: x.n, ench: x.ench })}
      <div class="nm"><b style="color:${x.qcolor}">${esc(x.name)}${x.n > 1 ? ` ×${x.n}` : ""}</b><span class="muted small blk">${it ? `${esc(x.head)} · poziom 0` : "Surowiec"} · ${esc(x.qname)}</span>${it && x.rows.length ? `<div class="ench-list">${enchRows(x.rows)}</div>` : ""}</div>${it ? `<span class="muted">›</span>` : ""}</div>`).join("");
  sheet(`<h2>${ic("chest", 22)}${esc(r.name)} - otwarta!</h2>
    ${r.items.length ? `<div class="small pos" style="margin-bottom:4px">${ic("sparkle", 13)}W skrzyni był przedmiot wyposażenia!</div>` : ""}
    <div class="list">${html}</div>
    <div class="btns"><button id="o0">Zamknij</button><button class="primary" id="o1">${ic("chest", 15)}Skrzynie</button></div>`, s => {
    $("#o0", s).onclick = closeSheet;                  // Beta 1.10: widok odświeżony już przy otwarciu (rpgSync)
    $("#o1", s).onclick = () => { closeSheet(); S.rsub = "merchant"; RPG.mtab = "chest"; render(); };
    s.querySelectorAll("[data-lk]").forEach(b => (b.onclick = () => itemSheet(b.dataset.lk)));
  });
  if (anim) rows.forEach(({ it }, i) => setTimeout(() => FX.play(it ? "loot" : "coin"), d0 + i * step));
  else FX.play(r.items.length ? "loot" : "coin");
}

/* ---------------- KOWAL (v3.0 Beta 1.1, rozdz. 12) ----------------
   Wzory i koszty liczy rdzeń (fitrpg_rpg_blacksmith.py) - tu tylko wyświetlanie, potwierdzenie i animacja.
   Każda czynność: podgląd (składniki masz / potrzeba, „przed / po”) → potwierdzenie → zapis → dopiero po
   potwierdzonym zapisie animacja kuźni i wynik (rozdz. 22.8). Nieudany zapis wycofuje ulepszenie. */
const smithAnimOK = () => FX.enabled() && FX.rpgMode() !== "perf";   // Beta 1.7: tryb „Wydajność” = wynik od razu
const smithToken = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
/* v3.0 Beta 1.7: lista wyposażenia wirtualizowana (porcje z Pythona - rpg_list("smith")), przełączenie
   Wyposażenie / Surowce odświeża tylko panel pod przełącznikiem. */
const smithEqRow = (e, i, pos) => `<div class="item tap vrow${i % 2 ? " odd" : ""}" data-up="${esc(e.key)}" style="${pos}">${itemIcon(e.def_id, e.q, { lvl: e.lvl, ench: e.ench })}
      <div class="nm"><b>${esc(e.name)}</b><span class="muted small blk">${esc(e.qname)} · poziom ${e.lvl}${e.equipped ? " · założone" : ""}${e.target ? ` · <span class="gold">cel ulepszania</span>` : ""}${e.legacy ? " · archiwalny" : ""}</span>
      <span class="small blk ${e.max ? "muted" : e.can ? "pos" : "muted"}">${esc(e.action)}${e.max ? "" : e.can ? " · gotowe" : " · brakuje składników"}</span></div><span class="muted">›</span></div>`;
/* v3.0 Beta 1.8 (rozdz. 7): wyszukiwarka nad każdą zakładką Kowala i proste filtry; Surowce - jeden wiersz na rodzaj
   (ilości I-VI razem z archiwalnymi), jakość DOCELOWĄ wybiera się w karcie. Wyszukiwanie nie woła rpg_smith od nowa. */
const SMITH_F = [["", "Wszystkie"], ["ready", "Gotowe"], ["eq", "Założone"], ["uneq", "Niezałożone"]];
const QSYM = ["", "I", "II", "III", "IV", "V", "VI"];
const matRow = e => `<div class="item tap" data-mq="${e.def_id}">${itemIcon(e.def_id, Math.max(1, e.best ? e.best - 1 : (e.counts.findIndex(n => n > 0) + 1) || 1), { nosym: true })}
      <div class="nm"><b>${esc(e.name)}</b><span class="muted small blk mcount">${e.counts.map((n, i) => `<span class="${n ? "" : "z"}" style="--qc:${S.rq[i + 1]}">${QSYM[i + 1]}:${n}</span>`).join(" ")}${e.alias ? ` · w tym ${e.alias} archiwalnych` : ""}</span>
      <span class="small blk ${e.best ? "pos" : "muted"}">${e.best ? `można wytworzyć jakość ${QSYM[e.best]}` : "brakuje surowca na przemianę"}</span></div><span class="muted">›</span></div>`;
/* v3.0 Beta 1.9 (P2): Wytwarzanie i Rozkładanie - listy wirtualizowane (rpg_list("craft") / rpg_list("dism")) */
const CRAFT_C = [["", "Wszystko"], ["weapon", "Broń"], ["armor", "Zbroje"], ["offhand", "Lewa ręka"], ["jewelry", "Biżuteria"]];
const DISM_F = [["free", "Do rozłożenia"], ["", "Wszystkie"]];
const DISM_S = [["", "Domyślnie"], ["name", "Nazwa"], ["q", "Jakość"], ["value_desc", "Wartość"]];
const craftRow = (e, i, pos) => `<div class="item tap vrow${i % 2 ? " odd" : ""}" data-cr="${esc(e.def_id)}" style="${pos}">${itemIcon(e.def_id, 1)}
      <div class="nm"><b>${esc(e.name)}</b><span class="small blk ${e.can ? "pos" : "muted"}">${e.can ? "możesz wytworzyć" : "brakuje składników"} · ${monet(e.coins)}</span></div><span class="muted">›</span></div>`;
const dismRow = (e, i, pos) => `<div class="item tap vrow${i % 2 ? " odd" : ""}" data-dz="${esc(e.key)}" style="${pos}">${itemIcon(e.def_id, e.q, { lvl: e.lvl, ench: e.ench })}
      <div class="nm"><b>${e.lock ? `<span class="lockin">${ic("lock", 12)}</span>` : ""}${esc(e.name)}</b><span class="muted small blk">${esc(e.qname)} · poziom ${e.lvl}${e.equipped ? " · założone" : ""}</span>
      <span class="small blk ${e.equipped || e.lock ? "muted" : "pos"}">${e.equipped ? "założony - zdejmij, żeby rozłożyć" : e.lock ? "zablokowany (kłódka)" : `odzyskasz ${e.dm_n} szt. surowców`}</span></div><span class="muted">›</span></div>`;
function smithPanel(k) {
  const seg = RPG.stab || "eq", box = $("#spanel"), f = RPG.sf = RPG.sf || { text: "", f: "", mtext: "" };
  ["ctext", "ccat", "dtext", "ds"].forEach(x => { if (f[x] === undefined) f[x] = ""; });
  if (f.df === undefined) f.df = "free";              // rozkładanie: domyślnie tylko niezałożone i bez kłódki
  if (seg === "eq") {
    box.innerHTML = huntCard() + `<input id="sq" type="search" placeholder="Szukaj: nazwa albo typ (miecz, hełm, pierścień…)" value="${esc(f.text)}">
    <div class="chips" id="sfc">${SMITH_F.map(([v, l]) => `<button class="chip ${f.f === v ? "on" : ""}" data-sf="${v}">${l}</button>`).join("")}</div>
    <div class="list vlist" id="seq"></div>
    <div class="muted small" style="padding:6px">Poziom 0-10: materiały z receptury w jakości przedmiotu + monety. Od poziomu 10: wyższa jakość za materiały następnej jakości, Uranit i monety (poziom wraca do 0, statystyki i tak rosną). Zaklęcia zostają. Archiwalne surowce zastępują swoje aktywne odpowiedniki.</div>`;
    bindHunt($("#hunt"));
    const L = vlist($("#seq"), { cols: 1, rowH: 74, cell: smithEqRow, icons: e => e.def_id,
      empty: `<div class="item muted">Brak wyposażenia dla tych filtrów. Wyposażenie zdobywasz w dungeonach albo kupisz u handlarza.</div>` });
    const load = reset => L.set(vPy("smith", { text: f.text, f: f.f }), reset);
    load(false);
    let t = 0;
    $("#sq").oninput = e => { f.text = e.target.value; clearTimeout(t); t = setTimeout(() => load(true), 120); };
    $("#sfc").onclick = e => { const c = e.target.closest("[data-sf]"); if (!c) return; e.stopPropagation(); f.f = c.dataset.sf; $("#sfc").querySelectorAll("[data-sf]").forEach(x => x.classList.toggle("on", x === c)); load(true); };
  } else if (seg === "craft") {                       // v3.0 Beta 1.9 (P2): wytwarzanie z odblokowanych receptur
    betaInfo("rpg_craft", "Wytwarzanie i rozkładanie u kowala");
    const ch = () => CRAFT_C.map(([v, l]) => `<button class="chip ${f.ccat === v ? "on" : ""}" data-cc3="${v}">${l}</button>`).join("") +
      `<button class="chip ${f.cready ? "on" : ""}" data-cc3="!">Możesz wytworzyć</button>`;
    const sv = call("rpg_schematics");                // Beta 1.13 (F7): schematy - wiedza, nie przedmiot
    box.innerHTML = `<div class="card schcard"><div class="row"><b class="grow">${ic("book", 16)}Schematy zestawu startowego: ${sv.pool_known}/${sv.pool_n}</b><button class="ghost small" id="schall">Poznane schematy ›</button></div>
      <div class="bar"><i style="width:${Math.round(100 * sv.pool_known / Math.max(1, sv.pool_n))}%"></i></div>
      <div class="small">${sv.pool.map(x => `<span class="ltag ${x.known ? "pos" : ""}">${x.known ? "✓ " : ""}${esc(x.name)}</span>`).join(" ")}</div>
      <div class="muted small" style="margin-top:4px">Schemat to wiedza zapisana w profilu, nie przedmiot - poznajesz go treningami, zadaniami i dungeonami (maks. 1 dziennie). Pozwala wytworzyć przedmiot w jakości pospolitej (I), poziom 0, bez zaklęć - bez wcześniejszego zdobycia egzemplarza.</div></div>
    <input id="scq" type="search" placeholder="Szukaj receptury: nazwa albo typ (miecz, hełm…)" value="${esc(f.ctext)}">
    <div class="chips" id="scc">${ch()}</div>
    <div class="list vlist" id="scl"></div>
    <div class="muted small" style="padding:6px">Recepturę odblokowuje poznany schemat albo zdobycie przedmiotu choć raz (w dowolnej jakości) - sprzedaż ani rozłożenie jej nie zamyka. Wytworzony przedmiot ma zawsze jakość I, poziom 0 i nie ma zaklęć - rozwijasz go potem u kowala jak każdy inny. Koszt: surowce jakości I z receptury (archiwalne odpowiedniki też się liczą) i monety. Bez XP.</div>`;
    $("#schall").onclick = () => schematicsSheet(sv);
    const L = vlist($("#scl"), { cols: 1, rowH: 66, cell: craftRow, icons: e => e.def_id,
      empty: `<div class="item muted">Brak odblokowanych receptur dla tych filtrów. Nie znasz jeszcze schematu - wykonuj treningi, zadania i dungeony, aby zdobywać wiedzę.</div>` });
    const load = reset => L.set(vPy("craft", { text: f.ctext, cat: f.ccat, f: f.cready ? "ready" : "" }), reset);
    load(false);
    let t = 0;
    $("#scq").oninput = e => { f.ctext = e.target.value; clearTimeout(t); t = setTimeout(() => load(true), 120); };
    $("#scc").onclick = e => {
      const c = e.target.closest("[data-cc3]"); if (!c) return; e.stopPropagation();
      if (c.dataset.cc3 === "!") f.cready = !f.cready; else f.ccat = c.dataset.cc3;
      $("#scc").innerHTML = ch(); load(true);
    };
  } else if (seg === "dism") {                        // v3.0 Beta 1.9 (P2): rozkładanie wybranych egzemplarzy
    betaInfo("rpg_craft", "Wytwarzanie i rozkładanie u kowala");
    const ch = () => DISM_F.map(([v, l]) => `<button class="chip ${f.df === v ? "on" : ""}" data-df="${v}">${l}</button>`).join("") +
      DISM_S.map(([v, l]) => `<button class="chip ${f.ds === v ? "on" : ""}" data-ds="${v}">${l}</button>`).join("");
    box.innerHTML = `<input id="sdq" type="search" placeholder="Szukaj: nazwa albo typ…" value="${esc(f.dtext)}">
    <div class="chips" id="sdc">${ch()}</div>
    <div class="list vlist" id="sdl"></div>
    <div class="muted small" style="padding:6px">Rozłożenie odzyskuje część surowców z receptury przedmiotu (30% głównych i 20% pomocniczego z kosztu wytworzenia, w jakości przedmiotu, zaokrąglone w dół). Poziom i zaklęcia nic nie dodają; bez monet, Uranitu i esencji. Założonych i zablokowanych (kłódka) przedmiotów nie da się rozłożyć. Każdy przedmiot wybierasz sam.</div>`;
    const L = vlist($("#sdl"), { cols: 1, rowH: 74, cell: dismRow, icons: e => e.def_id,
      empty: `<div class="item muted">Brak wyposażenia dla tych filtrów.</div>` });
    const load = reset => L.set(vPy("dism", { text: f.dtext, f: f.df, sort: f.ds }), reset);
    load(false);
    let t = 0;
    $("#sdq").oninput = e => { f.dtext = e.target.value; clearTimeout(t); t = setTimeout(() => load(true), 120); };
    $("#sdc").onclick = e => {
      const a = e.target.closest("[data-df]"), b = e.target.closest("[data-ds]"); if (!a && !b) return; e.stopPropagation();
      if (a) f.df = a.dataset.df; else f.ds = b.dataset.ds;
      $("#sdc").innerHTML = ch(); load(true);
    };
  } else {
    box.innerHTML = `<input id="smq" type="search" placeholder="Szukaj surowca (także dawne nazwy)…" value="${esc(f.mtext)}">
    <div class="list" id="smats"></div>
    <div class="muted small" style="padding:6px">Dotknij surowca i wybierz jakość, którą chcesz WYTWORZYĆ (II-VI) - kowal sam weźmie surowiec o jakość niżej: 3 sztuki jakości I (4 dla II, 5 dla III…) + 20 monet × jakość wejściowa = 1 sztuka - bez Uranitu. Archiwalne surowce liczą się do swojego aktywnego odpowiednika. Uranitu nie da się ulepszać.</div>`;
    const fill = () => {
      const ws = words(f.mtext);
      $("#smats").innerHTML = k.mats.filter(e => ws.every(w => e.search.includes(w))).map(matRow).join("") || `<div class="item muted">Brak surowców dla tej frazy.</div>`;
    };
    fill();
    $("#smq").oninput = e => { f.mtext = e.target.value; fill(); };
  }
  animWatch(box);
}
/* karta „Wytwórz jakość” (rozdz. 7.2): jakość docelowa II-VI; wejście i koszt liczy rdzeń (rpg_smith_material_target) */
function matTargetSheet(def, tq, k = 1) {
  RPG.mtq = RPG.mtq || {};
  tq = tq || RPG.mtq[def] || 2;
  RPG.mtq[def] = tq;                                   // ostatnio wybrana jakość docelowa (tylko w pamięci)
  const x = call("rpg_smith_material_target", def, tq, k);
  rpgIcons([x.def_id, "mat_URANIT"]);
  const token = smithToken(), max = Math.max(1, x.kmax);
  sheet(`<div class="ihead">${itemIcon(x.def_id, tq, { cls: "big" })}<div class="grow"><h2>${esc(x.name)}</h2>
      <div class="small muted mcount">Masz: ${x.counts.map((n, i) => `<span class="${n ? "" : "z"}" style="--qc:${S.rq[i + 1]}">${QSYM[i + 1]}:${n}</span>`).join(" ")}</div></div></div>
    <div class="small"><b>Wytwórz jakość</b></div>
    <div class="chips" id="mtq">${[2, 3, 4, 5, 6].map(q => `<button class="chip ${q === tq ? "on" : ""}" data-tq="${q}" style="--qc:${S.rq[q]}"><i class="qdot" style="background:${S.rq[q]}"></i>${QSYM[q]}</button>`).join("")}</div>
    <div class="small">${x.src.qsym} · ${esc(x.src.qname)} → <b style="color:${x.dst.qcolor}">${x.dst.qsym} · ${esc(x.dst.qname)}</b>${x.per ? ` · ${x.per.n} szt. jakości ${x.src.qsym} + ${monet(x.per.coins)} = 1 szt.` : ""}</div>
    ${max > 1 ? `<div class="setrow"><div class="row"><span class="grow">Ile przemian</span><b id="mk">${x.k}</b></div><input type="range" id="mkr" min="1" max="${max}" value="${x.k}" style="--v:${100 * (x.k - 1) / Math.max(1, max - 1)}%"></div>` : ""}
    ${x.per ? `<div class="card"><div class="small muted" style="margin-bottom:2px">Składniki (masz / potrzeba)</div>${smithLines(x.lines, x.coins, x.coins_have, x.coins_ok)}
      <div class="row small" style="margin-top:6px"><span class="grow">Otrzymasz</span><b style="color:${x.dst.qcolor}">${x.k} × ${esc(x.name)} (${esc(x.dst.qname)})</b></div></div>` : ""}
    ${!x.can ? `<div class="small neg" style="margin-top:6px">${esc(x.why || x.error || "")}</div>` : ""}
    <div class="btns"><button id="m0">Zamknij</button><button class="primary" id="m1" ${x.can ? "" : "disabled"}>${ic("hammer", 15)}Przemień</button></div>`, s => {
    $("#m0", s).onclick = closeSheet;
    $("#mtq", s).onclick = e => { const c = e.target.closest("[data-tq]"); if (c) matTargetSheet(def, +c.dataset.tq, 1); };
    const r = $("#mkr", s);
    if (r) r.onchange = () => matTargetSheet(def, tq, +r.value);
    if (r) r.oninput = () => { $("#mk", s).textContent = r.value; r.style.setProperty("--v", (100 * (r.value - 1) / Math.max(1, max - 1)) + "%"); };
    $("#m1", s).onclick = () => {
      if (!x.can) return;
      confirmSheet("Przemienić?", `${x.lines.map(l => `• ${l.name} (${l.qname}) ×${l.need}`).join("\n")}\n• ${monet(x.coins)}\n\nOtrzymasz: ${x.k} × ${x.name} (${x.dst.qname})`, "Przemień", () =>
        smithRun(() => call("rpg_smith_material_target_do", def, tq, x.k, token), res => {
          sheet(`<h2>${ic("hammer", 22)}Gotowe!</h2><div class="ihead">${itemIcon(res.def_id, res.q, { n: res.n, cls: "big upq" })}<div class="grow"><b>${esc(res.name)}</b>
            <div class="small"><b style="color:${res.qcolor}">${res.qsym} · ${esc(res.qname)}</b> · otrzymano ${res.n} szt.</div></div></div>
            <div class="btns"><button id="g1">Dalej</button><button class="primary" id="g0">Zamknij</button></div>`, s2 => {
            $("#g0", s2).onclick = closeSheet;
            $("#g1", s2).onclick = () => matTargetSheet(def, tq, 1);
          });
        }), false);
    };
  });
}function renderSmith() {
  const k = RPG.smith = call("rpg_smith"), seg = RPG.stab || "eq";
  const conf = k.conflicts.map(c => `<div class="card small lockwhy">${ic("info", 14)}Po połączeniu danych z drugim telefonem: ${esc(c.text)}
      <div class="btns"><button data-ack="${esc(c.id)}">Rozumiem</button><button data-sk="eq">Pokaż kowala</button></div></div>`).join("");
  main().innerHTML = rpgNav() + `
  <div class="rtop"><span class="coins">${ic("coin", 20)}<b>${k.coins}</b> ${monetW(k.coins)}</span>
    <span class="coins">${itemIcon("mat_URANIT", 3, { nosym: true, cls: "tiny" })}<b class="uran">${k.uranit}</b> Uranit</span></div>
  ${conf}
  <div class="seg seg4" id="sseg">${[["eq", "Ulepszanie"], ["mat", "Surowce"], ["craft", "Wytwórz"], ["dism", "Rozłóż"]].map(([v, l]) => `<button data-sk="${v}" class="${seg === v ? "on" : ""}">${l}</button>`).join("")}</div>
  <div id="spanel"></div>`;
  smithPanel(k);
  main().onclick = e => {
    const sk = e.target.closest("[data-sk]");
    if (sk) {
      RPG.stab = sk.dataset.sk;
      $("#sseg").querySelectorAll("[data-sk]").forEach(b => b.classList.toggle("on", b.dataset.sk === RPG.stab));
      return smithPanel(RPG.smith);
    }
    const ack = e.target.closest("[data-ack]");
    if (ack) { call("rpg_smith_ack", ack.dataset.ack); return renderSmith(); }
    const up = e.target.closest("[data-up]");
    if (up) return smithSheet(up.dataset.up);
    const um = e.target.closest("[data-um]");
    if (um) return smithMatSheet(um.dataset.um, 1);
    const mq = e.target.closest("[data-mq]");               // Beta 1.8: wybór jakości docelowej
    if (mq) return matTargetSheet(mq.dataset.mq);
    const cr = e.target.closest("[data-cr]");               // Beta 1.9: wytwarzanie
    if (cr) return craftSheet(cr.dataset.cr);
    const dz = e.target.closest("[data-dz]");               // Beta 1.9: rozkładanie
    if (dz) return dismSheet(dz.dataset.dz);
  };
}
/* ---------------- v3.0 Beta 1.9 (P2): WYTWARZANIE I ROZKŁADANIE (specyfikacja wybranych funkcji, rozdz. 5, 10) ----------------
   Koszt, zwrot i wszystkie warunki liczy rdzeń (fitrpg_rpg_craft.py); tu podgląd → potwierdzenie → zapis → animacja kuźni.
   Nieudany zapis wycofuje czynność (smithRun → rpg_smith_rollback). */
/* Beta 1.13 (F7): lista schematów - znane / nieznane / możliwe do wytworzenia */
function schematicsSheet(sv) {
  let flt = "known";
  const draw = s => {
    const rows = sv.rows.filter(r => flt === "known" ? r.known : flt === "unknown" ? !r.known : r.can);
    $("#schl", s).innerHTML = rows.map(r => `<div class="item ${r.known ? "tap" : "muted"}" data-sd="${esc(r.def_id)}"><div class="nm"><b>${esc(r.name)}</b><span class="small muted">${esc(r.head)}${r.starter ? " · zestaw startowy" : ""}</span></div><span class="small ${r.can ? "pos" : ""}" style="flex:none">${r.can ? "możesz wytworzyć" : r.known ? "znany" : "nieznany"}</span></div>`).join("") ||
      `<div class="item muted">${flt === "unknown" ? "Znasz już wszystkie schematy." : "Brak schematów dla tego filtra."}</div>`;
    s.querySelectorAll("[data-sf2]").forEach(b => b.classList.toggle("on", b.dataset.sf2 === flt));
  };
  sheet(`<h2>${ic("book", 22)}Poznane schematy</h2>
    <div class="chips">${[["known", "Znane"], ["unknown", "Nieznane"], ["can", "Możliwe do wytworzenia"]].map(([v, l]) => `<button class="chip" data-sf2="${v}">${l}</button>`).join("")}</div>
    <div class="list" id="schl" style="max-height:52vh;overflow:auto"></div>
    <div class="muted small" style="margin-top:6px">Przy przedmiocie bez schematu: „Nie znasz jeszcze schematu. Wykonuj treningi, zadania i dungeony, aby zdobywać wiedzę.” Schematów nie ma w ekwipunku - nie da się ich sprzedać ani wymienić.</div>
    <div class="btns"><button class="primary" id="sch0">Zamknij</button></div>`, s => {
    draw(s);
    s.querySelectorAll("[data-sf2]").forEach(b => (b.onclick = () => { flt = b.dataset.sf2; draw(s); }));
    $("#schl", s).onclick = e => { const it = e.target.closest("[data-sd]"); if (it && !it.classList.contains("muted")) { closeSheet(); craftSheet(it.dataset.sd); } };
    $("#sch0", s).onclick = closeSheet;
  });
}
function craftSheet(def) {
  const x = call("rpg_craft_plan", def);
  if (!x.ok) return toast(x.why || x.error, 4000);
  rpgIcons([x.def_id, ...x.lines.map(l => l.def_id)]);
  const token = smithToken();
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.out.q, { cls: "big" })}<div class="grow"><h2>${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.out.qcolor}">${x.out.qsym} · ${esc(x.out.qname)}</b> · poziom 0 · bez zaklęć</div><div class="muted small">${esc(x.head)}</div></div></div>
    <div class="card"><b>${ic("hammer", 16)}Wytwarzanie</b><div class="small muted" style="margin:6px 0 2px">Składniki (masz / potrzeba)</div>${smithLines(x.lines, x.coins, x.coins_have, x.coins_ok)}</div>
    ${x.rows.length ? `<details class="card"><summary class="small"><b>Statystyki wytworzonego przedmiotu</b></summary>${x.rows.map(l => `<div class="small ${l.t === "base" ? "" : l.neg ? "neg" : "pos"}">${esc(l.text)}</div>`).join("")}</details>` : ""}
    ${x.dup ? `<div class="small gold">${ic("info", 14)} Masz już ${x.dup} ${x.dup === 1 ? "taki przedmiot" : "takie przedmioty"} - wytworzysz kolejny egzemplarz (np. do innego buildu).</div>` : ""}
    <div class="muted small">Wytwarzanie zużywa surowce i monety i blokuje cofnięcie wpisów, z których pochodzą. Nie daje XP.</div>
    ${!x.can ? `<div class="small neg" style="margin-top:6px">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="c0">Zamknij</button><button class="primary" id="c1" ${x.can ? "" : "disabled"}>${ic("hammer", 15)}Wytwórz</button></div>`, s => {
    $("#c0", s).onclick = closeSheet;
    $("#c1", s).onclick = () => {
      if (!x.can) return;
      confirmSheet("Wytworzyć?", `${x.name} (${x.out.qname}, poziom 0)\n\nZużyjesz:\n${x.lines.map(l => `• ${l.name} (${l.qname}) ×${l.need}`).join("\n")}\n• ${monet(x.coins)}`, "Wytwórz", () =>
        smithRun(() => call("rpg_craft_do", def, token), craftDone), false);
    };
  });
}
function craftDone(r) {
  sheet(`<h2>${ic("hammer", 22)}Wytworzono!</h2>
    <div class="ihead">${itemIcon(r.def_id, r.q, { cls: "big upq" })}<div class="grow"><b style="color:${r.qcolor}">${esc(r.name)}</b>
      <div class="small"><b style="color:${r.qcolor}">${r.qsym} · ${esc(r.qname)}</b> · poziom 0</div><div class="small muted">Przedmiot jest w ekwipunku.</div></div></div>
    <div class="btns"><button id="w0">Zamknij</button><button id="w2">Pokaż</button><button class="primary" id="w1">${ic("hammer", 15)}Ulepsz</button></div>`, s => {
    $("#w0", s).onclick = closeSheet;
    $("#w2", s).onclick = () => itemSheet(r.iid);
    $("#w1", s).onclick = () => smithSheet(r.iid);
  });
  FX.vibrate([20, 40, 20]);
}
function dismSheet(iid) {
  const x = call("rpg_dismantle_plan", iid);
  if (!x.ok) return toast(x.error, 4500);
  rpgIcons([x.def_id, ...x.out.map(o => o.def_id)]);
  const token = smithToken();
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.q, { lvl: x.lvl, ench: x.ench, cls: "big" })}<div class="grow"><h2 style="color:${x.qcolor}">${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> · poziom ${x.lvl}</div><div class="muted small">${esc(x.head)}</div></div></div>
    <div class="card"><b>${ic("hammer", 16)}Odzyskasz</b>${x.out.map(o => `<div class="row small sline">${itemIcon(o.def_id, o.q, { nosym: true, cls: "tiny" })}<span class="grow">${esc(o.name)} <span style="color:${o.qcolor}">${o.qsym}</span></span><b>×${o.n}</b></div>`).join("")}</div>
    <div class="muted small">Przedmiot zniknie na zawsze. ${x.lvl || x.ench ? "Poziom i zaklęcia nic nie dodają (bez esencji i zwojów). " : ""}Dla porównania: u handlarza dostałbyś ${monet(x.value)}. Rozłożenie blokuje cofnięcie wpisu, z którego masz ten przedmiot.</div>
    <div class="btns"><button id="z0">Zamknij</button><button class="primary" id="z1">${ic("hammer", 15)}Rozłóż</button></div>`, s => {
    $("#z0", s).onclick = closeSheet;
    $("#z1", s).onclick = () => confirmSheet("Rozłożyć przedmiot?", `${x.name} (${x.qname}, poziom ${x.lvl}) zniknie na zawsze.\n\nOdzyskasz:\n${x.out.map(o => `• ${o.name} (${o.qname}) ×${o.n}`).join("\n")}`, "Rozłóż",
      () => smithRun(() => call("rpg_dismantle_do", iid, token), dismDone));
  });
}
function dismDone(r) {
  sheet(`<h2>${ic("hammer", 22)}Rozłożono</h2>
    <div class="list">${r.out.map(o => `<div class="item">${itemIcon(o.def_id, o.q, { nosym: true })}<div class="nm"><b style="color:${o.qcolor}">${esc(o.name)} ×${o.n}</b><span class="muted small blk">${esc(o.qname)}</span></div></div>`).join("")}</div>
    <div class="btns"><button class="primary" id="z9">Dalej</button></div>`, s => { $("#z9", s).onclick = closeSheet; });
  FX.play("coin");
}function smithLines(lines, coins, coinsHave, coinsOk) {
  return lines.map(l => `<div class="row small sline ${l.ok ? "" : "miss"}">${itemIcon(l.def_id, l.q, { nosym: true, cls: "tiny" })}
      <span class="grow">${esc(l.name)} <span style="color:${l.qcolor}">${l.qsym}</span>${l.alias ? ` <span class="muted">(w tym ${l.alias} archiwalnych)</span>` : ""}</span><b>${l.have} / ${l.need}</b></div>`).join("") +
    `<div class="row small sline ${coinsOk ? "" : "miss"}"><span class="tinyc">${ic("coin", 18)}</span><span class="grow">Monety</span><b>${coinsHave} / ${coins}</b></div>`;
}
function smithSheet(iid) {
  const x = call("rpg_smith_item", iid);
  if (!x.ok) return toast(x.error, 4000);
  rpgIcons([x.def_id, ...x.lines.map(l => l.def_id)]);
  const token = smithToken();
  const rows = x.rows.map(r => `<div class="row small"><span class="grow">${esc(r.label)}</span><span class="muted">${esc(r.before)}</span><span style="flex:none;padding:0 6px">→</span><b class="${r.up ? "pos" : "neg"}">${esc(r.after)}</b></div>`).join("");
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.q, { lvl: x.frm[1], cls: "big" })}<div class="grow"><h2 style="color:${x.qcolor}">${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> · poziom ${x.frm[1]}/10</div><div class="muted small">${esc(x.head)}</div></div></div>
    <div class="card"><b>${ic("hammer", 16)}${esc(x.label)}</b>
      ${x.kind === "max" ? `<div class="muted small" style="margin-top:6px">${esc(x.why)}</div>` : `
      <div class="small muted" style="margin:6px 0 2px">Składniki (masz / potrzeba)</div>${smithLines(x.lines, x.coins, x.coins_have, x.coins_ok)}`}</div>
    ${rows ? `<div class="card"><b class="small">Przed → po</b>${rows}${x.ench ? `<div class="muted small" style="margin-top:4px">Zaklęcia (${x.ench}) zostają bez zmian.</div>` : ""}</div>` : ""}
    ${x.kind === "quality" ? `<div class="muted small">Po podniesieniu jakości poziom wraca do 0 - nowa jakość na poziomie 0 jest i tak mocniejsza niż poprzednia na poziomie 10.</div>` : ""}
    ${x.kind !== "max" ? `<div class="muted small" style="margin-top:6px">Ulepszenie zużywa składniki i blokuje cofnięcie wpisów, z których pochodzą - także wpisu, z którego masz ten przedmiot.</div>` : ""}
    ${!x.can && x.kind !== "max" ? `<div class="small neg" style="margin-top:6px">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="u0">Zamknij</button>${x.kind !== "max" ? `<button class="primary" id="u1" ${x.can ? "" : "disabled"}>${ic("hammer", 15)}Ulepsz</button>` : ""}</div>`, s => {
    $("#u0", s).onclick = closeSheet;
    const b = $("#u1", s);
    if (b) b.onclick = () => {
      if (!x.can) return;
      const use = x.lines.map(l => `• ${l.name} (${l.qname}) ×${l.need}`).join("\n");
      confirmSheet("Ulepszyć?", `${x.name}: ${x.label}\n\nZużyjesz:\n${use}\n• ${monet(x.coins)}`, "Ulepsz", () =>
        smithRun(() => call("rpg_smith_do", iid, token, JSON.stringify(x.frm)), r => smithDone(r, iid)), false);
    };
  });
}
async function smithRun(doCall, done) {
  S.saveFailed = false;
  const r = doCall();
  if (!r.ok) return toast(r.error, 4500);
  try { await S.saving; } catch (e) { S.saveFailed = true; }
  if (S.saveFailed) {                                  // zapis w pamięci telefonu nieudany - wycofanie (nic nie zużyte)
    call("rpg_smith_rollback", r.id);
    return infoSheet("Nie udało się zapisać", "Czynność u kowala została anulowana - nic nie zostało zużyte ani utracone. Spróbuj ponownie albo pobierz kopię danych (Ustawienia → Kopie zapasowe).");
  }
  rpgSync();                                           // Beta 1.10: odświeżenie przy wykonaniu, nie przy „Dalej”
  forgeAnim(r.def_id, r.q, () => done(r));
}
function forgeAnim(defId, q, then) {
  if (!smithAnimOK()) { FX.play("forge"); return then(); }
  rpgIcons([defId]);
  sheet(`<div class="forge" aria-label="Kowal pracuje"><svg viewBox="0 0 200 140" aria-hidden="true">
      <g class="ember">${lowPoly([[[18, 132, 30, 104, 44, 132], "#ff8a1f"], [[24, 132, 32, 112, 40, 132], "#ffd447"]])}</g>
      ${lowPoly([[[40, 50, 118, 47, 168, 50, 158, 58, 34, 58], "#9aa4b2"], [[60, 58, 142, 58, 130, 84, 72, 84], "#6e7785"],
                 [[82, 84, 120, 84, 116, 104, 86, 104], "#5a626e"], [[62, 104, 138, 104, 148, 120, 52, 120], "#4a515c"]])}
      <g class="heat" transform="translate(70,3) scale(.72)">${lowPoly(RPG.icons[defId] || [])}</g>
      <g class="hammer">${lowPoly([[[104, 31, 190, 30, 191, 35, 105, 36], "#7a5230"], [[84, 16, 106, 16, 108, 44, 82, 44], "#b9c2cd"], [[84, 16, 95, 16, 95, 44, 82, 44], "#8c96a3"]])}</g>
    </svg><div class="muted small">Kowal pracuje…</div></div>`);
  const svg = $("#sheet .forge svg");
  const hit = () => {
    FX.play("anvil"); FX.vibrate(12);
    if (svg) { const r = svg.getBoundingClientRect(); FX.burst("forge", { x: r.left + r.width * .5, y: r.top + r.height * .36 }); }
  };
  [280, 630, 980].forEach(t => setTimeout(hit, t));
  setTimeout(() => { FX.play("forge"); then(); }, 1250);
}
function smithDone(r, iid) {
  const rows = r.rows.map(x => `<div class="row small glowup"><span class="grow">${esc(x.label)}</span><b class="${x.up ? "pos" : "neg"}">${esc(x.after)}</b></div>`).join("");
  sheet(`<h2>${ic("hammer", 22)}Ulepszono!</h2>
    <div class="ihead">${itemIcon(r.def_id, r.q, { lvl: r.lvl, cls: "big" + (r.kind === "quality" ? " upq" : "") })}<div class="grow"><b style="color:${r.qcolor}">${esc(r.name)}</b>
      <div class="small"><b style="color:${r.qcolor}">${r.qsym} · ${esc(r.qname)}</b> · poziom ${r.lvl}/10</div><div class="small pos">${esc(r.label)}</div></div></div>
    ${rows ? `<div class="card">${rows}</div>` : ""}
    <div class="btns"><button id="d0">Zamknij</button><button class="primary" id="d1">${ic("hammer", 15)}Dalej u kowala</button></div>`, s => {
    $("#d0", s).onclick = closeSheet;
    $("#d1", s).onclick = () => smithSheet(iid);
  });
  FX.vibrate([20, 40, 20]);
}
function smithMatSheet(key, k) {
  const x = call("rpg_smith_mat", key, k);
  if (!x.ok) return toast(x.why || "Tego surowca nie można ulepszyć.", 4000);
  rpgIcons([x.def_id, "mat_URANIT"]);
  const token = smithToken(), max = Math.max(1, x.kmax);
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.q, { cls: "big" })}<div class="grow"><h2>${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> → <b style="color:${x.to_q.qcolor}">${x.to_q.qsym} · ${esc(x.to_q.qname)}</b></div>
      <div class="muted small">${x.per.n} szt. ${esc(x.qname.toLowerCase())}${x.per.uranit ? " + " + x.per.uranit + " Uranit" : ""} + ${monet(x.per.coins)} = 1 szt. ${esc(x.to_q.qname.toLowerCase())}</div></div></div>
    ${max > 1 ? `<div class="setrow"><div class="row"><span class="grow">Ile przemian</span><b id="mk">${x.k}</b></div><input type="range" id="mkr" min="1" max="${max}" value="${x.k}" style="--v:${100 * (x.k - 1) / Math.max(1, max - 1)}%"></div>` : ""}
    <div class="card"><div class="small muted" style="margin-bottom:2px">Składniki (masz / potrzeba)</div>${smithLines(x.lines, x.coins, x.coins_have, x.coins_ok)}
      <div class="row small" style="margin-top:6px"><span class="grow">Otrzymasz</span><b style="color:${x.to_q.qcolor}">${x.k} × ${esc(x.name)} (${esc(x.to_q.qname)})</b></div></div>
    <div class="muted small">Przemiana zużywa surowce i blokuje cofnięcie wpisów, z których pochodzą.</div>
    ${!x.can ? `<div class="small neg" style="margin-top:6px">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="m0">Zamknij</button><button class="primary" id="m1" ${x.can ? "" : "disabled"}>${ic("hammer", 15)}Przemień</button></div>`, s => {
    $("#m0", s).onclick = closeSheet;
    const r = $("#mkr", s);
    if (r) r.onchange = () => smithMatSheet(key, +r.value);
    if (r) r.oninput = () => { $("#mk", s).textContent = r.value; r.style.setProperty("--v", (100 * (r.value - 1) / Math.max(1, max - 1)) + "%"); };
    $("#m1", s).onclick = () => {
      if (!x.can) return;
      confirmSheet("Przemienić?", `${x.lines.map(l => `• ${l.name} (${l.qname}) ×${l.need}`).join("\n")}\n• ${monet(x.coins)}\n\nOtrzymasz: ${x.k} × ${x.name} (${x.to_q.qname})`, "Przemień", () =>
        smithRun(() => call("rpg_smith_mat_do", key, x.k, token), res => {
          sheet(`<h2>${ic("hammer", 22)}Gotowe!</h2><div class="ihead">${itemIcon(res.def_id, res.q, { n: res.n, cls: "big upq" })}<div class="grow"><b>${esc(res.name)}</b>
            <div class="small"><b style="color:${res.qcolor}">${res.qsym} · ${esc(res.qname)}</b> · otrzymano ${res.n} szt.</div></div></div>
            <div class="btns"><button class="primary" id="g0">Zamknij</button></div>`, s2 => ($("#g0", s2).onclick = closeSheet));
        }), false);
    };
  });
}

/* ---------------- ZAKLINACZ (v3.0 Beta 1.2, rozdz. 14) ----------------
   Losowanie, zakresy, koszty i zapis liczy rdzeń (fitrpg_rpg_enchanting.py) - tu wyświetlanie, potwierdzenie
   i animacja (krąg runiczny, zaklęcia pojawiające się po kolei). Każda czynność: podgląd z kosztem → potwierdzenie →
   zapis → dopiero po potwierdzonym zapisie animacja i wynik. Nieudany zapis wycofuje czynność (nic nie zużyte). */
const essW = n => plW(n, "esencja", "esencje", "esencji");
function enchRows(rows, empty = "Brak zaklęć.") {
  return rows && rows.length ? rows.map(r => `<div class="small erow ${r.neg ? "neg" : "pos"}">${ic("sparkle", 12)}${esc(r.text)}</div>`).join("")
    : `<div class="small muted">${esc(empty)}</div>`;
}
function enchCost(x) {
  return `<div class="row small sline ${x.ess_ok ? "" : "miss"}">${itemIcon("special_ESSENCE", 4, { nosym: true, cls: "tiny" })}<span class="grow">Magiczna Esencja</span><b>${x.ess_have} / ${x.k || 1}</b></div>
    <div class="row small sline ${x.coins_ok ? "" : "miss"}"><span class="tinyc">${ic("coin", 18)}</span><span class="grow">Monety</span><b>${x.coins_have} / ${x.coins}</b></div>`;
}
/* v3.0 Beta 1.8: lista wyposażenia zaklinacza wirtualizowana (porcje z Pythona - rpg_list("ench")) - zaklęcia w jednym
   wierszu pod nazwą; przełączenie Wyposażenie / Zwoje odświeża tylko panel. */
const enchInline = rows => rows && rows.length ? rows.map(r => `<span class="${r.neg ? "neg" : "pos"}">${esc(r.text)}</span>`).join(" · ") : `<span class="muted">bez zaklęć</span>`;
const enchEqRow = (e, i, pos) => `<div class="item tap vrow${i % 2 ? " odd" : ""}" data-en="${esc(e.key)}" style="${pos}">${itemIcon(e.def_id, e.q, { lvl: e.lvl, ench: e.ench })}
      <div class="nm"><b>${esc(e.name)}</b><span class="muted small blk">${esc(e.qname)} · poziom ${e.lvl}${e.equipped ? " · założone" : ""}${e.target ? ` · <span class="gold">cel ulepszania</span>` : ""}${e.legacy ? " · archiwalny" : ""}</span>
      <span class="small blk">${enchInline(e.rows)}</span></div><span class="muted">›</span></div>`;
function enchPanel(k) {
  const seg = RPG.etab || "eq", box = $("#epanel");
  if (seg === "eq") {
    box.innerHTML = `<div class="list vlist" id="eeq"></div>
    <div class="muted small" style="padding:6px">Przelosowanie: 1-5 Magicznych Esencji + 50 monet × jakość × liczba esencji. Nowe losowanie zastępuje wszystkie zaklęcia: 0 zaklęć (5%), 1 (70%), 2 (20%) albo 3 (5%), każde może być ujemne (25%). Więcej esencji = wyższe wartości zaklęć dodatnich. Wartości zależą od jakości przedmiotu, nie od poziomu. Esencje wypadają w dungeonach (w każdym, częściej w trudniejszych).</div>`;
    vlist($("#eeq"), { cols: 1, rowH: 74, cell: enchEqRow, icons: e => e.def_id,
      empty: `<div class="item muted">Nie masz jeszcze wyposażenia. Zdobywaj je w dungeonach albo kup u handlarza.</div>` }).set(vPy("ench"), false);
  } else {
    const sc = k.scrolls.map(e => `<div class="item tap" data-sc="${esc(e.key)}">${itemIcon(e.def_id, e.q)}
      <div class="nm"><b class="${e.scroll.neg ? "neg" : "pos"}">${esc(e.scroll.text)}</b><span class="muted small blk">Magiczny Zwój · ${esc(e.qname)}</span>
      <span class="small blk ${e.targets ? "pos" : "muted"}">${e.targets ? `pasuje do ${e.targets} ${e.targets === 1 ? "przedmiotu" : "przedmiotów"}` : "nie pasuje do żadnego Twojego przedmiotu"}</span></div><span class="muted">›</span></div>`).join("")
      || `<div class="item muted">Nie masz zwojów. Zwój powstaje, gdy wyciągniesz zaklęcie z przedmiotu (wyposażenie → przedmiot z zaklęciem → „Wyciągnij do zwoju”).</div>`;
    box.innerHTML = `<div class="list">${sc}</div>
    <div class="muted small" style="padding:6px">Nałożenie zwoju: 1 esencja + 100 monet × jakość przedmiotu. Zwój pasuje tylko do przedmiotów, które mogą mieć to zaklęcie, i o jakości nie wyższej niż jakość zwoju. Zaklęcie zachowuje dokładną wartość.</div>`;
  }
  animWatch(box);
}
function renderEnch() {
  const k = RPG.ench = call("rpg_ench"), seg = RPG.etab || "eq";
  const conf = k.conflicts.map(c => `<div class="card small lockwhy">${ic("info", 14)}Po połączeniu danych z drugim telefonem: ${esc(c.text)}
      <div class="btns"><button data-eack="${esc(c.id)}">Rozumiem</button></div></div>`).join("");
  main().innerHTML = rpgNav() + `
  <div class="rtop"><span class="coins">${ic("coin", 20)}<b>${k.coins}</b> ${monetW(k.coins)}</span>
    <span class="coins">${itemIcon("special_ESSENCE", 4, { nosym: true, cls: "tiny" })}<b class="ess">${k.essences}</b> ${essW(k.essences)}</span></div>
  ${conf}
  <div class="seg" id="eseg"><button data-es="eq" class="${seg === "eq" ? "on" : ""}">Wyposażenie</button><button data-es="sc" class="${seg === "sc" ? "on" : ""}">Zwoje${k.scrolls.length ? ` (${k.scrolls.length})` : ""}</button></div>
  <div id="epanel"></div>`;
  enchPanel(k);
  main().onclick = e => {
    const t = e.target.closest("[data-es]");
    if (t) {
      RPG.etab = t.dataset.es;
      $("#eseg").querySelectorAll("[data-es]").forEach(b => b.classList.toggle("on", b.dataset.es === RPG.etab));
      return enchPanel(RPG.ench);
    }
    const a = e.target.closest("[data-eack]");
    if (a) { call("rpg_ench_ack", a.dataset.eack); return renderEnch(); }
    const en = e.target.closest("[data-en]");
    if (en) return enchSheet(en.dataset.en, 1);
    const s = e.target.closest("[data-sc]");
    if (s) return scrollSheet(s.dataset.sc);
  };
}function enchSheet(iid, k) {
  const x = call("rpg_ench_item", iid, k);
  if (!x.ok) return toast(x.error, 4000);
  rpgIcons([x.def_id, "special_ESSENCE"]);
  const token = smithToken();
  const kp = [1, 2, 3, 4, 5].map(n => `<button data-k="${n}" class="${n === x.k ? "on" : ""}${n > x.ess_have ? " short" : ""}" aria-label="${n} ${essW(n)}">${n}</button>`).join("");
  const pw = ["Niska", "Średnia", "Wysoka", "Maks."].map((l, i) => `<div><b>${x.power[i]}%</b><span>${l}</span></div>`).join("");
  sheet(`<div class="ihead">${itemIcon(x.def_id, x.q, { lvl: x.lvl, ench: x.rows.length, cls: "big" })}<div class="grow"><h2 style="color:${x.qcolor}">${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> · poziom ${x.lvl}/10${x.equipped ? ` · <span class="pos">założone</span>` : ""}</div><div class="muted small">${esc(x.head)}</div></div></div>
    <div class="card"><b class="small">Obecne zaklęcia (${x.rows.length}/3)</b><div class="ench-list">${enchRows(x.rows)}</div></div>
    <div class="card"><b>${ic("enchant", 16)}Przelosuj zaklęcia</b>
      <div class="small muted" style="margin-top:4px">Ile esencji użyć? (masz ${x.ess_have})</div>
      <div class="kpick">${kp}</div>
      <div class="small muted">Moc rzutu zaklęć dodatnich (esencje: ${x.k}):</div><div class="power">${pw}</div>
      <div class="small muted" style="margin:6px 0 2px">Koszt (masz / potrzeba)</div>${enchCost(x)}</div>
    <div class="small lockwhy">${ic("info", 14)}Wszystkie obecne zaklęcia zostaną zastąpione nowym losowaniem - także jeśli wypadnie 0 zaklęć (5%). Każde nowe zaklęcie może być ujemne (25%). Tego nie da się cofnąć.</div>
    <details class="small pool"><summary>Możliwe zaklęcia dla jakości ${x.qsym} (${x.pool.length})</summary>${x.pool.map(p => `<div>${esc(p.label)}: <span class="pos">${esc(p.pos[0])} do ${esc(p.pos[1])}</span> · <span class="neg">ujemne ${esc(p.neg[0])} do ${esc(p.neg[1])}</span></div>`).join("")}</details>
    <div class="muted small">Zaklinanie blokuje cofnięcie wpisów, z których pochodzą przedmiot i zużyte esencje.</div>
    ${!x.can ? `<div class="small neg" style="margin-top:6px">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="e0">Zamknij</button>${x.rows.length ? `<button id="e2">Wyciągnij do zwoju</button>` : ""}<button class="primary" id="e1" ${x.can ? "" : "disabled"}>${ic("enchant", 15)}Przelosuj</button></div>`, s => {
    s.querySelectorAll("[data-k]").forEach(b => (b.onclick = () => enchSheet(iid, +b.dataset.k)));
    $("#e0", s).onclick = () => { closeSheet(); render(); };
    if ($("#e2", s)) $("#e2", s).onclick = () => extractSheet(iid, 0);
    $("#e1", s).onclick = () => {
      if (!x.can) return;
      confirmSheet("Przelosować zaklęcia?", `${x.name} (${x.qname})\n\nZużyjesz:\n• Magiczna Esencja ×${x.k}\n• ${monet(x.coins)}\n\n${x.rows.length ? `Obecne zaklęcia (${x.rows.length}) znikną. ` : ""}Może wypaść 0 zaklęć albo zaklęcie ujemne.`, "Przelosuj", () =>
        enchRun(() => call("rpg_ench_reroll", iid, x.k, token, JSON.stringify(x.frm)), r => enchDone(r)), false);
    };
  });
}
function extractSheet(iid, idx) {
  const x = call("rpg_ench_extract", iid, idx);
  if (!x.ok) return toast(x.error, 4000);
  const token = smithToken();
  sheet(`<h2>${ic("enchant", 22)}Wyciągnij zaklęcie do zwoju</h2>
    <div class="ihead">${itemIcon(x.def_id, x.q, { ench: x.rows.length })}<div class="grow"><b style="color:${x.qcolor}">${esc(x.name)}</b><div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b></div></div></div>
    <div class="small muted" style="margin:6px 0 2px">Które zaklęcie przenieść do zwoju?</div>
    ${x.rows.map(r => `<button class="epick${r.i === x.idx ? " on" : ""}" data-i="${r.i}"><span class="dot"></span><span class="${r.neg ? "neg" : "pos"}">${esc(r.text)}</span></button>`).join("")}
    <div class="dangerbox small">${ic("lock", 14)}<b>Przedmiot zostanie zniszczony</b> - zniknie na zawsze${x.equipped ? " (także z postaci - jest założony)" : ""}, razem z pozostałymi zaklęciami i poziomem. Teraz jest wart ${monet(x.value)} u handlarza. Powstanie jeden Magiczny Zwój z wybranym zaklęciem - o dokładnie tej wartości i znaku.</div>
    <div class="card"><div class="small muted" style="margin-bottom:2px">Koszt (masz / potrzeba)</div>${enchCost(x)}</div>
    ${!x.can ? `<div class="small neg">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="x0">Wróć</button><button class="danger" id="x1" ${x.can ? "" : "disabled"}>Zniszcz i wyciągnij</button></div>`, s => {
    s.querySelectorAll("[data-i]").forEach(b => (b.onclick = () => extractSheet(iid, +b.dataset.i)));
    $("#x0", s).onclick = () => enchSheet(iid, 1);
    $("#x1", s).onclick = () => {
      if (!x.can) return;
      confirmSheet("Zniszczyć przedmiot?", `${x.name} (${x.qname}) zostanie zniszczony.\n\nZwój: ${x.pick}\n\nZużyjesz:\n• Magiczna Esencja ×1\n• ${monet(x.coins)}\n\nTego nie da się cofnąć.`, "Zniszcz i wyciągnij", () =>
        enchRun(() => call("rpg_ench_extract_do", iid, x.idx, token, JSON.stringify(x.frm)), r => enchDone(r)), true);
    };
  });
}
function scrollSheet(sid) {
  const x = call("rpg_ench_scroll", sid);
  if (!x.ok) return toast(x.error, 4000);
  rpgIcons(["special_SCROLL", ...x.targets.map(t => t.def_id)]);
  sheet(`<div class="ihead">${itemIcon("special_SCROLL", x.q, { cls: "big" })}<div class="grow"><h2 class="${x.scroll.neg ? "neg" : "pos"}">${esc(x.scroll.text)}</h2>
      <div class="small"><b style="color:${x.qcolor}">Magiczny Zwój · ${x.qsym} · ${esc(x.qname)}</b></div><div class="muted small">Z przedmiotu: ${esc(x.scroll.src)}</div></div></div>
    <div class="muted small">Pasuje do: ${esc(x.scroll.fits)} - jakości ${esc(x.scroll.qmax)} albo niższej. Nałożenie: 1 esencja (masz ${x.essences}) + 100 monet × jakość przedmiotu.</div>
    <div class="small muted" style="margin:8px 0 2px">Wybierz przedmiot</div>
    <div class="list">${x.targets.map(t => `<div class="item ${t.why ? "dim" : "tap"}"${t.why ? "" : ` data-tg="${esc(t.key)}"`}>${itemIcon(t.def_id, t.q, { lvl: t.lvl, ench: t.ench })}
      <div class="nm"><b>${esc(t.name)}</b><span class="muted small blk">${esc(t.qname)}${t.equipped ? " · założone" : ""} · zaklęcia ${t.ench}/3</span>${t.why ? `<span class="small blk neg">${esc(t.why)}</span>` : ""}</div>${t.why ? "" : `<span class="muted">›</span>`}</div>`).join("")
      || `<div class="item muted">Nie masz wyposażenia.</div>`}</div>
    <div class="btns"><button id="w0">Zamknij</button></div>`, s => {
    $("#w0", s).onclick = () => { closeSheet(); render(); };
    s.querySelectorAll("[data-tg]").forEach(b => (b.onclick = () => applySheet(sid, b.dataset.tg, -2)));
  });
}
function applySheet(sid, iid, rep) {
  let x = call("rpg_ench_apply", sid, iid, rep < -1 ? -1 : rep);
  if (!x.ok) return toast(x.error, 4000);
  if (rep < -1 && x.same != null) x = call("rpg_ench_apply", sid, iid, x.same);   // ten sam rodzaj - tylko zastąpienie
  const token = smithToken(), full = x.rows.length >= 3;
  const canAdd = !full && x.same == null;
  const opts = (canAdd ? `<button class="epick new${x.replace === -1 ? " on" : ""}" data-r="-1"><span class="dot"></span><span>Dodaj jako nowe zaklęcie (${x.rows.length + 1}/3)</span></button>` : "") +
    x.rows.map(r => `<button class="epick${x.replace === r.i ? " on" : ""}" data-r="${r.i}" ${x.same != null && r.i !== x.same ? "disabled" : ""}><span class="dot"></span><span>Zastąp: <span class="${r.neg ? "neg" : "pos"}">${esc(r.text)}</span></span></button>`).join("");
  const chosen = x.replace >= 0 || canAdd;
  sheet(`<h2>${ic("enchant", 22)}Nałóż zwój</h2>
    <div class="small">Zwój: <b class="${x.sc.neg ? "neg" : "pos"}">${esc(x.sc.text)}</b> <span class="muted">(${esc(x.sc.qmax)})</span></div>
    <div class="ihead">${itemIcon(x.def_id, x.q, { lvl: x.lvl, ench: x.rows.length })}<div class="grow"><b style="color:${x.qcolor}">${esc(x.name)}</b><div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> · zaklęcia ${x.rows.length}/3</div></div></div>
    <div class="small muted" style="margin:6px 0 2px">${x.same != null ? "Przedmiot ma już zaklęcie tego rodzaju - zwój może zastąpić tylko je:" : full ? "Przedmiot ma 3 zaklęcia - wybierz, które zastąpić:" : x.rows.length ? "Dodaj zaklęcie albo świadomie zastąp istniejące:" : "Zaklęcie zostanie dodane:"}</div>
    ${opts}
    ${chosen ? `<div class="card"><b class="small">Po nałożeniu</b><div class="ench-list">${enchRows(x.after)}</div></div>` : ""}
    <div class="card"><div class="small muted" style="margin-bottom:2px">Koszt (masz / potrzeba)</div>${enchCost(x)}</div>
    <div class="muted small">Zwój zostanie zużyty.${x.replace >= 0 ? " Zastąpione zaklęcie znika na zawsze." : ""}</div>
    ${!x.can ? `<div class="small neg" style="margin-top:6px">${esc(x.why)}</div>` : ""}
    <div class="btns"><button id="a0">Wróć</button><button class="primary" id="a1" ${x.can ? "" : "disabled"}>${ic("enchant", 15)}Nałóż</button></div>`, s => {
    s.querySelectorAll("[data-r]").forEach(b => (b.onclick = () => applySheet(sid, iid, +b.dataset.r)));
    $("#a0", s).onclick = () => scrollSheet(sid);
    $("#a1", s).onclick = () => {
      if (!x.can) return;
      const old = x.replace >= 0 ? `Zastąpione zaklęcie: ${x.rows[x.replace].text}\n` : "";
      confirmSheet("Nałożyć zwój?", `${x.name} (${x.qname})\n\n${old}Nowe zaklęcie: ${x.sc.text}\n\nZużyjesz:\n• Magiczny Zwój\n• Magiczna Esencja ×1\n• ${monet(x.coins)}`, "Nałóż", () =>
        enchRun(() => call("rpg_ench_apply_do", sid, iid, x.replace, token, JSON.stringify(x.frm)), r => enchDone(r)), false);
    };
  });
}
async function enchRun(doCall, done) {
  S.saveFailed = false;
  const r = doCall();
  if (!r.ok) return toast(r.error, 4500);
  try { await S.saving; } catch (e) { S.saveFailed = true; }
  if (S.saveFailed) {                                  // zapis w pamięci telefonu nieudany - wycofanie (nic nie zużyte)
    call("rpg_ench_rollback", r.id);
    return infoSheet("Nie udało się zapisać", "Czynność u zaklinacza została anulowana - nic nie zostało zużyte. Spróbuj ponownie albo pobierz kopię danych (Ustawienia → Kopie zapasowe).");
  }
  rpgSync();                                           // Beta 1.10: odświeżenie przy wykonaniu, nie przy „Dalej”
  enchAnim(r.anim || r.def_id, () => done(r));
}
/* Krąg runiczny i unoszący się przedmiot (ok. 1,1 s) - z ustawieniem „Animacje RPG” wyłączonym wynik jest od razu. */
function enchAnim(defId, then) {
  if (!smithAnimOK()) return then();
  rpgIcons([defId]);
  const pt = (r, a) => `${(100 + r * Math.cos(a)).toFixed(1)},${(100 + r * Math.sin(a)).toFixed(1)}`;
  const runes = Array.from({ length: 8 }, (_, i) => {
    const a = i * Math.PI / 4, [x, y] = pt(78, a).split(",").map(Number);
    return `<polygon points="${x},${y - 6} ${x + 5},${y} ${x},${y + 6} ${x - 5},${y}" fill="${i % 2 ? "#5ccfee" : "#c79bff"}"/>`;
  }).join("");
  const tri = off => [0, 1, 2].map(j => pt(56, off + j * 2 * Math.PI / 3)).join(" ");
  sheet(`<div class="altar" aria-label="Zaklinacz pracuje"><svg viewBox="0 0 200 200" aria-hidden="true">
      <g class="glow"><circle cx="100" cy="100" r="78" fill="none" stroke="#a65cff" stroke-width="3" opacity=".75"/>
        <circle cx="100" cy="100" r="64" fill="none" stroke="#5ccfee" stroke-width="1.5" stroke-dasharray="6 5"/></g>
      <g class="ring">${runes}</g>
      <g class="ring2"><polygon points="${tri(-Math.PI / 2)}" fill="none" stroke="#c79bff" stroke-width="2"/><polygon points="${tri(Math.PI / 2)}" fill="none" stroke="#c79bff" stroke-width="2"/></g>
      <g transform="translate(70,70) scale(.94)"><g class="lift">${lowPoly(RPG.icons[defId] || [])}</g></g>
    </svg><div class="muted small">Zaklinacz pracuje…</div></div>`);
  FX.play("magic"); FX.vibrate(10);
  const svg = $("#sheet .altar svg");
  setTimeout(() => { if (svg) { const b = svg.getBoundingClientRect(); FX.burst("magic", { x: b.left + b.width / 2, y: b.top + b.height / 2 }); } }, 650);
  setTimeout(then, 1150);
}
function enchDone(r) {
  const anim = smithAnimOK(), d0 = 150, step = 450;
  if (r.op === "extract") {
    sheet(`<h2>${ic("enchant", 22)}Powstał Magiczny Zwój</h2>
      <div class="ihead">${itemIcon("special_SCROLL", r.q, { cls: "big upq" })}<div class="grow"><b class="${r.scroll.neg ? "neg" : "pos"}">${esc(r.scroll.text)}</b>
        <div class="small"><b style="color:${r.qcolor}">${r.qsym} · ${esc(r.qname)}</b></div><div class="muted small">${esc(r.src)} - zniszczony.</div></div></div>
      <div class="muted small">Zwój możesz nałożyć na: ${esc(r.scroll.fits)} - jakości ${esc(r.scroll.qmax)} albo niższej.</div>
      <div class="btns"><button id="d0">Zamknij</button><button class="primary" id="d1">${ic("enchant", 15)}Pokaż zwój</button></div>`, s => {
      $("#d0", s).onclick = closeSheet;
      $("#d1", s).onclick = () => scrollSheet(r.key);
    });
    FX.play(r.scroll.neg ? "runeBad" : "runeGood"); FX.vibrate([20, 40, 20]);
    return;
  }
  const zero = !r.rows.length;
  const rows = zero ? `<div class="small muted">Losowanie dało 0 zaklęć - przedmiot nie ma teraz zaklęć.</div>`
    : r.rows.map((x, i) => `<div class="small erow ${x.neg ? "neg" : "pos"}${anim ? ` eappear ${x.neg ? "neg" : "pos"}` : ""}" style="animation-delay:${d0 + i * step}ms,${d0 + i * step}ms">${ic("sparkle", 12)}${esc(x.text)}</div>`).join("");
  sheet(`<h2>${ic("enchant", 22)}${r.op === "apply" ? "Nałożono zwój" : zero ? "Brak zaklęć" : "Zaklęto!"}</h2>
    <div class="ihead${zero && anim ? " efade" : ""}">${itemIcon(r.def_id, r.q, { ench: r.rows.length, cls: "big" })}<div class="grow"><b style="color:${r.qcolor}">${esc(r.name)}</b>
      <div class="small"><b style="color:${r.qcolor}">${r.qsym} · ${esc(r.qname)}</b>${r.op === "reroll" ? ` · użyto ${r.k} ${essW(r.k)}` : ""}</div></div></div>
    <div class="card"><b class="small">Zaklęcia teraz (${r.rows.length}/3)</b><div class="ench-list">${rows}</div></div>
    ${r.frm && r.frm.length ? `<div class="card muted"><b class="small">Poprzednio</b><div class="ench-list">${enchRows(r.frm)}</div></div>` : ""}
    <div class="btns"><button id="d0">Zamknij</button><button class="primary" id="d1">${ic("enchant", 15)}Dalej u zaklinacza</button></div>`, s => {
    $("#d0", s).onclick = closeSheet;
    $("#d1", s).onclick = () => enchSheet(r.key, 1);
  });
  if (zero) FX.play("fizzle");
  else if (anim) r.rows.forEach((x, i) => setTimeout(() => FX.play(x.neg ? "runeBad" : "runeGood"), d0 + i * step));
  else FX.play(r.rows.some(x => !x.neg) ? "runeGood" : "runeBad");
  FX.vibrate([20, 40, 20]);
}

/* ---------------- TRYB DEVELOPERSKI (v3.0 Beta 1.3) ----------------
   Włącznik: Ustawienia → Tryb developerski (ustawienie tego telefonu, wspólne dla profili). Czynności zapisują dane RPG
   AKTYWNEGO profilu jako zdarzenia „dev” (fitrpg_rpg_dev.py): bez XP, bez wpisów w historii, bez wpływu na cofanie. */
/* v3.0 Beta 1.10: tryb developerski DOMYŚLNIE WYŁĄCZONY - włącznik jest zapamiętany osobno dla profilu i wersji bety:
   nowy profil i każda nowa wersja startują z wyłączonym (dodane wcześniej przedmioty i nagrody zostają). */
/* v3.0 (pełna wersja): trybu developerskiego nie ma - devOn() zawsze false, pozycji w Ustawieniach brak, a Python
   (fitrpg_web.dev_*) odmawia, gdy wersja nie jest betą. */
const KEY_DEV = FITRPG_NS + "dev";
const devKey = () => { let p = ""; try { p = activeProfile().id || ""; } catch (e) { /* brak profilu */ } return `${KEY_DEV}:${p}`; };
const devVer = () => String(APP_VERSION).split("-mobile")[0];
const devOn = () => FITRPG_BETA && localStorage.getItem(devKey()) === devVer();
const devSet = on => { localStorage.removeItem(KEY_DEV); if (on) localStorage.setItem(devKey(), devVer()); else localStorage.removeItem(devKey()); };
try { localStorage.removeItem(KEY_DEV); } catch (e) { /* stary wspólny włącznik (do Bety 1.9) - wyłączony */ }
const DEV = { cat: "", text: "", sel: null, q: 1, n: 1, lvl: 0, ench: "none", tier: 5, dn: 10, info: null, ready: true };
const DEV_CATS = [["", "Wszystko"], ["currency", "Waluty"], ["weapon", "Broń"], ["armor", "Zbroje"], ["offhand", "Lewa ręka"],
                  ["jewelry", "Biżuteria"], ["material", "Surowce"], ["treasure", "Skarby"], ["special", "Specjalne"]];
function devInfo() { if (!DEV.info) DEV.info = call("dev_info"); return DEV.info; }
function devMenu() {
  sheet(`<h2>${ic("dev", 22)}Tryb developerski</h2>
    <div class="muted small">Zmienia dane RPG aktywnego profilu. Nie daje XP i nie dodaje wpisów do historii treningów. Najlepiej testuj na osobnym profilu albo po zrobieniu kopii zapasowej.</div>
    <div class="list menu" style="margin-top:8px">
      <div class="item tap" id="dva"><span class="mic">${ic("chest", 24)}</span><div class="nm"><b>Dodaj przedmiot</b><span class="muted small">dowolny przedmiot, surowiec, monety, kryształy, XP peta albo jajko gotowe do wyklucia</span></div><span class="muted">›</span></div>
      <div class="item tap" id="dvs"><span class="mic">${ic("swords", 24)}</span><div class="nm"><b>Symuluj dungeony</b><span class="muted small">łup z dowolnej liczby dungeonów dowolnego poziomu jednym dotknięciem</span></div><span class="muted">›</span></div></div>
    <div class="btns"><button id="dvx">Zamknij</button></div>`, s => {
    $("#dvx", s).onclick = closeSheet;
    $("#dva", s).onclick = () => devAddSheet();
    $("#dvs", s).onclick = () => devSimSheet();
  });
}
const devNum = (v, max) => Math.max(1, Math.min(max, Math.floor(+String(v).replace(/\s/g, "")) || 1));
function devAddSheet() {
  const info = devInfo();
  rpgIcons(info.catalog.filter(x => x.cat !== "currency").map(x => x.id));
  const sel = DEV.sel && info.catalog.find(x => x.id === DEV.sel);
  const icon = x => x.cat === "currency" ? `<span class="qi q1 curr">${ic(x.id === "dev_COINS" ? "coin" : x.id === "dev_PETXP" ? "paw" : "crystal", 30)}</span>` : itemIcon(x.id, x.qs.includes(DEV.q) ? DEV.q : x.qs[0], { nosym: true });
  const list = () => {
    const ws = words(DEV.text);
    const it = info.catalog.filter(x => (!DEV.cat || x.cat === DEV.cat) && ws.every(w => norm(x.name).includes(w)));
    return it.slice(0, 80).map(x => `<div class="item tap${x.id === DEV.sel ? " on" : ""}" data-dv="${x.id}">${icon(x)}<div class="nm"><b>${esc(x.name)}</b><span class="muted small blk">${esc(x.cat === "currency" ? "waluta" : (info.cats.find(c => c[0] === x.cat) || ["", x.cat])[1])}${x.stack ? " · stos" : ""}</span></div></div>`).join("")
      + (it.length > 80 ? `<div class="muted small" style="padding:6px">…i ${it.length - 80} więcej - zawęź wyszukiwanie.</div>` : "")
      || `<div class="item muted">Nic nie pasuje.</div>`;
  };
  const curr = sel && sel.cat === "currency", petxp = sel && sel.id === "dev_PETXP";
  const max = curr && !petxp ? info.max_coins : info.max_n;
  if (sel && !curr && !sel.qs.includes(DEV.q)) DEV.q = sel.qs[0];
  const quick = petxp ? [35, 100, 500, 1000, 4095] : curr ? [100, 1000, 10000, 100000] : [1, 5, 10, 100, 1000];
  const form = !sel ? `<div class="muted small" style="margin:6px 0">Wybierz pozycję z listy.</div>` : `<div class="card devform">
      <div class="ihead">${icon(sel)}<div class="grow"><b>${esc(sel.name)}</b><div class="muted small">${petxp ? "dla aktywnego peta, bez limitu dziennego (4095 XP = poziom 0 → 30)" : curr ? "dodaje do salda" : sel.stack ? "stos (jedna partia)" : "osobne egzemplarze"}</div></div></div>
      ${sel.id === "special_EGG" ? `<div class="chips"><button class="chip ${DEV.ready ? "on" : ""}" data-dr="1">${ic("paw", 12)}Gotowe do wyklucia</button><button class="chip ${DEV.ready ? "" : "on"}" data-dr="0">Z celem do wykonania</button></div>` : ""}
      ${curr ? "" : `<div class="small muted">Jakość</div><div class="chips">${info.qualities.filter(q => sel.qs.includes(q.q)).map(q => `<button class="chip ${q.q === DEV.q ? "on" : ""}" data-dq="${q.q}"><i class="qdot" style="background:${q.qcolor}"></i>${q.qsym} ${esc(q.qname)}</button>`).join("")}</div>`}
      <div class="small muted" style="margin-top:6px">Ilość (maks. ${max.toLocaleString("pl-PL")})</div>
      <div class="row"><input id="dvn" inputmode="numeric" value="${DEV.n}" style="flex:1"></div>
      <div class="chips">${quick.map(n => `<button class="chip" data-dn="${n}">${n.toLocaleString("pl-PL")}</button>`).join("")}</div>
      ${sel.equip ? `<div class="setrow"><div class="row"><span class="grow">Poziom</span><b id="dvl">${DEV.lvl}</b></div><input type="range" id="dvlr" min="0" max="10" value="${DEV.lvl}" style="--v:${DEV.lvl * 10}%"></div>
        <div class="chips"><button class="chip ${DEV.ench === "none" ? "on" : ""}" data-de="none">Bez zaklęć</button><button class="chip ${DEV.ench === "random" ? "on" : ""}" data-de="random">${ic("sparkle", 12)}Losowe zaklęcia (1-3)</button></div>` : ""}
      ${sel.id === "special_SCROLL" ? `<div class="muted small">Każdy zwój dostanie losowe zaklęcie pasujące do losowego wyposażenia.</div>` : ""}
      ${!curr && !sel.stack ? `<div class="small lockwhy" id="dvwarn"${DEV.n > 300 ? "" : ' style="display:none"'}>${ic("info", 14)}Setki osobnych przedmiotów mogą spowolnić ekwipunek na telefonie.</div>` : ""}
      <div class="btns"><button class="primary" id="dvgo">${ic("tick", 15)}Dodaj</button></div></div>`;
  sheet(`<h2>${ic("chest", 22)}Dodaj przedmiot</h2>${form}
    <input id="dvq" type="search" placeholder="Szukaj (np. stal, esencja, miecz)…" value="${esc(DEV.text)}">
    <div class="chips">${DEV_CATS.map(([k, l]) => `<button class="chip ${DEV.cat === k ? "on" : ""}" data-dc="${k}">${l}</button>`).join("")}</div>
    <div class="list" id="dvlist">${list()}</div>
    <div class="btns"><button id="dvb">‹ Wróć</button><button id="dvx">Zamknij</button></div>`, s => {
    $("#dvb", s).onclick = devMenu;
    $("#dvx", s).onclick = closeSheet;
    $("#dvq", s).oninput = e => { DEV.text = e.target.value; $("#dvlist", s).innerHTML = list(); };
    const n = $("#dvn", s);
    if (n) n.oninput = () => { DEV.n = devNum(n.value, max); const w = $("#dvwarn", s); if (w) w.style.display = DEV.n > 300 ? "" : "none"; };
    const lr = $("#dvlr", s);
    if (lr) lr.oninput = () => { DEV.lvl = +lr.value; $("#dvl", s).textContent = lr.value; lr.style.setProperty("--v", lr.value * 10 + "%"); };
    s.onclick = e => {
      const c = e.target.closest("[data-dc]"); if (c) { DEV.cat = c.dataset.dc; return devAddSheet(); }
      // nowa pozycja = ilość od 1 (inaczej np. 1000 kryształów zamieniłoby się w 1000 osobnych mieczy)
      const it = e.target.closest("[data-dv]"); if (it) { if (DEV.sel !== it.dataset.dv) DEV.n = 1; DEV.sel = it.dataset.dv; return devAddSheet(); }
      const q = e.target.closest("[data-dq]"); if (q) { DEV.q = +q.dataset.dq; return devAddSheet(); }
      const dn = e.target.closest("[data-dn]"); if (dn) { DEV.n = +dn.dataset.dn; return devAddSheet(); }
      const de = e.target.closest("[data-de]"); if (de) { DEV.ench = de.dataset.de; return devAddSheet(); }
      const dr = e.target.closest("[data-dr]"); if (dr) { DEV.ready = dr.dataset.dr === "1"; return devAddSheet(); }
    };
    const go = $("#dvgo", s);
    if (go) go.onclick = () => devRun(() => call("dev_add", sel.id, DEV.q, devNum(n.value, max), DEV.lvl, DEV.ench, smithToken(), sel.id === "special_EGG" && DEV.ready), r => {
      if (r.pet_up) { FX.play("petLevel"); FX.burst("pet"); } else FX.play("loot");
      FX.vibrate(20); toast(r.text, 3500); devAddSheet();
    });
  });
}
async function devRun(doCall, done) {
  S.saveFailed = false;
  const r = doCall();
  if (!r.ok) return toast(r.error, 4500);
  try { await S.saving; } catch (e) { S.saveFailed = true; }
  if (S.saveFailed) { call("rpg_chest_rollback", r.id); return infoSheet("Nie udało się zapisać", "Czynność została anulowana - dane się nie zmieniły."); }
  rpgSync();                                           // Beta 1.10: saldo i ekwipunek pod oknem od razu aktualne
  done(r);
}
function devSimSheet() {
  const info = devInfo();
  sheet(`<h2>${ic("swords", 22)}Symuluj dungeony</h2>
    <div class="muted small">Łup liczony tym samym generatorem co prawdziwe dungeony (obecny balans, także surowce dla założonego wyposażenia), bez ograniczeń poziomu. Bez XP, bez wpisów w historii, bez postępu wyklucia jajek.</div>
    <div class="small muted" style="margin-top:8px">Poziom dungeonu</div>
    <div class="chips">${info.tiers.map(t => `<button class="chip ${t.i === DEV.tier ? "on" : ""}" data-dt="${t.i}" style="color:${t.color}">${esc(t.name)}</button>`).join("")}</div>
    <div class="small muted" style="margin-top:6px">Liczba dungeonów (maks. ${info.max_dg.toLocaleString("pl-PL")} naraz - można powtarzać)</div>
    <input id="dsn" inputmode="numeric" value="${DEV.dn}">
    <div class="chips">${[1, 10, 50, 100, 500, 1000].map(n => `<button class="chip" data-dsn="${n}">${n}</button>`).join("")}</div>
    ${DEV.dn > 1000 ? `<div class="small lockwhy">${ic("info", 14)}Ponad 1000 dungeonów to setki przedmiotów - ekwipunek może działać wolniej.</div>` : ""}
    <div class="btns"><button id="dsb">‹ Wróć</button><button class="primary" id="dsgo">${ic("swords", 15)}Symuluj</button></div>`, s => {
    $("#dsb", s).onclick = devMenu;
    const n = $("#dsn", s);
    n.oninput = () => { DEV.dn = devNum(n.value, info.max_dg); };
    s.onclick = e => {
      const t = e.target.closest("[data-dt]"); if (t) { DEV.tier = +t.dataset.dt; DEV.dn = devNum(n.value, info.max_dg); return devSimSheet(); }
      const k = e.target.closest("[data-dsn]"); if (k) { DEV.dn = +k.dataset.dsn; return devSimSheet(); }
    };
    $("#dsgo", s).onclick = () => {
      DEV.dn = devNum(n.value, info.max_dg);
      const go = $("#dsgo", s); go.disabled = true; go.textContent = "Symuluję…";
      setTimeout(() => devRun(() => call("dev_sim", DEV.tier, DEV.dn, smithToken()), devSimDone), 40);   // najpierw napis, potem obliczenia
    };
  });
}
function devSimDone(r) {
  const m = r.summary, chip = x => `<span class="qtag" style="--qc:${x.qcolor}">${x.qsym} ${x.n}</span>`;
  sheet(`<h2>${ic("swords", 22)}Symulacja: ${r.n} × ${esc(r.tier)}</h2>
    <div class="muted small">Obliczono w ${String(r.secs).replace(".", ",")} s. Łup jest już w ekwipunku.</div>
    <div class="card small">
      <div class="row"><span class="grow">${ic("coin", 14)}Monety</span><b class="gold">+${m.coins.toLocaleString("pl-PL")}</b></div>
      <div class="row"><span class="grow">Magiczna Esencja</span><b>+${m.essences}</b></div>
      <div class="row"><span class="grow">Uranit</span><b>+${m.uranit}</b></div>
      <div class="row"><span class="grow">Skarby</span><b>+${m.treasures}</b></div>
      <div class="row"><span class="grow">Surowce (sztuk)</span><b>+${m.mats}</b></div><div class="qtags">${m.mats_q.map(chip).join("")}</div>
      ${m.gear ? `<div class="row"><span class="grow">w tym dla celu / założonego wyposażenia</span><b>${m.gear}</b></div>` : ""}
      <div class="row"><span class="grow">Wyposażenie</span><b>+${m.equip}</b></div><div class="qtags">${m.equip_q.map(chip).join("")}</div>
      <div class="row"><span class="grow">w tym zaklęte</span><b>${m.enchanted}</b></div>
      ${m.wish ? `<div class="row"><span class="grow">w tym poszukiwane</span><b>${m.wish}</b></div>` : ""}
      <div class="row"><span class="grow">Archiwalne (powinno być 0)</span><b>${m.legacy || 0}</b></div>
      <div class="row"><span class="grow">Jajka</span><b>+${m.eggs}</b></div></div>
    <div class="btns"><button id="dr0">Zamknij</button><button class="primary" id="dr1">Jeszcze raz</button></div>`, s => {
    $("#dr0", s).onclick = closeSheet;
    $("#dr1", s).onclick = devSimSheet;
  });
  FX.play("loot"); FX.vibrate([20, 40, 20]);
}

/* ---------------- PETY (v3.0 Beta 1.4, rozdz. 13) ----------------
   Premie, XP peta, poziomy, gatunek i blokady cofania liczy rdzeń (fitrpg_rpg_pets.py, dziennik w fitrpg_rpg_storage.py).
   Tu: ekran Pety, karta peta, wyklucie (animacja pękania jajka), imię, usuwanie z dwoma potwierdzeniami. */
const petBonus = rows => rows.map(b => `<div class="small ${b.neg ? "neg" : "pos"}">${esc(b.text)}</div>`).join("");
function petXpBar(p) {
  return p.max ? `<div class="small gold">Poziom maksymalny (${p.lvl_max})</div>`
    : `<div class="row small petxp"><span class="grow">XP do poziomu ${p.lvl + 1}</span><b>${p.xp} / ${p.cost}</b></div><div class="pbar"><i style="width:${Math.min(100, 100 * p.xp / p.cost)}%"></i></div>`;
}
function renderPets() {
  const d = RPG.pets = call("rpg_pets"), act = d.pets.find(p => p.active);
  rpgIcons([...d.eggs.map(e => e.def_id), ...d.pets.map(p => "pet_" + p.species)]);
  const conf = d.conflicts.map(c => `<div class="card small lockwhy">${ic("info", 14)}Po połączeniu danych z drugim telefonem: ${esc(c.text)}
      <div class="btns"><button data-pack="${esc(c.id)}">Rozumiem</button></div></div>`).join("");
  const top = act ? `<div class="card petcard" style="--qc:${act.qcolor}">
      <div class="petstage tap" data-pt="${esc(act.id)}">${petSvg(act.art, "big", act.name)}</div>
      <div class="row"><b class="grow" style="color:${act.qcolor};font-size:17px">${esc(act.name)}</b><span class="tag on">aktywny</span></div>
      <div class="muted small">${esc(act.spname)} · ${esc(act.spec)} · ${act.qsym} ${esc(act.qname)} · poziom ${act.lvl} / ${act.lvl_max}</div>
      ${petXpBar(act)}
      <div class="small" style="margin-top:6px"><b>Premie</b> <span class="muted">(${esc(act.mult)})</span></div>${petBonus(act.bonus)}
      <div class="btns"><button data-pt="${esc(act.id)}">${ic("info", 15)}Szczegóły</button><button id="poff">Zdejmij</button></div></div>`
    : `<div class="card small">${ic("paw", 16)}<b>Brak aktywnego peta.</b> ${d.pets.length ? "Wybierz peta z listy poniżej - tylko aktywny pet daje premie i zdobywa XP." : d.eggs.length ? "Wykluj peta z jajka - gdy osiągniesz cel zapisany na jajku." : "Jajko zdobędziesz w dungeonie - pierwszy ukończony dungeon daje jajko na pewno, potem jajka wypadają rzadziej (także z zadań)."}</div>`;
  const others = d.pets.filter(p => !p.active);
  const list = others.map(p => `<div class="item tap" data-pt="${esc(p.id)}">${itemIcon("pet_" + p.species, p.q, { nosym: false })}
      <div class="nm"><b style="color:${p.qcolor}">${esc(p.name)}</b><span class="muted small blk">${esc(p.spname)} · poziom ${p.lvl}${p.max ? " (maks.)" : ""}</span></div>
      <button class="small-btn" data-pon="${esc(p.id)}">Ustaw</button></div>`).join("");
  const eggs = d.eggs.map(e => `<div class="item tap" data-ek="${esc(e.key)}">${itemIcon(e.def_id, e.q)}
      <div class="nm"><b style="color:${e.qcolor}">Jajko peta · ${esc(e.qname)}</b><span class="muted small blk">${esc(e.egg.goal)}</span>
      ${e.egg.ready ? `<span class="small pos blk">Gotowe do wyklucia!</span>` : `<span class="small blk">${esc(e.egg.text)}</span><div class="pbar thin"><i style="width:${Math.min(100, 100 * e.egg.progress / e.egg.target)}%"></i></div>`}</div>
      ${e.egg.ready ? `<button class="primary small-btn" data-hatch="${esc(e.key)}">Wykluj</button>` : `<span class="muted">›</span>`}</div>`).join("");
  main().innerHTML = rpgNav() + `
  <div class="rtop"><span class="coins">${ic("paw", 18)}<b>${d.pets.length}</b> ${plW(d.pets.length, "pet", "pety", "petów")}</span><span class="cp">XP peta dziś <b>${d.xp_today} / ${d.xp_cap}</b></span></div>
  ${conf}${top}
  ${others.length ? `<div class="card"><h3>${act ? "POZOSTAŁE PETY" : "TWOJE PETY"} (${others.length})</h3><div class="list">${list}</div></div>` : ""}
  <div class="card"><h3>JAJKA (${d.eggs.length})</h3>${eggs ? `<div class="list">${eggs}</div>` : `<div class="muted small">Nie masz jajek. Jajka wypadają z dungeonów (pierwszy ukończony dungeon - na pewno) i rzadko z zadań.</div>`}</div>
  <details class="card small pool"><summary>Jak działają pety?</summary>
    <div>• Aktywny może być <b>jeden pet</b> - tylko on daje premie bojowe i zdobywa XP peta. Zmiana aktywnego peta nic nie kosztuje.</div>
    <div>• XP peta za nowe treningi: wpis ćwiczenia - 1 XP za każde ${d.rules.ex} XP z serii, ukończony dungeon +${d.rules.dg}, zadanie +${d.rules.quest}. Maks. ${d.xp_cap} XP peta dziennie.</div>
    <div>• Awans kosztuje ${d.rules.cost0} XP na poziomie 0 i o ${d.rules.step} więcej na każdym kolejnym. Maks. poziom ${d.rules.lvl_max}.</div>
    <div>• Premie rosną z jakością (×1,00 dla I do ×2,50 dla VI) i poziomem (+1% za poziom). Obowiązują limity statystyk postaci.</div>
    <div>• Jajko wykluwa peta tej samej jakości. Gatunek (1 z 9) poznasz przy wykluciu.</div>
    <div>• Cofnięcie wpisu jest zablokowane, gdy jego XP peta zużyto na awans albo był potrzebny do wyklucia jajka.</div>
    <div>• Peta nie można sprzedać. Usunięcie peta jest nieodwracalne. XP peta nie wpływa na XP postaci ani trening.</div></details>`;
  main().onclick = e => {
    const a = e.target.closest("[data-pack]"); if (a) { call("rpg_pet_ack", a.dataset.pack); return renderPets(); }
    const h = e.target.closest("[data-hatch]"); if (h) return petHatch(h.dataset.hatch);
    const on = e.target.closest("[data-pon]"); if (on) return petSetActive(on.dataset.pon);
    if (e.target.closest("#poff")) return petSetActive("");
    const p = e.target.closest("[data-pt]"); if (p) return petSheet(p.dataset.pt);
    const k = e.target.closest("[data-ek]"); if (k) return itemSheet(k.dataset.ek);
  };
}
function petSetActive(pid) {
  const r = call("rpg_pet_active", pid);
  if (!r.ok) return toast(r.error, 3500);
  FX.play("equip"); FX.vibrate(15);
  toast(pid ? "Pet jest teraz aktywny." : "Pet zdjęty - żaden pet nie jest aktywny.");
  closeSheet(); render();
}
function petSheet(pid) {
  const p = call("rpg_pet", pid);
  if (!p.ok) return toast(p.error, 3500);
  sheet(`<div class="petstage sheetpet" style="--qc:${p.qcolor}">${petSvg(p.art, "big", p.name)}</div>
    <h2 style="color:${p.qcolor};text-align:center">${esc(p.name)}</h2>
    <div class="muted small" style="text-align:center">${esc(p.spname)} · ${esc(p.spec)} · ${p.qsym} ${esc(p.qname)} · poziom ${p.lvl} / ${p.lvl_max}${p.active ? ` · <span class="pos">aktywny</span>` : ""}</div>
    <div class="card">${petXpBar(p)}<div class="small" style="margin-top:6px"><b>Premie</b> <span class="muted">(baza × jakość × poziom = ${esc(p.mult)})</span></div>${petBonus(p.bonus)}
      ${p.active ? "" : `<div class="muted small">Premie działają, gdy pet jest aktywny.</div>`}</div>
    <div class="card small"><b>${esc(p.ability.name)}</b> - ${esc(p.ability.text)}; odnowienie ${p.ability.cd} rundy.<div class="muted">Zdolność w pojedynkach - akcja „Zdolność peta”.</div></div>
    <div class="lore small">${esc(p.desc)}</div>
    <div class="muted small">Wykluty ${esc(p.at)}${p.dev ? " · z trybu developerskiego" : ""} · nie do sprzedania</div>
    <div class="btns">${p.active ? `<button id="ps0">Zdejmij</button>` : `<button class="primary" id="ps1">${ic("paw", 15)}Ustaw jako aktywnego</button>`}<button id="psn">Zmień imię</button></div>
    <div class="btns"><button id="psc">${ic("book", 15)}W kolekcji</button><button class="danger" id="psd">Usuń peta…</button></div>
    <div class="btns"><button id="psx">Zamknij</button></div>`, s => {
    $("#psx", s).onclick = closeSheet;
    if ($("#ps0", s)) $("#ps0", s).onclick = () => petSetActive("");
    if ($("#ps1", s)) $("#ps1", s).onclick = () => petSetActive(pid);
    $("#psn", s).onclick = () => petRename(p);
    $("#psd", s).onclick = () => petDelete(p);
    $("#psc", s).onclick = () => { closeSheet(); S.rsub = "collection"; render(); petDefSheet(p.species, p.q, p.lvl); };
  });
}
function petRename(p, after) {
  sheet(`<h2>${ic("paw", 22)}Imię peta</h2><div class="muted small">${esc(p.spname)} · ${esc(p.qname)} · maks. 20 znaków</div>
    <input id="pnm" maxlength="20" value="${esc(p.name)}" autocomplete="off">
    <div class="btns"><button id="pn0">Anuluj</button><button class="primary" id="pn1">Zapisz imię</button></div>`, s => {
    const inp = $("#pnm", s); inp.focus(); inp.select();
    $("#pn0", s).onclick = () => (after ? after() : petSheet(p.id));
    $("#pn1", s).onclick = async () => {
      S.saveFailed = false;
      const r = call("rpg_pet_rename", p.id, inp.value, smithToken());
      if (!r.ok) return toast(r.error, 3500);
      try { await S.saving; } catch (e) { S.saveFailed = true; }
      if (S.saveFailed) { call("rpg_pet_rollback", r.id); return infoSheet("Nie udało się zapisać", "Imię nie zostało zmienione."); }
      toast(`Imię zapisane: ${r.name}.`); render();
      if (after) after(); else petSheet(p.id);
    };
  });
}
/* Usunięcie - dwa potwierdzenia (rozdz. 13.1): nieodwracalne, pet nie wróci także przy łączeniu danych. */
function petDelete(p) {
  confirmSheet("Usunąć peta?", `${p.name} (${p.spname}, ${p.qname}, poziom ${p.lvl}) zniknie na zawsze.\n\nPeta nie da się odzyskać - ani z jajka, ani z kopii z drugiego telefonu. Jego XP i poziom przepadną.`, "Dalej…", () => {
    sheet(`<h2 class="neg">Na pewno usunąć peta „${esc(p.name)}”?</h2>
      <div class="dangerbox small">${ic("lock", 14)}<b>To jest nieodwracalne.</b> Usunięty pet „${esc(p.name)}” już nie wróci.</div>
      <div class="btns"><button class="primary" id="pd0">Nie usuwaj</button><button class="danger" id="pd1">Usuń na zawsze</button></div>`, s => {
      $("#pd0", s).onclick = () => petSheet(p.id);
      $("#pd1", s).onclick = async () => {
        S.saveFailed = false;
        const r = call("rpg_pet_delete", p.id);
        if (!r.ok) return toast(r.error, 3500);
        try { await S.saving; } catch (e) { S.saveFailed = true; }
        if (S.saveFailed) { call("rpg_pet_rollback", r.id); return infoSheet("Nie udało się zapisać", "Pet nie został usunięty."); }
        closeSheet(); toast(`Pet „${p.name}” został usunięty.`, 3500); render();
      };
    });
  });
}
/* Wyklucie: zapis zdarzenia → dopiero po potwierdzonym zapisie animacja (jajko drży, pęka, błysk, pojawia się pet)
   i karta nowego peta z możliwością nadania imienia. Bez „Animacji RPG” - karta od razu. */
async function petHatch(key) {
  if (RPG.hatching) return;
  RPG.hatching = true;
  try {
    S.saveFailed = false;
    const r = call("rpg_pet_hatch", key);
    if (!r.ok) return toast(r.error, 4000);
    try { await S.saving; } catch (e) { S.saveFailed = true; }
    if (S.saveFailed) { call("rpg_pet_rollback", r.id); return infoSheet("Nie udało się zapisać", "Wyklucie zostało anulowane - jajko jest nadal w ekwipunku."); }
    rpgSync();                                         // Beta 1.10: nowy pet widoczny pod oknem od razu
    rpgIcons(["special_EGG", "pet_" + r.pet.species]);
    hatchAnim(r.egg_q, r.pet, () => hatchDone(r));
  } finally { RPG.hatching = false; }
}
function hatchAnim(q, pet, then) {
  if (!smithAnimOK()) { FX.play("hatch"); return then(); }
  const qc = (S.rq || {})[q] || "#f6bd47";
  const egg = RPG.icons.special_EGG || [];
  sheet(`<div class="hatchanim" aria-label="Wyklucie peta" style="--qc:${qc}"><svg viewBox="0 0 200 180" aria-hidden="true">
      <g class="rays">${Array.from({ length: 12 }, (_, i) => `<polygon points="100,100 ${(100 + 100 * Math.cos(i * Math.PI / 6)).toFixed(1)},${(100 + 100 * Math.sin(i * Math.PI / 6)).toFixed(1)} ${(100 + 100 * Math.cos(i * Math.PI / 6 + .16)).toFixed(1)},${(100 + 100 * Math.sin(i * Math.PI / 6 + .16)).toFixed(1)}" fill="var(--qc)" opacity=".3"/>`).join("")}</g>
      <g class="newpet">${petSvg(pet.art, "", pet.name).replace("<svg ", '<svg x="52" y="40" width="96" height="96" ')}</g>
      <g class="egg"><svg x="52" y="34" width="96" height="96" viewBox="0 0 64 64">${lowPoly(egg)}</svg>
        <g class="cracks" fill="none" stroke="#5a4632" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
          <polyline class="c1" points="78,86 88,96 96,88 106,99 114,90 122,98"/><polyline class="c2" points="96,88 92,74 98,64"/><polyline class="c3" points="114,90 120,108 113,118"/></g></g>
    </svg><div class="muted small">Jajko pęka…</div></div>`);
  const svg = $("#sheet .hatchanim svg");
  [200, 650, 1050].forEach((t, i) => setTimeout(() => { FX.play("crack"); FX.vibrate(12 + 6 * i); }, t));
  setTimeout(() => {
    FX.play("hatch"); FX.vibrate([20, 30, 50]);
    if (svg) { const b = svg.getBoundingClientRect(); FX.burst("hatch", { x: b.left + b.width / 2, y: b.top + b.height * .55, color: qc }); }
  }, 1500);
  setTimeout(then, 2500);
}
function hatchDone(r) {
  const p = r.pet;
  sheet(`<div class="petstage sheetpet pop" style="--qc:${p.qcolor}">${petSvg(p.art, "big", p.name)}</div>
    <h2 style="text-align:center">Wykluł się ${esc(p.spname.toLowerCase())}!</h2>
    <div class="small" style="text-align:center"><b style="color:${p.qcolor}">${p.qsym} · ${esc(p.qname)}</b> · ${esc(p.spec)}${r.activated ? ` · <span class="pos">ustawiony jako aktywny</span>` : ""}</div>
    <div class="card"><div class="small"><b>Premie na poziomie 0</b></div>${petBonus(p.bonus)}</div>
    <div class="lore small">${esc(p.desc)}</div>
    <div class="small"><b>Nadaj imię</b> <span class="muted">(możesz zmienić później)</span></div>
    <input id="hnm" maxlength="20" value="${esc(p.name)}" autocomplete="off">
    <div class="btns"><button id="hn0">Zostaw „${esc(p.name)}”</button><button class="primary" id="hn1">Zapisz imię</button></div>`, s => {
    $("#hn0", s).onclick = closeSheet;
    $("#hn1", s).onclick = async () => {
      const v = $("#hnm", s).value;
      if (!v.trim() || v.trim() === p.name) return closeSheet();
      S.saveFailed = false;
      const x = call("rpg_pet_rename", p.id, v, smithToken());
      if (!x.ok) return toast(x.error, 3500);
      try { await S.saving; } catch (e) { S.saveFailed = true; }
      if (S.saveFailed) { call("rpg_pet_rollback", x.id); return infoSheet("Nie udało się zapisać", "Imię nie zostało zmienione (pet jest już Twój)."); }
      closeSheet(); toast(`Witaj, ${x.name}!`, 3000); render();
    };
  });
}
/* Karta peta w kolekcji: każda jakość i poziom 0-30 bez posiadania. */
function petDefSheet(species, q, lvl) {
  const x = call("rpg_pet_def", species, q || 0, lvl || 0);
  if (!x.ok) return toast(x.error, 3000);
  rpgIcons([x.id]);
  const gray = !x.found.includes(x.q);
  sheet(`<div class="ihead">${itemIcon(x.id, x.q, { gray, cls: "big" })}<div class="grow"><h2 style="color:${x.qcolor}">${esc(x.name)}</h2>
      <div class="small"><b style="color:${x.qcolor}">${x.qsym} · ${esc(x.qname)}</b> · poziom ${x.lvl}/${x.lvl_max} · mnożnik ${esc(x.mult)}</div>
      <div class="muted small">Pet · ${esc(x.spec)}${gray ? " · jeszcze nie wykluty w tej jakości" : ""}</div></div></div>
    <div class="chips">${x.qualities.map(qq => `<button class="chip ${qq === x.q ? "on" : ""}" data-q="${qq}"><i class="qdot" style="background:${S.rq[qq]}"></i>${["", "I", "II", "III", "IV", "V", "VI"][qq]}</button>`).join("")}</div>
    <div class="setrow"><div class="row"><span class="grow">Poziom peta</span><b id="pdl">${x.lvl}</b></div><input type="range" id="pdlv" min="0" max="${x.lvl_max}" step="1" value="${x.lvl}" style="--v:${100 * x.lvl / x.lvl_max}%"></div>
    <div class="card"><div class="small"><b>Premie</b></div>${petBonus(x.bonus)}</div>
    <div class="card small"><b>${esc(x.ability.name)}</b> - ${esc(x.ability.text)}; odnowienie ${x.ability.cd} rundy.</div>
    <div class="lore small">${esc(x.desc)}</div>
    <div class="muted small">Pety nie mają ceny - nie można ich sprzedać. Pet wykluwa się z jajka tej samej jakości.</div>
    <div class="btns"><button id="pdx">Zamknij</button></div>`, s => {
    $("#pdx", s).onclick = closeSheet;
    s.querySelectorAll("[data-q]").forEach(b => (b.onclick = () => petDefSheet(species, +b.dataset.q, x.lvl)));
    const r = $("#pdlv", s);
    r.oninput = () => { $("#pdl", s).textContent = r.value; r.style.setProperty("--v", 100 * r.value / x.lvl_max + "%"); };
    r.onchange = () => petDefSheet(species, x.q, +r.value);
  });
}

/* ---------------- DRZEWKO UMIEJĘTNOŚCI (v3.0 Beta 1.5, rozdz. 18) ----------------
   Warunki, punkty, limity i premie liczy rdzeń (fitrpg_rpg_skills.py) z historii treningów - tu tylko widok. */
const TREE_ST = { active: ["pos", "tick"], ready: ["gold", "star"], nopoints: ["muted", "star"], deps: ["muted", "lock"],
                  locked: ["muted", "lock"], off: ["neg", "info"] };
function renderTree() {
  const t = RPG.tree = call("rpg_tree");
  const node = n => {
    const [c, i] = TREE_ST[n.status], fr = Math.min(...n.prog.map(x => x.frac));
    return `<div class="item tap tnode ${n.status}" data-tn="${n.id}"><span class="tic ${c}">${ic(i, 18)}</span>
      <div class="nm"><b>${esc(n.name)}</b><span class="small blk muted">${esc(n.cond)}</span><span class="small blk ${n.status === "active" ? "pos" : ""}">${esc(n.bonus)}</span>
      ${n.status === "active" ? "" : `<span class="small blk ${n.met ? "pos" : ""}">${esc(n.prog.map(p => p.text).join(" · "))}</span><div class="pbar thin"><i style="width:${Math.round(100 * fr)}%"></i></div>`}</div>
      ${n.status === "ready" ? `<button class="primary small-btn" data-ton="${n.id}">Aktywuj</button>` : `<span class="muted">›</span>`}</div>`;
  };
  main().innerHTML = rpgNav() + `
  <div class="rtop"><span class="coins">${ic("tree", 18)}<b>${t.free}</b> ${plW(t.free, "wolny punkt", "wolne punkty", "wolnych punktów")}</span><span class="cp">użyte <b>${t.used} / ${t.total}</b></span></div>
  <div class="card small">Punkt startowy + 1 punkt za każde 2 poziomy postaci - liczone z całego XP, także sprzed włączenia RPG (maks. ${t.max}). Twój poziom: <b>${t.lvl_now}</b>${t.total < t.max ? ` · następny punkt na poziomie <b>${t.next_lvl}</b>` : ""}.
    <div class="muted">Warunki spełniasz prawdziwymi wynikami z historii (także sprzed RPG). Premie działają w walce, nie zmieniają XP.</div>
    ${t.bonus ? `<div class="pos" style="margin-top:4px">${ic("tree", 13)}Premie drzewka: ${esc(t.bonus)}</div>` : ""}</div>
  ${t.branches.map(b => `<details class="card tbranch" ${RPG.topen === b.id ? "open" : ""} data-tb="${b.id}"><summary><b>${ic(b.icon, 16)} ${esc(b.name)}</b> <span class="muted small">aktywne ${b.active}/10 · gotowe ${b.nodes.filter(n => n.status === "ready").length}</span></summary>
    <div class="list">${b.nodes.map(node).join("")}</div></details>`).join("")}
  <div class="card small"><b>Reset drzewka</b> - zwraca wszystkie punkty, spełnione warunki zostają. Koszt: <b>${t.reset_cost ? monet(t.reset_cost) : "bezpłatny (pierwszy)"}</b>.
    <div class="muted">Limity premii z drzewka: ${esc(t.caps)}.</div>
    <div class="btns"><button id="treset" ${t.used ? "" : "disabled"}>Resetuj drzewko…</button></div></div>`;
  main().querySelectorAll("details[data-tb]").forEach(d => d.addEventListener("toggle", () => { if (d.open) RPG.topen = d.dataset.tb; }));
  main().onclick = e => {
    const on = e.target.closest("[data-ton]"); if (on) return treeOn(on.dataset.ton);
    const n = e.target.closest("[data-tn]"); if (n) return treeSheet(n.dataset.tn);
    if (e.target.closest("#treset")) return treeReset();
  };
}
function treeSheet(id) {
  const n = RPG.tree.branches.flatMap(b => b.nodes).find(x => x.id === id);
  if (!n) return;
  const [c, i] = TREE_ST[n.status];
  sheet(`<h2>${ic("tree", 22)}${esc(n.name)} <span class="muted small">${n.id}</span></h2>
    <div class="small ${c}">${ic(i, 14)}${esc(n.why)}</div>
    <div class="card small"><b>Warunek:</b> ${esc(n.cond)}${n.prog.map(p => `<div class="row"><span class="grow ${p.ok ? "pos" : ""}">${esc(p.text)}</span></div><div class="pbar thin"><i style="width:${Math.round(100 * p.frac)}%"></i></div>`).join("")}</div>
    <div class="card small"><b>Premia:</b> <span class="pos">${esc(n.bonus)}</span>${n.deps.length ? `<div class="muted">Wymaga ${n.any_dep ? "jednej z" : ""}: ${esc(n.deps.join(", "))}</div>` : ""}
      ${n.badge ? `<div class="muted">Powiązana odznaka: ${esc(n.badge.name)}${n.badge.tier ? ` (${esc(n.badge.tier)})` : " - jeszcze nie zdobyta"}</div>` : ""}</div>
    <div class="btns">${n.status === "ready" ? `<button class="primary" id="tsn">Aktywuj (1 punkt)</button>` : ""}<button id="tsx">Zamknij</button></div>`, s => {
    $("#tsx", s).onclick = closeSheet;
    if ($("#tsn", s)) $("#tsn", s).onclick = () => { closeSheet(); treeOn(id); };
  });
}
async function treeOn(id) {
  S.saveFailed = false;
  const r = call("rpg_tree_on", id, smithToken());
  if (!r.ok) return toast(r.error, 4000);
  try { await S.saving; } catch (e) { S.saveFailed = true; }
  if (S.saveFailed) { call("rpg_smith_rollback", r.id); return infoSheet("Nie udało się zapisać", "Umiejętność nie została aktywowana."); }
  FX.play("runeGood"); FX.vibrate(20); toast(`Aktywna umiejętność: ${r.name}.`); renderTree();
}
function treeReset() {
  const t = RPG.tree;
  confirmSheet("Resetować drzewko?", `Wszystkie ${t.used} ${plW(t.used, "punkt wróci", "punkty wrócą", "punktów wróci")} do wydania. Spełnione warunki zostają.\nKoszt: ${t.reset_cost ? monet(t.reset_cost) : "bezpłatnie (pierwszy reset)"}.\nKażdy kolejny reset kosztuje o 500 monet więcej.`, "Resetuj", async () => {
    S.saveFailed = false;
    const r = call("rpg_tree_reset", smithToken());
    if (!r.ok) return toast(r.error, 4000);
    try { await S.saving; } catch (e) { S.saveFailed = true; }
    if (S.saveFailed) { call("rpg_smith_rollback", r.id); return infoSheet("Nie udało się zapisać", "Reset został anulowany."); }
    FX.play("magic"); toast("Drzewko zresetowane - punkty wróciły."); renderTree();
  });
}

/* ---------------- v3.0 Beta 1.13: WŁASNE DUNGEONY (specyfikacja naprawcza, rozdz. E; ekrany z Bety 1.11) ----------------
   Walidacja, zapis, ocena poziomu dla profilu i import liczy Python (fitrpg_rpg_dungeons.py, rpg_cdg_*). Tu: lista
   (wirtualizowana - szablonów może być bardzo dużo), podgląd, kreator, udostępnianie kodem QR / plikiem i import.
   Przejście to ten sam ekran co we wbudowanych dungeonach (renderRun) - z kopią etapów i poziomem ustalonym na starcie. */
const dgSrcSeg = () => `<div class="seg seg3" id="dgsrc">${[["builtin", "Wbudowane"], ["own", "Moje"], ["imp", "Zaimportowane"]]
  .map(([k, l]) => `<button data-ds="${k}" class="${(S.dgsrc || "builtin") === k ? "on" : ""}">${l}</button>`).join("")}</div>`;
const CDG_SORT = [["new", "Ostatnio zmienione"], ["name", "Nazwa"], ["min", "Czas"], ["n", "Liczba etapów"]];
const cdgRow = (x, i, pos) => `<div class="item tap vrow${i % 2 ? " odd" : ""}" data-cd="${esc(x.id)}" style="${pos}">
    <div class="nm"><b${x.color ? ` style="color:${x.color}"` : ""}>${esc(x.name)}</b><span class="muted small blk">${esc(x.cat)} · ${x.n} ${plW(x.n, "etap", "etapy", "etapów")}${x.broken ? ` · <span class="neg">wymaga aktualizacji</span>` : x.fix && x.fix.length ? ` · <span class="neg">do poprawy (zasady 1.13)</span>` : ` · ~${x.min} min`}${x.tname ? ` · <b style="color:${x.color}">${esc(x.tname)}</b> <span class="muted">${x.score}/100</span>` : ""}${x.reeval ? ` · <span class="gold">nowa ocena</span>` : ""}${x.rec ? ` · rekord ${esc(x.rec)}` : ""}</span></div>
    ${x.used ? `<span class="green small" style="flex:none">${ic("check", 14)} dziś</span>` : `<span class="muted">›</span>`}</div>`;
function renderCdgList() {
  const info = call("rpg_cdg_info"), src = S.dgsrc, q = RPG.cdq = RPG.cdq || { text: "", cat: "", sort: "new" };
  RPG.cdgCats = info.cats;
  main().innerHTML = rpgNav() + dgSrcSeg() + `<div class="card">
      <div class="row"><b class="grow">${src === "own" ? "MOJE DUNGEONY" : "ZAIMPORTOWANE DUNGEONY"}</b><span class="muted small">zapisane: ${info.total} / ${info.max}</span></div>
      <div class="small ${info.reward && info.full < info.cap ? "pos" : "muted"}" style="margin-top:4px">${info.reward && info.full < info.cap ? "Dziś czeka pełna nagroda za własny dungeon (premia za ukończenie i łup) - za pierwszy ukończony dziś z własnych." : info.reward ? `Dzienny limit pełnych nagród za dungeony (${info.cap}) wykorzystany - dziś tylko XP za ćwiczenia.` : "Dzisiejszą pełną nagrodę za własny dungeon już odebrano - kolejne dziś dają zwykłe XP za ćwiczenia."}</div>
      <div class="muted small">Nowe albo zmienione dziś: ${info.edits}/${info.edits_max}</div>
      <div class="btns">${src === "own" ? `<button class="primary" id="cdnew">${ic("plus", 16)}Nowy dungeon</button>` : ""}<button id="cdimp">${ic("qr", 16)}Importuj</button></div></div>
    <div class="card"><input id="cdq" type="search" placeholder="Szukaj: nazwa, opis albo ćwiczenie…" value="${esc(q.text)}">
      <div class="row" style="margin-top:8px"><select id="cdcat">${opts(info.cats, q.cat, "Kategoria: wszystkie")}</select>
        <select id="cdsort" aria-label="Sortowanie">${CDG_SORT.map(([k, l]) => `<option value="${k}" ${q.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div class="muted small" id="cdcnt" style="margin-top:6px"></div></div>
    <div class="list vlist" id="cdlist"></div>
    <div class="muted small" style="padding:8px 4px">Ranga (Brąz-Elita) każdego dungeonu jest obliczana dla Ciebie - z Twoich rekordów z ostatnich 180 dni, nie z XP - i zmienia się razem z Twoimi możliwościami. Platyna i Elita wymagają długiego, zróżnicowanego dungeonu (min. 35 / 50 min, kilka partii mięśni). Autor nie ustala rangi ani nagród.</div>`;
  RPG.cdL = vlist($("#cdlist"), { cols: 1, rowH: 66, cell: cdgRow,
    empty: `<div class="item muted">${q.text || q.cat ? "Brak dungeonów dla tych filtrów." : src === "own" ? "Nie masz jeszcze własnych dungeonów - dotknij „Nowy dungeon”." : "Brak zaimportowanych dungeonów - zaimportuj kod QR albo plik od znajomego."}</div>` });
  const reload = reset => { RPG.cdL.set(RPG.cdSrc = vPy("cdg", { src, cat: q.cat, text: q.text, sort: q.sort }, 30), reset); $("#cdcnt").textContent = `Dungeonów: ${RPG.cdSrc.total}`; };
  reload(false);
  let tm = 0;
  $("#cdq").oninput = e => { q.text = e.target.value; clearTimeout(tm); tm = setTimeout(() => reload(true), 150); };
  $("#cdcat").onchange = e => { q.cat = e.target.value; reload(true); };
  $("#cdsort").onchange = e => { q.sort = e.target.value; reload(true); };
  main().onclick = e => {
    const ds = e.target.closest("[data-ds]"); if (ds) { S.dgsrc = ds.dataset.ds; return render(); }
    if (e.target.closest("#cdnew")) return cdgEdit(null);
    if (e.target.closest("#cdimp")) return cdgImportSheet();
    const it = e.target.closest("[data-cd]"); if (it) { S.cdg = it.dataset.cd; render(); window.scrollTo(0, 0); }
  };
  betaInfo("rpg_cdg", "Własne dungeony");
}
function cdgPreview() {
  const p = call("rpg_cdg_get", S.cdg);
  if (!p.ok) { S.cdg = null; toast(p.error, 3500); return renderCdgList(); }
  const bad = p.broken.length > 0;
  main().innerHTML = rpgNav() + `<button class="ghost back" id="cdback">‹ ${p.src === "imp" ? "Zaimportowane" : "Moje dungeony"}</button>
  <div class="card"><h2${p.color ? ` style="color:${p.color}"` : ""}>${esc(p.name)}</h2>
    ${p.desc ? `<div class="small">${esc(p.desc)}</div>` : ""}
    <div class="small muted">${esc(p.cat)} · własny dungeon${p.src === "imp" ? " · zaimportowany" : ""}${p.owner ? ` · autor: ${esc(p.owner)}` : ""}</div>
    ${bad ? `<div class="small lockwhy neg" style="margin-top:8px">${ic("info", 14)}Szablon wymaga aktualizacji - etap ${p.broken.join(", ")}: tego ćwiczenia nie ma w bazie tej wersji aplikacji. Edytuj dungeon i wybierz inne ćwiczenie.</div>`
      : p.fix && p.fix.length ? `<div class="small lockwhy neg" style="margin-top:8px">${ic("info", 14)}Szablon zapisany wg starszych zasad - trzeba go poprawić (Edytuj): ${esc(p.fix[0])}</div>`
      : `<div class="cdtier"><b>Ranga dla Ciebie: <span style="color:${p.color}">${esc(p.tname)}</span></b> <span class="muted small">wynik ${p.score}/100${p.prelim ? " · część etapów szacowana" : ""}</span>
        ${p.reeval ? `<div class="small gold">Dungeon z wcześniejszej bety - oceniony od nowa (1.13). Stara ranga nie obowiązuje.</div>` : ""}
        <div class="small cdscore">objętość ${p.volume} · intensywność ${p.intensity} · czas ${p.duration}${p.est.length ? ` · szacowane etapy: ${p.est.join(", ")}` : ""}</div>
        ${p.why.length ? `<div class="small muted">${p.why.map(w => esc(w)).join("<br>")}</div>` : ""}
        <div class="muted small">Ranga obliczona z Twoich rekordów z ostatnich 180 dni (nie z XP).${p.prelim ? " Ćwiczenia bez Twoich wyników liczone ostrożnie - jakby były łatwiejsze." : ""} Przy kolejnym podejściu może być inna, jeśli zmienią się Twoje możliwości.</div></div>`}</div>
  <div class="list">${p.stages.map((s, i) => `<div class="item ${s.bad ? "" : "tap"}"${s.bad ? "" : ` data-sx="${s.ex}"`}><span class="muted" style="flex:none;width:22px">${i + 1}.</span><div class="nm">${esc(s.name)}${s.bad ? `<span class="neg small">usunięte z bazy ćwiczeń</span>` : `<span class="muted small exinfo">${ic("info", 13)} dotknij, aby zobaczyć opis</span>`}</div><b style="flex:none">${esc(s.text)}</b></div>`).join("")}</div>
  ${bad || (p.fix && p.fix.length) ? "" : `<div class="card" style="margin-top:10px">
    <div class="small" style="margin:2px 0">Maks. XP: ~${p.xp}  (etapy ~${p.base}, premia za ukończenie ×${p.mult.toFixed(2)}${p.xp_k < 1 ? ` × ${p.xp_k.toFixed(2)} - krótki dungeon` : ""})</div>
    <div class="small" style="margin:2px 0">Szacowany czas (z katalogu ćwiczeń): ~${p.minutes} min · łup przy takim czasie: ${p.loot}%</div>
    <div class="small" style="margin:2px 0">Rekord czasu: ${esc(p.rec || "brak")} · pokonano: ${p.clears}×</div>
    <div class="small ${p.reward ? "pos" : "muted"}" style="margin:2px 0">${p.reward ? "Dzisiejsza nagroda za własny dungeon: dostępna" : "Dzisiejszą nagrodę za własny dungeon już odebrano - dziś tylko XP za ćwiczenia"}</div>
    <div class="muted small" style="margin-top:4px">Zasady: ten dungeon - 1 podejście dziennie; pełna nagroda za 1 własny dungeon dziennie (i razem z wbudowanymi maks. 2). Łup zależy od czasu przejścia (< 10 min 25%, < 20 min 50%, < 35 min 75%). Czas mierzy aplikacja - zaznaczaj etapy na bieżąco. Poddanie się zachowuje XP za ukończone etapy, bez premii.</div></div>
  <button class="primary wide" id="cdgo" ${p.used ? "disabled" : ""}>${p.used ? "PODEJŚCIE WYKORZYSTANE – RESET O PÓŁNOCY" : "WEJDŹ DO DUNGEONU"}</button>`}
  <div class="btns"><button id="cded">${ic("pencil", 15)}Edytuj</button><button id="cdcp">Kopiuj</button><button id="cdsh">${ic("share", 15)}Udostępnij</button></div>
  <div class="btns"><button class="danger" id="cddel">Usuń</button></div>`;
  main().onclick = e => {
    if (e.target.closest("#cdback")) { S.cdg = null; render(); return; }
    const it = e.target.closest("[data-sx]"); if (it) return exInfoSheet(+it.dataset.sx);
    if (e.target.closest("#cded")) return cdgEdit(p);
    if (e.target.closest("#cdcp")) {
      const r = call("rpg_cdg_copy", p.id); if (!r.ok) return toast(r.error, 3500);
      toast("Utworzono kopię w „Moje”."); S.dgsrc = "own"; S.cdg = r.id; render(); return window.scrollTo(0, 0);
    }
    if (e.target.closest("#cdsh")) return cdgShare(p.id);
    if (e.target.closest("#cddel")) return confirmSheet("Usunąć dungeon?", `„${p.name}” zniknie z listy (po połączeniu danych także z drugiego telefonu). Historia treningów i zdobyte nagrody zostają bez zmian.`, "Usuń", () => {
      const r = call("rpg_cdg_delete", p.id); if (!r.ok) return toast(r.error, 3500);
      S.cdg = null; toast("Dungeon usunięty."); render();
    });
    if (e.target.closest("#cdgo") && !p.used) confirmSheet("Wejść do dungeonu?", `${p.name}\n\nRanga dla Ciebie: ${p.tname} (${p.score}/100) - zostaje taka do końca tej wyprawy.\nPodejście liczy się od startu (1 dziennie na ten dungeon). Czas mierzy aplikacja.${p.reward ? "" : "\n\nDzisiejszą pełną nagrodę za własny dungeon już odebrano - tym razem tylko XP za ćwiczenia."}`, "Wchodzę!", () => {
      const r = call("rpg_cdg_start", p.id, devId());
      if (!r.ok) { if (r.active) { setRun(runFromServer(r.active)); S.cdg = null; render(); } return toast(r.error, 5000); }
      const R = runFromServer(r); R.cdg = r.tid; setRun(R);
      refreshHeader(); render(); window.scrollTo(0, 0);
    }, false);
  };
}
/* kreator: szkic w S.cdgEdit (zostaje przy przełączaniu zakładek); walidacja i ocena na bieżąco z Pythona */
function cdgEdit(p) {
  S.cdgEdit = p ? { id: p.id, n: p.name, d: p.desc || "", c: p.cat, s: p.s.map(x => x.slice()), dirty: false }
                : { id: "", n: "", d: "", c: "Mieszany", s: [], dirty: false };
  render(); window.scrollTo(0, 0);
}
const cdgStageRow = (s, i, v, n) => `<div class="cdstage" data-i="${i}">
    <div class="row"><span class="muted" style="flex:none;width:20px">${i + 1}.</span><b class="grow exname" data-sx="${v.ex || ""}">${esc(v.name || "")} ${v.ex ? ic("info", 13) : ""}</b>
      <button class="ghost icbtn" data-mv="-1" aria-label="Etap wyżej" ${i ? "" : "disabled"}>${ic("chevU", 16)}</button>
      <button class="ghost icbtn" data-mv="1" aria-label="Etap niżej" ${i < n - 1 ? "" : "disabled"}>${ic("chevD", 16)}</button>
      <button class="ghost icbtn" data-rm="1" aria-label="Usuń etap">${ic("close", 16)}</button></div>
    <div class="row cdctl">${v.fixed ? `<span class="muted small">1 seria</span>` : `<span class="small">Serie</span><button class="ghost icbtn" data-st="-1" aria-label="Mniej serii">${ic("minus", 14)}</button><b class="cdsets">${s[1]}</b><button class="ghost icbtn" data-st="1" aria-label="Więcej serii">${ic("plus", 14)}</button>`}
      <span class="grow"></span>${v.fixed ? "" : `<span class="small">×</span>`}<input class="cdamt" data-am="${i}" inputmode="decimal" value="${esc(String(s[2]))}" aria-label="Ilość"><span class="small cdunit">${esc(v.unit || "")}</span></div>
    <div class="small ${v.error ? "neg" : "muted"} cdtxt">${esc(v.error || ((v.text || "") + ((v.needs || []).includes("kg") ? " · ciężar wpiszesz w trakcie" : "") + (v.req_t ? " · czas wpiszesz w trakcie" : "")))}</div></div>`;
function cdgEditor() {
  const E = S.cdgEdit, cats = RPG.cdgCats || (RPG.cdgCats = call("rpg_cdg_info").cats);
  main().innerHTML = rpgNav() + `<button class="ghost back" id="cdeback">‹ Anuluj</button>
    <div class="card"><h3>${E.id ? "EDYCJA DUNGEONU" : "NOWY DUNGEON"}</h3>
      <label class="small" for="cdn">Nazwa (maks. 40 znaków)</label><input id="cdn" maxlength="40" value="${esc(E.n)}" autocomplete="off">
      <label class="small" for="cdd" style="display:block;margin-top:8px">Krótki opis (opcjonalnie, maks. 160 znaków)</label><textarea id="cdd" maxlength="160" rows="2">${esc(E.d)}</textarea>
      <label class="small" for="cdc" style="display:block;margin-top:8px">Kategoria</label><select id="cdc">${cats.map(c => `<option ${c === E.c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
    <div class="card"><h3 id="cdsth"></h3><div id="cdst"></div>
      <div class="btns"><button id="cdadd">${ic("plus", 15)}Dodaj etap</button></div>
      <div class="muted small">2-8 etapów z bazy ćwiczeń (każdy to realna praca), najwyżej 2 z tym samym ćwiczeniem, 1-5 serii (cardio i dystans - 1 odcinek). Czas dungeonu liczy aplikacja z ćwiczeń - nie ma wpływu na rangę inaczej niż przez bramki czasu. Ciężar i czas biegu wpisujesz w trakcie przejścia. Maks. 3 nowe albo zmienione dungeony dziennie.</div></div>
    <div class="card" id="cdpv"></div>
    <div class="btns"><button id="cdx">Anuluj</button><button class="primary" id="cdok">${ic("check", 15)}Zapisz</button></div>`;
  cdgEdRefresh(true);
  let tm = 0;
  const later = () => { clearTimeout(tm); tm = setTimeout(() => cdgEdRefresh(false), 250); };
  $("#cdn").oninput = e => { E.n = e.target.value; E.dirty = true; later(); };
  $("#cdd").oninput = e => { E.d = e.target.value; E.dirty = true; };
  $("#cdc").onchange = e => { E.c = e.target.value; E.dirty = true; };
  $("#cdst").oninput = e => { const a = e.target.closest("[data-am]"); if (!a) return; E.s[+a.dataset.am][2] = a.value.replace(",", "."); E.dirty = true; later(); };
  $("#cdst").onchange = e => { if (e.target.closest("[data-am]")) cdgEdRefresh(true); };
  main().onclick = e => {
    if (e.target.closest("#cdeback") || e.target.closest("#cdx")) return cdgEdClose();
    if (e.target.closest("#cdadd")) return cdgExPick();
    if (e.target.closest("#cdok")) return cdgEdSave();
    const x = e.target.closest("[data-sx]"); if (x && x.dataset.sx) return exInfoSheet(+x.dataset.sx);
    const row = e.target.closest("[data-i]"); if (!row) return;
    const i = +row.dataset.i, mv = e.target.closest("[data-mv]"), rm = e.target.closest("[data-rm]"), st = e.target.closest("[data-st]");
    if (mv && !mv.disabled) { const j = i + +mv.dataset.mv; [E.s[i], E.s[j]] = [E.s[j], E.s[i]]; }
    else if (rm) E.s.splice(i, 1);
    else if (st) E.s[i][1] = Math.max(1, Math.min(5, +E.s[i][1] + +st.dataset.st));
    else return;
    E.dirty = true; FX.play("tap"); cdgEdRefresh(true);
  };
}
function cdgEdRefresh(stages) {
  const E = S.cdgEdit; if (!E || !$("#cdst")) return;
  const pv = call("rpg_cdg_preview", JSON.stringify({ n: E.n, d: E.d, c: E.c, s: E.s }));
  if (stages) $("#cdst").innerHTML = E.s.length ? E.s.map((s, i) => cdgStageRow(s, i, pv.stages[i] || {}, E.s.length)).join("") : `<div class="muted small" style="padding:6px 0">Brak etapów - dotknij „Dodaj etap”.</div>`;
  $("#cdsth").textContent = `ETAPY (${E.s.length} / 8)`;
  $("#cdadd").disabled = E.s.length >= 8;
  $("#cdpv").innerHTML = pv.tname
    ? `<b>Ranga dla Ciebie: <span style="color:${pv.color}">${esc(pv.tname)}</span></b> <span class="muted small">wynik ${pv.score}/100${pv.prelim ? " · część etapów szacowana" : ""}</span>
       <div class="small">~${pv.minutes} min · maks. ~${pv.xp} XP · łup ${pv.loot}%</div>${pv.why.length ? `<div class="small muted">${pv.why.map(w => esc(w)).join("<br>")}</div>` : ""}<div class="muted small">Obliczona z Twoich rekordów - nie wybiera jej autor. U innej osoby ten sam dungeon może mieć inną rangę.</div>`
    : `<b>Jeszcze nie można zapisać</b>${pv.errors.map(x => `<div class="small neg">${esc(x)}</div>`).join("")}${pv.minutes ? `<div class="muted small">Szacowany czas: ~${pv.minutes} min</div>` : ""}`;
  $("#cdok").disabled = !pv.tname;
}
function cdgEdClose() {
  const E = S.cdgEdit;
  const go = () => { S.cdgEdit = null; render(); window.scrollTo(0, 0); };
  if (E && E.dirty) return confirmSheet("Porzucić zmiany?", "Niezapisane zmiany w dungeonie przepadną.", "Porzuć", () => go());
  go();
}
function cdgEdSave() {
  const E = S.cdgEdit;
  const r = call("rpg_cdg_save", JSON.stringify({ n: E.n, d: E.d, c: E.c, s: E.s }), E.id || "");
  if (!r.ok) return toast(r.error, 4000);
  FX.play("save"); toast(E.id ? "Zapisano zmiany." : "Dungeon zapisany w „Moje”.");
  if (!E.id) S.dgsrc = "own";
  S.cdgEdit = null; S.cdg = r.id; render(); window.scrollTo(0, 0);
}
function cdgExPick() {
  let text = "";
  sheet(`<h2>${ic("plus", 22)}Wybierz ćwiczenie</h2>
    <input id="cxq" type="search" placeholder="Szukaj ćwiczenia (też: dips, bench, plank)…" autocomplete="off">
    <div class="list" id="cxl" style="max-height:52vh;overflow:auto"></div>
    <div class="btns"><button id="cx0">Zamknij</button></div>`, s => {
    const fill = () => {
      const r = call("rpg_cdg_ex", text, 0);
      $("#cxl", s).innerHTML = r.rows.map(x => `<div class="item tap" data-ce="${x.id}"><div class="nm"><b>${esc(x.name)}</b><span class="muted small blk">${esc(x.group)} · ${x.fixed ? "" : `${x.default[1]} × `}${esc(String(x.default[2]))} ${esc(x.unit)}</span></div><span class="muted">›</span></div>`).join("")
        + (r.total > r.rows.length ? `<div class="muted small" style="padding:8px">Pokazano ${r.rows.length} z ${r.total} - zawęź wyszukiwanie.</div>` : "")
        || `<div class="item muted">Brak ćwiczeń dla tego wyszukiwania.</div>`;
    };
    fill();
    let tm = 0;
    $("#cxq", s).oninput = e => { text = e.target.value; clearTimeout(tm); tm = setTimeout(fill, 150); };
    $("#cx0", s).onclick = closeSheet;
    $("#cxl", s).onclick = e => {
      const it = e.target.closest("[data-ce]"); if (!it) return;
      const r = call("rpg_cdg_stage_new", +it.dataset.ce); if (!r.ok) return toast(r.error, 3000);
      S.cdgEdit.s.push(r.s); S.cdgEdit.dirty = true; closeSheet(); FX.play("tap"); cdgEdRefresh(true);
    };
  });
}
function cdgShare(tid) {
  const r = call("rpg_cdg_export", tid);
  if (!r.ok) return toast(r.error, 3500);
  sheet(`<h2>${ic("share", 22)}Udostępnij dungeon</h2>
    <div class="small">Na drugim telefonie: RPG → Dungeony → Zaimportowane → Importuj → Skanuj kod. Kod zawiera tylko definicję dungeonu (nazwę, opis, kategorię i etapy) - bez Twojej historii, XP, poziomu, ekwipunku i danych profilu.</div>
    <div class="qrbox"><canvas id="cdqr" width="592" height="592"></canvas></div>
    <div class="btns"><button id="cdf">${ic("file", 15)}Zapisz plik</button><button class="primary" id="cdz">Gotowe</button></div>`, s => {
    drawQR($("#cdqr", s), r.rows, 2);
    $("#cdf", s).onclick = async () => { const how = await saveFile(r.fname, r.file); if (how === "download") toast("Plik zapisany w Pobranych.", 3000); };
    $("#cdz", s).onclick = closeSheet;
  });
}
function cdgImportSheet() {
  sheet(`<h2>${ic("qr", 22)}Importuj dungeon</h2>
    <div class="small">Zeskanuj kod QR z ekranu drugiego telefonu (Udostępnij) albo wczytaj plik dungeonu (.json). Import przenosi tylko etapy - poziom i nagrody liczy zawsze ten telefon.</div>
    <div class="btns">${canCamera() ? `<button class="primary" id="ci1">${ic("camera", 16)}Skanuj kod</button>` : ""}<button id="ci2">${ic("file", 16)}Wczytaj plik</button></div>
    <details class="small"><summary>Wklej kod tekstowy</summary><textarea id="ci3t" rows="3" placeholder="FDG1.…"></textarea><div class="btns"><button id="ci3">Importuj kod</button></div></details>
    <div class="btns"><button id="ci0">Zamknij</button></div>`, s => {
    $("#ci0", s).onclick = closeSheet;
    if ($("#ci1", s)) $("#ci1", s).onclick = () => openScanner("Skanuj kod dungeonu", "Skieruj aparat na kod QR własnego dungeonu na ekranie drugiego telefonu.", t => {
      if (!String(t).startsWith("FDG1.")) return false;
      closeSheet(); cdgImportText(t); return true;
    });
    $("#ci2", s).onclick = async () => { const fs = await pickFiles(false); if (fs && fs[0]) cdgImportText(fs[0].text); };
    $("#ci3", s).onclick = () => cdgImportText($("#ci3t", s).value);
  });
}
function cdgImportText(text) {
  const r = call("rpg_cdg_import", String(text || ""));
  if (!r.ok) return infoSheet("Import dungeonu", r.error);
  closeSheet(); FX.play("save");
  if (!r.dup) S.dgsrc = "imp";
  S.cdg = r.id; S.cdgEdit = null; S.dg = null; S.tab = "rpg"; S.rsub = "dungeons";
  render(); window.scrollTo(0, 0);
  toast(r.dup ? `Masz już ten dungeon: „${r.name}”.` : `Zaimportowano: „${r.name}”${r.renamed ? " (jako nowa kopia)" : ""}.`, 3500);
}

/* ---------------- POJEDYNKI (v3.0 Beta 1.5, rozdz. 4.6-4.8, 19) ----------------
   Walkę liczy rdzeń (fitrpg_rpg_duel.py) - oba telefony tym samym ziarnem i tymi samymi akcjami, więc wynik jest
   identyczny. Połączenie: (1) Wi-Fi - WebRTC bez serwera (iceServers: []), zestawiane kodami QR (oferta → odpowiedź),
   (2) awaryjnie same kody QR - w każdej rundzie zakładający pokazuje zobowiązanie do ruchu (skrót z solą), dołączający
   swój ruch, a ruch zakładającego jest ujawniany w następnym kodzie, (3) walka treningowa z cieniem (bez nagród).
   Wymieniane są tylko dane do walki. Po walce kanał jest zamykany, dane tymczasowe czyszczone. */
const DUEL_PFX = "FD1.";
let DU = { active: false };
const meName = () => { try { return activeProfile().name || "Gracz"; } catch (e) { return "Gracz"; } };
async function duelEncode(o) { return DUEL_PFX + await gzB64(JSON.stringify(o)); }
async function duelDecode(t) { try { return t.startsWith(DUEL_PFX) ? JSON.parse(await unB64gz(t.slice(DUEL_PFX.length))) : null; } catch (e) { return null; } }
function duelClose() {
  clearInterval(DU.timer); clearTimeout(DU.expire);
  try { if (DU.dc) DU.dc.close(); } catch (e) { /* zamknięty */ }
  try { if (DU.pc) DU.pc.close(); } catch (e) { /* zamknięty */ }
  DU = { active: false };                              // dane tymczasowe pojedynku znikają
}
function renderDuel() {
  if (DU.active) return duelArena();
  const d = RPG.duel = call("duel_info", meName()), me = d.me, mode = RPG.dmode || "rank";
  const item = (k, icn, t, sub) => `<div class="item tap" data-dg="${k}"><span class="mic">${ic(icn, 24)}</span><div class="nm"><b>${t}</b><span class="muted small">${sub}</span></div><span class="muted">›</span></div>`;
  main().innerHTML = rpgNav() + `
  <div class="card duelme"><div class="dme">${charSvg(me.character)}${me.pet ? petSvg(me.pet.art, "dpet", me.pet.name) : ""}</div>
    <div class="grow"><b>${esc(me.name)}</b><div class="small">Moc bojowa <b class="cyan">${me.cp}</b> · HP ${me.hp} · DPS ${me.dps}${me.duel_dps !== me.dps ? ` · <span class="gold">w pojedynku ${me.duel_dps}</span>` : ""}</div>
      <div class="muted small">${me.pet ? `Pet: ${esc(me.pet.name)} - ${esc(me.pet.ability)}` : "Bez peta (zdolność peta niedostępna)"}</div>
      ${(me.duel_notes || []).length ? `<div class="muted small">W pojedynku dodatkowo: ${esc(me.duel_notes.join("; "))}.</div>` : ""}</div></div>
  <div class="card"><h3>NOWY POJEDYNEK</h3>
    <div class="seg"><button data-dm="rank" class="${mode === "rank" ? "on" : ""}">Rankingowy</button><button data-dm="friend" class="${mode === "friend" ? "on" : ""}">Towarzyski</button></div>
    <div class="muted small">${mode === "friend" ? "Bez nagród - tylko dla zabawy." : `Wygrana ${d.rewards.win}, przegrana ${d.rewards.loss}, remis ${d.rewards.draw} monet. Nagradzane dziś: ${d.today}/${d.per_day}; z tym samym rywalem nagroda raz dziennie.`}</div>
    <div class="list menu" style="margin-top:8px">
      ${item("host", "duel", "Utwórz pojedynek (Wi-Fi)", "oba telefony w tej samej sieci Wi-Fi - zestawiacie połączenie, skanując 2 kody QR")}
      ${item("join", "camera", "Dołącz do pojedynku (Wi-Fi)", "zeskanuj kod z telefonu rywala")}
      ${item("qrhost", "phones", "Pojedynek przez kody QR (bez sieci)", "gdy Wi-Fi nie działa - w każdej rundzie skanujecie nawzajem kody")}
      ${item("qrjoin", "phones", "Dołącz przez kody QR", "zeskanuj pierwszy kod rywala")}
      ${item("bot", "swords", "Walka treningowa z cieniem", "na jednym telefonie, przeciw kopii Twojej postaci - bez nagród")}</div></div>
  ${d.hist.length ? `<div class="card"><h3>HISTORIA</h3>${d.hist.map(h => `<div class="row small"><span class="grow">${esc(h.day)} · ${esc(h.opp)}${h.mode === "bot" ? " (trening)" : h.mode === "friend" ? " (towarzyski)" : ""}</span><b class="${h.r === "win" ? "pos" : h.r === "loss" ? "neg" : ""}">${esc(h.res)}</b><span class="gold" style="margin-left:6px">${h.coins ? "+" + h.coins : ""}</span></div>`).join("")}</div>` : ""}
  ${d.rank.length ? `<div class="card"><h3>RANKING LOKALNY</h3><div class="muted small">Rywale, z którymi walczyłeś na tym profilu - bez serwera i globalnej listy.</div>${d.rank.map((x, i) => `<div class="row small"><span class="grow">${i + 1}. ${esc(x.name)}</span><span>${x.win}W · ${x.loss}P · ${x.draw}R</span></div>`).join("")}</div>` : ""}
  <details class="card small pool"><summary>Jak przebiega pojedynek?</summary>
    <div>• Maks. ${d.rounds} rund. W każdej obaj wybieracie akcję (${d.secs} s, potem automatycznie Obrona); ruchy są odkrywane razem.</div>
    ${d.actions.filter(a => a.info).map(a => `<div>• <b>${esc(a.name)}</b> - ${esc(a.info)}.</div>`).join("")}
    <div>• <b>Skupienie</b> - na start ${(d.focus || {}).start || 2}, maks. ${(d.focus || {}).max || 4}, +1 po każdej rundzie. Koszty: ${d.actions.filter(a => a.cost).map(a => `${esc(a.name)} ${a.cost}`).join(", ")}; pozostałe akcje są darmowe. Akcja, na którą nie stać, zamienia się w Obronę.</div>
    <div>• <b>Zdolność peta</b> - zależna od gatunku, koszt 2 Skupienia, potem odnowienie 3-4 rundy.</div>
    <div>• Obrażenia w rundzie = DPS broni za 1 sekundę; liczą się krytyk, unik, blok, pancerz i odporności. Walka kończy się, gdy komuś skończy się HP; po ${d.rounds} rundach wygrywa ten, komu zostało więcej % HP.</div>
    <div>• W pojedynku liczą się dokładnie statystyki z panelu postaci (bez ukrytych mnożników i limitów) - dochodzą tylko efekty kompletów 5/5 i cechy specjalne. Zbroja (pancerz i HP) rośnie z jakością razem z bronią, więc równi gracze walczą podobnie długo na każdym etapie gry. Pancerz chroni tym słabiej, im lepszą broń (jakość i poziom) ma przeciwnik.</div>
    <div>• Pojedynek nie zmienia XP, rekordów ani ekwipunku. Wymieniane są tylko dane do walki (pseudonim, wygląd, wyposażenie, pet, premie drzewka).</div></details>`;
  main().onclick = e => {
    const m = e.target.closest("[data-dm]"); if (m) { RPG.dmode = m.dataset.dm; return renderDuel(); }
    const g = e.target.closest("[data-dg]"); if (!g) return;
    ({ host: duelHostRTC, join: duelJoinRTC, qrhost: duelHostQR, qrjoin: duelJoinQR, bot: duelBot })[g.dataset.dg]();
  };
}
/* --- okno z kodem QR (i przycisk dalszego kroku) --- */
function duelQR(title, step, text, btn, onBtn, extra = "") {
  sheet(`<h2>${ic("duel", 22)}${esc(title)}</h2>${extra}<div class="small">${step}</div>
    <div class="qrbox"><canvas id="dqr" width="592" height="592"></canvas></div>
    <div class="btns"><button id="dq0">Anuluj</button>${btn ? `<button class="primary" id="dq1">${ic("camera", 15)}${esc(btn)}</button>` : ""}</div>`, s => {
    drawQR($("#dqr", s), call("qr_rows", text, "L"), 2);
    $("#dq0", s).onclick = () => { closeSheet(); duelClose(); render(); };
    if (btn) $("#dq1", s).onclick = onBtn;
  });
}
function duelScan(title, hint, want) {
  return new Promise(res => openScanner(title, hint, t => {
    if (!t.startsWith(DUEL_PFX)) return false;
    duelDecode(t).then(m => {
      if (!m || (want && !want.includes(m.t))) { toast("To nie ten kod - zeskanuj kod z ekranu rywala.", 3500); return res(null); }
      res(m);
    });
    return true;
  }));
}
function duelErr(msg) { closeSheet(); duelClose(); infoSheet("Pojedynek", msg); }
function duelCard(c, warn = "", note = "") {
  return `<div class="card duelme">${c.character ? `<div class="dme">${charSvg(c.character)}${c.pet ? petSvg(c.pet.art, "dpet", c.pet.name) : ""}</div>` : ""}
    <div class="grow"><b${c.unrel ? ' class="neg"' : ""}>${esc(c.name)}</b>${c.unrel ? ` <span class="small susTag">do weryfikacji</span>` : ""}<div class="small">Moc bojowa <b class="cyan">${c.cp}</b> · HP ${c.hp}</div>
    <div class="muted small">${c.pet ? `Pet: ${esc(c.pet.name)} (${esc(c.pet.spname)}, poz. ${c.pet.lvl})` : "Bez peta"}</div>
    <div class="muted small">${esc(c.gear.slice(0, 5).join(", ") || "bez wyposażenia")}${c.gear.length > 5 ? "…" : ""}</div></div></div>
    ${warn ? `<div class="small ${c.unrel ? "susbox" : "lockwhy"}">${ic("info", 14)}${esc(warn)}</div>` : ""}${note ? `<div class="muted small">${note}</div>` : ""}`;
}
/* --- początek walki (wszystkie tryby) --- */
function duelBegin(hostHello, guestHello, side, kind, mode) {
  const r = call("duel_begin", JSON.stringify(hostHello), JSON.stringify(guestHello), mode);
  if (!r.ok) return duelErr(r.error);
  Object.assign(DU, { active: true, st: r.state, side, kind, cards: r.cards, theirs: {}, mine: {}, salt: {}, commits: DU.commits || {},
                      lines: [`Pojedynek: ${r.cards[side].name} kontra ${r.cards[1 - side].name}. Wybierz akcję.`] });
  closeSheet(); S.tab = "rpg"; S.rsub = "duel"; render(); window.scrollTo(0, 0);
  duelTurn();
}
function duelBot() {
  const a = call("duel_hello", meName(), "rank"), b = call("duel_bot_hello", meName());
  duelClose();
  DU.send = (r, act) => { DU.theirs[r] = call("duel_bot_act", JSON.stringify(DU.st), 1).a; };
  duelBegin(a, b, 0, "bot", "bot");
}
/* --- Wi-Fi: WebRTC z wymianą oferty i odpowiedzi przez kody QR (rozdz. 19.2) --- */
const iceDone = pc => new Promise(ok => {
  if (pc.iceGatheringState === "complete") return ok();
  pc.addEventListener("icegatheringstatechange", () => { if (pc.iceGatheringState === "complete") ok(); });
  setTimeout(ok, 3000);
});
function duelWire(dc) {
  DU.dc = dc;
  dc.onmessage = e => {
    let m; try { m = JSON.parse(e.data); } catch (x) { return; }
    if (m.t === "ready") { DU.readyOpp = true; duelLobbyGo(); }
    else if (m.t === "act" && Number.isInteger(m.r) && typeof m.a === "string") { DU.theirs[m.r] = m.a; duelTry(); }
    else if (m.t === "bye" && DU.active && !(DU.st && DU.st.done)) { toast("Rywal opuścił pojedynek.", 4000); }
  };
  dc.onclose = () => { if (DU.active && DU.st && !DU.st.done && !DU.ending) { duelClose(); infoSheet("Pojedynek", "Połączenie zostało przerwane. Pojedynek nie został zapisany."); render(); } };
  DU.send = (r, a) => { try { dc.send(JSON.stringify({ t: "act", r, a })); } catch (e) { toast("Brak połączenia z rywalem.", 3000); } };
}
/* tylko zestawienie połączenia (DUEL_SESSION_SECONDS) - trwającej walki (DU.active) ten limit nie przerywa */
function duelExpire() { const s = (RPG.duel || {}).session || 90; DU.expire = setTimeout(() => { if (!DU.active) duelErr(`Połączenie nie zostało zestawione w ${s} s. Spróbujcie jeszcze raz (oba telefony w tej samej sieci Wi-Fi) albo użyjcie pojedynku przez kody QR.`); }, s * 1000); }
function duelPC() {
  if (!window.RTCPeerConnection) { duelErr("Ta przeglądarka nie obsługuje połączenia WebRTC - użyj pojedynku przez kody QR."); return null; }
  return new RTCPeerConnection({ iceServers: [] });
}
async function duelHostRTC() {
  duelClose();
  const pc = duelPC(); if (!pc) return;
  const hello = call("duel_hello", meName(), RPG.dmode || "rank");
  Object.assign(DU, { pc, kind: "rtc", side: 0, myHello: hello });
  duelWire(pc.createDataChannel("fitrpg-duel", { ordered: true }));
  DU.dc.onopen = () => duelLobby();
  sheet(`<h2>${ic("duel", 22)}Tworzę pojedynek…</h2><div class="muted small">Przygotowuję kod połączenia.</div>`);
  await pc.setLocalDescription(await pc.createOffer());
  await iceDone(pc);
  duelExpire();
  const txt = await duelEncode({ t: "offer", sdp: pc.localDescription.sdp, h: hello });
  duelQR("Utwórz pojedynek", "<b>Krok 1 z 2:</b> rywal wybiera Pojedynki → <b>Dołącz do pojedynku (Wi-Fi)</b> i skanuje ten kod.", txt, "Skanuj odpowiedź rywala", async () => {
    const m = await duelScan("Odpowiedź rywala", "Zeskanuj kod z ekranu telefonu rywala.", ["answer"]);
    if (!m) return;
    const c = call("duel_check", JSON.stringify(m.h), JSON.stringify(hello));
    if (!c.ok) return duelErr(c.error);
    Object.assign(DU, { oppHello: m.h, oppCard: c.card, warn: c.warn });
    try { await pc.setRemoteDescription({ type: "answer", sdp: m.sdp }); } catch (e) { return duelErr("Nie udało się połączyć: " + e.message); }
    sheet(`<h2>Łączenie…</h2><div class="muted small">Telefony nawiązują połączenie w sieci Wi-Fi.</div>`);
  });
}
async function duelJoinRTC() {
  duelClose();
  const m = await duelScan("Dołącz do pojedynku", "Zeskanuj kod z ekranu zakładającego pojedynek.", ["offer"]);
  if (!m) return;
  const pc = duelPC(); if (!pc) return;
  const hello = call("duel_hello", meName(), (m.h && m.h.m) || "rank");
  const c = call("duel_check", JSON.stringify(m.h), JSON.stringify(hello));
  if (!c.ok) return duelErr(c.error);
  Object.assign(DU, { pc, kind: "rtc", side: 1, myHello: hello, oppHello: m.h, oppCard: c.card, warn: c.warn });
  pc.ondatachannel = e => { duelWire(e.channel); e.channel.onopen = () => duelLobby(); };
  try {
    await pc.setRemoteDescription({ type: "offer", sdp: m.sdp });
    await pc.setLocalDescription(await pc.createAnswer());
  } catch (e) { return duelErr("Nie udało się przygotować połączenia: " + e.message); }
  await iceDone(pc);
  duelExpire();
  const txt = await duelEncode({ t: "answer", sdp: pc.localDescription.sdp, h: hello });
  duelQR("Dołącz do pojedynku", "<b>Krok 2 z 2:</b> zakładający dotyka „Skanuj odpowiedź rywala” i skanuje ten kod. Potem telefony połączą się same.", txt, "", null, duelCard(c.card, c.warn));
}
function duelLobby() {
  clearTimeout(DU.expire);
  sheet(`<h2>${ic("duel", 22)}Rywal połączony</h2>${duelCard(DU.oppCard, DU.warn, `Tryb: <b>${(DU.side === 0 ? DU.myHello.m : DU.oppHello.m) === "friend" ? "towarzyski (bez nagród)" : "rankingowy"}</b>`)}
    <div class="btns"><button id="dl0">Rezygnuję</button><button class="primary" id="dl1">${ic("duel", 15)}Rozpocznij</button></div>`, s => {
    $("#dl0", s).onclick = () => { try { DU.dc.send(JSON.stringify({ t: "bye" })); } catch (e) { /* - */ } closeSheet(); duelClose(); render(); };
    $("#dl1", s).onclick = () => { DU.readyMe = true; try { DU.dc.send(JSON.stringify({ t: "ready" })); } catch (e) { return duelErr("Połączenie zostało przerwane."); }
      $("#dl1", s).disabled = true; $("#dl1", s).textContent = "Czekam na rywala…"; duelLobbyGo(); };
  });
}
function duelLobbyGo() {
  if (!DU.readyMe || !DU.readyOpp || DU.active) return;
  const [h, g] = DU.side === 0 ? [DU.myHello, DU.oppHello] : [DU.oppHello, DU.myHello];
  duelBegin(h, g, DU.side, "rtc", h.m);
}
/* --- awaryjnie: same kody QR (rozdz. 19.3) --- */
async function duelHostQR() {
  duelClose();
  const hello = call("duel_hello", meName(), RPG.dmode || "rank");
  Object.assign(DU, { kind: "qr", side: 0, myHello: hello });
  const txt = await duelEncode({ t: "q0", h: hello });
  duelQR("Pojedynek przez kody QR", "<b>Krok 1:</b> rywal wybiera Pojedynki → <b>Dołącz przez kody QR</b> i skanuje ten kod.", txt, "Skanuj kod rywala", async () => {
    const m = await duelScan("Kod rywala", "Zeskanuj kod z ekranu rywala.", ["q1"]);
    if (!m) return;
    const c = call("duel_check", JSON.stringify(m.h), JSON.stringify(hello));
    if (!c.ok) return duelErr(c.error);
    DU.oppHello = m.h;
    sheet(`<h2>${ic("duel", 22)}Rywal gotowy</h2>${duelCard(c.card, c.warn)}
      <div class="muted small">W każdej rundzie: wybierasz akcję → pokazujesz kod → skanujesz ruch rywala.</div>
      <div class="btns"><button id="dh0">Anuluj</button><button class="primary" id="dh1">Rozpocznij</button></div>`, s => {
      $("#dh0", s).onclick = () => { closeSheet(); duelClose(); render(); };
      $("#dh1", s).onclick = () => { DU.send = duelSendQRHost; duelBegin(hello, m.h, 0, "qr", hello.m); };
    });
  });
}
async function duelJoinQR() {
  duelClose();
  const m = await duelScan("Dołącz przez kody QR", "Zeskanuj pierwszy kod z ekranu rywala.", ["q0"]);
  if (!m) return;
  const hello = call("duel_hello", meName(), m.h.m || "rank");
  const c = call("duel_check", JSON.stringify(m.h), JSON.stringify(hello));
  if (!c.ok) return duelErr(c.error);
  Object.assign(DU, { kind: "qr", side: 1, myHello: hello, oppHello: m.h, commits: {} });
  const txt = await duelEncode({ t: "q1", h: hello });
  duelQR("Dołącz przez kody QR", "<b>Krok 2:</b> rywal skanuje ten kod i wybiera pierwszą akcję. Potem zeskanuj jego kod rundy 1.", txt, "Skanuj ruch rywala (runda 1)", async () => {
    const q = await duelScan("Ruch rywala", "Zeskanuj kod rundy 1 z ekranu rywala.", ["qa"]);
    if (!q || q.r !== 0) return q && toast("To kod innej rundy.", 3000);
    DU.commits = { 0: q.c };
    DU.send = duelSendQRGuest;
    duelBegin(m.h, hello, 1, "qr", m.h.m);
  }, duelCard(c.card, c.warn));
}
async function duelSendQRHost(r, a) {
  const s = call("duel_commit", a);
  DU.salt[r] = s.s;
  const prev = r > 0 ? { a: DU.mine[r - 1], s: DU.salt[r - 1] } : null;
  const txt = await duelEncode({ t: "qa", r, c: s.c, p: prev });
  await new Promise(done => duelQR(`Runda ${r + 1}: Twój ruch`, "Pokaż kod rywalowi (Twój ruch jest ukryty do następnej rundy), potem zeskanuj jego ruch.", txt, "Skanuj ruch rywala", async () => {
    const m = await duelScan("Ruch rywala", `Zeskanuj kod rundy ${r + 1} z ekranu rywala.`, ["qb"]);
    if (!m) return;
    if (m.r !== r) return toast("To kod innej rundy.", 3000);
    DU.theirs[r] = m.a; closeSheet(); done();
  }));
}
async function duelSendQRGuest(r, b) {
  const txt = await duelEncode({ t: "qb", r, a: b });
  await new Promise(done => duelQR(`Runda ${r + 1}: Twój ruch`, "Pokaż kod rywalowi, potem zeskanuj jego następny kod (z odkrytym ruchem tej rundy).", txt, "Skanuj kod rywala", async () => {
    const m = await duelScan("Kod rywala", "Zeskanuj kolejny kod z ekranu rywala.", ["qa"]);
    if (!m) return;
    if (m.r !== r + 1 || !m.p) return toast("To kod innej rundy.", 3000);
    if (!call("duel_verify", m.p.a, m.p.s, DU.commits[r]).ok) return duelErr("Ruch rywala nie zgadza się z jego wcześniejszym kodem - pojedynek przerwany.");
    DU.theirs[r] = m.p.a;
    if (m.c) DU.commits[r + 1] = m.c;
    closeSheet(); done();
  }));
}
/* --- arena --- */
/* v3.0 Beta 1.6: Skupienie (start 2, maks. 4, +1 po każdej rundzie) i 4 nowe akcje - koszty i opisy z rdzenia
   (duel_info). Akcje, na które nie stać, są wyszarzone; dwa rzędy po 5 przycisków (małe ekrany). */
const DACT = ["atk", "quick", "heavy", "feint", "guard", "def", "counter", "parry", "focus", "pet"];
function duelMeta() {
  if (!DU.meta) {
    const d = RPG.duel || call("duel_info", meName());
    DU.meta = { act: Object.fromEntries(d.actions.map(a => [a.id, a])), focus: d.focus || { start: 2, max: 4 },
                rounds: d.rounds, secs: d.secs };     // Beta 1.9: limit rund i czas na ruch z Pythona (bez liczb na sztywno)
  }
  return DU.meta;
}
const duelName = a => (a === "pet" && DU.cards ? (DU.cards[DU.side].pet || {}).ability || "Pet" : (duelMeta().act[a] || {}).name || a);
function focusPips(n, max, cls = "") {
  return `<span class="fpips ${cls}" title="Skupienie ${n} / ${max}">${Array.from({ length: max }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</span>`;
}
/* v3.0 Beta 1.10: plansza (postacie i pet) budowana RAZ na walkę - kolejne rundy zmieniają tylko liczby, paski
   i przyciski (duelPaint). Wcześniej każda runda przerysowywała całą arenę, a efekty były klasami CSS, które się
   wzajemnie zagłuszały (np. postać, która atakowała pierwsza, nie pokazywała otrzymanego ciosu). */
function duelArena() {
  const st = DU.st, me = DU.side, op = 1 - me, c = DU.cards, M = duelMeta();
  const all = DACT.filter(a => a !== "pet" || c[me].pet);
  if (!$("#dfield")) {
    const side = (i, cls) => `<div class="dside ${cls}" id="ds${i}"><div class="dname${c[i].unrel ? " neg" : ""}" ${c[i].unrel ? 'title="Profil zawiera wpisy wymagające weryfikacji"' : ""}>${esc(c[i].name)}</div>
      <div class="hpbar"><b id="hg${i}"></b><i id="hp${i}"></i></div>
      <div class="small center dhpt"><span id="hpt${i}"></span><span class="dlast" id="dl${i}"></span></div>
      <div class="small center dfoc" id="dfo${i}"></div>
      <div class="dfig"><div class="dbody">${charSvg(c[i].character)}${c[i].pet ? petSvg(c[i].pet.art, "dpet", c[i].pet.name) : ""}</div><div class="dfx" id="dfx${i}"></div></div></div>`;
    main().innerHTML = `<div class="arena">
      <div class="dtop"><b id="dtr"></b><span class="muted small">${DU.kind === "bot" ? "trening z cieniem" : DU.kind === "qr" ? "kody QR" : "Wi-Fi"}${st.mode === "friend" ? " · towarzyski" : ""}</span><span id="dtime" class="gold"></span></div>
      <div class="pbar thin dround" title="Postęp walki (limit ${M.rounds} rund)"><i id="dprog"></i></div>
      <div class="dfield" id="dfield">${side(me, "me")}<div class="dvs">VS</div>${side(op, "opp")}</div>
      <div class="dlog" id="dlog"></div>
      <div class="row small dfocrow"><span class="grow" id="dfocr"></span><button class="ghost icbtn" id="dhelp" aria-label="Akcje i koszty">${ic("info", 16)}</button></div>
      <div class="dacts" id="dacts"></div>
      <div class="btns"><button class="ghost" id="dquit">Opuść pojedynek</button></div></div>`;
  }
  duelPaint();
  main().onclick = e => {
    if (e.target.closest("#dhelp")) return infoSheet("Akcje i Skupienie", `Skupienie: start ${M.focus.start}, maks. ${M.focus.max}, +1 po każdej rundzie. Koszt akcji pobierany jest przy rozstrzygnięciu; akcja, na którą nie stać, zamienia się w Obronę.\n\n` +
      all.map(a => `• ${duelName(a)} (koszt ${M.act[a] ? M.act[a].cost : 0}) - ${a === "pet" ? "zdolność peta, potem odnowienie" : (M.act[a] || {}).info}`).join("\n"));
    const b = e.target.closest("[data-da]"); if (b && !b.disabled) return duelChoose(b.dataset.da);
    if (e.target.closest("#dquit")) confirmSheet("Opuścić pojedynek?", "Walka zostanie przerwana bez zapisu i bez nagrody.", "Opuść", () => {
      try { if (DU.dc) DU.dc.send(JSON.stringify({ t: "bye" })); } catch (x) { /* - */ } DU.ending = true; duelClose(); render();
    });
  };
}
/* liczby, paski i przyciski rundy (bez przerysowania postaci) */
function duelPaint() {
  const st = DU.st, me = DU.side, c = DU.cards, M = duelMeta();
  const foc = st.focus || [M.focus.start, M.focus.start], fmax = M.focus.max, buff = st.buff || [0, 0];
  const can = a => (M.act[a] ? M.act[a].cost : 0) <= foc[me] && (a !== "pet" || (c[me].pet && !st.cd[me]));
  const avail = DU.avail || DACT.filter(can);
  const all = DACT.filter(a => a !== "pet" || c[me].pet);
  $("#dtr").textContent = `Runda ${Math.min(st.r + 1, M.rounds)} / ${M.rounds}`;
  $("#dprog").style.width = Math.min(100, 100 * st.r / M.rounds) + "%";
  [0, 1].forEach(i => {
    duelHp(i, st.hp[i], true);
    $("#dfo" + i).innerHTML = focusPips(foc[i], fmax) + (buff[i] ? `<span class="gold" title="Przygotowany atak">${ic("sparkle", 12)}</span>` : "");
    duelLast(i);
  });
  $("#dlog").innerHTML = (DU.lines || []).map(l => `<div>${esc(l)}</div>`).join("");
  $("#dfocr").innerHTML = `Skupienie: <b>${foc[me]}</b> / ${fmax} (+1 po rundzie)${buff[me] ? ` · <span class="gold">przygotowany atak (${buff[me]} ${buff[me] === 1 ? "runda" : "rundy"})</span>` : ""}`;
  $("#dacts").innerHTML = all.map(a => {
    const cost = M.act[a] ? M.act[a].cost : 0, on = avail.includes(a) && !DU.my && !st.done;
    return `<button data-da="${a}" ${on ? "" : "disabled"} title="${esc((M.act[a] || {}).info || "")}"><span class="dan">${esc(duelName(a))}</span>${cost ? focusPips(cost, cost, "cost") : `<span class="dfree">0</span>`}${a === "pet" && st.cd[me] ? `<span class="muted"> (${st.cd[me]})</span>` : ""}</button>`;
  }).join("");
}
/* pasek HP: właściwy spada od razu, jasny „ślad” utraconego HP znika chwilę później (instant - bez śladu) */
function duelHp(i, hp, instant = false) {
  const max = DU.st.max[i], w = Math.max(0, Math.min(100, 100 * hp / max)) + "%", bar = $("#hp" + i), g = $("#hg" + i), tx = $("#hpt" + i);
  if (bar) bar.style.width = w;
  if (g) { if (instant) g.style.transition = "none"; g.style.width = w; if (instant) { void g.offsetWidth; g.style.transition = ""; } }
  if (tx) tx.textContent = `${Math.max(0, Math.round(hp))} / ${Math.round(max)} HP`;
}
/* Beta 1.10: wynik ostatniej rundy przy pasku HP - widoczny aż do rozstrzygnięcia następnej */
function duelLast(i) {
  const el = $("#dl" + i), x = (DU.last || [])[i];
  if (!el) return;
  el.className = "dlast" + (x ? " " + x.cls : "");
  el.textContent = x ? x.text : "";
}
const duelSummary = (hits, taken, heal) => {
  if (!hits.length) return heal > 0 ? { text: `+${Math.round(heal)}`, cls: "heal" } : null;
  if (hits.every(h => h.dodge)) return { text: "UNIK", cls: "dodge" };
  const tags = [hits.some(h => h.crit) ? "KRYTYK" : "", hits.some(h => h.block) ? "BLOK" : ""].filter(Boolean).join(" ");
  return { text: `−${Math.round(taken)}${tags ? " " + tags : ""}${heal > 0 ? ` +${Math.round(heal)}` : ""}`, cls: hits.some(h => h.crit) ? "crit" : "neg" };
};
function duelTurn() {
  if (!DU.active) return;
  clearInterval(DU.timer);
  if (DU.st.done) return duelEnd();
  DU.my = null;
  duelArena();
  if (DU.kind === "qr") return;                        // w trybie kodów QR bez limitu czasu (skanowanie trwa)
  let left = duelMeta().secs || 20;
  const tick = () => { const el = $("#dtime"); if (el) el.textContent = `${left} s`; };
  tick();
  DU.timer = setInterval(() => { left--; tick(); if (left <= 0) { clearInterval(DU.timer); duelChoose("def"); } }, 1000);
}
async function duelChoose(a) {
  if (DU.my || DU.busy || !DU.active) return;
  clearInterval(DU.timer);
  DU.my = a; DU.mine[DU.st.r] = a;
  FX.play("tap");
  document.querySelectorAll("#dacts button").forEach(b => (b.disabled = true));
  const log = $("#dlog"); if (log) log.innerHTML = `<div class="muted">Wybrano: ${esc(duelName(a))}. Czekam na ruch rywala…</div>`;
  await DU.send(DU.st.r, a);
  duelTry();
}
function duelTry() {
  if (!DU.active || DU.busy || !DU.my) return;
  const r = DU.st.r, theirs = DU.theirs[r];
  if (!theirs) return;
  DU.busy = true;
  const [a, b] = DU.side === 0 ? [DU.my, theirs] : [theirs, DU.my];
  const res = call("duel_round", JSON.stringify(DU.st), a, b, DU.side);
  duelAnimate(res, () => { DU.st = res.state; DU.avail = res.avail; DU.lines = res.lines; DU.busy = false; duelTurn(); });
}
/* v3.0 Beta 1.10: animacja rundy (Web Animations - każdy efekt startuje od nowa, niezależnie od poprzedniego):
   doskok atakującego, cięcie, reakcja trafionego (błysk i wstrząs / niebieska tarcza przy bloku / unik w bok),
   przy krytyku wstrząs planszy i iskry. Duża liczba obrażeń nad postacią jest widoczna ok. 2,6 s, a wynik rundy
   zostaje przy pasku HP do następnej rundy. Pasek HP spada w chwili trafienia. Bez animacji - wynik od razu. */
const DUEL_GAP = 1150, DUEL_HOLD = 1600, DUEL_NUM_MS = 2600;
function duelAnimate(res, done) {
  const anim = smithAnimOK(), seq = [], hp0 = DU.st.hp.slice(), M = DU.st.max;
  [0, 1].forEach(i => { if (res.out[i].hit) seq.push([i, res.out[i].hit, false]); });
  [0, 1].forEach(i => { if (res.out[i].counter) seq.push([i, res.out[i].counter, true]); });
  // obrażenia faktycznie odjęte (po osłonie peta) rozkładane na trafienia; leczenie dopiero na końcu rundy
  const raw = [0, 0], got = [[], []];
  seq.forEach(([i, h]) => { raw[1 - i] += h.dmg; got[1 - i].push(h); });
  const taken = [0, 1].map(j => res.out[j].taken || 0), cur = hp0.slice();
  DU.last = [0, 1].map(j => duelSummary(got[j], taken[j], res.out[j].heal || 0));
  const hitAt = (i, h, counter) => {
    const j = 1 - i;
    if (!h.dodge && raw[j] > 0) cur[j] = Math.max(0, cur[j] - h.dmg * taken[j] / raw[j]);
    duelHp(j, cur[j]);
    if (anim) duelFx(i, h, counter);
    FX.play(h.dodge ? "fizzle" : h.crit ? "runeGood" : h.block ? "knock" : "anvil"); FX.vibrate(h.dodge ? 8 : h.crit ? [30, 30, 50] : 18);
  };
  const finish = () => {
    [0, 1].forEach(j => { duelHp(j, res.state.hp[j]); duelLast(j); });
    const log = $("#dlog"); if (log) log.innerHTML = res.lines.map(l => `<div>${esc(l)}</div>`).join("");
    const ko = [0, 1].filter(j => res.state.hp[j] <= 0);
    if (anim) ko.forEach(j => duelKo(j));
    setTimeout(done, anim ? DUEL_HOLD + (ko.length ? 700 : 0) : 0);
  };
  if (!anim) { seq.forEach(([i, h, c]) => hitAt(i, h, c)); return finish(); }
  let t = 0;
  seq.forEach(([i, h, c]) => { duelLunge(i, t); setTimeout(() => hitAt(i, h, c), t + 230); t += DUEL_GAP; });
  setTimeout(finish, seq.length ? t - DUEL_GAP + 500 : 200);
}
const duelDir = i => (i === DU.side ? 1 : -1);          // własna postać stoi po lewej, rywal po prawej
function duelLunge(i, delay) {
  const fig = $(`#ds${i} .dfig`), d = duelDir(i);
  if (fig) fig.animate([{ transform: "none" }, { transform: `translateX(${d * -6}px)`, offset: .25 },
                        { transform: `translateX(${d * 30}px) rotate(${d * 5}deg) scale(1.05)`, offset: .45 }, { transform: "none" }],
                       { duration: 620, delay, easing: "ease-in-out" });
}
function duelFx(i, h, counter) {
  const j = 1 - i, d = duelDir(i), body = $(`#ds${j} .dbody`), box = $("#dfx" + j);
  if (!body || !box) return;
  if (h.dodge) {
    body.animate([{ transform: "none", opacity: 1 }, { transform: `translateX(${d * 22}px) translateY(-6px) rotate(${d * 6}deg)`, opacity: .45, offset: .35 },
                  { transform: `translateX(${d * 14}px)`, opacity: .8, offset: .7 }, { transform: "none", opacity: 1 }], { duration: 620, easing: "ease-out" });
    duelSwish(box, d);
  } else if (h.block) {
    body.animate([{ transform: "none", filter: "none" }, { transform: `translateX(${d * 6}px)`, filter: "brightness(1.5) drop-shadow(0 0 10px #5ccfee)", offset: .25 },
                  { transform: "none", filter: "none" }], { duration: 560, easing: "ease-out" });
    duelShieldRing(box);
    duelSlash(box, d, false, true);
    const r = box.getBoundingClientRect();
    if (r.width) FX.burst("duelBlock", { x: r.left + r.width / 2, y: r.top + r.height * .4 });
  } else {
    body.animate([{ transform: "none", filter: "none" }, { transform: `translateX(${d * 10}px)`, filter: "brightness(2.6) saturate(0)", offset: .1 },
                  { transform: `translateX(${d * -6}px)`, filter: "sepia(1) hue-rotate(-50deg) saturate(6) brightness(1.1)", offset: .3 },
                  { transform: `translateX(${d * 4}px)`, offset: .5 }, { transform: "none", filter: "none" }], { duration: h.crit ? 760 : 620, easing: "ease-out" });
    duelSlash(box, d, h.crit, false);
    if (h.crit) {
      const f = $("#dfield");
      if (f) f.animate([{ transform: "none" }, { transform: "translate(-6px,3px)" }, { transform: "translate(5px,-3px)" }, { transform: "translate(-4px,2px)" },
                        { transform: "translate(2px,-1px)" }, { transform: "none" }], { duration: 420 });
    }
    const r = box.getBoundingClientRect();
    if (r.width) FX.burst(h.crit ? "duelCrit" : "duelHit", { x: r.left + r.width / 2, y: r.top + r.height * .38 });
  }
  duelNum(box, h, counter);
}
function duelNum(box, h, counter) {
  const n = box.querySelectorAll(".dnum").length, el = document.createElement("span");
  el.className = "dnum" + (h.dodge ? " dodge" : h.crit ? " crit" : h.block ? " block" : "");
  el.style.top = `calc(20% - ${n * 30}px)`;
  const fx = [...(h.fx || []), ...(h.dfx || [])].join(" · ");          // Beta 1.14: efekty specjalne przy trafieniu
  const tag = [counter ? "KONTRA" : h.crit ? "KRYTYK!" : h.block ? "BLOK" : "", fx].filter(Boolean).join(" · ");
  el.innerHTML = (tag ? `<small>${esc(tag)}</small>` : "") + (h.dodge ? "UNIK" : `−${Math.round(h.dmg)}`);
  box.appendChild(el);
  const a = el.animate([{ opacity: 0, transform: "translate(-50%, 10px) scale(1.9)" }, { opacity: 1, transform: "translate(-50%, 0) scale(1)", offset: .07 },
                        { opacity: 1, transform: "translate(-50%, -8px) scale(1)", offset: .75 }, { opacity: 0, transform: "translate(-50%, -36px) scale(.92)" }],
                       { duration: DUEL_NUM_MS, easing: "ease-out", fill: "forwards" });
  a.onfinish = () => el.remove();
  setTimeout(() => el.remove(), DUEL_NUM_MS + 500);      // zapas, gdyby animacja nie skończyła się (aplikacja w tle)
}
function duelSlash(box, d, crit, block) {
  const col = block ? "#9be8ff" : crit ? "#ffd056" : "#ffffff";
  const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  el.setAttribute("viewBox", "0 0 100 100"); el.setAttribute("class", "dslash");
  el.style.transform = d < 0 ? "scaleX(-1)" : "none";
  const line = (p, w) => `<path d="${p}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linecap="round" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100"/>`;
  el.innerHTML = line("M14 18 Q52 44 86 84", crit ? 7 : 5) + (crit ? line("M84 22 Q50 46 18 80", 5) : "");
  box.appendChild(el);
  el.querySelectorAll("path").forEach((p, k) => p.animate([{ strokeDashoffset: 100, opacity: 1 }, { strokeDashoffset: 0, opacity: 1, offset: .45 }, { strokeDashoffset: -100, opacity: 0 }],
                                                       { duration: 420, delay: k * 90, easing: "ease-out", fill: "forwards" }));
  setTimeout(() => el.remove(), 700);
}
function duelShieldRing(box) {
  const el = document.createElement("i"); el.className = "dring"; box.appendChild(el);
  el.animate([{ opacity: .95, transform: "translate(-50%,-50%) scale(.55)" }, { opacity: 0, transform: "translate(-50%,-50%) scale(1.35)" }], { duration: 560, easing: "ease-out", fill: "forwards" });
  setTimeout(() => el.remove(), 650);
}
function duelSwish(box, d) {
  const el = document.createElement("i"); el.className = "dswish"; box.appendChild(el);
  el.animate([{ opacity: 0, transform: `translateX(${-d * 20}px)` }, { opacity: .9, offset: .3 }, { opacity: 0, transform: `translateX(${d * 26}px)` }], { duration: 480, easing: "ease-out", fill: "forwards" });
  setTimeout(() => el.remove(), 560);
}
function duelKo(j) {
  const body = $(`#ds${j} .dbody`), d = j === DU.side ? -1 : 1;
  if (body) body.animate([{ transform: "none", opacity: 1, filter: "none" }, { transform: `translateY(8px) rotate(${d * 14}deg)`, opacity: .55, filter: "grayscale(1)" }],
                         { duration: 700, easing: "ease-in", fill: "forwards" });
}
async function duelEnd() {
  clearInterval(DU.timer);
  DU.ending = true;
  const r = call("duel_finish", JSON.stringify(DU.st), DU.side);
  let finalQR = "";
  if (DU.kind === "qr" && DU.side === 0) {               // ostatni ruch zakładającego - rywal musi go zobaczyć, żeby policzyć wynik
    const last = DU.st.r - 1;
    finalQR = await duelEncode({ t: "qa", r: DU.st.r, p: { a: DU.mine[last], s: DU.salt[last] }, end: 1 });
  }
  if (DU.kind === "rtc") { try { DU.dc.send(JSON.stringify({ t: "bye" })); } catch (e) { /* - */ } setTimeout(() => { try { DU.dc.close(); DU.pc.close(); } catch (e) { /* - */ } }, 1500); }
  const res = r.ok ? r : { result: "draw", title: "Pojedynek zakończony", coins: 0, note: r.error };
  FX.play(res.result === "win" ? "level" : res.result === "loss" ? "fizzle" : "save");
  if (res.result === "win") FX.burst("level");
  sheet(`<h2 class="${res.result === "win" ? "pos" : res.result === "loss" ? "neg" : ""}" style="text-align:center">${esc(res.title)}</h2>
    <div class="small center">${DU.cards[DU.side].name} kontra ${esc(DU.cards[1 - DU.side].name)} · rund: ${DU.st.r} · zostało HP: ${Math.round(100 * Math.max(0, DU.st.hp[DU.side]) / DU.st.max[DU.side])}% / ${Math.round(100 * Math.max(0, DU.st.hp[1 - DU.side]) / DU.st.max[1 - DU.side])}%</div>
    ${res.coins ? `<div class="big gold">+${res.coins} monet</div>` : `<div class="muted small center">${esc(res.note || "bez nagrody")}</div>`}
    ${finalQR ? `<div class="small"><b>Pokaż ten kod rywalowi</b> - zobaczy Twój ostatni ruch i wynik walki.</div><div class="qrbox"><canvas id="dqf" width="592" height="592"></canvas></div>` : ""}
    <div class="btns"><button class="primary" id="de0">Zamknij</button></div>`, s => {
    if (finalQR) drawQR($("#dqf", s), call("qr_rows", finalQR, "L"), 2);
    $("#de0", s).onclick = () => { closeSheet(); duelClose(); render(); };
  });
}
