const ALLOWED_HOSTS = [
  "barmx.com",
  "www.barmx.com",
  "app.barmx.com",
  "tools.barmx.com",
  "barmx.pages.dev",
  "getly.store",
  "www.getly.store",
  "youtube.com",
  "www.youtube.com",
  "youtu.be",
  "github.com",
  "abdulrahmanalrefaiy.github.io",
  "instagram.com",
  "www.instagram.com",
  "tiktok.com",
  "www.tiktok.com",
  "t.me",
];

function isAllowedTarget(raw) {
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    const host = parsed.hostname.toLowerCase();
    const ok = ALLOWED_HOSTS.some((h) => host === h || host.endsWith("." + h));
    return ok ? parsed.toString() : null;
  } catch {
    return null;
  }
}

async function timedFetch(url, options, timeoutMs = 5000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    await res.body?.cancel();
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

async function logClick(env, safeUrl, ip, userAgent, clickedAt) {
  const tasks = [];

  if (env.SUPABASE_URL && env.SUPABASE_ANON_KEY) {
    tasks.push(
      timedFetch(
        `${String(env.SUPABASE_URL).replace(/\/+$/, "")}/rest/v1/link_clicks`,
        {
          method: "POST",
          headers: {
            apikey: env.SUPABASE_ANON_KEY,
            Authorization: `Bearer ${env.SUPABASE_ANON_KEY}`,
            "Content-Type": "application/json",
            Prefer: "return=minimal",
          },
          body: JSON.stringify({
            link_url: safeUrl,
            user_ip: ip,
            user_agent: userAgent,
            clicked_at: clickedAt,
          }),
        },
        5000
      )
    );
  }

  if (env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID) {
    const message = `🔔 نقرة جديدة!\n🔗 الرابط: ${safeUrl}\n🌍 IP: ${ip}`;
    tasks.push(
      timedFetch(
        `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            chat_id: env.TELEGRAM_CHAT_ID,
            text: message,
          }),
        },
        5000
      )
    );
  }

  if (tasks.length) {
    await Promise.allSettled(tasks);
  }
}

export async function onRequest(context) {
  const { request, env, waitUntil } = context;
  const reqUrl = new URL(request.url);
  const rawParam = reqUrl.searchParams.get("url");

  if (!rawParam) {
    return new Response(
      JSON.stringify({ ok: false, error: "missing_url", message: "Missing url parameter" }),
      { status: 400, headers: { "Content-Type": "application/json; charset=utf-8" } }
    );
  }

  const safeUrl = isAllowedTarget(rawParam);
  if (!safeUrl) {
    return new Response(
      JSON.stringify({ ok: false, error: "invalid_target", message: "Target domain not allowed" }),
      { status: 400, headers: { "Content-Type": "application/json; charset=utf-8" } }
    );
  }

  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const userAgent = request.headers.get("user-agent") || "unknown";
  const clickedAt = new Date().toISOString();

  // Redirect instantly while logging runs safely in background
  if (typeof waitUntil === "function") {
    waitUntil(logClick(env, safeUrl, ip, userAgent, clickedAt));
  }

  return Response.redirect(safeUrl, 302);
}
