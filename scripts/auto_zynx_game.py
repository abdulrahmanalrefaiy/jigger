import os, re, json, hashlib, datetime, subprocess, tempfile, shutil, urllib.request
from pathlib import Path

API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
if not API_KEY:
    raise SystemExit("GROQ_API_KEY missing")

THEMES = [
    ("Neon Drift", "top-down neon car drifting between glowing gates", "🏎️", "linear-gradient(135deg,#00e5ff,#0f172a)"),
    ("Orbit Breaker", "one-tap orbital ball breaking glowing neon arcs", "🌀", "linear-gradient(135deg,#a855f7,#0f172a)"),
    ("Laser Jump", "fast vertical climber dodging sweeping laser beams", "⚡", "linear-gradient(135deg,#f5b942,#1f1033)"),
    ("Pulse Pong", "high-speed solo neon brick & paddle combo breaker", "🏓", "linear-gradient(135deg,#10f0a0,#092920)"),
    ("Star Dodge", "spacefighter dodging meteors and grabbing gold cores", "🚀", "linear-gradient(135deg,#ff3b8d,#0b1220)"),
    ("Hex Rush", "rotating hexagon dodge game with escalating speed", "⬡", "linear-gradient(135deg,#38bdf8,#1e1b4b)"),
]

day_idx = datetime.date.today().toordinal()
title_base, desc, icon, grad = THEMES[day_idx % len(THEMES)]
tag = hashlib.sha256(f"{datetime.date.today()}-{title_base}".encode()).hexdigest()[:4]
title = f"{title_base} {tag.upper()}"
slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")

BASE_PROMPT = (
    f"Create a complete, polished, mobile-friendly single-file HTML5 Canvas arcade game titled '{title}' ({desc}). "
    "STRICT REQUIREMENTS:\n"
    "1. Dark neon style, crisp HUD (score + best score via try/catch localStorage), instant centered PLAY button overlay.\n"
    "2. Zero external libraries or external assets.\n"
    "3. Declare ALL state variables, objects (player/paddle/ball/etc.), and helper functions BEFORE calling resize() or init() — ZERO Temporal Dead Zone (ReferenceError) crashes.\n"
    "4. CSS must include html,body{margin:0;height:100%;overflow:hidden;touch-action:none} and canvas filling the viewport.\n"
    "5. Full touch (touchstart/touchmove with passive:false + preventDefault), mouse/pointer, and keyboard controls.\n"
    "6. Safe lazy Web Audio API SFX created/resumed only inside a user gesture and wrapped in try/catch.\n"
    "7. Smooth 60fps requestAnimationFrame loop with delta-time clamping (dt <= 0.05) and clean escalating difficulty / waves.\n"
    "8. Clean GAME OVER screen with PLAY AGAIN button that calls try { window.ZYNX_ADS?.onGameOver?.(score); } catch (e) {} before restarting.\n"
    "9. Return ONLY valid HTML starting with <!DOCTYPE html> and ending with </html>. No markdown fences or explanations."
)


def call_groq(messages):
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps({
            "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
            "temperature": 0.5,
            "max_tokens": 6000,
            "messages": messages,
        }).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "ZYNX-AutoGame/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
    txt = re.sub(r"^```(?:html)?\s*|\s*```$", "", txt, flags=re.I).strip()
    return txt


def validate_html(html):
    low = html.lower()
    if "<!doctype html" not in low or "<canvas" not in low or "</html>" not in low or len(html) < 2500:
        return "Invalid or truncated HTML (missing DOCTYPE/canvas/closing tag or too short)."

    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S | re.I)
    if not scripts:
        return "No inline <script> block found."

    if shutil.which("node"):
        with tempfile.TemporaryDirectory() as td:
            for i, s in enumerate(scripts, 1):
                p = Path(td) / f"s{i}.js"
                p.write_text(s, encoding="utf-8")
                res = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
                if res.returncode != 0:
                    return f"JS syntax error in script #{i}:\n{res.stderr[:800]}"

    # Real browser smoke test via Playwright if available
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("WARN: playwright not installed; skipping headless browser test")
        return None

    with tempfile.TemporaryDirectory() as td:
        fp = Path(td) / "game.html"
        fp.write_text(html, encoding="utf-8")
        errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
            page.on("console", lambda msg: errors.append(f"CONSOLE ERROR: {msg.text}") if msg.type == "error" else None)
            page.goto(fp.as_uri(), wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(400)

            box = page.locator("canvas").first.bounding_box()
            if not box or box["width"] < 100 or box["height"] < 100:
                browser.close()
                return "Canvas missing or zero-sized."

            btn = page.locator("button").first
            if btn.count() > 0 and btn.is_visible():
                try:
                    btn.click(timeout=3000)
                except Exception as e:
                    browser.close()
                    return f"Failed to click PLAY button: {e}"
            page.wait_for_timeout(700)
            browser.close()

        # Ignore missing external /games/zynx-ads.js on file://
        real_errors = [e for e in errors if "zynx-ads.js" not in e and "ERR_FILE_NOT_FOUND" not in e]
        if real_errors:
            return "\n".join(real_errors[:6])

    return None


messages = [{"role": "user", "content": BASE_PROMPT}]
html = None
for attempt in range(1, 4):
    print(f"Attempt {attempt}/3 for {title}...")
    candidate = call_groq(messages)
    if "zynx-ads.js" not in candidate:
        candidate = candidate.replace("</body>", '<script src="/games/zynx-ads.js" defer></script>\n</body>', 1)

    err = validate_html(candidate)
    if err is None:
        html = candidate
        print(f"VALIDATION PASSED on attempt {attempt}!")
        break

    print(f"Attempt {attempt} failed validation:\n{err}")
    messages.append({"role": "assistant", "content": candidate[:4000]})
    messages.append({
        "role": "user",
        "content": f"Your HTML failed automated validation with this error:\n{err}\n\nFix the issue completely and return the full corrected single-file HTML starting with <!DOCTYPE html> and ending with </html>."
    })

if not html:
    raise SystemExit("All 3 attempts failed validation; refusing to publish broken game.")

out = Path(f"games/{slug}/index.html")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html, encoding="utf-8")

hub = Path("games/index.html")
ht = hub.read_text(encoding="utf-8")
entry = f'  ["{title}","/games/{slug}/","Auto · New","{icon}","{grad}"],\n'
if f"/games/{slug}/" not in ht and "const GAMES=[" in ht:
    ht = ht.replace("const GAMES=[\n", "const GAMES=[\n" + entry, 1)
    hub.write_text(ht, encoding="utf-8")

print(f"GENERATED OK: {title} -> /games/{slug}/ ({len(html)} bytes)")
