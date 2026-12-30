from csango_llm import git_revision
from deploy import launch_console


def test_site_rebuilt_only_when_revisions_change(tmp_path, monkeypatch):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("ready", encoding="utf-8")
    studio = tmp_path / "studio"
    monkeypatch.setattr(git_revision, "revision", lambda path: "a" if path == studio else "b")
    calls = []
    monkeypatch.setattr(launch_console, "build_site", lambda *a: calls.append(a))
    launch_console.prepare_site(studio, site)
    launch_console.prepare_site(studio, site)
    assert len(calls) == 1
    assert (site / ".source-revisions").read_text(encoding="ascii") == "b a"
