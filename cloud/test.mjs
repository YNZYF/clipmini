import {test} from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {createHash, timingSafeEqual} from "node:crypto";
import worker from "./worker.mjs";

test("auth, stale writer and retention using real SQLite", async () => {
  crypto.subtle.timingSafeEqual ??= timingSafeEqual;
  const sqlite = new DatabaseSync(":memory:");
  const DB = {
    prepare(sql) {
      const stmt = sqlite.prepare(sql);
      return {
        bind(rev,payload) { this.params = {"?1":rev, "?2":payload}; return this; },
        run() { return {meta: stmt.run(this.params || {})}; },
        first() { return stmt.get(); }
      };
    },
    batch(statements) { return statements.map(s=>s.run()); }
  };
  const token = "c".repeat(64);
  const KEY_HASH = createHash("sha256").update(token).digest("hex");
  const send = (rev,key=token) => {
    const body = rev===undefined ? null : JSON.stringify({rev, payload:"ZGF0YQ=="});
    return worker.fetch(new Request("https://example.org/v1/notes", {method:body?"PUT":"GET",
      headers:{"Content-Length":String(body?.length || 0),Authorization:"Bearer "+key},body}),{KEY_HASH,DB});
  };
  assert.equal((await send(undefined,"d".repeat(64))).status,401);
  assert.deepEqual(await (await send()).json(), {rev:0,payload:null});
  for (let i=0;i<24;i++) assert.equal((await send(i)).status,200);
  assert.equal((await send(2)).status,409);
  assert.equal(sqlite.prepare("SELECT count(*) AS n FROM snapshots").get().n,20);
  assert.equal((await (await send()).json()).rev,24);
});
