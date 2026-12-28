#!/usr/bin/env python3
"""Hard QA Gate: blocks broken, black, silent, or out-of-sync videos before YouTube upload."""
import json, os, re, subprocess, tempfile, urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
TG_DEFAULT = "https://gwhwevsjfrqewvoeaquz.supabase.co/functions/v1/notify-telegram"

def _alert_tg(msg: str):
    try:
        url = os.environ.get("TELEGRAM_WEBHOOK_URL", TG_DEFAULT)
        body = json.dumps({"message": msg, "text": msg}).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass

def _probe(mp4: str):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", mp4],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)

def _check_frames(mp4: str, dur: float, issues: list):
    from PIL import Image, ImageStat
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        for pct in (0.20, 0.50, 0.80):
            ts = max(0.2, min(dur - 0.2, dur * pct))
            png = os.path.join(td, f"f_{int(pct*100)}.png")
            subprocess.run(["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", mp4, "-frames:v", "1", png],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not os.path.exists(png):
                bad += 1
                continue
            st = ImageStat.Stat(Image.open(png).convert("RGB"))
            mean_v = sum(st.mean) / 3.0
            std_v = max(st.stddev)
            if (mean_v < 6.0 and std_v < 18.0) or std_v < 8.0:
                issues.append(f"dark/blank frame at {int(pct*100)}% (mean={mean_v:.1f}, std={std_v:.1f})")
    if bad >= 2:
        issues.append("failed to extract QA frames")

def _check_audio_volume(mp4: str, issues: list):
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", mp4, "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    m = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", res.stderr)
    if not m:
        issues.append("could not measure audio volume")
        return
    mean_db = float(m.group(1))
    if mean_db < -45.0:
        issues.append(f"audio nearly silent (mean_volume={mean_db:.1f} dB)")


def auto_heal_video(mp4: str, issues: list) -> bool:
    """Best-effort FFmpeg auto-heal for quiet audio, A/V mismatch, or slightly dark frames."""
    if not os.path.exists(mp4) or not issues:
        return False
    need_audio = any("audio nearly silent" in x or "could not measure audio" in x for x in issues)
    need_sync = any("A/V duration mismatch" in x for x in issues)
    need_bright = any("dark/blank frame" in x for x in issues)
    if not (need_audio or need_sync or need_bright):
        return False
    healed = mp4 + ".healed.mp4"
    cmd = ["ffmpeg", "-y", "-i", mp4]
    if need_bright:
        cmd += ["-vf", "eq=brightness=0.08:gamma=1.25:contrast=1.08"]
    else:
        cmd += ["-c:v", "copy"]
    if need_audio:
        cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-c:a", "copy"]
    if need_sync:
        cmd += ["-shortest"]
    cmd += ["-movflags", "+faststart", healed]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if res.returncode == 0 and os.path.exists(healed) and os.path.getsize(healed) > 200 * 1024:
        os.replace(healed, mp4)
        print(f"[AUTO-HEAL] applied fixes (audio={need_audio}, sync={need_sync}, bright={need_bright}) to {Path(mp4).name}")
        return True
    if os.path.exists(healed):
        try:
            os.remove(healed)
        except Exception:
            pass
    return False

def enforce_qa_gate(mp4_path, title: str, channel: str, min_dur: float = 15.0, min_w: int = 720, min_h: int = 720, _healed: bool = False):
    mp4 = str(mp4_path)
    issues = []
    if not os.path.exists(mp4):
        issues.append("MP4 file does not exist")
    else:
        size_kb = os.path.getsize(mp4) / 1024.0
        if size_kb < 200:
            issues.append(f"MP4 too small ({size_kb:.0f} KB)")
        if not title or len(title.strip()) < 6:
            issues.append("title missing or too short")
        try:
            info = _probe(mp4)
            streams = info.get("streams", [])
            v_streams = [s for s in streams if s.get("codec_type") == "video"]
            a_streams = [s for s in streams if s.get("codec_type") == "audio"]
            if not v_streams:
                issues.append("no video stream")
            if not a_streams:
                issues.append("no audio stream")
            dur = float(info.get("format", {}).get("duration", 0) or 0)
            if dur < min_dur:
                issues.append(f"duration too short ({dur:.1f}s < {min_dur:.1f}s)")
            if v_streams:
                w = int(v_streams[0].get("width", 0) or 0)
                h = int(v_streams[0].get("height", 0) or 0)
                if w < min_w or h < min_h:
                    issues.append(f"resolution too low ({w}x{h} < {min_w}x{min_h})")
            if v_streams and a_streams:
                vd = float(v_streams[0].get("duration") or dur)
                ad = float(a_streams[0].get("duration") or dur)
                if (ad - vd > 5.0) or (vd - ad > (120.0 if vd >= 180.0 else 5.0)):
                    issues.append(f"A/V duration mismatch (video={vd:.1f}s, audio={ad:.1f}s)")
            if dur > 1.0 and v_streams:
                _check_frames(mp4, dur, issues)
            if a_streams:
                _check_audio_volume(mp4, issues)
        except Exception as e:
            issues.append(f"probe error: {type(e).__name__}: {e}")

    if issues and not _healed:
        if auto_heal_video(mp4, issues):
            ok = enforce_qa_gate(mp4, title, channel, min_dur=min_dur, min_w=min_w, min_h=min_h, _healed=True)
            if ok:
                _alert_tg(f"🛠️ AUTO-HEALED [{channel}]\nTitle: {title}\nFixed: " + ", ".join(issues))
            return ok
    if issues:
        msg = f"🛑 QA GATE BLOCKED [{channel}]\nTitle: {title}\nReasons:\n- " + "\n- ".join(issues)
        print(msg)
        _alert_tg(msg)
        raise RuntimeError(msg)
    print(f"[QA GATE OK] {channel} | {Path(mp4).name} | {os.path.getsize(mp4)//1024} KB")
    return True

def check_brand_bible(text: str, channel: str) -> list:
    """Return list of banned phrases from data/brand_bible.json found in text."""
    import json as _json
    from pathlib import Path as _Path
    bp = _Path('data/brand_bible.json')
    if not bp.exists() or not text:
        return []
    try:
        data = _json.loads(bp.read_text(encoding='utf-8'))
        banned = data.get(channel, {}).get('banned_phrases', [])
    except Exception:
        return []
    low = text.lower()
    return [p for p in banned if p.lower() in low]

