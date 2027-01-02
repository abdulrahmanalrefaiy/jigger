import json, urllib.request, urllib.error

CHANNEL_CTAS = {
    "athar": (
        "استمع للكتب والروايات والقصص الهادئة كاملة على منصة أثر:\n"
        "https://barmx.pages.dev/athar/\n\n"
        "أي جملة أو فكرة لمستك بهذا المقطع؟ اكتبها بالتعليقات."
    ),
    "zynx": (
        "Play ZYNX Pulse & all free games right here (no download):\n"
        "https://barmx.pages.dev/games/\n"
        "Flagship game: https://barmx.pages.dev/games/zynx-pulse/\n\n"
        "Drop your high score below! Can you beat Stage 5?"
    ),
    "barmx": (
        "Try JIGGER by BarMX — AI voice inventory & pour-cost control for bars & restaurants:\n"
        "https://barmx.com\n"
        "Pricing ($29/mo | $290/yr): https://barmx.com/pricing\n"
        "Partner Program (15% recurring): https://barmx.com/partner"
    ),
}

def post_first_comment(access_token: str, video_id: str, channel: str, custom_text: str = "") -> bool:
    if not access_token or not video_id:
        return False
    text = (custom_text or CHANNEL_CTAS.get(channel, "")).strip()
    if not text:
        return False
    payload = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {"snippet": {"textOriginal": text}}
        }
    }
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"[yt_comment] OK ({channel}) video={video_id} status={r.status}")
            return True
    except urllib.error.HTTPError as e:
        print(f"[yt_comment] SKIP ({channel}) HTTP {e.code}: {e.read().decode('utf-8','ignore')[:180]}")
        return False
    except Exception as e:
        print(f"[yt_comment] SKIP ({channel}) {e}")
        return False
