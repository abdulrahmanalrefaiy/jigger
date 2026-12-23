import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type" } });
  if (req.method !== "POST") return new Response("Method Not Allowed", { status: 405 });

  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  const allowedChat = String(Deno.env.get("TELEGRAM_CHAT_ID") || "");
  const sb = createClient(Deno.env.get("SUPABASE_URL") || "", Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "");

  const update = await req.json();
  const cb = update?.callback_query;
  if (!cb) return new Response("ok");

  const chatId = String(cb.message?.chat?.id || "");
  if (allowedChat && chatId !== allowedChat) return new Response("forbidden", { status: 403 });

  const [action, runId, idxStr] = String(cb.data || "").split(":");
  const idx = Math.max(0, (parseInt(idxStr || "1", 10) || 1) - 1);

  const { data: rows } = await sb
    .from("proposals_log")
    .select("*")
    .eq("run_id", runId)
    .order("created_at", { ascending: true });
  const target = rows?.[idx];

  let replyText = "⚠️ لم يتم العثور على هذا الاقتراح بعد (تأكد من تشغيل supabase/proposals_log.sql).";
  let popup = "تم الاستلام";

  if (target) {
    if (action === "approve" || action === "reject") {
      const dec = action === "approve" ? "approved" : "rejected";
      await sb.from("proposals_log").update({ owner_decision: dec }).eq("id", target.id);
      popup = action === "approve" ? "✅ تم الاعتماد" : "❌ تم الرفض";
      replyText = `${popup}\nالمهمة: ${target.title}\nالخطورة: ${target.risk_score}/100`;
    } else if (action === "explain") {
      popup = "❓ تفاصيل القرار";
      replyText = `📋 ${target.title}\n• الحجة: ${target.hypothesis}\n• الدليل: ${target.evidence}\n• الأثر: ${target.expected_impact}\n• التراجع: ${target.rollback_plan}\n• تبرير المدير: ${target.manager_reason}`;
    }
  }

  await fetch(`https://api.telegram.org/bot${token}/answerCallbackQuery`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ callback_query_id: cb.id, text: popup }),
  });
  await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: replyText }),
  });
  return new Response("ok");
});
