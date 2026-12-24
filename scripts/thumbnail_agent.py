#!/usr/bin/env python3
"""Full HD Thumbnail Agent: prevents upside-down/rotated images, sharp Arabic/English bold text, high contrast."""
import os, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageStat, features

_AR_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/hosny/Amiri-Bold.ttf",
    "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
_EN_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

def _find_font(is_arabic: bool, size: int):
    cands = _AR_FONT_CANDIDATES if is_arabic else _EN_FONT_CANDIDATES
    for fp in cands:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()

def _has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text or ""))

def _shape_arabic(text: str) -> str:
    if not _has_arabic(text):
        return text
    if features.check("raqm"):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text

def _wrap_headline(text: str, max_words: int = 5) -> list:
    words = re.sub(r"\s+", " ", (text or "").strip()).split(" ")[:max_words]
    if len(words) <= 3:
        return [" ".join(words)]
    mid = (len(words) + 1) // 2
    return [" ".join(words[:mid]), " ".join(words[mid:])]

def build_fullhd_thumbnail(src_image_path, headline: str, out_jpg, size=(1280, 720), accent_rgb=(245, 180, 65)) -> Path:
    try:
        from studio_config import is_addon_enabled
        if not is_addon_enabled('fullhd_thumbnail', True):
            print('[thumb_agent] skipped by studio_config.json')
            return Path(out_jpg)
    except Exception:
        pass
    W, H = size
    im = Image.open(src_image_path)
    # 1) Never upside-down or sideways: apply EXIF orientation safely
    im = ImageOps.exif_transpose(im).convert("RGB")
    # 2) Never stretched: crisp center crop to exact Full HD aspect
    im = ImageOps.fit(im, (W, H), method=Image.Resampling.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Sharpness(im).enhance(1.18)

    # 3) Bottom dark gradient scrim for razor-sharp readability
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    grad_start = int(H * 0.42)
    for y in range(grad_start, H):
        alpha = int(215 * ((y - grad_start) / max(1, H - grad_start)) ** 1.25)
        od.line([(0, y), (W, y)], fill=(8, 10, 16, alpha))
    comp = Image.alpha_composite(im.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(comp)

    is_ar = _has_arabic(headline)
    font_size = int(H * (0.105 if len(headline) <= 28 else 0.088))
    font = _find_font(is_ar, font_size)
    lines = _wrap_headline(headline, max_words=5)

    y_cur = H - int(H * 0.10) - len(lines) * int(font_size * 1.28)
    for i, line in enumerate(lines):
        shaped = _shape_arabic(line)
        kwargs = {"direction": "rtl"} if (is_ar and features.check("raqm")) else {}
        bbox = draw.textbbox((0, 0), shaped, font=font, stroke_width=6, **kwargs)
        tw = bbox[2] - bbox[0]
        x = (W - tw) // 2
        fill = accent_rgb + (255,) if i == len(lines) - 1 else (255, 255, 255, 255)
        draw.text((x, y_cur), shaped, font=font, fill=fill, stroke_width=6, stroke_fill=(0, 0, 0, 255), **kwargs)
        y_cur += int(font_size * 1.28)

    out_p = Path(out_jpg)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    final_rgb = comp.convert("RGB")
    st = ImageStat.Stat(final_rgb)
    if sum(st.mean) / 3.0 < 12.0 or max(st.stddev) < 10.0:
        raise RuntimeError("Generated thumbnail is too dark or blank")
    final_rgb.save(out_p, format="JPEG", quality=94, optimize=True)
    print(f"[thumb_agent] OK {W}x{H} -> {out_p} ({out_p.stat().st_size//1024} KB)")
    return out_p

if __name__ == "__main__":
    tmp = Path("/tmp/thumb_test_src.png")
    Image.new("RGB", (800, 1200), (28, 42, 78)).save(tmp)
    build_fullhd_thumbnail(tmp, "Why Game AI Secretly Lies", "/tmp/thumb_test_out.jpg")
