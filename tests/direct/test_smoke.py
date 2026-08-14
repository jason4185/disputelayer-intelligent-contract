import json

import pytest

from tests.conftest import READY, address, agreement_payload, evidence_payload, file_claim, response_payload, set_time


def test_agreement_acceptance_claim_and_one_based_indexes(dl):
    agreement_id = dl.contract.create_agreement(json.dumps(agreement_payload(dl.bob)))
    record = dl.contract.get_agreement(agreement_id)
    assert record["state"] == "PROPOSED"
    assert record["party_a"] == address(dl.alice).lower()
    assert record["obligations"][0]["obligated_party"] == "PARTY_B"
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    assert dl.contract.get_agreement(agreement_id)["state"] == "ACTIVE"
    dispute_id = file_claim(dl, agreement_id)
    dispute = dl.contract.get_dispute(dispute_id)
    assert dispute["state"] == "CLAIM_FILED"
    assert dispute["obligation_id"] == "delivery"
    assert dispute["claimant"] == address(dl.alice).lower()
    assert dispute["respondent"] == address(dl.bob).lower()
    assert dl.contract.get_party_agreement_count(address(dl.alice)) == 1
    assert dl.contract.get_party_agreement_id(address(dl.alice), 1) == agreement_id
    assert dl.contract.get_agreement_dispute_id(agreement_id) == dispute_id


def test_role_inversion_allows_party_b_to_claim_party_a_obligation(dl):
    payload = agreement_payload(dl.bob)
    payload["obligations"][0]["obligated_party"] = "PARTY_A"
    agreement_id = dl.contract.create_agreement(json.dumps(payload))
    record = dl.contract.get_agreement(agreement_id)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id, claimant=dl.bob)
    dispute = dl.contract.get_dispute(dispute_id)
    assert dispute["claimant"] == address(dl.bob).lower()
    assert dispute["respondent"] == address(dl.alice).lower()
    assert dispute["obligation_id"] == "delivery"


def test_response_and_evidence_are_side_attributed(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    with dl.vm.prank(dl.bob):
        dl.contract.file_response(dispute_id, json.dumps(response_payload(dispute_id)))
    evidence_id = dl.contract.submit_evidence(json.dumps(evidence_payload(
        dispute_id, statement="Claimant record.")))
    evidence = dl.contract.get_evidence(evidence_id)
    assert evidence["side"] == "CLAIMANT"
    assert "obligation_id" not in evidence
    assert dl.contract.get_dispute_evidence_count(dispute_id) == 1
    assert dl.contract.get_dispute_evidence_id(dispute_id, 1) == evidence_id


def test_cancelled_agreement_cannot_be_accepted(dl):
    agreement_id = dl.contract.create_agreement(json.dumps(agreement_payload(dl.bob)))
    dl.contract.cancel_agreement(agreement_id)
    with dl.vm.prank(dl.bob):
        with dl.vm.expect_revert():
            dl.contract.accept_agreement(agreement_id)


def test_adjudication_requires_evidence_deadline(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    with dl.vm.expect_revert():
        dl.contract.adjudicate(dispute_id)
    set_time(dl, READY)


def test_normal_adjudication_expiry_matches_view_and_write(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    set_time(dl, "2026-01-01T00:03:00+00:00")
    assert dl.contract.get_dispute(dispute_id)["derived_state"] == "READY"
    set_time(dl, "2026-01-01T00:03:01+00:00")
    assert dl.contract.get_dispute(dispute_id)["derived_state"] == "EXPIRED"
    with dl.vm.expect_revert():
        dl.contract.adjudicate(dispute_id)


def test_evidence_deadline_closes_submission(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    set_time(dl, "2026-01-01T00:01:59+00:00")
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, "2026-01-01T00:02:00+00:00")
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id, statement="late")))
