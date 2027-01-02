import asyncio, json, os, subprocess, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import edge_tts

W, H, FPS = 1920, 1080, 30
WORK = Path("/tmp/jigger_longform"); WORK.mkdir(parents=True, exist_ok=True)
TOPIC = os.getenv("VIDEO_TOPIC", "How Bars & Restaurants Cut Pour Cost Waste With JIGGER by BarMX")
LANG = os.getenv("VIDEO_LANG", "en").lower()
VOICE = "ar-LB-RamiNeural" if LANG.startswith("ar") else "en-US-AndrewMultilingualNeural"
URLS = ["https://barmx.com", "https://barmx.com/app", "https://barmx.com/calculators",
        "https://barmx.com/pricing", "https://barmx.com/partner", "https://barmx.com/audit"]

def load_font(sz):
    for f in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"]:
        if Path(f).exists(): return ImageFont.truetype(f, sz)
    return ImageFont.load_default()

def gen_script():
    key = os.getenv("GROQ_API_KEY", "").strip()
    if key:
        try:
            prompt = f"Return JSON only: {{\"title\":\"...\",\"chapters\":[{{\"head\":\"...\",\"points\":[\"p1\",\"p2\"],\"vo\":\"75-95 words narration\"}}]}} with 6 chapters about: {TOPIC}. Language: {LANG}. Brand: BarMX (hospitality tech) & JIGGER (flagship ops app at barmx.com). Zero fake metrics or testimonials; use transparent hospitality math."
            req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps({"model":"openai/gpt-oss-120b","messages":[{"role":"user","content":prompt}],"temperature":0.5,"response_format":{"type":"json_object"}}).encode(),
                headers={"Authorization":f"Bearer {key}","Content-Type":"application/json","User-Agent":"BarMX-Longform/1.0"})
            with urllib.request.urlopen(req, timeout=45) as r:
                raw = json.loads(r.read())["choices"][0]["message"]["content"]
            s, e = raw.find("{"), raw.rfind("}") + 1
            d = json.loads(raw[s:e])
            if len(d.get("chapters", [])) >= 4: return d
        except Exception as ex:
            print("Groq fallback:", ex)
    return {"title": TOPIC, "chapters": [
        {"head":"1. Where Bar Profit Leaks","points":["Unmeasured pours add up fast","Blind shift counts hide variance"],"vo":"Every great bar and restaurant knows the frustration: revenue looks strong on paper, yet end-of-month margins disappear. Unmeasured pours, forgotten breakage, and blind shift counts quietly eat 4 to 8 percent of beverage revenue every single week."},
        {"head":"2. Exact Pour Cost Math","points":["Ingredient-level recipe costing","Target 18%–22% cocktail cost"],"vo":"Before you change prices, you need exact ingredient-level math. If a cocktail uses 60 milliliters of base spirit plus citrus and syrup, knowing the exact cost per milliliter instantly shows whether your menu is making money or leaking margin."},
        {"head":"3. Fast Shift Inventory","points":["Blank-quantity mobile counting","Instant par-level WhatsApp orders"],"vo":"Inside JIGGER by BarMX, shift counts happen on any phone, tablet, or Windows screen in minutes. Managers enter real bottle counts, compare against par levels automatically, and send clean supplier orders over WhatsApp with one tap."},
        {"head":"4. One Team, Clear Roles","points":["8-role RBAC permissions","Scoped internal team chat"],"vo":"Most venues still run shifts across chaotic WhatsApp groups. JIGGER replaces that with a single invite link per role and department. Owners control who sees inventory, recipes, orders, and analytics while keeping team chat cleanly separated by channel."},
        {"head":"5. Plans & Partner Program","points":["$29/mo or $290/yr (2 months free)","15% recurring partner commission"],"vo":"BarMX keeps pricing transparent at 29 dollars a month, or 290 dollars a year with two months free. And if you work with restaurants or bars, our Partner Program pays 15 percent recurring commission for every venue you refer."},
        {"head":"6. Try BarMX Free Today","points":["Free tools at barmx.com/calculators","Launch app at barmx.com/app"],"vo":"Start with our free hospitality calculators or launch JIGGER directly at barmx.com/app. Clean math, faster shifts, and a calmer team — built for real bars, cafes, and kitchens. Visit barmx.com today."}
    ]}

async def capture_shots():
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            b = await p.chromium.launch()
            pg = await b.new_page(viewport={"width":W,"height":H})
            for i, u in enumerate(URLS):
                try:
                    await pg.goto(u, wait_until="domcontentloaded", timeout=20000)
                    await pg.wait_for_timeout(1500)
                    await pg.screenshot(path=str(WORK / f"shot_{i}.png"))
                except Exception as ex: print("shot skip", u, ex)
            await b.close()
    except Exception as ex: print("playwright skip:", ex)

def make_slide(idx, ch, out_png):
    shot = WORK / f"shot_{idx % len(URLS)}.png"
    base = Image.open(shot).convert("RGBA").resize((W, H)) if shot.exists() else Image.new("RGBA", (W, H), (10, 12, 15, 255))
    ov = Image.new("RGBA", (W, H), (10, 12, 15, 195))
    img = Image.alpha_composite(base, ov).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=(212, 163, 89))
    d.text((110, 90), "BARMX  ×  JIGGER  |  HOSPITALITY OPERATIONS", font=load_font(28), fill=(212, 163, 89))
    d.text((110, 190), ch["head"][:54], font=load_font(68), fill=(245, 242, 236))
    y = 360
    for pt in ch.get("points", [])[:4]:
        d.rounded_rectangle([110, y, W - 110, y + 115], radius=18, fill=(18, 22, 29), outline=(212, 163, 89), width=2)
        d.text((155, y + 36), "•  " + pt[:72], font=load_font(38), fill=(245, 242, 236))
        y += 145
    d.text((110, H - 90), "barmx.com  •  barmx.com/app  •  barmx.com/partner", font=load_font(28), fill=(152, 162, 179))
    img.save(out_png)

async def main():
    data = gen_script(); await capture_shots()
    clips, durs, t_acc, ch_lines = [], [], 0.0, []
    for i, ch in enumerate(data["chapters"]):
        png, mp3, mp4 = WORK/f"s_{i}.png", WORK/f"a_{i}.mp3", WORK/f"c_{i}.mp4"
        make_slide(i, ch, png)
        voices = (["ar-LB-RamiNeural","ar-SY-LaithNeural","ar-EG-ShakirNeural"] if LANG.startswith("ar")
                  else ["en-US-AndrewMultilingualNeural","en-US-GuyNeural","en-US-AriaNeural","en-GB-RyanNeural"])
        ok_tts = False
        for v in voices:
            for att in range(2):
                try:
                    await edge_tts.Communicate(ch["vo"], v).save(str(mp3))
                    if mp3.exists() and mp3.stat().st_size > 1000:
                        ok_tts = True; break
                except Exception as ex:
                    print("TTS retry", v, att, ex); await asyncio.sleep(1.5)
            if ok_tts: break
        if not ok_tts: raise RuntimeError(f"All TTS voices failed for chapter {i}")
        dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(mp3)]).decode().strip()) + 0.6
        frames = int(dur * FPS)
        subprocess.run(["ffmpeg","-y","-loop","1","-i",str(png),"-i",str(mp3),
            "-vf",f"scale=2112:1188,zoompan=z='min(zoom+0.0005,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p",
            "-c:v","libx264","-preset","medium","-crf","19","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-t",f"{dur:.2f}",str(mp4)], check=True)
        m, s = int(t_acc // 60), int(t_acc % 60); ch_lines.append(f"{m:02d}:{s:02d} {ch['head']}")
        clips.append(mp4); durs.append(dur); t_acc += dur
    out = WORK / "barmx_longform.mp4"
    ins = sum([["-i", str(c)] for c in clips], [])
    vf, af, off, cur_v, cur_a = [], [], durs[0] - 0.5, "0:v", "0:a"
    trs = ["smoothleft", "fade", "wipeleft", "dissolve"]
    for i in range(1, len(clips)):
        nv, na = f"v{i}", f"a{i}"
        vf.append(f"[{cur_v}][{i}:v]xfade=transition={trs[(i-1)%len(trs)]}:duration=0.5:offset={max(0.1,off):.2f}[{nv}]")
        af.append(f"[{cur_a}][{i}:a]acrossfade=d=0.5[{na}]")
        cur_v, cur_a = nv, na; off += durs[i] - 0.5
    subprocess.run(["ffmpeg","-y",*ins,"-filter_complex",";".join(vf+af),"-map",f"[{cur_v}]","-map",f"[{cur_a}]",
        "-c:v","libx264","-preset","medium","-crf","19","-movflags","+faststart","-c:a","aac","-b:a","192k",str(out)], check=True)
    meta = {"title":data["title"],"description":"Learn how real hospitality venues control pour cost, run faster shifts & organize teams with JIGGER by BarMX.\n\nChapters:\n"+"\n".join(ch_lines)+"\n\nOfficial Website: https://barmx.com\nJIGGER App: https://barmx.com/app\nPricing: https://barmx.com/pricing\nPartner (15%): https://barmx.com/partner\nFree Calculators: https://barmx.com/calculators\nFree Audit: https://barmx.com/audit"}
    (WORK / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print("DONE:", out, "duration ~", round(t_acc, 1), "s")

asyncio.run(main())
