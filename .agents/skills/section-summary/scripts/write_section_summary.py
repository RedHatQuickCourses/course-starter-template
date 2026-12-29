#!/usr/bin/env python3
"""
write_section_summary.py -- Write a section summary into a section's landing page.

The section-summary skill generates the prose; this script performs the
deterministic write into the correct QuickCourse location:

    modules/<section-slug>/pages/index.adoc

It preserves the section's H1 title and any ':page-*:' attribute lines already
present, replacing only the body with the provided summary. This keeps the
file compatible with the course-starter-template conventions and with any
audio/transcript attributes added later.

Usage:
    python3 write_section_summary.py --repo . --section <section-slug> \
        --summary-file summary.adoc
    echo "<summary text>" | python3 write_section_summary.py --repo . \
        --section <section-slug> --summary-file -

Use --list to print the sections discovered from antora.yml, and --dry-run to
preview the file content without writing.

Shared logic lives in ../../course-layout/scripts/quickcourse_lib.py.
"""
import argparse
import sys
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2] / "course-layout" / "scripts"
sys.path.insert(0, str(_SHARED))
import quickcourse_lib as q  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Write a QuickCourse section summary.")
    ap.add_argument("--repo", default=".", help="Course repository root (default: cwd).")
    ap.add_argument("--section", help="Section slug (module dir name under modules/).")
    ap.add_argument("--summary-file", help="File with the summary AsciiDoc body, or '-' for stdin.")
    ap.add_argument("--title", default=None,
                    help="Override the section H1 title (default: keep existing/outline title).")
    ap.add_argument("--list", action="store_true", help="List sections and exit.")
    ap.add_argument("--dry-run", action="store_true", help="Print result without writing.")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    structure = q.read_structure(repo)

    if args.list:
        print(f"Course: {structure.course_title}\n")
        for s in structure.sections:
            idx = q.section_index_path(repo, s.slug)
            has = q._has_real_content(idx)
            flag = "summary present" if has else "EMPTY (needs summary)"
            print(f"  {s.slug:30} {s.title:40} [{flag}]")
            for t in s.topics:
                print(f"      - {t.slug}  ({t.title})")
        return 0

    if not args.section:
        print("ERROR: --section is required (use --list to see available sections).")
        return 2

    known = {s.slug: s for s in structure.sections}
    if args.section not in known:
        print(f"ERROR: section '{args.section}' not found. Available: "
              f"{', '.join(known) or '(none)'}")
        return 1

    section = known[args.section]
    if not args.summary_file:
        print("ERROR: --summary-file is required.")
        return 2

    body = sys.stdin.read() if args.summary_file == "-" else Path(args.summary_file).read_text(encoding="utf-8")
    title = args.title or section.title

    idx = q.section_index_path(repo, args.section)
    content = q.write_adoc_page(idx, title, body, preserve_attrs=True, dry_run=args.dry_run)

    if args.dry_run:
        print(f"--- DRY RUN: {idx} ---")
        print(content)
    else:
        print(f"Wrote section summary: {idx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
