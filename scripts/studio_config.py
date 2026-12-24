#!/usr/bin/env python3
"""Runtime reader for data/studio_config.json (controlled via barmx.pages.dev/youtube-studio.html)."""
import json
from pathlib import Path

CFG_PATH = Path("data/studio_config.json")

def load_studio_config() -> dict:
    try:
        if CFG_PATH.exists():
            return json.loads(CFG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def is_addon_enabled(name: str, default: bool = True) -> bool:
    return bool(load_studio_config().get("global_addons", {}).get(name, default))

def get_channel_cfg(channel: str) -> dict:
    return dict(load_studio_config().get("channels", {}).get(channel, {}))

def is_channel_enabled(channel: str, default: bool = True) -> bool:
    return bool(get_channel_cfg(channel).get("enabled", default))

def get_hashtags(channel: str) -> list:
    tags = get_channel_cfg(channel).get("hashtags")
    return [str(t) for t in tags if str(t).strip()] if isinstance(tags, list) else []

def get_ambient_gain(channel: str, default: float = 0.20) -> float:
    try:
        return max(0.0, min(0.5, float(get_channel_cfg(channel).get("ambient_gain", default))))
    except Exception:
        return default

if __name__ == "__main__":
    print("[studio_config] addons:", load_studio_config().get("global_addons", {}))
    for ch in ("athar", "barmx", "gaming"):
        print(f"  {ch}: enabled={is_channel_enabled(ch)} gain={get_ambient_gain(ch)} tags={len(get_hashtags(ch))}")
