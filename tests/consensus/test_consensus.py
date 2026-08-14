import json

import pytest

from tests.conftest import READY, address, agreement_payload, evidence_payload, file_claim, mock_text, set_time


PROMPT = r"one accepted obligation"


def adjudicate(dl, dispute_id, status="BREACHED", body="The source supports the obligation.", http_status=200):
    set_time(dl, READY)
    mock_text(dl.vm, body=body, status=http_status)
    if http_status == 200:
        dl.vm.mock_llm(PROMPT, json.dumps({"status": status}))
    dl.contract.adjudicate(dispute_id)


def make_dispute(dl, active_agreement, status="BREACHED", body="The source supports the obligation."):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    adjudicate(dl, dispute_id, status=status, body=body)
    return dispute_id


@pytest.mark.parametrize("status,ruling", [
    ("BREACHED", "CLAIMANT_WINS"),
    ("SATISFIED", "RESPONDENT_WINS"),
    ("UNPROVEN", "NO_DECISION"),
])
def test_normal_consensus_result_is_not_transient(dl, active_agreement, status, ruling):
    dispute_id = make_dispute(dl, active_agreement, status)
    result = dl.contract.get_ruling(dispute_id)
    assert result["status"] == status
    assert result["ruling"] == ruling
    assert dl.contract.get_dispute(dispute_id)["state"] == "FINALIZED"


def test_claimant_wins_on_breached_obligation(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "BREACHED", "published after the deadline")
    result = dl.contract.get_ruling(dispute_id)
    assert result["status"] == "BREACHED"
    assert result["ruling"] == "CLAIMANT_WINS"


def test_respondent_wins_on_satisfied_obligation(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "SATISFIED", "published before the deadline")
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "RESPONDENT_WINS"


def test_unproven_is_no_decision(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "UNPROVEN", "ambiguous record")
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "NO_DECISION"


def test_no_response_is_not_automatic_default(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "UNPROVEN", "weak record")
    assert dl.contract.get_dispute(dispute_id)["response_digest"] == "NO_RESPONSE"
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "NO_DECISION"


def test_all_unavailable_sources_force_no_decision_without_llm(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    adjudicate(dl, dispute_id, http_status=404)
    result = dl.contract.get_ruling(dispute_id)
    assert result["ruling"] == "NO_DECISION"
    assert result["status"] == "UNPROVEN"
    assert result["source_observations"][0]["status_class"] == "UNAVAILABLE"


def test_http_200_empty_source_is_unusable_without_llm(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm, body="", status=200)
    dl.contract.adjudicate(dispute_id)
    result = dl.contract.get_ruling(dispute_id)
    assert result["status"] == "UNPROVEN"
    assert result["ruling"] == "NO_DECISION"
    assert result["source_observations"][0]["status_class"] == "INVALID_CONTENT"


def test_adjudication_is_allowed_at_evidence_deadline(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, "2026-01-01T00:02:00+00:00")
    mock_text(dl.vm)
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "SATISFIED"}))
    dl.contract.adjudicate(dispute_id)
    assert dl.contract.is_finalized(dispute_id)


def test_malformed_old_findings_output_leaves_no_partial_final_state(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm)
    dl.vm.mock_llm(PROMPT, '{"findings":[{"status":"BREACHED"}]}')
    with pytest.raises(Exception):
        dl.contract.adjudicate(dispute_id)
    assert dl.contract.get_ruling(dispute_id) == {}
    assert dl.contract.get_dispute(dispute_id)["state"] == "CLAIM_FILED"


def test_transient_failure_retry_is_permissionless_and_not_final_counter_locked(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    adjudicate(dl, dispute_id, http_status=429)
    assert dl.contract.get_dispute(dispute_id)["state"] == "RETRYABLE_FAILURE"
    dl.vm.clear_mocks()
    mock_text(dl.vm, body="published after the deadline")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    dl.contract.retry_adjudication(dispute_id)
    assert dl.contract.is_finalized(dispute_id)
    with pytest.raises(Exception):
        dl.contract.retry_adjudication(dispute_id)


def test_transient_class_mismatch_is_not_accepted_as_matching_retry(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm, status=408)
    dl.contract.adjudicate(dispute_id)
    assert dl.contract.get_dispute(dispute_id)["state"] == "RETRYABLE_FAILURE"
    dl.vm.clear_mocks()
    mock_text(dl.vm, status=500)
    assert dl.vm.run_validator() is False
    assert dl.contract.get_ruling(dispute_id) == {}


def test_retry_deadline_is_inclusive_then_expires(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    adjudicate(dl, dispute_id, http_status=429)
    set_time(dl, "2026-01-01T00:03:00+00:00")
    mock_text(dl.vm, status=429)
    dl.contract.retry_adjudication(dispute_id)
    assert dl.contract.get_dispute(dispute_id)["state"] == "RETRYABLE_FAILURE"
    set_time(dl, "2026-01-01T00:03:01+00:00")
    with pytest.raises(Exception):
        dl.contract.retry_adjudication(dispute_id)


def test_direct_validator_independently_accepts_same_status(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "BREACHED")
    dl.vm.clear_mocks()
    mock_text(dl.vm, body="The source supports the obligation.")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    assert dl.vm.run_validator() is True


def test_direct_validator_rejects_different_semantic_status(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm, body="published after deadline")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    dl.contract.adjudicate(dispute_id)
    dl.vm.clear_mocks()
    mock_text(dl.vm, body="published after deadline")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "SATISFIED"}))
    assert dl.vm.run_validator() is False


def test_direct_validator_rejects_source_body_digest_drift_with_same_status(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm, body="body A")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    dl.contract.adjudicate(dispute_id)
    dl.vm.clear_mocks()
    mock_text(dl.vm, body="body B")
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    assert dl.vm.run_validator() is False


def test_source_observation_200_vs_404_cannot_finalize_same_status(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id)))
    set_time(dl, READY)
    mock_text(dl.vm, body="body A", status=200)
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    dl.contract.adjudicate(dispute_id)
    dl.vm.clear_mocks()
    mock_text(dl.vm, status=404)
    dl.vm.mock_llm(PROMPT, json.dumps({"status": "BREACHED"}))
    assert dl.vm.run_validator() is False


def test_same_url_can_be_used_by_both_sides_and_across_packages(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    url = "https://records.example/shared.json"
    first = evidence_payload(dispute_id, statement="claimant package", urls=[url])
    claimant_id = dl.contract.submit_evidence(json.dumps(first))
    with dl.vm.prank(dl.bob):
        respondent_id = dl.contract.submit_evidence(json.dumps(
            evidence_payload(dispute_id, statement="respondent package", urls=[url])))
    assert claimant_id != respondent_id
    assert dl.contract.get_dispute_evidence_count(dispute_id) == 2
    assert dl.contract.get_evidence(claimant_id)["side"] == "CLAIMANT"
    assert dl.contract.get_evidence(respondent_id)["side"] == "RESPONDENT"


def test_party_b_claimant_can_finalize_against_party_a_obligation(dl):
    payload = agreement_payload(dl.bob)
    payload["obligations"][0]["obligated_party"] = "PARTY_A"
    payload["obligations"][1]["obligated_party"] = "PARTY_A"
    agreement_id = dl.contract.create_agreement(json.dumps(payload))
    agreement = dl.contract.get_agreement(agreement_id)
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id, claimant=dl.bob)
    with dl.vm.prank(dl.bob):
        dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id, statement="Party B evidence")))
    adjudicate(dl, dispute_id, status="BREACHED", body="Party A published after the deadline.")
    dispute = dl.contract.get_dispute(dispute_id)
    assert dispute["claimant"] == address(dl.bob).lower()
    assert dispute["respondent"] == address(dl.alice).lower()
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "CLAIMANT_WINS"


def test_respondent_only_usable_evidence_can_prove_satisfaction(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    with dl.vm.prank(dl.bob):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="Respondent source proves delivery.")))
    adjudicate(dl, dispute_id, status="SATISFIED", body="Package 2.0 was published before the deadline.")
    result = dl.contract.get_ruling(dispute_id)
    assert result["status"] == "SATISFIED"
    assert result["ruling"] == "RESPONDENT_WINS"


def test_respondent_only_policy_reaches_normal_consensus_path(dl):
    payload = agreement_payload(dl.bob, evidence_mode="RESPONDENT_ONLY",
                                claimant_evidence_limit=0, respondent_evidence_limit=1)
    agreement_id = dl.contract.create_agreement(json.dumps(payload))
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id)
    with dl.vm.prank(dl.bob):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="respondent evidence")))
    adjudicate(dl, dispute_id, status="SATISFIED", body="The source proves delivery.")
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "RESPONDENT_WINS"


def test_bilateral_policy_with_both_sides_reaches_normal_consensus_path(dl):
    payload = agreement_payload(dl.bob, evidence_mode="BILATERAL",
                                claimant_evidence_limit=1, respondent_evidence_limit=1)
    agreement_id = dl.contract.create_agreement(json.dumps(payload))
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id)
    dl.contract.submit_evidence(json.dumps(evidence_payload(
        dispute_id, statement="claimant evidence")))
    with dl.vm.prank(dl.bob):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="respondent evidence",
            urls=["https://records.example/respondent.json"])))
    adjudicate(dl, dispute_id, status="BREACHED", body="The source establishes the breach.")
    assert dl.contract.get_ruling(dispute_id)["ruling"] == "CLAIMANT_WINS"


def test_short_input_can_store_all_twelve_url_references(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    for side, party in (("claimant", dl.alice), ("respondent", dl.bob)):
        for package in range(3):
            urls = [
                "https://records.example/" + side + str(package * 2) + ".json",
                "https://records.example/" + side + str(package * 2 + 1) + ".json",
            ]
            with dl.vm.prank(party):
                dl.contract.submit_evidence(json.dumps(evidence_payload(
                    dispute_id, statement=side + " short evidence", urls=urls)))
    dispute = dl.contract._dispute(dispute_id)
    records, urls = dl.module._collect_evidence(dl.contract, dispute)
    assert len(records) == 6
    assert len(urls) == 12
    mock_text(dl.vm, body="Short usable source content.")
    fetched = dl.module._fetch(urls)
    context = dl.module._context(dl.contract._agreement(dispute["agreement_id"]), dispute, records, fetched)
    prompt = dl.module._semantic_prompt(context)
    assert (len(context), len(prompt)) == (1929, 3325)
    assert len(context) <= dl.module.MAX_CONTEXT
    assert len(prompt) <= dl.module.MAX_PROMPT


def test_duplicate_finalization_preserves_result(dl, active_agreement):
    dispute_id = make_dispute(dl, active_agreement, "BREACHED")
    result = dl.contract.get_ruling(dispute_id)
    with pytest.raises(Exception):
        dl.contract.adjudicate(dispute_id)
    assert dl.contract.get_ruling(dispute_id) == result
