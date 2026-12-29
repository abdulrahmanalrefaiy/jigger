const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-cron-secret",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const adminEmails = new Set(
  (Deno.env.get("ADMIN_EMAILS") || "abedrefaiy5@gmail.com,abedrefaiy63627@gmail.com")
    .split(",")
    .map((email) => email.trim().toLowerCase())
    .filter(Boolean),
);

type JsonRecord = Record<string, unknown>;

const BROWSER_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";

function jsonResponse(body: JsonRecord, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

function requiredEnv(name: string): string {
  const value = Deno.env.get(name);
  if (!value) throw new Error(`Missing required environment variable: ${name}`);
  return value;
}

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

const SECRET_PATTERNS: Array<[RegExp, string]> = [
  [/gh[pousr]_[A-Za-z0-9]{20,}/g, "[REDACTED_GITHUB_TOKEN]"],
  [/github_pat_[A-Za-z0-9_]{20,}/g, "[REDACTED_GITHUB_TOKEN]"],
  [/sk-[A-Za-z0-9]{20,}/g, "[REDACTED_API_KEY]"],
  [/eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/g, "[REDACTED_JWT]"],
  [/xox[baprs]-[A-Za-z0-9-]{10,}/g, "[REDACTED_SLACK_TOKEN]"],
  [/AKIA[0-9A-Z]{16}/g, "[REDACTED_AWS_KEY]"],
  [/(api[_-]?key|token|secret|password)\s*[:=]\s*["']?[A-Za-z0-9_\-]{12,}/gi, "$1=[REDACTED]"],
];

function redactSecrets(value: string): string {
  let out = value;
  for (const [pattern, replacement] of SECRET_PATTERNS) out = out.replace(pattern, replacement);
  return out;
}

function htmlToText(html: string): string {
  return redactSecrets(
    html
      .replace(/<script[\s\S]*?<\/script>/gi, " ")
      .replace(/<style[\s\S]*?<\/style>/gi, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/&nbsp;/g, " ")
      .replace(/&amp;/g, "&")
      .replace(/&quot;/g, '"')
      .replace(/\s+/g, " ")
      .trim(),
  );
}

async function responseJson(response: Response): Promise<JsonRecord> {
  const body = await response.text();
  if (!body) return {};
  try {
    return JSON.parse(body) as JsonRecord;
  } catch {
    return { message: body.slice(0, 500) };
  }
}

async function supabaseRequest(
  tablePath: string,
  init: RequestInit = {},
): Promise<unknown> {
  const baseUrl = requiredEnv("SUPABASE_URL").replace(/\/$/, "");
  const serviceKey = requiredEnv("SUPABASE_SERVICE_ROLE_KEY");
  const headers = new Headers({
    apikey: serviceKey,
    Authorization: `Bearer ${serviceKey}`,
    "Content-Type": "application/json",
    Prefer: "return=representation",
  });
  new Headers(init.headers).forEach((value, key) => headers.set(key, value));
  const response = await fetch(`${baseUrl}/rest/v1/${tablePath}`, {
    ...init,
    headers,
  });
  const body = await response.text();
  if (!response.ok) {
    throw new Error(`Supabase request failed (${response.status}): ${body.slice(0, 500)}`);
  }
  if (!body) return null;
  try {
    return JSON.parse(body);
  } catch {
    throw new Error("Supabase returned invalid JSON");
  }
}

async function requireAdmin(request: Request): Promise<JsonRecord> {
  const authorization = request.headers.get("authorization") || "";
  const token = authorization.match(/^Bearer\s+(.+)$/i)?.[1];
  if (!token) throw new Error("Admin authentication required");

  const baseUrl = requiredEnv("SUPABASE_URL").replace(/\/$/, "");
  const authKey = Deno.env.get("SUPABASE_ANON_KEY") || requiredEnv("SUPABASE_SERVICE_ROLE_KEY");
  const response = await fetch(`${baseUrl}/auth/v1/user`, {
    headers: { apikey: authKey, Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error("Invalid or expired admin JWT");

  const user = await responseJson(response);
  const email = String(user.email || "").toLowerCase();
  if (!email || !adminEmails.has(email)) throw new Error("Admin access denied");
  return user;
}

async function requireCronOrAdmin(request: Request): Promise<void> {
  const configuredSecret = Deno.env.get("CRON_SECRET");
  const suppliedSecret = request.headers.get("x-cron-secret") || "";
  if (configuredSecret && suppliedSecret && suppliedSecret === configuredSecret) return;
  await requireAdmin(request);
}

async function fetchGitHub(path: string): Promise<JsonRecord> {
  const repository = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";
  const token = Deno.env.get("GITHUB_TOKEN");
  const response = await fetch(`https://api.github.com/repos/${repository}/${path}`, {
    headers: {
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  const body = await responseJson(response);
  if (!response.ok) {
    throw new Error(`GitHub request failed (${response.status}): ${String(body.message || "unknown error")}`);
  }
  return body;
}

async function readOperationalContext(): Promise<{
  rules: JsonRecord[];
  knowledge: JsonRecord[];
  workflow_catalog: JsonRecord[];
  workflows: JsonRecord[];
  ledger: JsonRecord[];
  decisions: JsonRecord[];
}> {
  const [rules, knowledge, workflowList, workflowRuns, ledger, decisions] = await Promise.all([
    supabaseRequest("persona_rules?select=*&order=created_at.desc&limit=100"),
    supabaseRequest("knowledge_vault?select=*&order=created_at.desc&limit=30"),
    fetchGitHub("actions/workflows?per_page=100"),
    fetchGitHub("actions/runs?per_page=30"),
    supabaseRequest("production_ledger?select=*&order=id.desc&limit=30"),
    supabaseRequest("decision_queue?select=*&order=created_at.desc&limit=100"),
  ]);
  const workflowCatalog = (workflowList.workflows as JsonRecord[]) || [];
  const workflowsById = new Map(workflowCatalog.map((workflow) => [String(workflow.id), workflow]));
  const workflows = ((workflowRuns.workflow_runs as JsonRecord[]) || []).map((run) => ({
    ...run,
    workflow_name: workflowsById.get(String(run.workflow_id))?.name || run.name || "Workflow",
  }));
  return {
    rules: Array.isArray(rules) ? rules as JsonRecord[] : [],
    knowledge: Array.isArray(knowledge) ? knowledge as JsonRecord[] : [],
    workflow_catalog: workflowCatalog,
    workflows,
    ledger: Array.isArray(ledger) ? ledger as JsonRecord[] : [],
    decisions: Array.isArray(decisions) ? decisions as JsonRecord[] : [],
  };
}

async function postJson(
  url: string,
  headers: Record<string, string>,
  body: JsonRecord,
): Promise<JsonRecord> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(45_000),
  });
  const data = await responseJson(response);
  if (!response.ok) {
    throw new Error(`Provider request failed (${response.status}): ${String(data.error || data.message || "unknown error")}`);
  }
  return data;
}

async function generateText(systemPrompt: string, userPrompt: string): Promise<{
  text: string;
  provider: string;
}> {
  const failures: string[] = [];
  const geminiKey = Deno.env.get("GEMINI_API_KEY");
  if (geminiKey) {
    for (const model of ["gemini-2.5-flash", "gemini-2.0-flash"]) {
      try {
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(geminiKey)}`;
        const result = await postJson(url, {}, {
          systemInstruction: { parts: [{ text: systemPrompt }] },
          contents: [{ role: "user", parts: [{ text: userPrompt }] }],
          generationConfig: { temperature: 0.4, maxOutputTokens: 1800 },
        });
        const candidates = result.candidates as JsonRecord[] | undefined;
        const content = candidates?.[0]?.content as JsonRecord | undefined;
        const parts = content?.parts as JsonRecord[] | undefined;
        const text = parts?.map((part) => String(part.text || "")).join("").trim();
        if (text) return { text, provider: `Gemini (${model})` };
        throw new Error("Gemini returned no text");
      } catch (error) {
        failures.push(`Gemini ${model}: ${errorText(error)}`);
      }
    }
  }

  const groqKey = Deno.env.get("GROQ_API_KEY");
  if (groqKey) {
    try {
      const result = await postJson("https://api.groq.com/openai/v1/chat/completions", {
        Authorization: `Bearer ${groqKey}`,
        "User-Agent": "Mozilla/5.0 (compatible; BarMX-Kai/1.0)",
      }, {
        model: Deno.env.get("GROQ_MODEL") || "openai/gpt-oss-120b",
        temperature: 0.4,
        max_tokens: 600,
        messages: [
          { role: "system", content: systemPrompt.slice(0, 12000) },
          { role: "user", content: userPrompt.slice(0, 3500) },
        ],
      });
      const choices = result.choices as JsonRecord[] | undefined;
      const message = choices?.[0]?.message as JsonRecord | undefined;
      const text = String(message?.content || "").trim();
      if (text) return { text, provider: "Groq" };
      throw new Error("Groq returned no text");
    } catch (error) {
      failures.push(`Groq: ${errorText(error)}`);
    }
  }

  const openRouterKey = Deno.env.get("OPENROUTER_API_KEY");
  if (openRouterKey) {
    try {
      const result = await postJson("https://openrouter.ai/api/v1/chat/completions", {
        Authorization: `Bearer ${openRouterKey}`,
        "HTTP-Referer": "https://barmx.com",
        "X-Title": "BarMX Autonomous Brain",
      }, {
        model: Deno.env.get("OPENROUTER_MODEL") || "meta-llama/llama-3.3-70b-instruct:free",
        temperature: 0.4,
        max_tokens: 600,
        messages: [
          { role: "system", content: systemPrompt.slice(0, 12000) },
          { role: "user", content: userPrompt.slice(0, 3500) },
        ],
      });
      const choices = result.choices as JsonRecord[] | undefined;
      const message = choices?.[0]?.message as JsonRecord | undefined;
      const text = String(message?.content || "").trim();
      if (text) return { text, provider: "OpenRouter free" };
      throw new Error("OpenRouter returned no text");
    } catch (error) {
      failures.push(`OpenRouter: ${errorText(error)}`);
    }
  }

  if (!geminiKey && !groqKey && !openRouterKey) {
    throw new Error("Configure GEMINI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY");
  }
  throw new Error(`All configured AI providers failed: ${failures.join(" | ")}`);
}

function parseDecisionSuggestions(text: string): JsonRecord[] {
  const normalized = text.replace(/```(?:json)?/gi, "").replace(/```/g, "").trim();
  let parsed: unknown = null;
  const start = normalized.indexOf("[");
  const end = normalized.lastIndexOf("]");
  if (start >= 0 && end > start) {
    try { parsed = JSON.parse(normalized.slice(start, end + 1)); } catch { parsed = null; }
  }
  if (!Array.isArray(parsed)) {
    const oStart = normalized.indexOf("{");
    const oEnd = normalized.lastIndexOf("}");
    if (oStart >= 0 && oEnd > oStart) {
      try {
        const obj = JSON.parse(normalized.slice(oStart, oEnd + 1)) as JsonRecord;
        if (Array.isArray(obj.decisions)) parsed = obj.decisions;
        else if (obj.title && obj.description) parsed = [obj];
      } catch { parsed = null; }
    }
  }
  if (!Array.isArray(parsed)) {
    console.warn("AI response lacked valid JSON decision array; returning empty list.");
    return [];
  }
  return parsed.slice(0, 3).map((item) => {
    if (!item || typeof item !== "object") throw new Error("AI returned an invalid decision");
    const decision = item as JsonRecord;
    const title = String(decision.title || "").trim();
    const description = String(decision.description || "").trim();
    if (!title || !description) throw new Error("AI decisions require a title and description");
    return {
      title: title.slice(0, 180),
      rationale: `${description}\n\n${String(decision.rationale || "")}`.trim().slice(0, 3000),
      priority: ["low", "normal", "high"].includes(String(decision.priority))
        ? String(decision.priority)
        : "normal",
      status: "pending",
      source: "autonomous_cycle",
    };
  });
}

async function notifyTelegram(text: string): Promise<void> {
  const baseUrl = requiredEnv("SUPABASE_URL").replace(/\/$/, "");
  const key = requiredEnv("SUPABASE_SERVICE_ROLE_KEY");
  const response = await fetch(`${baseUrl}/functions/v1/notify-telegram`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      apikey: key,
      Authorization: `Bearer ${key}`,
    },
    body: JSON.stringify({ text }),
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) {
    throw new Error(`Telegram notification failed (${response.status}): ${(await response.text()).slice(0, 300)}`);
  }
}

// ---------- Telegram control (Kai on Telegram) ----------
const TELEGRAM_CALLBACK_URL = `${(Deno.env.get("SUPABASE_URL") || "").replace(/\/$/, "")}/functions/v1/telegram-callback`;

function telegramChats(): string[] {
  return (Deno.env.get("TELEGRAM_CHAT_ID") || "")
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

async function telegramApi(method: string, payload: JsonRecord = {}): Promise<JsonRecord> {
  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  if (!token) throw new Error("TELEGRAM_BOT_TOKEN غير محفوظ في Supabase Secrets");
  const response = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(15_000),
  });
  const body = await responseJson(response);
  if (!body.ok) {
    throw new Error(`Telegram ${method} failed (${response.status}): ${String(body.description || "unknown")}`);
  }
  return body;
}

async function readPanelChats(): Promise<string[]> {
  const rows = (await supabaseRequest(
    "app_integrations?key=eq.TELEGRAM_ALLOWED_CHATS&select=value",
  )) as JsonRecord[] | null;
  const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
  return raw.split(",").map((v) => v.trim()).filter(Boolean);
}

async function writePanelChats(chats: string[]): Promise<string[]> {
  const unique = [...new Set(chats.map((c) => c.trim()).filter(Boolean))];
  await supabaseRequest("app_integrations?on_conflict=key", {
    method: "POST",
    headers: { Prefer: "resolution=merge-duplicates,return=representation" },
    body: JSON.stringify([
      { key: "TELEGRAM_ALLOWED_CHATS", value: unique.join(","), updated_at: new Date().toISOString() },
    ]),
  });
  return unique;
}

async function telegramHealth(): Promise<JsonRecord> {
  const envChats = telegramChats();
  const panel = await readPanelChats().catch(() => []);
  const chats = [...new Set([...envChats, ...panel])];
  const result: JsonRecord = {
    ok: true,
    expected_webhook: TELEGRAM_CALLBACK_URL,
    authorized_chats: chats.map((c) => (c.length > 4 ? `…${c.slice(-4)}` : c)),
    authorized_chat_ids: chats,
    authorized_chat_count: chats.length,
    env_chat_count: envChats.length,
    panel_chat_count: panel.length,
    token_saved: Boolean(Deno.env.get("TELEGRAM_BOT_TOKEN")),
    groq_key_saved: Boolean(Deno.env.get("GROQ_API_KEY")),
    groq_model: Deno.env.get("GROQ_MODEL") || "openai/gpt-oss-120b",
  };

  try {
    const me = await telegramApi("getMe");
    const bot = (me.result || {}) as JsonRecord;
    result.bot_username = bot.username ? `@${bot.username}` : "";
    result.bot_name = String(bot.first_name || "");
  } catch (error) {
    result.bot_username = "";
    result.bot_error = errorText(error);
  }

  try {
    const info = await telegramApi("getWebhookInfo");
    const hook = (info.result || {}) as JsonRecord;
    const url = String(hook.url || "");
    result.webhook_url = url;
    result.webhook_ok = url === TELEGRAM_CALLBACK_URL;
    result.pending_update_count = Number(hook.pending_update_count || 0);
    result.last_error_message = hook.last_error_message ? String(hook.last_error_message).slice(0, 300) : null;
    result.last_error_date = hook.last_error_date
      ? new Date(Number(hook.last_error_date) * 1000).toISOString()
      : null;
    if (!url) result.webhook_problem = "ما في webhook مسجّل — تيليغرام ما بيبعت رسائل كاي للدالة أصلاً.";
    else if (!result.webhook_ok) result.webhook_problem = `الـwebhook مسجّل على رابط غلط: ${url}`;
  } catch (error) {
    result.webhook_ok = false;
    result.webhook_problem = errorText(error);
  }

  result.ok = Boolean(result.webhook_ok && result.bot_username);
  return result;
}

async function runAutonomousCycle(): Promise<JsonRecord> {
  const context = await readOperationalContext();
  const failedWorkflows = context.workflows.filter((workflow) =>
    workflow.conclusion === "failure" || workflow.conclusion === "timed_out"
  );
  const notificationErrors: string[] = [];
  if (failedWorkflows.length) {
    const failed = failedWorkflows.slice(0, 8)
      .map((workflow) => `• ${workflow.workflow_name}: ${workflow.conclusion} — ${workflow.html_url}`)
      .join("\n");
    try {
      await notifyTelegram(`⚠️ فشل تشغيل GitHub Actions:\n${failed}`);
    } catch (error) {
      notificationErrors.push(errorText(error));
    }
  }
  const systemPrompt = [
    "أنت كاي 9000 — المدير والمستشار التقني والتشغيلي الذكي لعبد الرفاعي (عبود).",
    "احكي في title وdescription وrationale بلهجة سورية بيضاء واضحة، مختصرة، وعملية (بدون فصحى جامدة، بدون حشو، وبدون عبارة «لا أستطيع» — دائماً أعطِ الحل العملي أو الخطوة التنفيذية الجاهزة).",
    "تصرّف بعقلية مهندس خبير مثل Base44: اقرأ الـrecent_workflows والـproduction_ledger والـknowledge بدقة، التقط الأخطاء الحقيقية (فشل runs، تأخير cron، تكرار عناوين، ضعف مشاهدات، مشاكل ربط)، واقترح حلول محددة بالاسم والسبب والنتيجة.",
    "خريطة المشاريع: 1) barmx-saas (barmx.com) تجاري للبيع وصفر أسرار، 2) jigger (barmx.pages.dev) كاي والأتمتة، 3) ثلاث قنوات يوتيوب: أثر (@abdulrahmanrefaiy)، BarMX/JIGGER (@barmx-d8r)، AI Gaming (@refaiygaming2027)، 4) متجر Getly Zero Capital (/store)، 5) Ring Foods (/ringfoods).",
    "مبادئ العمل: صفر رأس مال (ربح وتوفير وأول عملاء بأسرع طريق)، صوت شامي/سوري-لبناني ناعم بدون فصحى قاسية، منع صور الغابات في اللاتيه آرت بفلتر tags، منع تكرار العناوين بـ topic_hash، Groq دائماً مع User-Agent وموديل شغّال، وحماية الأسرار خارج المتصفح.",
    "لا تكشف أبداً أي مفتاح API أو سر، ولا تكرر قراراً معلقاً بنفس المعنى.",
    "Return ONLY a valid JSON array with 1 to 3 sharp, concrete, actionable objects, each having: title, description, rationale, and priority (low|normal|high).",
  ].join("\n");
  const userPrompt = JSON.stringify({
    task: "Review the current workflows and production ledger. Propose 1-3 useful decisions requiring the owner's approval.",
    persona_rules: context.rules
      .filter((rule) => rule.enabled !== false && rule.active !== false)
      .map((rule) => rule.rule || rule.rule_text)
      .filter(Boolean),
    knowledge: context.knowledge.map((item) => ({
      title: item.title,
      content: String(item.content || "").slice(0, 2000),
      category: item.category,
    })),
    github_workflows: context.workflow_catalog.map((workflow) => ({
      name: workflow.name,
      path: workflow.path,
      state: workflow.state,
      url: workflow.html_url,
    })),
    recent_workflows: context.workflows.slice(0, 30).map((workflow) => ({
      name: workflow.workflow_name,
      status: workflow.status,
      conclusion: workflow.conclusion,
      url: workflow.html_url,
      updated_at: workflow.updated_at,
    })),
    production_ledger: context.ledger.slice(0, 30),
  });
  const generated = await generateText(systemPrompt, userPrompt);
  const suggestions = parseDecisionSuggestions(generated.text);
  if (suggestions.length === 0) return { ok: true, skipped: true, reason: "no_decisions", decisions: [], failed_workflows: failedWorkflows };
  const inserted = await supabaseRequest("decision_queue", {
    method: "POST",
    headers: { Prefer: "return=representation" },
    body: JSON.stringify(suggestions),
  }) as JsonRecord[] | null;

  try {
    await notifyTelegram(`هلا عبود 👋 كاي خلّص فحص الشغل وجهّزلك ${suggestions.length} خطوة/قرار جاهز بلوحة /kai — فوت شوفهم لما تفضى.`);
  } catch (error) {
    notificationErrors.push(errorText(error));
  }
  if (notificationErrors.length) {
    console.error("Autonomous cycle notification error:", notificationErrors.join(" | "));
  }
  return {
    ok: true,
    provider_used: generated.provider,
    decisions: inserted || [],
    failed_workflows: failedWorkflows,
    notification_errors: notificationErrors,
  };
}

async function handleAction(request: Request, body: JsonRecord): Promise<JsonRecord> {
  const action = String(body.action || "");
  if (action === "run_autonomous_cycle") {
    await requireCronOrAdmin(request);
    return await runAutonomousCycle();
  }

  await requireAdmin(request);

  if (action === "get_brain_state" || action === "status") {
    const context = await readOperationalContext();
    return action === "status"
      ? { ok: true, workflows: context.workflows, ledger: context.ledger }
      : { ok: true, ...context };
  }

  if (action === "save_rule") {
    const rule = String(body.rule || "").trim();
    if (!rule) throw new Error("rule is required");
    // The live persona_rules table has both the legacy shape (rule_text / active / department)
    // and the panel shape (rule / enabled). Write both so either reader stays correct.
    const ruleText = rule.slice(0, 2000);
    const record: JsonRecord = {
      rule: ruleText,
      rule_text: ruleText,
      department: String(body.department || "general").slice(0, 60),
    };
    const id = body.id ? String(body.id) : "";
    if (body.enabled !== undefined) {
      record.enabled = Boolean(body.enabled);
      record.active = Boolean(body.enabled);
    }
    if (body.source !== undefined || !id) {
      record.source = String(body.source || "user").slice(0, 40);
    }
    if (id) record.updated_at = new Date().toISOString();
    const saved = id
      ? await supabaseRequest(`persona_rules?id=eq.${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify(record),
      })
      : await supabaseRequest("persona_rules", {
        method: "POST",
        body: JSON.stringify(record),
      });
    return { ok: true, rule: saved };
  }

  if (action === "toggle_rule") {
    const id = String(body.id || "");
    if (!id || typeof body.enabled !== "boolean") {
      throw new Error("id and boolean enabled are required");
    }
    const saved = await supabaseRequest(`persona_rules?id=eq.${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ enabled: body.enabled, active: body.enabled }),
    });
    return { ok: true, rule: saved };
  }

  if (action === "save_knowledge") {
    const title = String(body.title || "").trim();
    const content = String(body.content || "").trim();
    if (!title || !content) throw new Error("title and content are required");
    const saved = await supabaseRequest("knowledge_vault", {
      method: "POST",
      body: JSON.stringify({
        title: title.slice(0, 180),
        content: content.slice(0, 20_000),
        category: String(body.category || "general").slice(0, 80),
      }),
    });
    return { ok: true, knowledge: saved };
  }

  if (action === "delete_knowledge") {
    const id = String(body.id || "");
    if (!id) throw new Error("id is required");
    const deleted = await supabaseRequest(`knowledge_vault?id=eq.${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
    return { ok: true, knowledge: deleted };
  }

  if (action === "resolve_decision") {
    const id = String(body.id || "");
    const resolution = String(body.resolution || "");
    const note = String(body.note || "").trim();
    if (!id || !["approved", "rejected", "modified"].includes(resolution)) {
      throw new Error("id and a valid resolution are required");
    }
    if ((resolution === "rejected" || resolution === "modified") && !note) {
      throw new Error("A note is required when rejecting or modifying a decision");
    }
    const update: JsonRecord = {
      status: resolution,
      resolution_note: note.slice(0, 4000),
      resolved_at: new Date().toISOString(),
    };
    if (resolution === "modified") {
      const updatedTitle = String(body.updated_title || "").trim();
      const updatedDescription = String(body.updated_description || "").trim();
      if (updatedTitle) update.title = updatedTitle.slice(0, 180);
      if (updatedDescription) update.description = updatedDescription.slice(0, 4000);
    }
    const saved = await supabaseRequest(`decision_queue?id=eq.${encodeURIComponent(id)}&status=eq.pending`, {
      method: "PATCH",
      body: JSON.stringify(update),
    });
    if (!Array.isArray(saved) || saved.length !== 1) {
      throw new Error("Decision not found or already resolved");
    }
    let learnedRule: unknown = null;
    if (resolution === "rejected" || resolution === "modified") {
      const decision = Array.isArray(saved) ? saved[0] as JsonRecord : {};
      const learned = `عند مراجعة «${String(decision.title || "القرارات المقترحة").slice(0, 160)}»، ${note}`;
      learnedRule = await supabaseRequest("persona_rules", {
        method: "POST",
        body: JSON.stringify({ rule: learned.slice(0, 2000), enabled: true, source: "learned" }),
      });
    }
    return { ok: true, decision: saved, learned_rule: learnedRule };
  }

  
  const readIntegration = async (k: string, envFallback?: string): Promise<string> => {
    const fromEnv = envFallback ? (Deno.env.get(envFallback) || "") : "";
    if (fromEnv) return fromEnv;
    try {
      const rows = (await supabaseRequest(
        `app_integrations?key=eq.${encodeURIComponent(k)}&select=value`,
      )) as JsonRecord[] | null;
      return String((Array.isArray(rows) && rows[0]?.value) || "");
    } catch {
      return "";
    }
  };

  if (action === "get_integrations") {
    const rows = (await supabaseRequest("app_integrations?select=key,updated_at")) as JsonRecord[] | null;
    const map: Record<string, string> = {};
    for (const row of rows || []) {
      map[String(row.key)] = String(row.updated_at || "");
    }
    const cfSet = Boolean(Deno.env.get("CF_API_TOKEN") || map["CF_API_TOKEN"]);
    const ghSet = Boolean(Deno.env.get("GH_TOKEN") || Deno.env.get("GITHUB_TOKEN") || map["GH_TOKEN"]);
    return jsonResponse({
      cf_token_saved: cfSet,
      gh_token_saved: ghSet,
      cf_account_id: (await readIntegration("CF_ACCOUNT_ID", "CF_ACCOUNT_ID")) || "09a4324bba731015c6b0a634a8af754c",
      cf_project: (await readIntegration("CF_PAGES_PROJECT", "CF_PAGES_PROJECT")) || "barmx",
      updated: map,
    });
  }

  if (action === "save_integration") {
    const allowed = ["CF_API_TOKEN", "CF_ACCOUNT_ID", "CF_PAGES_PROJECT", "GH_TOKEN"];
    const entries: Array<{ key: string; value: string; updated_at: string }> = [];
    const now = new Date().toISOString();
    for (const k of allowed) {
      const v = String((body as Record<string, unknown>)[k] || "").trim();
      if (v) entries.push({ key: k, value: v, updated_at: now });
    }
    if (!entries.length) {
      return jsonResponse({ ok: false, error: "لا توجد قيم جديدة للحفظ." }, 400);
    }
    await supabaseRequest("app_integrations?on_conflict=key", {
      method: "POST",
      headers: { Prefer: "resolution=merge-duplicates,return=representation" },
      body: JSON.stringify(entries),
    });
    return jsonResponse({ ok: true, saved_keys: entries.map((e) => e.key) });
  }

  if (action === "telegram_chats") {
    return {
      ok: true,
      env_chats: telegramChats(),
      panel_chats: await readPanelChats(),
    };
  }

  if (action === "telegram_add_chat") {
    const chatId = String(body.chat_id || "").replace(/[^0-9-]/g, "");
    if (!chatId || !/^-?\d{5,20}$/.test(chatId)) {
      throw new Error("رقم الشات غير صالح — ابعت /id للبوت وانسخ الرقم.");
    }
    const chats = await writePanelChats([...(await readPanelChats()), chatId]);
    return { ok: true, env_chats: telegramChats(), panel_chats: chats, note: "الشات صار معتمد فوراً." };
  }

  if (action === "telegram_remove_chat") {
    const chatId = String(body.chat_id || "").trim();
    const chats = await writePanelChats((await readPanelChats()).filter((c) => c !== chatId));
    return { ok: true, env_chats: telegramChats(), panel_chats: chats };
  }

  if (action === "telegram_history") {
    const chatId = String(body.chat_id || telegramChats()[0] || "").trim();
    if (!chatId) throw new Error("ما في شات معتمد.");
    const rows = (await supabaseRequest(
      `app_integrations?key=eq.${encodeURIComponent(`TG_HISTORY_${chatId}`)}&select=value,updated_at`,
    )) as JsonRecord[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    let turns: JsonRecord[] = [];
    try {
      const parsed = raw ? JSON.parse(raw) : [];
      turns = Array.isArray(parsed) ? parsed : [];
    } catch {
      turns = [];
    }
    return {
      ok: true,
      chat_id: chatId,
      updated_at: (Array.isArray(rows) && rows[0]?.updated_at) || null,
      count: turns.length,
      turns,
    };
  }

  if (action === "telegram_forget") {
    const chatId = String(body.chat_id || telegramChats()[0] || "").trim();
    if (!chatId) throw new Error("ما في شات معتمد.");
    await supabaseRequest(
      `app_integrations?key=eq.${encodeURIComponent(`TG_HISTORY_${chatId}`)}`,
      { method: "DELETE" },
    );
    return { ok: true, cleared: chatId };
  }

  if (action === "telegram_status") {
    return await telegramHealth();
  }

  if (action === "telegram_repair") {
    await telegramApi("setWebhook", {
      url: TELEGRAM_CALLBACK_URL,
      allowed_updates: ["message", "callback_query"],
      drop_pending_updates: false,
    });
    return { ok: true, repaired: true, ...(await telegramHealth()) };
  }

  if (action === "telegram_test") {
    const chats = telegramChats();
    if (!chats.length) throw new Error("ما في TELEGRAM_CHAT_ID محفوظ — أضف رقم شاتك أولاً.");
    const sent = await telegramApi("sendMessage", {
      chat_id: chats[0],
      text: "🔔 اختبار من لوحة كاي — الربط شغّال. اكتبلي أي شي وبردّ عليك.",
      disable_web_page_preview: true,
    });
    const messageId = Number(((sent.result || {}) as JsonRecord).message_id || 0);
    return { ok: true, sent_to: `…${chats[0].slice(-4)}`, message_id: messageId };
  }

  if (action === "cf_status") {
    const accId = (await readIntegration("CF_ACCOUNT_ID", "CF_ACCOUNT_ID")) || "09a4324bba731015c6b0a634a8af754c";
    const project = (await readIntegration("CF_PAGES_PROJECT", "CF_PAGES_PROJECT")) || "barmx";
    const token = await readIntegration("CF_API_TOKEN", "CF_API_TOKEN");
    if (!token) throw new Error("CF_API_TOKEN غير محفوظ بعد — أضفه من مركز الربط في كاي.");
    const r = await fetch(
      `https://api.cloudflare.com/client/v4/accounts/${accId}/pages/projects/${project}/deployments?env=production&per_page=5&page=1`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!r.ok) throw new Error(`Cloudflare status failed (${r.status})`);
    const j = await r.json();
    const list = (Array.isArray(j?.result) ? j.result : []).map((d: Record<string, unknown>) => ({
      id: String(d.id || "").slice(0, 8),
      status: String((d.latest_stage as Record<string, unknown>)?.status || "unknown"),
      stage: String((d.latest_stage as Record<string, unknown>)?.name || ""),
      url: String(d.url || ""),
      commit: String(((d.deployment_trigger as Record<string, unknown>)?.metadata as Record<string, unknown>)?.commit_hash || "").slice(0, 7),
      message: String(((d.deployment_trigger as Record<string, unknown>)?.metadata as Record<string, unknown>)?.commit_message || "").slice(0, 80),
      created_on: String(d.created_on || ""),
    }));
    return { ok: true, project, deployments: list };
  }

  if (action === "gh_runs") {
    const repository = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";
    const token = requiredEnv("GITHUB_TOKEN");
    const r = await fetch(
      `https://api.github.com/repos/${repository}/actions/runs?per_page=15`,
      {
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${token}`,
          "X-GitHub-Api-Version": "2022-11-28",
        },
      },
    );
    if (!r.ok) throw new Error(`GitHub runs failed (${r.status})`);
    const j = await r.json();
    const runs = (Array.isArray(j?.workflow_runs) ? j.workflow_runs : []).map((w: Record<string, unknown>) => ({
      id: w.id,
      name: String(w.name || ""),
      status: String(w.status || ""),
      conclusion: String(w.conclusion || ""),
      url: String(w.html_url || ""),
      created_at: String(w.created_at || ""),
    }));
    return { ok: true, repository, runs };
  }

  if (action === "gh_alerts") {
    const repository = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";
    const token = requiredEnv("GITHUB_TOKEN");
    const r = await fetch(
      `https://api.github.com/repos/${repository}/issues?state=open&labels=kai-alert&per_page=15`,
      {
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${token}`,
          "X-GitHub-Api-Version": "2022-11-28",
        },
      },
    );
    if (!r.ok) throw new Error(`GitHub alerts failed (${r.status})`);
    const j = await r.json();
    const alerts = (Array.isArray(j) ? j : []).map((i: Record<string, unknown>) => ({
      number: i.number,
      title: String(i.title || ""),
      url: String(i.html_url || ""),
      created_at: String(i.created_at || ""),
    }));
    return { ok: true, alerts };
  }

  if (action === "dispatch_workflow") {
    const workflow = String(body.workflow || "");
    if (!/^[\w.-]+\.ya?ml$/i.test(workflow)) throw new Error("Invalid workflow file name");
    const repository = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";
    const token = requiredEnv("GITHUB_TOKEN");
    const response = await fetch(
      `https://api.github.com/repos/${repository}/actions/workflows/${encodeURIComponent(workflow)}/dispatches`,
      {
        method: "POST",
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${token}`,
          "X-GitHub-Api-Version": "2022-11-28",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: Deno.env.get("GITHUB_REF") || "main", ...(body.inputs && typeof body.inputs === "object" ? { inputs: body.inputs } : {}) }),
      },
    );
    if (!response.ok) {
      throw new Error(`Workflow dispatch failed (${response.status}): ${(await response.text()).slice(0, 500)}`);
    }
    return { ok: true };
  }

  if (body.command) {
    const context = await readOperationalContext();
    const history = Array.isArray(body.history) ? body.history.slice(-12) : [];
    const generated = await generateText(
      "أنت كاي 9000 — المدير التنفيذي والمستشار الشخصي لعبد الرفاعي (BarMX / JIGGER، متجر Zero Capital على Getly، قنوات أثر والغيمينغ وBarMX، ومشاريع مستقلة). لديك خبرة عميقة بالأدوات المجانية ($0): GitHub Actions، Cloudflare Pages، Supabase، FFmpeg، Blender Python، FluidSynth، Edge TTS، n8n، وتنسيق السوشيال ميديا (YouTube، TikTok، X، Facebook، Instagram). خطّط ونفّذ بدقة، اقترح خطوات عملية واضحة بأرقام حقيقية، وأنهِ كل مهمة بملخص ما تم تنفيذه وما ينتظر اعتماد المستخدم. إذا طلب المستخدم فتح رابط أو البحث أو التصفح في المتصفح المشترك، أضف في آخر سطر: BROWSER_ACTION: {\"url\":\"...\",\"goal\":\"...\",\"actions\":[]} فقط.",
      JSON.stringify({
        command: String(body.command).slice(0, 12_000),
        conversation: history,
        rules: context.rules.filter((rule) => rule.enabled !== false).map((rule) => rule.rule),
        recent_workflows: context.workflows.slice(0, 10),
        production_ledger: context.ledger.slice(0, 10),
      }),
    );
    return { ok: true, reply: generated.text, provider_used: generated.provider, session_id: body.session_id || crypto.randomUUID() };
  }

  if (action === "list_users") {
    const supaUrl = requiredEnv("SUPABASE_URL").replace(/\/$/, "");
    const srvKey = requiredEnv("SUPABASE_SERVICE_ROLE_KEY");
    const r = await fetch(`${supaUrl}/auth/v1/admin/users?page=1&per_page=100`, {
      headers: { apikey: srvKey, Authorization: `Bearer ${srvKey}` },
    });
    if (!r.ok) {
      throw new Error(`Failed to load users: HTTP ${r.status}`);
    }
    const data = await r.json();
    const rawUsers = Array.isArray(data?.users) ? data.users : [];
    const users = rawUsers.map((u: Record<string, unknown>) => ({
      email: String(u.email || ""),
      provider: String(((u.app_metadata as Record<string, unknown>)?.provider) || "email"),
      created_at: String(u.created_at || ""),
      last_sign_in_at: String(u.last_sign_in_at || ""),
    }));
    return { count: users.length, users };
  }

  if (action === "list_projects") {
    const status = String(body.status || "").trim();
    const query = status
      ? `projects?select=*&status=eq.${encodeURIComponent(status)}&order=created_at.asc`
      : "projects?select=*&order=created_at.asc";
    const projects = (await supabaseRequest(query)) as JsonRecord[] | null;
    return { count: (projects || []).length, projects: projects || [] };
  }

  if (action === "save_project") {
    const name = String(body.name || "").trim();
    if (!name) throw new Error("Project name is required");
    const rawSlug = String(body.slug || name).trim().toLowerCase();
    const slug =
      rawSlug.replace(/[^a-z0-9\u0600-\u06FF]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) ||
      `project-${Date.now()}`;
    const status = String(body.status || "active").trim();
    const record: JsonRecord = {
      name,
      slug,
      repo: body.repo ? String(body.repo).trim() : null,
      url: body.url ? String(body.url).trim() : null,
      monetization: body.monetization ? String(body.monetization).trim() : null,
      status: ["active", "paused", "archived"].includes(status) ? status : "active",
      next_milestone: body.next_milestone ? String(body.next_milestone).trim() : null,
      notes: body.notes ? String(body.notes).trim() : null,
      connected_workflows: Array.isArray(body.connected_workflows)
        ? (body.connected_workflows as unknown[]).map((item) => String(item))
        : [],
    };
    const id = String(body.id || "").trim();
    if (id) {
      const updated = (await supabaseRequest(`projects?id=eq.${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify(record),
      })) as JsonRecord[] | null;
      return { ok: true, project: updated?.[0] ?? null };
    }
    const created = (await supabaseRequest("projects", {
      method: "POST",
      body: JSON.stringify(record),
    })) as JsonRecord[] | null;
    return { ok: true, project: created?.[0] ?? null };
  }

  if (action === "set_project_status") {
    const id = String(body.id || "").trim();
    const status = String(body.status || "").trim();
    if (!id) throw new Error("Project id is required");
    if (!["active", "paused", "archived"].includes(status)) {
      throw new Error("Invalid status: use active, paused or archived");
    }
    const updated = (await supabaseRequest(`projects?id=eq.${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    })) as JsonRecord[] | null;
    return { ok: true, project: updated?.[0] ?? null };
  }

  if (action === "web_search") {
    const query = String(body.query || "").trim();
    if (!query) throw new Error("query is required");
    const target = `https://html.duckduckgo.com/html/?q=${encodeURIComponent(query)}`;
    const response = await fetch(target, {
      headers: {
        "User-Agent": BROWSER_UA,
        "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
      },
      signal: AbortSignal.timeout(15000),
    });
    const html = await response.text();
    const results: JsonRecord[] = [];
    const matcher = /<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g;
    let match: RegExpExecArray | null;
    while ((match = matcher.exec(html)) !== null && results.length < 8) {
      const rawHref = match[1].replace(/&amp;/g, "&");
      const link = rawHref.includes("uddg=")
        ? decodeURIComponent(rawHref.split("uddg=")[1].split("&")[0])
        : rawHref;
      const title = htmlToText(match[2]).slice(0, 200);
      if (link && title) results.push({ title, url: link });
    }
    return {
      query,
      checked_at: new Date().toISOString(),
      http_status: response.status,
      count: results.length,
      results,
      note: results.length ? undefined : "No parsed results; treat as unverified and fetch the source directly.",
    };
  }

  if (action === "fetch_url") {
    const target = String(body.url || "").trim();
    if (!/^https?:\/\//i.test(target)) throw new Error("url must start with http:// or https://");
    const response = await fetch(target, {
      headers: { "User-Agent": BROWSER_UA, Accept: "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8" },
      redirect: "follow",
      signal: AbortSignal.timeout(20000),
    });
    const raw = await response.text();
    return {
      requested_url: target,
      final_url: response.url,
      status: response.status,
      content_type: response.headers.get("content-type") || "",
      checked_at: new Date().toISOString(),
      text: htmlToText(raw).slice(0, 8000),
    };
  }

  if (action === "list_applications") {
    const status = String(body.status || "").trim();
    const query = status
      ? `applications_queue?select=*&status=eq.${encodeURIComponent(status)}&order=created_at.desc`
      : "applications_queue?select=*&order=created_at.desc";
    const items = (await supabaseRequest(query)) as JsonRecord[];
    return { count: (items || []).length, items: items || [] };
  }

  if (action === "save_application") {
    const title = String(body.title || "").trim();
    if (!title) throw new Error("title is required");
    const kinds = ["opportunity", "application", "troubleshooting"];
    const record: JsonRecord = {
      title,
      kind: kinds.includes(String(body.kind)) ? String(body.kind) : "opportunity",
      source_url: body.source_url ? String(body.source_url).trim() : null,
      checked_at: body.checked_at ? String(body.checked_at) : new Date().toISOString(),
      eligibility: body.eligibility ? String(body.eligibility).slice(0, 2000) : null,
      payout: body.payout ? String(body.payout).slice(0, 500) : null,
      deadline: body.deadline ? String(body.deadline).slice(0, 10) : null,
      risk_notes: body.risk_notes ? String(body.risk_notes).slice(0, 2000) : null,
      packet: typeof body.packet === "object" && body.packet !== null ? body.packet : {},
    };
    const id = String(body.id || "").trim();
    if (id) {
      const updated = (await supabaseRequest(`applications_queue?id=eq.${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify(record),
      })) as JsonRecord[];
      return { ok: true, item: updated?.[0] ?? null };
    }
    const created = (await supabaseRequest("applications_queue", {
      method: "POST",
      body: JSON.stringify(record),
    })) as JsonRecord[];
    return { ok: true, item: created?.[0] ?? null };
  }

  if (action === "set_application_status") {
    const id = String(body.id || "").trim();
    const status = String(body.status || "").trim();
    const allowed = ["draft", "ready", "approved", "submitted", "rejected", "archived"];
    if (!id) throw new Error("id is required");
    if (!allowed.includes(status)) throw new Error("Invalid status");
    if (status === "submitted" && body.approved !== true) {
      throw new Error("اعتماد required: pass approved=true only after Abed approves the submission");
    }
    const updated = (await supabaseRequest(`applications_queue?id=eq.${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    })) as JsonRecord[];
    return { ok: true, item: updated?.[0] ?? null };
  }

  throw new Error(`Unknown action: ${action || "(missing)"}`);
}

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }
  if (request.method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405);

  try {
    const body = await request.json() as JsonRecord;
    return jsonResponse(await handleAction(request, body));
  } catch (error) {
    const message = errorText(error);
    const status = /Admin authentication required|Admin access denied|Invalid or expired admin JWT/i.test(message)
      ? 401
      : / is required| are required|must be|Unknown action|Invalid workflow|already resolved/i.test(message)
      ? 400
      : 500;
    console.error("command-center error:", message);
    return jsonResponse({ ok: false, error: message }, status);
  }
});
