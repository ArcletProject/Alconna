"""Regression for issue #109: README example table links must exist on disk."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"\[([^\]]+)\]\(\./example/([^)]+)\)")


def _readme_example_targets() -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    for name in ("README.md", "README-EN.md"):
        path = ROOT / name
        if not path.exists():
            continue
        for match in LINK_RE.finditer(path.read_text(encoding="utf-8")):
            targets.append((name, match.group(2)))
    return targets


def test_readme_example_links_point_to_existing_files():
    missing = []
    for readme, rel in _readme_example_targets():
        if not (ROOT / "example" / rel).is_file():
            missing.append(f"{readme} -> example/{rel}")
    assert not missing, "broken README example links: " + ", ".join(missing)
