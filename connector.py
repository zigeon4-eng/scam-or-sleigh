"""Sprites connector client.

Inside a Sprite, connectors are discovered through the gateway and
called without any credential in this process: the gateway identifies
the calling Sprite and attaches the stored key. Outside a Sprite
(local dev, tests) discovery simply finds nothing and the agent falls
back to its deterministic engine.
"""
import json
import os
import urllib.request
import urllib.error

GATEWAYS = [
    os.environ.get("SPRITES_GATEWAY", ""),
    "http://sprite.internal/v1/gateway",        # Sprites 2
    "https://api.sprites.dev/v1/gateway",       # Sprites 1
]
# Cheap, capable default; overridable per deployment.
MODEL = os.environ.get("SLEIGH_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free")


_cache = {}


def _get_json(url, timeout=1.5):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover(provider="openrouter"):
    """Return the connector dict for provider, or None."""
    if provider in _cache:
        return _cache[provider]
    found = _discover(provider)
    if found:
        _cache[provider] = found
    return found


def _discover(provider):
    for base in GATEWAYS:
        if not base:
            continue
        for suffix in ("/list?provider=" + provider, "/list", "/"):
            try:
                data = _get_json(base.rstrip("/") + suffix)
            except Exception:
                continue
            conns = data.get("connections") or data.get("connectors") or []
            if isinstance(data.get("connector"), dict):
                conns = [data["connector"]] + list(conns)
            for conn in conns:
                if not isinstance(conn, dict):
                    continue
                name = str(conn.get("provider") or conn.get("name") or "").lower()
                if provider in name and conn.get("gateway_base_url"):
                    return conn
    return None


def explain(offer_text, verdict, profile):
    """Ask the model (via connector) for a plain-language explanation.

    Returns (text, via) where via is 'connector' or 'local'.
    Never raises: the deterministic verdict is the product, the model
    is the narrator.
    """
    conn = discover("openrouter")
    if not conn:
        return _local_explanation(verdict), "local"
    prompt = (
        "You are Scam-or-Sleigh, a personal agent that vets offers for its owner. "
        f"Owner rules: {json.dumps(profile.get('rules', {}))}. "
        f"Deterministic verdict: {json.dumps(verdict)}. "
        "In at most 90 words, explain the verdict in plain language, name the "
        "single biggest risk or opportunity, and give one concrete next step. "
        "Never promise winnings.\n\nOffer:\n" + offer_text[:4000]
    )
    base = conn["gateway_base_url"].rstrip("/")
    url = base + ("/chat/completions" if base.endswith("/v1")
                  else "/v1/chat/completions")
    # Free managed models first: the provisioned key starts with no
    # prepaid credit, and :free models still answer at cost 0.
    models = [MODEL,
              "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
              "recursive/flint-v1.1:free",
              "liquid/lfm-3-1.7b:free",
              "nvidia/nemotron-3.5-lightning:free"]
    for model in dict.fromkeys(models):
        body = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 1200,
            "reasoning": {"exclude": True},
            "temperature": 0.3,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = (data["choices"][0]["message"].get("content")
                    or "").strip()
            if text:
                return text, "connector"
        except Exception:
            continue
    return _local_explanation(verdict), "local"


def _local_explanation(verdict):
    blocks = [f["why"] for f in verdict["findings"] if f["severity"] == "block"]
    warns = [f["why"] for f in verdict["findings"] if f["severity"] == "warn"]
    if verdict["verdict"] == "SKIP" and blocks:
        return "This one stays wrapped. " + " ".join(blocks) + " " + verdict["next_step"]
    if verdict["verdict"] == "GO":
        return ("This looks like a real present: it passes your gates. "
                + verdict["next_step"])
    return ("Mixed wrapping. " + (" ".join(warns) if warns else "Few hard facts found.")
            + " " + verdict["next_step"])
