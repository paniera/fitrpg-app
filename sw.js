/* FitRPG MOBILE - service worker: działanie bez internetu i aktualizacje.
   Pliki aplikacji: pamięć podręczna wersji (VERSION podmieniane przez zbuduj_mobile.py - nowa wersja = nowa pamięć).
   Silnik Pyodide z CDN: osobna, trwała pamięć (pobierany raz). */
const VERSION = "fitrpg-mobile-a6f979db";
const PYODIDE_CACHE = "fitrpg-pyodide-0.26.4";
const SHELL = ["./", "index.html", "style.css", "efekty.js", "rysunki.js", "app.js", "fitrpg_core.py", "fitrpg_sync.py", "fitrpg_web.py",
               "fitrpg_qrkod.py", "fitrpg_przekaz.py", "jsqr.js", "jsqr_LICENSE.txt",
               "manifest.json", "icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-512.png"];

const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
const PYODIDE_CORE = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];

self.addEventListener("install", e => {
  e.waitUntil(Promise.all([
    caches.open(VERSION).then(c => c.addAll(SHELL.map(u => new Request(u, { cache: "reload" })))),
    // v2.1.1: silnik od razu do trwałej pamięci - drugie uruchomienie już niczego nie pobiera
    // (pierwsze otwarcie strony odbywa się jeszcze bez service workera, więc wcześniej silnik trafiał do pamięci dopiero za drugim razem)
    caches.open(PYODIDE_CACHE).then(async c => {
      for (const f of PYODIDE_CORE) {
        try { if (!(await c.match(PYODIDE_URL + f))) await c.add(PYODIDE_URL + f); } catch (err) { /* bez internetu: dociągnie się przy użyciu */ }
      }
    })]));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION && k !== PYODIDE_CACHE)
    .map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("message", e => { if (e.data === "skipWaiting") self.skipWaiting(); });

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.hostname === "cdn.jsdelivr.net" && url.pathname.startsWith("/pyodide/")) {
    e.respondWith(caches.open(PYODIDE_CACHE).then(async c => {
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) c.put(req, res.clone());
      return res;
    }));
    return;
  }
  if (url.origin !== self.location.origin) return;
  e.respondWith(caches.open(VERSION).then(async c => {
    const hit = await c.match(req, { ignoreSearch: true }) ||
      (req.mode === "navigate" ? await c.match("index.html") : null);
    if (hit) return hit;
    return fetch(req);
  }));
});
