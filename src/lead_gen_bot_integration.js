// lead_gen_bot_integration.js
// ---------------------------------------------------
// OpenAI Plugin: Lead‑Gen Bot → Telegram Bot (jigger)
// يستخدم Vercel Serverless Function (Node.js 18)
// ---------------------------------------------------

const fetch = require('node-fetch');

module.exports = async (req, res) => {
  // 1️⃣ استلام البيانات من Plugin (POST JSON)
  const { name, email, phone, interest } = req.body;

  // 2️⃣ صياغة رسالة Telegram
  const message = `🆕 Lead generated\n\n*Name:* ${name}\n*Email:* ${email}\n*Phone:* ${phone}\n*Interest:* ${interest}`;

  // 3️⃣ إرسال الرسالة إلى Bot API (استبدل TOKEN وCHAT_ID بالسرّين الخاصين بك)
  const TELEGRAM_TOKEN = process.env.TELEGRAM_BOT_TOKEN; // ضعها في Vercel env
  const CHAT_ID = process.env.TELEGRAM_CHAT_ID; // رقم الدردشة أو القناة

  const url = `https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage`;
  await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: CHAT_ID, text: message, parse_mode: 'Markdown' })
  });

  // 4️⃣ إرجاع استجابة للـ Plugin
  res.status(200).json({ status: 'ok' });
};
