from pathlib import Path
from pro_video_kit import render_pro_short

SCENES = [
    ("Most bars lose up to 20 percent of their profit before the bottle even hits the rail.", "sleek neon cocktail bar counter, bartender pouring craft drink, moody lighting"),
    ("Guessing pours and manual spreadsheets silently drain your margins every single shift.", "bartender stressed over messy paper inventory sheets at bar"),
    ("Track every ounce, standardize your recipes, and spot your exact Pour Cost in seconds.", "clean glowing futuristic holographic cocktail inventory dashboard in modern bar"),
    ("Try the free BarMX menu audit today at barmx dot pages dot dev.", "confident head bartender smiling behind luxury illuminated bar")
]

render_pro_short(
    scenes=SCENES,
    style_prompt="Modern sleek anime cyberpunk hospitality style, 9:16 vertical, rich amber and teal neon lighting, 8k, no text",
    color_grade="eq=contrast=1.10:saturation=1.18,vignette=PI/5",
    voice="en-US-AndrewMultilingualNeural", rate="-4%", pitch="-2Hz", warm_f="180", warm_g="3.5",
    out_mp4=Path("barmx_short_out.mp4"), work_dir=Path("/tmp/barmx_cloud_work")
)
