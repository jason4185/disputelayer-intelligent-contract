import ast
import json
from pathlib import Path

import jsonschema
import pytest
from referencing import Registry, Resource


ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contract" / "DisputeLayer.py"


def source():
    return CONTRACT.read_text(encoding="utf-8")


def tree():
    return ast.parse(source())


def public_methods():
    methods = {"write": set(), "view": set()}
    contract = next(node for node in tree().body if isinstance(node, ast.ClassDef) and node.name == "DisputeLayer")
    for node in contract.body:
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                text = ast.unparse(decorator)
                if text == "gl.public.write":
                    methods["write"].add(node.name)
                if text == "gl.public.view":
                    methods["view"].add(node.name)
    return methods, contract


def test_source_and_pinned_runner():
    ast.parse(source())
    assert source().splitlines()[0] == '# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }'
    assert "py-genlayer:test" not in source()
    assert "py-genlayer:latest" not in source()
    assert CONTRACT.stat().st_size < 52000


def test_forbidden_dynamic_or_rendering_features_absent():
    assert "Dyn" + "Array" not in source()
    assert "web.render" not in source()
    assert "Range" not in source()
    assert "ProofSLA" not in source()
    assert "QuorumProof" not in source()


def test_removed_multi_obligation_and_weighted_tokens_are_absent_from_contract():
    text = source()
    for token in ("WEIGHTED", "weight_bps", "PARTIAL_RELIEF", "PARTIALLY_SATISFIED",
                  "breaching_party", "alleged_obligation_ids", "claimant_relief_bps",
                  "respondent_relief_bps"):
        assert token not in text


def test_storage_is_maps_and_scalars_only():
    _, contract = public_methods()
    annotations = [node.annotation for node in contract.body if isinstance(node, ast.AnnAssign)]
    assert annotations
    for annotation in annotations:
        name = ast.unparse(annotation)
        assert name.startswith("TreeMap[") or name == "u256"


def test_abi_is_small_and_explicit():
    methods, contract = public_methods()
    assert methods["write"] == {"create_agreement", "accept_agreement", "cancel_agreement", "file_claim", "file_response", "submit_evidence", "adjudicate", "retry_adjudication"}
    assert methods["view"] == {"get_agreement", "get_dispute", "get_evidence", "get_ruling", "is_finalized", "get_agreement_dispute_id", "get_dispute_evidence_count", "get_dispute_evidence_id", "get_party_agreement_count", "get_party_agreement_id"}
    accept = next(node for node in contract.body if isinstance(node, ast.FunctionDef) and node.name == "accept_agreement")
    assert [arg.arg for arg in accept.args.args] == ["self", "agreement_id"]
    constructor = next(node for node in contract.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
    assert [arg.arg for arg in constructor.args.args] == ["self"]


def test_schemas_are_strict_and_examples_validate():
    documents = {path.name: json.loads(path.read_text()) for path in (ROOT / "schemas").glob("*.json")}
    assert set(documents) == {"agreement-v1.schema.json", "claim-v1.schema.json", "response-v1.schema.json", "evidence-v1.schema.json", "status-v1.schema.json", "result-v1.schema.json"}
    registry = Registry()
    for document in documents.values():
        registry = registry.with_resource(document["$id"], Resource.from_contents(document))
    for document in documents.values():
        assert document["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert document["additionalProperties"] is False
        jsonschema.Draft202012Validator.check_schema(document)
        validator = jsonschema.Draft202012Validator(document, registry=registry)
        for example in document["examples"]:
            validator.validate(example)
            malformed = dict(example)
            malformed["unexpected"] = True
            with pytest.raises(jsonschema.ValidationError):
                validator.validate(malformed)


@pytest.mark.parametrize("mode, claimant_limit, respondent_limit", [
    ("RESPONDENT_ONLY", 0, 1), ("RESPONDENT_ONLY", 0, 3),
    ("BILATERAL", 1, 1), ("BILATERAL", 2, 3),
])
def test_agreement_schema_enforces_evidence_policy(mode, claimant_limit, respondent_limit):
    document = json.loads((ROOT / "schemas" / "agreement-v1.schema.json").read_text())
    agreement = dict(document["examples"][0])
    agreement.update({"evidence_mode": mode, "claimant_evidence_limit": claimant_limit,
                      "respondent_evidence_limit": respondent_limit})
    jsonschema.Draft202012Validator(document).validate(agreement)


@pytest.mark.parametrize("mode, claimant_limit, respondent_limit", [
    ("RESPONDENT_ONLY", 1, 1), ("RESPONDENT_ONLY", 0, 0),
    ("BILATERAL", 0, 2), ("BILATERAL", 2, 0),
    ("BILATERAL", 4, 1), ("BILATERAL", 1, 4), ("UNKNOWN", 1, 1),
])
def test_agreement_schema_rejects_invalid_evidence_policy(mode, claimant_limit, respondent_limit):
    document = json.loads((ROOT / "schemas" / "agreement-v1.schema.json").read_text())
    agreement = dict(document["examples"][0])
    agreement.update({"evidence_mode": mode, "claimant_evidence_limit": claimant_limit,
                      "respondent_evidence_limit": respondent_limit})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(document).validate(agreement)


@pytest.mark.parametrize("status, ruling", [
    ("BREACHED", "CLAIMANT_WINS"),
    ("SATISFIED", "RESPONDENT_WINS"),
    ("UNPROVEN", "NO_DECISION"),
])
def test_result_schema_accepts_only_runtime_status_ruling_pairs(status, ruling):
    document = json.loads((ROOT / "schemas" / "result-v1.schema.json").read_text())
    result = dict(document["examples"][0])
    result["status"] = status
    result["ruling"] = ruling
    jsonschema.Draft202012Validator(document).validate(result)


@pytest.mark.parametrize("status, ruling", [
    ("BREACHED", "RESPONDENT_WINS"),
    ("BREACHED", "NO_DECISION"),
    ("SATISFIED", "CLAIMANT_WINS"),
    ("SATISFIED", "NO_DECISION"),
    ("UNPROVEN", "CLAIMANT_WINS"),
    ("UNPROVEN", "RESPONDENT_WINS"),
])
def test_result_schema_rejects_impossible_status_ruling_pairs(status, ruling):
    document = json.loads((ROOT / "schemas" / "result-v1.schema.json").read_text())
    result = dict(document["examples"][0])
    result["status"] = status
    result["ruling"] = ruling
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(document).validate(result)
