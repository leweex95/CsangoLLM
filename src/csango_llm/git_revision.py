"""Read local Git revisions without spawning Git in Windows startup tasks."""

import re
import sys
from pathlib import Path

SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def git_directories(project: Path) -> tuple[Path, Path]:
    marker = project / ".git"
    if marker.is_file():
        value = marker.read_text(encoding="utf-8").strip()
        if not value.startswith("gitdir: "):
            raise ValueError("invalid Git directory marker")
        directory = (project / value.removeprefix("gitdir: ")).resolve()
    else:
        directory = marker.resolve()
    common_marker = directory / "commondir"
    common = (
        (directory / common_marker.read_text(encoding="utf-8").strip()).resolve()
        if common_marker.is_file()
        else directory
    )
    return directory, common


def revision(project: Path, ref: str = "HEAD") -> str:
    directory, common = git_directories(project)
    if ref == "HEAD":
        value = (directory / "HEAD").read_text(encoding="utf-8").strip()
        if not value.startswith("ref: "):
            if not SHA.fullmatch(value):
                raise ValueError("invalid detached HEAD")
            return value
        ref = value.removeprefix("ref: ")
    if not ref.startswith("refs/") or any(p in ("", ".", "..") for p in ref.split("/")):
        raise ValueError("invalid Git reference")
    loose = common / ref
    if loose.is_file():
        value = loose.read_text(encoding="utf-8").strip()
    else:
        packed = common / "packed-refs"
        value = ""
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                fields = line.split()
                if len(fields) == 2 and fields[1] == ref:
                    value = fields[0]
                    break
    if not SHA.fullmatch(value):
        raise ValueError("Git reference unavailable")
    return value


def approved_head(project: Path) -> str:
    directory, _ = git_directories(project)
    if (directory / "HEAD").read_text(encoding="utf-8").strip() != "ref: refs/heads/master":
        raise ValueError("the scheduler requires the master checkout")
    head = revision(project)
    if head != revision(project, "refs/remotes/origin/master"):
        raise ValueError("the scheduler requires the approved master revision")
    return head


if __name__ == "__main__":
    print(" ".join(revision(Path(path)) for path in sys.argv[1:]))
