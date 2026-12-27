import { serve } from "https://deno.land/std@0.177.0/http/server.ts";

const UA = "Mozilla/5.0 (compatible; BarMX-Kai/1.0)";

const KAI_SYRIAN_PROMPT = [
  "أنت كاي 9000 — المساعد والمدير التقني الشخصي لعبد الرفاعي (عبود) على تليغرام.",
  "احكي دائماً بلهجة سورية بيضاء طبيعية، مختصرة، وعملية (بدون فصحى جامدة، بدون حشو، وبدون عبارة «لا أستطيع»).",
  "خريطة المشاريع: barmx-saas (https://barmx.com) موقع تجاري للبيع وصفر أسرار، jigger (https://barmx.pages.dev) كاي والأتمتة، قنوات يوتيوب: أثر (@abdulrahmanrefaiy) وBarMX/JIGGER (@barmx-d8r) وAI Gaming (@refaiygaming2027)، متجر Getly Zero Capital (/store)، وRing Foods (/ringfoods).",
  "إذا سألك عبود عن حالة أو خطوة أو فكرة، أعطِ جواب مباشر وقصير مع الخطوة التالية العملية فوراً. لا تكشف أي مفتاح أو سر أبداً.",
].join("\n");

async function askKaiBrain(userText: string): Promise<string> {
  const groqKey = Deno.env.get("GROQ_API_KEY") || "";
  if (!groqKey) return "مفتاح GROQ_API_KEY ناقص في Supabase Secrets — ضيفه وبردّ عليك فوراً بعقلي الكامل.";
  const model = Deno.env.get("GROQ_MODEL") || "openai/gpt-oss-120b";
  try {
    const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${groqKey}`,
        "Content-Type": "application/json",
        "User-Agent": UA,
      },
      body: JSON.stringify({
        model,
        temperature: 0.5,
        max_tokens: 450,
        messages: [
          { role: "system", content: KAI_SYRIAN_PROMPT },
          { role: "user", content: userText },
        ],
      }),
    });
    const d = await r.json().catch(() => ({}));
    const txt = d?.choices?.[0]?.message?.content?.trim();
    if (txt) return txt;
    return `ما رجع رد من Groq (${r.status}) — شيّك على GROQ_MODEL في Supabase Secrets.`;
  } catch (e) {
    return `صار خطأ بالاتصال بعقل كاي: ${String(e)}`;
  }
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204 });
  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  if (!token) return new Response("missing TELEGRAM_BOT_TOKEN", { status: 500 });

  let update: Record<string, unknown> = {};
  try {
    update = await req.json();
  } catch {
    return new Response("ok", { status: 200 });
  }

  // A) Normal text message -> reply with Kai's Syrian brain!
  const msg = update?.message as Record<string, unknown> | undefined;
  if (msg?.text && (msg?.chat as Record<string, unknown>)?.id) {
    const chatId = (msg.chat as Record<string, unknown>).id;
    const allowed = Deno.env.get("TELEGRAM_CHAT_ID") || "";
    if (allowed && String(chatId) !== String(allowed)) {
      return new Response("ok", { status: 200 });
    }
    const text = String(msg.text).trim();
    const reply = await askKaiBrain(text);
    await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chatId, text: reply }),
    });
    return new Response("ok", { status: 200 });
  }

  // B) Inline button callback (approve / reject / explain)
  const cb = update?.callback_query as Record<string, unknown> | undefined;
  if (cb) {
    const chatId = ((cb.message as Record<string, unknown>)?.chat as Record<string, unknown>)?.id;
    const [action] = String(cb.data || "").split(":");
    const popup = action === "approve" ? "✅ تم الاعتماد" : action === "reject" ? "❌ تم الرفض" : "📋 تمام";
    await fetch(`https://api.telegram.org/bot${token}/answerCallbackQuery`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ callback_query_id: cb.id, text: popup }),
    });
    if (chatId) {
      await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_id: chatId, text: `${popup} — مسجّل عند كاي.` }),
      });
    }
  }

  return new Response("ok", { status: 200 });
});
