export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const targetUrl = url.searchParams.get('url');

  if (!targetUrl) {
    return new Response('Missing url parameter', { status: 400 });
  }

  const decodedUrl = decodeURIComponent(targetUrl);
  const ip = request.headers.get('cf-connecting-ip') || 'unknown';
  const userAgent = request.headers.get('user-agent') || 'unknown';
  const clickedAt = new Date().toISOString();

  // تسجيل في Supabase عبر REST API (لأننا في Cloudflare Workers)
  try {
    await fetch(`${env.SUPABASE_URL}/rest/v1/link_clicks`, {
      method: 'POST',
      headers: {
        'apikey': env.SUPABASE_ANON_KEY,
        'Authorization': `Bearer ${env.SUPABASE_ANON_KEY}`,
        'Content-Type': 'application/json',
        'Prefer': 'return=minimal'
      },
      body: JSON.stringify({
        link_url: decodedUrl,
        user_ip: ip,
        user_agent: userAgent,
        clicked_at: clickedAt
      })
    });

    // إشعار تليغرام
    const message = `🔔 نقرة جديدة!
🔗 الرابط: ${decodedUrl}
🌍 IP: ${ip}`;
    await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text: message })
    });
  } catch (e) {
    console.error('Logging error:', e);
  }

  return Response.redirect(decodedUrl, 302);
}