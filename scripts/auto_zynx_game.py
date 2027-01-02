import os, re, json, hashlib, datetime, urllib.request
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

prompt = (
    f"Create a complete, polished, mobile-friendly single-file HTML5 Canvas arcade game titled '{title}' ({desc}). "
    "Requirements: dark neon style, instant PLAY button, score + best score (try/catch localStorage), "
    "touch + keyboard controls, Web Audio API SFX, smooth 60fps requestAnimationFrame loop, "
    "and a clean GAME OVER screen with PLAY AGAIN button that calls window.ZYNX_ADS?.onGameOver?.(score). "
    "Return ONLY valid HTML starting with <!DOCTYPE html> and ending with </html>. No markdown fences."
)

req = urllib.request.Request(
    "https://api.groq.com/openai/v1/chat/completions",
    data=json.dumps({
        "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
        "temperature": 0.6,
        "max_tokens": 5500,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8"),
    headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json", "User-Agent": "ZYNX-AutoGame/1.0"},
)
with urllib.request.urlopen(req, timeout=120) as r:
    html = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()

html = re.sub(r"^```html\s*|\s*```$", "", html, flags=re.I).strip()
if "<canvas" not in html.lower() or "</html>" not in html.lower() or len(html) < 2200:
    raise SystemExit("Invalid HTML generated; skipping write.")

if "zynx-ads.js" not in html:
    html = html.replace("</body>", '<script src="/games/zynx-ads.js" defer></script>\n</body>', 1)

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
