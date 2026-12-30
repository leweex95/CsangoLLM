import runpy
from pathlib import Path


def test_console_entrypoints_are_versioned(tmp_path: Path):
    build = runpy.run_path(str(Path(__file__).parents[1] / "deploy/build-console.py"))
    (tmp_path / "console.js").write_text(
        "const routes = {Data: 'lab/operations.html?view=data', Annotation: 'studio.html'};",
        encoding="utf-8",
    )
    (tmp_path / "index.html").write_text(
        '<script src="console.js"></script><link href="https://example.com/style.css">',
        encoding="utf-8",
    )
    build["fingerprint"](tmp_path)
    assert "?v=" in (tmp_path / "index.html").read_text(encoding="utf-8")
    routes = (tmp_path / "console.js").read_text(encoding="utf-8")
    assert "?view=data&v=" in routes and "studio.html?v=" in routes
    assert 'href="https://example.com/style.css"' in (tmp_path / "index.html").read_text(
        encoding="utf-8"
    )
