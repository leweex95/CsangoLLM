import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from csango_llm.linguistics.modern.concepts import DOMAINS, inventory, validate


def test_inventory() -> None:
    rows = inventory()
    assert 200 <= len(rows) <= 500
    assert {r["domain"] for r in rows} == set(DOMAINS)
    for domain in DOMAINS:
        subset = [r for r in rows if r["domain"] == domain]
        assert len(subset) >= 25
        assert [r["priority"] for r in subset] == list(range(1, len(subset) + 1))
    assert all(r["lexicon_status"] == "unknown" for r in rows)
    assert rows == inventory()


def test_reject_duplicate_and_unverified_attestation() -> None:
    rows = inventory()
    with pytest.raises(ValueError, match="duplicate"):
        validate([rows[0], rows[0]])
    with pytest.raises(ValueError, match="lexicon"):
        validate([rows[0] | {"lexicon_status": "attested"}])
    with pytest.raises(ValueError, match="non-NFC"):
        validate([rows[0] | {"lemma": "a\u0301"}])


def test_cli(tmp_path: Path) -> None:
    output = tmp_path / "inventory"
    env = os.environ.copy()
    subprocess.run(
        [
            sys.executable, "-m", "csango_llm.linguistics.modern.concepts",
            str(output), "--go-first", "3",
        ],
        env=env, check=True,
    )
    rows = [
        json.loads(line)
        for line in (output / "modern_concepts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    first = (output / "go_first.jsonl").read_text(encoding="utf-8").splitlines()
    assert rows == inventory()
    assert len(first) == 3 * len(DOMAINS)
    assert sum(json.loads((output / "counts.json").read_text()).values()) == len(rows)
    with pytest.raises(FileExistsError):
        output.mkdir(exist_ok=False)
