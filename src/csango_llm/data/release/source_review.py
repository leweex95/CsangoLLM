"""Export and import an offline, private B08 source-quality review."""

import argparse
import json
import os
from pathlib import Path

from csango_llm.data.processing.normalize import model_text
from csango_llm.data.release.authentic import SOURCE_CHECKS, lines, sha, source_hash

CHECKS = SOURCE_CHECKS


def project(raw: bytes, expected_sha256: str) -> list[dict]:
    if sha(raw) != expected_sha256:
        raise ValueError("pair checksum differs")
    pairs = lines(raw)
    if not pairs or len({p["candidate_id"] for p in pairs}) != len(pairs):
        raise ValueError("empty or duplicate pairs")
    result = []
    for pair in pairs:
        if (pair["split"] != "train" or pair["status"] != "owner_provisional"
                or pair["independently_validated"] is not False
                or pair["release_approved"] is not False):
            raise ValueError("unexpected pair provenance")
        source = model_text(pair["cs_text"], editorial_brackets=(
            pair.get("moma_editorial_brackets") is True and pair["source_id"] == "moma"
        ))
        if source != pair["cs_model_text"]:
            raise ValueError("model text differs")
        result.append({"id": pair["candidate_id"], "sha256": source_hash(pair),
                       "source": source, "raw": pair["cs_raw"],
                       "hu": model_text(pair["hu_text"]), "settlement": pair["settlement"],
                       "locator": pair["source_locator"]})
    return result


def convert(raw: bytes, expected_sha256: str, review: dict) -> dict[str, dict]:
    rows = project(raw, expected_sha256)
    decisions = review.get("decisions")
    if (review.get("batch_sha256") != expected_sha256
            or review.get("review_type") != "owner_local"
            or review.get("independently_validated") is not False
            or not isinstance(decisions, list) or len(decisions) != len(rows)):
        raise ValueError("review provenance differs")
    reference = "owner_local:" + sha(json.dumps(
        review, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode())
    result = {}
    for row, decision in zip(rows, decisions, strict=True):
        if (not isinstance(decision, dict) or decision.get("id") != row["id"]
                or decision.get("sha256") != row["sha256"]
                or decision.get("status") not in ("accepted", "uncertain", "unreviewed")):
            raise ValueError("invalid review decision")
        checks = decision.get("checks")
        if (not isinstance(checks, dict) or set(checks) != set(CHECKS)
                or any(type(checks[k]) is not bool for k in CHECKS)):
            raise ValueError("invalid review checks")
        if decision["status"] == "accepted":
            if not all(checks.values()):
                raise ValueError("accepted review requires every check")
            result[row["id"]] = {
                "status": "accepted", "review_ref": reference, "source_sha256": row["sha256"],
                "language": "Hungarian", "dialect": "Northern Csángó",
                "review_type": "owner_local", "independently_validated": False,
                "checks": checks,
            }
    return result


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Private B08 source review</title>
<style>body{font:18px system-ui;max-width:850px;margin:2em auto;padding:0 1em}
pre,blockquote{white-space:pre-wrap;background:#eee;padding:1em}
button,textarea{font:inherit;margin:.3em;padding:.35em}label{display:block;margin:.5em}
textarea{width:95%;height:8em}</style>
<h1>Private source-quality review</h1>
<p>Verify each item against its original local source context. Choose Uncertain if any check
cannot be established. This local review does not establish independent validation.</p>
<p id="progress"></p><h2>Source</h2><pre id="source"></pre>
<details><summary>Original transcription</summary><pre id="raw"></pre></details>
<h2>Hungarian</h2><blockquote id="hu"></blockquote><p id="place"></p><p id="locator"></p>
<label><input id="language" type="checkbox"> Verified Hungarian language</label>
<label><input id="dialect" type="checkbox"> Verified Northern Csángó attribution</label>
<label><input id="role" type="checkbox"> Verified respondent role</label>
<label><input id="boundary" type="checkbox"> Verified complete utterance boundary</label>
<button id="accept">Record verified</button><button id="uncertain">Uncertain</button>
<button id="prev">Previous</button><button id="next">Next</button>
<p><button id="export">Download review JSON</button>
<button id="copybutton">Copy review JSON</button></p>
<label>Copy fallback<textarea id="copy" readonly></textarea></label><p id="message"></p>
<script>
const data=PAYLOAD, keys=["language","dialect","role","boundary"];
const decisions=data.decisions || data.rows.map(r=>({id:r.id,sha256:r.sha256,status:"unreviewed",
 checks:Object.fromEntries(keys.map(k=>[k,false]))}));
const el=id=>document.getElementById(id); let i=0;
function show(){
 const r=data.rows[i], d=decisions[i];
 el("progress").textContent="Item "+(i+1)+" of "+data.rows.length+" · "+d.status;
 for(const k of ["source","raw","hu"])el(k).textContent=r[k];
 el("place").textContent="Settlement · "+r.settlement;
 el("locator").textContent="Source locator · "+r.locator;
 keys.forEach(k=>el(k).checked=d.checks[k]);
 el("prev").disabled=i===0;el("next").disabled=i===data.rows.length-1;
}
keys.forEach(k=>el(k).onchange=()=>{
 decisions[i].checks[k]=el(k).checked;decisions[i].status="unreviewed";show();
});
function record(status){
 if(status==="accepted"&&!keys.every(k=>decisions[i].checks[k])){
  el("message").textContent="Verify every check or choose Uncertain.";return;
 }
 decisions[i].status=status;
 el("message").textContent="Recorded in this page. Export before closing.";
 if(i<data.rows.length-1)i++;show();
}
el("accept").onclick=()=>record("accepted");el("uncertain").onclick=()=>record("uncertain");
el("prev").onclick=()=>{if(i>0)i--;show()};
el("next").onclick=()=>{if(i<data.rows.length-1)i++;show()};
function payload(){
 const text=JSON.stringify({batch_sha256:data.sha256,review_type:"owner_local",
  independently_validated:false,decisions},null,2);
 el("copy").value=text;return text;
}
el("export").onclick=()=>{
 const text=payload();
 try {
  const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="source-review.json";
  document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
  el("message").textContent="Download requested. Copy fallback is available.";
 } catch(e){el("message").textContent="Use the copy fallback.";}
};
el("copybutton").onclick=async()=>{
 const text=payload();el("copy").focus();el("copy").select();
 try{await navigator.clipboard.writeText(text);el("message").textContent="Copied.";}
 catch(e){el("message").textContent="Text selected. Copy it manually.";}
};
show();
</script></html>"""


def page(raw: bytes, expected_sha256: str, review: dict | None = None) -> str:
    rows = project(raw, expected_sha256)
    decisions = None
    if review is not None:
        # Validate all decisions against the same batch before restoring any state.
        convert(raw, expected_sha256, review)
        decisions = [
            {key: decision[key] for key in ("id", "sha256", "status", "checks")}
            for decision in review["decisions"]
        ]
    data = json.dumps({"sha256": expected_sha256, "rows": rows, "decisions": decisions},
                      ensure_ascii=True)
    return PAGE.replace("PAYLOAD", data.replace("<", "\\u003c"))


def private(path: Path) -> Path:
    root = (Path(os.environ["LOCALAPPDATA"]) / "CsangoLLM" / "private-data").resolve()
    path = path.resolve()
    if not path.is_relative_to(root):
        raise ValueError("private research storage required")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("page", "import"))
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--pairs-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    raw = private(args.pairs).read_bytes()
    output = private(args.output)
    if args.mode == "page":
        review = json.loads(private(args.review).read_bytes()) if args.review else None
        content = page(raw, args.pairs_sha256, review)
    else:
        if args.review is None:
            parser.error("--review is required")
        review = json.loads(private(args.review).read_bytes())
        content = json.dumps(convert(raw, args.pairs_sha256, review), indent=2, ensure_ascii=False)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(content)
    print(json.dumps({"mode": args.mode, "offline": True}))


if __name__ == "__main__":
    main()
