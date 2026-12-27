#!/usr/bin/env python3
"""
4-Agent Storyboard & QA Pipeline for BarMX / JIGGER, Athar, and AI Gaming.
Runs safely in --dry-run mode without uploading to YouTube.
"""

import argparse
import hashlib
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path
from voice_and_visual_config import VOICE_PROFILES, build_safe_visual_prompt
from typing import Dict, Any, List

HISTORY_FILE = Path("data/topic_history.json")
OUT_DIR = Path("out_storyboards")

# Browser-like User-Agent prevents Groq Cloudflare HTTP 403 (error code 1010)
USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)

CHANNELS: Dict[str, Dict[str, str]] = {
    "athar": {
        "handle": "@abdulrahmanrefaiy",
        "channel_id": "UCvZvZ1DbkS7L9rF2RiFEc4A",
        "style": "Warm natural Levantine storytelling (Syrian-Lebanese flow, easy on the ear, never stiff Fusha), single consistent narrator, cinematic dark-amber visuals.",
        "cta": "تابع أثر لمزيد من القصص العميقة.",
    },
    "gaming": {
        "handle": "@refaiygaming2027",
        "channel_id": "",  # Verified dynamically from token before upload
        "style": "Fast-paced, vibrant neon contrast, energetic short captions, hook-driven gaming angle.",
        "cta": "Subscribe for daily AI Gaming moments.",
    },
    "jigger": {
        "handle": "@barmx-d8r",
        "channel_id": "UCnRFomCfGaUZC37W98h6ouw",
        "style": "Dark luxury bar aesthetic (obsidian + warm gold), relaxed human conversational English (never stiff or robotic), one sharp Pour Cost / waste number.",
        "cta": "Try the live demo at https://barmx.pages.dev",
    },
}


def load_history() -> List[str]:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_history(hashes: List[str]) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(hashes[-200:], indent=2), encoding="utf-8")


def topic_hash(channel: str, topic: str) -> str:
    raw = f"{channel.strip().lower()}::{topic.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def pick_groq_model(api_key: str) -> List[str]:
    preferred = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "qwen/qwen3-32b",
    ]
    try:
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": USER_AGENT},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        live = [m["id"] for m in data.get("data", []) if "whisper" not in m["id"] and "tts" not in m["id"] and "guard" not in m["id"]]
        ordered = [m for m in preferred if m in live] + [m for m in live if m not in preferred]
        if ordered:
            return ordered[:5]
    except Exception:
        pass
    return preferred


def call_groq_json(system_prompt: str, user_prompt: str, model: str = "") -> Dict[str, Any]:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set")

    candidates = [model] if model else pick_groq_model(api_key)
    last_err = None
    for m in candidates:
        payload = {
            "model": m,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            parsed["_model_used"] = m
            return parsed
        except urllib.error.HTTPError as e:
            last_err = f"{m}: HTTP {e.code}"
            if e.code in (400, 404, 429):
                continue
            raise
    raise RuntimeError(f"All Groq models failed: {last_err}")


def agent_scriptwriter(channel: str, topic: str, dry_run: bool) -> Dict[str, Any]:
    cfg = CHANNELS[channel]
    sys_prompt = (
        "You are an expert short-form video Scriptwriter Agent. "
        "Return ONLY valid JSON with keys: title, hook_0_2s, scenes "
        "(list of 4-5 objects with: narration, caption, visual_prompt, camera_motion, target_duration_sec), cta. "
        "Make captions concise (max 8 words) so they fit YouTube Shorts safe zones. "
        f"Channel style: {cfg['style']}. End CTA direction: {cfg['cta']}"
    )
    usr_prompt = f"Channel: {channel}\nTopic: {topic}"

    if dry_run and not os.environ.get("GROQ_API_KEY"):
        return {
            "title": topic,
            "hook_0_2s": f"Stop losing margin on {topic} — here is the real number.",
            "scenes": [
                {
                    "narration": f"Most bars miss how much {topic} drains every night.",
                    "caption": "Hidden pour loss adds up fast",
                    "visual_prompt": f"Moody dark luxury bar close-up, glowing amber glass, gold rim light, {channel} style",
                    "camera_motion": "slow_zoom_in",
                    "target_duration_sec": 3.5,
                },
                {
                    "narration": "A tiny 15 ml over-pour per drink hits Pour Cost % immediately.",
                    "caption": "+15 ml over-pour hurts margin",
                    "visual_prompt": "Precision jigger pouring golden liquid, dark obsidian background, crisp highlights",
                    "camera_motion": "pan_up",
                    "target_duration_sec": 4.0,
                },
                {
                    "narration": "Track every ounce in seconds and lock your target cost.",
                    "caption": "Track pours, protect every bottle",
                    "visual_prompt": "Minimalist tablet bar inventory screen glowing subtly in dark lounge",
                    "camera_motion": "slow_zoom_out",
                    "target_duration_sec": 4.0,
                },
            ],
            "cta": cfg["cta"],
            "_source": "offline_dry_run_mock",
        }
    return call_groq_json(sys_prompt, usr_prompt)


def agent_visual_director(storyboard: Dict[str, Any], channel: str) -> Dict[str, Any]:
    """Build strict Cloudflare Workers AI payloads (no width/height/num_steps)."""
    style_tag = CHANNELS[channel]["style"]
    for i, sc in enumerate(storyboard.get("scenes", []), start=1):
        prompt = build_safe_visual_prompt(f"{sc['visual_prompt'].strip()}. {style_tag}", channel)
        sc["cf_workers_ai_payload"] = {"prompt": prompt, "steps": 4}
        sc["resize_spec"] = {"target_w": 1080, "target_h": 1920, "method": "LANCZOS_FIT"}
        sc["scene_index"] = i
    return storyboard


def agent_producer_check(storyboard: Dict[str, Any], fallback_count: int = 0) -> Dict[str, Any]:
    total_sec = sum(float(s.get("target_duration_sec", 0)) for s in storyboard.get("scenes", []))
    long_captions = [
        s["scene_index"] for s in storyboard.get("scenes", [])
        if len(s.get("caption", "").split()) > 10
    ]
    return {
        "total_duration_sec": round(total_sec, 2),
        "scene_count": len(storyboard.get("scenes", [])),
        "fallback_count": fallback_count,
        "long_captions_scenes": long_captions,
        "audio_policy": "single_voice_tts_then_sync_visuals_lufs_normalized",
        "safe_zone_captions": len(long_captions) == 0,
    }


def agent_qa_reviewer(
    channel: str,
    storyboard: Dict[str, Any],
    prod_report: Dict[str, Any],
    expected_channel_id: str,
    dry_run: bool,
) -> Dict[str, Any]:
    hard_fails: List[str] = []
    if prod_report["fallback_count"] > 0:
        hard_fails.append("fallback_images_detected")
    if prod_report["scene_count"] < 3:
        hard_fails.append("too_few_scenes")
    if not (8.0 <= prod_report["total_duration_sec"] <= 58.0):
        hard_fails.append(f"duration_out_of_shorts_range:{prod_report['total_duration_sec']}s")
    if not prod_report["safe_zone_captions"]:
        hard_fails.append(f"captions_too_long:{prod_report['long_captions_scenes']}")
    if expected_channel_id and CHANNELS[channel]["channel_id"] and expected_channel_id != CHANNELS[channel]["channel_id"]:
        hard_fails.append("channel_id_mismatch_cross_post_blocked")

    # Content score
    if dry_run and not os.environ.get("GROQ_API_KEY"):
        content = {
            "hook_score": 8.5,
            "clarity_score": 8.5,
            "brand_fit_score": 9.0,
            "originality_score": 8.0,
            "notes": "Offline dry-run scoring (set GROQ_API_KEY for live LLM QA).",
        }
    else:
        qa_sys = (
            "You are a strict YouTube Shorts QA Reviewer Agent. Score this storyboard 0-10 on: "
            "hook_score, clarity_score, brand_fit_score, originality_score, and add short 'notes'. "
            "Return ONLY JSON."
        )
        content = call_groq_json(qa_sys, json.dumps(storyboard, ensure_ascii=False))

    avg_score = round(
        (
            float(content.get("hook_score", 0))
            + float(content.get("clarity_score", 0))
            + float(content.get("brand_fit_score", 0))
            + float(content.get("originality_score", 0))
        ) / 4.0,
        2,
    )

    if hard_fails:
        verdict = "HOLD"
    elif avg_score >= 8.0:
        verdict = "PASS"
    else:
        verdict = "RETRY"

    return {
        "verdict": verdict,
        "average_score": avg_score,
        "scores": content,
        "hard_fails": hard_fails,
        "channel_id_guard": CHANNELS[channel]["channel_id"] or "dynamic_token_check_required",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="4-agent YouTube Shorts storyboard + QA gate")
    parser.add_argument("--channel", required=True, choices=list(CHANNELS.keys()))
    parser.add_argument("--topic", required=True, help="Video topic")
    parser.add_argument("--expected-channel-id", default="", help="Optional upload target channel_id guard")
    parser.add_argument("--fallback-count", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true", help="Never upload; save storyboard JSON locally")
    parser.add_argument("--allow-duplicate", action="store_true")
    args = parser.parse_args()

    t_hash = topic_hash(args.channel, args.topic)
    history = load_history()
    if t_hash in history and not args.allow_duplicate:
        print(json.dumps({"verdict": "HOLD", "reason": "duplicate_topic", "topic_hash": t_hash}, ensure_ascii=False))
        return 2

    storyboard = agent_scriptwriter(args.channel, args.topic, args.dry_run)
    storyboard = agent_visual_director(storyboard, args.channel)
    prod_report = agent_producer_check(storyboard, fallback_count=args.fallback_count)
    qa = agent_qa_reviewer(args.channel, storyboard, prod_report, args.expected_channel_id, args.dry_run)

    result = {
        "channel": args.channel,
        "handle": CHANNELS[args.channel]["handle"],
        "topic": args.topic,
        "topic_hash": t_hash,
        "dry_run": args.dry_run,
        "storyboard": storyboard,
        "producer_check": prod_report,
        "qa_scorecard": qa,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{args.channel}_{t_hash}.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    if qa["verdict"] == "PASS" and not args.dry_run:
        history.append(t_hash)
        save_history(history)

    print(f"Saved: {out_path}")
    print(f"Verdict: {qa['verdict']} | Score: {qa['average_score']}/10 | Fails: {qa['hard_fails']}")
    return 0 if qa["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
