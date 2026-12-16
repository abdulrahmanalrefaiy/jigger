#!/usr/bin/env python3
import os, sys, json, urllib.request
from pathlib import Path

def fetch_via_jina(url: str) -> str:
    req = urllib.request.Request(f"https://r.jina.ai/{url}", headers={"User-Agent": "BarMX-Browser/1.0"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", errors="ignore")[:6000]

def run_browser_task(url: str, goal: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"url": url, "goal": goal, "mode": "offline_or_cloud", "title": "", "screenshot": "", "extract": ""}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            report["title"] = page.title()
            shot = out_dir / "browser_latest.png"
            page.screenshot(path=str(shot), full_page=False)
            report["screenshot"] = str(shot)
            report["extract"] = page.inner_text("body")[:4000]
            browser.close()
    except Exception:
        report["extract"] = fetch_via_jina(url)

    (out_dir / "browser_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tg_tok, tg_chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tg_tok and tg_chat:
        msg = f"🌐 المتصفح المشترك أنجز المهمة:\n🔗 {url}\n🎯 {goal}\n📄 العنوان: {report['title'] or 'نص مستخرج'}"
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tg_tok}/sendMessage",
            data=json.dumps({"chat_id": tg_chat, "text": msg}).encode(),
            headers={"Content-Type": "application/json"}
        )
        try: urllib.request.urlopen(req, timeout=15)
        except Exception: pass
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    u = sys.argv[1] if len(sys.argv) > 1 else "https://barmx.pages.dev"
    g = sys.argv[2] if len(sys.argv) > 2 else "فحص الصفحة واقتراح تحسينات تسويقية"
    run_browser_task(u, g, Path("public/browser_state"))
