// The Breakdown service worker: works offline, and never keeps news longer than 48 hours.
const SHELL = 'bd-shell-v2', NEWS = 'bd-news';
const FILES = ['./', './index.html', './manifest.webmanifest', './icon.svg', './icon-192.png'];
const MAX_AGE = 48 * 3600 * 1000;

self.addEventListener('install', e => e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k !== SHELL && k !== NEWS).map(k => caches.delete(k))))
    .then(purgeOld).then(() => self.clients.claim())));

async function purgeOld() {
  const c = await caches.open(NEWS);
  for (const req of await c.keys()) {
    const r = await c.match(req);
    if (!r || Date.now() - Number(r.headers.get('x-saved-at') || 0) > MAX_AGE) await c.delete(req);
  }
}

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  // Audio is streamed and left to the browser's own short-lived cache, never kept by the app.
  if (url.pathname.includes('/audio/')) return;
  if (url.pathname.endsWith('/stories.json')) {
    e.respondWith((async () => {
      const c = await caches.open(NEWS);
      try {
        const r = await fetch(e.request, { cache: 'no-cache' });
        if (r.ok) {
          const h = new Headers(r.headers); h.set('x-saved-at', String(Date.now()));
          await c.put(e.request, new Response(await r.clone().blob(), { headers: h }));
        }
        return r;
      } catch (err) {
        await purgeOld();
        return (await c.match(e.request)) || new Response('{}', { status: 503, headers: { 'Content-Type': 'application/json' } });
      }
    })());
    return;
  }
  // App files: network first so updates show up, cached copy when offline.
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open(SHELL).then(c => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request).then(m => m || caches.match('./index.html'))));
});
