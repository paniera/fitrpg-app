/* FitRPG MOBILE - dźwięki, wibracje i efekty wizualne (v2.3 Beta).
   Dźwięki są syntezowane na bieżąco (Web Audio) - bez plików i bez elementu <audio>, więc nie przejmują odtwarzania
   multimediów: muzyka z innej aplikacji (np. Spotify) gra dalej, dźwięki aplikacji grają razem z nią. Na iPhonie
   (Safari 17+) sesja dźwięku jest ustawiana na „ambient” (miksowanie z muzyką; przełącznik wyciszenia wycisza
   aplikację). Po chwili ciszy dźwięk aplikacji jest usypiany. Ustawienia (głośność i wibracje, osobno dla stopera,
   efekty) są w localStorage telefonu - wspólne dla wszystkich profili, nie trafiają do danych profilu. */
"use strict";
/* v3.0: BETA albo PEŁNA WERSJA - jedna stała dla wszystkich skryptów (efekty.js ładuje się pierwszy).
   true  = beta (repozytorium fitrpg-app3.0Beta): własna przestrzeń danych "fitrpg_v3beta_…", narzędzia testowe;
   false = pełna wersja 3.0 (repozytorium fitrpg-app, następca 2.3.3): dane, klucze i baza 2.3.3 ("fitrpg_…").
   Podmieniane przez zbuduj_mobile.py --wydanie (w źródłach zawsze true). */
const FITRPG_BETA = false;
const FITRPG_NS = FITRPG_BETA ? "fitrpg_v3beta_" : "fitrpg_";   // prefiks kluczy localStorage
const FX = (() => {
  const KEY = FITRPG_NS + "dzwieki";                  // beta: osobne ustawienia; 3.0: te same co w 2.3.3 (fitrpg_dzwieki)
  const DEF = { vol: 60, vib: true, swVol: 80, swVib: true, anim: true, rpgAnim: true };
  const cfg = () => { try { return Object.assign({}, DEF, JSON.parse(localStorage.getItem(KEY) || "{}")); } catch (e) { return Object.assign({}, DEF); } };
  const set = (k, v) => { const c = cfg(); c[k] = v; localStorage.setItem(KEY, JSON.stringify(c)); applyAnim(); };
  const reduced = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const enabled = () => cfg().anim && !reduced();
  /* v3.0 Beta 1.7: tryb animacji RPG - "full" (pełne), "limited" (bez ciągłych poświat i ruchu petów), "perf"
     (wydajność: bez animacji ciągłych, zamiast długich animacji od razu wynik). Dawny przełącznik rpgAnim = false
     odpowiada trybowi „Wydajność”. */
  const rpgMode = () => { const c = cfg(); return ["full", "limited", "perf"].includes(c.rpgMode) ? c.rpgMode : (c.rpgAnim === false ? "perf" : "full"); };
  const applyAnim = () => {
    const m = rpgMode();
    document.documentElement.classList.toggle("noanim", !cfg().anim);
    document.documentElement.classList.toggle("norpganim", m === "perf");   // v3.0: osobne ustawienie animacji RPG
    document.documentElement.classList.toggle("rpglim", m === "limited");
  };

  /* ---------------- dźwięk ----------------
     v2.3: bez opóźnienia - silnik dźwięku budzi się już przy dotknięciu ekranu (zanim przeglądarka zgłosi kliknięcie),
     usypia dopiero po 45 s ciszy albo po schowaniu aplikacji, a dźwięk startuje od razu (bez zapasu czasu). */
  let ctx = null, idle = null;
  const IDLE_MS = 45000;
  function audio() {
    if (!ctx) {
      try { if (navigator.audioSession) navigator.audioSession.type = "ambient"; } catch (e) { /* starsze przeglądarki */ }
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      try { ctx = new AC({ latencyHint: "interactive" }); } catch (e) { try { ctx = new AC(); } catch (e2) { return null; } }
      try {                                             // cichy impuls: uruchamia tor dźwięku od razu
        const b = ctx.createBuffer(1, 1, ctx.sampleRate), s = ctx.createBufferSource();
        s.buffer = b; s.connect(ctx.destination); s.start(0);
      } catch (e) { /* bez znaczenia */ }
    }
    if (ctx.state !== "running" && !document.hidden) ctx.resume().catch(() => {});
    clearTimeout(idle);
    idle = setTimeout(() => { if (ctx && ctx.state === "running") ctx.suspend().catch(() => {}); }, IDLE_MS);
    return ctx;
  }
  document.addEventListener("visibilitychange", () => {
    if (!ctx) return;
    if (document.hidden) { clearTimeout(idle); if (ctx.state === "running") ctx.suspend().catch(() => {}); }
  });
  function tone(t0, freq, dur, out, { type = "sine", gain = .5, to = 0, attack = .006 } = {}) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(freq, t0);
    if (to) o.frequency.exponentialRampToValueAtTime(to, t0 + dur);
    g.gain.setValueAtTime(.0001, t0);
    g.gain.exponentialRampToValueAtTime(gain, t0 + attack);
    g.gain.exponentialRampToValueAtTime(.0001, t0 + dur);
    o.connect(g); g.connect(out);
    o.start(t0); o.stop(t0 + dur + .03);
  }
  const arp = (t, fs, step, dur, out, opt) => fs.forEach((f, i) => tone(t + i * step, f, dur, out, opt));
  const SOUNDS = {
    tap: (t, o) => tone(t, 1500, .03, o, { gain: .18, to: 1100 }),
    add: (t, o) => tone(t, 600, .09, o, { gain: .45, to: 900 }),
    stage: (t, o) => { tone(t, 880, .12, o, { type: "triangle", gain: .5 }); tone(t + .08, 1175, .22, o, { type: "triangle", gain: .45 }); },
    // v3.0 Beta: RPG - brzęk monet, zakładanie przedmiotu, łup
    coin: (t, o) => { tone(t, 2093, .09, o, { type: "triangle", gain: .3 }); tone(t + .06, 2637, .16, o, { type: "triangle", gain: .28 }); tone(t + .13, 3136, .2, o, { gain: .14 }); },
    equip: (t, o) => { tone(t, 220, .12, o, { type: "triangle", gain: .5, to: 150 }); tone(t + .05, 1400, .05, o, { gain: .12, to: 900 }); },
    loot: (t, o) => { arp(t, [784, 988, 1319, 1568, 2093], .05, .2, o, { type: "triangle", gain: .3 }); },
    // v3.0 Beta 1.1: kowal - uderzenie młota o kowadło (metaliczny dźwięk) i udane ulepszenie
    anvil: (t, o) => { tone(t, 150, .09, o, { gain: .55, to: 70 }); tone(t, 1760, .32, o, { type: "triangle", gain: .3 }); tone(t, 2489, .22, o, { gain: .14 }); tone(t + .01, 3520, .12, o, { gain: .08 }); },
    forge: (t, o) => { tone(t, 1319, .2, o, { type: "triangle", gain: .35 }); arp(t + .08, [1568, 2093, 2637], .07, .3, o, { type: "triangle", gain: .28 }); },
    // v3.0 Beta 1.2: zaklinacz - magiczny szum (krąg runiczny), pojawienie się zaklęcia dodatniego / ujemnego, 0 zaklęć
    magic: (t, o) => { tone(t, 330, .9, o, { gain: .16, to: 660 }); arp(t + .1, [1175, 1397, 1760, 2093, 2349, 2793], .11, .35, o, { gain: .1 }); tone(t + .2, 2637, .6, o, { type: "triangle", gain: .08, to: 3520 }); },
    runeGood: (t, o) => { tone(t, 1568, .16, o, { type: "triangle", gain: .3 }); tone(t + .07, 2349, .3, o, { gain: .16 }); },
    runeBad: (t, o) => { tone(t, 392, .22, o, { type: "triangle", gain: .35, to: 330 }); tone(t + .05, 466, .25, o, { gain: .12, to: 392 }); },
    fizzle: (t, o) => { tone(t, 880, .5, o, { gain: .18, to: 220 }); tone(t + .1, 660, .45, o, { type: "triangle", gain: .1, to: 180 }); },
    // v3.0 Beta 1.3: skrzynie - stuk przy potrząsaniu, otwarcie wieka (skrzypnięcie + blask), kryształy
    knock: (t, o) => { tone(t, 140, .08, o, { gain: .5, to: 90 }); tone(t, 520, .05, o, { type: "triangle", gain: .12, to: 380 }); },
    chestOpen: (t, o) => { tone(t, 180, .28, o, { type: "sawtooth", gain: .06, to: 260 }); arp(t + .18, [1047, 1319, 1568, 2093, 2637], .06, .32, o, { type: "triangle", gain: .26 }); tone(t + .5, 3136, .6, o, { gain: .1 }); },
    crystal: (t, o) => { tone(t, 2349, .12, o, { gain: .22 }); tone(t + .05, 3136, .22, o, { gain: .16 }); tone(t + .1, 3951, .3, o, { type: "triangle", gain: .1 }); },
    // v3.0 Beta 1.4: pety - pęknięcie skorupki, wyklucie (jasna melodia), awans peta (krótki, cichszy od awansu postaci)
    crack: (t, o) => { tone(t, 2600, .03, o, { type: "square", gain: .08, to: 1400 }); tone(t + .02, 900, .05, o, { type: "triangle", gain: .2, to: 500 }); },
    hatch: (t, o) => { tone(t, 1200, .06, o, { type: "square", gain: .06, to: 600 }); arp(t + .1, [784, 988, 1175, 1568, 1976], .07, .3, o, { type: "triangle", gain: .3 }); tone(t + .45, 2349, .5, o, { gain: .12 }); },
    petLevel: (t, o) => { arp(t, [1175, 1480, 1760], .06, .22, o, { type: "triangle", gain: .3 }); tone(t + .18, 2349, .3, o, { gain: .12 }); },
    save: (t, o) => { tone(t, 784, .18, o, { type: "triangle", gain: .5 }); tone(t + .09, 1175, .32, o, { type: "triangle", gain: .45 }); },
    quest: (t, o) => { tone(t, 988, .14, o, { type: "triangle", gain: .5 }); tone(t + .1, 1319, .34, o, { type: "triangle", gain: .5 }); },
    record: (t, o) => { arp(t, [1047, 1319, 1568, 2093], .06, .22, o, { type: "triangle", gain: .4 }); tone(t + .26, 2637, .45, o, { gain: .2 }); },
    level: (t, o) => {
      arp(t, [523, 659, 784, 1047, 1319], .08, .28, o, { type: "square", gain: .1 });
      tone(t + .42, 1047, .75, o, { type: "triangle", gain: .32 }); tone(t + .42, 1319, .75, o, { type: "triangle", gain: .26 });
    },
    badge0: (t, o) => arp(t, [523, 659], .1, .28, o, { type: "triangle", gain: .5 }),
    badge1: (t, o) => arp(t, [587, 740, 880], .09, .3, o, { type: "triangle", gain: .48 }),
    badge2: (t, o) => { arp(t, [659, 831, 988, 1319], .08, .3, o, { type: "triangle", gain: .45 }); tone(t + .32, 1319, .55, o, { gain: .25 }); },
    badge3: (t, o) => { arp(t, [1319, 1760, 2349, 2637], .07, .6, o, { gain: .32 }); arp(t + .35, [3136, 3520, 3136], .06, .2, o, { gain: .1 }); },
    badge4: (t, o) => { arp(t, [880, 1109, 1319, 1760, 2217], .07, .45, o, { type: "triangle", gain: .35 }); arp(t + .4, [2637, 3136, 2637, 3520], .05, .25, o, { gain: .12 }); },
    badge5: (t, o) => {
      tone(t, 110, .7, o, { gain: .8, to: 48, attack: .01 });
      arp(t + .05, [392, 523, 659, 784], .1, .26, o, { type: "square", gain: .12 });
      [523, 659, 784, 1047].forEach(f => tone(t + .5, f, 1, o, { type: "triangle", gain: .2 }));
    },
    swCount: (t, o) => tone(t, 660, .09, o, { gain: .8 }),
    swGo: (t, o) => tone(t, 1100, .35, o, { gain: .9 }),
    swStop: (t, o) => { tone(t, 880, .1, o, { gain: .8 }); tone(t + .14, 880, .1, o, { gain: .8 }); },
  };
  function play(name) {
    const c = cfg(), vol = (name.startsWith("sw") ? c.swVol : c.vol) / 100;
    if (vol <= 0 || !SOUNDS[name]) return;
    const a = audio(); if (!a) return;
    try {
      const out = a.createGain();
      out.gain.value = Math.pow(vol, 1.5) * .6;
      out.connect(a.destination);
      SOUNDS[name](a.currentTime, out);                // v2.3: od razu (wcześniej +20 ms zapasu)
    } catch (e) { /* bez dźwięku */ }
  }
  /* dotknięcie ekranu odblokowuje i budzi dźwięk (wymóg przeglądarek) - zanim padnie kliknięcie */
  function unlock() { const c = cfg(); if (c.vol > 0 || c.swVol > 0) audio(); }
  function vibrate(pattern, stopwatch = false) {
    const c = cfg();
    if ((stopwatch ? c.swVib : c.vib) && navigator.vibrate) try { navigator.vibrate(pattern); } catch (e) { /* brak wibracji */ }
  }

  /* ---------------- cząsteczki ----------------
     Kolory i kształty zależą od poziomu odznaki: brąz, srebro - iskry; złoto - gwiazdki; diament - migoczące odłamki;
     platyna - opalizujące gwiazdki; elita - unoszący się żar. Rekord: złote gwiazdki, awans: konfetti. */
  const rnd = (a, b) => a + Math.random() * (b - a), pick = a => a[Math.floor(Math.random() * a.length)];
  const KINDS = {
    0: { cols: ["#e0975a", "#f3bf8a", "#b06a35"], n: 30, shape: "dot", sp: [2, 6], g: .16, life: [50, 80], size: [2, 4] },
    1: { cols: ["#eef2f9", "#c2cbdc", "#ffffff"], n: 36, shape: "dot", sp: [2, 7], g: .14, life: [55, 85], size: [2, 4] },
    2: { cols: ["#ffd056", "#f6bd47", "#fff1c2"], n: 46, shape: "star", sp: [3, 8], g: .13, life: [60, 95], size: [4, 7] },
    3: { cols: ["#7fe3ff", "#c9f6ff", "#ffffff", "#5ccfee"], n: 54, shape: "shard", sp: [3, 9], g: .1, life: [65, 105], size: [4, 8], tw: true },
    4: { cols: ["#e4a3ff", "#86b6ff", "#6ee0b2", "#ffffff"], n: 60, shape: "star", sp: [3, 9], g: .09, life: [70, 110], size: [4, 8], tw: true },
    5: { cols: ["#ff2f45", "#ff8a1f", "#ffd447", "#fff3c4"], n: 70, shape: "ember", sp: [1.5, 5], g: -.05, life: [70, 125], size: [2, 5], fire: true, waves: 3 },
    record: { cols: ["#ffd056", "#fff1c2", "#f6bd47", "#5ccfee"], n: 40, shape: "star", sp: [3, 8], g: .12, life: [55, 90], size: [4, 7] },
    level: { cols: ["#f6bd47", "#ffffff", "#5ccfee", "#4fd88a", "#b48cff"], n: 70, shape: "confetti", sp: [4, 10], g: .18, life: [70, 110], size: [5, 9] },
    forge: { cols: ["#ffd447", "#ff8a1f", "#fff3c4", "#ff5a1f"], n: 26, shape: "dot", sp: [2.5, 8], g: .3, life: [18, 38], size: [1.5, 3.2] },   // v3.0 Beta 1.1: iskry kuźni
    magic: { cols: ["#c79bff", "#a65cff", "#5ccfee", "#ffffff"], n: 30, shape: "star", sp: [1.5, 5], g: -.02, life: [40, 70], size: [3, 6] },   // v3.0 Beta 1.2: zaklinacz
    chest: { cols: ["#ffd056", "#fff1c2", "#9be8ff", "#ffffff", "#f6bd47"], n: 44, shape: "star", sp: [2.5, 8], g: .1, life: [50, 85], size: [3, 7], tw: true },   // v3.0 Beta 1.3: skrzynia
    hatch: { cols: ["#fff1c2", "#f3ead7", "#ffd056", "#ffffff", "#c9a27e"], n: 40, shape: "shard", sp: [2.5, 7.5], g: .16, life: [45, 80], size: [3, 6] },   // v3.0 Beta 1.4: skorupki
    pet: { cols: ["#f6bd47", "#ffffff", "#4fd88a", "#fff1c2"], n: 24, shape: "star", sp: [1.5, 5], g: .06, life: [40, 70], size: [3, 6] },   // awans peta
    // v3.0 Beta 1.10: pojedynek - iskry trafienia, gwiazdki krytyka, odłamki bloku
    duelHit: { cols: ["#ff5a4a", "#ffb04a", "#ffffff"], n: 16, shape: "dot", sp: [2, 6.5], g: .22, life: [16, 30], size: [1.5, 3.2] },
    duelCrit: { cols: ["#ffd056", "#fff1c2", "#ff8a1f", "#ffffff"], n: 32, shape: "star", sp: [3, 8.5], g: .16, life: [26, 48], size: [3, 6.5] },
    duelBlock: { cols: ["#9be8ff", "#5ccfee", "#ffffff"], n: 18, shape: "shard", sp: [2, 6], g: .12, life: [18, 34], size: [3, 5.5] },
  };
  let cv = null, g2 = null, parts = [], raf = 0, last = 0, dpr = 1;
  function canvas() {
    if (!cv) { cv = document.createElement("canvas"); cv.id = "fxc"; cv.setAttribute("aria-hidden", "true"); document.body.appendChild(cv); g2 = cv.getContext("2d"); }
    dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.round(innerWidth * dpr), h = Math.round(innerHeight * dpr);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    cv.hidden = false;
  }
  function spawn(K, x0, y0, n, extraCol) {
    const cols = extraCol ? [extraCol, ...K.cols] : K.cols;
    for (let i = 0; i < n; i++) {
      const a = K.fire ? rnd(-Math.PI * .9, -Math.PI * .1) : rnd(0, Math.PI * 2), v = rnd(...K.sp);
      parts.push({ x: x0 + (K.fire ? rnd(-110, 110) : rnd(-6, 6)), y: y0 + (K.fire ? rnd(0, 70) : rnd(-6, 6)),
                   vx: Math.cos(a) * v, vy: Math.sin(a) * v - (K.fire ? 0 : rnd(1, 3)), g: K.g, life: rnd(...K.life), age: 0,
                   size: rnd(...K.size), col: pick(cols), shape: K.shape, rot: rnd(0, 6.3), vr: rnd(-.25, .25),
                   tw: K.tw, fire: K.fire, drag: K.fire ? .99 : .975 });
    }
  }
  function burst(kind, opt = {}) {
    const K = KINDS[kind];
    if (!K || !enabled()) return;
    canvas();
    const x0 = opt.x ?? innerWidth / 2, y0 = opt.y ?? innerHeight * .38;
    spawn(K, x0, y0, K.n, opt.color);
    for (let w = 1; w < (K.waves || 1); w++) setTimeout(() => { spawn(K, x0, y0, Math.round(K.n * .6), opt.color); if (!raf) start(); }, w * 280);
    if (!raf) start();
  }
  function start() { last = performance.now(); raf = requestAnimationFrame(step); }
  function shape(c, p) {
    const s = p.size;
    c.save(); c.translate(p.x, p.y); c.rotate(p.rot);
    c.beginPath();
    if (p.shape === "star") {
      for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? s * .42 : s; c.lineTo(r * Math.cos(a), r * Math.sin(a)); }
    } else if (p.shape === "shard") {
      c.moveTo(0, -s); c.lineTo(s * .45, 0); c.lineTo(0, s); c.lineTo(-s * .45, 0);
    } else if (p.shape === "confetti") {
      c.rect(-s / 2, -s / 4 * Math.abs(Math.cos(p.rot * 2)) - .5, s, s / 2 * Math.abs(Math.cos(p.rot * 2)) + 1);
    } else {
      c.arc(0, 0, p.shape === "ember" ? s * (1 - p.age / p.life * .6) : s / 2 + .5, 0, Math.PI * 2);
    }
    c.closePath(); c.fill(); c.restore();
  }
  function step(now) {
    const f = Math.min(3, (now - last) / 16.67); last = now;
    const c = g2;
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, innerWidth, innerHeight);
    parts = parts.filter(p => (p.age += f) < p.life);
    for (const p of parts) {
      const d = Math.pow(p.drag, f);
      p.vx *= d; p.vy = p.vy * d + p.g * f; p.x += p.vx * f; p.y += p.vy * f; p.rot += p.vr * f;
      if (p.fire) p.vx += rnd(-.18, .18) * f;
      const k = p.age / p.life;
      let al = k < .08 ? k / .08 : 1 - Math.pow((k - .08) / .92, 2);
      if (p.tw) al *= .5 + .5 * Math.abs(Math.sin(p.age * .35 + p.rot * 3));
      c.globalAlpha = Math.max(0, Math.min(1, al));
      c.globalCompositeOperation = p.fire ? "lighter" : "source-over";
      c.fillStyle = p.col;
      shape(c, p);
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    if (parts.length) raf = requestAnimationFrame(step);
    else { raf = 0; c.clearRect(0, 0, innerWidth, innerHeight); cv.hidden = true; }
  }

  /* liczba „+XP” rośnie od zera (krótko, z wyhamowaniem) */
  function countUp(el, to, prefix = "+", suffix = " XP", ms = 700) {
    if (!el) return;
    if (!enabled() || to <= 0) { el.textContent = prefix + to + suffix; return; }
    const t0 = performance.now();
    // Beta 1.8: znacznik czasu klatki (rAF) bywa wcześniejszy niż t0 - postęp od 0, bez ujemnych liczb („+-1555 XP”)
    const tick = now => { const k = Math.max(0, Math.min(1, (now - t0) / ms)), v = Math.round(to * (1 - Math.pow(1 - k, 3))); el.textContent = prefix + v + suffix; if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  applyAnim();
  /* diagnostyka (konsola): stan silnika dźwięku i jego opóźnienie w milisekundach */
  const info = () => ctx ? { state: ctx.state, base_ms: Math.round((ctx.baseLatency || 0) * 1000), out_ms: Math.round((ctx.outputLatency || 0) * 1000) } : { state: "brak" };
  return { cfg, set, play, unlock, vibrate, burst, countUp, enabled, info, rpgMode };
})();
