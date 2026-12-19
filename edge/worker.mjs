const read = /^\/(?:|order|api\/v1\/shop|health\/(?:live|ready)|static\/(?:css|js(?:\/vendor)?|brand)\/[\w.-]+\.(?:js|css|svg|png|ico)|track\/[\w-]+(?:\/qr)?|(?:preview|edit|export|studio)\/[\w-]+|previous\/[\w-]+\/[\w-]+|pages\/[\w-]+\/\d+)$/;
const write = /^\/(?:uploads|remove|orders|quote|(?:edit|studio|ocr|undo)\/[\w-]+|orders\/[\w-]+\/payments|api\/v1\/webhooks\/(?:payu|razorpay))$/;
const base = {"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff", "Referrer-Policy":"no-referrer"};
const retry = {...base, "Retry-After":"60"};
const escape = value => String(value || "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
function error(code, status) {
  return Response.json({error:code}, {status,headers:status===503 || status===429 ? retry : base});
}

function unavailable(request, env, url) {
  if (request.method !== "GET" || /^\/(api|health|static|preview|export|pages|previous)\//.test(url.pathname)
      || url.pathname.endsWith("/qr") || !request.headers.get("accept")?.includes("text/html"))
    return error("shop_unreachable",503);
  const html = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Shop unavailable · PaperKavi</title>
  <style>*{box-sizing:border-box}body{background:#f1f5fb;color:#132743;margin:0;font:1rem/1.55 system-ui;display:grid;place-items:center;min-height:100dvh;padding:20px}
  main{width:min(100%,30rem);padding:clamp(22px,6vw,44px);border-radius:26px;background:white;box-shadow:0 12px 50px #1327430e}
  header{display:flex;align-items:center;gap:10px;font-size:1.25rem;font-weight:750}
  h1{line-height:1.14;letter-spacing:-.035em;margin-top:34px}p{color:#435574;overflow-wrap:anywhere}
  aside{border-top:1px solid #e1e7f0;padding:16px 0}a{display:block;padding:13px;color:white;background:#2457e6;border-radius:12px;text-decoration:none;text-align:center;font-weight:650}</style>
  <main><header><svg width="32" height="32" viewBox="0 0 64 64" aria-hidden="true"><path fill="#2457e6" d="M9 10a7 7 0 0 1 7-7h22l17 17v34a7 7 0 0 1-7 7H16a7 7 0 0 1-7-7Z"/><path fill="#a6caff" d="M38 3v11a6 6 0 0 0 6 6h11Z"/><path fill="none" stroke="white" stroke-linecap="round" stroke-linejoin="round" stroke-width="6" d="M20 35l8 8 16-16"/></svg>PaperKavi</header>
  <h1>The shop is temporarily offline</h1><p>Online orders are paused. If you just submitted an order or payment, check with the shop before trying again.</p>
  <aside><strong>Usual hours</strong><br>${escape(env.HOURS)}<p>${escape(env.CONTACT)}</p></aside><a href="">Try again</a></main></html>`;
  return new Response(html,{status:503,headers:{...retry,"Content-Type":"text/html; charset=utf-8",
    "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}});
}

export async function handle(request,env,send=fetch) {
  const url = new URL(request.url), path = url.pathname;
  if (url.origin !== "https://"+env.PUBLIC_HOST || env.PUBLIC_HOST===env.TUNNEL_HOST ||
      !/^[a-z0-9.-]+\.[a-z]+$/.test(env.TUNNEL_HOST) || !/^[a-f0-9]{64}$/.test(env.ORIGIN_SECRET))
    return error("disabled",403);
  const post = request.method==="POST";
  const head = request.method==="HEAD";
  if (!(post ? write.test(path) : (head || request.method==="GET") && read.test(path)))
    return error("missing",404);
  try {
    const {success} = await env.LIMITER.limit({key:request.headers.get("cf-connecting-ip") || "unknown"});
    if (!success) return error("slow_down",429);
    if (env.MAINTENANCE==="on") return unavailable(request,env,url);
    if (post) {
      const size = request.headers.get("content-length");
      if (!/^\d{1,10}$/.test(size)) return error("length_required",411);
      if (Number(size) > (path==="/uploads"?100000000:path.startsWith("/api/")?65536:16384))
        return error("too_large",413);
      if (!path.startsWith("/api/") && request.headers.get("origin") !== url.origin)
        return error("origin",403);
    }
    url.host = env.TUNNEL_HOST;
    const headers = new Headers();
    for (const name of ["accept","accept-language","content-type","origin","range","x-razorpay-signature","x-razorpay-event-id"]) {
      const value = request.headers.get(name);
      if(value) headers.set(name,value);
    }
    const cookie = request.headers.get("cookie")?.split(";").map(c=>c.trim()).find(c=>/^__Host-pk_guest=[\w-]+$/.test(c));
    if (cookie) headers.set("cookie",cookie);
    const language=request.headers.get("cookie")?.split(";").map(c=>c.trim()).find(c=>/^pk_language=(en|hi|bn)$/.test(c));
    if(language) headers.set("cookie",[cookie,language].filter(Boolean).join("; "));
    headers.set("x-pk-origin",env.ORIGIN_SECRET);
    // A fetch Request keeps its incoming body stream and known length.
    const upstream = new Request(new Request(url,request),{
      method:head?"GET":request.method,headers,redirect:"manual",
      signal:AbortSignal.timeout(post ? 180000 : 30000)
    });
    const result = await send(upstream,{cache:"no-store"});
    const location = result.headers.get("location");
    if ([502,504,520,521,522,523,524,525,526,530].includes(result.status) ||
        (location && !/^\/(?!\/)[^\\]*$/.test(location))) {
      await result.body?.cancel();
      return unavailable(request,env,url);
    }
    const out = new Headers(result.headers);
    out.set("cache-control","no-store");
    out.delete("x-pk-origin");
    if(head) await result.body?.cancel();
    return new Response(head?null:result.body,{status:result.status,headers:out});
  } catch {
    return unavailable(request,env,url);
  }
}
export default {fetch(request,env){return handle(request,env);}};
