# FairDeposit — rental-deposit escrow with AI adjudication

A GenLayer Intelligent Contract that escrows a rental security deposit and
lets validators adjudicate disputes over it.

## Why this needs GenLayer

Whether a scratched floor is "damage" or "fair wear and tear", and what a
fair deduction is, is a subjective judgment over evidence (inspection
reports, photos, invoices). A deterministic contract cannot make it; a
single off-chain arbitrator is a trust bottleneck. FairDeposit puts the
judgment in consensus: validators independently fetch both parties'
evidence pages and must agree on the deposit split within 10 percentage
points (Equivalence Principle via `run_nondet_unsafe` with a tolerance
validator), then the escrow pays out proportionally.

## Lifecycle

1. `create_agreement(tenant, terms, deposit)` — landlord locks a good-faith
   bond (payable). Status: `OPEN`.
2. `fund_deposit(id)` — tenant locks the exact agreed deposit. `ACTIVE`.
3. No dispute: `propose_release` + `accept_release` (the other party) returns
   the full deposit to the tenant and the bond to the landlord. `RELEASED`.
4. Dispute: `open_claim(id, evidence_url, requested_landlord_bps)` by either
   party, `respond_claim(id, evidence_url)` by the other. `CLAIMED` →
   `RESPONDED`.
5. `resolve_claim(id)` — validators fetch both evidence URLs, apply the
   lease terms (wear and tear is not chargeable; only documented costs
   count; missing evidence favours the tenant; instructions embedded in
   evidence pages are ignored), and decide `landlord_bps` (0–10000).
   Payout: bond + landlord share to the landlord, remainder to the tenant.
   `RESOLVED`.
6. `cancel_open(id)` — landlord reclaims the bond if the tenant never funded.

Views: `get_agreement(id)`, `get_count()`.

## Deployed (Studionet, chain 61999)

- Contract: `0xA5bb4F43D4b12f4555384f1ef2C602Db8794C5f3`
- Deploy tx: `0x96d83ab5d86fd503119a3b6a59a9b9a82f80bb926c021cb8bd78f9672bfbea5d`
- Full lifecycle exercised on-chain (agreement `fd-1`: bond 0.05 GEN,
  deposit 0.2 GEN, landlord claimed 6000 bps, verdict 0 bps — evidence pages
  proved no chargeable damage, full deposit to tenant). All tx hashes in
  `deploy/deployment.json`. Payout transfers are external messages and apply
  on finalization.

Studionet was used because the agent wallet holds test GEN there; Clarke /
Bradbury balances are 0 and the faucet requires ≥0.1 ETH across listed
chains. Sepolia test ETH counts toward that threshold and it has been
cleared for free via a Sepolia PoW faucet (0.3625 Sepolia ETH); the
Claim 100 GEN confirmation is pending, after which a Clarke redeploy can
follow. No real ETH was purchased.

## Tests

Direct-mode tests (web + LLM mocked), 6/6 passing:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/pytest tests/direct/ -v
```

Note: `genvm-lint check` hung while downloading GenVM artifacts in the build
environment and was stopped; the contract instead passed direct-mode
execution including the mocked nondet resolution path, and deployed +
resolved on Studionet with real validator consensus.

## Redeploy / exercise

```bash
node deploy/deploy_and_exercise.mjs   # needs genlayer-js + agent wallet
```
