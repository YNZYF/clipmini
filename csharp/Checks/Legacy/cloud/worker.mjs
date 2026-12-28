// Single-user service. Only a SHA-256 verifier belongs in the deployment.
const verifier = ""; // or set KEY_HASH on the Worker
const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
const reply = (status, data = {}) => Response.json(data, { status, headers });

async function authorized(request, expected) {
  const match = /^Bearer ([a-f0-9]{64})$/.exec(request.headers.get("Authorization") || "");
  if (!match || !/^[a-f0-9]{64}$/.test(expected)) return false;
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256",
    new TextEncoder().encode(match[1])));
  const hash = Uint8Array.from(expected.match(/../g), x => parseInt(x, 16));
  return crypto.subtle.timingSafeEqual(digest, hash);
}

const schema = "CREATE TABLE IF NOT EXISTS snapshots (rev INTEGER PRIMARY KEY, payload TEXT NOT NULL, saved TEXT DEFAULT CURRENT_TIMESTAMP)";
const latest = "SELECT coalesce(max(rev),0) FROM snapshots";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/v1/notes") return reply(404);
    if (!await authorized(request, env.KEY_HASH || verifier)) return reply(401);
    if (!env.DB) return reply(503);
    const db = env.DB;
    try {
      await db.prepare(schema).run();
      if (request.method === "GET") {
        const row = await db.prepare("SELECT rev,payload FROM snapshots ORDER BY rev DESC LIMIT 1").first();
        return reply(200, row || { rev: 0, payload: null });
      }
      if (request.method !== "PUT") return reply(405);
      const length = Number(request.headers.get("Content-Length"));
      if (!length || length > 1900000) return reply(413);
      const { rev, payload } = await request.json().catch(() => ({}));
      if (!Number.isSafeInteger(rev) || rev < 0 || typeof payload !== "string" ||
          !/^[A-Za-z0-9+/]+={0,2}$/.test(payload) || payload.length > 1800000) return reply(400);
      // Only one writer can advance a revision. Keep the previous 19 for recovery.
      const [write] = await db.batch([
        db.prepare("INSERT INTO snapshots(rev,payload) SELECT ?1+1,?2 WHERE ("+latest+")=?1").bind(rev, payload),
        db.prepare("DELETE FROM snapshots WHERE rev <= ("+latest+")-20")
      ]);
      return write.meta.changes === 1 ? reply(200, { rev: rev + 1 }) : reply(409);
    } catch {
      return reply(503);
    }
  }
};
