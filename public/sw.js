const CACHE_NAME = 'chess-trainer-dojo-v3';
const DATA_CACHE_KEY = './data.json';
const SHELL_ASSETS = [
  './',
  './index.html',
  './style.css',
  './chess_rules.js',
  './board.js',
  './app.js',
  './icon.svg',
  './manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  // Network-first for data.json normalized to a single canonical cache key
  if (url.pathname.endsWith('/data.json') || url.pathname.endsWith('data.json')) {
    event.respondWith(
      fetch(event.request)
        .then((resp) => {
          if (!resp.ok) {
            throw new Error(`Bad status ${resp.status}`);
          }
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((c) => c.put(DATA_CACHE_KEY, clone));
          return resp;
        })
        .catch(() =>
          caches.open(CACHE_NAME).then((c) => c.match(DATA_CACHE_KEY)).then((cached) => {
            if (cached) return cached;
            return new Response(JSON.stringify({ error: 'offline' }), {
              status: 503,
              headers: { 'Content-Type': 'application/json' },
            });
          })
        )
    );
    return;
  }
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((cached) => cached || fetch(event.request))
  );
});
