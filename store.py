"""Persistent memory on the Sprite's disk: owner profile + vetted ledger."""
import json
import os
import threading
import time

DATA_DIR = os.environ.get(
    "SLEIGH_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
PATH = os.path.join(DATA_DIR, "state.json")
_lock = threading.Lock()

DEFAULT_PROFILE = {
    "name": "Boss",
    "country": "Indonesia",
    "rules": {
        "free_only": True,
        "no_access_kyc": True,
        "no_nft_mint": True,
        "phone_only": True,
        "no_social_grind": False,
    },
    "target_usd": 1000,
    "target_date": "2027-01-31",
}


def _load():
    try:
        with open(PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"profile": dict(DEFAULT_PROFILE), "ledger": []}


def _save(state):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    os.replace(tmp, PATH)


def get_state():
    with _lock:
        return _load()


def save_profile(profile):
    with _lock:
        state = _load()
        state["profile"] = profile
        _save(state)
        return state


def add_ledger(entry):
    with _lock:
        state = _load()
        entry = dict(entry)
        entry["at"] = int(time.time())
        state["ledger"] = [entry] + state.get("ledger", [])
        state["ledger"] = state["ledger"][:100]
        _save(state)
        return entry
