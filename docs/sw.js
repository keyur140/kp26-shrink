// KP26 Shrink OS service worker — offline shell. Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. AGPL-3.0-only.
const CACHE = "kp26-shrink-os-v1";
const SHELL = ["./", "index.html", "manifest.webmanifest", "icon.svg"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate", e => e.waitUntil(clients.claim()));
self.addEventListener("fetch", e => {
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request)));
});
