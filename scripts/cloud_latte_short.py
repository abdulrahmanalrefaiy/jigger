#!/usr/bin/env python3
"""2x Daily Faceless Latte Art Shorts for BarMX / JIGGER with original Chopin-inspired Nocturne piano (100% copyright-free)."""
import datetime
import json
import math
import os
import random
import struct
import subprocess
import urllib.parse
import urllib.request
import wave
from pathlib import Path

TARGET_CHANNEL_ID = "UCnRFomCfGaUZC37W98h6ouw"
WORK = Path("/tmp/barmx_latte_work")
WORK.mkdir(parents=True, exist_ok=True)
HIST_PATH = Path("data/used_latte_video_ids.json")
RNG = random.SystemRandom()

QUERIES = [
    "latte art pouring",
    "coffee pour rosetta",
    "espresso crema macro",
    "barista milk heart",
    "cappuccino foam art",
    "pouring milk coffee",
    "latte art slow motion",
    "cafe espresso pouring",
    "barista latte close up",
    "specialty coffee pour",
]

TITLES = [
    "Silky Latte Art Pour to Calm Your Mind #Shorts",
    "Satisfying Morning Latte Art & Soft Piano #Shorts",
    "Golden Crema & Velvet Milk Pour #Shorts",
    "Quiet Cafe Moment: Latte Art Rosetta #Shorts",
    "Pure Coffee Calm: Smooth Espresso Pour #Shorts",
    "Minimalist Barista Art & Nocturne Piano #Shorts",
    "Watch This Velvet Milk Pour | Coffee Calm #Shorts",
    "Three Latte Pours, Zero Rush #Shorts",
]


def load_hist() -> list:
    try:
        if HIST_PATH.exists():
            d = json.loads(HIST_PATH.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return [int(x) for x in d if str(x).isdigit()]
    except Exception:
        pass
    return []


def save_hist(ids: list) -> None:
    try:
        HIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        HIST_PATH.write_text(json.dumps(ids[-500:]), encoding="utf-8")
    except Exception:
        pass


def fetch_latte_clips(count: int = 3) -> list:
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("PIXABAY_API_KEY is missing")
    hist = load_hist()
    used = set(hist)
    queries = list(QUERIES)
    RNG.shuffle(queries)
    clips = []

    for strict in (True, False):
        if len(clips) >= count:
            break
        for q in queries:
            if len(clips) >= count:
                break
            try:
                page = 1  # Always prioritize most relevant Latte Art clips first
                url = (
                    f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}"
                    f"&q={urllib.parse.quote(q)}&per_page=30&page={page}&safesearch=true"
                )
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    hits = json.loads(r.read().decode("utf-8")).get("hits") or []
                if not hits and page > 1:
                    url1 = (
                        f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}"
                        f"&q={urllib.parse.quote(q)}&per_page=30&page=1&safesearch=true"
                    )
                    with urllib.request.urlopen(urllib.request.Request(url1, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r1:
                        hits = json.loads(r1.read().decode("utf-8")).get("hits") or []
                RNG.shuffle(hits)
                for h in hits:
                    if len(clips) >= count:
                        break
                    vid_id = int(h.get("id") or 0)
                    if strict and vid_id in used:
                        continue
                    tags_str = str(h.get("tags") or "").lower()
                    must_have = ("latte", "espresso", "cappuccino", "coffee", "barista", "crema", "cafe", "macchiato")
                    banned = ("forest", "tree", "trees", "jungle", "mountain", "river", "ocean", "lake", "waterfall", "park", "woods", "bird", "animal", "beach", "desert", "car", "road")
                    if not any(k in tags_str for k in must_have) or any(b in tags_str for b in banned):
                        print(f"[latte] Filtered off-topic id={vid_id} tags={tags_str!r}")
                        continue
                    vids = h.get("videos") or {}
                    chosen_url = None
                    for sz in ("large", "medium"):
                        c = vids.get(sz) or {}
                        if c.get("url") and int(c.get("width") or 0) >= 640:
                            chosen_url = c["url"]
                            break
                    if not chosen_url:
                        continue
                    out_mp4 = WORK / f"raw_{len(clips)}.mp4"
                    with urllib.request.urlopen(urllib.request.Request(chosen_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=45) as vr:
                        blob = vr.read()
                    if len(blob) < 60000:
                        continue
                    out_mp4.write_bytes(blob)
                    clips.append(out_mp4)
                    used.add(vid_id)
                    if vid_id:
                        hist.append(vid_id)
                    print(f"[latte] Clip {len(clips)}/{count} OK id={vid_id} q={q!r} ({len(blob)} bytes)")
            except Exception as e:
                print(f"[latte] Skip q={q!r}: {e}")

    save_hist(hist)
    if len(clips) < 2:
        raise RuntimeError(f"Only {len(clips)} latte art clip(s) downloaded")
    return clips


def generate_nocturne_piano(out_wav: Path, duration: float = 22.0, sr: int = 44100) -> None:
    try:
        from cinematic_music import generate_cinematic_music
        generate_cinematic_music(out_wav, mood="nocturne", duration=duration)
        return
    except Exception as _me:
        print(f"[latte] FluidSynth fallback -> synth ({_me})")

    """Synthesize a gentle, original Chopin-inspired Nocturne piano piece (100% Public-Domain/original)."""
    # Soft C-minor / Ab-major / Fm / G7 romantic arpeggiated harmony (Hz)
    chords = [
        [130.81, 196.00, 233.08, 311.13, 392.00],  # Cm7
        [103.83, 155.56, 207.65, 261.63, 311.13],  # Abmaj7
        [116.54, 174.61, 207.65, 261.63, 349.23],  # Fm7
        [98.00, 146.83, 196.00, 246.94, 349.23],   # G7
    ]
    melody = [
        (0.4, 523.25, 2.2), (2.7, 466.16, 1.4), (4.2, 392.00, 2.0),
        (6.4, 415.30, 2.4), (8.9, 392.00, 1.6), (10.6, 349.23, 2.1),
        (12.8, 392.00, 2.3), (15.2, 349.23, 1.5), (16.8, 311.13, 2.0),
        (18.9, 293.66, 1.6), (20.2, 261.63, 2.2),
    ]
    n_samples = int(duration * sr)
    buf = [0.0] * n_samples

    def add_note(start_s: float, freq: float, dur_s: float, amp: float):
        i0 = max(0, int(start_s * sr))
        i1 = min(n_samples, int((start_s + dur_s) * sr))
        for i in range(i0, i1):
            t = (i - i0) / sr
            attack = min(1.0, t / 0.025)
            decay = math.exp(-t * 1.45)
            env = attack * decay
            # Soft piano timbre: fundamental + gentle 2nd/3rd harmonics
            sig = (
                0.72 * math.sin(2 * math.pi * freq * t)
                + 0.20 * math.sin(2 * math.pi * freq * 2.0 * t) * math.exp(-t * 1.8)
                + 0.08 * math.sin(2 * math.pi * freq * 3.0 * t) * math.exp(-t * 2.5)
            )
            buf[i] += sig * env * amp

    # Romantic left-hand waltz/arpeggio
    bar_len = 5.4
    for b in range(int(duration / bar_len) + 1):
        ch = chords[b % len(chords)]
        t_bar = b * bar_len
        for idx, f in enumerate(ch):
            add_note(t_bar + idx * 0.45, f, 3.6, 0.10 if idx == 0 else 0.065)
        add_note(t_bar + 3.2, ch[2], 2.4, 0.055)
        add_note(t_bar + 4.1, ch[1], 2.0, 0.05)

    # Expressive right-hand melody
    for st, f, d in melody:
        add_note(st, f, d, 0.13)

    # Normalize & gentle master fade
    peak = max(abs(x) for x in buf) or 1.0
    scale = 0.72 / peak
    fade_in = int(1.0 * sr)
    fade_out = int(2.5 * sr)
    frames = bytearray()
    for i, v in enumerate(buf):
        g = 1.0
        if i < fade_in:
            g = i / max(1, fade_in)
        elif i > n_samples - fade_out:
            g = (n_samples - i) / max(1, fade_out)
        val = max(-1.0, min(1.0, v * scale * g))
        frames.extend(struct.pack("<h", int(val * 32767)))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    print(f"[latte] Nocturne piano WAV generated: {out_wav} ({out_wav.stat().st_size} bytes)")


def render_short(clips: list, music_wav: Path, out_mp4: Path, clip_dur: float = 7.0) -> None:
    segs = []
    for i, raw in enumerate(clips):
        seg = WORK / f"seg_{i}.mp4"
        vf = (
            f"scale=1440:2560:force_original_aspect_ratio=increase,crop=1440:2560,fps=30,setsar=1,"
            f"eq=contrast=1.04:saturation=1.08:brightness=-0.02,"
            f"fade=t=in:st=0:d=0.65,fade=t=out:st={clip_dur - 0.65:.2f}:d=0.65"
        )
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(raw),
            "-t", f"{clip_dur:.2f}", "-vf", vf, "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p",
            str(seg),
        ]
        subprocess.run(cmd, check=True)
        segs.append(seg)

    concat_txt = WORK / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s}'" for s in segs), encoding="utf-8")
    total_dur = len(segs) * clip_dur
    cmd_final = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(music_wav),
        "-af", f"loudnorm=I=-18:TP=-2:LRA=11,afade=t=in:st=0:d=0.8,afade=t=out:st={total_dur - 2.0:.2f}:d=2.0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-t", f"{total_dur:.2f}", "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd_final, check=True)
    print(f"[latte] Rendered Final Short: {out_mp4} ({out_mp4.stat().st_size} bytes, {total_dur:.1f}s)")


def get_access_token() -> str:
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))["access_token"]


def verify_channel(token: str) -> None:
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/channels?part=id,snippet&mine=true",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        items = json.loads(r.read().decode("utf-8")).get("items") or []
    got = items[0]["id"] if items else ""
    if got != TARGET_CHANNEL_ID:
        raise RuntimeError(f"ABORT: Expected BarMX channel {TARGET_CHANNEL_ID}, got {got}")
    print(f"[latte] Channel guard OK: {got}")


def upload_short(token: str, mp4: Path, title: str, description: str) -> str:
    meta = {
        "snippet": {
            "title": title[:98],
            "description": description,
            "tags": ["latte art", "coffee", "barista", "espresso", "piano", "barmx", "cafe", "shorts"],
            "categoryId": "26",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    init_res = subprocess.run([
        "curl", "-sS", "-i", "-X", "POST",
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        "-H", f"Authorization: Bearer {token}",
        "-H", "Content-Type: application/json; charset=UTF-8",
        "-H", f"X-Upload-Content-Length: {mp4.stat().st_size}",
        "-H", "X-Upload-Content-Type: video/mp4",
        "-d", json.dumps(meta),
    ], check=True, capture_output=True, text=True)

    up_url = ""
    for line in init_res.stdout.splitlines():
        if line.lower().startswith("location:"):
            up_url = line.split(":", 1)[1].strip()
            break
    if not up_url:
        raise RuntimeError(f"Missing YouTube resumable Location header: {init_res.stdout[:400]}")

    put_res = subprocess.run([
        "curl", "-sS", "-X", "PUT", up_url,
        "-H", "Content-Type: video/mp4",
        "--data-binary", f"@{mp4}",
    ], check=True, capture_output=True, text=True)
    body = json.loads(put_res.stdout)
    vid = body.get("id")
    if not vid:
        raise RuntimeError(f"YouTube upload failed: {put_res.stdout[:400]}")
    try:
        from yt_comment_helper import post_first_comment
        _tok = locals().get('at') or locals().get('access_token') or locals().get('token') or ''
        post_first_comment(_tok, vid, 'barmx')
    except Exception as _ce:
        print('[yt_comment] err:', _ce)
    return f"https://youtube.com/shorts/{vid}"


def main() -> None:
    clips = fetch_latte_clips(3)
    music_wav = WORK / "nocturne.wav"
    total_dur = len(clips) * 7.0
    generate_nocturne_piano(music_wav, duration=total_dur + 1.0)
    out_mp4 = WORK / "latte_art_short.mp4"
    render_short(clips, music_wav, out_mp4, clip_dur=7.0)

    title = RNG.choice(TITLES)
    stamp = datetime.datetime.utcnow().strftime("%b %d")
    full_title = title.replace("#Shorts", f"({stamp}) #Shorts") if len(title) < 88 else title
    desc = (
        "A quiet moment of faceless latte art accompanied by soft original Nocturne-style piano.\n\n"
        "Running a cafe, bar, or restaurant?\n"
        "• Free inventory & cost tools: https://barmx.com\n"
        "• 10 World Restaurant Menus: https://barmx.com/menus\n"
        "• Cost Calculators: https://barmx.com/calculators\n\n"
        "#LatteArt #Coffee #Barista #Cafe #Piano #BarMX #Shorts"
    )
    token = get_access_token()
    verify_channel(token)
    url = upload_short(token, out_mp4, full_title, desc)
    print(f"[latte] PUBLISHED: {url} | {full_title}")


if __name__ == "__main__":
    main()
