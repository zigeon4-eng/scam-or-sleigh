# Scam-or-Sleigh 🎁

A personal agent that lives on a Fly.io Sprite and unwraps offers —
hackathons, giveaways, "free money" posts — checking what is actually
inside the box against **its owner's own rules**.

Built during Fly.io Hack-mas (26 Dec 2026 – 1 Jan 2027).

## Why

Phone-only people get flooded with too-good offers. The fine print is
where the money goes: entry fees, cards up front, identity checks that
gate access, "up to" prize pools, wallet-connect traps. Scam-or-Sleigh
remembers your rules (free only, no access KYC, no NFT mints, phone
only…) and vets every offer against them in seconds, with a ledger of
everything it has judged.

## How it works

- **Deterministic gate engine** (`gates.py`) decides: fee / card /
  deposit / access-KYC / wallet-risk / guarantee-language signals,
  negation-aware ("no credit card needed" is good news), prize and
  deadline extraction, owner rules promoting gates to blockers.
- **Model explains** (`connector.py`): reasoning is called through a
  **Sprites connector** (managed OpenRouter). The gateway identifies
  the calling Sprite and attaches the credential — **no API key ever
  enters the Sprite**. If no connector is connected, the agent falls
  back to local explanations; the verdict never depends on the model.
- **Memory on the Sprite disk** (`store.py`): owner profile + vetted
  ledger persist across sleep/wake.
- **Ugly Sweater mode**: one tap turns the UI gloriously tacky.

Stdlib-only Python 3.10+. No dependencies to install on the Sprite.

## Run locally

```bash
python3 app.py            # http://localhost:8080
python3 -m unittest discover -s tests
```

## Run on a Sprite

```bash
# from your machine, with flyctl logged in:
fly sprites create -o <org> scam-or-sleigh --skip-console
# copy this folder in, then inside the Sprite:
sprite-env services create http --cmd python3 --args app.py --http-port 8080
```

Then enable the managed OpenRouter connector for the organization and
grant this Sprite access (dashboard → Connectors), and make the
service URL public when you are ready to share the demo.

## Layout

- `app.py` — HTTP server + API (`/api/vet`, `/api/state`, `/api/profile`, `/api/health`)
- `gates.py` — verdict engine
- `connector.py` — Sprites connector discovery + model explanation
- `store.py` — persistent profile/ledger
- `static/` — mobile-first UI
- `tests/` — gate engine tests
