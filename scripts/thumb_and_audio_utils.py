import re
import os, re, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageFilter


_AR_SPELL_FIXES = [
    ("انشاء الله", "إن شاء الله"),
    ("إنشاء الله", "إن شاء الله"),
    ("ان شاء الله", "إن شاء الله"),
    ("الذيين", "الذين"),
    ("هاذا", "هذا"),
    ("هاذه", "هذه"),
    ("هاؤلاء", "هؤلاء"),
    ("لاكن", "لكن"),
    ("ذالك", "ذلك"),
    ("كذالك", "كذلك"),
    ("الرحمان", "الرحمن"),
    ("مسؤلية", "مسؤولية"),
    ("شئ", "شيء"),
    ("سئ", "سيء"),
    ("مائه", "مئة"),
    ("مائة", "مئة"),
    ("الي ", "إلى "),
    ("الى ", "إلى "),
    ("او ", "أو "),
    ("اذا ", "إذا "),
    ("اكثر", "أكثر"),
    ("اولئك", "أولئك"),
    ("استخدام", "استخدام"),
    ("الاجابة", "الإجابة"),
    ("الانسان", "الإنسان"),
    ("العالمى", "العالمي"),
    ("التاريخى", "التاريخي"),
    ("العلمى", "العلمي"),
]

def _fix_arabic_orthography(txt: str) -> str:
    if not txt:
        return txt
    # Remove stray markdown / formatting noise
    txt = re.sub(r"[*_`#]+", " ", txt)
    for bad, good in _AR_SPELL_FIXES:
        txt = txt.replace(bad, good)
    # Fix Arabic punctuation spacing
    txt = re.sub(r"\s+([،؛؟!.])", r"\1", txt)
    txt = re.sub(r",(?=\s*[\u0600-\u06FF])", "،", txt)
    txt = re.sub(r"\?(?=\s*$|[\s\u0600-\u06FF])", "؟", txt)
    txt = re.sub(r"\.{4,}", "...", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip()
    return txt

def sanitize_tts_text(text: str, is_arabic: bool = True) -> str:
    if is_arabic:
        text = _fix_arabic_orthography(text)
    if not text:
        return text
    t = text.replace("—", " ").replace("–", " ").replace("...", "، ").replace("…", "، ")
    t = re.sub(r'["“”«»`*_#]+', '', t)
    if is_arabic:
        t = re.sub(r'(?:^|(?<=\s))و\s+(?=\S)', 'و', t)
        t = re.sub(r'\s+([،.؟!:])', r'\1', t)
        t = re.sub(r'([،.؟!:])(?=\S)', r'\1 ', t)
    t = re.sub(r'\s{2,}', ' ', t).strip()
    return t

def _has_raqm() -> bool:
    try:
        from PIL import features
        return bool(features.check("raqm"))
    except Exception:
        return False

def _shape_ar(text: str) -> str:
    if _has_raqm():
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text

def _pick_font(size: int, is_arabic: bool = False):
    import glob
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
        *sorted(glob.glob("/usr/share/fonts/**/Noto*Arabic*Bold*.ttf", recursive=True)),
        *sorted(glob.glob("/usr/share/fonts/**/*Arabic*Bold*.ttf", recursive=True)),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ] if is_arabic else [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        *sorted(glob.glob("/usr/share/fonts/**/NotoSans-Bold.ttf", recursive=True)),
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _shorten_thumb_hook(text: str, max_words: int = 4) -> str:
    if not text:
        return ""
    # Split off subtitles / channel suffixes after | or — or :
    head = re.split(r"\s*[|—–]|\s+#", text.strip())[0]
    head = re.sub(r"[:،,!?؟.]+$", "", head).strip()
    words = [w for w in head.split() if w]
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]).rstrip(":،,")

def build_hq_thumbnail(bg_path: str, hook_text: str, out_path: str,
                       is_arabic: bool = False, accent: str = "#d99a26",
                       badge: str = "", size=(1280, 720)) -> str:
    w, h = size
    if bg_path and os.path.exists(bg_path):
        im = Image.open(bg_path).convert("RGB")
        iw, ih = im.size
        scale = max(w / iw, h / ih)
        im = im.resize((int(iw * scale), int(ih * scale)), Image.Resampling.LANCZOS)
        left, top = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((left, top, left + w, top + h))
    else:
        im = Image.new("RGB", (w, h), (11, 28, 38))

    im = im.filter(ImageFilter.GaussianBlur(radius=1.2))
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for y in range(h):
        alpha = int(60 + 185 * (y / h) ** 1.3)
        od.line([(0, y), (w, y)], fill=(7, 18, 26, alpha))
    od.rectangle([(0, h - 14), (w, h)], fill=accent)
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    draw = ImageDraw.Draw(im)

    if badge:
        bf = _pick_font(34, is_arabic)
        bt = _shape_ar(badge) if is_arabic else badge.upper()
        bb = draw.textbbox((0, 0), bt, font=bf)
        bw, bh = bb[2] - bb[0] + 44, bb[3] - bb[1] + 22
        bx = w - bw - 60 if is_arabic else 60
        draw.rounded_rectangle([(bx, 50), (bx + bw, 50 + bh)], radius=12, fill=accent)
        draw.text((bx + 22, 50 + 8), bt, font=bf, fill=(11, 28, 38))

    words = hook_text.strip().split()
    lines, cur = [], []
    for wd in words:
        if len(" ".join(cur + [wd])) > (22 if is_arabic else 20) and cur:
            lines.append(" ".join(cur))
            cur = [wd]
        else:
            cur.append(wd)
    if cur:
        lines.append(" ".join(cur))
    lines = lines[:3]

    tf = _pick_font(78 if len(lines) <= 2 else 66, is_arabic)
    y_start = h - 70 - len(lines) * 98
    for i, ln in enumerate(lines):
        txt = _shape_ar(ln) if is_arabic else ln
        tb = draw.textbbox((0, 0), txt, font=tf)
        tw = tb[2] - tb[0]
        x = (w - tw) // 2
        y = y_start + i * 98
        draw.text((x + 4, y + 4), txt, font=tf, fill=(0, 0, 0))
        draw.text((x, y), txt, font=tf, fill=(255, 255, 255))

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    im.save(out_path, "JPEG", quality=95, optimize=True)
    return out_path

def upload_youtube_thumbnail(access_token: str, video_id: str, thumb_path: str) -> bool:
    if not (access_token and video_id and os.path.exists(thumb_path)):
        return False
    url = f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}"
    with open(thumb_path, "rb") as f:
        data = f.read()
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(data)),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return 200 <= resp.status < 300

# === 10-Point Cinematic Realism Upgrade ===
CINEMATIC_VF = (
    "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
    "crop=1080:1920,"
    "eq=contrast=1.08:saturation=1.06:gamma=0.96,"
    "colorbalance=rs=-0.02:gs=0.0:bs=0.03:rh=0.03:gh=0.01:bh=-0.02,"
    "unsharp=5:5:0.45:5:5:0.0,"
    "noise=c0s=5:c0f=t+u,"
    "vignette=PI/5,"
    "format=yuv420p"
)

CINEMATIC_ENC_ARGS = [
    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
    "-tune", "grain", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
]

CINEMATIC_AF = (
    "aresample=48000,"
    "highpass=f=60,"
    "equalizer=f=180:width_type=o:width=1.5:g=1.5,"
    "equalizer=f=3500:width_type=o:width=1.5:g=1.2,"
    "acompressor=threshold=-18dB:ratio=2:attack=20:release=250,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)

def is_duplicate_title(new_title: str, ledger_path: str = "data/published_ledger.json", threshold: float = 0.68) -> bool:
    import json, difflib
    try:
        p = __import__("pathlib").Path(ledger_path)
        if not p.exists():
            return False
        items = json.loads(p.read_text(encoding="utf-8"))
        nt = re.sub(r'\W+', ' ', new_title.lower()).strip()
        for it in items:
            ot = re.sub(r'\W+', ' ', str(it.get("title", "")).lower()).strip()
            if ot and (nt == ot or difflib.SequenceMatcher(None, nt, ot).ratio() >= threshold):
                return True
    except Exception:
        pass
    return False

CINEMATIC_VF_LANDSCAPE = (
    "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,"
    "crop=1920:1080,"
    "eq=contrast=1.08:saturation=1.06:gamma=0.96,"
    "colorbalance=rs=-0.02:gs=0.0:bs=0.03:rh=0.03:gh=0.01:bh=-0.02,"
    "unsharp=5:5:0.45:5:5:0.0,"
    "noise=c0s=5:c0f=t+u,"
    "vignette=PI/5,"
    "format=yuv420p"
)
