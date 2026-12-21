import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const PLANS: Record<string, { amount: number; currency: string }> = {
  pro_monthly: { amount: 20, currency: "USD" },
  full_setup: { amount: 49, currency: "USD" },
};

const ALLOWED_ORIGINS = new Set([
  "https://barmx.com",
  "https://www.barmx.com",
  "https://app.barmx.com",
  "https://barmx.pages.dev",
]);

function corsHeaders(req: Request): Record<string, string> {
  const origin = req.headers.get("Origin") ?? "";
  const allowOrigin = ALLOWED_ORIGINS.has(origin) ? origin : "https://barmx.com";
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, apikey, x-client-info",
    "Vary": "Origin",
  };
}

function jsonResp(req: Request, status: number, body: Record<string, unknown>) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...corsHeaders(req) },
  });
}

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(req) });
  }
  if (req.method !== "POST") {
    return new Response("Method Not Allowed", { status: 405, headers: corsHeaders(req) });
  }

  const authHeader = req.headers.get("Authorization") ?? "";
  if (!authHeader.startsWith("Bearer ")) {
    return jsonResp(req, 401, { error: "Unauthorized" });
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  const oxapayKey = Deno.env.get("OXAPAY_MERCHANT_KEY") ?? "";

  if (!supabaseUrl || !anonKey || !serviceKey || !oxapayKey) {
    return jsonResp(req, 500, { error: "Server configuration incomplete" });
  }

  const userClient = createClient(supabaseUrl, anonKey, {
    global: { headers: { Authorization: authHeader } },
  });
  const { data: { user }, error: authErr } = await userClient.auth.getUser();
  if (authErr || !user) {
    return jsonResp(req, 401, { error: "Invalid session" });
  }

  const body = await req.json().catch(() => null);
  const barId = String(body?.bar_id ?? "").trim();
  const planKey = String(body?.plan ?? "").trim();
  const plan = PLANS[planKey];

  if (!UUID_RE.test(barId) || !plan) {
    return jsonResp(req, 400, { error: "Invalid bar_id or plan" });
  }

  const admin = createClient(supabaseUrl, serviceKey);
  const { data: bar, error: barErr } = await admin
    .from("bars")
    .select("id, owner_email")
    .eq("id", barId)
    .maybeSingle();

  if (
    barErr ||
    !bar ||
    (bar.owner_email &&
      bar.owner_email.toLowerCase() !== (user.email ?? "").toLowerCase())
  ) {
    return jsonResp(req, 403, { error: "Forbidden bar_id" });
  }

  const orderId = `bar_${barId}_${crypto.randomUUID().slice(0, 8)}`;
  const callbackUrl = `${supabaseUrl}/functions/v1/payment-webhook`;

  const oxRes = await fetch("https://api.oxapay.com/merchants/request", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      merchant: oxapayKey,
      amount: plan.amount,
      currency: plan.currency,
      orderId,
      callbackUrl,
      email: user.email,
      description: `BarMX ${planKey}`,
    }),
  });

  const oxData = await oxRes.json().catch(() => ({}));
  if (!oxRes.ok || !oxData?.trackId) {
    return jsonResp(req, 502, { error: "Failed to create invoice" });
  }

  await admin.from("payment_events").upsert(
    {
      provider: "oxapay",
      payment_id: String(oxData.trackId),
      order_id: orderId,
      bar_id: barId,
      status: "invoice_created",
      amount: plan.amount,
      currency: plan.currency,
      customer_email: (user.email ?? "").toLowerCase(),
      raw_payload: { plan: planKey, request_order_id: orderId, oxapay_response: oxData },
    },
    { onConflict: "provider,payment_id", ignoreDuplicates: true },
  );

  return jsonResp(req, 200, {
    ok: true,
    order_id: orderId,
    track_id: oxData.trackId,
    pay_link: oxData.payLink ?? null,
  });
});
