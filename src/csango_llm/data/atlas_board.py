"""Validate local matcher state without accepting corpus text in review writes."""
import json


def validate(state, snapshot):
    ids = {e["id"] + "::" + v["form"] for e in snapshot["entries"] for v in e["variants"]}
    if not isinstance(state, dict) or set(state) != {"version", "next", "groups", "rejected"}:
        raise ValueError("Invalid board")
    if state["version"] != 1 or type(state["next"]) is not int or state["next"] < 1:
        raise ValueError("Invalid board version")
    if not isinstance(state["groups"], list) or not isinstance(state["rejected"], list):
        raise ValueError("Invalid board collections")
    used, groups = set(), set()
    for g in state["groups"]:
        if not isinstance(g, dict) or set(g) != {"id", "members", "canonical", "approved"}:
            raise ValueError("Invalid group")
        if not isinstance(g["id"], str) or g["id"] in groups or type(g["approved"]) is not bool:
            raise ValueError("Invalid group identity")
        groups.add(g["id"])
        if (not isinstance(g["members"], list) or not g["members"]
                or g["canonical"] not in g["members"]):
            raise ValueError("Invalid group members")
        for ident in g["members"]:
            if not isinstance(ident, str) or ident not in ids or ident in used:
                raise ValueError("Invalid card identity")
            used.add(ident)
    if used != ids:
        raise ValueError("Incomplete board")
    for encoded in state["rejected"]:
        try:
            pair = json.loads(encoded)
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid rejected pair") from exc
        if not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1]:
            raise ValueError("Invalid rejected pair")
        if not all(isinstance(x, str) and x in ids for x in pair):
            raise ValueError("Unknown rejected card")
