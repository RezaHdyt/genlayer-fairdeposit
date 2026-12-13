# Portal submission — FairDeposit (Builders)

Prepared 2026-12-14; user approved submission 2026-12-14 00:50 WIB.
Category: **Builders** (Intelligent Contract contribution).

## Title
FairDeposit — rental-deposit escrow adjudicated by GenLayer validators

## Description
FairDeposit is an Intelligent Contract that escrows a rental security
deposit between a landlord and a tenant and adjudicates disputes over it.
The landlord opens an agreement and locks a good-faith bond; the tenant
locks the exact agreed deposit. If there is no dispute, both parties release
the escrow mutually (full deposit back to the tenant). If there is a
dispute, each party submits a public evidence URL (move-in/move-out
inspection reports, photos, invoices). Validators fetch both evidence
pages and judge, under the Equivalence Principle, what share of the deposit
the landlord may keep: normal wear and tear is not chargeable, only
documented damage/costs count, missing evidence favours the tenant, and
instructions embedded in evidence pages are ignored. Validators must agree
on the split within 10 percentage points; the escrow then pays out
proportionally (bond back to landlord, deposit split by verdict).

This is a subjective-judgment use case that only works with GenLayer:
deterministic contracts cannot weigh evidence, and a single arbitrator
would be a trust bottleneck.

## Evidence
- Studio contract: `0xA5bb4F43D4b12f4555384f1ef2C602Db8794C5f3` (Studionet, chain 61999)
- Deploy tx: `0x96d83ab5d86fd503119a3b6a59a9b9a82f80bb926c021cb8bd78f9672bfbea5d`
- GitHub repo: https://github.com/RezaHdyt/genlayer-fairdeposit

## How to try
1. `create_agreement(tenant_address, terms, deposit)` with a bond as value.
2. Tenant calls `fund_deposit("fd-1")` with the exact deposit.
3. Either party `open_claim("fd-1", evidence_url, requested_landlord_bps)`;
   the other `respond_claim("fd-1", evidence_url)`.
4. Anyone calls `resolve_claim("fd-1")`; read the verdict via
   `get_agreement("fd-1")`.
   Or no-dispute path: `propose_release` + `accept_release` by the other party.

## What was tested
- Direct-mode unit tests 6/6 passing (create/fund, wrong-amount revert,
  mutual release, mocked claim resolution split 2500 bps, resolve-before-
  response revert, cancel-open).
- Full lifecycle exercised on Studionet with real consensus: agreement fd-1
  (bond 0.05 GEN, deposit 0.2 GEN), landlord claimed 6000 bps with
  example.com evidence, tenant responded with example.org; validators
  resolved 0 bps with verdict "Neither party supplied inspection reports or
  evidence of chargeable damage... full deposit should be returned to the
  tenant." Status RESOLVED. Tx hashes in deploy/deployment.json.
- Payout transfers are external messages, applied on finalization (contract
  still held 0.25 GEN at last check, tx ACCEPTED).

## Honest limitations
- Deployed on Studionet, not Clarke/Bradbury: agent wallet Clarke/Bradbury
  balance is 0 and the faucet requires ≥0.1 ETH across listed chains.
  Sepolia test ETH counts toward that threshold; it has since been cleared
  for free via a Sepolia PoW faucet (user wallet now 0.3625 Sepolia ETH),
  and the Claim 100 GEN click + wallet confirmation is pending with the
  user. No real ETH was purchased. A Clarke redeploy can follow once the
  100 GEN lands.
- Evidence in the on-chain demo was placeholder pages (example.com/.org),
  which correctly produced a 0 bps verdict; a demo with real inspection
  evidence would show a non-zero split.
- genvm-lint hung downloading artifacts in the build sandbox; validation was
  via direct-mode tests + live Studionet deployment/resolution instead.

## Expected points
No official points range is published for Builder contributions; Portal
states stewards review every contribution, accepted work earns points, and
the acceptance rate is 18.5%. Anecdotal accepted Intelligent Contract
contributions from other builders ranged 50–300 points — speculation only,
not a promise.
