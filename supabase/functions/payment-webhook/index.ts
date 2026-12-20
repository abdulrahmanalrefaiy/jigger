import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const ALERT_STATUSES = new Set([
  "failed",
  "expired",
  "refunded",
  "partially_paid",
  "finished",
  "confirmed",
  "paid",
]);

const PAID_STATUSES = new Set(["finished", "confirmed", "paid"]);

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function canonicalizeValue(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canonicalizeValue);
  if (value !== null && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    return Object.keys(obj)
      .sort()
      .reduce<Record<string, unknown>>((acc, key) => {
        acc[key] = canonicalizeValue(obj[key]);
        return acc;
      }, {});
  }
  return value;
}

async function hmacHex(secret: string, payload: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-512" },
    false,
    ["sign"],
  );
  const mac = await crypto.subtle.sign("HMAC", key, enc.encode(payload));
  return Array.from(new Uint8Array(mac))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function timingSafeEqualHex(a: string, b: string): boolean {
  const x = a.trim().toLowerCase();
  const y = b.trim().toLowerCase();
  if (x.length === 0 || x.length !== y.length) return false;
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return diff === 0;
}

function extractBarId(body: Record<string, unknown>, orderId: string): string | null {
  const direct = String(body.bar_id ?? "").trim();
  if (UUID_RE.test(direct)) return direct;

  const meta = body.metadata;
  if (meta && typeof meta === "object") {
    const metaBarId = String((meta as Record<string, unknown>).bar_id ?? "").trim();
    if (UUID_RE.test(metaBarId)) return metaBarId;
  }

  const match = orderId.match(/bar_([0-9a-f-]{36})/i);
  if (match && UUID_RE.test(match[1])) return match[1];
  return null;
}

Deno.serve(async (req) => {
  if (req.method !== "POST") {
    return new Response("Method Not Allowed", { status: 405 });
  }

  const rawBody = await req.text();
  let body: Record<string, unknown>;
  try {
    const parsed = JSON.parse(rawBody);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return new Response(JSON.stringify({ error: "Invalid JSON object" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }
    body = parsed as Record<string, unknown>;
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON" }), {
      status: 400,
      headers: { "Content-Type": "application/json" },
    });
  }

  const oxapaySig =
    req.headers.get("hmac") ?? req.headers.get("x-oxapay-signature") ?? "";
  const nowSig = req.headers.get("x-nowpayments-sig") ?? "";

  let provider: "oxapay" | "nowpayments";
  let signatureValid = false;

  if (oxapaySig) {
    provider = "oxapay";
    const secret = Deno.env.get("OXAPAY_MERCHANT_KEY") ?? "";
    if (!secret) {
      return new Response(JSON.stringify({ error: "Missing OXAPAY_MERCHANT_KEY" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
    signatureValid = timingSafeEqualHex(await hmacHex(secret, rawBody), oxapaySig);
  } else if (nowSig) {
    provider = "nowpayments";
    const secret = Deno.env.get("NOWPAYMENTS_IPN_SECRET") ?? "";
    if (!secret) {
      return new Response(JSON.stringify({ error: "Missing NOWPAYMENTS_IPN_SECRET" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
    const canonical = JSON.stringify(canonicalizeValue(body));
    signatureValid = timingSafeEqualHex(await hmacHex(secret, canonical), nowSig);
  } else {
    return new Response(JSON.stringify({ error: "Missing provider signature header" }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });
  }

  if (!signatureValid) {
    return new Response(JSON.stringify({ error: "Invalid signature" }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });
  }

  const status = String(body.status ?? body.payment_status ?? "unknown")
    .trim()
    .toLowerCase();
  const paymentId = String(body.track_id ?? body.payment_id ?? "").trim();
  if (!paymentId) {
    return new Response(JSON.stringify({ error: "Missing payment_id" }), {
      status: 400,
      headers: { "Content-Type": "application/json" },
    });
  }

  const orderId = String(body.order_id ?? "").trim();
  const amount = Number(body.amount ?? body.price_amount ?? 0) || null;
  const currency = String(body.currency ?? body.price_currency ?? "USD").trim();
  const email = String(body.email ?? body.customer_email ?? "").trim().toLowerCase();

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!supabaseUrl || !serviceKey) {
    return new Response(JSON.stringify({ error: "Missing Supabase service credentials" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }

  const sb = createClient(supabaseUrl, serviceKey);

  let barId = extractBarId(body, orderId);
  let previousNotifiedStatus: string | null = null;
  let previousBarId: string | null = null;

  const { data: existing } = await sb
    .from("payment_events")
    .select("last_notified_status, bar_id")
    .eq("provider", provider)
    .eq("payment_id", paymentId)
    .maybeSingle();

  previousNotifiedStatus = existing?.last_notified_status ?? null;
  previousBarId = existing?.bar_id ?? null;

  if (!barId && previousBarId) barId = previousBarId;

  if (!barId && orderId) {
    const { data: orderEvent } = await sb
      .from("payment_events")
      .select("bar_id")
      .eq("order_id", orderId)
      .not("bar_id", "is", null)
      .order("created_at", { ascending: false })
      .limit(1)
      .maybeSingle();
    barId = orderEvent?.bar_id ?? null;
  }

  const isPaid = PAID_STATUSES.has(status);
  let barExists = false;
  if (isPaid && barId) {
    const { data: barRow, error: barLookupErr } = await sb
      .from("bars")
      .select("id")
      .eq("id", barId)
      .maybeSingle();
    if (barLookupErr) {
      return new Response(JSON.stringify({ error: "Failed to verify bar_id" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
    barExists = Boolean(barRow);
  }

  const needsReview = isPaid && (!barId || !barExists);
  const reviewKey = `needs_review:${status}`;
  const notifyKey = needsReview ? reviewKey : status;

  const shouldAlert =
    (needsReview || ALERT_STATUSES.has(status)) &&
    previousNotifiedStatus !== notifyKey;

  const { error: upsertErr } = await sb
    .from("payment_events")
    .upsert(
      {
        provider,
        payment_id: paymentId,
        order_id: orderId,
        bar_id: barId,
        status,
        amount,
        currency,
        customer_email: email,
        raw_payload: body,
        last_notified_status: shouldAlert ? notifyKey : previousNotifiedStatus,
      },
      { onConflict: "provider,payment_id" },
    );

  if (upsertErr) {
    return new Response(JSON.stringify({ error: "Failed to persist payment event" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }

  const tgToken = Deno.env.get("TELEGRAM_BOT_TOKEN") ?? "";
  const tgChat = Deno.env.get("TELEGRAM_CHAT_ID") ?? "";
  const sendAlert = async (msg: string) => {
    if (!tgToken || !tgChat) return;
    await fetch(`https://api.telegram.org/bot${tgToken}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: tgChat, text: msg }),
    }).catch(() => {});
  };

  if (shouldAlert) {
    const prefix = needsReview
      ? `BarMX NEEDS_REVIEW (${!barId ? "missing_bar_id" : "unknown_bar_id"})`
      : "BarMX";
    await sendAlert(
      `${prefix} | ${provider} | ${status} | bar=${barId ?? "-"} | order=${orderId || "-"} | id=${paymentId} | ${amount ?? 0} ${currency}`,
    );
  }

  if (needsReview) {
    return new Response(
      JSON.stringify({
        ok: true,
        needs_review: true,
        reason: !barId ? "missing_bar_id" : "unknown_bar_id",
        provider,
        status,
        bar_id: barId,
        plan_activated: false,
        alerted: shouldAlert,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  }

  let planActivated = false;
  if (isPaid && barId && barExists) {
    const { error: barErr } = await sb
      .from("bars")
      .update({ plan_status: "active" })
      .eq("id", barId);

    if (barErr) {
      return new Response(JSON.stringify({ error: "Failed to activate bar plan" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
    planActivated = true;
  }

  return new Response(
    JSON.stringify({
      ok: true,
      needs_review: false,
      provider,
      status,
      bar_id: barId,
      plan_activated: planActivated,
      alerted: shouldAlert,
    }),
    { status: 200, headers: { "Content-Type": "application/json" } },
  );
});
