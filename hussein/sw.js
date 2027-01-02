// Isolated network-first SW for /hussein/ ONLY (never touches root /sw.js)
const CACHE = 'hd-studio-live';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.includes('/hussein/')) return;
  e.respondWith(
    fetch(e.request, { cache: 'no-store' })
      .then(res => { const c = res.clone(); caches.open(CACHE).then(ca => ca.put(e.request, c)); return res; })
      .catch(() => caches.match(e.request))
  );
});
