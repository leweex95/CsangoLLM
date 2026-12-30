import json

import pytest

from csango_llm.data.processing.owner_pairs import assemble
from csango_llm.data.processing.review_import import digest
from csango_llm.data.processing.studio_import import convert


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode()


def fixture(*, status="reviewed", source="Dialect text.", decision="corrected",
            split="train", tags=None):
    row = {"candidate_id": "c1", "record_id": "r1", "group_id": "g1",
           "split": split, "settlement": "Jugán", "source_id": "moma",
           "source_locator": "fixture:1", "rights_ref": "moma", "lineage": [],
           "cs_raw": "Dialect text.", "cs_text": "Dialect text.",
           "target_origin": "attested", "source_origin": "synthetic", "method": "b05-4",
           "status": "machine_reviewed", "draft": {"hu": "Original text."},
           "linguistically_reviewed": False, "independently_validated": False}
    drafts = encode(row) + b"\n"
    config = encode({"version": "b05-4", "model_sha256": "a" * 64,
                     "runtime_sha256": "b" * 64, "source_manifest_sha256": "c" * 64,
                     "moma_editorial_brackets": False})
    studio = encode({"version": 1, "lexicon": [{"id": "c1", "source": source}],
                     "entries": {"c1": {"status": status, "tags": tags or [],
                                         "translation": "Corrected text."}}, "history": []})
    sidecar = encode({"schema_version": "1.0.0", "drafts_sha256": digest(drafts),
                      "studio_sha256": digest(studio), "config_sha256": digest(config),
                      "reviewer_code": "owner", "review_type": "owner_studio",
                      "independently_validated": False,
                      "entries": [{"candidate_id": "c1", "ordinal": 1,
                                   "decision": decision, "evidence_ref": "private-ref-1",
                                   "decision_basis": "individual_human_review"}]})
    inputs = dict(drafts=drafts, studio=studio, sidecar=sidecar, config=config)
    return inputs, {k: digest(v) for k, v in inputs.items()}


def test_bridge_reconstructs_provisional_pair():
    inputs, pins = fixture()
    reviews = convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256='c' * 64)
    data = encode(reviews)
    pairs, report = assemble(inputs["drafts"], data, pins["drafts"], digest(data))
    assert pairs[0]["review_type"] == "owner_studio"
    assert pairs[0]["owner_decision"] == "corrected"
    assert pairs[0]["studio_evidence"]["model_sha256"] == "a" * 64
    assert pairs[0]["independently_validated"] is False
    assert report["release_approved"] == 0


def test_reject_tampering():
    inputs, pins = fixture()
    inputs["studio"] += b" "
    with pytest.raises(ValueError, match="checksum"):
        convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256='c' * 64)


@pytest.mark.parametrize("kwargs", [
    {"status": "pending"}, {"source": "Different source."}, {"split": "test"},
    {"tags": ["romanian"]}, {"decision": "accepted"}, {"decision": "uncertain"},
])
def test_reject_unverified_or_inconsistent_entries(kwargs):
    inputs, pins = fixture(**kwargs)
    with pytest.raises(ValueError):
        convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256='c' * 64)


def test_reject_missing_studio_evidence_on_assembly():
    inputs, pins = fixture()
    reviews = convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256='c' * 64)
    del reviews[0]["studio_evidence"]
    data = encode(reviews)
    with pytest.raises(ValueError, match="evidence"):
        assemble(inputs["drafts"], data, pins["drafts"], digest(data))

def test_bulk_status_is_not_individual_review():
    inputs, _ = fixture()
    sidecar = json.loads(inputs["sidecar"])
    sidecar["entries"][0]["decision_basis"] = "owner_directed_bulk_status"
    inputs["sidecar"] = encode(sidecar)
    pins = {k: digest(v) for k, v in inputs.items()}
    with pytest.raises(ValueError):
        convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256="c" * 64)


def test_wrong_source_manifest_rejected():
    inputs, pins = fixture()
    with pytest.raises(ValueError, match="configuration"):
        convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256="d" * 64)

def test_accept_requires_matching_original():
    inputs, _ = fixture(decision="accepted")
    studio = json.loads(inputs["studio"])
    studio["entries"]["c1"]["translation"] = "Original text."
    inputs["studio"] = encode(studio)
    sidecar = json.loads(inputs["sidecar"])
    sidecar["studio_sha256"] = digest(inputs["studio"])
    inputs["sidecar"] = encode(sidecar)
    pins = {k: digest(v) for k, v in inputs.items()}
    reviews = convert(inputs["drafts"], inputs["studio"], inputs["sidecar"], inputs["config"],
                pins=pins, source_manifest_sha256="c" * 64)
    assert reviews[0]["decision"] == "accepted"
