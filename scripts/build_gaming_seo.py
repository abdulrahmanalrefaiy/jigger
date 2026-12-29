import os
from datetime import date

SITE = "https://barmx.pages.dev"
MULTITAG_ZONE = "329227"
SMARTLINK = "https://uplcm.com/4/12592003"
TODAY = date.today().isoformat()

GAMES = {
    "valorant": {"name": "Valorant", "yaw": 0.07, "def_sens": 0.35},
    "cs2": {"name": "CS2", "yaw": 0.022, "def_sens": 1.11},
    "apex": {"name": "Apex Legends", "yaw": 0.022, "def_sens": 1.11},
    "fortnite": {"name": "Fortnite", "yaw": 0.005555, "def_sens": 4.4},
    "overwatch2": {"name": "Overwatch 2", "yaw": 0.0066, "def_sens": 3.7},
}

PAIRS = [
    ("valorant", "cs2"), ("cs2", "valorant"),
    ("valorant", "apex"), ("apex", "valorant"),
    ("valorant", "fortnite"), ("fortnite", "valorant"),
    ("valorant", "overwatch2"), ("overwatch2", "valorant"),
    ("cs2", "apex"), ("apex", "cs2"),
    ("cs2", "fortnite"), ("fortnite", "cs2"),
    ("cs2", "overwatch2"), ("overwatch2", "cs2"),
    ("apex", "fortnite"), ("fortnite", "apex"),
]

CSS = """
:root{--bg:#0b0f19;--card:#131b2e;--border:#24304d;--text:#f1f5f9;--muted:#94a3b8;--accent:#38bdf8;--accent2:#22c55e}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.5;padding:20px 14px 48px}
.wrap{max-width:760px;margin:0 auto}
header{text-align:center;margin-bottom:20px}
header h1{font-size:1.55rem;font-weight:800}
header h1 span{color:var(--accent)}
header p{color:var(--muted);font-size:.93rem;margin-top:6px}
.card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px;margin-bottom:16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
label{display:block;font-size:.8rem;color:var(--muted);margin-bottom:5px}
input{width:100%;background:#0d1424;border:1px solid var(--border);border-radius:10px;padding:10px 12px;color:var(--text);font-size:.95rem}
.res{margin-top:14px;padding:14px;border-radius:12px;background:#0d1424;border:1px dashed var(--accent);display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}
.m{font-size:.84rem;color:var(--muted)}
.m strong{display:block;font-size:1.3rem;color:var(--accent2)}
.btn{display:flex;align-items:center;justify-content:center;width:100%;border:0;border-radius:12px;padding:12px 16px;font-weight:700;font-size:.95rem;color:#fff;background:linear-gradient(135deg,#0ea5e9,#6366f1);text-decoration:none;margin-top:12px}
.btn-alt{background:linear-gradient(135deg,#10b981,#0ea5e9)}
.links{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin-top:10px}
.chip{display:block;padding:9px 12px;background:#0d1424;border:1px solid var(--border);border-radius:10px;color:var(--text);text-decoration:none;font-size:.85rem;text-align:center}
.chip:hover{border-color:var(--accent)}
footer{text-align:center;margin-top:24px;color:var(--muted);font-size:.82rem}
footer a{color:var(--accent);text-decoration:none}
"""

def render_pair(src_k, dst_k):
    s, d = GAMES[src_k], GAMES[dst_k]
    slug = f"{src_k}-to-{dst_k}"
    title = f"{s['name']} to {d['name']} Sensitivity Converter (Free & Exact)"
    desc = f"Convert your {s['name']} mouse sensitivity and eDPI to {d['name']} instantly with exact 360° cm matching. No signup required."
    rel = "".join(
        f'<a class="chip" href="/tools/{a}-to-{b}.html">{GAMES[a]["name"]} → {GAMES[b]["name"]}</a>'
        for a, b in PAIRS if (a, b) != (src_k, dst_k)
    )[:2000]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{SITE}/tools/{slug}.html">
  <script src="https://quge5.com/88/tag.min.js" data-zone="{MULTITAG_ZONE}" async data-cfasync="false"></script>
  <style>{CSS}</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{s['name']} to <span>{d['name']}</span> Sens Converter</h1>
      <p>Exact 360° distance matching — free browser tool, zero signup.</p>
    </header>
    <section class="card">
      <div class="grid">
        <div>
          <label for="dpi">Mouse DPI</label>
          <input id="dpi" type="number" value="800" min="100" max="32000" step="50">
        </div>
        <div>
          <label for="sens">{s['name']} Sensitivity</label>
          <input id="sens" type="number" value="{s['def_sens']}" min="0.001" max="100" step="0.01">
        </div>
      </div>
      <div class="res">
        <div class="m">{d['name']} Sensitivity<strong id="outSens">-</strong></div>
        <div class="m">{s['name']} eDPI<strong id="outEdpi">-</strong></div>
        <div class="m">cm / 360°<strong id="outCm">-</strong></div>
      </div>
      <a class="btn btn-alt" href="{SMARTLINK}" target="_blank" rel="noopener noreferrer">Unlock Pro {d['name']} Settings &amp; Crosshairs</a>
      <a class="btn" href="/reflex-game">Test Your New Sens in Aim Trainer</a>
    </section>
    <section class="card">
      <strong>More Free Sensitivity Converters</strong>
      <div class="links">{"".join(f'<a class="chip" href="/tools/{a}-to-{b}.html">{GAMES[a]["name"]} → {GAMES[b]["name"]}</a>' for a, b in PAIRS if (a, b) != (src_k, dst_k))[:1800]}</div>
      <div class="links">
        <a class="chip" href="/gaming-tools">All Gaming Tools</a>
        <a class="chip" href="/reflex-game">Neon Aim &amp; CPS Game</a>
      </div>
    </section>
    <footer><p>Powered by <a href="https://youtube.com/@refaiygaming2027" target="_blank" rel="noopener noreferrer">@refaiygaming2027</a> • <a href="/tools/">All Converters</a></p></footer>
  </div>
  <script>
    const SRC_YAW = {s['yaw']}, DST_YAW = {d['yaw']};
    function calc(){{
      const dpi = Math.max(1, parseFloat(document.getElementById('dpi').value) || 800);
      const sens = Math.max(0.001, parseFloat(document.getElementById('sens').value) || {s['def_sens']});
      const out = (sens * SRC_YAW) / DST_YAW;
      const cm = (360 / (sens * SRC_YAW) / dpi) * 2.54;
      document.getElementById('outSens').textContent = out.toFixed(3);
      document.getElementById('outEdpi').textContent = Math.round(dpi * sens).toLocaleString();
      document.getElementById('outCm').textContent = cm.toFixed(1) + ' cm';
    }}
    document.getElementById('dpi').addEventListener('input', calc);
    document.getElementById('sens').addEventListener('input', calc);
    calc();
  </script>
</body>
</html>"""

def main():
    os.makedirs("tools", exist_ok=True)
    urls = [
        f"{SITE}/gaming-tools",
        f"{SITE}/reflex-game",
        f"{SITE}/tools/",
    ]
    chips = []
    for a, b in PAIRS:
        slug = f"{a}-to-{b}.html"
        with open(os.path.join("tools", slug), "w", encoding="utf-8") as f:
            f.write(render_pair(a, b))
        urls.append(f"{SITE}/tools/{slug}")
        chips.append(f'<a class="chip" href="/tools/{slug}">{GAMES[a]["name"]} → {GAMES[b]["name"]}</a>')

    idx_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>All Free FPS Sensitivity Converters &amp; Gaming Tools</title>
  <meta name="description" content="Convert mouse sensitivity between Valorant, CS2, Apex Legends, Fortnite, and Overwatch 2. Free browser tools with no signup.">
  <link rel="canonical" href="{SITE}/tools/">
  <script src="https://quge5.com/88/tag.min.js" data-zone="{MULTITAG_ZONE}" async data-cfasync="false"></script>
  <style>{CSS}</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>Free <span>FPS Converters</span> Hub</h1>
      <p>Pick your game pair for exact 360° sensitivity conversion.</p>
    </header>
    <section class="card">
      <div class="links">{"".join(chips)}</div>
      <a class="btn btn-alt" href="/reflex-game">Play Neon Aim &amp; CPS Challenge</a>
      <a class="btn" href="{SMARTLINK}" target="_blank" rel="noopener noreferrer">Unlock Pro Configs &amp; Gaming Drop</a>
    </section>
    <footer><p>Powered by <a href="https://youtube.com/@refaiygaming2027" target="_blank" rel="noopener noreferrer">@refaiygaming2027</a> • <a href="/gaming-tools">Gaming Tools</a></p></footer>
  </div>
</body>
</html>"""
    with open(os.path.join("tools", "index.html"), "w", encoding="utf-8") as f:
        f.write(idx_html)

    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f'  <url><loc>{u}</loc><lastmod>{TODAY}</lastmod><priority>0.8</priority></url>')
    sm.append('</urlset>')
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(sm) + "\n")

    print(f"Generated {len(PAIRS)} converter pages, tools/index.html, and sitemap.xml ({len(urls)} URLs)")

if __name__ == "__main__":
    main()
