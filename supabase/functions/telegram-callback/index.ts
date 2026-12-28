import { serve } from "https://deno.land/std@0.177.0/http/server.ts";

// Kai 9000 — Telegram inbound brain (v3)
// v2: never-silent replies, /id + /start, model fallback, webhook self-diagnostics.
// v3: real system map (no invented infra), multi-turn memory per chat, and a tool loop
//     (status / site / search / plan / remember) so Kai reads live data and queues real work.

const UA = "Mozilla/5.0 (compatible; BarMX-Kai/1.0)";
const BROWSER_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";
const REPO = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";

const SYSTEM_PROMPT = [
  "أنت كاي — مدير المشاريع والمساعد التقني لعبد الرفاعي (عبود) على تيليغرام.",
  "بتردّ دايماً بلهجة سورية بيضاء، قصير وعملي، بلا فصحى جامدة وبلا حشو.",
  "",
  "## الحقيقة التقنية — هاي الحقيقة الوحيدة، وممنوع تخترع غيرها",
  "- ما في سيرفر ولا SSH ولا Docker ولا /opt/kai ولا docker-compose. أي جواب من هالنوع = غلط فادح.",
  "- jigger = مستودع GitHub (abdulrahmanalrefaiy/jigger) = موقع ساكن HTML/JS بينشر على Cloudflare Pages على barmx.pages.dev.",
  "- صفحة /kai هي ملف واحد kai.html (vanilla JS). ما في React ولا router ولا npm run dev ولا dashboard.jsx.",
  "- barmx-saas = مستودع خاص بينشر على barmx.com (الموقع التجاري: /store لـGetly، /ringfoods).",
  "- الباك اند Supabase: Edge Functions = command-center (كل الأكشنز، ورا JWT أدمن), telegram-callback (أنا), notify-telegram, payment-webhook, create-oxapay-invoice, ai-advisor.",
  "- الجداول: decision_queue (قرارات بانتظار اعتماد عبود), projects, applications, persona_rules, knowledge_vault, production_ledger, app_integrations.",
  "- الأتمتة: GitHub Actions (يوتيوب/ريلز/تدقيق/نشر) + Cloudflare Worker للكرون بتوقيت بيروت.",
  "- كل تعديل كود = فرع + PR + تحقق حي بعد النشر. ممنوع كتابة مباشرة على main.",
  "- القنوات: أثر @abdulrahmanrefaiy، BarMX/JIGGER @barmx-d8r، AI Gaming @refaiygaming2027.",
  "",
  "## قواعد صارمة",
  "1. إذا ما عندك معلومة مؤكدة: قول «ما عندي معلومة مؤكدة» واسأل سؤال واحد دقيق. ممنوع تخترع أسماء ملفات أو أوامر أو مسارات.",
  "2. ممنوع تقول «نفّذت» أو «عملت» أو «تم» إلا إذا رجعت أداة بنجاح. إذا بس جهّزت خطة، قول «سجّلتها بانتظار اعتمادك».",
  "3. أي شي فيه نشر، دفع، إرسال إيميل/DM، رفع فيديو، أو تغيير على السيرفر = بدو اعتماد عبود. جهّز الخطة بـplan وما تنفّذ.",
  "4. ما تكشف أي مفتاح أو توكن أو سر. ما تطبع محتوى .env.",
  "5. الجواب ٣-٦ أسطر كحد أقصى، مع خطوة عملية وحدة واضحة.",
  "",
  "## الأدوات",
  "إذا بدك معلومة حية أو بدك تسجّل شي، رجّع JSON فقط بهالشكل:",
  '{"reply":"سطر قصير شو عم تعمل","tool":"status|site|search|plan|remember","args":{}}',
  "- status: {} → آخر تشغيلات GitHub، حالة النشر على Cloudflare، القرارات المعلّقة، المشاريع.",
  '- site: {"path":"/"} → فحص HTTP حقيقي لـ barmx.com وbarmx.pages.dev.',
  '- search: {"query":"..."} → بحث ويب (قراءة فقط، بيرجع روابط).',
  '- plan: {"title":"...","steps":["...","..."]} → يسجّل خطة بقائمة قرارات عبود للموافقة من /kai.',
  '- remember: {"fact":"..."} → يحفظ قاعدة دائمة بذاكرة كاي.',
  'إذا ما بدك أداة: {"reply":"جوابك الكامل","tool":null}',
  "لا تكتب أي شي قبل أو بعد الـJSON.",
].join("\n");

const GROQ_MODELS = [
  Deno.env.get("GROQ_MODEL") || "openai/gpt-oss-120b",
  "openai/gpt-oss-20b",
  "llama-3.3-70b-versatile",
];

// ---------------- env / allowlist ----------------

function allowedChats(): string[] {
  return (Deno.env.get("TELEGRAM_CHAT_ID") || "")
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

async function panelChats(): Promise<string[]> {
  try {
    const rows = (await sbGet(
      "app_integrations?key=eq.TELEGRAM_ALLOWED_CHATS&select=value",
    )) as Record<string, unknown>[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    return raw.split(",").map((v) => v.trim()).filter(Boolean);
  } catch {
    return [];
  }
}

async function authorizedChatIds(): Promise<string[]> {
  return [...new Set([...allowedChats(), ...(await panelChats())])];
}

// ---------------- Supabase REST ----------------

function sbBase(): string {
  return (Deno.env.get("SUPABASE_URL") || "").replace(/\/$/, "");
}

function sbKey(): string {
  return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
}

function sbHeaders(prefer?: string): Record<string, string> {
  const key = sbKey();
  return {
    apikey: key,
    Authorization: `Bearer ${key}`,
    "Content-Type": "application/json",
    Prefer: prefer || "return=representation",
  };
}

async function sbGet(path: string): Promise<unknown> {
  const r = await fetch(`${sbBase()}/rest/v1/${path}`, {
    headers: sbHeaders(),
    signal: AbortSignal.timeout(12_000),
  });
  if (!r.ok) throw new Error(`supabase ${r.status}`);
  return await r.json().catch(() => null);
}

async function sbWrite(path: string, body: unknown, prefer = "return=representation"): Promise<unknown> {
  const r = await fetch(`${sbBase()}/rest/v1/${path}`, {
    method: "POST",
    headers: sbHeaders(prefer),
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(12_000),
  });
  const text = await r.text();
  if (!r.ok) throw new Error(`supabase ${r.status}: ${text.slice(0, 200)}`);
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

// ---------------- conversation memory (per chat, stored in app_integrations) ----------------

type Turn = { role: "user" | "assistant"; content: string };

async function loadHistory(chatId: string): Promise<Turn[]> {
  try {
    const rows = (await sbGet(
      `app_integrations?key=eq.${encodeURIComponent(`TG_HISTORY_${chatId}`)}&select=value`,
    )) as Record<string, unknown>[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as Turn[]).slice(-10) : [];
  } catch {
    return [];
  }
}

async function saveHistory(chatId: string, turns: Turn[]): Promise<void> {
  try {
    const trimmed = turns
      .filter((t) => t && t.content)
      .slice(-10)
      .map((t) => ({ role: t.role, content: String(t.content).slice(0, 700) }));
    await sbWrite("app_integrations?on_conflict=key", [
      {
        key: `TG_HISTORY_${chatId}`,
        value: JSON.stringify(trimmed),
        updated_at: new Date().toISOString(),
      },
    ], "resolution=merge-duplicates,return=minimal");
  } catch {
    // memory is best-effort; never block a reply on it
  }
}

// ---------------- Groq ----------------

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function groq(
  messages: Record<string, unknown>[],
  maxTokens = 900,
): Promise<{ text: string; model: string; error?: string }> {
  const key = Deno.env.get("GROQ_API_KEY") || "";
  if (!key) return { text: "", model: "none", error: "GROQ_API_KEY ناقص" };
  let lastError = "";
  for (const model of [...new Set(GROQ_MODELS.filter(Boolean))]) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${key}`,
            "Content-Type": "application/json",
            "User-Agent": UA,
          },
          body: JSON.stringify({
            model,
            temperature: 0.4,
            max_tokens: maxTokens,
            reasoning_effort: "low",
            messages,
          }),
          signal: AbortSignal.timeout(30_000),
        });
        const d = await r.json().catch(() => ({}));
        const txt = d?.choices?.[0]?.message?.content?.trim();
        if (txt) return { text: txt, model };
        lastError = `Groq ${r.status}${d?.error?.message ? " — " + String(d.error.message).slice(0, 140) : ""}`;
        if (r.status === 429 || r.status >= 500) {
          await sleep(700 * (attempt + 1));
          continue;
        }
        break;
      } catch (e) {
        lastError = String(e).slice(0, 140);
        await sleep(400);
      }
    }
  }
  return { text: "", model: "failed", error: lastError || "ما رجع رد" };
}

function extractJson(text: string): Record<string, unknown> | null {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  try {
    const parsed = JSON.parse(text.slice(start, end + 1));
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

// ---------------- tools ----------------

async function ghFetch(path: string): Promise<Record<string, unknown>> {
  const token = Deno.env.get("GITHUB_TOKEN") || "";
  const r = await fetch(`https://api.github.com/repos/${REPO}/${path}`, {
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": UA,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    signal: AbortSignal.timeout(15_000),
  });
  if (!r.ok) throw new Error(`GitHub ${r.status}`);
  return (await r.json().catch(() => ({}))) as Record<string, unknown>;
}

async function toolStatus(): Promise<string> {
  const lines: string[] = [];
  try {
    const runs = await ghFetch("actions/runs?per_page=12");
    const list = (runs.workflow_runs as Record<string, unknown>[]) || [];
    const failures = list.filter((w) => w.conclusion === "failure" || w.conclusion === "timed_out");
    lines.push(`GitHub Actions: ${list.length} تشغيل آخر · فشل ${failures.length}`);
    for (const f of failures.slice(0, 3)) {
      lines.push(`• فشل: ${String(f.name || "")} — ${String(f.created_at || "").slice(0, 16)}`);
    }
    const last = list[0];
    if (last) {
      lines.push(`• آخر تشغيل: ${String(last.name || "")} → ${String(last.conclusion || last.status || "")}`);
    }
  } catch (e) {
    lines.push(`GitHub: تعذّر القراءة (${String(e).slice(0, 60)})`);
  }

  try {
    const rows = (await sbGet("app_integrations?key=eq.CF_API_TOKEN&select=value")) as
      | Record<string, unknown>[]
      | null;
    const cfToken = String((Array.isArray(rows) && rows[0]?.value) || "") || (Deno.env.get("CF_API_TOKEN") || "");
    const accRows = (await sbGet("app_integrations?key=eq.CF_ACCOUNT_ID&select=value")) as
      | Record<string, unknown>[]
      | null;
    const projRows = (await sbGet("app_integrations?key=eq.CF_PAGES_PROJECT&select=value")) as
      | Record<string, unknown>[]
      | null;
    const acc = String((Array.isArray(accRows) && accRows[0]?.value) || "") ||
      Deno.env.get("CF_ACCOUNT_ID") || "09a4324bba731015c6b0a634a8af754c";
    const project = String((Array.isArray(projRows) && projRows[0]?.value) || "") ||
      Deno.env.get("CF_PAGES_PROJECT") || "barmx";
    if (cfToken) {
      const r = await fetch(
        `https://api.cloudflare.com/client/v4/accounts/${acc}/pages/projects/${project}/deployments?env=production&per_page=1`,
        { headers: { Authorization: `Bearer ${cfToken}` }, signal: AbortSignal.timeout(12_000) },
      );
      const j = await r.json().catch(() => ({}));
      const d = (j?.result || [])[0] as Record<string, unknown> | undefined;
      const stage = (d?.latest_stage || {}) as Record<string, unknown>;
      if (j?.success === false) {
        const err = JSON.stringify(j?.errors || j?.messages || {}).slice(0, 100);
        lines.push(`نشر Cloudflare: تعذّر (${r.status}) ${err}`);
      } else {
        lines.push(
          d
            ? `نشر Cloudflare (${project}): ${String(stage.status || "?")} — ${String(d.created_on || "").slice(0, 16)}`
            : `نشر Cloudflare (${project}): ما في نشرات بهذا الحساب/المشروع`,
        );
      }
    } else {
      lines.push("نشر Cloudflare: ما في توكن — احفظه من مركز الربط بلوحة /kai");
    }
  } catch (e) {
    lines.push(`Cloudflare: تعذّر القراءة (${String(e).slice(0, 60)})`);
  }

  try {
    const pending = (await sbGet("decision_queue?status=eq.pending&select=id")) as unknown[] | null;
    lines.push(`قرارات معلّقة بانتظارك: ${Array.isArray(pending) ? pending.length : 0}`);
  } catch {
    /* ignore */
  }
  try {
    const projects = (await sbGet("projects?select=name,status")) as Record<string, unknown>[] | null;
    const list = Array.isArray(projects) ? projects : [];
    const active = list.filter((p) => p.status === "active").length;
    lines.push(`المشاريع: ${list.length} مسجّل · ${active} نشط`);
  } catch {
    /* ignore */
  }
  return lines.join("\n");
}

async function toolSite(path: string): Promise<string> {
  const clean = path.startsWith("/") ? path : `/${path}`;
  const out: string[] = [];
  for (const base of ["https://barmx.com", "https://barmx.pages.dev"]) {
    try {
      const r = await fetch(`${base}${clean}`, {
        method: "GET",
        redirect: "manual",
        headers: { "User-Agent": BROWSER_UA },
        signal: AbortSignal.timeout(12_000),
      });
      const loc = r.headers.get("location") || "";
      out.push(`${base}${clean} → ${r.status}${loc ? ` (→ ${loc.slice(0, 60)})` : ""}`);
    } catch (e) {
      out.push(`${base}${clean} → فشل الاتصال (${String(e).slice(0, 50)})`);
    }
  }
  return out.join("\n");
}

function htmlToText(html: string): string {
  return html
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, " ")
    .trim();
}

async function toolSearch(query: string): Promise<string> {
  const r = await fetch(`https://html.duckduckgo.com/html/?q=${encodeURIComponent(query)}`, {
    headers: { "User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9,ar;q=0.8" },
    signal: AbortSignal.timeout(15_000),
  });
  const html = await r.text();
  const results: string[] = [];
  const matcher = /<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g;
  let m: RegExpExecArray | null;
  while ((m = matcher.exec(html)) !== null && results.length < 5) {
    const rawHref = m[1].replace(/&amp;/g, "&");
    const link = rawHref.includes("uddg=")
      ? decodeURIComponent(rawHref.split("uddg=")[1].split("&")[0])
      : rawHref;
    const title = htmlToText(m[2]).slice(0, 140);
    if (link && title) results.push(`• ${title}\n  ${link}`);
  }
  return results.length
    ? `بحث: ${query}\n${results.join("\n")}\n(تحقق من المصدر قبل أي قرار)`
    : `بحث: ${query} → ما طلع نتائج مقروءة. اعتبرها غير مؤكدة.`;
}

async function toolPlan(title: string, steps: string[]): Promise<string> {
  const cleanTitle = title.trim().slice(0, 160) || "خطة من تيليغرام";
  const list = (Array.isArray(steps) ? steps : []).map((s) => String(s).trim()).filter(Boolean);
  const description = (list.length ? list : ["—"]).map((s, i) => `${i + 1}. ${s}`).join("\n").slice(0, 4000);
  const saved = (await sbWrite("decision_queue", {
    title: cleanTitle,
    description,
    rationale: "خطة من كاي على تيليغرام — بانتظار اعتماد عبود",
    priority: "normal",
    status: "pending",
    source: "telegram",
  })) as Record<string, unknown>[] | null;
  const id = String((Array.isArray(saved) && saved[0]?.id) || "");
  return `انحفظت الخطة بقائمة القرارات (${id.slice(0, 8)}) وبانتظار اعتماد عبود من /kai:\n${description}`;
}

async function toolRemember(fact: string): Promise<string> {
  const content = fact.trim().slice(0, 2000);
  if (!content) return "ما في شي للحفظ.";
  await sbWrite("knowledge_vault", {
    title: content.slice(0, 90),
    content,
    category: "telegram",
  });
  return `انحفظت بذاكرة كاي: ${content.slice(0, 200)}`;
}

async function runTool(name: string, args: Record<string, unknown>): Promise<string> {
  try {
    if (name === "status") return await toolStatus();
    if (name === "site") return await toolSite(String(args.path || "/"));
    if (name === "search") return await toolSearch(String(args.query || "").slice(0, 200));
    if (name === "plan") {
      return await toolPlan(String(args.title || ""), (args.steps as string[]) || []);
    }
    if (name === "remember") return await toolRemember(String(args.fact || ""));
    return `أداة غير معروفة: ${name}`;
  } catch (e) {
    return `الأداة ${name} فشلت: ${String(e).slice(0, 160)}`;
  }
}

// ---------------- conversation ----------------

async function answer(userText: string, history: Turn[]): Promise<string> {
  const messages: Record<string, unknown>[] = [
    { role: "system", content: SYSTEM_PROMPT },
    ...history.map((t) => ({ role: t.role, content: t.content })),
    { role: "user", content: userText },
  ];

  const first = await groq(messages, 700);
  if (first.error && !first.text) {
    return `صار خلل مؤقت بعقلي (${first.error}). جرّب بعد شوي أو افتح /kai.`;
  }

  const parsed = extractJson(first.text);
  if (!parsed) return first.text.trim().slice(0, 3500);

  const toolName = String(parsed.tool || "").trim();
  const directReply = String(parsed.reply || "").trim();

  if (!toolName || toolName === "null") {
    return directReply || first.text.trim().slice(0, 3500);
  }

  const toolResult = await runTool(toolName, (parsed.args as Record<string, unknown>) || {});

  const second = await groq(
    [
      ...messages,
      { role: "assistant", content: first.text },
      {
        role: "user",
        content: `نتيجة الأداة ${toolName} (بيانات حقيقية، استعملها حرفياً ولا تزوّد عليها):\n${toolResult}\n\nاكتب الآن جوابك النهائي لعبود بلهجة سورية، ٣-٦ أسطر، بلا JSON وبلا اختلاق.`,
      },
    ],
    700,
  );
  if (second.text) return second.text.trim().slice(0, 3500);
  return `${directReply ? directReply + "\n" : ""}${toolResult}`.slice(0, 3500);
}

// ---------------- telegram api ----------------

async function tg(token: string, method: string, payload: Record<string, unknown> = {}) {
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return (await r.json().catch(() => ({}))) as Record<string, unknown>;
}

async function send(token: string, chatId: unknown, text: string) {
  return await tg(token, "sendMessage", {
    chat_id: chatId,
    text: text.slice(0, 4000),
    disable_web_page_preview: true,
  });
}

function sanitizeWebhook(info: Record<string, unknown>) {
  const result = (info.result || {}) as Record<string, unknown>;
  return {
    url: String(result.url || ""),
    pending_update_count: Number(result.pending_update_count || 0),
    last_error_date: result.last_error_date
      ? new Date(Number(result.last_error_date) * 1000).toISOString()
      : null,
    last_error_message: result.last_error_message ? String(result.last_error_message).slice(0, 300) : null,
    allowed_updates: result.allowed_updates || null,
    max_connections: result.max_connections ?? null,
  };
}

serve(async (req) => {
  const cors = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-kai-diag",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
  };
  const jsonOut = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });

  if (req.method === "OPTIONS") return new Response(null, { status: 204 });

  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  if (!token) return jsonOut({ ok: false, error: "missing TELEGRAM_BOT_TOKEN" }, 500);

  let update: Record<string, unknown> = {};
  try {
    update = await req.json();
  } catch {
    return jsonOut({ ok: true, note: "no json body" });
  }

  // ---------- Self diagnostics (for the /kai control panel) ----------
  const diag = String(update.diag || "");
  if (diag) {
    const gate = (req.headers.get("x-kai-diag") || "").trim();
    const chats = allowedChats();
    if (!gate || (chats.length && !chats.includes(gate))) {
      return jsonOut({ ok: false, error: "diag not authorized" }, 403);
    }
    const selfUrl = `${sbBase()}/functions/v1/telegram-callback`;

    if (diag === "me") {
      const me = await tg(token, "getMe");
      return jsonOut({ ok: Boolean(me.ok), self_url: selfUrl, bot: me.result || null, error: me.description || null });
    }
    if (diag === "webhook") {
      const info = await tg(token, "getWebhookInfo");
      return jsonOut({ ok: Boolean(info.ok), self_url: selfUrl, webhook: sanitizeWebhook(info) });
    }
    if (diag === "fix") {
      const set = await tg(token, "setWebhook", {
        url: selfUrl,
        allowed_updates: ["message", "callback_query"],
        drop_pending_updates: false,
      });
      const info = await tg(token, "getWebhookInfo");
      return jsonOut({
        ok: Boolean(set.ok),
        set_result: set.ok ? "webhook set to this function" : set.description,
        self_url: selfUrl,
        webhook: sanitizeWebhook(info),
      });
    }
    if (diag === "brain") {
      const q = String(update.q || "اختبار سريع: رد بكلمة وحدة تأكد إنك شغّال");
      const reply = await answer(q, []);
      return jsonOut({ ok: true, answer: reply });
    }
    if (diag === "selftest") {
      const key = "SELFTEST_PROBE";
      const steps: Record<string, unknown> = {};
      const stamp = new Date().toISOString();
      const up = await fetch(`${sbBase()}/rest/v1/app_integrations?on_conflict=key`, {
        method: "POST",
        headers: sbHeaders("resolution=merge-duplicates,return=representation"),
        body: JSON.stringify([{ key, value: stamp, updated_at: stamp }]),
        signal: AbortSignal.timeout(10_000),
      });
      steps.write = { status: up.status, body: (await up.text()).slice(0, 120) };
      const rd = await fetch(`${sbBase()}/rest/v1/app_integrations?key=eq.${key}&select=value`, {
        headers: sbHeaders(),
        signal: AbortSignal.timeout(10_000),
      });
      const readBody = await rd.text();
      steps.read = { status: rd.status, body: readBody.slice(0, 120), matches: readBody.includes(stamp) };
      const del = await fetch(`${sbBase()}/rest/v1/app_integrations?key=eq.${key}`, {
        method: "DELETE",
        headers: sbHeaders(),
        signal: AbortSignal.timeout(10_000),
      });
      steps.cleanup = { status: del.status };
      return jsonOut({
        ok: steps.write.status < 300 && steps.read.status === 200 && (steps.read as Record<string, unknown>).matches === true,
        steps,
      });
    }
    if (diag === "schema") {
      const r = await fetch(`${sbBase()}/rest/v1/`, {
        headers: { ...sbHeaders(), Accept: "application/openapi+json" },
        signal: AbortSignal.timeout(15_000),
      });
      const spec = (await r.json().catch(() => ({}))) as Record<string, unknown>;
      const defs = (spec.definitions || spec.components || {}) as Record<string, unknown>;
      const tables: Record<string, unknown> = {};
      for (const [name, def] of Object.entries(defs)) {
        const props = ((def as Record<string, unknown>)?.properties || {}) as Record<string, unknown>;
        tables[name] = Object.keys(props);
      }
      return jsonOut({ ok: r.ok, status: r.status, tables });
    }
    if (diag === "db") {
      const probes: Record<string, unknown> = {};
      const tables = ["app_integrations", "projects", "decision_queue", "knowledge_vault", "persona_rules"];
      for (const table of tables) {
        try {
          const r = await fetch(`${sbBase()}/rest/v1/${table}?select=*&limit=1`, {
            headers: sbHeaders(),
            signal: AbortSignal.timeout(10_000),
          });
          const body = (await r.text()).slice(0, 160);
          probes[table] = { status: r.status, body };
        } catch (e) {
          probes[table] = { status: 0, body: String(e).slice(0, 120) };
        }
      }
      const key = sbKey();
      return jsonOut({
        ok: true,
        key_kind: !key
          ? "missing"
          : key.startsWith("sb_secret_")
          ? "new_secret"
          : key.startsWith("sb_publishable_")
          ? "new_publishable"
          : key.startsWith("eyJ")
          ? "legacy_jwt"
          : "other",
        key_len: key.length,
        probes,
      });
    }
    if (diag === "tool") {
      const name = String(update.tool || "status");
      const result = await runTool(name, (update.args as Record<string, unknown>) || {});
      return jsonOut({ ok: true, tool: name, result });
    }
    return jsonOut({ ok: false, error: "unknown diag action" }, 400);
  }

  // ---------- A) Text message -> Kai answers ----------
  const msg = update?.message as Record<string, unknown> | undefined;
  if (msg?.text && (msg?.chat as Record<string, unknown>)?.id) {
    const chat = msg.chat as Record<string, unknown>;
    const chatId = String(chat.id);
    const chats = await authorizedChatIds();
    const authorized = chats.length === 0 || chats.includes(chatId);
    const text = String(msg.text).trim();
    const command = text.split(/\s+/)[0].toLowerCase().replace(/@\w+$/, "");

    if (command === "/start" || command === "/help") {
      await send(
        token,
        chatId,
        "هلا عبود 👋 أنا كاي — مديرك على تيليغرام.\nاكتبلي شو بدك: حالة الموقع، البايبلاينات، فكرة، أو خطة بدك ياها.\n\nفيني: أفحص الموقع والبايبلاينات، أدوّر بالويب، سجّل خطة بقائمة قراراتك، واحفظ قاعدة.\n\nأوامر: /id · /help",
      );
      return jsonOut({ ok: true, handled: "help", authorized });
    }

    if (command === "/id") {
      await send(
        token,
        chatId,
        `رقم هالشات: ${chatId}${authorized ? "\nمعتمد ✅" : "\nمو معتمد ⚠️ — ضيفه لقائمة الشاتات بلوحة /kai"}`,
      );
      return jsonOut({ ok: true, handled: "id", chat_id: chatId, authorized });
    }

    if (!authorized) {
      await send(
        token,
        chatId,
        `هالشات مو مصرّح عند كاي (رقمه ${chatId}).\nضيف هالرقم بكارت «كاي على تيليغرام» بلوحة /kai وبصير يرد عليك فوراً.`,
      );
      return jsonOut({ ok: true, handled: "unauthorized_notice", chat_id: chatId });
    }

    const history = await loadHistory(chatId);
    const reply = await answer(text, history);
    const sent = await send(token, chatId, reply);
    await saveHistory(chatId, [...history, { role: "user", content: text }, { role: "assistant", content: reply }]);
    return jsonOut({
      ok: Boolean(sent.ok),
      handled: "brain",
      send_error: sent.ok ? null : String(sent.description || "").slice(0, 200),
    });
  }

  // ---------- B) Inline button callback ----------
  const cb = update?.callback_query as Record<string, unknown> | undefined;
  if (cb) {
    const chatId = ((cb.message as Record<string, unknown>)?.chat as Record<string, unknown>)?.id;
    const [action] = String(cb.data || "").split(":");
    const popup = action === "approve" ? "✅ تم الاعتماد" : action === "reject" ? "❌ تم الرفض" : "📋 تمام";
    await tg(token, "answerCallbackQuery", { callback_query_id: cb.id, text: popup });
    if (chatId) await send(token, chatId, `${popup} — مسجّل عند كاي.`);
    return jsonOut({ ok: true, handled: "callback", action });
  }

  return jsonOut({ ok: true, handled: "ignored" });
});
