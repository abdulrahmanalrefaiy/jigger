#!/usr/bin/env python3
"""Cloud-Optimized 4K Long-Form Documentary Generator."""
import argparse
import asyncio
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def run(cmd):
    print(">", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True)


def get_duration(path):
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip())


async def synth_tts(text, voice, out_mp3):
    import re
    import edge_tts

    clean = re.sub(r"[*_`#~<>\[\]{}|]+", " ", str(text or ""))
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        raise ValueError("Empty narration text for TTS")

    voices = []
    for v in (voice, "ar-SA-HamedNeural", "ar-LB-RamiNeural", "ar-SY-LaithNeural", "ar-EG-SalmaNeural"):
        if v and v not in voices:
            voices.append(v)

    last_err = None
    for v in voices:
        for attempt in range(1, 4):
            try:
                await edge_tts.Communicate(text=clean, voice=v, rate="+2%").save(str(out_mp3))
                if Path(out_mp3).exists() and Path(out_mp3).stat().st_size > 1000:
                    return
                raise RuntimeError("Empty audio file saved")
            except Exception as e:
                last_err = e
                print(f"[tts] {v} attempt {attempt} failed: {e}")
                await asyncio.sleep(1.5 * attempt)

    raise RuntimeError(f"All TTS voices failed: {last_err}")


def make_cinematic_backdrop(out_png, width, height, accent_rgb):
    sw, sh = 640, 360
    img = Image.new("RGB", (sw, sh), (7, 9, 13))
    d = ImageDraw.Draw(img)
    r, g, b = accent_rgb
    for y in range(sh):
        t = y / max(1, sh - 1)
        f = 1.0 - abs(t - 0.52) * 1.45
        d.line([(0, y), (sw, y)], fill=(max(0, min(255, int(9 + r * 0.25 * f))), max(0, min(255, int(11 + g * 0.22 * f))), max(0, min(255, int(15 + b * 0.24 * f)))))
    glow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([sw * 0.16, sh * 0.12, sw * 0.84, sh * 0.88], fill=(r, g, b, 68))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=62))
    Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB").resize((width, height), Image.Resampling.LANCZOS).save(out_png)



def _fetch_pexels_video(query, out_mp4):
    import os
    from urllib import parse, request
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return None
    url = f"https://api.pexels.com/videos/search?query={parse.quote(query)}&orientation=landscape&per_page=5"
    req = request.Request(url, headers={"Authorization": key, "User-Agent": "Mozilla/5.0"})
    try:
        with request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for v in data.get("videos", []):
            files = sorted(
                [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1280],
                key=lambda x: abs((x.get("width") or 0) - 1920),
            )
            if files:
                dl = files[0]["link"]
                with request.urlopen(request.Request(dl, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as vr:
                    out_mp4.write_bytes(vr.read())
                if out_mp4.stat().st_size > 200_000:
                    print(f"[broll] Pexels clip OK ({query}) -> {out_mp4.name}")
                    return out_mp4
    except Exception as e:
        print(f"[broll] Pexels fail ({query}): {e}")
    return None


def _fetch_pixabay_video(query, out_mp4):
    import os
    from urllib import parse, request
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key or not query:
        return None
    url = f"https://pixabay.com/api/videos/?key={parse.quote(key)}&q={parse.quote(query)}&per_page=5&safesearch=true"
    req = request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for hit in data.get("hits", []):
            vids = hit.get("videos", {})
            for qname in ("large", "medium"):
                cand = vids.get(qname, {})
                dl = cand.get("url")
                if dl:
                    with request.urlopen(request.Request(dl, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as vr:
                        out_mp4.write_bytes(vr.read())
                    if out_mp4.stat().st_size > 200_000:
                        print(f"[broll] Pixabay clip OK ({query}) -> {out_mp4.name}")
                        return out_mp4
    except Exception as e:
        print(f"[broll] Pixabay fail ({query}): {e}")
    return None


def fetch_or_create_scene_visual(scene, idx, scenes_dir, film_id):
    custom_dir = Path("films/scenes") / film_id
    for ext in (".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"):
        cand = custom_dir / f"{idx:02d}{ext}"
        if cand.exists():
            return cand

    # Build clean short English keywords from visual_keywords or visual_prompt
    raw_q = str(scene.get("visual_keywords") or scene.get("visual_prompt") or "history science documentary").strip()
    words = [w for w in raw_q.replace(",", " ").split() if w.isalpha() and len(w) > 2][:4]
    query = " ".join(words) or "cinematic documentary"

    out_mp4 = scenes_dir / f"{idx:02d}.mp4"
    got = _fetch_pexels_video(query, out_mp4) or _fetch_pixabay_video(query, out_mp4)
    if got:
        return got

    # Broader fallback query before gradient backdrop
    got = _fetch_pexels_video("night city documentary", out_mp4) or _fetch_pixabay_video("nature dark", out_mp4)
    if got:
        return got

    out_png = scenes_dir / f"{idx:02d}.png"
    make_cinematic_backdrop(out_png, 1920, 1080, tuple(scene.get("accent", [190, 130, 70])))
    return out_png


def render_segment(visual_path, audio_path, out_mp4, out_w, out_h, fps, crf, preset, motion, ambient_vol):
    dur = get_duration(audio_path) + 0.7
    fade_out_st = max(0.0, dur - 0.5)
    upscale = f",scale={out_w}:{out_h}:flags=lanczos" if (out_w, out_h) != (1920, 1080) else ""
    if visual_path.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}:
        vf = f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps={fps}{upscale},format=yuv420p,eq=brightness=0.02:contrast=1.08,fade=t=in:st=0:d=0.45,fade=t=out:st={fade_out_st:.2f}:d=0.45"
        v_in = ["-stream_loop", "-1", "-i", str(visual_path)]
    else:
        frames = max(1, int(round(dur * fps)))
        z_expr = "if(eq(on,1),1.08,max(zoom-0.00045,1.0))" if motion == "zoom_out" else "min(zoom+0.00045,1.08)"
        vf = f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps={fps}{upscale},format=yuv420p,eq=brightness=0.02:contrast=1.08,fade=t=in:st=0:d=0.5,fade=t=out:st={fade_out_st:.2f}:d=0.5"
        v_in = ["-loop", "1", "-i", str(visual_path)]
    af = f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur=0.7,volume=1.0[vo];[2:a]aresample=48000,aformat=channel_layouts=stereo,lowpass=f=240,volume={ambient_vol:.3f}[bg];[vo][bg]amix=inputs=2:duration=first:normalize=0:dropout_transition=0[aout]"
    run([
        "ffmpeg", "-y", *v_in, "-i", str(audio_path),
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.5:duration={dur:.2f}",
        "-t", f"{dur:.2f}", "-filter_complex", f"[0:v]{vf}[vout];{af}",
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out_mp4),
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="films/configs/film_config.json")
    parser.add_argument("--episode", default="films/data/current_episode.json")
    parser.add_argument("--res", choices=["1080", "4k"], default="")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    ep = json.loads(Path(args.episode).read_text(encoding="utf-8"))
    out_w, out_h = (1920, 1080) if args.res == "1080" else ((3840, 2160) if args.res == "4k" else (cfg["width"], cfg["height"]))
    fps, crf, preset = int(cfg.get("fps", 24)), int(cfg.get("crf", 19)), cfg.get("preset", "veryfast")
    ambient_vol = float(cfg.get("ambient_volume", 0.08))
    lang = ep.get("language", cfg.get("default_language", "ar"))
    voice = cfg["voice_ar"] if lang == "ar" else cfg["voice_en"]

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
        vis = fetch_or_create_scene_visual(sc, idx, work_dir, film_id)
        seg = work_dir / f"seg_{idx:02d}.mp4"
        render_segment(vis, audio_mp3, seg, out_w, out_h, fps, crf, preset, sc.get("motion", "zoom_in"), ambient_vol)
        segments.append(seg)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.resolve()}'" for s in segments) + "\n", encoding="utf-8")
    master = out_dir / f"{film_id}_{ts}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", str(master)])

    meta = {
        "id": f"{film_id}_{ts}", "film_id": film_id, "title": ep["title"],
        "genre": ep.get("genre", "science_history_dark_comedy"), "language": lang,
        "writer_provider": ep.get("writer_provider", "manual"),
        "resolution": f"{out_w}x{out_h}", "fps": fps,
        "duration_sec": round(get_duration(master), 2),
        "size_mb": round(master.stat().st_size / (1024 * 1024), 2),
        "local_path": str(master), "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (out_dir / "latest_film_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"FILM_READY: {master} ({meta['duration_sec']}s, {meta['size_mb']} MB, {out_w}x{out_h})")


if __name__ == "__main__":
    main()
