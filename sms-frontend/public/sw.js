/* Schoolix: static assets only. Private HTML and API responses are never cached. */
const VERSION = "schoolix-static-" + (new URL(self.location.href).searchParams.get("v") || "v1");
const OFFLINE = "/offline.html";
const APP_STATIC = [OFFLINE, "/pwa/icon-192.png", "/pwa/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(APP_STATIC)));
  // A new worker waits until the user chooses Update App.
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith("schoolix-static-") && key !== VERSION).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(async () => (await caches.match(OFFLINE)) || Response.error()));
    return;
  }

  // Next.js fingerprints these build assets. Never cache arbitrary routes, images,
  // APIs, cookies, or other responses that could contain school information.
  if (!url.pathname.startsWith("/_next/static/") && !url.pathname.startsWith("/pwa/")) return;
  event.respondWith((async () => {
    const cache = await caches.open(VERSION);
    const cached = await cache.match(request);
    if (cached) return cached;
    const response = await fetch(request);
    if (response.ok && response.type === "basic") await cache.put(request, response.clone());
    return response;
  })());
});
