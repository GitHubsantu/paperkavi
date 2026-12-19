import assert from "node:assert/strict";
import {randomBytes} from "node:crypto";
import test from "node:test";
import {Miniflare,convertV4MiniflareOptions} from "miniflare";
import {handle} from "./worker.mjs";

const site="https://print.example.com";
const settings={PUBLIC_HOST:"print.example.com", TUNNEL_HOST:"origin.example.com",
  CONTACT:"<b>counter</b>", HOURS:"10 to 5",ORIGIN_SECRET:randomBytes(32).toString("hex")};
const env={...settings,LIMITER:{limit:async()=>({success:true})}};
const get=path=>new Request(site+path,{headers:{accept:"text/html"}});
const post=(path,length="3")=>new Request(site+path,{method:"POST",body:"abc",
  headers:{"content-length":length,origin:site,"x-pk-origin":"spoof",cookie:"pk_owner=x; __Host-pk_guest=guest","authorization":"untrusted","x-forwarded-host":"localhost"}});

test("deny internal and ambiguous routes, host confusion and oversize requests",async()=>{
  let calls=0;
  const send=()=>{calls++;return new Response("unexpected")};
  for(const path of ["/admin","/login","/agent","/setup","/admin/printers","/a%64min","//evil","/static/../admin","/docs"])
    assert.equal((await handle(get(path),env,send)).status,404);
  assert.equal((await handle(get("/"),{...env,TUNNEL_HOST:env.PUBLIC_HOST},send)).status,403);
  assert.equal((await handle(new Request("http://print.example.com"),env,send)).status,403);
  assert.equal((await handle(post("/uploads","100000001"),env,send)).status,413);
  assert.equal((await handle(post("/api/v1/webhooks/payu","65537"),env,send)).status,413);
  const req=post("/orders");req.headers.delete("origin");
  assert.equal((await handle(req,env,send)).status,403);
  assert.equal((await handle(get("/"),{...env,LIMITER:{limit:()=>({success:false})}},send)).status,429);
  assert.equal(calls,0);
});

test("stream once, strip spoofing, preserve query and relative redirect",async()=>{
  let upstream;
  const response=await handle(post("/uploads?x=a%20b"),env,req=>{
    upstream=req;
    return new Response(null,{status:303,headers:{location:"/order","set-cookie":"__Host-pk_guest=guest; Secure"}});
  });
  assert.equal(response.status,303);
  assert.equal(upstream.url,"https://origin.example.com/uploads?x=a%20b");
  assert.equal(upstream.headers.get("x-pk-origin"),env.ORIGIN_SECRET);
  assert.equal(upstream.headers.get("cookie"),"__Host-pk_guest=guest");
  assert.equal(upstream.headers.get("authorization"),null);
  assert.equal(upstream.headers.get("x-forwarded-host"),null);
  assert.equal(upstream.redirect,"manual");
  assert.equal(await upstream.text(),"abc");
  assert.equal(response.headers.get("cache-control"),"no-store");
  assert.equal(response.headers.get("location"),"/order");
  assert.match(response.headers.get("set-cookie"),/Secure/);
});

test("tunnel and network failures, maintenance, recovery and application errors",async()=>{
  for(const send of [()=>{throw new Error()},()=>new Response("tunnel",{status:530}),()=>new Response(null,{status:502})]){
    const r=await handle(get("/track/token"),env,send);
    assert.equal(r.status,503);
    assert.equal(r.headers.get("retry-after"),"60");
    const content=await r.text();
    assert.match(content,/PaperKavi/);assert.match(content,/&lt;b&gt;/);assert.doesNotMatch(content,/token/);
    assert.deepEqual(await (await handle(get("/api/v1/shop"),env,send)).json(),{error:"shop_unreachable"});
  }
  assert.equal((await handle(get("/"),{...env,MAINTENANCE:"on"},()=>new Response())).status,503);
  for (const status of [200,404,409,500,503]){
    const r=await handle(get("/"),env,()=>new Response("counter",{status}));
    assert.equal(r.status,status);assert.equal(await r.text(),"counter");
  }
});

test("failed writes are never replayed",async()=>{
  let calls=0;
  for(const path of ["/uploads","/orders","/orders/id/payments","/api/v1/webhooks/razorpay"]){
    const result=await handle(post(path),env,()=>{calls++;throw new Error()});
    assert.equal(result.status,503);assert.equal((await result.json()).error,"shop_unreachable");
  }
  assert.equal(calls,4);
});

test("workerd streams a length-delimited upload through a simulated tunnel",async()=>{
  const mf=new Miniflare(convertV4MiniflareOptions({cf:false,modules:true,scriptPath:"edge/worker.mjs",compatibilityDate:"2026-06-01",
    bindings:settings,ratelimits:{LIMITER:{namespace_id:"1001",simple:{limit:120,period:60}}},
    outboundService:async req=>Response.json({length:req.headers.get("content-length"),size:(await req.arrayBuffer()).byteLength})}));
  try {
    const res=await mf.dispatchFetch(site+"/uploads",{method:"POST",headers:{origin:site},body:"a".repeat(131072)});
    assert.deepEqual(await res.json(),{length:"131072",size:131072});
    assert.equal((await mf.dispatchFetch(site+"/admin")).status,404);
  } finally {await mf.dispose()}
});
