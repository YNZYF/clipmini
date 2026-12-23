// Public releases only. No secrets, database bindings or caller headers.
const repo = "YNZYF/clipmini";
const root = "https://github.com/" + repo + "/releases/";
const headers = {"User-Agent":"clipmini-updates", "Accept-Encoding":"identity"};
async function github(url,range) {
  for (let n=0;n<4;n++) {
    const r=await fetch(url,{headers:range?{...headers,Range:range}:headers, redirect:"manual"});
    if (r.status===200 || (range && r.status===206)) return r;
    if (r.body) await r.body.cancel();
    const next=r.headers.get("Location");
    if (!next || ![301,302,303,307,308].includes(r.status)) throw Error("HTTP "+r.status);
    const dest=new URL(next,url);
    if (dest.protocol!=="https:" || dest.username || dest.password ||
        !["github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"].includes(dest.host)) break;
    url=dest.href;
  }
  throw Error("upstream");
}
async function latest() {
  let data;
  try {
    data=await (await github(root+"latest/download/update.json")).json();
  } catch {
    try {
      data=await (await github("https://raw.githubusercontent.com/"+repo+"/v3-qml/cloud/current.json")).json();
    } catch {
      data=await (await github("https://api.github.com/repos/"+repo+"/releases/latest")).json();
    }
  }
  const tag=data.tag_name;
  const asset=data.assets?.find(a=>a.name==="clipmini.exe" && a.state==="uploaded");
  if (data.draft || data.prerelease || !/^v\d{1,6}\.\d{1,6}\.\d{1,6}$/.test(tag) ||
      !asset || !Number.isSafeInteger(asset.size) || asset.size<=0 || asset.size>134217728 ||
      !/^sha256:[0-9a-f]{64}$/.test(asset.digest) ||
      asset.browser_download_url!==root+"download/"+tag+"/clipmini.exe") throw Error("invalid");
  return {tag_name:tag,assets:[{name:"clipmini.exe",state:"uploaded",size:asset.size,
    digest:asset.digest,chunks:asset.chunks,browser_download_url:asset.browser_download_url}]};
}
// Stream only named public Windows installers, never substitute the update executable.
async function installer(tag,method) {
  const name="Qingyan-"+tag+"-Setup.exe";
  const file=await github(root+"download/"+tag+"/"+name);
  const size=file.headers.get("Content-Length");
  if (!size || !Number.isSafeInteger(Number(size)) || Number(size)<1024 ||
      Number(size)>134217728 || file.headers.get("Content-Type")?.includes("text/")) {
    await file.body.cancel();
    throw Error("size");
  }
  if (method==="HEAD") await file.body.cancel();
  return new Response(method==="HEAD" ? null : file.body,{headers:{
    "Content-Type":"application/octet-stream",
    "Content-Length":size,
    "Content-Disposition":`attachment; filename="${name}"; filename*=UTF-8''${encodeURIComponent("轻延")}-${tag}-Setup.exe`,
    "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"
  }});
}
export default {
  async fetch(req,env,ctx) {
    const u=new URL(req.url);
    const info=u.pathname==="/latest";
    const pinned=/^\/(v\d{1,6}\.\d{1,6}\.\d{1,6})\/setup\.exe$/.exec(u.pathname);
    const setup=u.pathname==="/download" || u.pathname==="/" || !!pinned;
    if ((req.method!=="GET" && !(setup && req.method==="HEAD")) || u.search || (!setup && !info && !/^\/v\d{1,6}\.\d{1,6}\.\d{1,6}\/clipmini\.exe$/.test(u.pathname)))
      return new Response("Not found",{status:404});
    try {
      if (pinned) return await installer(pinned[1],req.method);
      const cache=caches.default;
      const key=u.origin+"/latest";
      const hit=await cache.match(key);
      const meta=hit ? await hit.json() : await latest();
      if (!hit) ctx.waitUntil(cache.put(key,Response.json(meta,{headers:{"Cache-Control":"public,max-age=60"}})).catch(()=>{}));
      if (setup) return await installer(meta.tag_name,req.method);
      if (info) return Response.json(meta,{headers:{"Cache-Control":"no-store"}});
      if (u.pathname!=="/"+meta.tag_name+"/clipmini.exe") return new Response(null,{status:404});
      const asset=meta.assets[0];
      const range=req.headers.get("Range");
      const span=range && /^bytes=(\d{1,9})-(\d{1,9})$/.exec(range);
      const start=span && Number(span[1]), end=span && Number(span[2]);
      if (range && (!span || end<start || end>=asset.size || end-start>=4194304))
        return new Response(null,{status:416,headers:{"Content-Range":"bytes */"+asset.size}});
      const file=await github(asset.browser_download_url,range);
      const partial=file.status===206;
      const cr="bytes "+start+"-"+end+"/"+asset.size;
      if (partial && file.headers.get("Content-Range")!==cr) throw Error("size");
      const size=file.headers.get("Content-Length");
      if (size && Number(size)!==(partial?end-start+1:asset.size)) throw Error("size");
      return new Response(file.body,{status:file.status,headers:{"Accept-Ranges":"bytes",
        ...(partial?{"Content-Range":cr}:{}),"Content-Type":"application/octet-stream",
        "Content-Disposition":`attachment; filename="Qingyan-${meta.tag_name}-Windows-x64.exe"; filename*=UTF-8''${encodeURIComponent("轻延")}-${meta.tag_name}-Windows-x64.exe`, "X-Content-Type-Options":"nosniff",
        "Cache-Control":"no-store"}});
    } catch (e) {
      return new Response("Update temporarily unavailable: "+(/^(HTTP \d{3}|invalid|size|upstream)$/.test(e.message)?e.message:e.name),{status:502});
    }
  }
};

