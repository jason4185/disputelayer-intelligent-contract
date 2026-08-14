import json

import pytest

from tests.conftest import address, agreement_payload, file_claim, response_payload, set_time


def create(dl, payload):
    return dl.contract.create_agreement(json.dumps(payload))


@pytest.mark.parametrize("override", [
    {"schema_version": "2.0"}, {"title": ""}, {"response_period_seconds": 0},
    {"evidence_period_seconds": 604801}, {"obligations": []},
])
def test_invalid_agreement_shapes_revert(dl, override):
    payload = agreement_payload(dl.bob)
    payload.update(override)
    with pytest.raises(Exception):
        create(dl, payload)


@pytest.mark.parametrize("mode, claimant_limit, respondent_limit", [
    ("RESPONDENT_ONLY", 0, 1), ("RESPONDENT_ONLY", 0, 3), ("BILATERAL", 1, 1),
    ("BILATERAL", 2, 3),
])
def test_evidence_policy_valid_modes_and_limits_are_accepted(dl, mode, claimant_limit, respondent_limit):
    payload = agreement_payload(dl.bob, evidence_mode=mode,
                                claimant_evidence_limit=claimant_limit,
                                respondent_evidence_limit=respondent_limit)
    agreement_id = create(dl, payload)
    record = dl.contract.get_agreement(agreement_id)
    assert record["evidence_mode"] == mode
    assert record["claimant_evidence_limit"] == claimant_limit
    assert record["respondent_evidence_limit"] == respondent_limit


@pytest.mark.parametrize("mode, claimant_limit, respondent_limit", [
    ("RESPONDENT_ONLY", 1, 1), ("RESPONDENT_ONLY", 0, 0),
    ("BILATERAL", 0, 2), ("BILATERAL", 2, 0),
    ("BILATERAL", 4, 1), ("BILATERAL", 1, 4),
    ("UNKNOWN", 1, 1),
])
def test_evidence_policy_invalid_modes_and_limits_revert(dl, mode, claimant_limit, respondent_limit):
    payload = agreement_payload(dl.bob, evidence_mode=mode,
                                claimant_evidence_limit=claimant_limit,
                                respondent_evidence_limit=respondent_limit)
    with pytest.raises(Exception):
        create(dl, payload)


def test_agreement_duplicate_keys_and_bad_counterparty_revert(dl):
    with pytest.raises(Exception):
        create(dl, '{"schema_version":"1.0","schema_version":"1.0"}')
    with pytest.raises(Exception):
        create(dl, agreement_payload(dl.alice))
    payload = agreement_payload(dl.bob)
    payload["counterparty"] = "not-an-address"
    with pytest.raises(Exception):
        create(dl, payload)


def test_obligation_shape_and_normalization_are_strict(dl):
    for key, value in (("obligated_party", "BOTH"), ("obligated_party", "PARTY_C")):
        payload = agreement_payload(dl.bob)
        payload["obligations"][0][key] = value
        with pytest.raises(Exception):
            create(dl, payload)
    payload = agreement_payload(dl.bob)
    payload["obligations"][0].pop("obligated_party")
    with pytest.raises(Exception):
        create(dl, payload)
    payload = agreement_payload(dl.bob)
    payload["obligations"][1]["obligation_id"] = " DELIVERY "
    with pytest.raises(Exception):
        create(dl, payload)


@pytest.mark.parametrize("count, valid", [(0, False), (1, True), (8, True), (9, False)])
def test_agreement_obligation_count_is_one_to_eight(dl, count, valid):
    payload = agreement_payload(dl.bob)
    payload["obligations"] = [
        {"obligation_id": "obligation" + str(index), "description": "Party B must complete item " + str(index) + ".", "obligated_party": "PARTY_B"}
        for index in range(count)
    ]
    if valid:
        agreement_id = create(dl, payload)
        assert len(dl.contract.get_agreement(agreement_id)["obligations"]) == count
    else:
        with pytest.raises(Exception):
            create(dl, payload)


def test_single_party_a_and_party_b_obligations_support_claims(dl):
    party_a_payload = agreement_payload(dl.bob)
    party_a_payload["obligations"] = [{
        "obligation_id": "delivery", "description": "Party A must deliver the item.", "obligated_party": "PARTY_A"}]
    party_a_id = create(dl, party_a_payload)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(party_a_id)
    party_a_dispute = file_claim(dl, party_a_id, claimant=dl.bob)
    assert dl.contract.get_dispute(party_a_dispute)["obligation_id"] == "delivery"

    party_b_payload = agreement_payload(dl.bob)
    party_b_payload["obligations"] = [{
        "obligation_id": "delivery", "description": "Party B must deliver the item.", "obligated_party": "PARTY_B"}]
    party_b_id = create(dl, party_b_payload)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(party_b_id)
    party_b_dispute = file_claim(dl, party_b_id)
    assert dl.contract.get_dispute(party_b_dispute)["obligation_id"] == "delivery"


def test_obligation_terms_are_bound_to_policy_digest(dl):
    first = dl.contract.get_agreement(create(dl, agreement_payload(dl.bob)))
    changed = agreement_payload(dl.bob)
    changed["obligations"][0]["description"] = "Party B must publish a different package."
    second = dl.contract.get_agreement(create(dl, changed))
    assert first["agreement_policy_digest"] != second["agreement_policy_digest"]


def test_evidence_policy_is_bound_to_policy_digest(dl):
    first = dl.contract.get_agreement(create(dl, agreement_payload(dl.bob)))
    expected = dl.module._digest("agreement-policy", {
        "party_a": first["party_a"], "party_b": first["party_b"],
        "terms": {key: first[key] for key in dl.module.AGREEMENT_KEYS}})
    assert first["agreement_policy_digest"] == expected
    for changed in (
        agreement_payload(dl.bob, claimant_evidence_limit=2),
        agreement_payload(dl.bob, respondent_evidence_limit=2),
        agreement_payload(dl.bob, evidence_mode="RESPONDENT_ONLY",
                          claimant_evidence_limit=0, respondent_evidence_limit=1),
    ):
        second = dl.contract.get_agreement(create(dl, changed))
        assert first["agreement_policy_digest"] != second["agreement_policy_digest"]


def test_acceptance_is_exact_counterparty_digest_bound_and_time_bounded(dl):
    agreement_id = create(dl, agreement_payload(dl.bob))
    record = dl.contract.get_agreement(agreement_id)
    with dl.vm.prank(dl.charlie), pytest.raises(Exception):
        dl.contract.accept_agreement(agreement_id)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    accepted = dl.contract.get_agreement(agreement_id)
    assert accepted["evidence_mode"] == record["evidence_mode"]
    assert accepted["claimant_evidence_limit"] == record["claimant_evidence_limit"]
    assert accepted["respondent_evidence_limit"] == record["respondent_evidence_limit"]
    assert accepted["acceptance_digest"] == dl.module._digest("acceptance", {
        "agreement_id": agreement_id,
        "agreement_policy_digest": record["agreement_policy_digest"],
        "counterparty": address(dl.bob).lower()})
    with dl.vm.prank(dl.bob), pytest.raises(Exception):
        dl.contract.accept_agreement(agreement_id)

    late_id = create(dl, agreement_payload(dl.bob))
    set_time(dl, "2033-05-18T03:33:20+00:00")
    with dl.vm.prank(dl.bob), pytest.raises(Exception):
        dl.contract.accept_agreement(late_id)


def test_claim_requires_one_other_party_obligation_and_supports_role_inversion(dl, active_agreement):
    with dl.vm.prank(dl.charlie), pytest.raises(Exception):
        dl.contract.file_claim(active_agreement, json.dumps({
            "schema_version": "1.0", "agreement_id": active_agreement,
            "obligation_id": "delivery", "statement": "x"}))
    with dl.vm.prank(dl.bob), pytest.raises(Exception):
        dl.contract.file_claim(active_agreement, json.dumps({
            "schema_version": "1.0", "agreement_id": active_agreement,
            "obligation_id": "delivery", "statement": "self claim"}))

    payload = agreement_payload(dl.bob)
    payload["obligations"][0]["obligated_party"] = "PARTY_A"
    inverted_id = create(dl, payload)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(inverted_id)
    dispute_id = file_claim(dl, inverted_id, claimant=dl.bob)
    dispute = dl.contract.get_dispute(dispute_id)
    assert dispute["claimant"] == address(dl.bob).lower()
    assert dispute["respondent"] == address(dl.alice).lower()
    assert dispute["obligation_id"] == "delivery"


@pytest.mark.parametrize("obligation_id", ["missing", "DELIVERY"])
def test_claim_rejects_unknown_or_noncanonical_obligation(dl, active_agreement, obligation_id):
    with pytest.raises(Exception):
        file_claim(dl, active_agreement, obligation_id=obligation_id)


def test_claim_is_single_and_immutable_role_assignment(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dispute = dl.contract.get_dispute(dispute_id)
    assert dispute["obligation_id"] == "delivery"
    with pytest.raises(Exception):
        file_claim(dl, active_agreement)


def test_response_only_respondent_once_before_deadline(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    with dl.vm.prank(dl.alice), pytest.raises(Exception):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
    with dl.vm.prank(dl.charlie), pytest.raises(Exception):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
    with dl.vm.prank(dl.bob):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
    with dl.vm.prank(dl.bob), pytest.raises(Exception):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))


def test_response_deadline_exact_boundary(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    set_time(dl, "2026-01-01T00:00:59+00:00")
    with dl.vm.prank(dl.bob):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
    set_time(dl, "2026-01-01T00:01:01+00:00")
    with pytest.raises(Exception):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
