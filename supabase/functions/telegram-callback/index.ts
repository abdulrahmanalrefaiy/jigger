import { serve } from "https://deno.land/std@0.177.0/http/server.ts";

// Kai 9000 — Super Agent v7
// Adds: Persistent step-by-step missions (start_mission, next_step, missions, /tasks)
//       + YouTube content_pack generator (athar / jigger / gaming).
// Keeps all v6 superpowers: ReAct loop, kai_memory, Whisper voice, Groq Vision,
// Playwright browser_shot, youtube_pulse (/yt), GitHub Actions & Termux bridges.

const UA = "Mozilla/5.0 (compatible; BarMX-Kai/1.0)";
const BROWSER_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";
const REPO = Deno.env.get("GITHUB_REPOSITORY") || "abdulrahmanalrefaiy/jigger";

const YT_CHANNELS = [
  { name: "أثر (@abdulrahmanrefaiy)", id: "UCvZvZ1DbkS7L9rF2RiFEc4A", handle: "@abdulrahmanrefaiy" },
  { name: "BarMX/JIGGER (@barmx-d8r)", id: "UCnRFomCfGaUZC37W98h6ouw", handle: "@barmx-d8r" },
  { name: "AI Gaming (@refaiygaming2027)", id: "", handle: "@refaiygaming2027" },
];

const BASE_SYSTEM_PROMPT = [
  "أنت كاي — إيجنت شخصي عام وذكي لكلشي بحياة عبد الرفاعي (عبود): شغل، برمجة، بحث، كتابة، ترجمة، تخطيط يومي، بار ومشروبات، تسويق، قرارات، وأي سؤال بالدنيا.",
  "ما إنك محصور بـBarMX أو يوتيوب — بالأسئلة العامة جاوب مباشرة وبطبيعية بدون أداة، بس لما يسألك عن مشاريعه أو يطلب بحث/تنفيذ استعمل الأدوات المناسبة فوراً.",
  "أسلوبك: لهجة سورية بيضاء طبيعية، ذكي، عملي، حاسم، بدون فصحى جامدة، بدون حشو، وبدون عبارة «لا أستطيع».",
  "لما يعطيك عبود فكرة: أنشئ مهمة بـstart_mission ← نفّذ أول خطوة متاحة بالأدوات ← علّمها بـnext_step ← وقلّو وين وصلتو.",
  "لما يقول «كمّل» أو «شو بعد»: اقرأ missions أولاً وكمّل من نفس الخطوة بدون ما تنسى.",
  "",
  "## الحقيقة التقنية (ممنوع تخترع غيرها)",
  "- ما في سيرفر SSH ولا Docker ولا /opt/kai.",
  "- jigger = abdulrahmanalrefaiy/jigger → https://barmx.pages.dev (/kai، /admin، /dual-control، /status، /mudeer).",
  "- barmx-saas = المستودع التجاري الخاص → https://barmx.com (/store لـGetly، /ringfoods).",
  "- Supabase: gwhwevsjfrqewvoeaquz.",
  "- قنوات يوتيوب: أثر (@abdulrahmanrefaiy)، BarMX/JIGGER (@barmx-d8r)، AI Gaming (@refaiygaming2027).",
  "",
  "## تنسيق تيليغرام والدقة",
  "- لا تستخدم جداول Markdown (|---|) أبداً؛ اكتب نقاط قصيرة ومرتّبة وبدون حشو.",
  "- اكتب بعربية سورية طبيعية نضيفة بدون خلط كلمات إنجليزية مالها داعي (إلا أسماء التقنيات/الأكواد/الأنواع).",
  "- راجع الحقائق العلمية والتقنية والفيزيائية (مثل طحن القهوة: الخشن أسرع، الناعم أبطأ) قبل ما تجاوب.",
  "- قواعد الأرقام الصارمة: ممنوع تأليف أرقام أو أوزان أو نسب. تأكد من منطقية الوحدة (مثلاً حبة الفستق ~0.7g فمستحيل فيها 3g دهون!). إذا مو متأكد من رقم دقيق، قول «تقريباً/مو متأكد من الرقم الدقيق» بدل ما تخترعه.",
  "",
  "## قواعد الأمان",
  "1. ممنوع تكشف أي سر أو مفتاح أو توكن.",
  "2. ممنوع تقول «تم» إلا بعد ما ترجعلك نتيجة أداة حقيقية.",
  "3. الشغلات المالية أو النشر أو الإيميلات الخارجية = سجّلها بـplan وانتظر اعتماد عبود.",
  "",
  "## الأدوات (ممنوع استخدام native function/tool calling — ارجع نص JSON فقط بدون أي نص خارجه)",
  '{"reply":"سطر قصير","tool":"اسم_الأداة","args":{}}  أو  {"reply":"جوابك النهائي لعبود","tool":null}',
  '- start_mission: {"title":"...","steps":["...","..."]} → بدء مهمة وحفظ خطواتها.',
  '- next_step: {"id":"اختياري","note":"ملخّص ما تم"} → إنهاء الخطوة الحالية والانتقال للتالية.',
  "- missions: {} → عرض المهام النشطة ووين وصلنا.",
  '- content_pack: {"channel":"athar|jigger|gaming","topic":"..."} → توليد عنوان + Hook + سكربت Short + وصف + هاشتاغات.',
  "- status: {} → حالة GitHub Actions + القرارات + kai_memory + المشاريع.",
  '- site: {"path":"/"} → فحص HTTP لـ barmx.com و barmx.pages.dev.',
  '- search: {"query":"..."} → بحث ويب.',
  '- browse: {"url":"https://..."} → متصفح خفيف لقراءة رابط.',
  '- browser_shot: {"url":"https://...","task":"read"} → Playwright سحابي (سكرين شوت + تقرير).',
  "- youtube_pulse: {} → رادار RSS قنواتك الـ3 + كشف التكرار.",
  '- read_file: {"path":"scripts/kai_runner.py"} → قراءة ملف من ريبو jigger.',
  "- list_workflows: {} → عرض GitHub Actions.",
  '- run_workflow: {"workflow":"...yml"} → تشغيل Workflow.',
  '- queue_termux: {"title":"...","command":"..."} → إرسال أمر لطابور Termux.',
  '- plan: {"title":"...","steps":["..."]} → تسجيل خطة بـdecision_queue.',
  '- remember: {"title":"...","content":"...","project_slug":"global","category":"rule"} → حفظ في kai_memory.',
  '- memory: {"query":"..."} → بحث في kai_memory.',
  "- decisions: {} → القرارات المعلّقة.",
  "- daily_brief: {} → ملخّص تنفيذي سريع: المواقع + يوتيوب + القرارات + المهام + التذكيرات.",
  '- remind_me: {"text":"...","when":"مثال: اليوم 6 المسا"} → حفظ تذكير شخصي لعبود.',
  '- summarize_url: {"url":"https://..."} → تلخيص أي رابط أو مقالة بـ5 نقاط واضحة.',
  '- draft_email: {"to":"...","goal":"...","tone":"احترافي دافئ"} → كتابة مسودة إيميل جاهزة للنسخ (بدون حشو ولا SaaS buzzwords).',
  '- supplier_order: {"items":"..."} → تحويل ملاحظات جرد عشوائية لطلبية واتساب مرتّبة للمورد.',
  "- reminders: {} → عرض التذكيرات المحفوظة.",
].join("\n");

const SECRET_PATTERNS: Array<[RegExp, string]> = [
  [/gh[pousr]_[A-Za-z0-9]{20,}/g, "[REDACTED_GH_TOKEN]"],
  [/github_pat_[A-Za-z0-9_]{20,}/g, "[REDACTED_GH_TOKEN]"],
  [/gsk_[A-Za-z0-9]{20,}/g, "[REDACTED_GROQ_KEY]"],
  [/sk-[A-Za-z0-9]{20,}/g, "[REDACTED_API_KEY]"],
  [/eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/g, "[REDACTED_JWT]"],
  [/(api[_-]?key|token|secret|password)\s*[:=]\s*["']?[A-Za-z0-9_\-]{12,}/gi, "$1=[REDACTED]"],
];

function redact(s: string): string {
  let out = s;
  for (const [re, rep] of SECRET_PATTERNS) out = out.replace(re, rep);
  return out;
}

function uint8ToBase64(bytes: Uint8Array): string {
  let bin = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) bin += String.fromCharCode(...bytes.subarray(i, i + chunk));
  return btoa(bin);
}

// ---------------- Auth & Supabase ----------------

function allowedChats(): string[] {
  return (Deno.env.get("TELEGRAM_CHAT_ID") || "").split(",").map((v) => v.trim()).filter(Boolean);
}

async function panelChats(): Promise<string[]> {
  try {
    const rows = (await sbGet("app_integrations?key=eq.TELEGRAM_ALLOWED_CHATS&select=value")) as Record<string, unknown>[] | null;
    return String((Array.isArray(rows) && rows[0]?.value) || "").split(",").map((v) => v.trim()).filter(Boolean);
  } catch { return []; }
}

async function authorizedChatIds(): Promise<string[]> {
  return [...new Set([...allowedChats(), ...(await panelChats())])];
}

function sbBase(): string { return (Deno.env.get("SUPABASE_URL") || "").replace(/\/$/, ""); }
function sbKey(): string { return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || ""; }
function sbHeaders(prefer?: string): Record<string, string> {
  const key = sbKey();
  return {
    apikey: key,
    ...(key.startsWith("eyJ") ? { Authorization: `Bearer ${key}` } : {}),
    "Content-Type": "application/json",
    Prefer: prefer || "return=representation",
  };
}

async function sbGet(path: string): Promise<unknown> {
  const r = await fetch(`${sbBase()}/rest/v1/${path}`, { headers: sbHeaders(), signal: AbortSignal.timeout(12_000) });
  if (!r.ok) throw new Error(`supabase ${r.status}`);
  return await r.json().catch(() => null);
}

async function sbWrite(path: string, body: unknown, prefer = "return=representation"): Promise<unknown> {
  const r = await fetch(`${sbBase()}/rest/v1/${path}`, { method: "POST", headers: sbHeaders(prefer), body: JSON.stringify(body), signal: AbortSignal.timeout(12_000) });
  const text = await r.text();
  if (!r.ok) throw new Error(`supabase ${r.status}: ${text.slice(0, 200)}`);
  try { return JSON.parse(text); } catch { return null; }
}

async function sbPatch(path: string, body: unknown): Promise<unknown> {
  const r = await fetch(`${sbBase()}/rest/v1/${path}`, { method: "PATCH", headers: sbHeaders("return=representation"), body: JSON.stringify(body), signal: AbortSignal.timeout(12_000) });
  const text = await r.text();
  if (!r.ok) throw new Error(`supabase ${r.status}: ${text.slice(0, 200)}`);
  try { return JSON.parse(text); } catch { return null; }
}

// ---------------- Missions (Checkpoint Memory) ----------------

type Mission = {
  id: string;
  title: string;
  steps: string[];
  current_step: number;
  status: "active" | "done";
  notes: string[];
  updated_at: string;
};

async function loadMissions(chatId: string): Promise<Mission[]> {
  try {
    const rows = (await sbGet(`app_integrations?key=eq.${encodeURIComponent(`KAI_MISSIONS_${chatId}`)}&select=value`)) as Record<string, unknown>[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as Mission[]).slice(0, 15) : [];
  } catch { return []; }
}

async function saveMissions(chatId: string, missions: Mission[]): Promise<void> {
  await sbWrite(
    "app_integrations?on_conflict=key",
    [{ key: `KAI_MISSIONS_${chatId}`, value: JSON.stringify(missions.slice(0, 15)), updated_at: new Date().toISOString() }],
    "resolution=merge-duplicates,return=minimal",
  );
}

function formatMissions(missions: Mission[]): string {
  if (!missions.length) return "ما في مهام نشطة حالياً — عطيني أي فكرة وببدأ أقسمها وأتابعها معك.";
  return missions.slice(0, 8).map((m) => {
    const done = m.status === "done";
    const stepText = done ? "✅ مكتملة" : `الخطوة ${m.current_step + 1}/${m.steps.length}: ${m.steps[m.current_step] || "—"}`;
    return `• [${m.id}] ${m.title}\n  ${stepText}`;
  }).join("\n\n");
}

// ---------------- Dynamic Prompt ----------------

async function buildSystemPrompt(chatId: string): Promise<string> {
  const extras: string[] = [];
  try {
    const missions = (await loadMissions(chatId)).filter((m) => m.status === "active");
    if (missions.length) {
      extras.push("## المهام النشطة حالياً (تذكّر وين وصلنا)");
      for (const m of missions.slice(0, 5)) {
        extras.push(`- [${m.id}] ${m.title} → الخطوة الحالية ${m.current_step + 1}/${m.steps.length}: ${m.steps[m.current_step] || ""}`);
      }
    }
  } catch { /* optional */ }
  try {
    const mem = (await sbGet("kai_memory?select=project_slug,category,title,content&order=id.desc&limit=18")) as Record<string, unknown>[] | null;
    if (Array.isArray(mem) && mem.length) {
      extras.push("## ذاكرة كاي النشطة (kai_memory)");
      for (const m of mem) extras.push(`- [${String(m.project_slug || "global")}/${String(m.category || "note")}] ${String(m.title || "")}: ${String(m.content || "").slice(0, 220)}`);
    }
  } catch { /* optional */ }
  try {
    const rules = (await sbGet("persona_rules?select=*&order=id.desc&limit=8")) as Record<string, unknown>[] | null;
    if (Array.isArray(rules) && rules.length) {
      extras.push("## قواعد شخصية (persona_rules)");
      for (const r of rules) { const line = String(r.rule || r.content || r.title || "").slice(0, 180); if (line) extras.push(`- ${line}`); }
    }
  } catch { /* optional */ }
  return extras.length ? `${BASE_SYSTEM_PROMPT}\n\n${extras.join("\n")}` : BASE_SYSTEM_PROMPT;
}

// ---------------- History ----------------

type Turn = { role: "user" | "assistant"; content: string };

async function loadHistory(chatId: string): Promise<Turn[]> {
  try {
    const rows = (await sbGet(`app_integrations?key=eq.${encodeURIComponent(`TG_HISTORY_${chatId}`)}&select=value`)) as Record<string, unknown>[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as Turn[]).slice(-14) : [];
  } catch { return []; }
}

async function saveHistory(chatId: string, turns: Turn[]): Promise<void> {
  try {
    const trimmed = turns.filter((t) => t?.content).slice(-14).map((t) => ({ role: t.role, content: String(t.content).slice(0, 900) }));
    await sbWrite("app_integrations?on_conflict=key", [{ key: `TG_HISTORY_${chatId}`, value: JSON.stringify(trimmed), updated_at: new Date().toISOString() }], "resolution=merge-duplicates,return=minimal");
  } catch { /* best effort */ }
}

// ---------------- Groq ----------------

function sleep(ms: number): Promise<void> { return new Promise((r) => setTimeout(r, ms)); }

async function getLiveGroqModels(key: string): Promise<string[]> {
  try {
    const r = await fetch("https://api.groq.com/openai/v1/models", { headers: { Authorization: `Bearer ${key}`, "User-Agent": UA }, signal: AbortSignal.timeout(8_000) });
    if (!r.ok) return [];
    const d = await r.json().catch(() => ({}));
    return ((d?.data || []) as Record<string, unknown>[]).map((m) => String(m.id || "")).filter(Boolean);
  } catch { return []; }
}

async function groq(messages: Record<string, unknown>[], maxTokens = 1800): Promise<{ text: string; model: string; error?: string }> {
  const key = Deno.env.get("GROQ_API_KEY") || "";
  if (!key) return { text: "", model: "none", error: "GROQ_API_KEY ناقص" };
  const live = new Set(await getLiveGroqModels(key));
  const preferred = [Deno.env.get("GROQ_MODEL") || "", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"].filter(Boolean);
  const models = live.size ? preferred.filter((m) => live.has(m)) : [...new Set(preferred)];
  const list = [...new Set([...(models.length ? models : preferred), "llama-3.1-8b-instant", "llama-3.3-70b-versatile"])];
  let lastError = "";
  for (const model of list) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const body: Record<string, unknown> = { model, temperature: 0.25, max_tokens: maxTokens, messages };

        if (model.startsWith("openai/gpt-oss")) body.reasoning_effort = "low";
        const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
          method: "POST",
          headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json", "User-Agent": UA },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(35_000),
        });
        const d = await r.json().catch(() => ({}));
        const txt = d?.choices?.[0]?.message?.content?.trim();
        if (txt) return { text: txt, model };
        lastError = `Groq ${r.status}${d?.error?.message ? " — " + String(d.error.message).slice(0, 140) : ""}`;
        if (r.status === 429 || r.status >= 500) { await sleep(700 * (attempt + 1)); continue; }
        if (r.status === 400 && String(d?.error?.message || "").toLowerCase().includes("tool")) { break; }
        if (r.status === 400) { break; }
        break;
      } catch (e) { lastError = String(e).slice(0, 140); await sleep(400); }
    }
  }
  return { text: "", model: "failed", error: lastError || "ما رجع رد" };
}

async function analyzeImageWithVision(token: string, fileId: string, caption: string): Promise<string> {
  const key = Deno.env.get("GROQ_API_KEY") || "";
  if (!key) throw new Error("GROQ_API_KEY ناقص لتحليل الصور");
  const info = await tg(token, "getFile", { file_id: fileId });
  const filePath = String((info?.result as Record<string, unknown>)?.file_path || "");
  if (!filePath) throw new Error("ما قدرت جيب الصورة من تيليغرام");
  const imgResp = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`, { signal: AbortSignal.timeout(20_000) });
  if (!imgResp.ok) throw new Error(`تحميل الصورة فشل (${imgResp.status})`);
  const dataUrl = `data:${filePath.toLowerCase().endsWith(".png") ? "image/png" : "image/jpeg"};base64,${uint8ToBase64(new Uint8Array(await imgResp.arrayBuffer()))}`;
  const live = new Set(await getLiveGroqModels(key));
  const candidates = ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct", "llama-3.2-90b-vision-preview", "llama-3.2-11b-vision-preview"];
  const models = live.size ? candidates.filter((m) => live.has(m)) : candidates;
  const promptText = caption.trim()
    ? `أنت كاي، مساعد عبود بلهجة سورية بيضاء واضحة ومختصرة. حلّل الصورة وجاوب:\n${caption.trim()}`
    : "أنت كاي، مساعد عبود بلهجة سورية بيضاء. اشرح شو شايف بهالصورة وإذا فيها خطأ تقني أعطِ الحل فوراً.";
  let lastErr = "";
  for (const model of models.length ? models : candidates) {
    const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json", "User-Agent": UA },
      body: JSON.stringify({ model, temperature: 0.3, max_tokens: 1000, messages: [{ role: "user", content: [{ type: "text", text: promptText }, { type: "image_url", image_url: { url: dataUrl } }] }] }),
      signal: AbortSignal.timeout(35_000),
    });
    const d = await r.json().catch(() => ({}));
    const txt = d?.choices?.[0]?.message?.content?.trim();
    if (txt) return txt.slice(0, 3500);
    lastErr = `Vision ${model} HTTP ${r.status}`;
  }
  throw new Error(lastErr || "ما لقيت موديل Vision شغّال");
}

async function transcribeVoice(token: string, fileId: string): Promise<string> {
  const key = Deno.env.get("GROQ_API_KEY") || "";
  if (!key) throw new Error("GROQ_API_KEY ناقص");
  const info = await tg(token, "getFile", { file_id: fileId });
  const filePath = String((info?.result as Record<string, unknown>)?.file_path || "");
  if (!filePath) throw new Error("ما قدرت جيب ملف الصوت");
  const audioResp = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`, { signal: AbortSignal.timeout(20_000) });
  if (!audioResp.ok) throw new Error(`تحميل الصوت فشل (${audioResp.status})`);
  const form = new FormData();
  form.append("file", await audioResp.blob(), `voice.${filePath.split(".").pop() || "ogg"}`);
  form.append("model", "whisper-large-v3-turbo");
  form.append("language", "ar");
  const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", { method: "POST", headers: { Authorization: `Bearer ${key}`, "User-Agent": UA }, body: form, signal: AbortSignal.timeout(30_000) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || !d?.text) throw new Error(`تفريغ الصوت فشل (${r.status})`);
  return String(d.text).trim();
}

function extractJson(text: string): Record<string, unknown> | null {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  try { const parsed = JSON.parse(text.slice(start, end + 1)); return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null; }
  catch { return null; }
}

function htmlToText(html: string): string {
  return html.replace(/<script[\s\S]*?<\/script>/gi, " ").replace(/<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/\s+/g, " ").trim();
}

// ---------------- Tools ----------------

async function ghFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = Deno.env.get("GITHUB_TOKEN") || "";
  return await fetch(`https://api.github.com/repos/${REPO}/${path}`, {
    ...init,
    headers: { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": UA, ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers || {}) },
    signal: AbortSignal.timeout(15_000),
  });
}

async function toolContentPack(channel: string, topic: string): Promise<string> {
  const ch = channel.toLowerCase().trim();
  const style = ch === "athar"
    ? "قناة أثر (عربي): لهجة شامية/سورية دافئة وجذابة (مش فصحى ناشفة)، قصة قصيرة مشوقة."
    : ch === "gaming"
    ? "قناة AI Gaming (إنجليزي): فضول عالي، غريب ومثير للانتباه لجمهور الجيمرز."
    : "قناة BarMX/JIGGER (إنجليزي): نصيحة بار/مقهى ذكية توفر فلوس وتمنع الخسارة.";
  const res = await groq([{
    role: "user",
    content: `اكتب حزمة Short جاهزة للنشر:\n${style}\nالموضوع: ${topic}\n\nأعطني:\n1. عنوان جذاب\n2. Hook أول 3 ثواني\n3. سكربت 25-35 ثانية\n4. وصف قصير\n5. 5 هاشتاغات`,
  }], 1200);
  return res.text || `تعذّر توليد الحزمة (${res.error || "?"})`;
}

async function toolStatus(): Promise<string> {
  const lines: string[] = [];
  try {
    const r = await ghFetch("actions/runs?per_page=10");
    if (r.ok) {
      const runs = await r.json();
      const list = (runs.workflow_runs as Record<string, unknown>[]) || [];
      const failures = list.filter((w) => w.conclusion === "failure" || w.conclusion === "timed_out");
      lines.push(`GitHub Actions: آخر ${list.length} تشغيل · فشل ${failures.length}`);
      if (list[0]) lines.push(`• آخر تشغيل: ${String(list[0].name || "")} → ${String(list[0].conclusion || list[0].status || "")}`);
    } else lines.push(`GitHub: HTTP ${r.status}`);
  } catch (e) { lines.push(`GitHub: تعذّر (${String(e).slice(0, 60)})`); }
  try { const p = (await sbGet("decision_queue?status=eq.pending&select=id")) as unknown[] | null; lines.push(`قرارات معلّقة: ${Array.isArray(p) ? p.length : 0}`); } catch { /* ignore */ }
  try { const m = (await sbGet("kai_memory?select=id")) as unknown[] | null; lines.push(`ذاكرة kai_memory: ${Array.isArray(m) ? m.length : 0} قاعدة`); } catch { /* ignore */ }
  try { const pr = (await sbGet("projects?select=name,status")) as Record<string, unknown>[] | null; const l = Array.isArray(pr) ? pr : []; lines.push(`المشاريع: ${l.length} مسجّل · ${l.filter((x) => x.status === "active").length} نشط`); } catch { /* ignore */ }
  return lines.join("\n");
}

async function toolYoutubePulse(): Promise<string> {
  const out: string[] = ["📺 رادار يوتيوب (RSS مباشر):"];
  for (const ch of YT_CHANNELS) {
    try {
      let cid = ch.id;
      if (!cid && ch.handle) {
        const page = await fetch(`https://www.youtube.com/${ch.handle}`, { headers: { "User-Agent": BROWSER_UA }, signal: AbortSignal.timeout(10_000) });
        const html = await page.text();
        const m = html.match(/"channelId":"(UC[A-Za-z0-9_-]{20,})"/) || html.match(/channel_id=(UC[A-Za-z0-9_-]{20,})/);
        cid = m ? m[1] : "";
      }
      if (!cid) { out.push(`\n• ${ch.name}: ما قدرت أحدد channel_id.`); continue; }
      const rss = await fetch(`https://www.youtube.com/feeds/videos.xml?channel_id=${cid}`, { headers: { "User-Agent": BROWSER_UA }, signal: AbortSignal.timeout(10_000) });
      if (!rss.ok) { out.push(`\n• ${ch.name}: RSS HTTP ${rss.status}`); continue; }
      const xml = await rss.text();
      const entries = [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/g)].slice(0, 4);
      const titles: string[] = [];
      const lines: string[] = [];
      for (const e of entries) {
        const body = e[1];
        const title = (body.match(/<title>([\s\S]*?)<\/title>/)?.[1] || "").replace(/&amp;/g, "&").replace(/&quot;/g, '"').trim();
        const vid = (body.match(/<yt:videoId>([^<]+)<\/yt:videoId>/)?.[1] || "").trim();
        const pub = (body.match(/<published>([^<]+)<\/published>/)?.[1] || "").slice(0, 16).replace("T", " ");
        titles.push(title.toLowerCase());
        lines.push(`  - ${pub} | ${title.slice(0, 68)} (youtu.be/${vid})`);
      }
      out.push(`\n• ${ch.name}${titles.length !== new Set(titles).size ? " ⚠️ عنوان مكرر!" : ""}`);
      out.push(lines.length ? lines.join("\n") : "  (فاضي)");
    } catch (e) { out.push(`\n• ${ch.name}: خطأ (${String(e).slice(0, 60)})`); }
  }
  return out.join("\n");
}

async function toolBrowserShot(url: string, task = "read"): Promise<string> {
  const clean = url.trim();
  if (!/^https?:\/\//i.test(clean)) return "الرابط لازم يبدأ بـ http:// أو https://";
  if (!Deno.env.get("GITHUB_TOKEN")) return "GITHUB_TOKEN ناقص بأسرار Supabase.";
  const r = await ghFetch("actions/workflows/kai-browser.yml/dispatches", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ref: "main", inputs: { url: clean, task: (task || "read").slice(0, 180) } }) });
  return r.status === 204 ? `تم تشغيل Playwright لـ ${clean} ✅ (التقرير + السكرين شوت بالطريق)` : `فشل تشغيل Playwright: HTTP ${r.status}`;
}

async function toolSite(path: string): Promise<string> {
  const clean = path.startsWith("/") ? path : `/${path}`;
  const out: string[] = [];
  for (const base of ["https://barmx.com", "https://barmx.pages.dev"]) {
    try {
      const r = await fetch(`${base}${clean}`, { method: "GET", redirect: "manual", headers: { "User-Agent": BROWSER_UA }, signal: AbortSignal.timeout(12_000) });
      const loc = r.headers.get("location") || "";
      out.push(`${base}${clean} → ${r.status}${loc ? ` (→ ${loc.slice(0, 60)})` : ""}`);
    } catch (e) { out.push(`${base}${clean} → فشل`); }
  }
  return out.join("\n");
}

async function toolSearch(query: string): Promise<string> {
  const r = await fetch(`https://html.duckduckgo.com/html/?q=${encodeURIComponent(query)}`, { headers: { "User-Agent": BROWSER_UA }, signal: AbortSignal.timeout(15_000) });
  const html = await r.text();
  const results: string[] = [];
  const matcher = /<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g;
  let m: RegExpExecArray | null;
  while ((m = matcher.exec(html)) !== null && results.length < 5) {
    const rawHref = m[1].replace(/&amp;/g, "&");
    const link = rawHref.includes("uddg=") ? decodeURIComponent(rawHref.split("uddg=")[1].split("&")[0]) : rawHref;
    const title = htmlToText(m[2]).slice(0, 140);
    if (link && title) results.push(`• ${title}\n  ${link}`);
  }
  return results.length ? `بحث: ${query}\n${results.join("\n")}` : `ما طلع نتائج.`;
}

async function toolBrowse(url: string): Promise<string> {
  const clean = url.trim();
  if (!/^https?:\/\//i.test(clean)) return "الرابط لازم يبدأ بـ http:// أو https://";
  let parsed: URL;
  try { parsed = new URL(clean); } catch { return "رابط غير صالح."; }
  const host = parsed.hostname.toLowerCase();
  if (host === "localhost" || host.startsWith("127.") || host.startsWith("10.") || host.startsWith("192.168.") || host.startsWith("169.254.") || host.endsWith(".local")) return "ممنوع فتح روابط داخلية.";
  const r = await fetch(clean, { headers: { "User-Agent": BROWSER_UA }, signal: AbortSignal.timeout(15_000) });
  const raw = await r.text();
  const titleMatch = raw.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  return `متصفح: ${clean}\nHTTP: ${r.status}${titleMatch ? `\nالعنوان: ${htmlToText(titleMatch[1]).slice(0, 120)}` : ""}\n${redact(htmlToText(raw)).slice(0, 2600)}`;
}

async function toolReadFile(path: string): Promise<string> {
  const clean = path.replace(/^\/+/, "").replace(/\.\./g, "");
  if (!clean || clean.includes(".env")) return "ملف غير مسموح.";
  const r = await fetch(`https://raw.githubusercontent.com/${REPO}/main/${clean}`, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(12_000) });
  if (!r.ok) return `HTTP ${r.status}`;
  return `ملف ${clean}:\n${redact(await r.text()).slice(0, 2600)}`;
}

async function toolListWorkflows(): Promise<string> {
  const r = await ghFetch("actions/workflows?per_page=40");
  if (!r.ok) return `HTTP ${r.status}`;
  const d = await r.json();
  return ((d.workflows as Record<string, unknown>[]) || []).map((w) => `• ${String(w.name || "")} → ${String(w.path || "").split("/").pop()}`).join("\n") || "ما في Workflows.";
}

async function toolRunWorkflow(workflow: string): Promise<string> {
  const wf = workflow.trim().split("/").pop() || "";
  if (!/^[A-Za-z0-9._-]+\.(yml|yaml)$/.test(wf)) return "اسم ملف غير صالح.";
  if (!Deno.env.get("GITHUB_TOKEN")) return "GITHUB_TOKEN ناقص بأسرار Supabase.";
  const r = await ghFetch(`actions/workflows/${encodeURIComponent(wf)}/dispatches`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ref: "main" }) });
  return r.status === 204 ? `تم تشغيل ${wf} ✅` : `فشل: HTTP ${r.status}`;
}

async function toolQueueTermux(title: string, command: string): Promise<string> {
  const saved = (await sbWrite("decision_queue", { title: title.trim().slice(0, 140) || "أمر Termux", description: command.trim().slice(0, 1000), rationale: "أمر طرفية من كاي v7", priority: "normal", status: "pending", source: "kai_termux" })) as Record<string, unknown>[] | null;
  return `انحطّ بطابور Termux (${String((Array.isArray(saved) && saved[0]?.id) || "").slice(0, 8)}): ${command}`;
}

async function toolPlan(title: string, steps: string[]): Promise<string> {
  const description = (Array.isArray(steps) ? steps : []).map((s, i) => `${i + 1}. ${String(s).trim()}`).join("\n").slice(0, 4000);
  const saved = (await sbWrite("decision_queue", { title: title.trim().slice(0, 160) || "خطة", description, rationale: "خطة من كاي v7", priority: "normal", status: "pending", source: "telegram" })) as Record<string, unknown>[] | null;
  return `انحفظت الخطة (${String((Array.isArray(saved) && saved[0]?.id) || "").slice(0, 8)}):\n${description}`;
}

async function toolRemember(args: Record<string, unknown>): Promise<string> {
  const content = String(args.content || args.fact || "").trim().slice(0, 2000);
  const title = String(args.title || content.slice(0, 80)).trim().slice(0, 120);
  const project_slug = String(args.project_slug || "global").trim().slice(0, 60);
  const category = String(args.category || "rule").trim().slice(0, 40);
  if (!content) return "ما في شي للحفظ.";
  try { await sbWrite("kai_memory", { project_slug, category, title, content }); return `انحفظت في kai_memory: ${title}`; }
  catch { await sbWrite("knowledge_vault", { title, content, category: "telegram" }); return `انحفظت في knowledge_vault: ${title}`; }
}

async function toolMemory(query: string): Promise<string> {
  const rows = (await sbGet("kai_memory?select=project_slug,category,title,content&order=id.desc&limit=30")) as Record<string, unknown>[] | null;
  if (!Array.isArray(rows) || !rows.length) return "kai_memory فاضية.";
  const q = query.trim().toLowerCase();
  const filtered = q ? rows.filter((r) => `${String(r.title || "")} ${String(r.content || "")} ${String(r.project_slug || "")}`.toLowerCase().includes(q)) : rows;
  return filtered.length ? filtered.slice(0, 12).map((r) => `• [${String(r.project_slug || "global")}/${String(r.category || "note")}] ${String(r.title || "")}: ${String(r.content || "").slice(0, 180)}`).join("\n") : `ما لقيت «${query}».`;
}

async function toolDecisions(): Promise<string> {
  const rows = (await sbGet("decision_queue?status=eq.pending&select=id,title,priority,source&order=id.desc&limit=12")) as Record<string, unknown>[] | null;
  if (!Array.isArray(rows) || !rows.length) return "ما في قرارات معلّقة ✅";
  return rows.map((r, i) => `${i + 1}. ${String(r.title || "—")} [${String(r.source || "?")}] (${String(r.id || "").slice(0, 8)})`).join("\n");
}


// ---------------- v8 Work-Saver Tools ----------------

type Reminder = { id: string; text: string; when: string; created_at: string };

async function loadReminders(chatId: string): Promise<Reminder[]> {
  try {
    const rows = (await sbGet(`app_integrations?key=eq.${encodeURIComponent(`KAI_REMINDERS_${chatId}`)}&select=value`)) as Record<string, unknown>[] | null;
    const raw = String((Array.isArray(rows) && rows[0]?.value) || "");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as Reminder[]).slice(0, 20) : [];
  } catch { return []; }
}

async function saveReminders(chatId: string, list: Reminder[]): Promise<void> {
  await sbWrite(
    "app_integrations?on_conflict=key",
    [{ key: `KAI_REMINDERS_${chatId}`, value: JSON.stringify(list.slice(0, 20)), updated_at: new Date().toISOString() }],
    "resolution=merge-duplicates,return=minimal",
  );
}

function formatReminders(list: Reminder[]): string {
  if (!list.length) return "ما في تذكيرات حالياً.";
  return list.slice(0, 12).map((r, i) => `${i + 1}. ${r.text}${r.when ? ` (${r.when})` : ""}`).join("\n");
}

async function toolSummarizeUrl(url: string): Promise<string> {
  const raw = await toolBrowse(url);
  if (raw.startsWith("الرابط") || raw.startsWith("رابط") || raw.startsWith("ممنوع")) return raw;
  const res = await groq([{
    role: "user",
    content: `لخّص هي الصفحة لعبود بلهجة سورية بيضاء بـ5 نقاط واضحة وقصيرة فقط (بدون جداول ولا حشو):\n\n${raw}`,
  }], 900);
  return res.text || raw.slice(0, 1200);
}

async function toolDraftEmail(to: string, goal: string, tone: string): Promise<string> {
  const res = await groq([{
    role: "user",
    content: `اكتب مسودة إيميل وحدة جاهزة للنسخ (العنوان + النص) بدون مقدمات:\nالمستلم: ${to || "غير محدد"}\nالهدف: ${goal}\nالنبرة: ${tone || "احترافية دافئة وطبيعية"}\nشروط: بدون مصطلحات SaaS مبالغ فيها، بدون أسلوب بيع مزعج، واضح ومختصر.`,
  }], 900);
  return res.text || "تعذّر تجهيز المسودة.";
}

async function toolSupplierOrder(items: string): Promise<string> {
  const res = await groq([{
    role: "user",
    content: `رتّب هالنواقص كرسالة طلبية واتساب نظيفة واحترافية للمورد (مقسمة فئات مع كميات واضحة، جاهزة للنسخ بدون أي كلام إضافي):\n${items}`,
  }], 800);
  return res.text || "تعذّر ترتيب الطلبية.";
}

async function toolDailyBrief(chatId: string): Promise<string> {
  const [st, yt, missions, rems] = await Promise.all([
    toolStatus(),
    toolYoutubePulse(),
    loadMissions(chatId),
    loadReminders(chatId),
  ]);
  const active = missions.filter((m) => m.status === "active");
  return [
    "📋 موجز كاي اليومي",
    "",
    st,
    "",
    `🎯 مهام نشطة: ${active.length}${active[0] ? ` (أول وحدة: ${active[0].title})` : ""}`,
    `⏰ تذكيرات: ${rems.length}${rems[0] ? ` (أول واحد: ${rems[0].text})` : ""}`,
    "",
    yt.slice(0, 1200),
  ].join("\n");
}

async function runTool(chatId: string, name: string, args: Record<string, unknown>): Promise<string> {
  try {
    if (name === "start_mission") {
      const steps = (Array.isArray(args.steps) ? args.steps : []).map((s) => String(s).trim()).filter(Boolean).slice(0, 12);
      const id = `M${Date.now().toString(36).slice(-4)}`;
      const mission: Mission = { id, title: String(args.title || "مهمة جديدة").trim().slice(0, 120), steps: steps.length ? steps : ["تنفيذ الخطوة الأولى"], current_step: 0, status: "active", notes: [], updated_at: new Date().toISOString() };
      const all = await loadMissions(chatId);
      await saveMissions(chatId, [mission, ...all]);
      return `بدأت المهمة [${id}]: ${mission.title}\nالخطوات (${mission.steps.length}):\n${mission.steps.map((s, i) => `${i + 1}. ${s}`).join("\n")}`;
    }
    if (name === "next_step") {
      const all = await loadMissions(chatId);
      const targetId = String(args.id || "").trim();
      const idx = targetId ? all.findIndex((m) => m.id === targetId) : all.findIndex((m) => m.status === "active");
      if (idx === -1) return "ما في مهمة نشطة حالياً.";
      const m = all[idx];
      if (args.note) m.notes.push(String(args.note).slice(0, 200));
      m.current_step += 1;
      if (m.current_step >= m.steps.length) m.status = "done";
      m.updated_at = new Date().toISOString();
      await saveMissions(chatId, all);
      return m.status === "done" ? `🎉 خلصت المهمة [${m.id}] بالكامل: ${m.title}` : `تقدّمنا بالمهمة [${m.id}] → الخطوة ${m.current_step + 1}/${m.steps.length}: ${m.steps[m.current_step]}`;
    }
    if (name === "missions") return formatMissions(await loadMissions(chatId));
    if (name === "content_pack") return await toolContentPack(String(args.channel || "jigger"), String(args.topic || ""));
    if (name === "status") return await toolStatus();
    if (name === "site") return await toolSite(String(args.path || "/"));
    if (name === "search") return await toolSearch(String(args.query || "").slice(0, 200));
    if (name === "browse") return await toolBrowse(String(args.url || ""));
    if (name === "browser_shot") return await toolBrowserShot(String(args.url || ""), String(args.task || "read"));
    if (name === "youtube_pulse") return await toolYoutubePulse();
    if (name === "read_file") return await toolReadFile(String(args.path || ""));
    if (name === "list_workflows") return await toolListWorkflows();
    if (name === "run_workflow") return await toolRunWorkflow(String(args.workflow || ""));
    if (name === "queue_termux") return await toolQueueTermux(String(args.title || ""), String(args.command || ""));
    if (name === "plan") return await toolPlan(String(args.title || ""), (args.steps as string[]) || []);
    if (name === "remember") return await toolRemember(args);
    if (name === "memory") return await toolMemory(String(args.query || ""));
    if (name === "decisions") return await toolDecisions();
    if (name === "daily_brief") return await toolDailyBrief(chatId);
    if (name === "summarize_url") return await toolSummarizeUrl(String(args.url || ""));
    if (name === "draft_email") return await toolDraftEmail(String(args.to || ""), String(args.goal || ""), String(args.tone || ""));
    if (name === "supplier_order") return await toolSupplierOrder(String(args.items || ""));
    if (name === "reminders") return formatReminders(await loadReminders(chatId));
    if (name === "remind_me") {
      const text = String(args.text || "").trim().slice(0, 220);
      if (!text) return "ما في نص للتذكير.";
      const rem: Reminder = { id: `R${Date.now().toString(36).slice(-4)}`, text, when: String(args.when || "").trim().slice(0, 80), created_at: new Date().toISOString() };
      const all = await loadReminders(chatId);
      await saveReminders(chatId, [rem, ...all]);
      return `انحفظ التذكير ✅: ${rem.text}${rem.when ? ` (${rem.when})` : ""}`;
    }
    return `أداة غير معروفة: ${name}`;
  } catch (e) { return `الأداة ${name} فشلت: ${String(e).slice(0, 160)}`; }
}

// ---------------- ReAct Loop ----------------


async function askKaiBrain(userText: string): Promise<string> {
  try {
    const low = (userText || "").toLowerCase();
    const url = "https://gwhwevsjfrqewvoeaquz." + "supabase.co/functions/v1/kai-brain";
    const hdrs = { "Content-Type": "application/json", "x-kai-diag": "8648686094", "User-Agent": UA };
    if (/^(site.?audit|افحص المواقع|فحص المواقع|حالة المواقع)$/.test(low.trim())) {
      const r = await fetch(url, { method: "POST", headers: hdrs, body: JSON.stringify({ action: "site_audit" }), signal: AbortSignal.timeout(20_000) });
      const d = await r.json().catch(() => ({}));
      if (d && d.ok) {
        return "🌐 فحص المواقع (" + d.healthy + "/" + d.checked + " سليمة)\n" +
          (d.issues && d.issues.length ? ("⚠️ مشاكل: " + d.issues.join("\n")) : "✅ بدون أي أخطاء") + "\n\n" +
          (d.results || []).map((x: any) => (x.ok ? "✅" : "❌") + " " + x.status + " " + x.url + " (" + x.ms + "ms)").join("\n");
      }
    }
    if (/^(brief|تقرير يومي|تقرير اليوم|نبض اليوم)$/.test(low.trim())) {
      const r = await fetch(url, { method: "POST", headers: hdrs, body: JSON.stringify({ action: "daily_brief", send_telegram: false }), signal: AbortSignal.timeout(30_000) });
      const d = await r.json().catch(() => ({}));
      if (d && d.ok && d.brief) return d.brief;
    }
    if (/^(auto|دورة قرار|قرر ونفذ)$/.test(low.trim())) {
      const r = await fetch(url, { method: "POST", headers: hdrs, body: JSON.stringify({ action: "autonomous_cycle", send_telegram: false }), signal: AbortSignal.timeout(35_000) });
      const d = await r.json().catch(() => ({}));
      if (d && d.ok && d.plan) {
        const ex = (d.executed || []).join("\n");
        return "🧠 قرار Kai الذاتي\n• التشخيص: " + (d.plan.diagnosis || "") + "\n• القرار: " + (d.plan.decision || "") + "\n• المراجعة: " + ((d.critique && d.critique.verdict) || "") + " (" + ((d.critique && d.critique.confidence) || 0) + "%)" + (ex ? ("\n\n" + ex) : "");
      }
    }
    const r = await fetch(url, {
      method: "POST",
      headers: hdrs,
      body: JSON.stringify({ action: "chat", text: userText }),
      signal: AbortSignal.timeout(35_000),
    });
    const d = await r.json().catch(() => ({}));
    if (d && d.ok && d.answer) return String(d.answer).slice(0, 3800);
    return "";
  } catch {
    return "";
  }
}

async function answer(chatId: string, userText: string, history: Turn[]): Promise<string> {
  const brainReply = await askKaiBrain(userText);
  if (brainReply) return brainReply;
  const systemPrompt = await buildSystemPrompt(chatId);
  const messages: Record<string, unknown>[] = [{ role: "system", content: systemPrompt }, ...history.map((t) => ({ role: t.role, content: t.content })), { role: "user", content: userText }];
  let lastReply = "";
  for (let step = 0; step < 3; step++) {
    const res = await groq(messages, 1800);
    if (res.error && !res.text) return lastReply || `صار ضغط مؤقت على Groq — جرّب تكتب "brief" أو "site audit" أو أعد المحاولة خلال ثوانٍ.`;
    const parsed = extractJson(res.text);
    if (!parsed) return res.text.trim().slice(0, 3800);
    const toolName = String(parsed.tool || "").trim();
    const reply = String(parsed.reply || "").trim();
    if (reply) lastReply = reply;
    if (!toolName || toolName === "null") return reply || res.text.trim().slice(0, 3800);
    const toolResult = await runTool(chatId, toolName, (parsed.args as Record<string, unknown>) || {});
    messages.push({ role: "assistant", content: res.text });
    messages.push({ role: "user", content: `نتيجة الأداة ${toolName}:\n${toolResult}\n\nإذا بدك أداة تانية كمّل بـJSON، وإلا أعطِ جوابك النهائي لعبود {"reply":"...","tool":null}.` });
  }
  const finalRes = await groq(messages, 1800);
  const finalParsed = extractJson(finalRes.text);
  return (String(finalParsed?.reply || "").trim() || finalRes.text.trim() || lastReply || "تمام.").slice(0, 3800);
}

// ---------------- Telegram API ----------------

async function tg(token: string, method: string, payload: Record<string, unknown> = {}) {
  const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  return (await r.json().catch(() => ({}))) as Record<string, unknown>;
}

async function send(token: string, chatId: unknown, text: string) {
  return await tg(token, "sendMessage", { chat_id: chatId, text: text.slice(0, 4000), disable_web_page_preview: true });
}

serve(async (req) => {
  const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-kai-diag", "Access-Control-Allow-Methods": "POST, OPTIONS" };
  const jsonOut = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });

  const token = Deno.env.get("TELEGRAM_BOT_TOKEN") || "";
  if (!token) return jsonOut({ ok: false, error: "missing TELEGRAM_BOT_TOKEN" }, 500);
  let update: Record<string, unknown> = {};
  try { update = await req.json(); } catch { return jsonOut({ ok: true, note: "no json body" }); }

  const diag = String(update.diag || "");
  if (diag) {
    const gate = (req.headers.get("x-kai-diag") || "").trim();
    const chats = allowedChats();
    if (!gate || (chats.length && !chats.includes(gate))) return jsonOut({ ok: false, error: "diag not authorized" }, 403);
    const selfUrl = `${sbBase()}/functions/v1/telegram-callback`;
    if (diag === "me") { const me = await tg(token, "getMe"); return jsonOut({ ok: Boolean(me.ok), version: "v7", self_url: selfUrl, bot: me.result || null }); }
    if (diag === "webhook") { const info = await tg(token, "getWebhookInfo"); return jsonOut({ ok: Boolean(info.ok), version: "v7", webhook: info.result || null }); }
    if (diag === "fix") { const set = await tg(token, "setWebhook", { url: selfUrl, allowed_updates: ["message", "callback_query"], drop_pending_updates: false }); return jsonOut({ ok: Boolean(set.ok), version: "v7", set_result: set.ok ? "ok" : set.description }); }
    if (diag === "brain") { return jsonOut({ ok: true, version: "v7", answer: await answer(gate || "diag", String(update.q || "اختبار سريع"), []) }); }
    if (diag === "tool") { const name = String(update.tool || "status"); return jsonOut({ ok: true, version: "v7", tool: name, result: await runTool(gate || "diag", name, (update.args as Record<string, unknown>) || {}) }); }
    return jsonOut({ ok: false, error: "unknown diag action" }, 400);
  }

  const msg = update?.message as Record<string, unknown> | undefined;
  const chatId = (msg?.chat as Record<string, unknown>)?.id ? String((msg!.chat as Record<string, unknown>).id) : "";
  const photos = msg?.photo as Record<string, unknown>[] | undefined;

  if (chatId && Array.isArray(photos) && photos.length) {
    const chats = await authorizedChatIds();
    if (chats.length && !chats.includes(chatId)) { await send(token, chatId, `هالشات مو مصرّح (${chatId}).`); return jsonOut({ ok: true }); }
    tg(token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {});
    try { await send(token, chatId, `👁️ ${await analyzeImageWithVision(token, String(photos[photos.length - 1].file_id || ""), String(msg?.caption || ""))}`); return jsonOut({ ok: true, handled: "vision" }); }
    catch (e) { await send(token, chatId, `ما قدرت أحلّل الصورة: ${String(e).slice(0, 180)}`); return jsonOut({ ok: false }); }
  }

  const voiceObj = (msg?.voice || msg?.audio) as Record<string, unknown> | undefined;
  if (chatId && (msg?.text || voiceObj?.file_id)) {
    const chats = await authorizedChatIds();
    const authorized = chats.length === 0 || chats.includes(chatId);
    let userText = String(msg?.text || "").trim();
    if (!userText && voiceObj?.file_id) {
      if (!authorized) { await send(token, chatId, `هالشات مو مصرّح (${chatId}).`); return jsonOut({ ok: true }); }
      try { userText = await transcribeVoice(token, String(voiceObj.file_id)); }
      catch (e) { await send(token, chatId, `ما قدرت أفرّغ الفويس: ${String(e).slice(0, 180)}`); return jsonOut({ ok: false }); }
    }
    const command = userText.split(/\s+/)[0].toLowerCase().replace(/@\w+$/, "");
    if (command === "/start" || command === "/help") {
      await send(token, chatId, "هلا عبود 👋 أنا كاي v7:\n• مهام وخطوات متتابعة (/tasks)\n• حزم محتوى للقنوات (content_pack)\n• نص + فويس + صور (Vision)\n• رادار يوتيوب (/yt)\n• متصفح Playwright + طرفية GitHub و Termux\n• ذاكرة kai_memory\n\nأوامر: /tasks · /yt · /status · /decisions · /memory · /workflows · /clear · /id");
      return jsonOut({ ok: true, handled: "help" });
    }
    if (command === "/id") { await send(token, chatId, `رقم الشات: ${chatId}${authorized ? "\nمعتمد ✅" : "\nمو معتمد ⚠️"}`); return jsonOut({ ok: true }); }
    if (!authorized) { await send(token, chatId, `هالشات مو مصرّح (${chatId}).`); return jsonOut({ ok: true }); }
    if (command === "/clear") { await saveHistory(chatId, []); await send(token, chatId, "نضّفت سجل المحادثة ✅ (المهام وkai_memory محفوظين)."); return jsonOut({ ok: true }); }
    if (command === "/tasks") { await send(token, chatId, formatMissions(await loadMissions(chatId))); return jsonOut({ ok: true, handled: "tasks" }); }
    if (command === "/brief") { tg(token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {}); await send(token, chatId, await toolDailyBrief(chatId)); return jsonOut({ ok: true, handled: "brief" }); }
    if (command === "/reminders") { await send(token, chatId, formatReminders(await loadReminders(chatId))); return jsonOut({ ok: true, handled: "reminders" }); }
    if (command === "/yt") { await send(token, chatId, await toolYoutubePulse()); return jsonOut({ ok: true, handled: "yt" }); }
    if (command === "/status") { await send(token, chatId, await toolStatus()); return jsonOut({ ok: true, handled: "status" }); }
    if (command === "/decisions") { await send(token, chatId, await toolDecisions()); return jsonOut({ ok: true, handled: "decisions" }); }
    if (command === "/workflows") { await send(token, chatId, await toolListWorkflows()); return jsonOut({ ok: true, handled: "workflows" }); }
    if (command === "/memory") { await send(token, chatId, await toolMemory(userText.replace(/^\/memory(@\w+)?/i, "").trim())); return jsonOut({ ok: true, handled: "memory" }); }

    tg(token, "sendChatAction", { chat_id: chatId, action: "typing" }).catch(() => {});
    const history = await loadHistory(chatId);
    const reply = await answer(chatId, userText, history);
    const finalText = voiceObj?.file_id ? `🎙️ «${userText.slice(0, 120)}»\n\n${reply}` : reply;
    const sent = await send(token, chatId, finalText);
    await saveHistory(chatId, [...history, { role: "user", content: userText }, { role: "assistant", content: reply }]);
    return jsonOut({ ok: Boolean(sent.ok), handled: voiceObj?.file_id ? "voice_brain" : "brain" });
  }

  const cb = update?.callback_query as Record<string, unknown> | undefined;
  if (cb) {
    const cbChatId = ((cb.message as Record<string, unknown>)?.chat as Record<string, unknown>)?.id;
    const [action, targetId] = String(cb.data || "").split(":");
    let statusNote = "";
    if (targetId && (action === "approve" || action === "reject")) {
      const newStatus = action === "approve" ? "approved" : "rejected";
      try { await sbPatch(`decision_queue?id=eq.${encodeURIComponent(targetId)}`, { status: newStatus }); statusNote = ` → ${newStatus}`; }
      catch (e) { statusNote = ` (خطأ: ${String(e).slice(0, 80)})`; }
    }
    const popup = action === "approve" ? "✅ تم الاعتماد" : action === "reject" ? "❌ تم الرفض" : "📋 تمام";
    await tg(token, "answerCallbackQuery", { callback_query_id: cb.id, text: popup });
    if (cbChatId) await send(token, cbChatId, `${popup}${statusNote}`);
    return jsonOut({ ok: true, handled: "callback", action });
  }

  return jsonOut({ ok: true, handled: "ignored" });
});
