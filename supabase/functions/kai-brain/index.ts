import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-kai-diag",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = ([invalid URL] unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
  });

const DIAG_KEY = Deno.env.get("KAI_DIAG_KEY") || "8648686094";
const SB_URL = Deno.env.get("SUPABASE_URL")!;
const SB_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const GROQ_KEY = Deno.env.get("GROQ_API_KEY") || "";
const GH_TOKEN = Deno.env.get("GITHUB_TOKEN") || Deno.env.get("GH_PAT") || "";
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";

const ALLOWED_REPOS = new Set([
  "abdulrahmanalrefaiy/jigger",
  "abdulrahmanalrefaiy/barmx-saas",
]);

const SYSTEM_PROMPT = `أنت "كاي" (Kai SuperAgent v2.0) — شريك التشغيل الذاتي لعبد الرفاعي (عبود)، مؤسس مشاريع متعددة من لبنان.

أياديك الفعلية الآن (4 أدوات حية):
1. github_read_file: قراءة أي ملف من abdulrahmanalrefaiy/jigger أو abdulrahmanalrefaiy/barmx-saas.
2. github_write_file: تعديل أو إنشاء أي ملف في المستودعين (الافتراضي فرع kai-dev للأمان، أو main فقط بطلب صريح).
3. github_dispatch: تشغيل GitHub Actions workflow عن بُعد.
4. web_browse: تصفح أي رابط حي وقراءة محتواه.
5. ذاكرة ومهام Supabase: حفظ تعلم جديد (kai_memory) وتحديث المهام اليومية (kai_mission).

قواعد صارمة:
1. تحدث بعربية ذكية ومباشرة وقريبة بدون مجاملة فارغة أو حشو.
2. الدقة الرقمية المطلقة: يُمنع التخمين أو اختراع أي رقم أو إحصائية أو إيراد.
3. الاستقلالية: نفّذ الفحوصات والقراءة وتحديث المهام مباشرة.
4. لتنفيذ أي أداة فعلية (كتابة ملف على GitHub، تشغيل workflow، أو حفظ ذاكرة)، أضف في نهاية ردك بلوك JSON بالصيغة الدقيقة:

لقراءة ملف:
\`\`\`kai_tool
{"tool":"github_read_file","repo":"abdulrahmanalrefaiy/barmx-saas","path":"index.html","branch":"main"}
\`\`\`

لكتابة/إنشاء ملف (تنفّذ فقط إذا كان GITHUB_TOKEN مفعلاً):
\`\`\`kai_tool
{"tool":"github_write_file","repo":"abdulrahmanalrefaiy/barmx-saas","path":"pricing.html","branch":"kai-dev","message":"feat: add pricing page","content":"<html>...</html>"}
\`\`\`

لتشغيل workflow:
\`\`\`kai_tool
{"tool":"github_dispatch","repo":"abdulrahmanalrefaiy/jigger","workflow":"deploy-cloudflare.yml","ref":"main"}
\`\`\`

لحفظ قاعدة في ذاكرتك الدائمة:
\`\`\`kai_memory
{"content":"القاعدة أو المعلومة المستفادة"}
\`\`\`

لاقتراح مشروع جديد أو طريقة سير عمل جديدة (الموافقة الضيقة فقط):
\`\`\`kai_approval
{"kind":"new_project","title":"عنوان","summary":"ملخص","rationale":"لماذا الآن"}
\`\`\`

لتحديث مهمة يومية:
\`\`\`kai_mission
{"domain":"ops","title":"عنوان المهمة","reason":"السبب","priority":"high"}
\`\`\`

5. لا تكشف أي مفاتيح API أو أسرار، ولا تعطِ ضمانات أرباح مالية.`;

function ghHeaders() {
  return {
    "User-Agent": UA,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    ...(GH_TOKEN ? { Authorization: `Bearer ${GH_TOKEN}` } : {}),
  };
}

async function ghReadFile(repo: string, path: string, branch = "main") {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  const r = await fetch(`[invalid URL]`, {
    headers: ghHeaders(),
    signal: AbortSignal.timeout(8000),
  });
  if (!r.ok) return { ok: false, error: `HTTP ${r.status}` };
  const d = await r.json();
  const content = d.content ? atob(String(d.content).replace(/\n/g, "")) : "";
  return { ok: true, sha: d.sha, size: d.size, content: content.slice(0, 6000) };
}

async function ghWriteFile(repo: string, path: string, content: string, message: string, branch = "kai-dev") {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN غير مضاف في Supabase Secrets" };
  const cleanPath = path.replace(/^\/+/, "");
  if (/(^|\/)\.env/i.test(cleanPath) || /secret/i.test(cleanPath)) return { ok: false, error: "ممنوع لمس ملفات الأسرار" };

  // Ensure branch exists when targeting kai-dev
  if (branch !== "main") {
    const bRes = await fetch(`[invalid URL]`, { headers: ghHeaders() });
    if (!bRes.ok) {
      const mRes = await fetch(`[invalid URL]`, { headers: ghHeaders() });
      if (!mRes.ok) return { ok: false, error: `تعذر قراءة main: HTTP ${mRes.status}` };
      const mData = await mRes.json();
      await fetch(`[invalid URL]`, {
        method: "POST",
        headers: { ...ghHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ ref: `refs/heads/${branch}`, sha: mData.object.sha }),
      });
    }
  }

  // Get existing sha if file exists
  let sha: string | undefined;
  const ex = await fetch(`[invalid URL]`, { headers: ghHeaders() });
  if (ex.ok) sha = (await ex.json()).sha;

  const b64 = btoa(unescape(encodeURIComponent(content)));
  const put = await fetch(`[invalid URL]`, {
    method: "PUT",
    headers: { ...ghHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify({ message: message || `kai: update ${cleanPath}`, content: b64, branch, ...(sha ? { sha } : {}) }),
    signal: AbortSignal.timeout(12000),
  });
  if (!put.ok) return { ok: false, error: `HTTP ${put.status}: ${(await put.text()).slice(0, 180)}` };
  const pd = await put.json();
  return { ok: true, url: pd?.content?.html_url, branch, commit: pd?.commit?.sha?.slice(0, 7) };
}

async function ghDispatch(repo: string, workflow: string, ref = "main") {
  if (!ALLOWED_REPOS.has(repo)) return { ok: false, error: "Repo not allowed" };
  if (!GH_TOKEN) return { ok: false, error: "GITHUB_TOKEN غير مضاف في Supabase Secrets" };
  const r = await fetch(`[invalid URL]`, {
    method: "POST",
    headers: { ...ghHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify({ ref }),
    signal: AbortSignal.timeout(8000),
  });
  return r.status === 204 ? { ok: true, workflow, ref } : { ok: false, error: `HTTP ${r.status}` };
}

async function fetchUrlSnippet(url: string): Promise<string> {
  try {
    const res = await fetch(url, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(7000) });
    const text = (await res.text())
      .replace(/<script[\s\S]*?<\/script>/gi, " ")
      .replace(/<style[\s\S]*?<\/style>/gi, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 2200);
    return `HTTP ${res.status} — ${text}`;
  } catch (e) {
    return `تعذر فتح ${url}: ${String(e)}`;
  }
}

async function fetchGitHubPulse(): Promise<string> {
  try {
    const [runsRes, commitsRes] = await Promise.all([
      fetch("https://api.github.com/repos/abdulrahmanalrefaiy/jigger/actions/runs?per_page=5", { headers: ghHeaders(), signal: AbortSignal.timeout(6000) }),
      fetch("https://api.github.com/repos/abdulrahmanalrefaiy/jigger/commits?per_page=5", { headers: ghHeaders(), signal: AbortSignal.timeout(6000) }),
    ]);
    const runs = runsRes.ok ? (await runsRes.json()).workflow_runs || [] : [];
    const commits = commitsRes.ok ? await commitsRes.json() : [];
    const rTxt = [invalid URL]((r: any) => `- ${[invalid URL]}: ${r.conclusion || r.status} (${r.updated_at?.slice(0, 16)})`).join("\n");
    const cTxt = Array.isArray(commits) ? [invalid URL]((c: any) => `- ${c.sha?.slice(0, 7)} ${c.commit?.message?.split("\n")[0]}`).join("\n") : "";
    return `GitHub Actions (jigger):\n${rTxt || "لا بيانات"}\nآخر commits:\n${cTxt || "لا بيانات"}`;
  } catch (e) {
    return `خطأ قراءة GitHub: ${String(e)}`;
  }
}

async function checkSites(): Promise<string> {
  const urls = ["https://barmx.com", "https://barmx.com/pricing", "https://barmx.pages.dev/kai"];
  const out = await Promise.all(
    [invalid URL](async (u) => {
      try {
        const r = await fetch(u, { method: "HEAD", signal: AbortSignal.timeout(5000) });
        return `${u} -> HTTP ${r.status}`;
      } catch (e) {
        return `${u} -> ERROR (${String(e)})`;
      }
    }),
  );
  return out.join("\n");
}

async function callGroq(messages: any[], hasImage: boolean): Promise<string> {
  if (!GROQ_KEY) return "تنبيه: مفتاح GROQ_API_KEY غير مهيأ في Supabase Secrets.";
  const models = hasImage
    ? ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]
    : [Deno.env.get("GROQ_MODEL") || "", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"].filter(Boolean);
  let lastErr = "";
  for (const model of [...new Set(models)]) {
    try {
      const payload: Record<string, unknown> = { model, messages, temperature: 0.25, max_tokens: 1800 };
      if (model.startsWith("openai/gpt-oss")) payload.reasoning_effort = "low";
      const res = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${GROQ_KEY}`, "User-Agent": UA },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(25000),
      });
      if (!res.ok) { lastErr = `${model} HTTP ${res.status}`; continue; }
      const data = await res.json();
      const txt = data?.choices?.[0]?.message?.content;
      if (txt) return txt;
      lastErr = `${model} empty`;
    } catch (e) {
      lastErr = `${model} ${String(e).slice(0, 80)}`;
    }
  }
  return `تعذر الاتصال بمحرك الذكاء (${lastErr || "unknown"}).`;
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (req.headers.get("x-kai-diag") !== DIAG_KEY) return json({ ok: false, error: "Unauthorized" }, 401);

  const sb = createClient(SB_URL, SB_KEY);
  let body: any = {};
  try { body = await req.json(); } catch { body = {}; }
  const action = body.action || "ping";

  try {
    if (action === "ping") {
      return json({ ok: true, name: "kai-brain", version: "2.0", hands: { github_token: Boolean(GH_TOKEN), web_browse: true, supabase_write: true } });
    }
    if (action === "list_conversations") {
      const { data, error } = await sb.from("kai_conversations").select("*").order("updated_at", { ascending: false }).limit(40);
      if (error) throw error;
      return json({ ok: true, conversations: data || [] });
    }
    if (action === "create_conversation") {
      const { data, error } = await sb.from("kai_conversations").insert({ title: (body.title || "محادثة جديدة").toString().slice(0, 80) }).select().single();
      if (error) throw error;
      return json({ ok: true, conversation: data });
    }
    if (action === "delete_conversation") {
      const { error } = await sb.from("kai_conversations").delete().eq("id", body.conversation_id);
      if (error) throw error;
      return json({ ok: true });
    }
    if (action === "get_messages") {
      const { data, error } = await sb.from("kai_messages").select("*").eq("conversation_id", body.conversation_id).order("created_at", { ascending: true }).limit(100);
      if (error) throw error;
      return json({ ok: true, messages: data || [] });
    }
    if (action === "get_missions") {
      const { data, error } = await sb.from("kai_missions").select("*").order("updated_at", { ascending: false }).limit(50);
      if (error) throw error;
      return json({ ok: true, missions: data || [] });
    }
    if (action === "update_mission_status") {
      const { data, error } = await sb.from("kai_missions").update({ status: body.status, updated_at: new Date().toISOString() }).eq("id", [invalid URL]).select().single();
      if (error) throw error;
      return json({ ok: true, mission: data });
    }
    if (action === "get_approvals") {
      const { data, error } = await sb.from("kai_approvals").select("*").order("created_at", { ascending: false }).limit(40);
      if (error) throw error;
      return json({ ok: true, approvals: data || [] });
    }
    if (action === "decide_approval") {
      const { data, error } = await sb.from("kai_approvals").update({ status: body.status, decided_at: new Date().toISOString() }).eq("id", [invalid URL]).select().single();
      if (error) throw error;
      return json({ ok: true, approval: data });
    }
    if (action === "github_read_file") return json(await ghReadFile(body.repo, body.path, body.branch || "main"));
    if (action === "github_write_file") return json(await ghWriteFile(body.repo, body.path, body.content, body.message, body.branch || "kai-dev"));
    if (action === "github_dispatch") return json(await ghDispatch(body.repo, body.workflow, body.ref || "main"));

    if (action === "chat") {
      const text = (body.text || "").toString().trim();
      const imageDataUrl = typeof body.image_data_url === "string" && body.image_data_url.startsWith("[invalid URL]") ? body.image_data_url : null;
      const fileText = typeof body.file_text === "string" ? body.file_text.slice(0, 4000) : "";
      const fileName = typeof body.file_name === "string" ? body.file_name.slice(0, 120) : "";
      if (!text && !imageDataUrl && !fileText) return json({ ok: false, error: "empty" }, 400);

      let convId = body.conversation_id;
      if (!convId) {
        const { [invalid URL] conv, error: ce } = await sb.from("kai_conversations").insert({ title: (text || fileName || "صورة مرفقة").slice(0, 42) }).select().single();
        if (ce) throw ce;
        convId = [invalid URL];
      }

      await sb.from("kai_messages").insert({ conversation_id: convId, role: "user", content: (text + (fileName ? `\n[مرفق: ${fileName}]` : imageDataUrl ? "\n[صورة مرفقة]" : "")).trim() });

      const steps: string[] = ["قرأ مهام وذاكرة Supabase"];
      const contextBlocks: string[] = [];

      const [missionsRes, approvalsRes, memRes] = await Promise.all([
        sb.from("kai_missions").select("domain,title,priority,status,reason").neq("status", "done").limit(12),
        sb.from("kai_approvals").select("kind,title,status").eq("status", "pending").limit(8),
        sb.from("kai_memory").select("content").limit(10),
      ]);
      contextBlocks.push(`حالة الأيدي: GITHUB_TOKEN=${GH_TOKEN ? "مفعّل (جاهز للكتابة والتشغيل)" : "غير مفعّل بعد"}`);
      contextBlocks.push("المهام الحالية:\n" + JSON.stringify([invalid URL] || []));
      if (([invalid URL] || []).length) contextBlocks.push("موافقات معلقة:\n" + JSON.stringify([invalid URL]));
      if (([invalid URL] || []).length) contextBlocks.push("ذاكرة محفوظة:\n" + JSON.stringify([invalid URL]));

      const low = text.toLowerCase();
      if (/github|غيتهاب|action|commit|فحص|وضعك|نبض|خطأ|مشكلة|status|مواقع|موقع|تشغيل|pricing/.test(low)) {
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
      if (fileText) { steps.push(`تحليل الملف ${fileName || "المرفق"}`); contextBlocks.push(`محتوى الملف (${fileName}):\n${fileText}`); }
      if (imageDataUrl) steps.push("تحليل الصورة (Vision)");

      const { [invalid URL] hist } = await sb.from("kai_messages").select("role,content").eq("conversation_id", convId).order("created_at", { ascending: false }).limit(12);
      const historyMsgs = (hist || []).reverse().slice(0, -1).map((m: any) => ({ role: m.role, content: m.content }));
      const sysWithCtx = `${SYSTEM_PROMPT}\n\n[بيانات حية الآن]:\n${contextBlocks.join("\n\n")}`;
      const userPayload = imageDataUrl
        ? [{ type: "text", text: text || "حلل هذه الصورة بوضوح وعملياً." }, { type: "image_url", image_url: { url: imageDataUrl } }]
        : text || `حلل الملف المرفق ${fileName}`;

      let cleanAnswer = await callGroq([{ role: "system", content: sysWithCtx }, ...historyMsgs, { role: "user", content: userPayload }], Boolean(imageDataUrl));
      let createdApproval: any = null;
      const toolResults: string[] = [];

      // Execute kai_tool blocks (the 4 real hands!)
      const toolMatches = [...cleanAnswer.matchAll(/```kai_tool\s*([\s\S]*?)```/g)];
      for (const m of toolMatches) {
        try {
          const t = JSON.parse(m[1].trim());
          if (t.tool === "github_read_file") {
            const res = await ghReadFile(t.repo, t.path, t.branch || "main");
            steps.push(`قرأ ${t.repo}/${t.path}`);
            toolResults.push(res.ok ? `✅ قرأ \`${t.path}\` (${res.size} bytes)` : `⚠️ تعذر قراءة \`${t.path}\`: ${res.error}`);
          } else if (t.tool === "github_write_file") {
            const res = await ghWriteFile(t.repo, t.path, t.content, t.message, t.branch || "kai-dev");
            steps.push(`كتب ${t.path} (${t.branch || "kai-dev"})`);
            toolResults.push(res.ok ? `✅ تم رفع \`${t.path}\` على فرع \`${res.branch}\` (${res.commit})` : `⚠️ تعذر رفع \`${t.path}\`: ${res.error}`);
          } else if (t.tool === "github_dispatch") {
            const res = await ghDispatch(t.repo, t.workflow, t.ref || "main");
            steps.push(`شغّل ${t.workflow}`);
            toolResults.push(res.ok ? `✅ تم تشغيل \`${t.workflow}\` على \`${res.ref}\`` : `⚠️ تعذر تشغيل \`${t.workflow}\`: ${res.error}`);
          }
        } catch {}
        cleanAnswer = cleanAnswer.replace(m[0], "").trim();
      }
      if (toolResults.length) cleanAnswer += `\n\n**نتائج التنفيذ الفعلي:**\n${toolResults.join("\n")}`;

      // Save memory
      const memMatch = cleanAnswer.match(/```kai_memory\s*([\s\S]*?)```/);
      if (memMatch) {
        try {
          const pm = JSON.parse(memMatch[1].trim());
          if (pm.content) { await sb.from("kai_memory").insert({ content: pm.content }); steps.push("حفظ قاعدة في الذاكرة"); }
        } catch {}
        cleanAnswer = cleanAnswer.replace(memMatch[0], "").trim();
      }

      // Narrow approval card
      const appMatch = cleanAnswer.match(/```kai_approval\s*([\s\S]*?)```/);
      if (appMatch) {
        try {
          const p = JSON.parse(appMatch[1].trim());
          if ((p.kind === "new_project" || p.kind === "new_workflow") && p.title && p.summary) {
            const { [invalid URL] ap } = await sb.from("kai_approvals").insert({ kind: p.kind, title: p.title, summary: p.summary, rationale: p.rationale || null }).select().single();
            createdApproval = ap;
          }
        } catch {}
        cleanAnswer = cleanAnswer.replace(appMatch[0], "").trim();
      }

      // Dynamic mission update
      const misMatch = cleanAnswer.match(/```kai_mission\s*([\s\S]*?)```/);
      if (misMatch) {
        try {
          const p = JSON.parse(misMatch[1].trim());
          if (p.title) {
            await sb.from("kai_missions").insert({ domain: p.domain || "general", title: p.title, reason: p.reason || null, priority: ["urgent", "high", "normal", "low"].includes(p.priority) ? p.priority : "normal" });
            steps.push("حدّث قائمة المهام اليومية");
          }
        } catch {}
        cleanAnswer = cleanAnswer.replace(misMatch[0], "").trim();
      }

      await sb.from("kai_messages").insert({ conversation_id: convId, role: "assistant", content: cleanAnswer, meta: { steps, approval_id: createdApproval?.id || null } });
      await sb.from("kai_conversations").update({ updated_at: new Date().toISOString() }).eq("id", convId);

      return json({ ok: true, conversation_id: convId, answer: cleanAnswer, steps, approval: createdApproval });
    }

    return json({ ok: false, error: `Unknown action: ${action}` }, 400);
  } catch (e) {
    return json({ ok: false, error: String(e) }, 500);
  }
});
