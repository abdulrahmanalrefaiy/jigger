#!/usr/bin/env python3
"""Automated QA Agent for Cinema Long-Form Full HD episodes before YouTube upload."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def probe_video(mp4_path: Path):
    cmd = [
        "ffprobe", "-v", "error", "-show_format", "-show_streams",
        "-of", "json", str(mp4_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--min-words", type=int, default=600)
    ap.add_argument("--min-duration", type=float, default=180.0)
    ap.add_argument("--min-mb", type=float, default=5.0)
    args = ap.parse_args()

    errors = []
    ep_path = Path(args.episode)
    mp4_path = Path(args.video)

    if not ep_path.exists():
        errors.append(f"Episode JSON missing: {ep_path}")
    else:
        ep = json.loads(ep_path.read_text(encoding="utf-8"))
        scenes = ep.get("scenes", [])
        words = sum(len(str(s.get("narration", "")).split()) for s in scenes)
        print(f"[QA] Script scenes={len(scenes)}, words={words}")
        if len(scenes) < 4:
            errors.append(f"Too few scenes: {len(scenes)} (need >= 4)")
        if words < args.min_words:
            errors.append(f"Script too short: {words} words (need >= {args.min_words})")

    if not mp4_path.exists():
        errors.append(f"Video file missing: {mp4_path}")
    else:
        size_mb = mp4_path.stat().st_size / (1024 * 1024)
        print(f"[QA] Video size={size_mb:.2f} MB")
        if size_mb < args.min_mb:
            errors.append(f"Video too small: {size_mb:.2f} MB (need >= {args.min_mb} MB)")

        try:
            info = probe_video(mp4_path)
            streams = info.get("streams", [])
            v_streams = [s for s in streams if s.get("codec_type") == "video"]
            a_streams = [s for s in streams if s.get("codec_type") == "audio"]
            dur = float(info.get("format", {}).get("duration", 0))
            print(f"[QA] Duration={dur:.1f}s, video_streams={len(v_streams)}, audio_streams={len(a_streams)}")

            if not v_streams:
                errors.append("Missing video stream")
            else:
                w = int(v_streams[0].get("width", 0))
                h = int(v_streams[0].get("height", 0))
                print(f"[QA] Resolution={w}x{h}")
                if w < 1920 or h < 1080:
                    errors.append(f"Resolution below Full HD: {w}x{h} (expected 1920x1080)")

            if not a_streams:
                errors.append("Missing audio stream")

            if dur < args.min_duration:
                errors.append(f"Duration too short: {dur:.1f}s (need >= {args.min_duration}s)")
        except Exception as e:
            errors.append(f"ffprobe failed: {e}")

    if errors:
        print("[QA] FAILED - blocking YouTube publish:")
        for err in errors:
            print("  -", err)
        sys.exit(1)

    print("[QA] PASSED - approved for Athar YouTube scheduled publish (7:00 PM Beirut).")


if __name__ == "__main__":
    main()
