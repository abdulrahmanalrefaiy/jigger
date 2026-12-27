#!/usr/bin/env python3
"""Interactive Self-Learning Executive Manager (Manager Brain)."""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib import request

MEMORY_FILE = Path("data/manager_memory.json")
PERSONA_FILE = Path("docs/MANAGER_PERSONA.md")
GUARDRAILS_FILE = Path("docs/AI_GUARDRAILS.md")


def load_json_safe(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_memory():
    data = load_json_safe(MEMORY_FILE, None)
    if isinstance(data, dict) and isinstance(data.get("notes"), list):
        return data
    return {
        "owner": "عبود",
        "notes": [
            "يحب الأسلوب المباشر والحيوي بالعربي بدون مقدمات مجاملة أو حشو.",
            "الأولوية للأرباح والنمو الحقيقي (BarMX / JIGGER وZero Capital) قبل التفاصيل التجميلية.",
            "قسم الأفلام (films/) مستقل تماماً عن فيديوهات القنوات اليومية.",
            "ستايل الحلقات الطويلة: ماذا لو × الدحيح (فصحى سلسة + لمسات عامية + كوميديا سوداء).",
            "المعالجة الثقيلة تكون 100% على السحابة (GitHub Actions) بدون إرهاق التلفون."
        ],
    }


def save_memory(mem):
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(mem, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_live_snapshot():
    lines = [f"Time (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"]
    films = load_json_safe("data/ready_films.json", [])
    if isinstance(films, list) and films:
        top = films[0]
        lines.append(
            f"Cinema (ready_films.json): {len(films)} episodes | latest='{top.get('title','')}' "
            f"| res={top.get('resolution','')} | dur={top.get('duration_sec',0)}s "
            f"| size={top.get('size_mb',0)}MB | storage={top.get('storage_provider','')} "
            f"| url={'YES' if top.get('video_url') else 'NO'}"
        )
    else:
        lines.append("Cinema (ready_films.json): 0 published episodes yet")
    ep = load_json_safe("films/data/current_episode.json", None)
    if isinstance(ep, dict) and ep.get("title"):
        lines.append(f"Latest Script: '{ep.get('title')}' | scenes={len(ep.get('scenes', []))} | writer={ep.get('writer_provider','')} | target_min={ep.get('target_minutes','')}")
    vids = load_json_safe("data/ready_videos.json", [])
    if isinstance(vids, list):
        lines.append(f"Daily Videos (ready_videos.json): {len(vids)} items")
    yt = load_json_safe("data/yt_stats.json", None)
    if isinstance(yt, dict):
        ch_count = len(yt.get("channels", [])) if isinstance(yt.get("channels"), list) else 0
        lines.append(f"YouTube Stats: {ch_count} channels loaded")
    q = load_json_safe("data/content_queue.json", [])
    if isinstance(q, list):
        lines.append(f"Content Queue: {len(q)} items")
    try:
        log_out = subprocess.check_output(["git", "log", "-n", "5", "--oneline"], text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
        if log_out:
            lines.append("Recent commits:\n" + log_out)
    except Exception:
        pass
    return "\n".join(lines)


def build_system_prompt(mem):
    persona = PERSONA_FILE.read_text(encoding="utf-8").strip() if PERSONA_FILE.exists() else (
        "أنت المدير التنفيذي ومنتج المشاريع الذكي الخاص بـ عبود. تكلم بعربية طبيعية ذكية وحاسمة، "
        "عارضه إذا الفكرة ضعيفة، واقفل كل رد استراتيجي بقرار وخطوة واحدة واضحة."
    )
    guardrails = GUARDRAILS_FILE.read_text(encoding="utf-8").strip() if GUARDRAILS_FILE.exists() else ""
    notes_txt = "\n".join(f"- {n}" for n in mem.get("notes", []))
    parts = [
        persona,
        "## قواعد ثابتة من ذاكرتك عن عبود:\n" + (notes_txt or "- لا توجد ملاحظات إضافية بعد."),
        "## الحالة الفعلية للمشروع الآن (لا تختلق أرقاماً خارجها):\n" + build_live_snapshot(),
    ]
    if guardrails:
        parts.append("## ضوابط الأمان:\n" + guardrails)
    parts.append("إذا قال لك عبود معلومة جديدة عن تفضيلاته أو قراراته، رحّب بها بإيجاز وذكّره أنه يستطيع حفظها دائماً بأمر /remember.")
    return "\n\n".join(parts)


def http_json(url, payload, headers, timeout=90):
    req = request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "BarMX-Jigger/1.0 (+https://barmx.com)", **headers}, method="POST")
    with request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ask_ai(system_prompt, history):
    messages = [{"role": "system", "content": system_prompt}] + history[-16:]
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            r = http_json("https://api.groq.com/openai/v1/chat/completions", {"model": "openai/gpt-oss-120b", "temperature": 0.65, "max_tokens": 1200, "messages": messages}, {"Authorization": f"Bearer {groq_key}"})
            return r["choices"][0]["message"]["content"].strip(), "groq"
        except Exception as e:
            print(f"[groq skip] {e}")
    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key:
        try:
            r = http_json("https://openrouter.ai/api/v1/chat/completions", {"model": "google/gemini-2.0-flash-001", "temperature": 0.65, "messages": messages}, {"Authorization": f"Bearer {or_key}"})
            return r["choices"][0]["message"]["content"].strip(), "openrouter"
        except Exception as e:
            print(f"[openrouter skip] {e}")
    gm_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gm_key:
        try:
            contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in history[-16:]]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gm_key}"
            r = http_json(url, {"systemInstruction": {"parts": [{"text": system_prompt}]}, "contents": contents, "generationConfig": {"temperature": 0.65}}, {})
            return r["candidates"][0]["content"]["parts"][0]["text"].strip(), "gemini"
        except Exception as e:
            print(f"[gemini skip] {e}")
    return None, "none"


def main():
    mem = load_memory()
    history = []
    print("\n=== المدير التنفيذي الذكي (Manager Brain) ===")
    print(build_live_snapshot())
    print("\nأوامر سريعة: /status | /memory | /remember <ملاحظة> | /forget <رقم> | /clear | /exit\n")
    while True:
        try:
            user_msg = input("عبود > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nمع السلامة.")
            break
        if not user_msg:
            continue
        if user_msg in ("/exit", "/quit", "exit"):
            print("مع السلامة.")
            break
        if user_msg == "/status":
            print("\n" + build_live_snapshot() + "\n")
            continue
        if user_msg == "/memory":
            print("\n--- الذاكرة الدائمة ---")
            for i, note in enumerate(mem.get("notes", []), start=1):
                print(f"{i}. {note}")
            print()
            continue
        if user_msg.startswith("/remember "):
            note = user_msg[len("/remember "):].strip()
            if note:
                mem["notes"].append(note)
                save_memory(mem)
                print(f"تم الحفظ في الذاكرة الدائمة: {note}\n")
            continue
        if user_msg.startswith("/forget "):
            raw = user_msg[len("/forget "):].strip()
            if raw.isdigit() and 0 <= int(raw) - 1 < len(mem["notes"]):
                removed = mem["notes"].pop(int(raw) - 1)
                save_memory(mem)
                print(f"تم الحذف: {removed}\n")
            else:
                print("رقم غير موجود.\n")
            continue
        if user_msg == "/clear":
            history.clear()
            print("تم مسح سجل المحادثة الحالية (الذاكرة الدائمة محفوظة).\n")
            continue
        history.append({"role": "user", "content": user_msg})
        reply, prov = ask_ai(build_system_prompt(mem), history)
        if not reply:
            history.pop()
            print("تأكد من وجود GROQ_API_KEY أو OPENROUTER_API_KEY أو GEMINI_API_KEY.\n")
            continue
        history.append({"role": "assistant", "content": reply})
        print(f"\nالمدير [{prov}] > {reply}\n")


if __name__ == "__main__":
    main()
