import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "node:test";
import vm from "node:vm";

const root = resolve(import.meta.dirname, "..");

function worker(fetchImpl = async () => ({ ok: true, type: "basic", clone() { return this; } })) {
  const listeners = new Map();
  const entries = new Map();
  const deleted = [];
  const cache = {
    addAll: async (paths) => { for (const path of paths) entries.set(path, { offline: true }); },
    match: async (request) => entries.get(typeof request === "string" ? request : request.url),
    put: async (request, response) => { entries.set(request.url, response); },
  };
  const context = {
    self: {
      location: { origin: "https://schoolix.test", href: "https://schoolix.test/sw.js?v=release-2" },
      addEventListener: (name, callback) => listeners.set(name, callback),
      clients: { claim: async () => {} },
      skipWaiting: () => { context.skipped = true; },
    },
    caches: {
      open: async () => cache,
      match: cache.match,
      keys: async () => ["schoolix-static-old", "schoolix-static-release-2", "another-app"],
      delete: async (key) => { deleted.push(key); },
    },
    fetch: fetchImpl,
    URL,
    Response: { error: () => ({ error: true }) },
  };
  vm.runInNewContext(readFileSync(resolve(root, "public/sw.js"), "utf8"), context);
  return { listeners, entries, deleted, context };
}

function dispatchFetch(listeners, url, mode = "cors") {
  let response;
  listeners.get("fetch")({ request: { method: "GET", mode, url }, respondWith: (promise) => { response = promise; } });
  return response;
}

test("built manifest has install metadata and local icons", () => {
  const path = resolve(root, ".next/server/app/manifest.webmanifest.body");
  assert.ok(existsSync(path), "run npm run build before this test");
  const manifest = JSON.parse(readFileSync(path, "utf8"));
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.scope, "/");
  assert.equal(manifest.theme_color, "#6d4bd1");
  for (const icon of manifest.icons) assert.ok(existsSync(resolve(root, "public", icon.src.slice(1))));
  assert.ok(manifest.icons.some((icon) => icon.purpose === "maskable"));
});

test("worker precaches only offline resources and removes its old cache", async () => {
  const { listeners, entries, deleted, context } = worker();
  let installed;
  listeners.get("install")({ waitUntil: (promise) => { installed = promise; } });
  await installed;
  assert.deepEqual([...entries.keys()].sort(), ["/offline.html", "/pwa/icon-192.png", "/pwa/icon-512.png"]);
  let activated;
  listeners.get("activate")({ waitUntil: (promise) => { activated = promise; } });
  await activated;
  assert.deepEqual(deleted, ["schoolix-static-old"]);
  listeners.get("message")({ data: { type: "SKIP_WAITING" } });
  assert.equal(context.skipped, true);
});

test("private APIs and cross-origin requests bypass worker; offline navigation gets fallback", async () => {
  const { listeners, entries } = worker(async () => { throw new Error("offline"); });
  entries.set("/offline.html", { offline: true });
  assert.equal(dispatchFetch(listeners, "https://schoolix.test/auth/me"), undefined);
  assert.equal(dispatchFetch(listeners, "https://schoolix.test/api/employee-session"), undefined);
  assert.equal(dispatchFetch(listeners, "https://api.schoolix.test/students"), undefined);
  const fallback = await dispatchFetch(listeners, "https://schoolix.test/dashboard", "navigate");
  assert.equal(fallback.offline, true);
  assert.equal(entries.has("https://schoolix.test/dashboard"), false);
});

test("only fingerprinted build assets enter the runtime cache", async () => {
  const { listeners, entries } = worker();
  assert.equal(dispatchFetch(listeners, "https://schoolix.test/students/photo.png"), undefined);
  assert.equal(dispatchFetch(listeners, "https://schoolix.test/landing/dashboard.webp"), undefined);
  const asset = "https://schoolix.test/_next/static/chunks/abc.js";
  await dispatchFetch(listeners, asset);
  assert.equal(entries.has(asset), true);
});
