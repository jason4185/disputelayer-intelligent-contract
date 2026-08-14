import json

import pytest

from tests.conftest import file_claim


def test_exact_status_objects_are_accepted(dl, active_agreement):
    dispute_id = file_claim(dl, active_agreement)
    agreement = dl.contract._agreement(active_agreement)
    dispute = dl.contract._dispute(dispute_id)
    for status in ("BREACHED", "SATISFIED", "UNPROVEN"):
        assert dl.module._status({"status": status}) == status
    assert dispute["obligation_id"] == "delivery"
    assert agreement["obligations"][0]["obligated_party"] == "PARTY_B"


@pytest.mark.parametrize("value", [
    {"findings": []},
    {"findings": [{"status": "BREACHED"}]},
    {"status": "BREACHED", "extra": "x"},
    [],
    "BREACHED",
    {"status": "INVALID"},
    {"status": "breached"},
    {"status": None},
])
def test_old_or_malformed_semantic_outputs_are_rejected(dl, value):
    with pytest.raises(Exception):
        dl.module._status(value)


@pytest.mark.parametrize("value", [
    '{"status":"BREACHED","extra":1}',
    '{"findings":[{"status":"BREACHED"}]}',
    '[]',
    '"BREACHED"',
    'Here is the answer: {"status":"BREACHED"}',
    '{"status":"BREACHED","status":"SATISFIED"}',
])
def test_strict_model_text_parser_is_fail_closed(dl, value):
    with pytest.raises(Exception):
        dl.module._status(value)


def test_whitespace_around_exact_json_is_allowed_but_shape_is_not_relaxed(dl):
    assert dl.module._status(' \n {"status": "UNPROVEN"} \n ') == "UNPROVEN"
