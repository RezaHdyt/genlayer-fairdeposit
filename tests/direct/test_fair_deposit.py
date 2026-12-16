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
        _hex(tenant), "Deposit covers documented damage beyond fair wear.", GEN, 7 * 86400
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
    agreement_id = contract.create_agreement(_hex(direct_bob), "Terms.", GEN, 0)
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
    with direct_vm.expect_revert("Response deadline has not passed"):
        contract.resolve_claim(agreement_id)


def test_cancel_open(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    direct_vm.sender = direct_alice
    direct_vm.value = GEN // 10
    agreement_id = contract.create_agreement(_hex(direct_bob), "Terms.", GEN, 0)
    direct_vm.value = 0
    contract.cancel_open(agreement_id)
    assert contract.get_agreement(agreement_id)["status"] == "CANCELLED"


def _claimed(vm, contract, landlord, tenant, window=3600):
    vm.warp("2026-12-15T12:00:00Z")
    vm.sender = landlord
    vm.value = GEN // 10
    agreement_id = contract.create_agreement(
        _hex(tenant), "Deposit covers documented damage beyond fair wear.", GEN, window
    )
    vm.sender = tenant
    vm.value = GEN
    contract.fund_deposit(agreement_id)
    vm.value = 0
    vm.sender = landlord
    contract.open_claim(agreement_id, "https://example.com/landlord-evidence", 6000)
    return agreement_id


def _mock_adjudication(vm, bps=2500):
    vm.mock_web(
        r".*example\.com/.*",
        {"status": 200, "body": "Move-out report: scratched floor, repair invoice."},
    )
    vm.mock_llm(
        r".*adjudicating a rental security-deposit dispute.*",
        json.dumps({"landlord_bps": bps, "verdict": "Only floor repair documented."}),
    )


def test_response_before_deadline_normal_path(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _claimed(direct_vm, contract, direct_alice, direct_bob)
    a = contract.get_agreement(agreement_id)
    assert a["response_deadline"] - a["claim_opened_at"] == 3600
    direct_vm.warp("2026-12-15T12:30:00Z")  # within window
    direct_vm.sender = direct_bob
    contract.respond_claim(agreement_id, "https://example.com/tenant-evidence")
    _mock_adjudication(direct_vm)
    contract.resolve_claim(agreement_id)
    a = contract.get_agreement(agreement_id)
    assert a["status"] == "RESOLVED"
    assert a["response_missing"] == 0


def test_silent_counterparty_deadline_adjudication(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _claimed(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.warp("2026-12-15T13:00:01Z")  # past deadline, tenant silent
    _mock_adjudication(direct_vm)
    direct_vm.sender = direct_alice  # claimant triggers
    contract.resolve_claim(agreement_id)
    a = contract.get_agreement(agreement_id)
    assert a["status"] == "RESOLVED"
    assert a["response_missing"] == 1
    assert a["landlord_bps"] == 2500


def test_silent_claimant_counterparty_can_trigger(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    # Tenant claims, landlord silent: tenant (claimant) or landlord may trigger.
    contract = direct_deploy("contracts/fair_deposit.py")
    direct_vm.warp("2026-12-15T12:00:00Z")
    agreement_id = _active(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.sender = direct_bob
    contract.open_claim(agreement_id, "https://example.com/tenant-evidence", 0)
    direct_vm.warp("2026-12-23T12:00:01Z")  # past default 7d window
    _mock_adjudication(direct_vm, bps=0)
    direct_vm.sender = direct_alice  # silent respondent triggers
    contract.resolve_claim(agreement_id)
    a = contract.get_agreement(agreement_id)
    assert a["status"] == "RESOLVED"
    assert a["response_missing"] == 1


def test_trigger_before_deadline_rejected(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _claimed(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.warp("2026-12-15T12:59:59Z")
    direct_vm.sender = direct_alice
    with direct_vm.expect_revert("Response deadline has not passed"):
        contract.resolve_claim(agreement_id)
    assert contract.get_agreement(agreement_id)["status"] == "CLAIMED"


def test_non_party_trigger_rejected(
    direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie
):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _claimed(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.warp("2026-12-15T14:00:00Z")  # past deadline
    direct_vm.sender = direct_charlie
    with direct_vm.expect_revert("Only a party can trigger adjudication"):
        contract.resolve_claim(agreement_id)


def test_late_response_rejected(direct_vm, direct_deploy, direct_alice, direct_bob):
    contract = direct_deploy("contracts/fair_deposit.py")
    agreement_id = _claimed(direct_vm, contract, direct_alice, direct_bob)
    direct_vm.warp("2026-12-15T13:00:01Z")
    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("Response deadline has passed"):
        contract.respond_claim(agreement_id, "https://example.com/late")


def _equivalence_helper():
    """Load _bps_equivalent from contract source without importing genlayer."""
    import ast
    import pathlib

    src = pathlib.Path("contracts/fair_deposit.py").read_text()
    tree = ast.parse(src)
    nodes = [
        n
        for n in tree.body
        if (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "BPS_TOLERANCE")
        or (isinstance(n, ast.FunctionDef) and n.name == "_bps_equivalent")
    ]
    ns = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "fair_deposit.py", "exec"), ns)
    return ns["_bps_equivalent"]


def test_validator_zero_rejects_leader_1000_and_above():
    eq = _equivalence_helper()
    # Steward case: validator computes 0 bps on a RESPONDED claim.
    assert eq(1000, 0) is False
    assert eq(10000, 0) is False
    assert eq(5000, 0) is False


def test_validator_accepts_within_tolerance():
    eq = _equivalence_helper()
    assert eq(0, 0) is True
    assert eq(999, 0) is True
    assert eq(2500, 2600) is True
    assert eq(2600, 2500) is True
    assert eq(9001, 10000) is True
    assert eq(9000, 10000) is False


def test_validator_rejects_malformed_leader_bps():
    eq = _equivalence_helper()
    assert eq(-1, 0) is False
    assert eq(10001, 10000) is False
    assert eq("0", 0) is False
    assert eq(True, 0) is False
    assert eq(None, 0) is False
