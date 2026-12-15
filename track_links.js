import { createClient } from '@supabase/supabase-js';

const supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_ANON_KEY);

export default async function handler(req, res) {
  const { url } = req.query;
  if (!url) return res.status(400).json({ error: 'Missing URL' });

  // تسجيل النقرة في Supabase
  await supabase.from('link_clicks').insert([
    { 
      link_url: url, 
      user_agent: req.headers['user-agent'],
      clicked_at: new Date().toISOString()
    }
  ]);

  // إرسال إشعار لتليجرام
  const msg = `🔔 نقرة جديدة على رابط!\n🔗 الوجهة: ${url}`;
  await fetch(`https://api.telegram.org/bot${process.env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: process.env.TELEGRAM_CHAT_ID, text: msg })
  });

  // إعادة التوجيه لرابط ClickBank
  res.redirect(302, url);
}