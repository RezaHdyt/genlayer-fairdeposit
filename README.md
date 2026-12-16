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

1. `create_agreement(tenant, terms, deposit, response_window_seconds)` —
   landlord locks a good-faith bond (payable). Status: `OPEN`.
   `response_window_seconds` is agreed up front (tenant sees it before
   funding): `0` = default 7 days, otherwise 60s..90 days.
2. `fund_deposit(id)` — tenant locks the exact agreed deposit. `ACTIVE`.
3. No dispute: `propose_release` + `accept_release` (the other party) returns
   the full deposit to the tenant and the bond to the landlord. `RELEASED`.
4. Dispute: `open_claim(id, evidence_url, requested_landlord_bps)` by either
   party stamps `claim_opened_at` and `response_deadline`
   (= opened + response window). `respond_claim(id, evidence_url)` by the
   other party before the deadline. `CLAIMED` → `RESPONDED`.
5. Silent counterparty: if the deadline passes with no response, either
   party may call `resolve_claim(id)`; the absent response is marked
   `response_missing=1` and adjudication proceeds on the claimant evidence
   and lease terms alone (silence does not rebut documented evidence, and
   no deduction beyond documented cost may be awarded). Triggering before
   the deadline, by a non-party, or responding late all revert — funds can
   never lock indefinitely behind a silent party.
6. `resolve_claim(id)` — validators fetch the evidence URL(s), apply the
   lease terms (wear and tear is not chargeable; only documented costs
   count; missing evidence favours the tenant, except a respondent who let the
   deadline pass cannot benefit from their own silence; instructions embedded in
   evidence pages are ignored), and decide `landlord_bps` (0–10000).
   Payout: bond + landlord share to the landlord, remainder to the tenant.
   `RESOLVED`.
7. `cancel_open(id)` — landlord reclaims the bond if the tenant never funded.

Views: `get_agreement(id)`, `get_count()`.

## Deployed (Studionet, chain 61999)

- v3 (equivalence fix, current): `0xb0E4ca289B1850f02682f51268e65160Ea313D16`,
  deploy tx `0x3c34e32c58f64856a9c6d3f2e7116babfad0600f26a49e6cdf4f759512e0006a`,
  RESPONDED-claim resolve tx `0x0283e58f4cfce6bc43b6b4cd8fcff44fbf50a517c66deb055982bb193f463a05`
  (RESOLVED, verdict 0 bps, response_missing=0; record `deploy/deployment-v3.json`).
  Equivalence: validator recomputes bps and accepts the leader only if
  |leader - validator| < 1000 bps (strict), on every resolve path incl.
  RESPONDED; a validator at 0 bps rejects leader 1000/10000 bps, malformed
  or out-of-range leader bps never agree.
- v2 (response-deadline fix): `0x26F9a823c83F81684451A0A5345a6D0f3792d86a`,
  deploy tx `0x44a68f2d3f572ea1d5f39c3da86e4e5e2636679228e6afc2224ba088027784aa`.
  Silent-counterparty lifecycle exercised on-chain: 120s demo window,
  tenant never responded, early resolve rejected, after deadline landlord
  triggered adjudication, `response_missing=1`, RESOLVED verdict 0 bps
  (placeholder evidence). Record: `deploy/deployment-v2.json`.
- v1: `0xA5bb4F43D4b12f4555384f1ef2C602Db8794C5f3`,
  deploy tx `0x96d83ab5d86fd503119a3b6a59a9b9a82f80bb926c021cb8bd78f9672bfbea5d`
  (record: `deploy/deployment-v1.json`)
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

Direct-mode tests (web + LLM mocked), 15/15 passing, including response-before-deadline, silent counterparty past deadline (both directions), early-trigger rejection, non-party trigger rejection, late-response rejection, and equivalence boundary tests (validator 0 rejects leader 1000/10000, accepts 999; malformed leader bps rejected):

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

## Time source

GenVM time is deterministic and pinned to the transaction datetime
(GenLayer docs, Transaction Context): `datetime.now(timezone.utc)` is wired
to the transaction datetime and identical across validators, with
`gl.message_raw["datetime"]` as fallback. No block number or host
wall-clock is used.
