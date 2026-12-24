#!/usr/bin/env python3
"""V3 Cinema Generator: Faster Arabic TTS (+12%), smart tag-matched B-roll (no repeats), Arabic Pop-up Info Cards."""
import argparse
import asyncio
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib import parse, request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

USED_VIDEO_IDS = set()


def run(cmd):
    print(">", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)


def get_duration(path):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip())


async def synth_tts(text, voice, out_mp3):
    import edge_tts

    clean = re.sub(r"[*_`#~<>\[\]{}|]+", " ", str(text or ""))
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        raise ValueError("Empty narration text for TTS")

    voices = []
    for v in (voice or "ar-LB-RamiNeural", "ar-LB-RamiNeural"):
        if v and v not in voices:
            voices.append(v)

    last_err = None
    for v in voices:
        for attempt in range(1, 4):
            try:
                import sys
                sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
                from emotion_director import get_edge_prosody
                _emo, _er, _ep = get_edge_prosody(clean, is_arabic=True, default_rate="+0%", default_pitch="-1Hz")
                print(f"[cinema-emo] {_emo} rate={_er} pitch={_ep}")
                await edge_tts.Communicate(text=clean, voice=v, rate=_er, pitch=_ep).save(str(out_mp3))
                if Path(out_mp3).exists() and Path(out_mp3).stat().st_size > 1000:
                    return
                raise RuntimeError("Empty audio file")
            except Exception as e:
                last_err = e
                print(f"[tts] {v} attempt {attempt} failed: {e}")
                await asyncio.sleep(1.5 * attempt)

    raise RuntimeError(f"All TTS voices failed: {last_err}")


def _ar_shape(text: str) -> str:
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def _load_ar_font(size: int):
    for cand in (
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(cand).exists():
            return ImageFont.truetype(cand, size)
    return ImageFont.load_default()


def make_popup_card(out_png: Path, title: str, body: str, accent_rgb=(245, 158, 11)):
    """Draws a sleek translucent Arabic pop-up info card (RGBA PNG) to overlay on video."""
    w, h = 760, 170
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r, g, b = accent_rgb
    d.rounded_rectangle([8, 8, w - 8, h - 8], radius=22, fill=(11, 15, 25, 222), outline=(r, g, b, 235), width=3)
    d.rounded_rectangle([w - 22, 26, w - 12, h - 26], radius=6, fill=(r, g, b, 255))

    f_title = _load_ar_font(30)
    f_body = _load_ar_font(28)

    t_shaped = _ar_shape(title.strip()[:34])
    b_shaped = _ar_shape(body.strip()[:78])
    d.text((w - 40, 34), t_shaped, font=f_title, fill=(r, g, b, 255), anchor="ra")
    d.text((w - 40, 92), b_shaped, font=f_body, fill=(241, 245, 249, 255), anchor="ra")
    img.save(out_png)
    return out_png


def make_cinematic_backdrop(out_png, width, height, accent_rgb):
    sw, sh = 640, 360
    img = Image.new("RGB", (sw, sh), (8, 11, 18))
    d = ImageDraw.Draw(img)
    r, g, b = accent_rgb
    for y in range(sh):
        t = y / max(1, sh - 1)
        f = 1.0 - abs(t - 0.5) * 1.4
        d.line([(0, y), (sw, y)], fill=(max(0, min(255, int(10 + r * 0.22 * f))), max(0, min(255, int(13 + g * 0.2 * f))), max(0, min(255, int(20 + b * 0.22 * f)))))
    glow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([sw * 0.18, sh * 0.14, sw * 0.82, sh * 0.86], fill=(r, g, b, 64))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=60))
    Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB").resize((width, height), Image.Resampling.LANCZOS).save(out_png)


def _fetch_pixabay_best(query: str, out_mp4: Path):
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key or not query:
        return None
    q_words = {w.lower() for w in re.findall(r"[a-zA-Z]+", query) if len(w) > 2}
    url = f"https://pixabay.com/api/videos/?key={parse.quote(key)}&q={parse.quote(query)}&per_page=10&safesearch=true"
    try:
        with request.urlopen(request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as resp:
            hits = json.loads(resp.read().decode("utf-8")).get("hits", [])
        scored = []
        for h in hits:
            hid = f"pxb:{h.get('id')}"
            if hid in USED_VIDEO_IDS:
                continue
            tags = {t.strip().lower() for t in str(h.get("tags", "")).split(",")}
            overlap = sum(1 for qw in q_words if any(qw in t for t in tags))
            dur = float(h.get("duration") or 0)
            score = overlap * 10 + (2 if 6 <= dur <= 45 else 0)
            scored.append((score, hid, h))
        scored.sort(key=lambda x: x[0], reverse=True)
        for score, hid, h in scored[:3]:
            vids = h.get("videos", {})
            for qname in ("large", "medium"):
                dl = vids.get(qname, {}).get("url")
                if dl:
                    with request.urlopen(request.Request(dl, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as vr:
                        out_mp4.write_bytes(vr.read())
                    if out_mp4.stat().st_size > 200_000:
                        USED_VIDEO_IDS.add(hid)
                        print(f"[broll] Pixabay OK ({query}, score={score}, tags={h.get('tags')})")
                        return out_mp4
    except Exception as e:
        print(f"[broll] Pixabay fail ({query}): {e}")
    return None


def _fetch_pexels_best(query: str, out_mp4: Path):
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return None
    url = f"https://api.pexels.com/videos/search?query={parse.quote(query)}&orientation=landscape&per_page=8"
    try:
        with request.urlopen(request.Request(url, headers={"Authorization": key, "User-Agent": "Mozilla/5.0"}), timeout=25) as resp:
            vids = json.loads(resp.read().decode("utf-8")).get("videos", [])
        for v in vids:
            vid = f"pxl:{v.get('id')}"
            if vid in USED_VIDEO_IDS:
                continue
            files = sorted(
                [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1280],
                key=lambda x: abs((x.get("width") or 0) - 1920),
            )
            if files:
                with request.urlopen(request.Request(files[0]["link"], headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as vr:
                    out_mp4.write_bytes(vr.read())
                if out_mp4.stat().st_size > 200_000:
                    USED_VIDEO_IDS.add(vid)
                    print(f"[broll] Pexels OK ({query})")
                    return out_mp4
    except Exception as e:
        print(f"[broll] Pexels fail ({query}): {e}")
    return None


def fetch_scene_visual(scene, idx, work_dir, film_id):
    raw_q = str(scene.get("shot_query") or scene.get("visual_keywords") or scene.get("visual_prompt") or "").strip()
    words = [w for w in re.findall(r"[a-zA-Z]+", raw_q) if len(w) > 2][:3]
    query = " ".join(words)
    out_mp4 = work_dir / f"clip_{idx:02d}.mp4"
    if query:
        got = _fetch_pexels_best(query, out_mp4) or _fetch_pixabay_best(query, out_mp4)
        if got:
            return got
        # Try single primary noun before falling back to styled card
        got = _fetch_pixabay_best(words[0], out_mp4)
        if got:
            return got
    out_png = work_dir / f"bg_{idx:02d}.png"
    make_cinematic_backdrop(out_png, 1920, 1080, tuple(scene.get("accent", [245, 158, 11])))
    return out_png


def render_segment(visual_path, audio_path, popup_png, out_mp4, out_w, out_h, fps, crf, preset, ambient_vol):
    dur = get_duration(audio_path) + 0.5
    fade_out_st = max(0.0, dur - 0.4)
    is_vid = visual_path.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}
    v_in = ["-stream_loop", "-1", "-i", str(visual_path)] if is_vid else ["-loop", "1", "-i", str(visual_path)]
    vf = f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},setsar=1,fps={fps},format=yuv420p,eq=brightness=0.01:contrast=1.08,fade=t=in:st=0:d=0.4,fade=t=out:st={fade_out_st:.2f}:d=0.4"

    if popup_png and popup_png.exists() and dur > 4.0:
        st_in = 1.2
        st_out = max(2.2, min(dur - 1.2, 8.5))
        fc = (
            f"[0:v]{vf}[base];"
            f"[3:v]format=rgba,fade=t=in:st={st_in}:d=0.5:alpha=1,fade=t=out:st={st_out:.2f}:d=0.5:alpha=1[pop];"
            f"[base][pop]overlay=x=60:y=H-h-60:enable='between(t,{st_in},{st_out+0.6:.2f})'[vout];"
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.5,volume=1.0[vo];"
            f"[2:a]aresample=48000,aformat=channel_layouts=stereo,lowpass=f=220,volume={ambient_vol:.3f}[bg];"
            f"[vo][bg]amix=inputs=2:duration=first:normalize=0:dropout_transition=0[aout]"
        )
        inputs = [*v_in, "-i", str(audio_path), "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.45:duration={dur:.2f}", "-loop", "1", "-i", str(popup_png)]
    else:
        fc = (
            f"[0:v]{vf}[vout];"
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.5,volume=1.0[vo];"
            f"[2:a]aresample=48000,aformat=channel_layouts=stereo,lowpass=f=220,volume={ambient_vol:.3f}[bg];"
            f"[vo][bg]amix=inputs=2:duration=first:normalize=0:dropout_transition=0[aout]"
        )
        inputs = [*v_in, "-i", str(audio_path), "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.45:duration={dur:.2f}"]

    run([
        "ffmpeg", "-y", *inputs, "-t", f"{dur:.2f}",
        "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(out_mp4),
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="films/configs/film_config.json")
    ap.add_argument("--episode", default="films/data/current_episode.json")
    ap.add_argument("--res", choices=["1080", "4k"], default="1080")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    ep = json.loads(Path(args.episode).read_text(encoding="utf-8"))
    out_w, out_h = (1920, 1080) if args.res == "1080" else (3840, 2160)
    fps, crf, preset = int(cfg.get("fps", 24)), int(cfg.get("crf", 18)), cfg.get("preset", "veryfast")
    ambient_vol = float(cfg.get("ambient_volume", 0.05))
    voice = cfg["voice_ar"] if ep.get("language", "ar") == "ar" else cfg["voice_en"]

    ts = ep.get("run_tag") or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    film_id = ep.get("id", "episode")
    work_dir = Path("films/output") / f"_work_{film_id}_{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir = Path("films/output")
    out_dir.mkdir(parents=True, exist_ok=True)

    segments = []
    for idx, sc in enumerate(ep["scenes"], start=1):
        audio_mp3 = work_dir / f"narration_{idx:02d}.mp3"
        asyncio.run(synth_tts(sc["narration"], voice, audio_mp3))
        vis = fetch_scene_visual(sc, idx, work_dir, film_id)
        popup_png = None
        ct = str(sc.get("callout_title", "")).strip()
        cb = str(sc.get("callout_text", "")).strip()
        if ct and cb:
            popup_png = make_popup_card(work_dir / f"pop_{idx:02d}.png", ct, cb, tuple(sc.get("accent", [245, 158, 11])))
        seg = work_dir / f"seg_{idx:02d}.mp4"
        render_segment(vis, audio_mp3, popup_png, seg, out_w, out_h, fps, crf, preset, ambient_vol)
        segments.append(seg)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.resolve()}'" for s in segments) + "\n", encoding="utf-8")
    master = out_dir / f"{film_id}_{ts}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", str(master)])

    meta = {
        "id": f"{film_id}_{ts}", "film_id": film_id, "title": ep["title"],
        "genre": ep.get("genre", "science_history_dark_comedy"), "language": ep.get("language", "ar"),
        "writer_provider": ep.get("writer_provider", "ai"), "resolution": f"{out_w}x{out_h}",
        "fps": fps, "duration_sec": round(get_duration(master), 2),
        "size_mb": round(master.stat().st_size / (1024 * 1024), 2),
        "local_path": str(master), "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (out_dir / "latest_film_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"FILM_READY: {master} ({meta['duration_sec']}s, {meta['size_mb']} MB, {out_w}x{out_h})")


if __name__ == "__main__":
    main()
