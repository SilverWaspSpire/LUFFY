#!/usr/bin/env python3
"""Synchronize the README TODO section with TODO comments in Python files.

This script is intended for a one-off README update. It scans all .py files,
uses the existing README TODO section as the format baseline, and reports the
difference. With --write it updates README.md in place.
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TITLE = "### 📝 Complete TODO List"
SELF_PATH = "update_todo_readme.py"
EXCLUDED_DIRS = {".git", "__pycache__", ".venv", "venv"}
CHANGED_FILES = {
    "luffy/deepscaler/utils.py",
    "luffy/verl/verl/protocol.py",
}

# TODO(author): text and TODO: text are both supported.  The optional colon
# immediately after TODO is removed, while an author parenthesis is retained.
TODO_RE = re.compile(r"#\s*TODO\b(.*)")
ENTRY_RE = re.compile(r"^- \[ \] \*\*(.+?):(\d+)\*\* - (.*)$")


def scan_todos() -> list[tuple[str, int, str]]:
    entries: list[tuple[str, int, str]] = []
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if rel == SELF_PATH or any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for line_no, line in enumerate(lines, start=1):
            match = TODO_RE.search(line)
            if not match:
                continue
            text = match.group(1).strip()
            text = re.sub(r"^:\s*", "", text).strip()
            entries.append((rel, line_no, text))
    entries.sort(key=lambda item: (item[0], item[1]))
    return entries


def render_entries(entries: list[tuple[str, int, str]]) -> list[str]:
    return [f"- [ ] **{path}:{line_no}** - {text}" for path, line_no, text in entries]


def split_readme(readme: str):
    lines = readme.splitlines()
    title_indices = [i for i, line in enumerate(lines) if line.strip() == TITLE]
    if len(title_indices) != 1:
        raise SystemExit(f"Expected exactly one TODO title, found {len(title_indices)}")
    start = title_indices[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )
    return lines, start, end


def parse_existing(lines: list[str], start: int, end: int):
    old: list[tuple[str, int, str]] = []
    old_rendered: list[str] = []
    for line in lines[start:end]:
        match = ENTRY_RE.match(line)
        if match:
            path, line_no, text = match.groups()
            old.append((path, int(line_no), text))
            old_rendered.append(line)
    return old, old_rendered


def update_readme(readme: str, entries: list[tuple[str, int, str]]) -> str:
    lines, start, end = split_readme(readme)
    new_section = [TITLE, "", *render_entries(entries), ""]
    updated = lines[:start] + new_section + lines[end:]
    return "\n".join(updated) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="Write the updated README.md")
    args = parser.parse_args()

    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    lines, start, end = split_readme(readme)
    old, old_rendered = parse_existing(lines, start, end)
    new = scan_todos()
    new_rendered = render_entries(new)

    print(f"Old TODO entries: {len(old)}")
    print(f"New TODO entries: {len(new)}")

    diff = list(
        difflib.unified_diff(
            old_rendered,
            new_rendered,
            fromfile="README.md (old TODO section)",
            tofile="README.md (scanned TODOs)",
            lineterm="",
            n=2,
        )
    )
    print("\n".join(diff))

    old_outside = [item for item in old if item[0] not in CHANGED_FILES]
    new_outside = [item for item in new if item[0] not in CHANGED_FILES]
    if old_outside != new_outside:
        print("\nERROR: Unexpected TODO changes outside main-to-dev changed files:", file=sys.stderr)
        outside_diff = list(
            difflib.unified_diff(
                [f"{p}:{n} {t}" for p, n, t in old_outside],
                [f"{p}:{n} {t}" for p, n, t in new_outside],
                fromfile="old",
                tofile="new",
                lineterm="",
            )
        )
        print("\n".join(outside_diff), file=sys.stderr)
        raise SystemExit(1)

    print("\nChanged-file TODOs after synchronization:")
    for path, line_no, text in new:
        if path in CHANGED_FILES:
            print(f"{path}:{line_no} - {text}")

    if args.write:
        updated = update_readme(readme, new)
        readme_path.write_text(updated, encoding="utf-8")
        print("\nREADME.md updated.")
    else:
        print("\nDry run only; README.md not modified.")


if __name__ == "__main__":
    main()
