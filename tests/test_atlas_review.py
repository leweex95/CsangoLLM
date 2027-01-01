import pytest

from csango_llm.data.atlas_review import apply
from csango_llm.data.atlas_validate import evaluate
from csango_llm.data.lexical_atlas import build


def fixture():
    return build([dict(id=str(i), form=f, village="Jugán", source="s",
                       document=str(i), sense_id=f, context=f, split="train",
                       quarantined=False) for i, f in enumerate(("a", "á"))])


def decision(action, **fields):
    return dict(action=action, reviewer="local", rationale="reviewed",
                reference="receipt", **fields)


def test_review_merge_approve_and_reject():
    s = fixture()
    result = apply(s, [decision("merge", group="a", other="á"),
                       decision("approve", group="a", form="á")])
    assert result["approved_normalizations"][0]["canonical"] == "á"
    assert len(s["entries"]) == 2
    with pytest.raises(ValueError):
        apply(s, [decision("approve", group="a", form="invented")])


def test_reference_pairs():
    s = fixture()
    result = evaluate(s, [{"a": "0", "b": "1", "equivalent": True}])
    assert result["recall"] == 0
    assert result["precision"] is None
