"""Direct-mode tests for FairDeposit (web + LLM mocked)."""

import json

GEN = 10**18


def _hex(addr):
    if hasattr(addr, "as_hex"):
        return addr.as_hex
    from genlayer.py.types import Address

    return Address(addr).as_hex


def _active(vm, contract, landlord, tenant):
    vm.sender = landlord
    vm.value = GEN // 10  # 0.1 GEN bond
    agreement_id = contract.create_agreement(
        _hex(tenant), "Deposit covers documented damage beyond fair wear.", GEN
    )
    vm.sender = tenant
    vm.value = GEN  # exact 1 GEN deposit
    contract.fund_deposit(agreement_id)
    vm.value = 0
    return agreement_id


def test_create_and_fund(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _active(direct_vm, contract, direct_alice, direct_bob)
    a = contract.get_agreement(agreement_id)
    assert a["status"] == "ACTIVE"
    assert a["deposit"] == GEN
    assert a["bond"] == GEN // 10
    assert contract.get_count() == 1


def test_fund_wrong_amount_reverts(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    direct_vm.sender = direct_alice
    direct_vm.value = GEN // 10
    agreement_id = contract.create_agreement(_hex(direct_bob), "Terms.", GEN)
    direct_vm.sender = direct_bob
    direct_vm.value = GEN // 2
    with direct_vm.expect_revert("Value must equal the agreed deposit exactly"):
        contract.fund_deposit(agreement_id)


def test_mutual_release(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _active(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.sender = direct_alice
    contract.propose_release(agreement_id)
    with direct_vm.expect_revert("The proposer cannot accept their own proposal"):
        contract.accept_release(agreement_id)
    direct_vm.sender = direct_bob
    contract.accept_release(agreement_id)
    assert contract.get_agreement(agreement_id)["status"] == "RELEASED"


def test_claim_resolution_split(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _active(direct_vm, contract, direct_alice, direct_bob)

    direct_vm.sender = direct_alice  # landlord claims 60%
    contract.open_claim(agreement_id, "https://example.com/landlord-evidence", 6000)
    direct_vm.sender = direct_bob  # tenant responds
    contract.respond_claim(agreement_id, "https://example.com/tenant-evidence")

    direct_vm.mock_web(
        r".*example\.com/.*",
        {"status": 200, "body": "Move-out report: scratched floor, repair invoice attached."},
    )
    direct_vm.mock_llm(
        r".*adjudicating a rental security-deposit dispute.*",
        json.dumps({"landlord_bps": 2500, "verdict": "Only floor repair documented."}),
    )
    contract.resolve_claim(agreement_id)

    a = contract.get_agreement(agreement_id)
    assert a["status"] == "RESOLVED"
    assert a["landlord_bps"] == 2500
    assert "floor" in a["verdict"]


def test_resolve_before_response_reverts(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _active(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.sender = direct_alice
    contract.open_claim(agreement_id, "https://example.com/evidence", 5000)
    with direct_vm.expect_revert("Claim needs both sides"):
        contract.resolve_claim(agreement_id)


def test_cancel_open(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    direct_vm.sender = direct_alice
    direct_vm.value = GEN // 10
    agreement_id = contract.create_agreement(_hex(direct_bob), "Terms.", GEN)
    direct_vm.value = 0
    contract.cancel_open(agreement_id)
    assert contract.get_agreement(agreement_id)["status"] == "CANCELLED"
