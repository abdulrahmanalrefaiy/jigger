import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const ALERT_STATUSES = new Set([
  "failed",
  "expired",
  "refunded",
  "partially_paid",
  "finished",
  "confirmed",
]);

function sortKeys(obj: Record<string, unknown>): Record<string, unknown> {
  return Object.keys(obj)
    .sort()
    .reduce<Record<string, unknown>>((acc, k) => {
      acc[k] = obj[k];
      return acc;
    }, {});
}

async function verifyNowPaymentsSig(raw: Record<string, unknown>, sig: string, secret: string): Promise<boolean> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-512" },
    false,
    ["sign"],
  );
  const mac = await crypto.subtle.sign("HMAC", key, enc.encode(JSON.stringify(sortKeys(raw))));
  const hex = Array.from(new Uint8Array(mac)).map((b) => b.toString(16).padStart(2, "0")).join("");
  return hex.toLowerCase() === sig.toLowerCase();
}

Deno.serve(async (req) => {
  if (req.method !== "POST") {
    return new Response("Method Not Allowed", { status: 405 });
  }

  let body: Record<string, unknown>;
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON" }), { status: 400 });
  }

  const ipnSecret = Deno.env.get("NOWPAYMENTS_IPN_SECRET") ?? "";
  if (ipnSecret) {
    const sig = req.headers.get("x-nowpayments-sig") ?? "";
    if (!sig || !(await verifyNowPaymentsSig(body, sig, ipnSecret))) {
      return new Response(JSON.stringify({ error: "Invalid signature" }), { status: 401 });
    }
  }

  const status = String(body.payment_status ?? body.status ?? "unknown").toLowerCase();
  const paymentId = String(body.payment_id ?? "");
  const orderId = String(body.order_id ?? "");
  const amount = Number(body.price_amount ?? body.amount ?? 0) || null;
  const currency = String(body.price_currency ?? body.currency ?? "USD");
  const email = String(body.customer_email ?? body.email ?? "");

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (supabaseUrl && serviceKey) {
    const sb = createClient(supabaseUrl, serviceKey);
    await sb.from("payment_events").insert({
      provider: "nowpayments",
      payment_id: paymentId,
      order_id: orderId,
      status,
      amount,
      currency,
      customer_email: email,
      raw_payload: body,
    });
  }

  const tgToken = Deno.env.get("TELEGRAM_BOT_TOKEN") ?? "";
  const tgChat = Deno.env.get("TELEGRAM_CHAT_ID") ?? "";
  if (tgToken && tgChat && ALERT_STATUSES.has(status)) {
    const icon = status === "finished" || status === "confirmed" ? "💰" : "⚠️";
    const text = [
      `${icon} BarMX Payment Event: ${status.toUpperCase()}`,
      `Order: ${orderId || "—"} | Payment: ${paymentId || "—"}`,
      `Amount: ${amount ?? "—"} ${currency}`,
      email ? `Customer: ${email}` : "",
    ].filter(Boolean).join("\n");

    await fetch(`https://api.telegram.org/bot${tgToken}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: tgChat, text }),
    }).catch(() => {});
  }

  return new Response(JSON.stringify({ ok: true, status }), {
    headers: { "Content-Type": "application/json" },
  });
});
