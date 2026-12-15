// track_links.js
// Endpoint بسيط لتسجيل نقرات الروابط وإعادة توجيه المستخدم إلى الرابط الأصلي
// يُستَخدم مع Supabase (جدول link_clicks) وTelegram webhook للإشعارات

import { createClient } from "@supabase/supabase-js";
import fetch from "node-fetch";

// إعدادات Supabase – استبدل القيم بالتي في ملف .env الخاص بالمستودع
const SUPABASE_URL = process.env.SUPABASE_URL;
const SUPABASE_ANON_KEY = process.env.SUPABASE_ANON_KEY;
const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY);

// إعدادات Telegram – ضع TOKEN و CHAT_ID في .env
const TELEGRAM_TOKEN = process.env.TELEGRAM_BOT_TOKEN;
const TELEGRAM_CHAT_ID = process.env.TELEGRAM_CHAT_ID;

export async function handler(event) {
  const { queryStringParameters } = event;
  const encodedUrl = queryStringParameters?.url;
  if (!encodedUrl) {
    return { statusCode: 400, body: "Missing url parameter" };
  }

  const targetUrl = decodeURIComponent(encodedUrl);
  const ip = event.headers["x-forwarded-for"]?.split(",")[0] || "unknown";
  const userAgent = event.headers["user-agent"] || "unknown";
  const clickedAt = new Date().toISOString();

  // سجل النقر في Supabase
  const { error } = await supabase.from("link_clicks").insert({
    link_url: targetUrl,
    user_ip: ip,
    user_agent: userAgent,
    clicked_at: clickedAt
  });

  // أرسل إشعار إلى Telegram إذا لم يحدث خطأ في الإدخال
  if (!error) {
    const message = `🔔 تم الضغط على الرابط:
${targetUrl}
الوقت: ${clickedAt}
IP: ${ip}`;
    await fetch(
      `https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_id: TELEGRAM_CHAT_ID, text: message })
      }
    );
  }

  // إعادة توجيه المستخدم إلى الرابط الأصلي
  return {
    statusCode: 302,
    headers: { Location: targetUrl },
    body: "Redirecting..."
  };
}

// ملاحظة: لتفعيل هذا الملف كـ Serverless Function على Vercel/Cloudflare Workers
// أو كـ Netlify Function، ضع الملف في المجلد المناسب وفقاً للمنصة التي تستخدمها.
