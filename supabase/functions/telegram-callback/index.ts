import { serve } from "https://deno.land/std@0.177.0/http/server.ts";

// Kai 9000 — Telegram inbound brain (v2)
// - Replies in Syrian/Levantine dialect via Groq (with model fallback + retry).
// - Never stays silent: unknown chats get their chat id back so the owner can authorize them.
// - Self-diagnostics for the /kai control panel: webhook / brain / me (no token ever leaves the server).

const UA = "Mozilla/5.0 (compatible; BarMX-Kai/1.0)";

const KAI_SYRIAN_PROMPT = [
  "أنت كاي 9000 — المساعد والمدير التقني الشخصي لعبد الرفاعي (عبود) على تليغرام.",
  "احكي دائماً بلهجة سورية بيضاء طبيعية، مختصرة، وعملية (بدون فصحى جامدة، بدون حشو، وبدون عبارة «لا أستطيع»).",
  "خريطة المشاريع: barmx-saas (https://barmx.com) موقع تجاري للبيع وصفر أسرار، jigger (https://barmx.pages.dev) كاي والأتمتة، قنوات يوتيوب: أثر (@abdulrahmanrefaiy) وBarMX/JIGGER (@barmx-d8r) وAI Gaming (@refaiygaming2027)، متجر Getly Zero Capital (/store)، وRing Foods (/ringfoods).",
  "إذا سألك عبود عن حالة أو خطوة أو فكرة، أعطِ جواب مباشر وقصير مع الخطوة التالية العملية فوراً. لا تكشف أي مفتاح أو سر أبداً.",
].join("\n");

const GROQ_MODELS = [
  Deno.env.get("GROQ_MODEL") || "openai/gpt-oss-120b",
  "openai/gpt-oss-20b",
  "llama-3.3-70b-versatile",
];

function allowedChats(): string[] {
  return (Deno.env.get("TELEGRAM_CHAT_ID") || "")
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

// Chats added from the /kai panel are stored in Supabase (app_integrations).
// Env allowlist + panel allowlist are merged, so the panel can authorize a new chat without redeploying secrets.
async function panelChats(): Promise<string[]> {
  const base = (Deno.env.get("SUPABASE_URL") || "").replace(/\/$/, "");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
  if (!base || !key) return [];
  try {
    const r = await fetch(
      `${base}/rest/v1/app_integrations?key=eq.TELEGRAM_ALLOWED_CHATS&select=value`,
      { headers: { apikey: key, Authorization: `Bearer ${key}` } },
    );
    if (!r.ok) return [];
    const rows = await r.json().catch(() => []);
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    return raw.split(",").map((v) => v.trim()).filter(Boolean);
  } catch {
    return [];
  }
}

async function authorizedChatIds(): Promise<string[]> {
  return [...new Set([...allowedChats(), ...(await panelChats())])];
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function askKaiBrain(userText: string): Promise<{ text: string; model: string }> {
  const groqKey = Deno.env.get("GROQ_API_KEY") || "";
  if (!groqKey) {
    return {
      text: "مفتاح GROQ_API_KEY ناقص في Supabase Secrets — ضيفه وبردّ عليك فوراً بعقلي الكامل.",
      model: "none",
    };
  }

  let lastError = "";
  for (const model of [...new Set(GROQ_MODELS.filter(Boolean))]) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${groqKey}`,
            "Content-Type": "application/json",
            "User-Agent": UA,
          },
          body: JSON.stringify({
            model,
            temperature: 0.5,
            max_tokens: 900,
            reasoning_effort: "low",
            messages: [
              { role: "system", content: KAI_SYRIAN_PROMPT },
              { role: "user", content: userText },
            ],
          }),
        });
        const d = await r.json().catch(() => ({}));
        const txt = d?.choices?.[0]?.message?.content?.trim();
        if (txt) return { text: txt, model };
        lastError = `Groq ${r.status}${d?.error?.message ? " — " + String(d.error.message).slice(0, 160) : ""}`;
        if (r.status === 429 || r.status >= 500) {
          await sleep(700 * (attempt + 1));
          continue;
        }
        break;
      } catch (e) {
        lastError = String(e).slice(0, 160);
        await sleep(400);
      }
    }
  }
  return { text: `صار خلل مؤقت بعقلي (${lastError || "ما رجع رد"}). جرّب بعد شوي أو افتح /kai.`, model: "failed" };
}

async function tg(token: string, method: string, payload: Record<string, unknown> = {}) {
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const j = await r.json().catch(() => ({}));
  return j as Record<string, unknown>;
}

async function send(token: string, chatId: unknown, text: string) {
  return await tg(token, "sendMessage", {
    chat_id: chatId,
    text: text.slice(0, 4000),
    disable_web_page_preview: true,
  });
}

function sanitizeWebhook(info: Record<string, unknown>) {
  const result = (info.result || {}) as Record<string, unknown>;
  return {
    url: String(result.url || ""),
    pending_update_count: Number(result.pending_update_count || 0),
    last_error_date: result.last_error_date ? new Date(Number(result.last_error_date) * 1000).toISOString() : null,
    last_error_message: result.last_error_message ? String(result.last_error_message).slice(0, 300) : null,
    allowed_updates: result.allowed_updates || null,
    max_connections: result.max_connections ?? null,
  };
}

serve(async (req) => {
  const cors = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-kai-diag",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
  };
  const jsonOut = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });

  if (req.method === "OPTIONS") return new Response(null, { status: 204 });

  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  if (!token) return jsonOut({ ok: false, error: "missing TELEGRAM_BOT_TOKEN" }, 500);

  let update: Record<string, unknown> = {};
  try {
    update = await req.json();
  } catch {
    return jsonOut({ ok: true, note: "no json body" });
  }

  // ---------- Self diagnostics (for the /kai control panel) ----------
  // Gate: the x-kai-diag header must match one of the authorized chat ids.
  // "fix" can only point Telegram at THIS function, so it cannot be abused to hijack updates.
  const diag = String(update.diag || "");
  if (diag) {
    const gate = (req.headers.get("x-kai-diag") || "").trim();
    const chats = allowedChats();
    if (!gate || (chats.length && !chats.includes(gate))) {
      return jsonOut({ ok: false, error: "diag not authorized" }, 403);
    }
    const selfUrl = `${(Deno.env.get("SUPABASE_URL") || "").replace(/\/$/, "")}/functions/v1/telegram-callback`;

    if (diag === "me") {
      const me = await tg(token, "getMe");
      return jsonOut({ ok: Boolean(me.ok), self_url: selfUrl, bot: me.result || null, error: me.description || null });
    }
    if (diag === "webhook") {
      const info = await tg(token, "getWebhookInfo");
      return jsonOut({ ok: Boolean(info.ok), self_url: selfUrl, webhook: sanitizeWebhook(info) });
    }
    if (diag === "fix") {
      const set = await tg(token, "setWebhook", {
        url: selfUrl,
        allowed_updates: ["message", "callback_query"],
        drop_pending_updates: false,
      });
      const info = await tg(token, "getWebhookInfo");
      return jsonOut({
        ok: Boolean(set.ok),
        set_result: set.ok ? "webhook set to this function" : set.description,
        self_url: selfUrl,
        webhook: sanitizeWebhook(info),
      });
    }
    if (diag === "brain") {
      const q = String(update.q || "اختبار سريع: رد بكلمة وحدة تأكد إنك شغّال");
      const answer = await askKaiBrain(q);
      return jsonOut({ ok: answer.model !== "failed", model: answer.model, answer: answer.text });
    }
    return jsonOut({ ok: false, error: "unknown diag action" }, 400);
  }

  // ---------- A) Text message -> Kai answers ----------
  const msg = update?.message as Record<string, unknown> | undefined;
  if (msg?.text && (msg?.chat as Record<string, unknown>)?.id) {
    const chat = msg.chat as Record<string, unknown>;
    const chatId = chat.id;
    const chats = await authorizedChatIds();
    const authorized = chats.length === 0 || chats.includes(String(chatId));
    const text = String(msg.text).trim();
    const command = text.split(/\s+/)[0].toLowerCase().replace(/@\w+$/, "");

    if (command === "/start" || command === "/help") {
      await send(
        token,
        chatId,
        "هلا عبود 👋 أنا كاي — مديرك على تيليغرام.\nاكتبلي أي شي: حالة الموقع، البايبلاينات، فكرة، أو قرار بدك رأيي فيه.\n\nأوامر سريعة:\n/id — رقم هالشات (للتصريح)\n/help — هالرسالة",
      );
      return jsonOut({ ok: true, handled: "help", authorized });
    }

    if (command === "/id") {
      await send(
        token,
        chatId,
        `رقم هالشات: ${chatId}${authorized ? "\nمعتمد ✅" : "\nمو معتمد ⚠️ — ضيفه لقائمة TELEGRAM_CHAT_ID"}`,
      );
      return jsonOut({ ok: true, handled: "id", chat_id: chatId, authorized });
    }

    if (!authorized) {
      await send(
        token,
        chatId,
        `هالشات مو مصرّح عند كاي (رقمه ${chatId}).\nضيف هالرقم في Supabase Secret: TELEGRAM_CHAT_ID (بتقدر تحط أكتر من رقم مفصولين بفاصلة) وبصير كاي يرد عليك هون فوراً.`,
      );
      return jsonOut({ ok: true, handled: "unauthorized_notice", chat_id: chatId });
    }

    const answer = await askKaiBrain(text);
    const sent = await send(token, chatId, answer.text);
    return jsonOut({
      ok: Boolean(sent.ok),
      handled: "brain",
      model: answer.model,
      send_error: sent.ok ? null : String(sent.description || "").slice(0, 200),
    });
  }

  // ---------- B) Inline button callback (approve / reject / explain) ----------
  const cb = update?.callback_query as Record<string, unknown> | undefined;
  if (cb) {
    const chatId = ((cb.message as Record<string, unknown>)?.chat as Record<string, unknown>)?.id;
    const [action] = String(cb.data || "").split(":");
    const popup = action === "approve" ? "✅ تم الاعتماد" : action === "reject" ? "❌ تم الرفض" : "📋 تمام";
    await tg(token, "answerCallbackQuery", { callback_query_id: cb.id, text: popup });
    if (chatId) await send(token, chatId, `${popup} — مسجّل عند كاي.`);
    return jsonOut({ ok: true, handled: "callback", action });
  }

  return jsonOut({ ok: true, handled: "ignored" });
});
