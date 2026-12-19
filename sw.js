// Tjenestearbeider: gjør at TV-guiden kan installeres som app.
// Henter alltid nyeste versjon fra nettet, og bruker en lagret kopi hvis nettet mangler.
const LAGER = "tvguide-v1";
const FILER = ["./", "index.html", "manifest.json", "icon-192.png", "icon-512.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(LAGER).then(c => c.addAll(FILER)));
  self.skipWaiting();
});
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || !e.request.url.startsWith(self.location.origin)) return;
  e.respondWith(
    fetch(e.request)
      .then(svar => {
        const kopi = svar.clone();
        caches.open(LAGER).then(c => c.put(e.request, kopi));
        return svar;
      })
      .catch(() => caches.match(e.request))
  );
});
