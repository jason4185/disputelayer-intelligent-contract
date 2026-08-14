import json

import pytest

from tests.conftest import agreement_payload, evidence_payload, file_claim


@pytest.mark.parametrize("url", [
    "http://records.example/a.json", "https://records.example/a.html",
    "https://records.example/a.json?x=1", "https://user:pass@records.example/a.json",
    "https://records.example:443/a.json", "https://127.0.0.1/a.json",
    "https://2130706433/a.json", "https://records.example/a.json#part",
    "https://records.local/a.json", "https://records.example/a%ZZ.json",
    "https://[::1]/a.json", "https://records.example/a%5Csecret.json",
    "https://éxample.com/a.json", "https://0x7f.0.0.1/a.json",
    "https://0177.0.0.1/a.json", "https://127.0x0.0.1/a.json",
])
def test_static_url_policy(dl, active_agreement, url):
    dispute_id = file_claim(dl, active_agreement)
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id, urls=[url])))


@pytest.mark.parametrize("url, normalized", [
    ("https://records.example./a.json", "https://records.example/a.json"),
    ("https://records.example/a/%2e%2e/release.json", "https://records.example/release.json"),
    ("https://records.example/a%2Fsecret.json", "https://records.example/a/secret.json"),
])
def test_safe_url_normalization_handles_edge_encodings(dl, active_agreement, url, normalized):
    dispute_id = file_claim(dl, active_agreement)
    evidence_id = dl.contract.submit_evidence(json.dumps(evidence_payload(dispute_id, urls=[url])))
    assert dl.contract.get_evidence(evidence_id)["source_urls"] == [normalized]


def test_duplicate_package_and_inner_url_rejected_but_cross_side_reuse_allowed(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    first = evidence_payload(dispute_id, urls=["https://records.example/a/../release.json"])
    evidence_id = dl.contract.submit_evidence(json.dumps(first))
    assert dl.contract.get_evidence(evidence_id)["source_urls"] == ["https://records.example/release.json"]
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(first))
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, urls=["https://records.example/release.json", "https://records.example/a/../release.json"])))
    second = evidence_payload(dispute_id, statement="another package", urls=["https://records.example/release.json"])
    assert dl.contract.submit_evidence(json.dumps(second))
    with dl.vm.prank(dl.bob):
        respondent_id = dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="respondent cites the same source", urls=["https://records.example/release.json"])))
    assert dl.contract.get_evidence(respondent_id)["side"] == "RESPONDENT"


def test_evidence_has_no_user_controlled_side_or_obligation_field(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    payload = evidence_payload(dispute_id)
    payload["side"] = "RESPONDENT"
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(payload))


def test_evidence_limits_are_per_side_and_total_urls_are_bounded(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    for index in range(3):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="package " + str(index), urls=["https://records.example/claim" + str(index) + ".txt"])))
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="package four", urls=["https://records.example/claim4.txt"])))
    with dl.vm.prank(dl.bob):
        for index in range(3):
            dl.contract.submit_evidence(json.dumps(evidence_payload(
                dispute_id, statement="respondent " + str(index), urls=["https://records.example/r" + str(index) + ".txt"])))
    assert dl.contract.get_dispute_evidence_count(dispute_id) == 6


def test_respondent_only_policy_blocks_claimant_and_limits_respondent(dl):
    agreement_id = dl.contract.create_agreement(json.dumps(agreement_payload(
        dl.bob, evidence_mode="RESPONDENT_ONLY", claimant_evidence_limit=0,
        respondent_evidence_limit=1)))
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id)
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="claimant package")))
    with dl.vm.prank(dl.bob):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="respondent package")))
        with pytest.raises(Exception):
            dl.contract.submit_evidence(json.dumps(evidence_payload(
                dispute_id, statement="second respondent package",
                urls=["https://records.example/second.json"])))
    assert dl.contract.get_dispute_evidence_count(dispute_id) == 1


def test_bilateral_policy_enforces_each_agreement_specific_limit(dl):
    agreement_id = dl.contract.create_agreement(json.dumps(agreement_payload(
        dl.bob, evidence_mode="BILATERAL", claimant_evidence_limit=2,
        respondent_evidence_limit=3)))
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    dispute_id = file_claim(dl, agreement_id)
    for index in range(2):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="claimant " + str(index),
            urls=["https://records.example/c" + str(index) + ".json"])))
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="claimant over limit",
            urls=["https://records.example/c2.json"])))
    with dl.vm.prank(dl.bob):
        for index in range(3):
            dl.contract.submit_evidence(json.dumps(evidence_payload(
                dispute_id, statement="respondent " + str(index),
                urls=["https://records.example/r" + str(index) + ".json"])))
        with pytest.raises(Exception):
            dl.contract.submit_evidence(json.dumps(evidence_payload(
                dispute_id, statement="respondent over limit",
                urls=["https://records.example/r3.json"])))
    assert dl.contract.get_dispute_evidence_count(dispute_id) == 5


def test_evidence_deadline_is_exclusive(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    dl.vm.warp("2026-01-01T00:01:59+00:00")
    dl.module.gl.message_raw["datetime"] = "2026-01-01T00:01:59+00:00"
    dl.contract.submit_evidence(json.dumps(evidence_payload(
        dispute_id, urls=["https://records.example/before-deadline.json"])))
    dl.vm.warp("2026-01-01T00:02:00+00:00")
    dl.module.gl.message_raw["datetime"] = "2026-01-01T00:02:00+00:00"
    with pytest.raises(Exception):
        dl.contract.submit_evidence(json.dumps(evidence_payload(
            dispute_id, statement="late", urls=["https://records.example/late.json"])))
