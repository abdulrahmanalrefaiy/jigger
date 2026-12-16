from pathlib import Path
from pro_video_kit import render_pro_short

SCENES = [
    ("أحياناً لا نتمسّكُ بالمكانِ لأنّه يُشبهنا، بل لأنّنا نخافُ الطريقَ الذي لا نعرفُ نهايتَه", "young man looking through rainy train window at sunset"),
    ("نُسمّي الخوفَ صبراً، ونُسمّي التردّدَ حكمةً، بينما العمرُ يمضي في الانتظار", "vintage wooden clock and warm tea cup on wooden desk"),
    ("لكنّ البداياتِ الجديدةَ لا تطلبُ منك أن ترى الطريقَ كاملاً، بل أن تخطوَ خطوةً واحدةً بصدق", "traveler standing at misty glowing forest path at dawn"),
    ("فالمياهُ الراكدةُ لا تصنعُ نهراً، والسفينةُ في الميناءِ آمنةٌ، لكنّها لم تُصنَع للبقاء", "wooden sailboat leaving peaceful harbor into golden sea"),
    ("ابدأ الآن، ولو بخطوةٍ صغيرة، فالأثرُ الحقيقيُّ يولدُ حين تتجرّأُ على الحركة.", "person walking toward bright golden sunrise horizon")
]

render_pro_short(
    scenes=SCENES,
    style_prompt="Makoto Shinkai and Studio Ghibli cinematic anime art, 9:16 vertical, warm golden hour lighting, 8k, no text",
    color_grade="eq=contrast=1.06:saturation=1.12:brightness=0.02,vignette=PI/4",
    voice="ar-LB-RamiNeural", rate="-6%", pitch="-4Hz", warm_f="180", warm_g="3.5",
    out_mp4=Path("athar_short_out.mp4"), work_dir=Path("/tmp/athar_cloud_work")
)
