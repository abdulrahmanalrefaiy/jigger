#!/usr/bin/env python3
import os, sys, json, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

BOT_WALL_PATTERNS = [
    r"verify you are human",
    r"just a moment",
    r"checking your browser",
    r"attention required",
    r"enable javascript and cookies",
    r"cf-turnstile",
    r"recaptcha",
    r"hcaptcha",
    r"unusual traffic from your computer",
    r"are you a robot",
    r"security check to access",
    r"ddos protection by cloudflare",
    r"تحقق أنك لست روبوت",
    r"أنا لست برنامج روبوت",
]

def is_bot_wall(title: str, text: str) -> bool:
    blob = ((title or "") + " " + (text or "")[:1800]).lower()
    if any(re.search(pat, blob, re.I) for pat in BOT_WALL_PATTERNS):
        return True
    if len((text or "").strip()) < 140 and any(w in blob for w in ("cloudflare", "captcha", "access denied", "blocked")):
        return True
    return False

def fetch_via_jina(url: str) -> str:
    req = urllib.request.Request(
        f"https://r.jina.ai/{url}",
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"},
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", errors="ignore")[:6000]

def groq_plan_actions(url: str, goal: str, dom_summary: dict) -> list:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or not goal.strip():
        return []
    prompt = (
        f"You are controlling a Chromium browser on {url}.\n"
        f"Goal: {goal}\n"
        f"Visible inputs: {json.dumps(dom_summary.get('inputs', [])[:15], ensure_ascii=False)}\n"
        f"Visible buttons/links: {json.dumps(dom_summary.get('buttons', [])[:20], ensure_ascii=False)}\n"
        "Return ONLY a JSON array of up to 5 safe UI actions to accomplish the goal, e.g.:\n"
        '[{"type":"fill","selector":"input[name=q]","value":"hello"},{"type":"click","selector":"button[type=submit]"},{"type":"wait","ms":1500}]\n'
        "Supported types: fill, click, press, wait, scroll. If no action is needed (read-only inspection), return []."
    )
    try:
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({
                "model": "openai/gpt-oss-120b",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": 500,
            }).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "BarMX-Jigger/1.0 (+https://barmx.com)"},
        )
        with urllib.request.urlopen(req, timeout=25) as r:
            txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
        m = re.search(r"\[.*\]", txt, re.S)
        return json.loads(m.group(0)) if m else []
    except Exception:
        return []

def run_browser_task(url: str, goal: str, actions_json: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "url": url,
        "goal": goal,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "playwright_stealth",
        "blocked_by_bot_check": False,
        "title": "",
        "final_url": url,
        "screenshot": "/public/browser_state/browser_latest.png",
        "actions_executed": [],
        "inputs": [],
        "buttons": [],
        "extract": "",
    }
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
                locale="en-US",
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(2000)

            title_check = page.title() or ""
            body_check = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
            if is_bot_wall(title_check, body_check):
                report["blocked_by_bot_check"] = True
                report["mode"] = "jina_fallback_after_bot_wall"
                report["title"] = title_check
                report["final_url"] = page.url
                browser.close()
                try:
                    report["extract"] = fetch_via_jina(url)
                except Exception as je:
                    report["extract"] = f"Bot protection blocked headless browser and fallback failed: {str(je)[:180]}"
            else:
                def collect_dom():
                    return page.evaluate("""() => {
                        const inputs = Array.from(document.querySelectorAll('input, textarea, select')).slice(0, 25).map(el => ({
                            tag: el.tagName.toLowerCase(),
                            type: el.type || '',
                            name: el.name || '',
                            id: el.id || '',
                            placeholder: el.placeholder || '',
                            selector: el.id ? '#' + el.id : (el.name ? `${el.tagName.toLowerCase()}[name="${el.name}"]` : el.tagName.toLowerCase())
                        }));
                        const buttons = Array.from(document.querySelectorAll('button, a[href], input[type="submit"]')).slice(0, 30).map(el => ({
                            tag: el.tagName.toLowerCase(),
                            text: (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().slice(0, 60),
                            href: el.getAttribute('href') || '',
                            selector: el.id ? '#' + el.id : (el.getAttribute('name') ? `[name="${el.getAttribute('name')}"]` : '')
                        })).filter(x => x.text || x.selector);
                        return { inputs, buttons };
                    }""")

                dom = collect_dom()
                actions = []
                if actions_json and actions_json.strip() not in ("", "[]"):
                    try:
                        actions = json.loads(actions_json)
                    except Exception:
                        actions = []
                elif any(k in goal.lower() for k in ["ابحث", "اكتب", "عبئ", "اضغط", "click", "fill", "search", "type", "submit"]):
                    actions = groq_plan_actions(url, goal, dom)

                for act in actions[:8]:
                    t = (act.get("type") or "").lower()
                    sel = act.get("selector") or ""
                    val = str(act.get("value") or "")
                    try:
                        if t == "fill" and sel:
                            page.locator(sel).first.fill(val, timeout=8000)
                        elif t == "click" and sel:
                            page.locator(sel).first.click(timeout=8000)
                        elif t == "press":
                            if sel:
                                page.locator(sel).first.press(val or "Enter", timeout=8000)
                            else:
                                page.keyboard.press(val or "Enter")
                        elif t == "wait":
                            page.wait_for_timeout(min(int(act.get("ms") or 1500), 8000))
                        elif t == "scroll":
                            page.mouse.wheel(0, int(act.get("y") or 600))
                        report["actions_executed"].append({"ok": True, **act})
                        page.wait_for_timeout(900)
                    except Exception as ae:
                        report["actions_executed"].append({"ok": False, "error": str(ae)[:120], **act})

                dom = collect_dom()
                report["title"] = page.title()
                report["final_url"] = page.url
                report["inputs"] = dom["inputs"]
                report["buttons"] = dom["buttons"]
                report["extract"] = (page.inner_text("body") or "")[:4000]
                if not is_bot_wall(report["title"], report["extract"]):
                    shot = out_dir / "browser_latest.png"
                    page.screenshot(path=str(shot), full_page=False)
                else:
                    report["blocked_by_bot_check"] = True
                browser.close()
    except Exception as e:
        report["mode"] = "jina_fallback"
        report["error"] = str(e)[:300]
        try:
            report["extract"] = fetch_via_jina(url)
        except Exception:
            report["extract"] = ""

    (out_dir / "browser_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tg_tok, tg_chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tg_tok and tg_chat:
        if report["blocked_by_bot_check"]:
            msg = (
                f"🛡️ الموقع طلب تحقق بشري (CAPTCHA):\n"
                f"🔗 {report['final_url']}\n"
                f"🎯 {goal}\n"
                f"✅ ما صورت الكابتشا — حولت تلقائياً لقارئ النص (r.jina.ai):\n"
                f"{report['extract'][:500]}"
            )
        else:
            msg = (
                f"🌐 المتصفح المشترك أنجز المهمة:\n"
                f"🔗 {report['final_url']}\n"
                f"🎯 {goal}\n"
                f"📄 {report['title'] or 'تم الاستخراج'}\n"
                f"⚡ أوامر منفذة: {len(report['actions_executed'])}"
            )
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tg_tok}/sendMessage",
            data=json.dumps({"chat_id": tg_chat, "text": msg}).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=15)
        except Exception:
            pass
    print(json.dumps(report, ensure_ascii=False, indent=2)[:2000])

if __name__ == "__main__":
    u = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else "https://barmx.com"
    g = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].strip() else "فحص الصفحة واستخراج العناصر"
    a = sys.argv[3] if len(sys.argv) > 3 else "[]"
    run_browser_task(u, g, a, Path("public/browser_state"))
