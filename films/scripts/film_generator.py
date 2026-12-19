#!/usr/bin/env python3
"""Standalone High-Quality Hybrid Film & Documentary Generator."""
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
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ], text=True).strip()
    return float(out)


async def synth_tts(text, voice, out_mp3):
    import edge_tts
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-6%")
    await communicate.save(str(out_mp3))


def make_cinematic_backdrop(out_png, width, height, accent_rgb):
    small_w, small_h = 640, 360
    img = Image.new("RGB", (small_w, small_h), (8, 10, 14))
    draw = ImageDraw.Draw(img)
    r, g, b = accent_rgb
    for y in range(small_h):
        t = y / max(1, small_h - 1)
        cr = int(10 + r * 0.22 * (1.0 - abs(t - 0.55) * 1.4))
        cg = int(12 + g * 0.20 * (1.0 - abs(t - 0.55) * 1.4))
        cb = int(16 + b * 0.22 * (1.0 - abs(t - 0.55) * 1.4))
        draw.line([(0, y), (small_w, y)], fill=(max(0, min(255, cr)), max(0, min(255, cg)), max(0, min(255, cb))))
    glow = Image.new("RGBA", (small_w, small_h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([small_w * 0.18, small_h * 0.15, small_w * 0.82, small_h * 0.85], fill=(r, g, b, 55))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=60))
    comp = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    comp.save(out_png, quality=95)


def fetch_or_create_scene_visual(scene, idx, scenes_dir, width, height, film_id):
    custom_dir = Path("films/scenes") / film_id
    for ext in (".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"):
        cand = custom_dir / f"{idx:02d}{ext}"
        if cand.exists():
            return cand
    out_png = scenes_dir / f"{idx:02d}.png"
    make_cinematic_backdrop(out_png, width, height, tuple(scene.get("accent", [160, 120, 80])))
    return out_png


def render_segment(visual_path, audio_path, out_mp4, width, height, fps, crf, preset, motion):
    dur = get_duration(audio_path) + 0.8
    fade_out_st = max(0.0, dur - 0.6)
    ext = visual_path.suffix.lower()
    if ext in {".mp4", ".mov", ".mkv", ".webm"}:
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p,"
            f"eq=brightness=0.02:contrast=1.08,"
            f"fade=t=in:st=0:d=0.6,fade=t=out:st={fade_out_st:.2f}:d=0.6"
        )
        run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(visual_path),
            "-i", str(audio_path), "-t", f"{dur:.2f}", "-vf", vf,
            "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-movflags", "+faststart", str(out_mp4),
        ])
    else:
        frames = max(1, int(round(dur * fps)))
        z_expr = "if(eq(on,1),1.08,max(zoom-0.0005,1.0))" if motion == "zoom_out" else "min(zoom+0.0005,1.08)"
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={width}x{height}:fps={fps},"
            f"format=yuv420p,eq=brightness=0.02:contrast=1.08,"
            f"fade=t=in:st=0:d=0.6,fade=t=out:st={fade_out_st:.2f}:d=0.6"
        )
        run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(visual_path),
            "-i", str(audio_path), "-t", f"{dur:.2f}", "-vf", vf,
            "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-movflags", "+faststart", str(out_mp4),
        ])


def main():
    parser = argparse.ArgumentParser(description="Standalone Film/Documentary Generator")
    parser.add_argument("--config", default="films/configs/film_config.json")
    parser.add_argument("--queue", default="films/data/film_queue.json")
    parser.add_argument("--film-id", default="")
    parser.add_argument("--res", choices=["1080", "4k"], default="")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    target = next(
        (i for i in queue if (args.film_id and i.get("id") == args.film_id) or (not args.film_id and i.get("status", "queued") == "queued")),
        queue[0],
    )

    width, height = cfg["width"], cfg["height"]
    if args.res == "1080":
        width, height = 1920, 1080
    elif args.res == "4k":
        width, height = 3840, 2160

    fps = int(cfg.get("fps", 24))
    crf = int(cfg.get("crf", 18))
    preset = cfg.get("preset", "medium")
    lang = target.get("language", cfg.get("default_language", "ar"))
    voice = cfg["voice_ar"] if lang == "ar" else cfg["voice_en"]

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    film_id = target.get("id", "film")
    work_dir = Path("films/output") / f"_work_{film_id}_{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir = Path("films/output")
    out_dir.mkdir(parents=True, exist_ok=True)

    segments = []
    for idx, sc in enumerate(target["scenes"], start=1):
        audio_mp3 = work_dir / f"narration_{idx:02d}.mp3"
        asyncio.run(synth_tts(sc["narration"], voice, audio_mp3))
        vis_path = fetch_or_create_scene_visual(sc, idx, work_dir, width, height, film_id)
        seg_mp4 = work_dir / f"seg_{idx:02d}.mp4"
        render_segment(vis_path, audio_mp3, seg_mp4, width, height, fps, crf, preset, sc.get("motion", "zoom_in"))
        segments.append(seg_mp4)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.resolve()}'" for s in segments) + "\n", encoding="utf-8")

    master_mp4 = out_dir / f"{film_id}_{ts}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", str(master_mp4)])

    meta = {
        "id": f"{film_id}_{ts}",
        "film_id": film_id,
        "title": target["title"],
        "genre": target.get("genre", "mini_documentary"),
        "language": lang,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration_sec": round(get_duration(master_mp4), 2),
        "size_mb": round(master_mp4.stat().st_size / (1024 * 1024), 2),
        "local_path": str(master_mp4),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (out_dir / "latest_film_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"FILM_READY: {master_mp4} ({meta['duration_sec']}s, {meta['size_mb']} MB, {width}x{height})")


if __name__ == "__main__":
    main()
