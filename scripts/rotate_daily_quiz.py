import json, random, urllib.request
from datetime import datetime, timezone

TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
BANK = [
    {"q": "In Valorant, what is the standard formula for eDPI?", "options": ["Mouse DPI + Sens", "Mouse DPI × In-Game Sens", "Polling Rate ÷ DPI", "Sens ÷ Monitor Hz"], "answer": 1},
    {"q": "Which yaw value does CS2 use for mouse sensitivity?", "options": ["0.07", "0.022", "0.0066", "0.015"], "answer": 1},
    {"q": "What is a strong average visual reaction time for gamers?", "options": ["50–80 ms", "180–230 ms", "450–600 ms", "900 ms"], "answer": 1},
    {"q": "Which polling rate sends updates 1,000 times per second?", "options": ["125 Hz", "500 Hz", "1000 Hz", "60 Hz"], "answer": 2},
    {"q": "If you double DPI and halve in-game sens, your eDPI:", "options": ["Doubles", "Halves", "Stays the same", "Becomes zero"], "answer": 2},
    {"q": "What does 'cm/360' measure in FPS games?", "options": ["Monitor width", "Mousepad distance for a 360° turn", "Frame render time", "Network ping"], "answer": 1},
    {"q": "Which refresh rate gives the lowest motion blur?", "options": ["60 Hz", "120 Hz", "144 Hz", "240 Hz"], "answer": 3},
    {"q": "What does 'CPS' stand for in click-speed tests?", "options": ["Clicks Per Second", "CPU Power Score", "Core Ping Speed", "Crosshair Pixel Size"], "answer": 0},
    {"q": "Which game genre favors LOWER sensitivity for precision?", "options": ["Tactical shooters (CS2/Valorant)", "Flight sims", "Turn-based RPGs", "Card games"], "answer": 0},
    {"q": "Which setting reduces input lag by avoiding queued frames?", "options": ["Motion Blur ON", "Triple-Buffered V-Sync", "NVIDIA Reflex / Low Latency", "Film Grain ON"], "answer": 2},
    {"q": "In Apex Legends, which yaw matches CS2?", "options": ["0.022", "0.07", "0.00555", "0.10"], "answer": 0},
    {"q": "What does 'FPS' stand for in performance stats?", "options": ["First Person Skill", "Frames Per Second", "Fast Ping Sync", "Field Pixel Scale"], "answer": 1},
    {"q": "Which cable supports 240Hz at 1440p reliably?", "options": ["VGA", "Composite", "DisplayPort 1.4", "Micro-USB"], "answer": 2},
    {"q": "Why do pro FPS players often disable mouse acceleration?", "options": ["Saves battery", "Consistent muscle memory", "Brighter colors", "Lower GPU temps"], "answer": 1},
    {"q": "What does 'TTL' or high ping mainly hurt in online FPS?", "options": ["Texture quality", "Hit registration timing", "Speaker volume", "Mouse RGB"], "answer": 1},
    {"q": "In Overwatch 2, what is the mouse yaw value?", "options": ["0.022", "0.07", "0.0066", "0.05"], "answer": 2},
    {"q": "Which Fortnite yaw value is used in 360° converters?", "options": ["0.005555", "0.07", "0.022", "0.01"], "answer": 0},
    {"q": "What is 'raw input' on a gaming mouse?", "options": ["No wireless lag", "Ignores OS pointer tweaks", "Maxes out DPI", "Locks crosshair color"], "answer": 1},
    {"q": "Which screen panel type is known for ultra-fast pixel response?", "options": ["OLED", "Old CRT only", "E-Ink", "Projector canvas"], "answer": 0},
    {"q": "Why do some CS2 pros play stretched 4:3?", "options": ["Better audio", "Wider-looking enemy models", "Higher internet speed", "More skins"], "answer": 1},
    {"q": "What is 'jitter clicking' used for?", "options": ["Lowering ping", "Higher CPS in click tests", "Fixing screen tearing", "Recording Shorts"], "answer": 1},
    {"q": "What does 'V-Sync OFF' usually reduce?", "options": ["Input latency", "Monitor brightness", "Mouse weight", "Headset volume"], "answer": 0},
    {"q": "What is 'TTK' in shooter games?", "options": ["Total Team Kills", "Time To Kill", "Tickrate Transfer Key", "Tap To Kick"], "answer": 1},
    {"q": "Higher server tickrate (e.g., 128 tick vs 64 tick) means:", "options": ["More frequent state updates", "Larger download size", "Brighter lighting", "Lower audio bitrate"], "answer": 0},
    {"q": "Which metric shows 1% slowest frames for smoothness?", "options": ["1% Low FPS", "Avg Ping", "VRAM Size", "DPI"], "answer": 0},
    {"q": "What happens if your mousepad surface is uneven?", "options": ["Sensor tracking errors", "Better FPS", "Lower CPU usage", "Faster respawn"], "answer": 0},
    {"q": "What does 'flick shot' mean?", "options": ["Switching weapons fast", "Rapid snap aim to a target", "Dropping armor", "Mute teammate"], "answer": 1},
    {"q": "Which DPI range do most Valorant pros actually use?", "options": ["100–200", "400–1600", "6400–12000", "20000+"], "answer": 1},
    {"q": "What does 'tracking aim' focus on?", "options": ["Keeping crosshair on a moving target", "Menu speed", "Buying skins", "Map pings"], "answer": 0},
    {"q": "Why disable Motion Blur in competitive games?", "options": ["Clearer target visibility while turning", "Fixes packet loss", "Saves disk space", "Turns on Aim Assist"], "answer": 0},
]

rng = random.Random(TODAY)
selected = rng.sample(BANK, 10)

quiz_data = {
    "updated": TODAY,
    "title": "Daily Gaming IQ Quiz",
    "questions": selected,
}
with open("data/quizzes.json", "w", encoding="utf-8") as f:
    json.dump(quiz_data, f, ensure_ascii=False, indent=2)

teaser = selected[0]
short_data = {
    "date": TODAY,
    "title": f"Only 1% Know This FPS Question! ({TODAY}) #shorts #gaming",
    "question": teaser["q"],
    "options": teaser["options"],
    "answer": teaser["options"][teaser["answer"]],
    "cta": "Play all 10 questions free — link in bio: barmx.pages.dev/quiz",
    "pinned_comment": "Can you score 10/10 on today's Daily Gaming IQ Quiz? Play free (no signup): https://barmx.pages.dev/quiz",
}
with open("data/daily_quiz_short.json", "w", encoding="utf-8") as f:
    json.dump(short_data, f, ensure_ascii=False, indent=2)

try:
    with open("sitemap.xml", "r", encoding="utf-8") as f:
        sm = f.read()
    import re
    sm = re.sub(r"(<loc>https://barmx\.pages\.dev/quiz</loc><lastmod>)[^<]+(</lastmod>)", rf"\g<1>{TODAY}\g<2>", sm)
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sm)
except Exception as e:
    print("sitemap skip:", e)

msg = (
    f"🎮 Daily Gaming Quiz Updated ({TODAY})\n"
    f"🔗 https://barmx.pages.dev/quiz\n\n"
    f"🎬 Short Hook:\n{short_data['title']}\n\n"
    f"❓ {short_data['question']}\n"
    f"✅ Answer: {short_data['answer']}\n\n"
    f"📌 Comment: {short_data['pinned_comment']}"
)
try:
    req = urllib.request.Request(
        "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/notify-telegram",
        data=json.dumps({"message": msg}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        print("Telegram status:", resp.status)
except Exception as e:
    print("Telegram notify skipped:", e)

print(f"Rotated 10 quiz questions for {TODAY}")
