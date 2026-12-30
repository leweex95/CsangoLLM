"""Run a self-authored fixture generator from a hash-pinned bundle."""

import argparse
import hashlib
import json
from pathlib import Path

from .core import Draft, generate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("work", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    raw = args.bundle.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.sha256:
        parser.error("bundle checksum mismatch")
    bundle = json.loads(raw)
    if bundle.get("fixture") is not True:
        parser.error("CLI accepts self-authored fixture bundles only")

    def fixture_generator(context):
        draft = bundle["drafts"].get(context.parent["id"])
        if not draft:
            return None
        return Draft(draft["hu"], draft["cs_text"], tuple(draft.get("concept_ids", [])))

    from .core import Config

    generate(parents=bundle["parents"], lexicon=bundle["lexicon"], concepts=bundle["concepts"],
             assignments=bundle["assignments"], ancestry=bundle["ancestry"],
             registry=bundle["registry"], generator=fixture_generator,
             generator_version="fixture-v1", method="fixture", work=args.work,
             config=Config(**bundle.get("config", {})), domains=bundle.get("domains"),
             resume=args.resume)


if __name__ == "__main__":
    main()
