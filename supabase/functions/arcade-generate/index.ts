import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { ...CORS, "Content-Type": "application/json; charset=utf-8" },
  });

function randSlug(len = 8): string {
  const chars = "abcdefghijkmnpqrstuvwxyz23456789";
  const arr = new Uint8Array(len);
  crypto.getRandomValues(arr);
  return Array.from(arr, (b) => chars[b % chars.length]).join("");
}

function extractHtml(raw: string): string {
  const m = raw.match(/```(?:html)?\s*([\s\S]*?)```/i);
  let code = (m ? m[1] : raw).trim();
  if (!code.toLowerCase().includes("<html")) {
    const idx = code.toLowerCase().indexOf("<!doctype");
    if (idx >= 0) code = code.slice(idx);
  }
  return code;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ ok: false, error: "Method not allowed" }, 405);

  try {
    const authHeader = req.headers.get("Authorization") || "";
    const supaUrl = Deno.env.get("SUPABASE_URL") || "";
    const anonKey = Deno.env.get("SUPABASE_ANON_KEY") || "";
    const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
    const groqKey = Deno.env.get("GROQ_API_KEY") || "";
    if (!supaUrl || !anonKey || !serviceKey || !groqKey) {
      return json({ ok: false, error: "Missing server configuration" }, 500);
    }

    // Verify signed-in user JWT
    const userClient = createClient(supaUrl, anonKey, {
      global: { headers: { Authorization: authHeader } },
    });
    const { data: userData, error: userErr } = await userClient.auth.getUser();
    if (userErr || !userData?.user) {
      return json({ ok: false, error: "Please sign in first." }, 401);
    }
    const user = userData.user;

    const body = await req.json().catch(() => ({}));
    const prompt = String(body.prompt || "").trim().slice(0, 600);
    const title = String(body.title || "Custom Arcade Game").trim().slice(0, 60) || "Custom Arcade Game";
    const manualHtml = String(body.html_code || "").trim();
    if (!prompt && !manualHtml) {
      return json({ ok: false, error: "Write a game idea or paste HTML code." }, 400);
    }

    const admin = createClient(supaUrl, serviceKey);

    // Enforce 3 free games / 24h per user (prevents bot/quota abuse)
    const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const { count } = await admin
      .from("arcade_games")
      .select("id", { count: "exact", head: true })
      .eq("owner_id", user.id)
      .gte("created_at", since);
    if ((count || 0) >= 3) {
      return json({ ok: false, error: "Daily limit reached (3 games / 24h). Come back tomorrow!" }, 429);
    }

    let htmlCode = manualHtml;
    if (!htmlCode) {
      const sys = [
        "You are an expert HTML5 mobile game developer.",
        "Return ONLY ONE complete self-contained HTML5 document (<!DOCTYPE html> ... </html>) with inline CSS and JS.",
        "Rules: dark neon aesthetic, full-viewport responsive canvas, mobile touch + keyboard controls, clear PLAY button, live score, Game Over + Retry button, zero external scripts/images/fonts, zero network calls, fun and immediately playable.",
      ].join(" ");
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${groqKey}`,
        },
        body: JSON.stringify({
          model: "llama-3.3-70b-versatile",
          temperature: 0.65,
          max_tokens: 4096,
          messages: [
            { role: "system", content: sys },
            { role: "user", content: `Create a playable game titled "${title}". Idea: ${prompt}` },
          ],
        }),
      });
      if (!r.ok) return json({ ok: false, error: `AI error HTTP ${r.status}` }, 502);
      const data = await r.json();
      htmlCode = extractHtml(data?.choices?.[0]?.message?.content || "");
    }

    if (!htmlCode || htmlCode.length < 150 || htmlCode.length > 180000) {
      return json({ ok: false, error: "Generated code was invalid or too large." }, 400);
    }

    const slug = randSlug(8);
    const { data: saved, error: insErr } = await admin
      .from("arcade_games")
      .insert({
        slug,
        owner_id: user.id,
        title,
        prompt: prompt || "Custom HTML upload",
        html_code: htmlCode,
        status: "unlisted",
      })
      .select("id, slug, title, status, plays, created_at")
      .single();

    if (insErr) return json({ ok: false, error: insErr.message }, 500);
    return json({
      ok: true,
      game: saved,
      html_code: htmlCode,
      share_url: `https://barmx.pages.dev/games/play/?slug=${saved.slug}`,
    });
  } catch (err) {
    return json({ ok: false, error: String(err) }, 500);
  }
});
