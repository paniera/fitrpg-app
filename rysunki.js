/* FitRPG MOBILE - rysunki SVG: medale odznak, ikony, sylwetka mapy ciała i kolor zmęczenia.
   Przeniesione 1:1 z rysowania na komputerze (draw_medal / draw_icon / draw_body w fitrpg.py, Tkinter).
   Wygładzone kształty jak w Tkinterze (smooth=True): krzywe przez środki boków, wierzchołki jako punkty kontrolne. */
"use strict";
const R2 = v => Math.round(v * 100) / 100;
const xy = pts => { const o = []; for (let i = 0; i < pts.length; i += 2) o.push(R2(pts[i]) + "," + R2(pts[i + 1])); return o.join(" "); };
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const pairs = flat => { const o = []; for (let i = 0; i < flat.length; i += 2) o.push([flat[i], flat[i + 1]]); return o; };

/* wygładzony zamknięty wielokąt (Tk: polygon smooth=True) */
function smoothClosed(p) {
  const n = p.length, m0 = mid(p[n - 1], p[0]);
  let d = `M${R2(m0[0])},${R2(m0[1])}`;
  for (let i = 0; i < n; i++) { const m = mid(p[i], p[(i + 1) % n]); d += `Q${R2(p[i][0])},${R2(p[i][1])} ${R2(m[0])},${R2(m[1])}`; }
  return d + "Z";
}
/* wygładzona otwarta linia (Tk: line smooth=True) */
function smoothOpen(p) {
  let d = `M${R2(p[0][0])},${R2(p[0][1])}`;
  for (let i = 1; i < p.length - 1; i++) { const e = i === p.length - 2 ? p[p.length - 1] : mid(p[i], p[i + 1]); d += `Q${R2(p[i][0])},${R2(p[i][1])} ${R2(e[0])},${R2(e[1])}`; }
  return d;
}

/* ikona odznaki (draw_icon); bg = kolor tarczy medalu (wyryty napis na nagrobku) */
function drawIcon(name, x, y, s, c, bg = "#141824") {
  const w = Math.max(2, Math.floor(s / 3.5)), w1 = Math.max(1, w - 1);
  const ln = (pts, ww = w) => `<polyline points="${xy(pts)}" fill="none" stroke="${c}" stroke-width="${ww}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const poly = pts => `<polygon points="${xy(pts)}" fill="${c}" stroke="${c}"/>`;
  const rect = (x1, y1, x2, y2, fill = true, ww = 1) => `<rect x="${R2(x1)}" y="${R2(y1)}" width="${R2(x2 - x1)}" height="${R2(y2 - y1)}" fill="${fill ? c : "none"}" stroke="${c}" stroke-width="${ww}"/>`;
  const oval = (x1, y1, x2, y2, fill = true, ww = 1) => `<ellipse cx="${R2((x1 + x2) / 2)}" cy="${R2((y1 + y2) / 2)}" rx="${R2((x2 - x1) / 2)}" ry="${R2((y2 - y1) / 2)}" fill="${fill ? c : "none"}" stroke="${c}" stroke-width="${ww}"/>`;
  switch (name) {
    case "dumbbell": return rect(x - s, y - s * .55, x - s * .6, y + s * .55) + rect(x + s * .6, y - s * .55, x + s, y + s * .55) + rect(x - s * .6, y - s * .18, x + s * .6, y + s * .18);
    case "bolt": return poly([x + .2 * s, y - s, x - .6 * s, y + .15 * s, x - .05 * s, y + .15 * s, x - .2 * s, y + s, x + .6 * s, y - .15 * s, x + .05 * s, y - .15 * s]);
    case "crown": return poly([x - s, y + .7 * s, x - s, y - .5 * s, x - .45 * s, y + .1 * s, x, y - .8 * s, x + .45 * s, y + .1 * s, x + s, y - .5 * s, x + s, y + .7 * s]);
    case "flame": return `<path d="${smoothClosed(pairs([x, y - s, x + .55 * s, y - .2 * s, x + .8 * s, y + .3 * s, x + .4 * s, y + .9 * s, x - .4 * s, y + .9 * s, x - .8 * s, y + .3 * s, x - .5 * s, y - .3 * s, x - .15 * s, y - .05 * s]))}" fill="${c}" stroke="${c}"/>`;
    case "clock": return oval(x - s, y - s, x + s, y + s, false, w) + ln([x, y, x, y - s * .6]) + ln([x, y, x + s * .45, y + s * .2]);
    case "runner": return oval(x + .1 * s, y - s, x + .5 * s, y - .6 * s) + ln([x + .25 * s, y - .5 * s, x - .05 * s, y + .1 * s]) +
      ln([x - .05 * s, y + .1 * s, x + .35 * s, y + .45 * s, x + .25 * s, y + .95 * s]) + ln([x - .05 * s, y + .1 * s, x - .45 * s, y + .45 * s, x - .8 * s, y + .4 * s]) +
      ln([x + .2 * s, y - .4 * s, x + .7 * s, y - .05 * s]) + ln([x + .2 * s, y - .4 * s, x - .3 * s, y - .1 * s]);
    case "bike": return [-.55, .55].map(dx => oval(x + dx * s - .38 * s, y + .3 * s - .38 * s, x + dx * s + .38 * s, y + .3 * s + .38 * s, false, w)).join("") +
      ln([x - .55 * s, y + .3 * s, x - .1 * s, y - .25 * s, x + .55 * s, y + .3 * s]) + ln([x - .1 * s, y - .25 * s, x + .3 * s, y - .25 * s, x + .4 * s, y - .55 * s]);
    case "calendar": return rect(x - s, y - .8 * s, x + s, y + .9 * s, false, w) + rect(x - s, y - .8 * s, x + s, y - .3 * s) +
      [0, 1, 2].map(i => oval(x - .65 * s + i * .55 * s, y + .1 * s, x - .45 * s + i * .55 * s, y + .35 * s)).join("");
    case "pushup": return ln([x - s, y + .35 * s, x + .75 * s, y - .15 * s]) + oval(x + .75 * s, y - .5 * s, x + s * 1.1, y - .15 * s) +
      ln([x + .5 * s, y - .05 * s, x + .5 * s, y + .75 * s]) + ln([x - s, y + .8 * s, x + s, y + .8 * s], w1);
    case "pullup": return ln([x - s, y - .9 * s, x + s, y - .9 * s]) + ln([x - .4 * s, y - .9 * s, x - .25 * s, y - .3 * s]) + ln([x + .4 * s, y - .9 * s, x + .25 * s, y - .3 * s]) +
      oval(x - .25 * s, y - .35 * s, x + .25 * s, y + .1 * s) + ln([x, y + .1 * s, x, y + .85 * s]);
    case "tomb": {                                                     // v2.3.3: nagrobek z wyrytym „RIP” (odznaka „Zaraz umrę”)
      const r = .75 * s, top = y - .25 * s, bot = y + .62 * s, f = .62 * s;
      return `<path d="M${R2(x - r)},${R2(bot)}L${R2(x - r)},${R2(top)}A${R2(r)},${R2(r)} 0 0 1 ${R2(x + r)},${R2(top)}L${R2(x + r)},${R2(bot)}Z" fill="${c}" stroke="${c}" stroke-linejoin="round"/>` +
        rect(x - s, bot, x + s, y + .9 * s) +
        `<text x="${R2(x)}" y="${R2(y - .1 * s + .36 * f)}" font-size="${R2(f)}" font-weight="800" font-family="Arial,Helvetica,sans-serif" text-anchor="middle" textLength="${R2(1.12 * s)}" lengthAdjust="spacingAndGlyphs" fill="${bg}">RIP</text>`;
    }
    case "sword": return ln([x - .7 * s, y + .8 * s, x + .7 * s, y - .8 * s]) + ln([x - .55 * s, y + .05 * s, x - .05 * s, y + .55 * s]);
    case "shield": return poly([x - .8 * s, y - .8 * s, x + .8 * s, y - .8 * s, x + .8 * s, y + .1 * s, x, y + .95 * s, x - .8 * s, y + .1 * s]);
    case "trophy": return poly([x - .7 * s, y - .8 * s, x + .7 * s, y - .8 * s, x + .5 * s, y + .1 * s, x - .5 * s, y + .1 * s]) +
      rect(x - .12 * s, y + .1 * s, x + .12 * s, y + .5 * s) + rect(x - .5 * s, y + .5 * s, x + .5 * s, y + .8 * s) +
      ln([x - .7 * s, y - .6 * s, x - .95 * s, y - .2 * s, x - .5 * s, y], w1) + ln([x + .7 * s, y - .6 * s, x + .95 * s, y - .2 * s, x + .5 * s, y], w1);
    case "swim": return `<path d="${smoothOpen(pairs([x - s, y + .35 * s, x - .5 * s, y + .05 * s, x, y + .35 * s, x + .5 * s, y + .05 * s, x + s, y + .35 * s]))}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>` +
      oval(x - .45 * s, y - .75 * s, x - .05 * s, y - .35 * s) + ln([x - .2 * s, y - .3 * s, x + .6 * s, y - .6 * s]);
    default: {                                                         // gwiazda
      const p = [];
      for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 === 0 ? s : s * .42; p.push(x + rr * Math.cos(a), y + rr * Math.sin(a)); }
      return poly(p);
    }
  }
}

/* medal (draw_medal): brąz, srebro, złoto, diament (ośmiokąt), platyna (opalizujące pasy), elita.
   v2.2.1: elita świeci jak jej napis - ognisty wieniec (czerwień, pomarańcz, złoto), ognista ikona, przesuwający się
   połysk i pulsująca poświata (style.css: .medal.elite-m). v2.3: platyna ma sam przesuwający się połysk (bez
   poświaty), diament iskrzy - błyski na fasetach, jakby odbijał światło (.plat-m, .dia-m). Identyfikatory gradientów
   są unikalne na stronie. */
let medalSeq = 0;
function drawMedal(T, tier, icon, earned, r) {
  let [, main, edge, light] = T[tier];
  if (!earned) [main, edge, light] = ["#2b3040", "#1b1f2b", "#3a4054"];
  let disc = light, icol = edge;
  const elite = tier === 5 && earned, plat = tier === 4 && earned, dia = tier === 3 && earned, shine = elite || plat;
  const w = Math.max(1, Math.floor(r / 9)), cx = r + 3, cy = r + 3;
  const W = 2 * r + 6, H = r >= 14 ? Math.ceil(cy + r * 1.6) : W;
  const circ = (rr, fill, stroke, sw) => `<circle cx="${cx}" cy="${cy}" r="${R2(rr)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
  const at = (a, rr) => [cx + rr * Math.cos(a), cy + rr * Math.sin(a)];
  let o = "", id = "";
  if (shine) {
    id = "md" + (++medalSeq);
    o += `<defs><linearGradient id="${id}s" x1="0" y1="0" x2="1" y2=".45"><stop offset=".38" stop-color="#fffbe8" stop-opacity="0"/><stop offset=".5" stop-color="#fffbe8" stop-opacity="${elite ? .85 : .75}"/><stop offset=".62" stop-color="#fffbe8" stop-opacity="0"/></linearGradient>` +
      `<clipPath id="${id}c"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath>`;
    if (elite) {
      icol = `url(#${id}i)`;
      o += `<linearGradient id="${id}f" gradientUnits="userSpaceOnUse" x1="${cx - r}" y1="0" x2="${cx + r}" y2="0">` +
        `<stop offset="0" stop-color="#ff2f45"/><stop offset=".28" stop-color="#ff8a1f"/><stop offset=".5" stop-color="#ffd447"/><stop offset=".72" stop-color="#ff8a1f"/><stop offset="1" stop-color="#ff2f45"/></linearGradient>` +
        `<linearGradient id="${id}i" gradientUnits="userSpaceOnUse" x1="0" y1="${R2(cy + r * .45)}" x2="0" y2="${R2(cy - r * .45)}">` +
        `<stop offset="0" stop-color="#ff3b30"/><stop offset=".5" stop-color="#ff9a2a"/><stop offset="1" stop-color="#ffe066"/></linearGradient>`;
    }
    o += `</defs>`;
  }
  if (r >= 14) {                                                       // wstążki
    const rb = elite ? "#8a0f18" : edge;
    for (const sg of [-1, 1]) o += `<polygon points="${xy([cx + sg * r * .6, cy + r * .55, cx + sg * r * .1, cy + r * .85, cx + sg * r * .35, cy + r * 1.55, cx + sg * r * .7, cy + r * 1.2])}" fill="${rb}"/>`;
  }
  if (elite) {
    const p = [];
    for (let i = 0; i < 24; i++) p.push(...at(Math.PI * 2 * i / 24, r * (i % 2 === 0 ? 1 : .86)));
    o += `<polygon points="${xy(p)}" fill="url(#${id}f)" stroke="#ffe27a" stroke-width="${r >= 14 ? 1 : .6}" stroke-linejoin="round"/>` +
      circ(r * .8, "#140406", `url(#${id}f)`, w + .5);
  } else if (tier === 3 && earned) {
    const p = [];
    for (let i = 0; i < 8; i++) p.push(...at(Math.PI / 8 + Math.PI * 2 * i / 8, r));
    o += `<polygon points="${xy(p)}" fill="${main}" stroke="${edge}" stroke-width="${w + 1}"/>`;
    for (let i = 0; i < 8; i++) { const a = Math.PI / 8 + Math.PI * 2 * i / 8; o += `<polyline points="${xy([...at(a, r * .72), ...at(a, r)])}" stroke="#ffffff" stroke-width="1"/>`; }
  } else {
    o += circ(r, main, edge, w);
    if (tier === 4 && earned) {                                        // platyna: opalizujące pasy (łuki Tk: kąty przeciwnie do zegara)
      ["#e4a3ff", "#86b6ff", "#6ee0b2"].forEach((col, k) => {
        const a0 = (25 + 120 * k) * Math.PI / 180, a1 = a0 + 62 * Math.PI / 180;
        o += `<path d="M${cx},${cy}L${R2(cx + r * Math.cos(a0))},${R2(cy - r * Math.sin(a0))}A${r},${r} 0 0 0 ${R2(cx + r * Math.cos(a1))},${R2(cy - r * Math.sin(a1))}Z" fill="${col}"/>`;
      });
      o += circ(r, "none", edge, w);
    }
  }
  if (dia) {                                                           // odbłysk na dwóch górnych fasetach
    const a = k => Math.PI / 8 + Math.PI * 2 * k / 8;
    o += `<polygon class="glint" points="${xy([...at(a(4), r), ...at(a(5), r), ...at(a(6), r), ...at(a(6), r * .72), ...at(a(5), r * .72), ...at(a(4), r * .72)])}" fill="#ffffff"/>`;
  }
  if (!elite) o += circ(r * .72, disc, edge, Math.max(1, w - 1));
  o += drawIcon(icon, cx, cy, r * .4, icol, elite ? "#140406" : disc);
  if (shine) o += `<g clip-path="url(#${id}c)"><rect class="mshine" x="0" y="0" width="${W}" height="${W}" fill="url(#${id}s)"/></g>`;
  if (dia) {                                                           // iskry: czteroramienne błyski w różnych chwilach
    const sp = (x, y, s, k) => { x = R2(x); y = R2(y); s = R2(Math.max(2, s)); return `<path class="spark s${k}" d="M${x} ${R2(y - s)}Q${x} ${y} ${R2(x + s)} ${y}Q${x} ${y} ${x} ${R2(y + s)}Q${x} ${y} ${R2(x - s)} ${y}Q${x} ${y} ${x} ${R2(y - s)}Z" fill="#ffffff"/>`; };
    o += sp(...at(-Math.PI / 4, r * .86), r * .3, 1) + sp(...at(Math.PI * .8, r * .84), r * .22, 2) + sp(...at(Math.PI * .45, r * .5), r * .2, 3);
  }
  const cls = elite ? " elite-m" : plat ? " plat-m" : dia ? " dia-m" : "";
  return `<svg class="medal${cls}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${o}</svg>`;
}

/* ---------------- ikony interfejsu (v2.2.1) ----------------
   Własne, proste ikony zamiast emotek: każda ma inny kształt i własne kolory, więc łatwo je rozróżnić. Rysunek w
   siatce 24×24; ic(nazwa, rozmiar) zwraca gotowy znacznik <svg>. Ikony „tick”, „close”, „camera”, „chevL”, „chevR”
   mają kolor tekstu (currentColor) - do przycisków. */
const starPts = (cx, cy, R, r) => { const p = []; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r : R; p.push(R2(cx + rr * Math.cos(a)) + "," + R2(cy + rr * Math.sin(a))); } return p; };
const gearPts = (cx, cy, s) => { const p = []; for (let k = 0; k < 8; k++) { const b = k * Math.PI / 4; for (const [da, rr] of [[-.3, .62], [-.17, .98], [.17, .98], [.3, .62]]) p.push(R2(cx + rr * s * Math.cos(b + da)) + "," + R2(cy + rr * s * Math.sin(b + da))); } return p.join(" "); };
const IC_STAR = starPts(12, 12.8, 10.2, 4.3);
const icStar = (lt, dk) => `<polygon points="${IC_STAR.join(" ")}" fill="${lt}" stroke="${lt}" stroke-width="1.2" stroke-linejoin="round"/>` +
  `<polygon points="${IC_STAR.slice(0, 6).join(" ")}" fill="${dk}" stroke="${dk}" stroke-width="1.2" stroke-linejoin="round"/>`;
const icPhone = scr => `<rect x="6" y="2" width="12" height="20" rx="2.4" fill="#b7c0d4"/><rect x="7.6" y="4.2" width="8.8" height="14.6" rx=".9" fill="${scr}"/><rect x="10.5" y="19.8" width="3" height="1" rx=".5" fill="#7a8399"/>`;
const icLine = (d, c, w = 2.2) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const ICONS = {
  dumbbell: `<rect x="7" y="10.7" width="10" height="2.6" rx="1" fill="#b7c0d4"/><rect x="2" y="8" width="2.6" height="8" rx="1" fill="#2f97ba"/><rect x="19.4" y="8" width="2.6" height="8" rx="1" fill="#2f97ba"/>` +
    `<rect x="4.3" y="5.5" width="3.2" height="13" rx="1.1" fill="#5ccfee"/><rect x="16.5" y="5.5" width="3.2" height="13" rx="1.1" fill="#5ccfee"/>`,
  star: icStar("#ffd056", "#e9a32c"),
  star0: `<polygon points="${IC_STAR.join(" ")}" fill="none" stroke="#f6bd47" stroke-opacity=".55" stroke-width="1.8" stroke-linejoin="round"/>`,
  fav: icStar("#6fe3a0", "#33b56d"),
  fav0: `<polygon points="${IC_STAR.join(" ")}" fill="none" stroke="#8e95ad" stroke-width="1.8" stroke-linejoin="round"/>`,
  swords: `<polygon points="18.35,16.65 6.25,4.55 3.5,3.5 4.55,6.25 16.65,18.35" fill="#aeb8cc"/><polygon points="5.65,16.65 17.75,4.55 20.5,3.5 19.45,6.25 7.35,18.35" fill="#eef2f9"/>` +
    icLine("M5.1 15.5l3.4 3.4M18.9 15.5l-3.4 3.4", "#f6bd47", 2.3) + icLine("M6.5 17.5l-2.4 2.4M17.5 17.5l2.4 2.4", "#b86b2e", 2.4) +
    `<circle cx="3.4" cy="20.6" r="1.3" fill="#f6bd47"/><circle cx="20.6" cy="20.6" r="1.3" fill="#f6bd47"/>`,
  calendar: `<rect x="3" y="5" width="18" height="16" rx="2.6" fill="#e9edf6"/><path d="M5.6 5h12.8A2.6 2.6 0 0 1 21 7.6V10H3V7.6A2.6 2.6 0 0 1 5.6 5z" fill="#f26d6d"/>` +
    `<rect x="7" y="2.8" width="2.2" height="4.4" rx="1.1" fill="#7a8399"/><rect x="14.8" y="2.8" width="2.2" height="4.4" rx="1.1" fill="#7a8399"/>` +
    [[5.4, 12, "#4fd88a"], [10.3, 12, "#4fd88a"], [15.2, 12, "#b7c0d4"], [5.4, 16.3, "#b7c0d4"], [10.3, 16.3, "#4fd88a"], [15.2, 16.3, "#f6bd47"]]
      .map(([x, y, c]) => `<rect x="${x}" y="${y}" width="3.4" height="2.8" rx=".7" fill="${c}"/>`).join(""),
  grid: `<rect x="3" y="3" width="8" height="8" rx="2.2" fill="#f6bd47"/><rect x="13" y="3" width="8" height="8" rx="2.2" fill="#5ccfee"/>` +
    `<rect x="3" y="13" width="8" height="8" rx="2.2" fill="#4fd88a"/><rect x="13" y="13" width="8" height="8" rx="2.2" fill="#b48cff"/>`,
  people: `<circle cx="16" cy="8.2" r="3.1" fill="#b48cff"/><path d="M10.2 19.5c0-3.4 2.6-5.8 5.8-5.8s5.8 2.4 5.8 5.8z" fill="#b48cff"/>` +
    `<circle cx="9" cy="9.3" r="3.6" fill="#5ccfee" stroke="#10121a" stroke-width="1.3"/><path d="M2 21c0-4 3.1-6.8 7-6.8s7 2.8 7 6.8z" fill="#5ccfee" stroke="#10121a" stroke-width="1.3" stroke-linejoin="round"/>`,
  battery: `<rect x="2.5" y="6.5" width="17" height="11" rx="2.4" fill="none" stroke="#b7c0d4" stroke-width="1.8"/><rect x="19.9" y="9.8" width="2.3" height="4.4" rx="1" fill="#b7c0d4"/>` +
    `<rect x="4.7" y="8.7" width="3.7" height="6.6" rx=".9" fill="#4fd88a"/><rect x="9.2" y="8.7" width="3.7" height="6.6" rx=".9" fill="#4fd88a"/><rect x="13.7" y="8.7" width="3.7" height="6.6" rx=".9" fill="#2f6e4f"/>`,
  notes: `<rect x="3.5" y="2.5" width="13.5" height="19" rx="2" fill="#f4ead0"/>` + icLine("M6.5 7.5h8M6.5 11h8M6.5 14.5h5", "#bfa46a", 1.4) +
    `<path d="M21.2 6.8 14.4 13.6" stroke="#ff9a3c" stroke-width="3.4"/><path d="M22.3 5.7l-1.1 1.1" stroke="#f26d6d" stroke-width="3.4"/>` +
    `<polygon points="15.6,14.8 13.2,12.4 12.1,15.9" fill="#f4d29b"/><circle cx="12.5" cy="15.5" r=".65" fill="#1b1f2b"/>`,
  trophy: icLine("M7.2 5.2H4.3v1.6a3.6 3.6 0 0 0 3.6 3.6M16.8 5.2h2.9v1.6a3.6 3.6 0 0 1-3.6 3.6", "#e0a52e", 1.8) +
    `<path d="M6.8 3.2h10.4v5.6a5.2 5.2 0 0 1-10.4 0z" fill="#f6bd47"/>` + icLine("M9.3 5.5v3.2", "#ffe9a8", 1.5) +
    `<rect x="10.9" y="13.8" width="2.2" height="3.4" fill="#d99a2b"/><rect x="7.4" y="17" width="9.2" height="4" rx="1.1" fill="#c0841f"/><rect x="9.6" y="18.4" width="4.8" height="1.2" rx=".6" fill="#ffe08a"/>`,
  medal: `<polygon points="6,2.5 10.2,2.5 13.2,10 9,10" fill="#5ccfee"/><polygon points="18,2.5 13.8,2.5 10.8,10 15,10" fill="#f26d6d"/>` +
    `<circle cx="12" cy="15.3" r="6.2" fill="#f6bd47" stroke="#d99a2b" stroke-width="1.3"/><polygon points="${starPts(12, 15.5, 3.4, 1.45).join(" ")}" fill="#fff1c2"/>`,
  crown: `<polygon points="3,8 7.6,12.2 12,4.6 16.4,12.2 21,8 19.2,18.5 4.8,18.5" fill="#f6bd47" stroke="#f6bd47" stroke-width="1.2" stroke-linejoin="round"/>` +
    `<rect x="4.6" y="16.4" width="14.8" height="3.6" rx="1.2" fill="#d99a2b"/><circle cx="12" cy="18.2" r="1.2" fill="#f26d6d"/><circle cx="7.9" cy="18.2" r=".95" fill="#5ccfee"/><circle cx="16.1" cy="18.2" r=".95" fill="#5ccfee"/>` +
    `<circle cx="3" cy="8" r="1.4" fill="#ffe08a"/><circle cx="12" cy="4.6" r="1.4" fill="#ffe08a"/><circle cx="21" cy="8" r="1.4" fill="#ffe08a"/>`,
  chart: `<rect x="4" y="12" width="4.2" height="8" rx="1.1" fill="#5ccfee"/><rect x="9.9" y="7" width="4.2" height="13" rx="1.1" fill="#4fd88a"/><rect x="15.8" y="3.5" width="4.2" height="16.5" rx="1.1" fill="#f6bd47"/>` +
    icLine("M2.5 21h19", "#b7c0d4", 1.6),
  phones: `<rect x="1.5" y="6" width="8.4" height="15.5" rx="1.9" fill="#b7c0d4"/><rect x="2.8" y="7.8" width="5.8" height="10.6" rx=".7" fill="#5ccfee"/>` +
    `<rect x="14.1" y="2.5" width="8.4" height="15.5" rx="1.9" fill="#b7c0d4"/><rect x="15.4" y="4.3" width="5.8" height="10.6" rx=".7" fill="#4fd88a"/>` +
    icLine("M6.5 12.5h10.2M13.8 9.6l2.9 2.9-2.9 2.9", "#10121a", 4.4) + icLine("M6.5 12.5h10.2M13.8 9.6l2.9 2.9-2.9 2.9", "#f6bd47", 2.3),
  monitor: `<rect x="2" y="3.5" width="20" height="13.5" rx="2" fill="#b7c0d4"/><rect x="3.6" y="5.1" width="16.8" height="10.3" rx=".8" fill="#5ccfee"/>` +
    `<path d="M3.6 14.2 11.5 5.1h4.2L6.8 15.4H3.6z" fill="#8fe2f6"/><path d="M10.2 17h3.6l.9 3H9.3z" fill="#7a8399"/><rect x="7" y="19.6" width="10" height="1.9" rx=".95" fill="#b7c0d4"/>`,
  share: icLine("M6.5 12 17.5 5.8M6.5 12l11 6.2", "#b7c0d4", 2) +
    `<circle cx="6" cy="12" r="3.4" fill="#5ccfee"/><circle cx="18" cy="5.6" r="3.2" fill="#4fd88a"/><circle cx="18" cy="18.4" r="3.2" fill="#f6bd47"/>`,
  heart: `<path d="M12 21.2s-7.6-4.6-9.4-9.5C1.3 8 3.5 4.3 7.2 4.3c2.1 0 3.7 1.2 4.8 2.9 1.1-1.7 2.7-2.9 4.8-2.9 3.7 0 5.9 3.7 4.6 7.4-1.8 4.9-9.4 9.5-9.4 9.5z" fill="#f26d6d"/>` +
    `<path d="M12 21.2s7.6-4.6 9.4-9.5c1.3-3.7-.9-7.4-4.6-7.4-2.1 0-3.7 1.2-4.8 2.9z" fill="#d94a5c"/>` + icLine("M5.6 8.2c.5-1 1.3-1.5 2.3-1.6", "#ffd0d0", 1.5),
  disk: `<path d="M5 3h12.4L21 6.6V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" fill="#6aa8ff"/><rect x="7" y="3" width="9" height="6" rx=".6" fill="#e9edf6"/>` +
    `<rect x="12.6" y="4.1" width="2.1" height="3.8" rx=".5" fill="#4a6fb0"/><rect x="6" y="12" width="12" height="9" rx="1.1" fill="#f4f6fb"/>` + icLine("M8.2 15h7.6M8.2 18h5", "#9aa6c2", 1.3),
  gear: `<polygon points="${gearPts(12, 12, 10.5)}" fill="#b7c0d4" stroke="#b7c0d4" stroke-width=".8" stroke-linejoin="round"/><circle cx="12" cy="12" r="4.3" fill="#6b7590"/><circle cx="12" cy="12" r="2.3" fill="#5ccfee"/>`,
  phone: icPhone("#5ccfee"),
  send: icPhone("#1d2433") + icLine("M12 15.6V8.4M9 11.3l3-3 3 3", "#4fd88a"),
  receive: icPhone("#1d2433") + icLine("M12 7.4v7.2M9 11.7l3 3 3-3", "#5ccfee"),
  file: `<path d="M6 2.5h8.2L19 7.3V20a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 20V4A1.5 1.5 0 0 1 6 2.5z" fill="#eef2f9"/><path d="M14.2 2.5v3.3a1.5 1.5 0 0 0 1.5 1.5H19z" fill="#b7c0d4"/>` +
    icLine("M7.5 11h8M7.5 14h8M7.5 17h5", "#5ccfee", 1.5),
  folder: `<path d="M2.5 6.5A1.5 1.5 0 0 1 4 5h5.2l2 2.2H20a1.5 1.5 0 0 1 1.5 1.5V18a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 18z" fill="#d99a2b"/>` +
    `<path d="M2.5 10.2h19V18a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 18z" fill="#f6bd47"/>`,
  house: `<rect x="5" y="10.5" width="14" height="10.5" rx="1.2" fill="#f4ead0"/><polygon points="2.5,11.5 12,3.5 21.5,11.5" fill="#f26d6d" stroke="#f26d6d" stroke-width="1.6" stroke-linejoin="round"/>` +
    `<rect x="10.1" y="14.2" width="3.8" height="6.8" rx=".8" fill="#b86b2e"/>`,
  flask: `<path d="M9.2 3.5h5.6v5l5.3 9.2A2.2 2.2 0 0 1 18.2 21H5.8a2.2 2.2 0 0 1-1.9-3.3l5.3-9.2z" fill="#e3e8f2"/>` +
    `<path d="M6.3 13.5h11.4l2.4 4.2A2.2 2.2 0 0 1 18.2 21H5.8a2.2 2.2 0 0 1-1.9-3.3z" fill="#b48cff"/><rect x="8" y="2.2" width="8" height="2.3" rx="1.15" fill="#9aa6c2"/>` +
    `<circle cx="10" cy="17.6" r="1.1" fill="#e6d9ff"/><circle cx="13.6" cy="15.9" r=".75" fill="#e6d9ff"/>`,
  stopwatch: `<rect x="10.2" y="1.6" width="3.6" height="2.6" rx="1" fill="#9aa6c2"/><rect x="11.2" y="3.8" width="1.6" height="2.4" fill="#9aa6c2"/>` + icLine("M18.2 6.6l1.5-1.5", "#9aa6c2") +
    `<circle cx="12" cy="14" r="8.2" fill="#5ccfee"/><circle cx="12" cy="14" r="6.3" fill="#f4f6fb"/>` + icLine("M12 14l2.8-3.9", "#f26d6d", 2) + `<circle cx="12" cy="14" r="1.3" fill="#1d2433"/>`,
  check: `<circle cx="12" cy="12" r="10" fill="#4fd88a"/>` + icLine("M7.2 12.4l3.2 3.2 6.4-6.6", "#0f3a22", 2.6),
  pencil: `<path d="M19.3 4.7 8.4 15.6" stroke="#ff9a3c" stroke-width="4"/><path d="M21 3l-1.7 1.7" stroke="#f26d6d" stroke-width="4"/>` +
    `<polygon points="9.81,17.01 6.99,14.19 5.6,18.4" fill="#f4d29b"/><circle cx="6.1" cy="17.9" r=".8" fill="#1b1f2b"/>`,
  sprout: icLine("M12 21v-8.5", "#3fbf78", 2) + `<path d="M12 14.2C7.3 14.2 4.6 11.4 4.6 7.6c4.5 0 7.4 2.5 7.4 6.6z" fill="#4fd88a"/>` +
    `<path d="M12 12.6c0-4.4 2.8-7.8 7.6-7.8 0 4.8-3 7.8-7.6 7.8z" fill="#9becc0"/>` + icLine("M6.5 21h11", "#b86b2e"),
  ring: `<circle cx="12" cy="12" r="7" fill="none" stroke="#5d6479" stroke-width="2"/>`,
  sound: `<path d="M3 9.2h3.6L12 4.6v14.8l-5.4-4.6H3z" fill="#b7c0d4" stroke="#b7c0d4" stroke-width="1" stroke-linejoin="round"/>` +
    icLine("M15.2 9a4.3 4.3 0 0 1 0 6", "#5ccfee", 2.2) + icLine("M17.8 6.3a8 8 0 0 1 0 11.4", "#4fd88a", 2.2) + icLine("M20.3 3.8a11.6 11.6 0 0 1 0 16.4", "#f6bd47", 2),
  info: `<circle cx="12" cy="12" r="10" fill="#6aa8ff"/><circle cx="12" cy="7.3" r="1.6" fill="#ffffff"/><rect x="10.6" y="10.2" width="2.8" height="8" rx="1.2" fill="#ffffff"/>`,
  sparkle: `<path d="M12 2.5Q12.6 11.4 21.5 12 12.6 12.6 12 21.5 11.4 12.6 2.5 12 11.4 11.4 12 2.5z" fill="#ffd056"/><path d="M19 3.5Q19.2 5.8 21.5 6 19.2 6.2 19 8.5 18.8 6.2 16.5 6 18.8 5.8 19 3.5z" fill="#5ccfee"/>`,
  tick: icLine("M4.5 12.5l4.8 4.8L19.5 7", "currentColor", 2.8),
  close: icLine("M6.5 6.5l11 11M17.5 6.5l-11 11", "currentColor", 2.6),
  chevL: icLine("M15 4.5 7.5 12l7.5 7.5", "currentColor", 2.8),
  chevR: icLine("M9 4.5l7.5 7.5L9 19.5", "currentColor", 2.8),  camera: `<path fill="currentColor" fill-rule="evenodd" d="M4 7h3l1.6-2.4h6.8L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zM12 9a4.3 4.3 0 1 0 0 8.6A4.3 4.3 0 1 0 12 9z"/><circle cx="12" cy="13.3" r="2.3" fill="currentColor"/>`,
  // v3.0 Beta - RPG: hełm (zakładka), monety, kłódka, wygląd, handlarz, kolekcja, zapowiadane działy
  rpg: `<polygon points="4,13 5,7 12,3 19,7 20,13 19,21 5,21" fill="#b7c0d4"/><polygon points="12,3 19,7 20,13 19,21 12,21" fill="#8e98b0"/>` +
    `<rect x="6" y="11.4" width="12" height="2.6" rx=".6" fill="#1b1f2b"/><rect x="11.2" y="3.2" width="1.6" height="17.6" fill="#6b7590"/><path d="M12 3C13 .8 16.8 .6 18.5 2.2 16 2.3 14 2.6 12 3z" fill="#f26d6d"/>`,
  coin: `<circle cx="12" cy="12" r="9.5" fill="#f2c230"/><circle cx="12" cy="12" r="6.8" fill="#e0a51c"/><path d="M12 7.4l1.5 3 3.2.4-2.4 2.2.6 3.2L12 14.7l-2.9 1.5.6-3.2-2.4-2.2 3.2-.4z" fill="#fff0b0"/>`,
  lock: `<path d="M7.5 10.5V8a4.5 4.5 0 0 1 9 0v2.5" fill="none" stroke="#b7c0d4" stroke-width="2.2"/><rect x="5" y="10.2" width="14" height="10.6" rx="2" fill="#f6bd47"/><circle cx="12" cy="15" r="1.7" fill="#5a3d10"/>`,
  brush: `<path d="M20.5 3.5 12 12" stroke="#c49bff" stroke-width="3" stroke-linecap="round"/><path d="M11.5 11c-2.6-.6-4.8 1-5 3.6-.2 2-1.4 3.3-3 3.9 3.5 2.2 9.4 1.6 10.3-2.5.4-1.7-.4-4.3-2.3-5z" fill="#f26d6d"/><circle cx="9" cy="15.6" r="1.2" fill="#ffd0d0"/>`,
  shop: `<path d="M3 9l1.6-5h14.8L21 9z" fill="#f26d6d"/><path d="M3 9h18v1.5a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0z" fill="#ffd0d0"/><rect x="4.5" y="12" width="15" height="9" rx="1" fill="#b7c0d4"/><rect x="9.6" y="14.5" width="4.8" height="6.5" fill="#6b7590"/>`,
  chevU: icLine("M4.5 15l7.5-7.5 7.5 7.5", "currentColor", 2.8),
  chevD: icLine("M4.5 9l7.5 7.5L19.5 9", "currentColor", 2.8),
  plus: icLine("M12 5v14M5 12h14", "currentColor", 2.8),
  minus: icLine("M5 12h14", "currentColor", 2.8),
  qr: `<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3z" fill="none" stroke="#eef2f9" stroke-width="2"/><path d="M5.5 5.5h2v2h-2zM16.5 5.5h2v2h-2zM5.5 16.5h2v2h-2zM14 14h3v3h-3zM18 18h3v3h-3zM18 14h3v2h-3zM14 18h2v3h-2z" fill="#5ccfee"/>`,
  book: `<path d="M3 5c3-1.2 6-1.2 9 .6v15c-3-1.8-6-1.8-9-.6z" fill="#5ccfee"/><path d="M21 5c-3-1.2-6-1.2-9 .6v15c3-1.8 6-1.8 9-.6z" fill="#2f97ba"/>` + icLine("M5.5 9c1.6-.4 3-.3 4.5.3M5.5 12.5c1.6-.4 3-.3 4.5.3", "#e9f6ff", 1.2),
  hammer: `<rect x="10.8" y="9" width="2.4" height="12" rx="1" fill="#a87b48"/><polygon points="5,4 16,4 19,6.5 16,9 5,9" fill="#b7c0d4"/><polygon points="16,4 19,6.5 16,9" fill="#8e98b0"/>`,
  enchant: `<rect x="9.6" y="2.5" width="4.8" height="4" rx=".8" fill="#a87b48"/><path d="M10 6.5h4v3l5 9a2 2 0 0 1-1.8 3H6.8a2 2 0 0 1-1.8-3l5-9z" fill="#d9c7ff"/><path d="M7 15h10l2 3.5a2 2 0 0 1-1.8 3H6.8a2 2 0 0 1-1.8-3z" fill="#a65cff"/>`,
  paw: `<ellipse cx="12" cy="16" rx="5" ry="4.2" fill="#f6bd47"/><circle cx="6" cy="10.5" r="2.1" fill="#f6bd47"/><circle cx="9.6" cy="6.6" r="2.1" fill="#f6bd47"/><circle cx="14.4" cy="6.6" r="2.1" fill="#f6bd47"/><circle cx="18" cy="10.5" r="2.1" fill="#f6bd47"/>`,
  tree: `<rect x="10.8" y="14" width="2.4" height="7.5" fill="#a87b48"/><circle cx="12" cy="9" r="6.5" fill="#4fd88a"/><circle cx="8" cy="12" r="3.8" fill="#3fbf78"/><circle cx="16" cy="12" r="3.8" fill="#2f9e62"/>`,
  duel: `<polygon points="3,4 14,15 12.5,16.5 1.5,5.5" fill="#eef2f9"/><polygon points="21,4 10,15 11.5,16.5 22.5,5.5" fill="#aeb8cc"/>` + icLine("M8 18l3-3M16 18l-3-3", "#f6bd47", 2.4),
  // v3.0 Beta 1.3: kryształ (waluta za regularność), skrzynia, tryb developerski
  crystal: `<polygon points="12,2 19,8 12,22 5,8" fill="#5ccfee"/><polygon points="12,2 19,8 12,9.5" fill="#9be8ff"/><polygon points="12,2 5,8 12,9.5" fill="#c9f6ff"/>` +
    `<polygon points="5,8 12,9.5 12,22" fill="#2f97ba"/><polygon points="19,8 12,9.5 12,22" fill="#3fb6dc"/>`,
  chest: `<path d="M3 11h18v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 20z" fill="#8a5a32"/><path d="M3 11c0-4 2.5-6.5 9-6.5s9 2.5 9 6.5z" fill="#a8703e"/>` +
    `<rect x="3" y="10" width="18" height="2.4" fill="#f2c230"/><rect x="10" y="9.2" width="4" height="6" rx=".8" fill="#ffd056"/><rect x="11.4" y="11.6" width="1.2" height="2.2" fill="#3a2a14"/>`,
  dev: `<rect x="2" y="3.5" width="20" height="17" rx="2.5" fill="#1d2433" stroke="#4fd88a" stroke-width="1.4"/>` +
    icLine("M7 9l-2.5 3L7 15M17 9l2.5 3L17 15", "#4fd88a", 1.9) + icLine("M13.2 7.5l-2.4 9", "#f6bd47", 1.9),
};
/* v3.0 Beta: grafika low-poly z rdzenia (fitrpg_rpg_grafika.py) - lista [[x1, y1, x2, y2, ...], kolor] na SVG.
   Krawędź w kolorze trójkąta zakrywa szczeliny między sąsiednimi trójkątami (bez ciemnych linii). */
function lowPoly(polys) {
  let o = "";
  for (const [p, c] of polys) {
    let s = "";
    for (let i = 0; i < p.length; i += 2) s += (i ? " " : "") + p[i] + "," + p[i + 1];
    o += `<polygon points="${s}" fill="${c}" stroke="${c}" stroke-width=".4" stroke-linejoin="round"/>`;
  }
  return o;
}
function ic(name, size = 22, cls = "") {
  return `<svg class="ic${cls ? " " + cls : ""}" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICONS[name] || ""}</svg>`;
}

/* kolor zmęczenia (fatigue_color): niebieski -> fiolet -> czerwony */
function fatigueColor(frac, stops) {
  const f = Math.max(0, Math.min(1, frac));
  for (let i = 0; i < stops.length - 1; i++) {
    const [a, ca] = stops[i], [b, cb] = stops[i + 1];
    if (f <= b) { const u = (f - a) / (b - a); return "#" + ca.map((x, k) => Math.round(x + (cb[k] - x) * u).toString(16).padStart(2, "0")).join(""); }
  }
  return "#" + stops[stops.length - 1][1].map(x => x.toString(16).padStart(2, "0")).join("");
}
function mixColor(c1, c2, u) {
  const a = [1, 3, 5].map(i => parseInt(c1.slice(i, i + 2), 16)), b = [1, 3, 5].map(i => parseInt(c2.slice(i, i + 2), 16));
  return "#" + a.map((x, k) => Math.round(x + (b[k] - x) * u).toString(16).padStart(2, "0")).join("");
}

/* sylwetka przód / tył (v2.3.1: body_model z rdzenia - wersja męska albo żeńska, 30 mięśni):
   elementy [rodzaj, mięsień, punkty / owal, nazwa]; mięśnie mają data-m = numer w B.muscles */
function drawBody(B) {
  const mi = {}; B.muscles.forEach((m, i) => (mi[m[0]] = i));
  const cls = { base: "bbase", deco: "bdeco", hair: "bhair", top: "bhair" };
  let o = "";
  for (const [dx, title, side] of [[0, "PRZÓD", B.front], [240, "TYŁ", B.back]]) {
    o += `<text x="${100 + dx}" y="-16" text-anchor="middle" class="btitle">${title}</text>`;
    for (const [kind, ref, p] of side) {
      if (kind === "oval") { const [x1, y1, x2, y2] = p; o += `<ellipse cx="${R2((x1 + x2) / 2 + dx)}" cy="${R2((y1 + y2) / 2)}" rx="${R2((x2 - x1) / 2)}" ry="${R2((y2 - y1) / 2)}" class="bbase"/>`; continue; }
      const d = smoothClosed(p.map(([x, y]) => [x + dx, y]));
      o += kind === "mus" ? `<path d="${d}" class="mus" data-m="${mi[ref]}"/>` : `<path d="${d}" class="${cls[kind] || "bbase"}"/>`;
    }
  }
  return `<svg class="body${B.sex === "K" ? " fem" : ""}" viewBox="-6 -36 452 500" role="img" aria-label="Mapa zmęczenia mięśni - ${B.sex === "K" ? "sylwetka kobiety" : "sylwetka mężczyzny"}">${o}</svg>`;
}
