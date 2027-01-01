import pytest

from csango_llm.data.lexical_atlas import build


def observation(**changes):
    row = dict(id="1", form="a", village="Jugán", source="s", document="d",
               sense_id="s1", context="a", split="train", quarantined=False)
    return row | changes


def test_counts_and_determinism():
    rows = [observation(), observation(id="2", form="á", village="Kelgyest")]
    a = build(rows)
    assert a == build(reversed(rows))
    assert a["entries"][0]["count"] == 2
    assert a["entries"][0]["provisional"]
    assert sum(v["raw"] for v in a["entries"][0]["variants"]) == 1


def test_heldout_and_duplicates_rejected():
    with pytest.raises(ValueError):
        build([observation(split="test")])
    with pytest.raises(ValueError):
        build([observation(), observation()])
