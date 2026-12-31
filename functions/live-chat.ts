// Supabase Edge Function – Live Chat (WebSocket + Telegram Bot integration)
import { serve } from 'std/server';
import { createClient } from '@supabase/supabase-js';

const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
const supabaseKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
const supabase = createClient(supabaseUrl, supabaseKey);

const TELEGRAM_BOT_TOKEN = Deno.env.get('TELEGRAM_BOT_TOKEN')!;
const TELEGRAM_CHAT_ID = Deno.env.get('TELEGRAM_CHAT_ID')!; // your personal chat or channel

serve(async (req) => {
  const { pathname } = new URL(req.url);
  if (pathname !== '/api/live-chat') return new Response('Not Found', { status: 404 });

  if (req.headers.get('upgrade') !== 'websocket') {
    return new Response('Upgrade required', { status: 426 });
  }

  const { socket, response } = Deno.upgradeWebSocket(req);

  socket.onmessage = async (event) => {
    try {
      const data = JSON.parse(event.data);
      const { user, message } = data;
      // حفظ الرسالة في Supabase
      await supabase.from('live_chat').insert({ user, message });
      // إرسال إلى Telegram
      const tgUrl = `https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage`;
      await fetch(tgUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: TELEGRAM_CHAT_ID, text: `🗨️ ${user}: ${message}` })
      });
      // بث الرسالة لكل المتصلين
      socket.send(event.data);
    } catch (e) {
      console.error('Error processing message', e);
    }
  };

  socket.onerror = (e) => console.error('WebSocket error', e);
  socket.onclose = () => console.log('WebSocket closed');

  return response;
});
