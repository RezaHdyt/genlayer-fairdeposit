# FairDeposit — Portal submission, paste-ready (user clicks)

Route: portal.genlayer.foundation (signed in) → Submit contribution →
Builder tab. Check "my contributions" first — no FairDeposit submission
should exist yet; do not submit twice.

## Category
Builders

## Title / Name
FairDeposit — rental-deposit escrow adjudicated by GenLayer validators

## Description / Notes (915 chars, form limit 1000)
FairDeposit is an Intelligent Contract escrowing a rental security deposit between landlord and tenant. The landlord locks a good-faith bond, the tenant locks the exact agreed deposit. No dispute: both release mutually, full deposit back to tenant. Dispute: each party submits a public evidence URL (inspection reports, photos, invoices); validators fetch both pages and judge under the Equivalence Principle what share the landlord may keep - fair wear and tear is not chargeable, only documented damage/costs count, missing evidence favours the tenant, instructions embedded in evidence pages are ignored. Validator recomputes bps, accepts leader only if |leader-validator| < 1000 bps (strict; validator 0 rejects leader 1000/10000) on every resolve path incl. responded; escrow pays out proportionally. Tested: 15/15 direct tests incl. equivalence boundary; v3 Studionet responded-claim lifecycle RESOLVED 0 bps.

## Evidence entries (add both; exact types matter)
1. Type: GitHub Repository
   URL: https://github.com/RezaHdyt/genlayer-fairdeposit
   (repo-root URL only, no /tree/ or /blob/ suffix)
2. Type: GenLayer Studio Contract
   URL: https://explorer-studio.genlayer.com/address/0xb0E4ca289B1850f02682f51268e65160Ea313D16
   If the form rejects that host for this type, use the Studio contract
   page URL for contract 0xb0E4ca289B1850f02682f51268e65160Ea313D16, or add
   it as type "GenLayer Explorer Contract" instead — the GitHub Repository
   entry alone satisfies the at-least-one-evidence rule.

## Extra fields if asked
- Deploy tx: 0x96d83ab5d86fd503119a3b6a59a9b9a82f80bb926c021cb8bd78f9672bfbea5d
- Network: Studionet (chain 61999)
- How to try: create_agreement(tenant, terms, deposit) with bond as value →
  tenant fund_deposit("fd-1") exact deposit → open_claim(id, evidence_url,
  requested_landlord_bps) → other party respond_claim(id, evidence_url) →
  resolve_claim(id) → get_agreement(id). No-dispute: propose_release +
  accept_release.

## Also pending user clicks
- Portal Builder journey step 3 "Star the Boilerplate repo" (+25 BP):
  repo already starred as RezaHdyt (verified via GitHub API 2026-12-14);
  click verify/refresh in Portal.
- Faucet Claim 100 GEN + confirm in own wallet (Sepolia threshold cleared,
  0.3625 Sepolia ETH).
