// share.outman.cc — POST an HTML page, get a public link. Cloudflare Worker + KV.
// Hard retention: a page is deleted TTL_DAYS after creation, viewed or not (0 = keep forever). Ids are content hashes.
// Living pages: POST /share?slug=<name> stores the page under that name and overwrites it on every publish, so the
// link stays the same (TTL restarts at each publish). &keep=1 drops the TTL and tells the archive job to leave it;
// keep is sticky: a later publish without it stays kept (DELETE the page to end it).
const MAX = 4 << 20;

async function hashId(buf) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", buf));
  return [...h.slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
// A slug starts with a letter and can never look like a content hash (16 hex chars).
const SLUG = /^[a-z][a-z0-9-]{2,63}$/, HASH = /^[0-9a-f]{16}$/;
const ttlOpts = (env) => {
  const days = Number(env.TTL_DAYS ?? 90);
  return days > 0 ? { expirationTtl: days * 86400 } : {};
};
// Auth = GitHub identity: the bearer token must belong to SHARE_OWNER (a `gh auth token` or a PAT).
// No shared secret anywhere: the client uses its gh login, CI uses the owner's PAT.
const GH_TOKEN = /^(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})$/;
// Returns "" when the token belongs to SHARE_OWNER, else a short reason safe to show to the caller (never the token).
async function authFail(req, env) {
  const t = req.headers.get("authorization")?.replace(/^Bearer\s+/i, "") ?? "";
  if (!env.SHARE_OWNER) return "no SHARE_OWNER";
  if (!GH_TOKEN.test(t)) return "token format";
  const r = await fetch("https://api.github.com/user", {
    headers: { authorization: `Bearer ${t}`, "user-agent": "outman-share", accept: "application/vnd.github+json" },
  });
  if (!r.ok) return `github ${r.status}`;
  return (await r.json()).login === env.SHARE_OWNER ? "" : "not owner";
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const m = url.pathname.match(/^\/share(?:\/([0-9a-f]{16}|[a-z][a-z0-9-]{2,63}))?$/);
    if (!m) return env.ASSETS.fetch(req);

    if (req.method === "POST" && !m[1]) {
      const why = await authFail(req, env);
      if (why) return new Response(`unauthorized: ${why}`, { status: 401 });
      const body = await req.arrayBuffer();
      if (!body.byteLength || body.byteLength > MAX) return new Response("empty or >4MB", { status: 413 });
      const slug = url.searchParams.get("slug"), wantKeep = url.searchParams.get("keep") === "1";
      if (slug !== null && (!SLUG.test(slug) || HASH.test(slug))) return new Response("bad slug: a letter, then 2-63 of a-z 0-9 -", { status: 400 });
      if (wantKeep && slug === null) return new Response("keep needs a slug", { status: 400 });
      const id = slug ?? (await hashId(body));
      const prev = slug !== null ? await env.SHARES.getWithMetadata(id, "arrayBuffer") : null;
      const updated = !!prev?.value, keep = wantKeep || !!(updated && prev.metadata?.keep);
      const title = url.searchParams.get("title")
        || new TextDecoder().decode(body.slice(0, 4096)).match(/<title>([^<]*)</i)?.[1].trim()
        || "";
      const metadata = { title, at: new Date().toISOString(), bytes: body.byteLength, ...(slug !== null && { slug: true }), ...(keep && { keep: true }) };
      await env.SHARES.put(id, body, { ...(keep ? {} : ttlOpts(env)), metadata });
      return Response.json({ id, url: `${url.origin}/share/${id}`, ...(slug !== null && { updated, keep }) });
    }

    // Audit list: owner only. Newest first.
    if (req.method === "GET" && !m[1]) {
      if (await authFail(req, env)) return new Response("not found", { status: 404 });
      const { keys } = await env.SHARES.list({ limit: 1000 });
      const items = keys
        .map((k) => ({ id: k.name, url: `${url.origin}/share/${k.name}`, ...k.metadata }))
        .sort((a, b) => (b.at ?? "").localeCompare(a.at ?? ""));
      return Response.json({ count: items.length, items });
    }

    if (req.method === "GET" && m[1]) {
      const value = await env.SHARES.get(m[1], "arrayBuffer");
      if (!value) return new Response("expired", { status: 410 });
      return new Response(value, {
        headers: { "content-type": "text/html;charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" },
      });
    }

    if (req.method === "DELETE" && m[1]) {
      if (await authFail(req, env)) return new Response("not found", { status: 404 });
      await env.SHARES.delete(m[1]);
      return new Response(null, { status: 204 });
    }
    return new Response("method not allowed", { status: 405 });
  },
};
