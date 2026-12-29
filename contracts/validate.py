"""Validate the JSON Schema subset used by contract v1."""
import json
from pathlib import Path
import unicodedata

ROOT = Path(__file__).parent

def validate(value, schema, path="$"):
    errors = []
    def fail(message):
        errors.append(f"{path}: {message}")
    if "anyOf" in schema:
        if all(validate(value, s, path) for s in schema["anyOf"]):
            fail("no matching alternative")
        return errors
    if "const" in schema and value != schema["const"]:
        fail("incorrect constant")
    if "enum" in schema and value not in schema["enum"]:
        fail("invalid enum")
    kind = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "integer": int,
             "number": (int, float), "boolean": bool, "null": type(None)}
    if kind and (not isinstance(value, types[kind]) or
                 (isinstance(value, bool) and kind in ("integer", "number"))):
        fail("incorrect type")
        return errors
    if kind == "object":
        props = schema["properties"]
        for key in schema["required"]:
            if key not in value:
                fail(f"missing {key}")
        for key, item in value.items():
            if key in props:
                errors.extend(validate(item, props[key], f"{path}.{key}"))
            else:
                fail(f"unexpected {key}")
    if kind == "array":
        for i, item in enumerate(value):
            errors.extend(validate(item, schema["items"], f"{path}[{i}]"))
    if kind == "string":
        import re
        if len(value) < schema.get("minLength", 0):
            fail("too short")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            fail("pattern mismatch")
        if unicodedata.normalize("NFC", value) != value:
            fail("expected NFC")
    if kind in ("integer", "number") and "minimum" in schema and value < schema["minimum"]:
        fail("below minimum")
    return errors

def check(name, value):
    schema = json.loads((ROOT / (name + ".schema.json")).read_text(encoding="utf-8-sig"))
    errors = validate(value, schema)
    if errors:
        return errors
    if name == "raw_transcript":
        for segment in value["segments"]:
            if not 0 <= segment["start"] <= segment["end"] <= len(value["raw"]):
                errors.append("$.segments: invalid raw offsets")
    if name == "synthetic_pair" and value["target_origin"] != "synthetic":
        errors.append("$.target_origin: expected synthetic")
    if name == "source_registry":
        for action, right in value["rights"].items():
            if right["value"] == "allowed" and not (right["evidence"] and right["evidence_date"]):
                errors.append(f"$.rights.{action}: allowed requires evidence and date")
    return errors

