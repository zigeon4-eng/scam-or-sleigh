"""Deterministic gate engine: unwraps an offer and checks what is inside.

The model (via the Sprites connector) explains; this engine decides.
Rules come from the owner's profile, so the same offer can be a GO for
one person and a SKIP for another.
"""
import re
from datetime import datetime, timezone

# (pattern, gate, severity, explanation) severity: block | warn | good
SIGNALS = [
    (r"\b(entry fee|registration fee|participation fee|fee of \$|pay \$?\d+ to (enter|join|participate))",
     "fee", "block", "Charges money to enter."),
    (r"\b(credit card|card required|add a card|payment method required|billing details)",
     "card", "block", "Asks for a card up front."),
    (r"\b(deposit|top ?up|stake \$|buy (credits|tokens|coins) to|purchase required)",
     "deposit", "block", "Needs a deposit or purchase first."),
    (r"\b(kyc|identity verification|verify your identity|passport|government id|id verification) (required|before|to (join|enter|participate|access))",
     "access_kyc", "block", "Identity check gates access, not just payout."),
    (r"\b(kyc|identity verification).{0,40}\b(payout|withdraw|payment|prize)",
     "payout_kyc", "warn", "Identity check only at payout - acceptable for most."),
    (r"\b(mint (an? )?nft|nft mint|minting required)",
     "nft_mint", "warn", "Requires an NFT mint."),
    (r"\b(follow|retweet|repost|quote tweet|like and comment|tag \d+ friends)",
     "social_grind", "warn", "Social-media grind required."),
    (r"\b(daily (check-?in|tasks|grind)|complete daily|streak)",
     "daily_grind", "warn", "Daily grind required."),
    (r"\b(up to \$|up to €|prize pool of up to|win up to)",
     "up_to", "warn", "'Up to' prize - the headline is a ceiling, not a promise."),
    (r"\b(guaranteed|risk[- ]free|100% (profit|return)|double your money|passive income)",
     "guarantee_claim", "block", "Guaranteed-return language is a classic scam marker."),
    (r"\b(connect (your )?wallet|import (your )?wallet|seed phrase|private key|recovery phrase)",
     "wallet_risk", "block", "Asks to connect/import a wallet or share secrets. Never share a seed phrase."),
    (r"\b(free to enter|no entry fee|no purchase necessary|free plan|no credit card)",
     "free_entry", "good", "States free entry / no card."),
    (r"\b(open worldwide|global|all countries|developers everywhere)",
     "global", "good", "Open globally."),
    (r"\b(winners? (announced|will be announced)|past winners|previous winners)",
     "winner_proof", "good", "Mentions announced winners."),
    (r"\b(ai (tools )?(allowed|welcome)|use any ai|ai-assisted)",
     "ai_allowed", "good", "AI assistance explicitly allowed."),
    (r"\b(not open to|ineligible|excluded|residents of .{0,30}only|us residents only|eu only)",
     "eligibility", "warn", "Eligibility restrictions mentioned - check your country."),
    (r"\b(windows|macos|desktop app|download (the|our) (app|software|studio))",
     "desktop_only", "warn", "May need a desktop computer."),
]

MONEY = re.compile(r"[$€£]\s?([\d,]+(?:\.\d+)?)\s*(k|m|million|thousand)?", re.I)
DEADLINE = re.compile(
    r"(?:deadline|closes?|ends?|submit by|before)\D{0,30}?"
    r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
    r"(?:,?\s*(20\d{2}))?",
    re.I,
)
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def extract_prize(text):
    best = 0
    for amount, suffix in MONEY.findall(text):
        try:
            value = float(amount.replace(",", ""))
        except ValueError:
            continue
        mult = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000}
        value *= mult.get((suffix or "").lower(), 1)
        best = max(best, value)
    return best


def extract_deadline(text, now=None):
    now = now or datetime.now(timezone.utc)
    match = DEADLINE.search(text)
    if not match:
        return None
    month = MONTHS[match.group(1).lower()[:3]]
    day = int(match.group(2))
    year = int(match.group(3)) if match.group(3) else now.year
    try:
        when = datetime(year, month, day, 23, 59, tzinfo=timezone.utc)
    except ValueError:
        return None
    if when < now and not match.group(3):
        when = when.replace(year=year + 1)
    return when


def analyze(text, profile):
    """Return a verdict dict. profile keys toggle which gates block."""
    low = " " + text.lower() + " "
    findings = []
    seen = set()
    for pattern, gate, severity, why in SIGNALS:
        if gate in seen:
            continue
        match = re.search(pattern, low)
        if match:
            # Negated mentions ("no credit card needed") are good news.
            before = low[max(0, match.start() - 24):match.start()]
            if severity != "good" and re.search(r"\b(no|not|without|never|free of)\b[^.]*$", before):
                continue
            seen.add(gate)
            findings.append({"gate": gate, "severity": severity, "why": why})

    # Owner rules promote/demote gates.
    rules = profile.get("rules", {})
    for finding in findings:
        gate = finding["gate"]
        if gate == "access_kyc" and not rules.get("no_access_kyc", True):
            finding["severity"] = "warn"
        if gate in ("fee", "card", "deposit") and not rules.get("free_only", True):
            finding["severity"] = "warn"
        if gate == "nft_mint" and rules.get("no_nft_mint"):
            finding["severity"] = "block"
        if gate == "desktop_only" and rules.get("phone_only"):
            finding["severity"] = "block"
        if gate == "social_grind" and rules.get("no_social_grind"):
            finding["severity"] = "block"

    blocks = [f for f in findings if f["severity"] == "block"]
    warns = [f for f in findings if f["severity"] == "warn"]
    goods = [f for f in findings if f["severity"] == "good"]
    prize = extract_prize(text)
    deadline = extract_deadline(text)

    score = 50 + 9 * len(goods) - 22 * len(blocks) - 7 * len(warns)
    if prize >= 100:
        score += 8
    if deadline:
        score += 5
    score = max(0, min(100, score))

    if blocks:
        verdict = "SKIP"
    elif score >= 62:
        verdict = "GO"
    else:
        verdict = "CAUTION"

    if verdict == "SKIP":
        next_step = "Skip it. " + blocks[0]["why"] + " That breaks your rules."
    elif verdict == "GO":
        next_step = "Worth doing. Verify the official rules page, then start - do not pay anything."
    else:
        next_step = "Check the official rules for the warnings above before spending time."

    return {
        "verdict": verdict,
        "score": score,
        "prize_usd": prize,
        "deadline": deadline.date().isoformat() if deadline else None,
        "findings": findings,
        "next_step": next_step,
    }
