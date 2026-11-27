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

/* ikona odznaki (draw_icon) */
function drawIcon(name, x, y, s, c) {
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

/* medal (draw_medal): brąz, srebro, złoto, diament (ośmiokąt), platyna (opalizujące pasy), elita (czerwono-czarna) */
function drawMedal(T, tier, icon, earned, r) {
  let [, main, edge, light] = T[tier];
  if (!earned) [main, edge, light] = ["#2b3040", "#1b1f2b", "#3a4054"];
  let disc = light, ic = edge;
  const elite = tier === 5 && earned;
  if (elite) [disc, ic] = ["#150507", "#ff4d55"];
  const w = Math.max(1, Math.floor(r / 9)), cx = r + 3, cy = r + 3;
  const circ = (rr, fill, stroke, sw) => `<circle cx="${cx}" cy="${cy}" r="${R2(rr)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
  const at = (a, rr) => [cx + rr * Math.cos(a), cy + rr * Math.sin(a)];
  let o = "";
  if (r >= 14) {                                                       // wstążki
    const rb = elite ? "#6f0a10" : edge;
    for (const sg of [-1, 1]) o += `<polygon points="${xy([cx + sg * r * .6, cy + r * .55, cx + sg * r * .1, cy + r * .85, cx + sg * r * .35, cy + r * 1.55, cx + sg * r * .7, cy + r * 1.2])}" fill="${rb}"/>`;
  }
  if (elite) {
    const p = [];
    for (let i = 0; i < 24; i++) p.push(...at(Math.PI * 2 * i / 24, r * (i % 2 === 0 ? 1 : .86)));
    o += `<polygon points="${xy(p)}" fill="${main}" stroke="#ff6a70" stroke-width="1"/>` + circ(r * .8, "#0b0203", "#e0222b", w);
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
  if (!elite) o += circ(r * .72, disc, edge, Math.max(1, w - 1));
  o += drawIcon(icon, cx, cy, r * .4, ic);
  const W = 2 * r + 6, H = r >= 14 ? Math.ceil(cy + r * 1.6) : W;
  return `<svg class="medal" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${o}</svg>`;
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

/* sylwetka przód / tył (draw_body): mięśnie mają data-g = numer partii (BODY_GROUPS) */
function drawBody(B) {
  const mir = pts => pts.map(([x, y]) => [200 - x, y]);
  const sh = (pts, dx) => pts.map(([x, y]) => [x + dx, y]);
  let o = "";
  for (const [dx, title, side] of [[0, "PRZÓD", B.front], [270, "TYŁ", B.back]]) {
    o += `<text x="${100 + dx}" y="-12" text-anchor="middle" class="btitle">${title}</text>`;
    for (const [kind, p] of B.base) {
      if (kind === "oval") { const [x1, y1, x2, y2] = p; o += `<ellipse cx="${(x1 + x2) / 2 + dx}" cy="${(y1 + y2) / 2}" rx="${(x2 - x1) / 2}" ry="${(y2 - y1) / 2}" class="bbase"/>`; }
      else o += `<path d="${smoothClosed(sh(p, dx))}" class="bbase"/>`;
    }
    for (const [g, pts, m] of side) {
      const gi = B.groups.indexOf(g);
      for (const shape of (m ? [pts, mir(pts)] : [pts])) o += `<path d="${smoothClosed(sh(shape, dx))}" class="mus" data-g="${gi}"/>`;
    }
  }
  return `<svg class="body" viewBox="0 -30 470 494" role="img" aria-label="Mapa zmęczenia mięśni">${o}</svg>`;
}
