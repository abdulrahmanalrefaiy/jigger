#!/usr/bin/env python3
"""Reads all live ZYNX games (featured + Supabase community) & picks today's target."""
import datetime, json, os, re, sys, urllib.request
from pathlib import Path

def load_games():
    games = []
    hub = Path("games/index.html").read_text(encoding="utf-8", errors="ignore")
    for m in re.finditer(r'\["([^"]+)","([^"]+)","([^"]+)"', hub):
        name, path, genre = m.group(1), m.group(2), m.group(3)
        if "/tools" in path or genre.lower() == "utility":
            continue
        slug = path.strip("/").replace("tideloop", "rideloop")
        url = path if path.startswith("http") else f"https://barmx.pages.dev{path}"
        games.append({"slug": slug, "label": name.upper(), "url": url})
    # Also fetch newest community AI-generated games from Supabase (public anon key)
    mu = re.search(r'createClient\("(https://[^"]+)"', hub)
    mk = re.search(r'createClient\("https://[^"]+","([^"]+)"', hub)
    if mu and mk:
        try:
            req = urllib.request.Request(
                f"{mu.group(1)}/rest/v1/arcade_games?select=slug,title&status=in.(unlisted,published)&order=created_at.desc&limit=5",
                headers={"apikey": mk.group(1)} if mk.group(1).startswith("sb_") else {"apikey": mk.group(1), "Authorization": f"Bearer {mk.group(1)}"},
            )
            with urllib.request.urlopen(req, timeout=8) as r:
                for row in json.loads(r.read().decode("utf-8")):
                    s = row["slug"]
                    games.append({
                        "slug": s,
                        "label": row["title"].upper()[:28],
                        "url": f"https://barmx.pages.dev/games/play/?slug={s}",
                    })
        except Exception as e:
            print(f"community fetch skipped: {e}", file=sys.stderr)
    return games

games = load_games()
if not games:
    raise SystemExit("No ZYNX games found")

forced = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
if forced:
    picked = next((g for g in games if g["slug"] == forced), {"slug": forced, "label": forced.upper(), "url": f"https://barmx.pages.dev/{forced}/"})
else:
    idx = datetime.datetime.now(datetime.timezone.utc).timetuple().tm_yday % len(games)
    picked = games[idx]

out = os.environ.get("GITHUB_OUTPUT")
if out:
    with open(out, "a", encoding="utf-8") as f:
        f.write(f"game={picked['slug']}\nlabel={picked['label']}\nurl={picked['url']}\n")
print(f"Selected ZYNX target ({len(games)} total): {picked['slug']} | {picked['label']} | {picked['url']}")
