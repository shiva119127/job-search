"""Local configuration and state persistence for Job Hustle."""
import json
import os
import time

DATA_DIR = os.environ.get("JOB_ALERT_HOME") or os.path.join(os.path.expanduser("~"), ".job-alert")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
STATE_PATH = os.path.join(DATA_DIR, "state.json")
RESULTS_HTML = os.path.join(DATA_DIR, "results.html")
ALERTS_HTML = os.path.join(DATA_DIR, "alerts.html")
LOG_PATH = os.path.join(DATA_DIR, "log.txt")
REMOTE_DIRECTORY = os.path.join(DATA_DIR, "companies.remote.json")

DEFAULT_CONFIG = {
    "profile": {},
    "companies": [],
    "check_every_minutes": 30,
    "notify": {"desktop": True, "ntfy_topic": "", "telegram_bot_token": "", "telegram_chat_id": ""},
}


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def load_config():
    cfg = load_json(CONFIG_PATH, None) or json.loads(json.dumps(DEFAULT_CONFIG))
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, json.loads(json.dumps(v)))
    return cfg


def load_state():
    st = load_json(STATE_PATH, {})
    st.setdefault("seen", {})
    st.setdefault("details", {})
    st.setdefault("alerts", [])
    return st


def mark_seen(state, key, jobs):
    now = int(time.time())
    seen = state["seen"].setdefault(key, {})
    for j in jobs:
        seen.setdefault(j["id"], now)


def save_state(state):
    cutoff = time.time() - 120 * 86400
    for key, ids in state["seen"].items():
        if len(ids) > 6000 or any(t < cutoff for t in ids.values()):
            keep = sorted(((t, i) for i, t in ids.items() if t >= cutoff), reverse=True)[:6000]
            state["seen"][key] = {i: t for i, t in keep}
    det_cut = time.time() - 60 * 86400
    state["details"] = {k: v for k, v in state["details"].items() if v.get("t", 0) >= det_cut}
    state["alerts"] = state["alerts"][-300:]
    save_json(STATE_PATH, state)
