/* KP26 Shrink OS: service worker (offline copy; the person decides when to update)
   Author: KEYUR SHAILESHKUMAR PATEL, KP26 Research Lab. ORCID https://orcid.org/0009-0008-5261-043X
   Conducted independently; not an official Brunel University London project.
   SPDX-License-Identifier: AGPL-3.0-only

   This file does not change from version to version. Which version of the app
   is shown is decided by a small note ("current") kept on the device, and that
   note changes only when the person presses Update in the app. The files of a
   version are listed in version.json with their SHA-256; a file is saved only
   if it matches. */
const META = "kp26-shrink-meta", PREFIX = "kp26-shrink-v-", LEGACY = "kp26-shrink-os-v1";
const FILE_RULE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/, SHA_RULE = /^[0-9a-f]{64}$/, VERSION_RULE = /^[0-9A-Za-z.+-]{1,64}$/;
const current = async () => { const r = await (await caches.open(META)).match("current"); return r ? r.text() : null; };
const sha256 = async (buf) => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", buf)), (b) => b.toString(16).padStart(2, "0")).join("");

self.addEventListener("install", (e) => e.waitUntil((async () => {
  if (!(await current())) {
    // First visit, or first visit since the old worker: save this version, file by file, each checked.
    // The "fresh" in each address makes sure no cache on the way hands back an older copy.
    const resp = await fetch("version.json?fresh=" + Date.now(), { cache: "no-store" });
    if (!resp.ok) throw new Error("version.json: " + resp.status);
    const text = await resp.text(), m = JSON.parse(text);
    if (m === null || typeof m !== "object" || typeof m.version !== "string" || !VERSION_RULE.test(m.version) ||
        m.files === null || typeof m.files !== "object" || Array.isArray(m.files)) throw new Error("version.json is damaged");
    const names = Object.keys(m.files);
    if (!names.includes("index.html") || names.length > 64) throw new Error("version.json is damaged");
    for (const name of names) if (!FILE_RULE.test(name) || typeof m.files[name] !== "string" || !SHA_RULE.test(m.files[name])) throw new Error("version.json is damaged");
    // The list carries a fingerprint of itself: every file name with its SHA-256, in order.
    const listText = names.slice().sort().map((k) => k + " " + m.files[k] + "\n").join("");
    if ((await sha256(new TextEncoder().encode(listText))) !== m.digest) throw new Error("version.json is damaged");
    const c = await caches.open(PREFIX + m.version);
    for (const name of names) {
      const r = await fetch(name + "?fresh=" + encodeURIComponent(m.version), { cache: "no-store" });
      if (!r.ok) throw new Error(name + ": " + r.status);
      const buf = await r.arrayBuffer();
      if ((await sha256(buf)) !== m.files[name]) throw new Error("SHA-256 mismatch: " + name);
      const headers = { "Content-Type": r.headers.get("Content-Type") || "application/octet-stream" };
      await c.put(name, new Response(buf, { headers }));
      if (name === "index.html") await c.put("./", new Response(buf, { headers }));
    }
    await c.put("version.json", new Response(text, { headers: { "Content-Type": "application/json" } }));
    await (await caches.open(META)).put("current", new Response(m.version));
  }
  await self.skipWaiting();
})()));

self.addEventListener("activate", (e) => {
  const tidy = (async () => {
    const cur = await current(), keys = await caches.keys(), hadLegacy = keys.includes(LEGACY);
    for (const k of keys) if (k.startsWith("kp26-shrink-") && k !== META && k !== PREFIX + cur && !k.startsWith(PREFIX + "next-")) await caches.delete(k);
    await self.clients.claim();
    return hadLegacy;
  })();
  e.waitUntil(tidy);
  // One time only. The page saved by the old worker (v1.1.0) has no Update button and never looked for a
  // newer version, so a page still open under it is reloaded once into this version. After that, nothing
  // changes on the device until the person presses Update.
  // This is started after the tidying and is not waited for: the reload asks this worker for the page, and
  // the worker answers only once it has finished starting, so waiting here would make each wait for the other.
  tidy.then(async (hadLegacy) => {
    if (!hadLegacy) return;
    for (const client of await self.clients.matchAll({ type: "window" })) client.navigate(client.url).catch(() => { /* it moves on its next visit */ });
  }).catch(() => {});
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (url.searchParams.has("fresh")) { e.respondWith(fetch(e.request, { cache: "no-store" })); return; }   // update check and update download
  e.respondWith((async () => {
    const cur = await current(), c = cur ? await caches.open(PREFIX + cur) : null;
    const hit = c && (await c.match(e.request, { ignoreSearch: true }));
    return hit || fetch(e.request);
  })());
});
