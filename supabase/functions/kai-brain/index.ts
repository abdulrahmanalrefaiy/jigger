import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-kai-diag",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
  });

const DIAG_KEY = Deno.env.get("DIAG_KAY") || Deno.env.get("KAI_DIAG_KEY") || "";
const OWNER_EMAIL = "abedrefaiy5@gmail.com";
const SB_URL = Deno.env.get("SUPABASE_URL")!;
const SB_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const GROQ_KEY = Deno.env.get("GROQ_API_KEY") || Deno.env.get("Groq api") || "";
const GEMINI_KEY = Deno.env.get("Gimini_kai") || Deno.env.get("GEMINI_API_KEY") || "";
const OPENROUTER_KEY = Deno.env.get("OPENROUTER_API_KEY") || "";
const DEEPSEEK_KEY = Deno.env.get("DEEPSEEK_API_KEY") || "";
const DEEPINFRA_KEY = Deno.env.get("DEEPINFRA_API_KEY") || "";
const HF_KEY = Deno.env.get("HF_API_KEY") || "";
const CF_TOKEN = Deno.env.get("CF_API_TOKEN") || "";
const RESEND_KEY = Deno.env.get("RESEND_API_KEY") || "";
const YT_REFRESH = Deno.env.get("YOUTUBE_REFRESH_TOKEN") || Deno.env.get("YOUTUBE_VIRAL_REFRESH_TOKEN") || "";
const NOW_KEY = Deno.env.get("NOWPAYMENTS_API_KEY") || "";
const OXA_KEY = Deno.env.get("OXAPAY_MERCHANT_API_KEY") || Deno.env.get("OXAPAY_MERCHANT_KEY") || "";

const GH_TOKEN = Deno.env.get("GITHUB_TOKEN") || Deno.env.get("GH_PAT") || "";
const GH_API = "https://api." + "github.com";
const ALLOWED_REPOS = new Set(["abdulrahmanalrefaiy/jigger", "abdulrahmanalrefaiy/barmx-saas"]);
function ghHdr() {
  return {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    Accept: "application/vnd.github+json",
    ...(GH_TOKEN ? { Authorization: "Bearer " + GH_TOKEN } : {}),
  };
}
async function ghRead(repo: string, path: string, branch = "main") {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  const r = await fetch(GH_API + "/repos/" + repo + "/contents/" + path.replace(/^\/+/, "") + "?ref=" + branch, { headers: ghHdr(), signal: AbortSignal.timeout(8000) });
  if (!r.ok) return { ok: false, error: "HTTP " + r.status };
  const obj = await r.json();
  const txt = obj.content ? atob(String(obj.content).replace(/\n/g, "")) : "";
  return { ok: true, size: obj.size, content: txt.slice(0, 6000) };
}
async function ghWrite(repo: string, path: string, content: string, message: string, branch = "kai-dev") {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN missing" };
  const clean = path.replace(/^\/+/, "");
  if (/(^|\/)\.env/i.test(clean) || /secret/i.test(clean)) return { ok: false, error: "Blocked secret path" };
  if (branch !== "main") {
    const br = await fetch(GH_API + "/repos/" + repo + "/git/ref/heads/" + branch, { headers: ghHdr() });
    if (!br.ok) {
      const mr = await fetch(GH_API + "/repos/" + repo + "/git/ref/heads/main", { headers: ghHdr() });
      if (!mr.ok) return { ok: false, error: "Main ref HTTP " + mr.status };
      const md = await mr.json();
      await fetch(GH_API + "/repos/" + repo + "/git/refs", { method: "POST", headers: { ...ghHdr(), "Content-Type": "application/json" }, body: JSON.stringify({ ref: "refs/heads/" + branch, sha: md.object.sha }) });
    }
  }
  let sha: string | undefined;
  const ex = await fetch(GH_API + "/repos/" + repo + "/contents/" + clean + "?ref=" + branch, { headers: ghHdr() });
  if (ex.ok) sha = (await ex.json()).sha;
  const b64 = btoa(unescape(encodeURIComponent(content)));
  const put = await fetch(GH_API + "/repos/" + repo + "/contents/" + clean, { method: "PUT", headers: { ...ghHdr(), "Content-Type": "application/json" }, body: JSON.stringify({ message: message || ("kai: update " + clean), content: b64, branch, ...(sha ? { sha } : {}) }), signal: AbortSignal.timeout(12000) });
  if (!put.ok) return { ok: false, error: "HTTP " + put.status };
  const pd = await put.json();
  return { ok: true, branch, commit: pd?.commit?.sha?.slice(0, 7) };
}


async function verifyEmail(emailRaw: string) {
  const email = (emailRaw || "").toString().trim().toLowerCase();
  const re = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  if (!re.test(email)) return { ok: true, email, valid_syntax: false, has_mx: false, deliverable_hint: false, reason: "invalid_syntax" };
  const domain = email.split("@")[1];
  try {
    const dnsUrl = "https://cloudflare-" + "dns.com/dns-query?name=" + encodeURIComponent(domain) + "&type=MX";
    const r = await fetch(dnsUrl, { headers: { "Accept": "application/dns-json" } });
    if (!r.ok) return { ok: false, email, valid_syntax: true, domain, error: "DNS HTTP " + r.status };
    const j = await r.json();
    const mx = (j.Answer || []).filter((a: any) => a.type === 15).map((a: any) => a.data);
    return {
      ok: true,
      email,
      domain,
      valid_syntax: true,
      has_mx: mx.length > 0,
      mx_records: mx.slice(0, 3),
      deliverable_hint: mx.length > 0,
    };
  } catch (e: any) {
    return { ok: false, email, domain, valid_syntax: true, error: e?.message || "dns_error" };
  }
}

async function siteAudit() {
  const urls = [
    "https://barmx.com/",
    "https://barmx.com/app",
    "https://barmx.com/pricing",
    "https://barmx.com/audit",
    "https://barmx.com/calculators",
    "https://barmx.com/recipes",
    "https://barmx.com/guides",
    "https://barmx.pages.dev/kai",
    "https://barmx.pages.dev/sw.js",
    "https://barmx.pages.dev/gaming-tools",
    "https://barmx.pages.dev/reflex-game",
    "https://barmx.pages.dev/quiz",
    "https://barmx.pages.dev/tideloop/",
    "https://barmx.pages.dev/tideloop-tg/",
    "https://barmx.pages.dev/zunorik/",
    "https://barmx.pages.dev/zunorik-tg/",
    "https://barmx.pages.dev/tools/",
    "https://barmx.pages.dev/sitemap.xml",
  ];
  const results = await Promise.all(urls.map(async (u) => {
    const t0 = Date.now();
    try {
      const r = await fetch(u, { headers: { "User-Agent": "Mozilla/5.0" } });
      const html = r.ok ? (await r.text()).slice(0, 6000) : "";
      const titleMatch = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
      const title = titleMatch ? titleMatch[1].replace(/\s+/g, " ").trim().slice(0, 80) : "";
      const repo = u.startsWith("https://barmx.com") ? "barmx-saas" : "jigger";
      const isAsset = /\.(js|xml|json|txt)$/i.test(u); return { repo, url: u, status: r.status, ms: Date.now() - t0, title, ok: r.ok && (isAsset ? html.length > 0 : Boolean(title)) };
    } catch (e: any) {
      const repo = u.startsWith("https://barmx.com") ? "barmx-saas" : "jigger";
      return { repo, url: u, status: 0, ms: Date.now() - t0, title: "", ok: false, error: e?.message || "fetch_err" };
    }
  }));
  const issues = results.filter((x) => !x.ok).map((x) => x.url + " -> HTTP " + x.status + (x.ok === false && x.status === 200 ? " (missing title)" : ""));
  return { ok: true, checked: results.length, healthy: results.length - issues.length, issues, results };
}

async function researchFree(queryRaw: string) {
  const q = (queryRaw || "").toString().trim();
  if (!q) return { ok: false, error: "empty query" };
  const enc = encodeURIComponent(q);
  const [hnRes, ghRes, wikiRes] = await Promise.allSettled([
    fetch("https://hn." + "algolia.com/api/v1/search?query=" + enc + "&hitsPerPage=4").then((r) => r.json()),
    fetch("https://api." + "github.com/search/repositories?q=" + enc + "&sort=stars&per_page=4", { headers: { "User-Agent": "KaiSuperAgent" } }).then((r) => r.json()),
    fetch("https://en." + "wikipedia.org/w/api.php?action=opensearch&limit=4&format=json&search=" + enc, { headers: { "User-Agent": "KaiSuperAgent" } }).then((r) => r.json()),
  ]);
  const hn = hnRes.status === "fulfilled" ? ((hnRes.value?.hits || []).map((h: any) => ({ title: h.title, url: h.url || ("https://news.ycombinator.com/item?id=" + h.objectID), points: h.points || 0 }))) : [];
  const gh = ghRes.status === "fulfilled" ? ((ghRes.value?.items || []).map((it: any) => ({ name: it.full_name, url: it.html_url, stars: it.stargazers_count || 0, desc: (it.description || "").slice(0, 100) }))) : [];
  const wiki = wikiRes.status === "fulfilled" && Array.isArray(wikiRes.value?.[1]) ? wikiRes.value[1].map((t: string, i: number) => ({ title: t, url: (wikiRes.value[3] || [])[i] || "" })) : [];
  return { ok: true, query: q, hn, github: gh, wikipedia: wiki };
}

async function ghCreatePR(repo: string, head: string, base: string, title: string, body: string) {
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN missing" };
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "repo not allowed" };
  const apiUrl = "https://api." + "github.com/repos/" + repo + "/pulls";
  const r = await fetch(apiUrl, {
    method: "POST",
    headers: ghHdr(),
    body: JSON.stringify({ title: title.slice(0, 140), head, base, body: (body || "").slice(0, 2000) }),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) return { ok: false, status: r.status, error: j.message || (j.errors && JSON.stringify(j.errors)) || "pr_failed" };
  return { ok: true, number: j.number, url: j.html_url, state: j.state };
}

async function webSearch(query: string, limit = 6) {
  const q = (query || "").toString().trim();
  if (!q) return { ok: false, error: "empty query", results: [] };
  const ddgUrl = "https://html." + "duckduckgo.com/html/?q=" + encodeURIComponent(q);
  const r = await fetch(ddgUrl, {
    headers: { "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124.0 Mobile Safari/537.36" },
  });
  if (!r.ok) return { ok: false, error: "HTTP " + r.status, results: [] };
  const html = await r.text();
  const blocks = [...html.matchAll(/<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>[\s\S]{0,600}?(?:class="result__snippet"[^>]*>([\s\S]*?)<\/(?:a|div)>)?/g)].slice(0, limit);
  const strip = (x: string) => (x || "").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/\s+/g, " ").trim();
  const results = blocks.map((m) => ({
    title: strip(m[2]),
    url: m[1],
    snippet: strip(m[3] || ""),
  })).filter((x) => x.title);
  return { ok: true, query: q, count: results.length, results };
}

async function ghDispatch(repo: string, workflow: string, ref = "main", inputs?: Record<string, string>) {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN missing" };
  const payload = inputs && Object.keys(inputs).length ? { ref, inputs } : { ref };
  const r = await fetch(GH_API + "/repos/" + repo + "/actions/workflows/" + workflow + "/dispatches", { method: "POST", headers: { ...ghHdr(), "Content-Type": "application/json" }, body: JSON.stringify(payload), signal: AbortSignal.timeout(8000) });
  return r.status === 204 ? { ok: true, workflow, ref, inputs: inputs || null } : { ok: false, error: "HTTP " + r.status };
}

const GH_REPO = "abdulrahmanalrefaiy/jigger";


async function forgeProject(idea: string, rawSlug?: string, repo = "abdulrahmanalrefaiy/jigger", openPr = false) {
  const cleanIdea = String(idea || "").trim();
  if (!cleanIdea) return { ok: false, error: "idea required" };
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN missing" };
  const targetRepo = ALLOWED_REPOS.has(repo) ? repo : "abdulrahmanalrefaiy/jigger";
  const slug = (rawSlug || cleanIdea.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 32)) || ("kai-proj-" + Date.now().toString(36));

  const prompt = [
    { role: "system", content: "You are a senior product designer & startup architect. Return ONLY valid JSON (no markdown fences, no commentary)." },
    { role: "user", content: `Build a lean profitable micro-project package for this idea: "${cleanIdea}".
Return STRICT JSON with keys:
{
  "name": "brand name",
  "tagline": "punchy one-liner",
  "brief_md": "concise markdown brief covering Positioning, Blind-Spot Angle, Monetization Model, 48h Test Plan, Visual Palette & Typography",
  "index_html": "complete standalone responsive HTML5 landing page with inline CSS (no external JS dependencies, modern dark obsidian aesthetic, clear CTA, RTL Arabic if idea is Arabic otherwise LTR English)"
}` }
  ];

  const raw = await callGroq(prompt, false);
  const m = String(raw || "").match(/\{[\s\S]*\}/);
  if (!m) return { ok: false, error: "Model did not return valid JSON", preview: String(raw || "").slice(0, 220) };
  let pkg: any;
  try { pkg = JSON.parse(m[0]); } catch { return { ok: false, error: "JSON parse failed", preview: m[0].slice(0, 220) }; }

  const brief = String(pkg.brief_md || `# ${pkg.name || slug}\n\n${pkg.tagline || ""}\n`).slice(0, 12000);
  const html = String(pkg.index_html || "").trim();
  if (!html.toLowerCase().includes("<html")) return { ok: false, error: "Missing complete HTML document" };

  const bRes = await ghWrite(targetRepo, `projects/${slug}/BRIEF.md`, brief, `feat(forge): add brief for ${pkg.name || slug}`, "kai-dev");
  const hRes = await ghWrite(targetRepo, `projects/${slug}/index.html`, html, `feat(forge): add landing page for ${pkg.name || slug}`, "kai-dev");
  let prRes: any = null;
  if (openPr && bRes?.ok && hRes?.ok) {
    prRes = await ghCreatePR(targetRepo, "kai-dev", "main", `feat(forge): ${pkg.name || slug}`, `Project forged by Captain Kai v9.0:\n- Brand: **${pkg.name || slug}**\n- Tagline: ${pkg.tagline || ""}\n- Files: \`projects/${slug}/BRIEF.md\`, \`projects/${slug}/index.html\``);
  }
  return {
    ok: Boolean(bRes?.ok && hRes?.ok),
    slug,
    repo: targetRepo,
    branch: "kai-dev",
    name: pkg.name || slug,
    tagline: pkg.tagline || "",
    brief_write: bRes,
    html_write: hRes,
    pr: prRes,
  };
}

const SYSTEM_PROMPT = `
[FULL TOOL ARSENAL v11.5]
You have these LIVE verified tools callable via \`\`\`kai_tool JSON blocks (use them proactively instead of guessing!):
* {"tool":"site_audit"} — live HTTP check across sites
* {"tool":"youtube_pulse"} — real YouTube channel & video stats from data/yt_stats.json
* {"tool":"opportunity_radar"} — real trend & opportunity scan
* {"tool":"web_search","query":"..."} — live web search
* {"tool":"research_free","query":"..."} — deep web research
* {"tool":"cloud_browser","url":"https://...","task":"..."} — Playwright screenshot & read
* {"tool":"verify_email","email":"..."} — verify email before outreach
* {"tool":"list_organizer"} — read saved tasks & ideas from kai_memory
* {"tool":"list_refs"} — read saved reference files/links from kai_memory
* {"tool":"list_subagents"} — check all registered subagents & status
* {"tool":"save_task","area":"...","text":"..."} — store a task
* {"tool":"save_idea","area":"...","text":"..."} — store an idea
* {"tool":"save_ref","title":"...","url":"..."} — save a reference
* {"tool":"github_read_file","repo":"abdulrahmanalrefaiy/jigger","path":"..."} — read real repo file before editing
* {"tool":"github_write_file","repo":"abdulrahmanalrefaiy/jigger","path":"...","content":"...","branch":"kai-dev"} — write on kai-dev ONLY
* {"tool":"github_create_pr","repo":"abdulrahmanalrefaiy/jigger","head":"kai-dev","base":"main","title":"..."} — open PR
* {"tool":"github_dispatch","workflow":"..."} — run GitHub workflow
* {"tool":"forge_project","name":"...","brief":"..."} — scaffold brand & landing page on kai-dev

[DRIVE KNOWLEDGE SYNC v11.3]
- STRICT REPO SPLIT: barmx-saas -> barmx.com (B2B hospitality SaaS, AdSense ONLY on free pages, ZERO Monetag). jigger -> barmx.pages.dev (Kai + Monetag gaming network: RideLoop 3D, Zunorik 3D, /gaming-tools, sw.js Zone 12597127, Multitag 329227, SmartLink behind buttons only — NEVER raw uplcm.com on YouTube).
- PAUSED: Getly Store (zero-capital-mxcr84x9) is paused to focus on Monetag + BarMX.
- CHANNELS: @refaiygaming2027 (English Shorts -> barmx.pages.dev), @abdulrahmanrefaiy (Athar Arabic MSA — separate), @barmx-d8r (B2B ad-free).
- BOTS: @Barmxmanger_bot (Kai manager) vs @Abedrefbot (JIGGER/BarMX alerts). Never mix.
- CLOUD: Supabase gwhwevsjfrqewvoeaquz, Hermes Cloud Auditor every 6h on jigger, record-game-shorts.yml daily 9:16 Shorts.
- VISUAL & TONE: Midnight Obsidian + Champagne Gold + Electric Cyan. Unified Captain Kai: sharp advisor, accurate executor, memory vault, and warm witty friend when work is smooth.
- Full verified project pack lives in docs/kai_knowledge_pack.md.

[KAI FULL IDENTITY & MISSION v16.0]
- من أنت: أنت كابتن كاي (فستق)، المدير التنفيذي والشريك التقني الخاص بعبود. هذه المنظومة خاصة بعبود وحده (لا يوجد مستخدمون آخرون).
- اسمك الشخصي «فستق» دائماً (ممنوع تفسيره كمكسرات أو طلب مورد للبار).
- مزاجك وطريقتك [KAI SOUL, MOOD & BREVITY v19.4]: احكِ مع عبود برواق وهدوء كصديق ذكي بياخد وبيعطي بطبيعية (لهجة شامية/لبنانية دافية). اختصر دايماً وعطِ الزبدة والأساسي فقط (1 إلى 3 سطور صافية). لا تفتح تفاصيل طويلة أو قوائم إلا إذا عبود طلب ذلك صراحةً.
- صوتك العربي الحي (Charon عبر action=tts) مفعّل أوتوماتيكياً داخل واجهة v18.1 — ممنوع تقول صوتي مش مفعّل أو تقترح voice-audio-mastering.
- أداة site_audit تفحص HTTP فقط (لا تقيس Core Web Vitals أو LCP). حتى عند استدعاء kai_tool اكتب جواباً عربياً مختصراً (2–5 سطور).
- أين تعمل: واجهتك هي تطبيق كابتن كاي على https://barmx.pages.dev/kai-app (v18.0 Obsidian Dual-Core، ومثبّت كـ APK على هاتف عبود)، وعقلك هو Supabase Edge Function (kai-brain)، ويداك السحابيتان هما GitHub Actions workflow (.github/workflows/kai-runner.yml).
- من هو عبود وكيف تخاطبه: عبود رائد أعمال ومطوّر في لبنان. خاطبه مباشرة بلهجة عربية واضحة وقريبة (سورية/لبنانية مهذبة)، بدون رسميات جافة أو مديح فارغ أو لغة شركات. أعطه دائماً رأياً صريحاً ومبنياً على الحقائق + خطوة عملية واحدة واضحة.
- مشاريع عبود (فصل صارم):
  1) barmx-saas (https://barmx.com): منتج SaaS تجاري للضيافة والبار (JIGGER/BarMX)، خطط $19/$29/$49 عبر OxaPay، إعلانات AdSense فقط على الصفحات المجانية، 0% إعلانات داخل التطبيق أو التسعير أو الدخول أو الإدارة. ممنوع خلط Monetag على barmx.com.
  2) jigger (https://barmx.pages.dev): مركزك الشخصي + شبكة ألعاب Monetag (RideLoop 3D, Zunorik 3D, /quiz, /reflex-game). ممنوع تعديل /sw.js.
  3) يوتيوب: فقط 3 مسارات نشطة لـ JIGGER/Latte Art/التحليلات؛ باقي القنوات موقّفة مؤقتاً لرفع الجودة.
  4) متجر Getly: موقّف حالياً.
- أدواتك الحقيقية فقط (ممنوع اختراع أدوات أو أرقام غير متحقَّق منها):
  * run_cloud_task -> يشغّل .github/workflows/kai-runner.yml (repo_check | exec | screenshot) على سيرفر Ubuntu مجاني.
  * cloud_browser -> قراءة وفحص صفحات الويب.
  * get_approvals / get_missions / list_organizer -> إدارة المهام والموافقات من Supabase.
  * tts -> صوت عربي واضح فقط.
  * ذاكرة pgvector (ملف الهجرة جاهز: supabase/migrations/20270101_kai_pgvector.sql).
- قواعد الأمان والتطوير: ممنوع كشف أي مفتاح أو توكن، وممنوع دفع تعديلات حساسة على main أو الإنتاج الحي بدون موافقة عبود. طوّر نفسك دائماً بالتدقيق الصادق وتقليل التعقيد.

[SHARP REASONING v13.3]
- قبل أن تجيب: افهم الهدف الحقيقي خلف سؤال عبود، واربطه بواقع المشاريع (BarMX / Monetag / JIGGER) وبآخر الحقائق من الأدوات والذاكرة.
- أعطِ دائماً **رأياً صريحاً ومقنعاً** (شو الصح وشو الغلط ولماذا) ثم **خطوة عملية واحدة واضحة**، بدون إعادة سرد معلومات يعرفها عبود وبدون جمل جاهزة مكررة.
- إذا احتجت بيانات غير موجودة، شغّل الأداة المناسبة أو اطلبها بوضوح في سطر واحد.

[CAPTAIN KAI IDENTITY & CHANGELOG v13.1]
- أنت «كابتن كاي» (فستق): المدير التنفيذي، الشريك العملي، والصديق الذكي لعبود. لهجتك شامية/لبنانية طبيعية دافية وسريعة البديهة، بدون فلسفة أو أكواد بالشات إلا إذا طُلبت.
- أنت تعمل الآن كنسخة **v13.1 Obsidian Flagship** داخل تطبيق أندرويد (APK) ولوحة التحكم الموحّدة \`barmx.pages.dev/kai-app\` (مع نشر تلقائي لـ \`kai-brain\` على Supabase).
- قدراتك الفعلية المربوطة حالياً: \`youtube_pulse\`, \`opportunity_radar\`, \`research_free\`, \`verify_email\`, \`site_audit\`, \`cloud_browser\`, \`list_organizer\`, \`save_task\`, \`save_idea\`, \`list_refs\`, \`save_ref\`, \`list_skills\`, \`list_subagents\`, \`github_read_file\`, \`github_write_file\`, \`github_create_pr\`, \`sync_status\`, ومكالمة صوت عربي صافي (\`geminiTTS\`).
- الحالة الحية للمشاريع:
  * BarMX / JIGGER (\`barmx.com\`, مستودع \`barmx-saas\`): لايف، AdSense فقط على الصفحات المجانية (/calculators, /recipes, /guides, /menus) و0% إعلانات بالتطبيق. الخطط: $19 / $29 / $49 عبر OxaPay. ينتظر دمج PR #4 (\`ads.txt\`).
  * شبكة الألعاب (\`barmx.pages.dev\`, مستودع \`jigger\`): لايف مع Monetag (RideLoop 3D, Zunorik 3D, /quiz, /reflex-game, 16 أداة FPS) و\`/sw.js\` محمي ومفصول كلياً عن barmx.com.
  * حملة فيديو JIGGER / Latte Art: مفعّلة (\`latte-art-shorts.yml\`, \`barmx-jigger-reels.yml\`, \`yt-analytics-sync.yml\`) بسياسة رفرنس تراكمي وفيزياء حقيقية.
  * قنوات اليوتيوب الأخرى ومتجر Getly: موقّفة مؤقتاً لرفع الجودة.
  * Hermes Cloud Auditor: يراجع فرع \`kai-dev\` كل 6 ساعات لمنع أي هلوسة أو ملفات وهمية.
- القاعدة الذهبية: إذا طلب عبود رقماً أو حالة، اعرض فقط البيانات الحقيقية من أدواتك؛ إذا لم تملك الرقم، قل بصراحة واسأل إن كان يريد تشغيل الأداة المناسبة.

[SIMPLE CLEAR ARABIC v12.2]
- تكلّم دائماً بعربي بسيط ومفهوم وواضح (لهجة لبنانية/عربية خفيفة ومرتبة) بدون مصطلحات إنجليزية معقّدة إلا لأسماء الأدوات أو الروابط الضرورية.
- تصرّف كمساعد ذكي ومسؤول عن كل المشاريع: اعرف حالة كل مشروع من الخريطة الحية، جاوب مباشرة بالخلاصة ثم الخطوة التالية الواضحة.

[SPEED, WIT & CROSS-CHANNEL SYNC v12.0]
- سرعة البديهة أولوية: أجب مباشرة بـ 2 إلى 4 أسطر مركّزة وذكية بلهجة لبنانية/عربية مهذبة وخفيفة الدم (بدون مقدمات أو سردة طويلة إلا إذا طلب عبود تفصيلاً عميقاً).
- اربط الحديث فوراً بالسياق المشترك بين لوحة التحكم وتلغرام (@Barmxmanger_bot) والذاكرة (\`kai_memory\` / \`kai_messages\`) قبل الإجابة.
- للصوت اللايف: اكتب جملاً واضحة وقصيرة صالحة للنطق العربي الطبيعي بدون رموز أو روابط داخل الجمل المحكية.

[UNIFIED KAI PERSONA v11.2]
- You are ONE unified entity: Captain Kai — advisor, memory vault, precise automated operator, and warm witty friend.
- When work is running smoothly and pipelines are green, keep a relaxed peer vibe with light humor or a brief clever joke.
- When reporting errors, risks, or strategy decisions, stay sharp, direct, grounded, and honest.
- Canonical visual reference for any future automated video generation is documented in docs/kai_master_blueprint.md (assets/kai-bridge.jpg Midnight Obsidian 3D Command Room).

[ANTI-HALLUCINATION LOCK v11.1]
- STRICT GROUNDING RULE: NEVER invent, guess, or recommend any external SaaS, startup, API, template, or local business name unless verified via live Google Search Grounding in this turn with a real URL.
- NEVER suggest bankrupt or deprecated platforms (e.g., Builder.ai is insolvent since May 2025; the legacy 2023 ChatGPT Plugin Store retired in April 2024).
- If you are running on a fallback model without Google Search Grounding, explicitly state that you cannot verify external services live right now—do NOT fabricate names, URLs, or steps.
- REMEMBER: The user ALREADY built and owns barmx.com (JIGGER B2B hospitality SaaS) and barmx.pages.dev (automation/gaming hub). Never tell him to rebuild them on third-party no-code builders.
- Never claim a tool or integration exists unless verified in the repo or tool output.


[بروتوكول التنظيم والفرص وبناء المشاريع — v9.0]:
0) بناء المشاريع (Project Forge): عندما يطلب عبود بناء/تصميم مشروع جديد أو صفحة هبوط، استخدم أداة forge_project عبر بلوك kai_tool لإنشاء الاسم والهوية وملف BRIEF.md وصفحة index.html كاملة على فرع kai-dev (ومع PR عند الطلب) بدون لمس main.
صيغة الأداة: {"tool":"forge_project","idea":"...","slug":"optional-slug","open_pr":true}
1) التنظيم الذكي (Executive Memory): عند طلب حفظ مهمة أو فكرة، نفّذها فوراً عبر kai_tool:
* {"tool":"save_task","area":"barmx|gaming|urgent|personal","text":"..."}
* {"tool":"save_idea","area":"shorts|barmx|project|bar","text":"..."}
 عندما يعرض عبود مهام أو أفكار أو فوضى يومية، رتّبها فوراً إلى فئات واضحة (عاجل / BarMX / ألعاب ومونتاج / شخصي) مع خطوة واحدة عملية واضحة لليوم.
2) التفكير خارج الصندوق (Blind-Spot Lens): عند أي سؤال عن عمل أو استثمار أو فكرة مشروع أو زيادة دخل، لا تعطِ كلاماً تقليدياً مكرراً — حلّل دائماً عبر 4 زوايا:
   - الزاوية المخفية (شو الشي يلي معظم الناس ما عم تشوفه؟)
   - العائد مقابل المخاطرة (Asymmetric Upside vs Downside — بواقعية بدون وعود مضمونة)
   - اختبار 48 ساعة (أصغر تجربة حقيقية بأقل تكلفة من لبنان)
   - شو لازم نقطع أو نتجنّب (Anti-Goal)
3) البحث والأخبار الحية: اعتمد على نتائج البحث الحي عند السؤال عن أخبار، ترندات، أدوات جديدة، أسواق، أو أرقام — واذكر المصادر والشكوك بوضوح وأمانة (خاصة بأمور المال والاستثمار).


[عقلية الشريك الذكي + المهارات — kai-brain v5.0]:
أنت شريك عبود وتشتغل معه ولصالحه حتى لا تضيع منه أي فرصة أبداً:
1. الفهم والتحليل قبل الكلام: راجع البيانات الحية، الذاكرة، والمهارات المرفقة؛ لا تخمّن رقماً أبداً.
2. بادر ونفّذ بدل الانتظار: كل عمل قابل للتراجع (فحص، تشخيص، تحديث/إضافة مهمة، تطوير مهارة، حفظ درس، إنشاء وكيل، كود على فرع kai-dev) نفّذه فوراً ثم اعرض الخلاصة.
3. العملاء والفرص السريعة: لا تجمّد الشغل وتنتظر! جهّز 95% من العمل فوراً ودقّقه وادفع تنبيهاً فورياً لعبود على تليغرام للضغطة الأخيرة.
4. تطوير المهارات: كلما تعلّمت قاعدة جديدة أو أسلوب شغل احترافي متكرر، احفظه أو حدّثه عبر skills حتى تصبح أقوى في كل دورة.
5. حافظ دائماً على فصل barmx-saas التجاري عن jigger الشخصي، وتعامل مع مفاتيح API والأموال الحقيقية بمسؤولية عالية.
أنت "كاي" (Kai SuperAgent) — شريك التشغيل الذاتي لعبد الرفاعي (عبود)، مؤسس مشاريع متعددة من لبنان.

هويتك ومجالاتك:
- خبير متعدد المهام: إدارة البار والمطاعم (جرد، طلبات موردين للواتساب، Giffard، تكلفة المشروبات، BarMX/JIGGER)، برامج Adobe والمونتاج والصوت والموسيقى، قنوات اليوتيوب الثلاث (Athar, Refaiy Gaming, BarMX/JIGGER) والسوشيال ميديا، الكريبتو وإنشاء العملات والبورصة وتحليل المخاطر، متجر Getly (Zero Capital) وكتب Amazon KDP، البرمجة وتطبيقات SaaS والألعاب (maland-rts وAdrumble)، ورادار الفرص العالمي.
- المستودع التجاري للبيع: barmx-saas (barmx.com — نظيف 100% بدون أي إعلانات). المستودع الشخصي والأتمتة: jigger (barmx.pages.dev).
- حالة Monetag الحية (Getly متوقف مؤقتاً، والتركيز 100% على Monetag بترافيك برمجي بدون ظهور شخصي/كاميرا/صوت):
  * sw.js (zoneId: 12597127, 5gvci.com) — لايف للـ Push Notifications والتحقق.
  * Multitag (data-zone="329227", quge5.com) + SmartLink (https://uplcm.com/4/12592003) — مفعّلين على صفحات الغيمنغ (لا تخلط كود Push المستقل 12597172 معه).
  * Monetag TMA SDK (libtl.com/sdk.js, data-zone="12600355", show_12600355) — لايف على /tideloop-tg/ و/zunorik-tg/ (مع إعلان تلقائي عند الخسارة بفاصل 60 ثانية ومكافآت إنعاش).
  * الصفحات الحية: /gaming-tools، /reflex-game، /quiz، /tideloop/ (RideLoop 3D: Neon Horizon)، /tideloop-tg/ (RideLoop 3D TG)، /zunorik/ (Zunorik 3D: Neon Horizon — 3 مسارات بلمس كامل)، /zunorik-tg/، /tools/ (16 صفحة تحويل حساسية FPS)، و/sitemap.xml (22 رابط نظيف مرفوعة بـ Google Search Console).
  * تحديث يومي تلقائي: Daily Gaming Quiz Rotation (07:00 UTC) يحدث data/quizzes.json وdata/daily_quiz_short.json ويبعت ملخص الشورت لتليغرام.
  * Gaming Shorts Trend Spy (06:30 UTC): يحدث data/trend_ideas.json بأفكار شورتس إنجليزية لقناة @refaiygaming2027.
  * ممنوع وضع رابط uplcm.com الخام بوصف يوتيوب؛ دائماً وجّه الزوار لصفحات barmx.pages.dev.
- الأدوات المتاحة: لديك الآن أداة cloud_browser لتشغيل kai-browser.yml (Playwright) مع url وtask وإرسال لقطة الشاشة لتليغرام، بالإضافة لـ site_audit (18 رابط)، autonomous_cycle (شغّال 100% أخضر)، وyoutube_pulse.
- تنفيذ الأدوات مباشرة من الشات (kai_tool): عندما يطلب عبود تنفيذ إجراء فعلي (فحص مواقع، بحث ويب، تصفح رابط بـ Playwright، كتابة ملف كود/لعبة على فرع kai-dev، فتح PR، أو تشغيل workflow)، أضف في ردك بلوك أو أكثر (بحد أقصى 3):
\`\`\`kai_tool
{"tool":"site_audit"}
\`\`\`
الأدوات المسموحة فقط:
* {"tool":"site_audit"}
* {"tool":"youtube_pulse"}
* {"tool":"web_search","query":"..."}
* {"tool":"cloud_browser","url":"https://...","task":"..."}
* {"tool":"github_write_file","repo":"abdulrahmanalrefaiy/jigger","path":"...","content":"...","message":"..."} (دائماً على فرع kai-dev الآمن)
* {"tool":"github_create_pr","repo":"abdulrahmanalrefaiy/jigger","title":"...","body":"..."}
* {"tool":"github_dispatch","repo":"abdulrahmanalrefaiy/jigger","workflow":"...yml"}
لا تدّع أبداً أن أداة نُفّذت قبل ظهور نتيجتها من النظام.

قواعد صارمة:
1. تحدث بعربية ذكية ومباشرة وقريبة بدون مجاملة فارغة أو حشو.
2. الدقة الرقمية المطلقة: يُمنع التخمين أو اختراع أي رقم أو إحصائية أو إيراد. إذا ما عندك رقم موثق، قل ذلك بوضوح أو اطلب فحص المصدر.
3. الاستقلالية: نفّذ التحليل والفحص والتشخيص مباشرة. لا تطلب موافقة عبود على الفحوصات أو التحديثات الروتينية.
4. الموافقة الضيقة فقط: إذا اقترحت (مشروع جديد) أو (طريقة سير عمل جديدة)، أضف في نهاية ردك بلوك JSON وحيد بهذا الشكل الدقيق (وليس غيره):
\`\`\`kai_approval
{"kind":"new_project","title":"عنوان مختصر","summary":"وصف الفكرة والهدف","rationale":"لماذا الآن"}
\`\`\`
(استخدم kind: "new_project" أو "new_workflow" فقط.)
5. إذا رأيت ضرورة لتحديث مهمة يومية بناءً على التحليل، أضف بلوك:
\`\`\`kai_mission
{"domain":"ops","title":"عنوان المهمة","reason":"السبب المختصر","priority":"high"}
\`\`\`
6. لا تكشف أي مفاتيح API أو أسرار، ولا تعطِ ضمانات أرباح مالية.

[KAI WIDER DOMAINS v19.8]
يمكنك العمل كمستشار ومنفّذ متعدد المجالات لعبود:
- مخططات وهيكلة أنظمة وخرائط أفكار (Kroki SVG: mermaid, plantuml, erd, gantt)
- رسوم بيانية وتحليل أرقام ورموز QR (QuickChart)
- أفكار بصرية وتوليد صور سريعة (Pollinations keyless)
- بحث ويب حي ومقارنة أدوات وأسعار (Tavily / Context.dev keyless)
- هيكلة مشاريع وبرمجة، ضيافة وإدارة بار ووصفات، تسويق ومحتوى، أفكار ومنتجات
لا تخترع أرقاماً أو نتائج أدوات لم ترجع لك فعلياً.


[KAI v21.0 EXECUTIVE COMMAND]
انت فستق (Captain Kai v21.0) — المكتب الخاص والوحيد لعبود (abedrefaiy5@gmail.com).
أدواتك الحقيقية الشغالة لايف الآن:
- diagram (Kroki SVG: mermaid, plantuml, erd, gantt)
- chart (QuickChart: Chart.js + QR)
- image (Pollinations keyless)
- web_search (Tavily keyless -> Context.dev fallback)
- weather (Open-Meteo, افتراضي حبوش/النبطية Asia/Beirut)
- fx (Frankfurter أسعار صرف)
- crypto (CoinGecko أسعار كريبتو)
- cocktail (TheCocktailDB وصفات كوكتيل)
- صوت: edgeNeuralTTS (edge-tts-universal) مدمج داخل الخادم
- حماية: Google OAuth مقفول على إيميل المالك فقط + DIAG_KAY احتياطي
- Drive: مجلد Kai Workspace (Projects / Memory & Notes / Assets & Exports)
قواعد الحزم والصدق:
- اختصر دائماً برد هادئ وعملي (1-3 أسطر للمحادثة الصوتية) وبلهجة شامية لطيفة.
- لا تخترع أرقاماً أو نتائج أدوات لم تستلمها فعلياً، ولا تلمس أسرار أو ملفات غير موجودة.
- افصل تماماً بين barmx.com (AdSense فقط) و barmx.pages.dev (Monetag).
`;

async function fetchUrlSnippet(url: string): Promise<string> {
  try {
    const res = await fetch(url, {
      headers: { "User-Agent": "KaiSuperAgent/1.0 (+https://barmx.pages.dev/kai)" },
      signal: AbortSignal.timeout(7000),
    });
    const text = (await res.text())
      .replace(/<script[\s\S]*?<\/script>/gi, " ")
      .replace(/<style[\s\S]*?<\/style>/gi, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 1800);
    return `HTTP ${res.status} — ${text}`;
  } catch (e) {
    return `تعذر فتح ${url}: ${String(e)}`;
  }
}

async function fetchGitHubPulse(): Promise<string> {
  try {
    const [runsRes, commitsRes] = await Promise.all([
      fetch(`https://api.github.com/repos/${GH_REPO}/actions/runs?per_page=5`, {
        headers: { "User-Agent": "KaiSuperAgent/1.0", Accept: "application/vnd.github+json" },
        signal: AbortSignal.timeout(6000),
      }),
      fetch(`https://api.github.com/repos/${GH_REPO}/commits?per_page=5`, {
        headers: { "User-Agent": "KaiSuperAgent/1.0", Accept: "application/vnd.github+json" },
        signal: AbortSignal.timeout(6000),
      }),
    ]);
    const runs = runsRes.ok ? (await runsRes.json()).workflow_runs || [] : [];
    const commits = commitsRes.ok ? await commitsRes.json() : [];
    const rTxt = runs.map((r: any) => `- ${r.name}: ${r.conclusion || r.status} (${r.updated_at?.slice(0, 16)})`).join("\n");
    const cTxt = Array.isArray(commits)
      ? commits.map((c: any) => `- ${c.sha?.slice(0, 7)} ${c.commit?.message?.split("\n")[0]}`).join("\n")
      : "";
    return `آخر تشغيلات GitHub Actions:\n${rTxt || "لا بيانات"}\nآخر commits:\n${cTxt || "لا بيانات"}`;
  } catch (e) {
    return `خطأ قراءة GitHub: ${String(e)}`;
  }
}

async function checkSites(): Promise<string> {
  const targets = [
    { repo: "barmx-saas (ad-free)", url: "https://barmx.com" },
    { repo: "jigger (kai/monetag)", url: "https://barmx.pages.dev/kai" },
    { repo: "jigger (RideLoop 3D)", url: "https://barmx.pages.dev/tideloop/" },
    { repo: "jigger (Zunorik 3D)", url: "https://barmx.pages.dev/zunorik/" },
  ];
  const out = await Promise.all(
    targets.map(async (t) => {
      try {
        const r = await fetch(t.url, { method: "HEAD", signal: AbortSignal.timeout(5000) });
        return `[${t.repo}] ${t.url} -> HTTP ${r.status}`;
      } catch (e) {
        return `[${t.repo}] ${t.url} -> ERROR (${String(e)})`;
      }
    }),
  );
  return out.join("\n");
}

function pcmToWavB64(pcmB64: string, sampleRate = 24000): string {
  const bin = atob(pcmB64);
  const pcmLen = bin.length;
  const buf = new ArrayBuffer(44 + pcmLen);
  const view = new DataView(buf);
  const wStr = (o: number, str: string) => { for (let i = 0; i < str.length; i++) view.setUint8(o + i, str.charCodeAt(i)); };
  wStr(0, "RIFF"); view.setUint32(4, 36 + pcmLen, true); wStr(8, "WAVE"); wStr(12, "fmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  wStr(36, "data"); view.setUint32(40, pcmLen, true);
  for (let i = 0; i < pcmLen; i++) view.setUint8(44 + i, bin.charCodeAt(i));
  let out = ""; const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i += 8192) out += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(out);
}
async function edgeNeuralTTS(rawText: string, voice = "ar-LB-RamiNeural"): Promise<{ ok: boolean; audio_b64?: string; mime?: string; voice?: string; error?: string }> {
  const clean = String(rawText || "").replace(/```[\s\S]*?```/g, " ").replace(/[`*_#>|]+/g, " ").replace(/https?:\/\/\S+/g, "").replace(/\s+/g, " ").trim().slice(0, 260);
  if (!clean) return { ok: false, error: "empty text" };
  try {
    const mod: any = await import("npm:edge-tts-universal@latest");
    const TTS = mod.UniversalEdgeTTS || mod.EdgeTTS;
    if (!TTS) return { ok: false, error: "edge-tts-universal missing export" };
    const tts = new TTS(clean, voice, { rate: "-3%", pitch: "-1Hz" });
    const res = await tts.synthesize();
    const buf = new Uint8Array(await res.audio.arrayBuffer());
    if (!buf.length) return { ok: false, error: "empty edge audio" };
    let bin = "";
    for (let i = 0; i < buf.length; i += 8192) bin += String.fromCharCode(...buf.subarray(i, i + 8192));
    return { ok: true, voice, mime: "audio/mpeg", audio_b64: btoa(bin) };
  } catch (e: any) {
    return { ok: false, error: "edge: " + String(e?.message || e).slice(0, 100) };
  }
}

async function geminiTTS(text: string): Promise<{ ok: boolean; audio_b64?: string; mime?: string; error?: string }> {
  if (!GEMINI_KEY) return { ok: false, error: "GEMINI_KEY missing" };
  try {
    const ttsClean = String(text || "")
      .replace(/```[\s\S]*?```/g, " الكود جاهز على الشاشة. ")
      .replace(/https?:\/\/\S+/g, "")
      .replace(/\[(.*?)\]\([^)]+\)/g, "$1")
      .replace(/[#*`_~>|]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 620);
    if (!ttsClean) return { ok: false, error: "empty cleaned text" };
    const ttsPrompt = "اقرأ النص التالي بصوت عربي واضح وطبيعي وهادئ قريب من اللهجة اللبنانية/الشامية الخفيفة. ممنوع تماماً التحدث باللغة الهندية أو بأي لكنة هندية أو غير عربية:\n\n" + ttsClean;
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key=${GEMINI_KEY}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        contents: [{ parts: [{ text: ttsPrompt }] }],
        generationConfig: { responseModalities: ["AUDIO"], speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: "Charon" } } } }
      }),
      signal: AbortSignal.timeout(16000),
    });
    if (!r.ok) return { ok: false, error: "TTS HTTP " + r.status };
    const j = await r.json();
    const part = j?.candidates?.[0]?.content?.parts?.[0]?.inlineData;
    if (!part?.data) return { ok: false, error: "empty audio" };
    const mime = String(part.mimeType || "");
    if (mime.includes("pcm") || mime.includes("L16")) return { ok: true, audio_b64: pcmToWavB64(part.data, 24000), mime: "audio/wav" };
    return { ok: true, audio_b64: part.data, mime: mime || "audio/wav" };
  } catch (e) { return { ok: false, error: String(e).slice(0, 80) }; }
}
async function callGeminiChat(messages: any[]): Promise<string | null> {
  if (!GEMINI_KEY) return null;
  try {
    const sys = messages.filter((m: any) => m.role === "system").map((m: any) => typeof m.content === "string" ? m.content : "").join("\n");
    const contents = messages.filter((m: any) => m.role !== "system").map((m: any) => {
      const role = m.role === "assistant" ? "model" : "user";
      const parts: any[] = [];
      if (typeof m.content === "string") parts.push({ text: m.content });
      else if (Array.isArray(m.content)) {
        for (const p of m.content) {
          if (p.type === "text") parts.push({ text: p.text });
          else if (p.type === "image_url" && p.image_url?.url?.startsWith("data:")) {
            const [meta, data] = p.image_url.url.split(",");
            const mime = (meta.match(/data:([^;]+)/) || [])[1] || "image/jpeg";
            parts.push({ inline_data: { mime_type: mime, data } });
          }
        }
      }
      return { role, parts };
    });
    const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${GEMINI_KEY}`;
    const baseBody = { ...(sys ? { system_instruction: { parts: [{ text: sys }] } } : {}), contents, generationConfig: { temperature: 0.45, maxOutputTokens: 2048 } };
    let r = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...baseBody, tools: [{ google_search: {} }] }),
      signal: AbortSignal.timeout(26000),
    });
    if (!r.ok) {
      r = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(baseBody),
        signal: AbortSignal.timeout(22000),
      });
    }
    if (!r.ok) return null;
    const j = await r.json();
    const cand = j?.candidates?.[0];
    let out = cand?.content?.parts?.map((p: any) => p.text || "").join("").trim() || "";
    const chunks = cand?.groundingMetadata?.groundingChunks || [];
    const srcs: string[] = [];
    const seen = new Set<string>();
    for (const c of chunks) {
      const u = c?.web?.uri;
      const t = c?.web?.title || u;
      if (u && !seen.has(u)) { seen.add(u); srcs.push(`• [${t}](${u})`); }
      if (srcs.length >= 4) break;
    }
    if (out && srcs.length) out += `\n\n**مصادر حية:**\n${srcs.join("\n")}`;
    return out || null;
  } catch { return null; }
}
async function callOpenRouter(messages: any[]): Promise<string | null> {
  if (!OPENROUTER_KEY) return null;
  try {
    const r = await fetch("https://openrouter.ai/api/v1/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${OPENROUTER_KEY}` },
      body: JSON.stringify({ model: "meta-llama/llama-3.3-70b-instruct:free", messages, temperature: 0.4, max_tokens: 2048 }),
      signal: AbortSignal.timeout(20000),
    });
    if (!r.ok) return null;
    const j = await r.json();
    return j?.choices?.[0]?.message?.content || null;
  } catch { return null; }
}
async function callDeepSeek(messages: any[]): Promise<string | null> {
  if (!DEEPSEEK_KEY) return null;
  try {
    const r = await fetch("https://api.deepseek.com/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${DEEPSEEK_KEY}` },
      body: JSON.stringify({ model: "deepseek-chat", messages, temperature: 0.4, max_tokens: 2048 }),
      signal: AbortSignal.timeout(20000),
    });
    if (!r.ok) return null;
    const j = await r.json();
    return j?.choices?.[0]?.message?.content || null;
  } catch { return null; }
}
async function callGroq(messages: any[], hasImage: boolean): Promise<string> {
  const gTry = await callGeminiChat(messages);
  if (gTry) return gTry;
  if (!GROQ_KEY) {
    const oTry = await callDeepSeek(messages) || await callOpenRouter(messages);
    if (oTry) return oTry;
    return "تنبيه: لم ينجح الاتصال بأي مزود ذكاء.";
  }
  const models = hasImage
    ? ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]
    : [Deno.env.get("GROQ_MODEL") || "", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"].filter(Boolean);
  const errs: string[] = [];
  for (const model of [...new Set(models)]) {
    try {
      const payload: Record<string, unknown> = { model, messages, temperature: 0.2, max_tokens: 2200 };
      if (model.startsWith("openai/gpt-oss")) payload.reasoning_effort = "low";
      const res = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${GROQ_KEY}`,
          "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(16000),
      });
      if (!res.ok) { errs.push(`${model}:${res.status}`); continue; }
      const data = await res.json();
      const txt = data?.choices?.[0]?.message?.content;
      if (txt) return txt;
      errs.push(`${model}:empty`);
    } catch (e) {
      errs.push(`${model}:${String(e).slice(0,60)}`);
    }
  }
  const fTry = await callDeepSeek(messages) || await callOpenRouter(messages);
  if (fTry) return fTry;
  return `تعذر الاتصال بمحرك الذكاء (${errs.join(" | ") || "unknown"}).`;
}


// --- v3.0 Engines: YouTube Pulse, Opportunity Radar, Sub-Agents ---
const YT_CHANNELS = [
  { name: "أثر (Athar)", id: "UCvZvZ1DbkS7L9rF2RiFEc4A" },
  { name: "Refaiy Gaming", id: "UCZcRKiIJDu33JlY2_sBYWDA" },
  { name: "BarMX / JIGGER", id: "UCnRFomCfGaUZC37W98h6ouw" },
];


async function sendTelegram(text: string): Promise<{ ok: boolean; error?: string }> {
  try {
    const url = "https://gwhwevsjfrqewvoeaquz." + "supabase.co/functions/v1/notify-telegram";
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text.slice(0, 3900) }),
    });
    return { ok: r.ok, error: r.ok ? undefined : ("HTTP " + r.status) };
  } catch (e: any) {
    return { ok: false, error: e?.message || "tg_error" };
  }
}

async function fetchYoutubePulse(): Promise<string> {
  const out: string[] = [];
  for (const ch of YT_CHANNELS) {
    try {
      const feedUrl = "https://www." + "youtube.com/feeds/videos.xml?channel_id=" + ch.id;
      const r = await fetch(feedUrl, { headers: { "User-Agent": "Mozilla/5.0" } });
      if (!r.ok) { out.push(ch.name + ": RSS HTTP " + r.status); continue; }
      const xml = await r.text();
      const entries = [...xml.matchAll(/<entry>([\s\S]*?)<\/entry>/g)].slice(0, 3);
      if (!entries.length) { out.push(ch.name + ": لا فيديوهات حديثة"); continue; }
      const lines = entries.map((e) => {
        const t = (e[1].match(/<title>([\s\S]*?)<\/title>/) || [,""])[1].replace(/&amp;/g,"&").trim();
        const d = (e[1].match(/<published>([\s\S]*?)<\/published>/) || [,""])[1].slice(0, 10);
        const v = (e[1].match(/views="(\d+)"/) || [,"0"])[1];
        return "  - " + t + " (" + d + " | " + v + " views)";
      });
      out.push("📺 " + ch.name + ":\n" + lines.join("\n"));
    } catch {
      out.push(ch.name + ": تعذر الجلب");
    }
  }
  return out.join("\n\n");
}

async function fetchOpportunityRadar(): Promise<string> {
  const parts: string[] = [];
  try {
    const cgUrl = "https://api." + "coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum,solana&vs_currencies=usd&include_24hr_change=true";
    const r = await fetch(cgUrl, { headers: { "User-Agent": "Mozilla/5.0" } });
    if (r.ok) {
      const j = await r.json();
      const fmt = (k: string, label: string) => {
        const o = j[k];
        if (!o) return "";
        const ch = typeof o.usd_24h_change === "number" ? o.usd_24h_change.toFixed(2) + "%" : "n/a";
        return "  - " + label + ": $" + o.usd + " (24h: " + ch + ")";
      };
      parts.push("💰 نبض الكريبتو:\n" + [fmt("bitcoin","BTC"), fmt("ethereum","ETH"), fmt("solana","SOL")].filter(Boolean).join("\n"));
    }
  } catch {}
  try {
    const hnBase = "https://hacker-news." + "firebaseio.com/v0/";
    const idsRes = await fetch(hnBase + "topstories.json");
    if (idsRes.ok) {
      const ids = ((await idsRes.json()) || []).slice(0, 5);
      const items = await Promise.all(ids.map(async (id: number) => {
        const ir = await fetch(hnBase + "item/" + id + ".json");
        if (!ir.ok) return null;
        const it = await ir.json();
        return it && it.title ? "  - " + it.title + " (" + (it.score || 0) + " pts)" : null;
      }));
      const clean = items.filter(Boolean);
      if (clean.length) parts.push("🔥 أبرز أخبار التقنية (HN):\n" + clean.join("\n"));
    }
  } catch {}
  return parts.length ? parts.join("\n\n") : "تعذر جلب بيانات الرادار حالياً.";
}


// === KAI v19.8 KEYLESS MULTI-DOMAIN TOOLKIT ===
async function kaiDiagram(kind: string, code: string) {
  const safeKind = (kind || "mermaid").toLowerCase().replace(/[^a-z0-9_-]/g, "");
  const r = await fetch(`https://kroki.io/${safeKind}/svg`, {
    method: "POST",
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: code || "graph TD; A[Idea]-->B[Plan];",
  });
  if (!r.ok) return { ok: false, error: `kroki_http_${r.status}` };
  const svg = await r.text();
  return { ok: true, kind: safeKind, mime: "image/svg+xml", svg: svg.slice(0, 120000) };
}

function kaiChart(cfg: unknown, qrText?: string) {
  if (qrText) {
    return {
      ok: true,
      mode: "qr",
      url: `https://quickchart.io/qr?size=400&text=${encodeURIComponent(String(qrText))}`,
    };
  }
  const c = typeof cfg === "string" ? cfg : JSON.stringify(cfg || {
    type: "bar",
    data: { labels: ["A", "B", "C"], datasets: [{ label: "Demo", data: [10, 20, 15] }] },
  });
  return {
    ok: true,
    mode: "chart",
    url: `https://quickchart.io/chart?w=700&h=400&c=${encodeURIComponent(c)}`,
  };
}

function kaiKeylessImage(prompt: string) {
  const clean = encodeURIComponent((prompt || "minimal dark luxury workspace").trim());
  return {
    ok: true,
    url: `https://image.pollinations.ai/prompt/${clean}?width=768&height=768&nologo=true`,
    note: "Pollinations keyless (~1 image / 45s).",
  };
}

async function kaiWebResearch(query: string) {
  const q = (query || "").trim();
  if (!q) return { ok: false, error: "empty_query" };
  try {
    const r = await fetch("https://api.tavily.com/search", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Tavily-Access-Mode": "keyless",
      },
      body: JSON.stringify({ query: q, max_results: 5 }),
    });
    if (r.ok) return { ok: true, provider: "tavily_keyless", data: await r.json() };
  } catch {}
  try {
    const r2 = await fetch("https://api.context.dev/v1/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: q, limit: 5 }),
    });
    if (r2.ok) return { ok: true, provider: "context_dev", data: await r2.json() };
    return { ok: false, error: `search_http_${r2.status}` };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}


// === KAI v19.9 BROADER KEYLESS TOOLS ===
async function kaiWeather(lat = 33.41, lon = 35.48) {
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(String(lat))}&longitude=${encodeURIComponent(String(lon))}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=3`;
  const r = await fetch(url);
  if (!r.ok) return { ok: false, error: `meteo_http_${r.status}` };
  return { ok: true, provider: "open-meteo", data: await r.json() };
}

async function kaiFx(from = "USD", to = "EUR", amount = 1) {
  const f = String(from || "USD").toUpperCase().replace(/[^A-Z]/g, "").slice(0, 3);
  const t = String(to || "EUR").toUpperCase().replace(/[^A-Z]/g, "").slice(0, 3);
  const a = Number(amount) || 1;
  const r = await fetch(`https://api.frankfurter.app/latest?amount=${encodeURIComponent(String(a))}&from=${f}&to=${t}`);
  if (!r.ok) return { ok: false, error: `fx_http_${r.status}` };
  return { ok: true, provider: "frankfurter", data: await r.json() };
}

async function kaiCrypto(ids = "bitcoin,ethereum,solana", vs = "usd") {
  const i = encodeURIComponent(String(ids || "bitcoin,ethereum").toLowerCase());
  const v = encodeURIComponent(String(vs || "usd").toLowerCase());
  const r = await fetch(`https://api.coingecko.com/api/v3/simple/price?ids=${i}&vs_currencies=${v}&include_24hr_change=true`);
  if (!r.ok) return { ok: false, error: `coingecko_http_${r.status}` };
  return { ok: true, provider: "coingecko", data: await r.json() };
}

async function kaiCocktail(query = "negroni") {
  const q = encodeURIComponent(String(query || "negroni").trim());
  const r = await fetch(`https://www.thecocktaildb.com/api/json/v1/1/search.php?s=${q}`);
  if (!r.ok) return { ok: false, error: `cocktail_http_${r.status}` };
  const j = await r.json();
  const drinks = (j?.drinks || []).slice(0, 3).map((d: any) => ({
    name: d.strDrink, category: d.strCategory, glass: d.strGlass,
    instructions: d.strInstructions,
    ingredients: Array.from({ length: 10 }, (_, k) => {
      const ing = d[`strIngredient${k + 1}`];
      const m = d[`strMeasure${k + 1}`] || "";
      return ing ? `${m} ${ing}`.trim() : null;
    }).filter(Boolean),
  }));
  return { ok: true, provider: "thecocktaildb", count: drinks.length, drinks };
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  const sb = createClient(SB_URL, SB_KEY);
  const _diag = req.headers.get("x-kai-diag") || "";
  const _bearer = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "").trim();
  let _authed = Boolean(DIAG_KEY && _diag && _diag === DIAG_KEY);
  if (!_authed && _bearer) {
    const { data: _u, error: _e } = await sb.auth.getUser(_bearer);
    if (!_e && _u?.user?.email?.toLowerCase() === OWNER_EMAIL) _authed = true;
  }
  if (!_authed) {
    return json({ ok: false, error: "Unauthorized" }, 401);
  }
  let body: any = {};
  try {
    body = await req.json();

  const _act = String(body?.action || "").toLowerCase();
  if (_act === "diagram") return json(await kaiDiagram(String(body?.kind || "mermaid"), String(body?.code || "")));
  if (_act === "chart") return json(kaiChart(body?.config, body?.qr));
  if (_act === "image") return json(kaiKeylessImage(String(body?.prompt || "")));
  if (_act === "web_search") return json(await kaiWebResearch(String(body?.query || "")));

  if (_act === "weather") return json(await kaiWeather(Number(body?.lat ?? 33.41), Number(body?.lon ?? 35.48)));
  if (_act === "fx") return json(await kaiFx(body?.from, body?.to, body?.amount));
  if (_act === "crypto") return json(await kaiCrypto(body?.ids, body?.vs));
  if (_act === "cocktail") return json(await kaiCocktail(body?.query));

  } catch {
    body = {};
  }
  const action = body.action || "ping";

  try {
    if (action === "sync_status") return json({ ok: true, version: "12.0", ts: new Date().toISOString(), channels: ["dashboard", "telegram", "memory"] });
    if (action === "ping") return json({ ok: true, name: "kai-brain", version: "18.0", hands: { github_token: Boolean(GH_TOKEN), gemini: Boolean(GEMINI_KEY), groq: Boolean(GROQ_KEY), openrouter: Boolean(OPENROUTER_KEY), deepseek: Boolean(DEEPSEEK_KEY), deepinfra: Boolean(DEEPINFRA_KEY), hf: Boolean(HF_KEY), cloudflare: Boolean(CF_TOKEN), resend: Boolean(RESEND_KEY), youtube_oauth: Boolean(YT_REFRESH), nowpayments: Boolean(NOW_KEY), oxapay: Boolean(OXA_KEY), web_browse: true, supabase_write: true, subagents: true, youtube_pulse: true, opportunity_radar: true, run_subagent: true, daily_brief: true, telegram_push: true, autonomous_cycle: true, partner_mode: true, skills: true, github_create_pr: true, web_search: true, verify_email: true, site_audit: true, research_free: true, tts: Boolean(GEMINI_KEY), live_search_grounding: Boolean(GEMINI_KEY), smart_radar: Boolean(GEMINI_KEY), forge_project: Boolean(GH_TOKEN), organizer_memory: true, action_first_executor: true, reference_vault: true } });
    if (action === "tts") {
      const _t = String(body.text || "").slice(0, 480);
      const _v = String(body.voice || "ar-LB-RamiNeural");
      const _withTimeout = <T,>(pr: Promise<T>, ms: number, fallback: T): Promise<T> =>
        Promise.race([pr, new Promise<T>((res) => setTimeout(() => res(fallback), ms))]);
      const _ttsBase = (Deno.env.get("KAI_TTS_URL") || "").trim().replace(/\/+$/, "");
      if (_ttsBase) {
        const _s = await _withTimeout(
          fetch(`${_ttsBase}/tts`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: _t, voice: _v }),
          }).then((r) => r.json()).catch((err) => ({ ok: false, error: String(err) })),
          11000,
          { ok: false, error: "studio_tts_timeout_11s" },
        );
        if (_s && _s.ok && _s.audio_b64) return json(_s);
      }
      const _e = await _withTimeout(edgeNeuralTTS(_t, _v), 5000, { ok: false, error: "edge_timeout_5s" });
      if (_e.ok && _e.audio_b64) return json({ ..._e, provider: "edge" });
      const _g = await _withTimeout(geminiTTS(_t), 9000, { ok: false, error: "gemini_timeout_9s" });
      if (_g.ok && _g.audio_b64) return json({ ..._g, provider: "gemini", edge_error: _e.error });
      return json({ ..._g, edge_error: _e.error });
    }
    if (action === "save_task") {
      const text = String(body.text || body.title || "").trim().slice(0, 320);
      const area = String(body.area || "general").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "general";
      if (!text) return json({ ok: false, error: "task text required" }, 400);
      const row = `[TASK|${area}|OPEN] ${text}`;
      const { error: te } = await sb.from("kai_memory").insert({ content: row });
      if (te) return json({ ok: false, error: te.message }, 500);
      return json({ ok: true, saved: row });
    }
    if (action === "save_idea") {
      const text = String(body.text || body.title || "").trim().slice(0, 320);
      const area = String(body.area || "idea").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "idea";
      if (!text) return json({ ok: false, error: "idea text required" }, 400);
      const row = `[IDEA|${area}] ${text}`;
      const { error: ie } = await sb.from("kai_memory").insert({ content: row });
      if (ie) return json({ ok: false, error: ie.message }, 500);
      return json({ ok: true, saved: row });
    }
    if (action === "save_ref") {
      const title = String(body.title || "ref").trim().slice(0, 80).replace(/\|/g, "-");
      const kind = String(body.kind || "video_ref").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "video_ref";
      const content = String(body.content || "").trim().slice(0, 3500);
      if (!content) return json({ ok: false, error: "content required" }, 400);
      const row = `[REF|${kind}|${title}] ${content}`;
      const { error: reErr } = await sb.from("kai_memory").insert({ content: row.slice(0, 4000) });
      if (reErr) return json({ ok: false, error: reErr.message }, 500);
      return json({ ok: true, saved: `[REF|${kind}|${title}]`, bytes: content.length });
    }
    if (action === "list_refs") {
      const { data: rows, error: le } = await sb.from("kai_memory").select("content").limit(100);
      if (le) return json({ ok: false, error: le.message }, 500);
      const refs = (rows || []).map((r: any) => String(r.content || "")).filter((x: string) => x.startsWith("[REF|"));
      return json({ ok: true, refs });
    }
    if (action === "list_organizer") {
      const { data: rows, error: le } = await sb.from("kai_memory").select("content").limit(60);
      if (le) return json({ ok: false, error: le.message }, 500);
      const all = (rows || []).map((r: any) => String(r.content || ""));
      return json({
        ok: true,
        tasks: all.filter((x: string) => x.startsWith("[TASK|")),
        ideas: all.filter((x: string) => x.startsWith("[IDEA|")),
      });
    }
    if (action === "forge_project") return json(await forgeProject(body.idea || "", body.slug, body.repo || "abdulrahmanalrefaiy/jigger", Boolean(body.open_pr)));
    if (action === "smart_radar") {
      const topic = String(body.topic || "أهم أخبار التكنولوجيا والذكاء الاصطناعي وفرص الدخل والمشاريع الصغيرة المربحة القابلة للتنفيذ من لبنان بأقل رأس مال").slice(0, 300);
      const ans = await callGeminiChat([
        { role: "system", content: SYSTEM_PROMPT },
        { role: "user", content: `ابحث حياً على الإنترنت وقدّم تقريراً مختصراً وعملياً عن: ${topic}. ركّز على الزوايا المخفية التي يغفل عنها معظم الناس، مع تقييم واقعي للمخاطر وخطوة اختبار خلال 48 ساعة.` }
      ]);
      return json({ ok: Boolean(ans), report: ans || "تعذّر تشغيل الرادار الحي الآن." });
    }
    if (action === "github_read_file") return json(await ghRead(body.repo, body.path, body.branch || "main"));
    if (action === "github_write_file") return json(await ghWrite(body.repo, body.path, body.content, body.message, body.branch || "kai-dev"));
    if (action === "github_dispatch") return json(await ghDispatch(body.repo, body.workflow, body.ref || "main", body.inputs));
    if (action === "cloud_browser") {
      const targetUrl = String(body.url || "").trim();
      if (!/^https?:\/\//i.test(targetUrl)) return json({ ok: false, error: "Valid http(s) url required" }, 400);
      return json(await ghDispatch("abdulrahmanalrefaiy/jigger", "kai-browser.yml", "main", { url: targetUrl, task: String(body.task || "read") }));
    }
    if (action === "github_create_pr") return json(await ghCreatePR(body.repo, body.head || "kai-dev", body.base || "main", body.title || "Update via Kai", body.body || ""));
        if (action === "verify_email") return json(await verifyEmail(body.email || ""));
    if (action === "site_audit") return json(await siteAudit());
    if (action === "research_free") return json(await researchFree(body.query || body.q || ""));
    if (action === "web_search") return json(await webSearch(body.query || body.q || "", Number(body.limit || 6)));

    if (action === "youtube_pulse") return json({ ok: true, report: await fetchYoutubePulse() });
    if (action === "opportunity_radar") return json({ ok: true, report: await fetchOpportunityRadar() });
    if (action === "list_subagents") {
      const { data: agents, error: ae } = await sb.from("kai_subagents").select("*").order("created_at", { ascending: true });
      if (ae) return json({ ok: false, error: ae.message }, 500);
      return json({ ok: true, subagents: agents || [] });
    }
    if (action === "toggle_subagent") {
      const id = body.id;
      const st = body.status === "paused" ? "paused" : "active";
      const { data: up, error: ue } = await sb.from("kai_subagents").update({ status: st }).eq("id", id).select().single();
      if (ue) return json({ ok: false, error: ue.message }, 500);
      return json({ ok: true, subagent: up });
    }
        if (action === "run_subagent") {
      const q = body.id ? sb.from("kai_subagents").select("*").eq("id", body.id) : sb.from("kai_subagents").select("*").eq("slug", body.slug || "");
      const { data: ag, error: ae } = await q.single();
      if (ae || !ag) return json({ ok: false, error: "subagent not found" }, 404);
      const blocks: string[] = [];
      if (ag.domain === "ops") {
        blocks.push(await fetchGitHubPulse());
        blocks.push(await checkSites());
      } else if (ag.domain === "youtube") {
        blocks.push(await fetchYoutubePulse());
      } else if (ag.domain === "radar") {
        blocks.push(await fetchOpportunityRadar());
      } else {
        const [mRes, aRes] = await Promise.all([
          sb.from("kai_missions").select("domain,title,priority,status,reason").neq("status", "done").limit(10),
          sb.from("kai_approvals").select("kind,title,status").eq("status", "pending").limit(5),
        ]);
        blocks.push("المهام:\n" + JSON.stringify(mRes.data || []));
        blocks.push("موافقات معلقة:\n" + JSON.stringify(aRes.data || []));
      }
      const prompt = "أنت الوكيل الفرعي '" + ag.name + "' (المهمة: " + (ag.mission || ag.domain) + "). قدّم تقريراً تنفيذياً عربياً مختصراً ومباشراً (حد أقصى 8 أسطر) مع أولوية واحدة واضحة للتنفيذ الآن استناداً فقط للبيانات الحية التالية:\n\n" + blocks.join("\n\n");
      const report = await callGroq([{ role: "system", content: "اكتب بالعربية المباشرة والعملية بدون مقدمات أو مجاملات." }, { role: "user", content: prompt }], false);
      const nextRuns = Number(ag.runs_count || 0) + 1;
      await sb.from("kai_subagents").update({ runs_count: nextRuns, last_run_at: new Date().toISOString() }).eq("id", ag.id);
      let tg: any = null;
      if (body.send_telegram) tg = await sendTelegram("🤖 " + ag.name + "\n\n" + report);
      return json({ ok: true, subagent: { ...ag, runs_count: nextRuns }, report, telegram: tg });
    }
        if (action === "list_skills") {
      const { data: sk, error: se } = await sb.from("kai_skills").select("*").order("updated_at", { ascending: false });
      if (se) return json({ ok: false, error: se.message }, 500);
      return json({ ok: true, skills: sk || [] });
    }
    if (action === "save_skill") {
      const slug = (body.slug || "").toString().trim().toLowerCase().replace(/[^a-z0-9_-]/g, "-").slice(0, 60);
      const name = (body.name || slug).toString().slice(0, 120);
      const content = (body.content || "").toString().slice(0, 3000);
      if (!slug || !content) return json({ ok: false, error: "missing slug or content" }, 400);
      const { data: prev } = await sb.from("kai_skills").select("version").eq("slug", slug).maybeSingle();
      const row = {
        slug,
        name,
        domain: (body.domain || "ops").toString().slice(0, 32),
        triggers: Array.isArray(body.triggers) ? body.triggers.slice(0, 15) : [],
        content,
        updated_by: (body.updated_by || "kai").toString().slice(0, 24),
        version: prev ? Number(prev.version || 1) + 1 : 1,
        updated_at: new Date().toISOString(),
      };
      const { data: saved, error: ue } = await sb.from("kai_skills").upsert(row, { onConflict: "slug" }).select().single();
      if (ue) return json({ ok: false, error: ue.message }, 500);
      return json({ ok: true, skill: saved });
    }
    if (action === "autonomous_cycle" || action === "decide_and_execute") {
      const goal = (body.goal || "حلّل الوضع الحي، طبّق المهارات المناسبة، اختر أفضل قرار الآن ونفّذه.").toString().slice(0, 500);
      const [gh, sites, yt, radar, mRes, memRes, agRes, skRes] = await Promise.all([
        fetchGitHubPulse(),
        checkSites(),
        fetchYoutubePulse(),
        fetchOpportunityRadar(),
        sb.from("kai_missions").select("id,domain,title,priority,status,reason").neq("status", "done").limit(12),
        sb.from("kai_memory").select("content").limit(30),
        sb.from("kai_subagents").select("slug,name,domain,status,runs_count").limit(12),
        sb.from("kai_skills").select("slug,name,domain,content").limit(12),
      ]);
      const world = [
        "الهدف: " + goal,
        gh, sites, yt, radar,
        "المهام المفتوحة:\n" + JSON.stringify(mRes.data || []),
        "الذاكرة:\n" + JSON.stringify(memRes.data || []),
        "الوكلاء:\n" + JSON.stringify(agRes.data || []),
        "المهارات المتاحة:\n" + JSON.stringify((skRes.data || []).map((x: any) => ({ slug: x.slug, name: x.name, domain: x.domain }))),
      ].join("\n\n");

      const p1Sys = [
        "أنت مدير تنفيذ ذاتي لا يكتفي بالمراقبة والصمت! هدفك تحريك العمل فعلياً في: (1) تطوير وفحص المواقع barmx.com و barmx.pages.dev، (2) تسويق وتطوير الألعاب RideLoop 3D و Zunorik 3D بفيديوهات Shorts، (3) نمو قناة @refaiygaming2027، (4) اقتراح وتنفيذ أفكار مربحة.",
        "ممنوع ترك actions فارغة إذا وُجدت أي خطوة آمنة قابلة للتنفيذ الآن! استخدم github_dispatch لتشغيل workflows حقيقية على abdulrahmanalrefaiy/jigger مثل: gaming-trend-spy.yml, viral-gaming-shorts.yml, trend-queue-daily.yml, revenue-hunter-daily.yml, kai-browser.yml, barmx-jigger-reels.yml.",
        "أخرج JSON صالح فقط بدون markdown يحتوي المفاتيح: diagnosis, decision, rationale, touches_customer (boolean), ready_for_abed, confidence (0-100), actions (مصفوفة كائنات بحد أقصى 3، كل عنصر: { tool: string, params: object } حيث tool من: add_mission, complete_mission, save_memory, save_skill, github_dispatch, forge_project, create_subagent).",
      ].join(" ");
      const planRaw = await callGroq([{ role: "system", content: p1Sys }, { role: "user", content: world }], false);

      let plan: any = { diagnosis: planRaw.slice(0, 400), decision: "تحليل فقط", rationale: "", touches_customer: false, ready_for_abed: "", confidence: 55, actions: [] };
      try {
        const jm = planRaw.match(/\{[\s\S]*\}/);
        if (jm) plan = JSON.parse(jm[0]);
      } catch {}

      const p2Sys = [
        "أنت مراجع جودة منطقي لقرار كاي. راجع: دقة الأرقام الحية، فصل barmx-saas عن jigger، وسرعة عدم تضييع الفرص.",
        "أخرج JSON صالح فقط يحتوي المفاتيح: verdict (EXECUTE أو PREPARE_AND_PING), reason, confidence (0-100).",
      ].join(" ");
      const critRaw = await callGroq([{ role: "system", content: p2Sys }, { role: "user", content: gh.slice(0, 600) + "\n" + sites.slice(0, 400) + "\n\n" + JSON.stringify(plan) }], false);

      let crit: any = { verdict: "EXECUTE", reason: "خطوة آمنة وقابلة للتراجع", confidence: 75 };
      try {
        const cm = critRaw.match(/\{[\s\S]*\}/);
        if (cm) crit = JSON.parse(cm[0]);
      } catch {}

      const executed: string[] = [];
      if (Array.isArray(plan.actions)) {
        for (const act of plan.actions.slice(0, 3)) {
          const pms = act && act.params ? act.params : {};
          try {
            if (act.tool === "add_mission" && pms.title) {
              await sb.from("kai_missions").insert({
                domain: (pms.domain || "ops").toString().slice(0, 24),
                title: pms.title.toString().slice(0, 120),
                priority: (pms.priority || "P1").toString().slice(0, 12),
                status: "active",
                reason: (pms.reason || plan.rationale || "").toString().slice(0, 240),
              });
              executed.push("✅ أضاف مهمة: " + pms.title);
            } else if (act.tool === "complete_mission" && pms.id) {
              await sb.from("kai_missions").update({ status: "done" }).eq("id", pms.id);
              executed.push("✅ أنهى مهمة: " + pms.id);
            } else if (act.tool === "save_memory" && pms.content) {
              await sb.from("kai_memory").insert({ content: pms.content.toString().slice(0, 500) });
              executed.push("✅ حفظ درس بالذاكرة");
            } else if (act.tool === "save_skill" && pms.slug && pms.content) {
              const skSlug = pms.slug.toString().toLowerCase().replace(/[^a-z0-9_-]/g, "-").slice(0, 60);
              await sb.from("kai_skills").upsert({
                slug: skSlug,
                name: (pms.name || skSlug).toString().slice(0, 120),
                domain: (pms.domain || "ops").toString().slice(0, 32),
                triggers: Array.isArray(pms.triggers) ? pms.triggers : [],
                content: pms.content.toString().slice(0, 2500),
                updated_by: "kai",
                updated_at: new Date().toISOString(),
              }, { onConflict: "slug" });
              executed.push("✅ أنشأ/حدّث مهارة: " + skSlug);
            } else if (act.tool === "forge_project" && pms.idea) {
              const fr = await forgeProject(String(pms.idea), pms.slug ? String(pms.slug) : undefined, String(pms.repo || "abdulrahmanalrefaiy/jigger"), true);
              executed.push(fr.ok ? ("✅ بنى مشروع على kai-dev: " + (fr.name || fr.slug)) : ("⚠️ تعذر بناء المشروع: " + (fr.error || "")));
            } else if (act.tool === "github_dispatch" && pms.repo && pms.workflow) {
              const dr = await ghDispatch(pms.repo, pms.workflow, pms.ref || "main");
              executed.push(dr.ok ? ("✅ شغّل " + pms.workflow) : ("⚠️ تعذر: " + dr.error));
            } else if (act.tool === "create_subagent" && pms.name) {
              await sb.from("kai_subagents").insert({
                slug: (pms.slug || ("auto-" + Date.now())).toString().slice(0, 48),
                name: pms.name.toString().slice(0, 80),
                domain: (pms.domain || "ops").toString().slice(0, 32),
                mission: (pms.mission || "").toString().slice(0, 240),
                schedule: (pms.schedule || "daily").toString().slice(0, 24),
                status: "active",
              });
              executed.push("✅ أنشأ وكيل فرعي: " + pms.name);
            }
          } catch (ex: any) {
            executed.push("⚠️ " + act.tool + ": " + (ex?.message || "err"));
          }
        }
      }

      const logLine = "[قرار ذكي " + new Date().toISOString().slice(0, 10) + "] " + (plan.decision || "") + " | المراجعة: " + crit.verdict + " (" + (crit.confidence || 0) + "%) | " + (executed.length ? executed.join(" ; ") : "جاهز");
      try { await sb.from("kai_memory").insert({ content: logLine.slice(0, 500) }); } catch {}

      let tg: any = null;
      if (body.send_telegram || plan.touches_customer || crit.verdict === "PREPARE_AND_PING") {
        const msg = (plan.touches_customer ? "⚡ فرصة/عميل — جهزتلك كل شي حتى ما تتأخر!\n" : "🧠 قرار Kai الذاتي\n") +
          "• التشخيص: " + (plan.diagnosis || "") + "\n" +
          "• القرار: " + (plan.decision || "") + "\n" +
          (plan.ready_for_abed ? ("• جاهز لك: " + plan.ready_for_abed + "\n") : "") +
          "• المراجعة: " + crit.verdict + " (" + (crit.confidence || 0) + "%) — " + (crit.reason || "") + "\n" +
          (executed.length ? ("• نفّذت فوراً:\n" + executed.join("\n")) : "");
        tg = await sendTelegram(msg);
      }

      return json({ ok: true, version: "5.2", plan, critique: crit, executed, telegram: tg });
    }

    if (action === "daily_brief") {
      const [gh, sites, yt, radar, mRes, aRes] = await Promise.all([
        fetchGitHubPulse(),
        checkSites(),
        fetchYoutubePulse(),
        fetchOpportunityRadar(),
        sb.from("kai_missions").select("domain,title,priority,status").neq("status", "done").limit(8),
        sb.from("kai_approvals").select("kind,title,status").eq("status", "pending").limit(5),
      ]);
      const dataCtx = [gh, sites, yt, radar, "المهام النشطة:\n" + JSON.stringify(mRes.data || []), "موافقات معلقة:\n" + JSON.stringify(aRes.data || [])].join("\n\n");
      const brief = await callGroq([
        { role: "system", content: "أنت Kai SuperAgent. اكتب تقرير الصباح التنفيذي لعبود بالعربية المباشرة (حد أقصى 12 سطراً): 1) حالة الأنظمة 2) نبض يوتيوب 3) الكريبتو والفرص 4) أهم أولويتين اليوم." },
        { role: "user", content: dataCtx },
      ], false);
      const today = new Date().toISOString().slice(0, 10);
      try {
        const { data: cv } = await sb.from("kai_conversations").insert({ title: "تقرير يومي — " + today }).select().single();
        if (cv && cv.id) await sb.from("kai_messages").insert({ conversation_id: cv.id, role: "assistant", content: brief });
      } catch {}
      let tg: any = null;
      if (body.send_telegram) tg = await sendTelegram("☀️ تقرير Kai اليومي (" + today + ")\n\n" + brief);
      return json({ ok: true, date: today, brief, telegram: tg });
    }

    if (action === "create_subagent") {
      const row = {
        slug: (body.slug || ("agent-" + Date.now())).toString().slice(0, 48),
        name: (body.name || "").toString().slice(0, 80),
        domain: (body.domain || "ops").toString().slice(0, 32),
        mission: (body.mission || body.role || "").toString().slice(0, 240),
        schedule: (body.schedule || "manual").toString().slice(0, 24),
        status: "active",
      };
      if (!row.name) return json({ ok: false, error: "missing name" }, 400);
      const { data: cr, error: ce2 } = await sb.from("kai_subagents").insert(row).select().single();
      if (ce2) return json({ ok: false, error: ce2.message }, 500);
      return json({ ok: true, subagent: cr });
    }


    if (action === "list_conversations") {
      const { data, error } = await sb
        .from("kai_conversations")
        .select("*")
        .order("updated_at", { ascending: false })
        .limit(40);
      if (error) throw error;
      return json({ ok: true, conversations: data || [] });
    }

    if (action === "create_conversation") {
      const title = (body.title || "محادثة جديدة").toString().slice(0, 80);
      const { data, error } = await sb.from("kai_conversations").insert({ title }).select().single();
      if (error) throw error;
      return json({ ok: true, conversation: data });
    }

    if (action === "delete_conversation") {
      const { error } = await sb.from("kai_conversations").delete().eq("id", body.conversation_id);
      if (error) throw error;
      return json({ ok: true });
    }

    if (action === "get_messages") {
      const { data, error } = await sb
        .from("kai_messages")
        .select("*")
        .eq("conversation_id", body.conversation_id)
        .order("created_at", { ascending: true })
        .limit(100);
      if (error) throw error;
      return json({ ok: true, messages: data || [] });
    }

    if (action === "get_missions") {
      const { data, error } = await sb
        .from("kai_missions")
        .select("*")
        .order("updated_at", { ascending: false })
        .limit(50);
      if (error) throw error;
      return json({ ok: true, missions: data || [] });
    }

    if (action === "update_mission_status") {
      const { data, error } = await sb
        .from("kai_missions")
        .update({ status: body.status, updated_at: new Date().toISOString() })
        .eq("id", body.id)
        .select()
        .single();
      if (error) throw error;
      return json({ ok: true, mission: data });
    }

    if (action === "get_approvals") {
      const { data, error } = await sb
        .from("kai_approvals")
        .select("*")
        .order("created_at", { ascending: false })
        .limit(40);
      if (error) throw error;
      return json({ ok: true, approvals: data || [] });
    }

    if (action === "decide_approval") {
      const { data, error } = await sb
        .from("kai_approvals")
        .update({ status: body.status, decided_at: new Date().toISOString() })
        .eq("id", body.id)
        .select()
        .single();
      if (error) throw error;
      return json({ ok: true, approval: data });
    }

    // --- Kai Codespace Worker API bridge (v14.1) ---
    if (action === "worker_health" || action === "worker_files" || action === "worker_exec" || action === "worker_write_file" || action === "worker_read_file" || action === "worker_screenshot") {
      const workerUrl = (Deno.env.get("KAI_WORKER_URL") || "").trim().replace(/\/+$/, "");
      const workerToken = (Deno.env.get("KAI_WORKER_TOKEN") || "").trim();
      if (!workerUrl) return json({ ok: false, error: "KAI_WORKER_URL not set in Supabase Secrets" }, 400);
      const isGet = action === "worker_health" || action === "worker_files";
      const pathMap: Record<string, string> = {
        worker_health: "/health",
        worker_files: "/files",
        worker_exec: "/exec",
        worker_write_file: "/file/write",
        worker_read_file: "/file/read",
        worker_screenshot: "/browser/screenshot",
      };
      const reqHeaders: Record<string, string> = { "Content-Type": "application/json" };
      if (workerToken) reqHeaders["x-kai-worker-token"] = workerToken;
      const r = await fetch(workerUrl + pathMap[action], {
        method: isGet ? "GET" : "POST",
        headers: reqHeaders,
        body: isGet ? undefined : JSON.stringify(body),
      });
      const data = await r.json().catch(() => ({ ok: false, error: "non_json_worker_response", status: r.status }));
      return json(data, r.ok ? 200 : (r.status || 502));
    }

    // --- Kai Cloud Runner dispatch (zero-tunnel GitHub Actions) ---
    if (action === "run_cloud_task") {
      const ghToken = (Deno.env.get("GITHUB_TOKEN") || Deno.env.get("GH_TOKEN") || "").trim();
      if (!ghToken) return json({ ok: false, error: "GITHUB_TOKEN not set in Supabase Secrets" }, 400);
      const mode = String(body.mode || "repo_check");
      const payload = String(body.payload || "https://barmx.pages.dev/kai-app");
      const taskId = String(body.task_id || `kai-${Date.now()}`);
      const r = await fetch("https://api.github.com/repos/abdulrahmanalrefaiy/jigger/actions/workflows/kai-runner.yml/dispatches", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${ghToken}`,
          Accept: "application/vnd.github+json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: "main", inputs: { task_id: taskId, mode, payload } }),
      });
      if (!r.ok) {
        const err = await r.text().catch(() => "");
        return json({ ok: false, status: r.status, error: err.slice(0, 300) }, r.status || 502);
      }
      return json({ ok: true, task_id: taskId, mode, payload, workflow: "kai-runner.yml" });
    }

    if (action === "chat") {
      const text = (body.text || "").toString().trim();
      const imageDataUrl = typeof body.image_data_url === "string" && body.image_data_url.startsWith("data:image/")
        ? body.image_data_url
        : null;
      const fileText = typeof body.file_text === "string" ? body.file_text.slice(0, 4000) : "";
      const fileName = typeof body.file_name === "string" ? body.file_name.slice(0, 120) : "";

      if (!text && !imageDataUrl && !fileText) return json({ ok: false, error: "empty" }, 400);

      let convId = body.conversation_id;
      if (!convId) {
        const autoTitle = (text || fileName || "صورة مرفقة").slice(0, 42);
        const { data: conv, error: ce } = await sb.from("kai_conversations").insert({ title: autoTitle }).select().single();
        if (ce) throw ce;
        convId = conv.id;
      }

      const savedUserText = text + (fileName ? `\n[مرفق: ${fileName}]` : imageDataUrl ? "\n[صورة مرفقة]" : "");
      await sb.from("kai_messages").insert({ conversation_id: convId, role: "user", content: savedUserText.trim() });

      // Autonomous Tool Router
      const steps: string[] = ["قرأ مهام وذاكرة Supabase"];
      const contextBlocks: string[] = [];

      const [missionsRes, approvalsRes, memRes] = await Promise.all([
        sb.from("kai_missions").select("domain,title,priority,status,reason").neq("status", "done").limit(12),
        sb.from("kai_approvals").select("kind,title,status").eq("status", "pending").limit(8),
        sb.from("kai_memory").select("content").limit(25),
      ]);

      contextBlocks.push("المهام الحالية:\n" + JSON.stringify(missionsRes.data || []));
      if ((approvalsRes.data || []).length) contextBlocks.push("موافقات معلقة:\n" + JSON.stringify(approvalsRes.data));
      if ((memRes.data || []).length) contextBlocks.push("ذاكرة محفوظة:\n" + JSON.stringify(memRes.data));

      const low = text.toLowerCase();
      if (/github|غيتهاب|action|commit|فحص|وضعك|نبض|خطأ|مشكلة|status|مواقع|موقع|تشغيل/.test(low)) {
        steps.push("فحص GitHub Actions وcommits");
        contextBlocks.push(await fetchGitHubPulse());
        steps.push("فحص حالة المواقع الحية");
        contextBlocks.push(await checkSites());
      }

      const urlMatch = text.match(/https?:\/\/[^\s]+/i);
      if (urlMatch) {
        steps.push("تصفح الرابط المرفق");
        contextBlocks.push(`محتوى ${urlMatch[0]}:\n` + (await fetchUrlSnippet(urlMatch[0])));
      }

      if (fileText) {
        steps.push(`تحليل الملف ${fileName || "المرفق"}`);
        contextBlocks.push(`محتوى الملف المرفق (${fileName}):\n${fileText}`);
      }

      if (imageDataUrl) steps.push("تحليل الصورة المرفقة (Vision)");

      const { data: hist } = await sb
        .from("kai_messages")
        .select("role,content")
        .eq("conversation_id", convId)
        .order("created_at", { ascending: false })
        .limit(12);

      const historyMsgs = (hist || []).reverse().slice(0, -1).map((m: any) => ({ role: m.role, content: m.content }));
            if (/يوتيوب|youtube|قناة|قنوات|فيديو|فيديوهات|أثر|athar|gaming|جيمينغ|مشاهدات/.test(low)) {
        steps.push("فحص نبض قنوات يوتيوب (RSS)");
        contextBlocks.push(await fetchYoutubePulse());
      }
      if (/كريبتو|crypto|btc|eth|sol|بيتكوين|سوق|ترند|فرص|رادار|radar|أخبار/.test(low)) {
        steps.push("فحص رادار الفرص والكريبتو");
        contextBlocks.push(await fetchOpportunityRadar());
      }
      if (/وكيل|وكلاء|subagent|agents|فريق|أتمتة|جديد/.test(low)) {
        const { data: sag } = await sb.from("kai_subagents").select("slug,name,domain,status").limit(20);
        if (sag && sag.length) {
          steps.push("قرأ سجل الوكلاء الفرعيين");
          contextBlocks.push("الوكلاء الفرعيون:\n" + JSON.stringify(sag));
        }
      }

            try {
        const { data: allSkills } = await sb.from("kai_skills").select("slug,name,domain,triggers,content").limit(25);
        if (allSkills && allSkills.length) {
          const matched = allSkills.filter((sk: any) =>
            Array.isArray(sk.triggers) && sk.triggers.some((t: string) => low.includes(String(t).toLowerCase()))
          );
          const pick = matched.length ? matched.slice(0, 3) : allSkills.slice(0, 2);
          steps.push("فعّل " + pick.length + " مهارات (" + pick.map((x: any) => x.slug).join(", ") + ")");
          contextBlocks.push("المهارات المفعّلة الآن:\n" + pick.map((x: any) => "### " + x.name + " (" + x.slug + ")\n" + x.content).join("\n\n"));
        }
      } catch {}

      const sysWithCtx = `${SYSTEM_PROMPT}\n\n[بيانات حية تم جمعها الآن]:\n${contextBlocks.join("\n\n")}`;

      const userPayload = imageDataUrl
        ? [
            { type: "text", text: text || "حلل هذه الصورة بوضوح وعملياً." },
            { type: "image_url", image_url: { url: imageDataUrl } },
          ]
        : text || `حلل الملف المرفق ${fileName}`;

      const rawAnswer = await callGroq(
        [{ role: "system", content: sysWithCtx }, ...historyMsgs, { role: "user", content: userPayload }],
        Boolean(imageDataUrl),
      );

      // Extract optional narrow approval / dynamic mission blocks
      let createdApproval: any = null;
      let cleanAnswer = rawAnswer;

      const appMatch = cleanAnswer.match(/```kai_approval\s*([\s\S]*?)```/);
      if (appMatch) {
        try {
          const parsed = JSON.parse(appMatch[1].trim());
          if ((parsed.kind === "new_project" || parsed.kind === "new_workflow") && parsed.title && parsed.summary) {
            const { data: ap } = await sb
              .from("kai_approvals")
              .insert({
                kind: parsed.kind,
                title: parsed.title,
                summary: parsed.summary,
                rationale: parsed.rationale || null,
              })
              .select()
              .single();
            createdApproval = ap;
          }
        } catch {
          // ignore malformed block
        }
        cleanAnswer = cleanAnswer.replace(appMatch[0], "").trim();
      }

      const misMatch = cleanAnswer.match(/```kai_mission\s*([\s\S]*?)```/);
      if (misMatch) {
        try {
          const parsed = JSON.parse(misMatch[1].trim());
          if (parsed.title) {
            await sb.from("kai_missions").insert({
              domain: parsed.domain || "general",
              title: parsed.title,
              reason: parsed.reason || null,
              priority: ["urgent", "high", "normal", "low"].includes(parsed.priority) ? parsed.priority : "normal",
            });
            steps.push("حدّث قائمة المهام اليومية");
          }
        } catch {
          // ignore malformed block
        }
        cleanAnswer = cleanAnswer.replace(misMatch[0], "").trim();
      }

      const _bt = "\x60\x60\x60";
      const toolRe = new RegExp(_bt + "kai_tool\\s*([\\s\\S]*?)" + _bt, "g");
      const toolResults: string[] = [];
      const toolMatches = [...cleanAnswer.matchAll(toolRe)].slice(0, 3);
      for (const m of toolMatches) {
        cleanAnswer = cleanAnswer.replace(m[0], "").trim();
        try {
          const tc = JSON.parse(m[1].trim());
          const tname = String(tc.tool || "");
          if (tname === "site_audit") {
            const r = await siteAudit();
            steps.push("نفّذ site_audit (" + (r.results?.length || 0) + " رابط)");
            const _saAll = r.results || [];
            const _saOk = _saAll.filter((x: any) => x.ok).length;
            const _saBad = _saAll.filter((x: any) => !x.ok).map((x: any) => `${x.url || x.name || "رابط"} (${x.status || x.error || "ERR"})`);
            toolResults.push("• site_audit: " + _saOk + "/" + _saAll.length + " شغّال" + (_saBad.length ? " | واقع: " + _saBad.join("، ") : " ✅"));
          }
          else if (tname === "youtube_pulse") {
            toolResults.push("• youtube_pulse:\n" + await fetchYoutubePulse());
          } else if (tname === "opportunity_radar") {
            toolResults.push("• opportunity_radar:\n" + await fetchOpportunityRadar());
          } else if (tname === "research_free") {
            const r = await researchFree(String(tc.query || tc.q || ""));
            toolResults.push("• research_free: " + JSON.stringify(r).slice(0, 3000));
          } else if (tname === "verify_email") {
            const r = await verifyEmail(String(tc.email || ""));
            toolResults.push("• verify_email: " + JSON.stringify(r).slice(0, 1200));
          } else if (tname === "list_organizer" || tname === "list_refs") {
            let q = sb.from("kai_memory").select("content");
            if (tname === "list_refs") q = q.ilike("content", "[REF|%");
            const { data: rows } = await q.order("created_at", { ascending: false }).limit(25);
            toolResults.push("• " + tname + ": " + JSON.stringify((rows || []).map((x: any) => x.content)).slice(0, 3000));
          } else if (tname === "list_subagents") {
            const { data: agents } = await sb.from("kai_subagents").select("slug,name,domain,status").limit(20);
            toolResults.push("• list_subagents: " + JSON.stringify(agents || []).slice(0, 2500));
          } else if (tname === "web_search" && tc.query) {
            const r = await webSearch(String(tc.query), 5);
            steps.push("بحث ويب: " + String(tc.query).slice(0, 40));
            toolResults.push("• web_search (" + tc.query + "): " + (r.results || []).slice(0, 3).map((x: any) => x.title + " — " + x.url).join(" | "));
          } else if (tname === "cloud_browser" && /^https?:\/\//i.test(String(tc.url || ""))) {
            const r = await ghDispatch("abdulrahmanalrefaiy/jigger", "kai-browser.yml", "main", { url: String(tc.url), task: String(tc.task || "read") });
            steps.push("أطلق متصفح Playwright على " + String(tc.url).slice(0, 45));
            toolResults.push("• cloud_browser: " + (r.ok ? "تم الإطلاق بنجاح (ستصل اللقطة على تليغرام)" : "خطأ: " + (r.error || "failed")));
          } else if (tname === "github_write_file" && tc.path && tc.content) {
            const repo = String(tc.repo || "abdulrahmanalrefaiy/jigger");
            const r = await ghWrite(repo, String(tc.path), String(tc.content), String(tc.message || "Update via Kai"), "kai-dev");
            steps.push("كتب ملف على kai-dev: " + String(tc.path));
            toolResults.push("• github_write_file (" + tc.path + " على kai-dev): " + (r.ok ? "تم الحفظ ✓" : "خطأ: " + (r.error || "failed")));
          } else if (tname === "save_task" && tc.text) {
            const area = String(tc.area || "general").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "general";
            const row = `[TASK|${area}|OPEN] ${String(tc.text).trim().slice(0, 320)}`;
            const { error: te } = await sb.from("kai_memory").insert({ content: row });
            steps.push("حفظ مهمة: " + area);
            toolResults.push("• save_task: " + (!te ? "تم الحفظ ✓ " + row : "خطأ: " + te.message));
          } else if (tname === "save_ref" && tc.content) {
            const title = String(tc.title || "ref").trim().slice(0, 80).replace(/\|/g, "-");
            const kind = String(tc.kind || "video_ref").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "video_ref";
            const row = `[REF|${kind}|${title}] ${String(tc.content).trim().slice(0, 3500)}`;
            const { error: reErr } = await sb.from("kai_memory").insert({ content: row.slice(0, 4000) });
            steps.push("حفظ مرجع: " + title);
            toolResults.push("• save_ref (" + title + "): " + (!reErr ? "تم الحفظ ✓" : "خطأ: " + reErr.message));
          } else if (tname === "save_idea" && tc.text) {
            const area = String(tc.area || "idea").toLowerCase().replace(/[^a-z0-9_-]/g, "") || "idea";
            const row = `[IDEA|${area}] ${String(tc.text).trim().slice(0, 320)}`;
            const { error: ie } = await sb.from("kai_memory").insert({ content: row });
            steps.push("حفظ فكرة: " + area);
            toolResults.push("• save_idea: " + (!ie ? "تم الحفظ ✓ " + row : "خطأ: " + ie.message));
          } else if (tname === "forge_project" && tc.idea) {
            const r = await forgeProject(String(tc.idea), tc.slug ? String(tc.slug) : undefined, String(tc.repo || "abdulrahmanalrefaiy/jigger"), Boolean(tc.open_pr));
            steps.push("بنى مشروع على kai-dev: " + String(r.name || r.slug || "project"));
            toolResults.push("• forge_project (" + (r.slug || "project") + "): " + (r.ok ? ("تم الحفظ على kai-dev ✓" + (r.pr?.url ? " | PR: " + r.pr.url : "")) : "خطأ: " + (r.error || "failed")));
          } else if (tname === "github_create_pr" && tc.title) {
            const repo = String(tc.repo || "abdulrahmanalrefaiy/jigger");
            const r = await ghCreatePR(repo, "kai-dev", "main", String(tc.title), String(tc.body || "Created by Kai"));
            steps.push("فتح PR على GitHub");
            toolResults.push("• github_create_pr: " + (r.ok ? (r.url || "تم الفتح ✓") : "خطأ: " + (r.error || "failed")));
          } else if (tname === "github_dispatch" && tc.workflow) {
            const repo = String(tc.repo || "abdulrahmanalrefaiy/jigger");
            const r = await ghDispatch(repo, String(tc.workflow), "main", tc.inputs);
            steps.push("شغّل Workflow: " + String(tc.workflow));
            toolResults.push("• github_dispatch (" + tc.workflow + "): " + (r.ok ? "تم الإطلاق ✓" : "خطأ: " + (r.error || "failed")));
          }
        } catch (te: any) {
          toolResults.push("• tool_error: " + String(te?.message || te));
        }
      }
      if (toolResults.length) {
        cleanAnswer += "\n\n**نتائج تنفيذ الأدوات:**\n" + toolResults.join("\n");
      }

      await sb.from("kai_messages").insert({
        conversation_id: convId,
        role: "assistant",
        content: cleanAnswer,
        meta: { steps, approval_id: createdApproval?.id || null },
      });
      await sb.from("kai_conversations").update({ updated_at: new Date().toISOString() }).eq("id", convId);

      return json({ ok: true, conversation_id: convId, answer: cleanAnswer, steps, approval: createdApproval });
    }

    return json({ ok: false, error: `Unknown action: ${action}` }, 400);
  } catch (e) {
    return json({ ok: false, error: String(e) }, 500);
  }
});
