import pytest

from csango_llm.git_revision import approved_head, revision


def test_master_revision_and_packed_remote(tmp_path):
    directory = tmp_path / ".git"
    branch = directory / "refs/heads/master"
    branch.parent.mkdir(parents=True)
    head = "a" * 40
    branch.write_text(head, encoding="utf-8")
    (directory / "HEAD").write_text("ref: refs/heads/master", encoding="utf-8")
    (directory / "packed-refs").write_text(
        f"# pack-refs with: peeled\n{head} refs/remotes/origin/master\n", encoding="utf-8"
    )
    assert approved_head(tmp_path) == head
    branch.write_text("b" * 40, encoding="utf-8")
    with pytest.raises(ValueError, match="approved master"):
        approved_head(tmp_path)
    (directory / "HEAD").write_text("ref: refs/heads/feature", encoding="utf-8")
    with pytest.raises(ValueError, match="master checkout"):
        approved_head(tmp_path)


def test_linked_worktree_and_detached_head(tmp_path):
    project = tmp_path / "worktree"
    project.mkdir()
    directory = tmp_path / "repository/worktrees/one"
    directory.mkdir(parents=True)
    (project / ".git").write_text(f"gitdir: {directory}", encoding="utf-8")
    (directory / "commondir").write_text("../..", encoding="utf-8")
    (directory / "HEAD").write_text("c" * 40, encoding="utf-8")
    assert revision(project) == "c" * 40
    with pytest.raises(ValueError, match="invalid Git reference"):
        revision(project, "refs/../secret")
