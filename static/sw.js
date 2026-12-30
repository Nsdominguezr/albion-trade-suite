const SHELL_CACHE = "albion-suite-shell-v11";
const ICON_CACHE = "albion-icons-v1";
const SHELL_ASSETS = ["/", "/static/index.html", "/static/app.js", "/static/manifest.json", "/static/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== SHELL_CACHE && k !== ICON_CACHE)
          .map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/")) {
    return;
  }

  // Cache-first para sprites inmutables de render.albiononline.com
  if (url.hostname === "render.albiononline.com") {
    event.respondWith(
      caches.open(ICON_CACHE).then(async (cache) => {
        const hit = await cache.match(event.request);
        if (hit) return hit;
        const resp = await fetch(event.request);
        if (resp.ok) cache.put(event.request, resp.clone()).catch(() => {});
        return resp;
      })
    );
    return;
  }

  // Network-first para el shell local (evita servir versiones viejas tras actualizar la app)
  if (url.origin === self.location.origin) {
    event.respondWith(
      fetch(event.request)
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(SHELL_CACHE).then((cache) => cache.put(event.request, copy)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.open(SHELL_CACHE).then((cache) => cache.match(event.request)))
    );
    return;
  }

  // Stale-while-revalidate solo para Tailwind CDN externo
  if (url.hostname === "cdn.tailwindcss.com") {
    event.respondWith(
      caches.open(SHELL_CACHE).then(async (cache) => {
        const cached = await cache.match(event.request);
        const networkPromise = fetch(event.request)
          .then((resp) => {
            if (resp.ok) cache.put(event.request, resp.clone()).catch(() => {});
            return resp;
          })
          .catch(() => cached);
        return cached || networkPromise;
      })
    );
  }
});
