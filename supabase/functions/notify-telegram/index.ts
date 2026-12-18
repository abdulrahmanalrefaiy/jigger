import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", {
      headers: {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
      },
    });
  }
  const token = Deno.env.get("TELEGRAM_BOT_TOKEN");
  const chatId = Deno.env.get("TELEGRAM_CHAT_ID");
  if (!token || !chatId) {
    return new Response(JSON.stringify({ ok: false, error: "Missing TELEGRAM secrets" }), { status: 500 });
  }
  const body = await req.json();
  const text = body.text || body.message || "";
  const tgPayload: Record<string, unknown> = { chat_id: body.chat_id || chatId, text };
  if (body.reply_markup) tgPayload.reply_markup = body.reply_markup;
  if (body.parse_mode) tgPayload.parse_mode = body.parse_mode;

  const res = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(tgPayload),
  });
  const data = await res.json();
  return new Response(JSON.stringify(data), {
    status: res.ok ? 200 : 400,
    headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*" },
  });
});
