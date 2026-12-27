#!/usr/bin/env python3
import os, sys, json, urllib.parse, urllib.request
from pathlib import Path

ENV_FILE = Path.home() / ".barmx_env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.replace("export ", "").strip(), v.strip().strip('"').strip("'"))

POLICY = json.loads(Path("scripts/governance_policy.json").read_text(encoding="utf-8"))

def web_research(query: str) -> str:
    try:
        url = f"https://r.jina.ai/https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
        req = urllib.request.Request(url, headers={"User-Agent": "BarMX-Brain/1.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read().decode("utf-8", errors="ignore")[:3000]
    except Exception:
        return "لا توجد نتائج بحث حية حالياً."

def ask_brain(user_goal: str):
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        sys.exit("❌ GROQ_API_KEY غير موجود في ~/.barmx_env")
    research = web_research(user_goal)
    sys_prompt = (
        "أنت الشريك التنفيذي والمستشار المالي والبرمجي لمؤسسة BarMX وGetly وأثر.\n"
        f"القواعد الإلزامية للموافقة البشرية: {json.dumps(POLICY['require_human_approval'], ensure_ascii=False)}\n"
        "عند إعطائك مشروعاً أو هدفاً: 1) أعطِ خطة تنفيذية مالية/برمجية أو نسخة كود مصغرة جاهزة، "
        "2) اقترح أدوات ومواقع مجانية من البحث لخدمة المؤسسة بعائد مالي محترم، "
        "3) حدد بوضوح إن كان هناك قرار يحتاج موافقة المالك مع التبرير والمخاطر.\n"
        'أجب بصيغة JSON: {"summary": "...", "blueprint_or_code": "...", "free_tools": ["..."], '
        '"needs_approval": true/false, "decision_title": "...", "decision_rationale": "..."}'
    )
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": f"الهدف: {user_goal}\n\nنتائج بحث الإنترنت:\n{research}"}
        ],
        "temperature": 0.4
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "BarMX-Jigger/1.0 (+https://barmx.com)"}
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        txt = json.loads(r.read().decode())["choices"][0]["message"]["content"]
    print(txt)

    if '"needs_approval": true' in txt.lower() and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        s_url = "https://gwhwevsjfrqewvoeaquz.supabase.co/rest/v1/decision_queue"
        d = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
        row = {"title": d.get("decision_title", user_goal)[:180], "description": d.get("summary", ""), "rationale": d.get("decision_rationale", ""), "priority": "high", "status": "pending", "source": "brain_planner"}
        req2 = urllib.request.Request(s_url, data=json.dumps(row).encode(), headers={"apikey": os.environ["SUPABASE_SERVICE_ROLE_KEY"], "Authorization": f"Bearer {os.environ['SUPABASE_SERVICE_ROLE_KEY']}", "Content-Type": "application/json"})
        try: urllib.request.urlopen(req2, timeout=15)
        except Exception: pass

if __name__ == "__main__":
    goal = " ".join(sys.argv[1:]) or input("اكتب فكرة المشروع أو المهمة: ").strip()
    ask_brain(goal)
