import json
import os

DEFAULT_CONFIG = {
    "repos": [],
    "thresholds": {
        "daily": 50,
        "weekly": 200,
        "monthly": 500
    },
    "poll_interval_minutes": 60,
    "github_token": ""
}

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config(path: str = CONFIG_PATH) -> dict:
    if not os.path.exists(path):
        save_config(DEFAULT_CONFIG, path)
        return DEFAULT_CONFIG.copy()
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    for k, v in DEFAULT_CONFIG.items():
        if k not in cfg:
            cfg[k] = v
    if "thresholds" not in cfg:
        cfg["thresholds"] = DEFAULT_CONFIG["thresholds"].copy()
    for k, v in DEFAULT_CONFIG["thresholds"].items():
        if k not in cfg["thresholds"]:
            cfg["thresholds"][k] = v
    return cfg


def save_config(cfg: dict, path: str = CONFIG_PATH):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
