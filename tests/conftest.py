import json
import sys
from types import SimpleNamespace

import pytest


CREATED = "2026-01-01T00:00:00+00:00"
READY = "2026-01-01T00:02:01+00:00"
CLAIM_DEADLINE = 2_000_000_000


def address(value):
    if isinstance(value, bytes):
        return "0x" + value.hex()
    return value.as_hex


def set_time(ctx, value):
    ctx.vm.warp(value)
    ctx.module.gl.message_raw["datetime"] = value


def agreement_payload(counterparty, **overrides):
    value = {
        "schema_version": "1.0",
        "title": "Website Development Agreement",
        "counterparty": address(counterparty),
        "claim_deadline": CLAIM_DEADLINE,
        "response_period_seconds": 60,
        "evidence_period_seconds": 60,
        "evidence_mode": "BILATERAL",
        "claimant_evidence_limit": 3,
        "respondent_evidence_limit": 3,
        "obligations": [
            {"obligation_id": "delivery", "description": "Party B must publish package 2.0 by the deadline.", "obligated_party": "PARTY_B"},
            {"obligation_id": "docs", "description": "Party B must include setup documentation with delivery.", "obligated_party": "PARTY_B"},
        ],
    }
    value.update(overrides)
    return value


def claim_payload(agreement_id, obligation_id="delivery", statement="The respondent breached the delivery obligation.", **overrides):
    value = {
        "schema_version": "1.0",
        "agreement_id": agreement_id,
        "obligation_id": obligation_id,
        "statement": statement,
    }
    value.update(overrides)
    return value


def response_payload(dispute_id, statement="The delivery was made on time."):
    return {"schema_version": "1.0", "dispute_id": dispute_id, "statement": statement}


def evidence_payload(dispute_id, statement="The release record supports the stated date.", urls=None):
    return {
        "schema_version": "1.0",
        "dispute_id": dispute_id,
        "statement": statement,
        "source_urls": urls or ["https://records.example/release.json"],
    }


def mock_text(vm, pattern=r"records\.example", body="Package 2.0 was published after the deadline.", status=200, media="text/plain"):
    vm.mock_web(pattern, {"method": "GET", "response": {
        "status": status,
        "headers": {"content-type": media.encode("ascii")},
        "body": body.encode("utf-8"),
    }})


@pytest.fixture
def dl(direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie):
    direct_vm.sender = direct_alice
    direct_vm.warp(CREATED)
    contract = direct_deploy("contract/DisputeLayer.py")
    module = sys.modules[contract.__class__.__module__]
    module.gl.message_raw["datetime"] = CREATED
    return SimpleNamespace(contract=contract, module=module, vm=direct_vm,
                           alice=direct_alice, bob=direct_bob, charlie=direct_charlie)


@pytest.fixture
def active_agreement(dl):
    agreement_id = dl.contract.create_agreement(json.dumps(agreement_payload(dl.bob)))
    with dl.vm.prank(dl.bob):
        dl.contract.accept_agreement(agreement_id)
    return agreement_id


def file_claim(dl, agreement_id, claimant=None, **kwargs):
    claimant = claimant or dl.alice
    payload = claim_payload(agreement_id, **kwargs)
    with dl.vm.prank(claimant):
        return dl.contract.file_claim(agreement_id, json.dumps(payload))
