"use strict";
const $ = (id) => document.getElementById(id);
const RULE_LABELS = {
  free_only: "Free only — no fees, cards or deposits",
  no_access_kyc: "No identity check just to access",
  no_nft_mint: "No NFT mints",
  phone_only: "Phone only — no desktop required",
  no_social_grind: "No follow/repost grind",
};
const SAMPLES = [
  "$100,000 prizes EVERY MONTH. Get paid for making AI Videos. Prize pool is up to $100,000 per month for eligible Creator Partners. Apply now for free. Follow and repost to enter.",
  "Hack-mas: build a personal agent on Fly.io Sprites. Grand prize $2,500, second $1,500. Free plan, no credit card needed to start. Use any AI tools you like. Developers everywhere welcome. Submit before January 1.",
  "Guaranteed passive income! Connect your wallet and import your wallet to claim. Deposit $50 to unlock withdrawals. Double your money risk-free.",
];
let sampleIdx = 0;
let profile = null;

async function api(path, body) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error("HTTP " + res.status);
  return res.json();
}

function renderRules() {
  const box = $("rules");
  box.innerHTML = "";
  for (const [key, label] of Object.entries(RULE_LABELS)) {
    const el = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = !!profile.rules[key];
    input.dataset.rule = key;
    el.append(input, document.createTextNode(label));
    box.append(el);
  }
  $("targetUsd").value = profile.target_usd ?? "";
  $("targetDate").value = profile.target_date ?? "";
}

function renderLedger(ledger) {
  const ul = $("ledger");
  ul.innerHTML = ledger.length ? "" : "<li>Nothing vetted yet. Check your first offer.</li>";
  for (const item of ledger) {
    const li = document.createElement("li");
    const when = new Date(item.at * 1000).toLocaleString();
    li.innerHTML = "";
    const b = document.createElement("b");
    b.className = item.verdict;
    b.textContent = item.verdict;
    li.append(b, document.createTextNode(
      ` · ${item.score}/100 · ${item.title || "offer"} · ${when}`));
    ul.append(li);
  }
}

async function loadState() {
  const state = await api("/api/state");
  profile = state.profile;
  renderRules();
  renderLedger(state.ledger);
}

async function vet() {
  const text = $("offer").value.trim();
  if (!text) { $("status").textContent = "Paste an offer first."; return; }
  $("status").textContent = "Checking…";
  try {
    const out = await api("/api/vet", { text });
    const v = out.verdict;
    $("result").classList.remove("hidden");
    const badge = $("verdict");
    badge.textContent = v.verdict;
    badge.className = "verdict " + v.verdict;
    $("scoreLine").textContent = `Score ${v.score}/100`;
    $("metaLine").textContent =
      (v.prize_usd ? `Headline prize $${v.prize_usd.toLocaleString()}` : "No prize amount found") +
      (v.deadline ? ` · deadline ${v.deadline}` : "");
    $("explanation").textContent = out.explanation;
    const ul = $("findings");
    ul.innerHTML = "";
    for (const f of v.findings) {
      const li = document.createElement("li");
      li.className = f.severity;
      li.textContent = f.why;
      ul.append(li);
    }
    if (!v.findings.length) ul.innerHTML = "<li>No hard signals found — read the official rules.</li>";
    $("nextStep").textContent = "Next: " + v.next_step;
    $("viaLine").textContent = out.via === "connector"
      ? "Reasoning via Sprites connector — no API key on this machine."
      : "Reasoning locally (connector not connected yet).";
    $("status").textContent = "";
    await loadState();
  } catch (err) {
    $("status").textContent = "Something broke: " + err.message;
  }
}

$("vetBtn").addEventListener("click", vet);
$("sampleBtn").addEventListener("click", () => {
  $("offer").value = SAMPLES[sampleIdx++ % SAMPLES.length];
});
$("sweaterBtn").addEventListener("click", () => document.body.classList.toggle("sweater"));
$("saveRules").addEventListener("click", async () => {
  document.querySelectorAll("[data-rule]").forEach((input) => {
    profile.rules[input.dataset.rule] = input.checked;
  });
  profile.target_usd = Number($("targetUsd").value || 0);
  profile.target_date = $("targetDate").value;
  await api("/api/profile", { profile });
  $("status").textContent = "Rules saved on the Sprite.";
});
loadState().catch((err) => { $("status").textContent = err.message; });
