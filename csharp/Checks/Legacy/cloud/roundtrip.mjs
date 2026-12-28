import {test} from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {createHash, timingSafeEqual} from "node:crypto";
import worker from "./worker.mjs";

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
  const [token,payload] = JSON.parse(await new Response(process.stdin).text());
  const KEY_HASH = createHash("sha256").update(token).digest("hex");
  const send = (rev,key=token) => {
    const body = rev===undefined ? null : JSON.stringify({rev, payload});
    return worker.fetch(new Request("https://example.org/v1/notes", {method:body?"PUT":"GET",
      headers:{"Content-Length":String(body?.length || 0),Authorization:"Bearer "+key},body}),{KEY_HASH,DB});
  };
  assert.equal((await send(undefined,"d".repeat(64))).status,401);
  assert.deepEqual(await (await send()).json(), {rev:0,payload:null});

  assert.equal((await send(0)).status,200);
  assert.equal((await send(0)).status,409);
  const result=await (await send()).json();
  assert.equal(result.rev,1);
  assert.equal(result.payload,payload);
  process.stdout.write(JSON.stringify(result));
