import os, json, time, subprocess, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageOps

def humanize_audio(raw_mp3: Path, clean_wav: Path, warm_f="180", warm_g="3.5"):
    af = (
        f"highpass=f=70,"
        f"equalizer=f={warm_f}:width_type=o:width=1.2:g={warm_g},"
        f"equalizer=f=3200:width_type=o:width=1.5:g=-2.5,"
        f"equalizer=f=8500:width_type=o:width=1.5:g=1.5,"
        f"aecho=0.8:0.88:12:0.10,"
        f"acompressor=threshold=-18dB:ratio=2.5:attack=10:release=80,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp3), "-af", af, "-ar", "44100", "-ac", "2", str(clean_wav)], check=True)

def get_duration(path: Path) -> float:
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ]).decode().strip())

def generate_scene_image(prompt: str, out_img: Path, w: int, h: int, seed: int):
    cf_tok, cf_acc = os.getenv("CF_API_TOKEN"), os.getenv("CF_ACCOUNT_ID")
    if cf_tok and cf_acc:
        try:
            req = urllib.request.Request(
                f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                data=json.dumps({"prompt": prompt, "steps": 4}).encode(),
                headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = out_img.with_suffix(".raw.png")
                raw.write_bytes(r.read())
                with Image.open(raw) as im:
                    ImageOps.fit(im.convert("RGB"), (w, h), Image.Resampling.LANCZOS).save(out_img)
                return
        except Exception:
            pass
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width={w}&height={h}&seed={seed}&nologo=true"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        raw = out_img.with_suffix(".raw.jpg")
        raw.write_bytes(r.read())
        with Image.open(raw) as im:
            ImageOps.fit(im.convert("RGB"), (w, h), Image.Resampling.LANCZOS).save(out_img)

def try_hf_hook_video(img_path: Path, out_mp4: Path) -> bool:
    hf_tok = os.getenv("HF_TOKEN")
    if not hf_tok:
        return False
    try:
        req = urllib.request.Request(
            "https://api-inference.huggingface.co/models/stabilityai/stable-video-diffusion-img2vid-xt",
            data=img_path.read_bytes(),
            headers={"Authorization": f"Bearer {hf_tok}", "Content-Type": "application/octet-stream"}
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            if "video" in r.headers.get("content-type", ""):
                out_mp4.write_bytes(r.read())
                return True
    except Exception:
        pass
    return False

def fmt_srt(sec: float) -> str:
    ms = int((sec - int(sec)) * 1000)
    s, m, h = int(sec) % 60, (int(sec) // 60) % 60, int(sec) // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def render_pro_short(scenes, style_prompt, color_grade, voice, rate, pitch, warm_f, warm_g, out_mp4: Path, work_dir: Path, w=1080, h=1920):
    work_dir.mkdir(parents=True, exist_ok=True)
    clips, srt_lines, cursor = [], [], 0.0

    for i, (text, vis) in enumerate(scenes, 1):
        raw_mp3 = work_dir / f"raw_{i}.mp3"
        wav = work_dir / f"clean_{i}.wav"
        img = work_dir / f"scene_{i}.png"
        clip = work_dir / f"clip_{i}.mp4"

        subprocess.run(["edge-tts", "--voice", voice, f"--rate={rate}", f"--pitch={pitch}", "--text", text, "--write-media", str(raw_mp3)], check=True)
        humanize_audio(raw_mp3, wav, warm_f, warm_g)
        dur = get_duration(wav) + 0.4
        generate_scene_image(f"{vis}, {style_prompt}", img, w, h, int(time.time()) + i)

        hook_vid = work_dir / f"hook_{i}.mp4"
        if i == 1 and try_hf_hook_video(img, hook_vid):
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(hook_vid), "-i", str(wav),
                "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},{color_grade},format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", f"{dur:.2f}", str(clip)
            ], check=True)
        else:
            frames = int(dur * 30)
            z = "min(zoom+0.0006,1.10)" if i % 2 == 1 else "if(eq(on,1),1.10,max(1.0,zoom-0.0006))"
            vf = f"scale=2160:-1,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps=30,{color_grade},format=yuv420p"
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(img), "-i", str(wav),
                "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", f"{dur:.2f}", str(clip)
            ], check=True)

        clips.append(clip)
        srt_lines.append(f"{i}\n{fmt_srt(cursor)} --> {fmt_srt(cursor + dur)}\n{text}\n")
        cursor += dur

    concat_txt = work_dir / "list.txt"
    concat_txt.write_text("\n".join([f"file '{c}'" for c in clips]))
    srt_file = work_dir / "subs.srt"
    srt_file.write_text("\n".join(srt_lines), encoding="utf-8")
    merged = work_dir / "merged.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)], check=True)

    sub_style = "Fontsize=20,PrimaryColour=&H00FFFFFF,BackColour=&H80000000,BorderStyle=4,Outline=1,Alignment=2,MarginV=55"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(merged), "-vf", f"subtitles={srt_file}:force_style='{sub_style}'", "-c:a", "copy", str(out_mp4)], check=True)
