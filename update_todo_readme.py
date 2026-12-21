#!/usr/bin/env python3
"""Synchronize README TODO entries for files changed between main and dev.

The README TODO section is the baseline.  This script intentionally leaves
all entries outside the main-to-dev changed files untouched, even if a full
repository scan reveals pre-existing omissions or discrepancies.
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


def render_entry(path: str, line_no: int, text: str) -> str:
    return f"- [ ] **{path}:{line_no}** - {text}"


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
    entries: list[tuple[str, int, str, str]] = []
    for line in lines[start + 1:end]:
        if not line.strip():
            continue
        match = ENTRY_RE.match(line)
        if not match:
            raise SystemExit(f"Unrecognized TODO list line: {line!r}")
        path, line_no, text = match.groups()
        entries.append((path, int(line_no), text, line))
    return entries


def build_updated_entries(old_entries, scanned_entries):
    kept = [
        (path, line_no, text, raw)
        for path, line_no, text, raw in old_entries
        if path not in CHANGED_FILES
    ]
    changed = [
        (path, line_no, text, render_entry(path, line_no, text))
        for path, line_no, text in scanned_entries
        if path in CHANGED_FILES
    ]
    combined = kept + changed
    combined.sort(key=lambda item: (item[0], item[1]))
    return combined


def update_readme(readme: str, updated_entries) -> str:
    lines, start, end = split_readme(readme)
    new_section = [TITLE, "", *(raw for _, _, _, raw in updated_entries), ""]
    updated = lines[:start] + new_section + lines[end:]
    return "\n".join(updated) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="Write the updated README.md")
    args = parser.parse_args()

    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    lines, start, end = split_readme(readme)
    old_entries = parse_existing(lines, start, end)
    scanned_entries = scan_todos()
    updated_entries = build_updated_entries(old_entries, scanned_entries)

    old_rendered = [raw for *_, raw in old_entries]
    new_rendered = [raw for *_, raw in updated_entries]

    print(f"Old TODO entries: {len(old_entries)}")
    print(f"Updated TODO entries: {len(updated_entries)}")
    print("Changed-file scanned entries:")
    for path, line_no, text, _ in updated_entries:
        if path in CHANGED_FILES:
            print(f"{path}:{line_no} - {text}")

    diff = list(
        difflib.unified_diff(
            old_rendered,
            new_rendered,
            fromfile="README.md (old TODO section)",
            tofile="README.md (main-to-dev TODO updates)",
            lineterm="",
            n=2,
        )
    )
    print("\n" + "\n".join(diff))

    # Guard against accidentally modifying any unrelated README entry.
    old_outside = [item for item in old_entries if item[0] not in CHANGED_FILES]
    new_outside = [item for item in updated_entries if item[0] not in CHANGED_FILES]
    if old_outside != new_outside:
        print("\nERROR: Unrelated TODO entries changed.", file=sys.stderr)
        raise SystemExit(1)

    if args.write:
        readme_path.write_text(update_readme(readme, updated_entries), encoding="utf-8")
        print("\nREADME.md updated.")
    else:
        print("\nDry run only; README.md not modified.")


if __name__ == "__main__":
    main()
