#!/usr/bin/env python3
"""
apply_outline.py -- Scaffold the QuickCourse Antora tree from an approved outline.

Given an APPROVED course outline (see validate_outline.py for the format),
this script:

  * Creates one module directory per '==' section: modules/<section-slug>/
  * Writes modules/<section-slug>/nav.adoc wiring index.adoc + each topic page
  * Creates modules/<section-slug>/pages/index.adoc (section-summary placeholder)
  * Creates modules/<section-slug>/pages/<topic-slug>.adoc (page-content stubs)
  * Rewrites antora.yml 'name'/'title'/'nav' preserving ROOT, LABENV, appendix
  * Optionally removes the starter template's placeholder chapter modules

It NEVER overwrites section-summary or page-content that already has real
content (unless --overwrite-stubs is given), so it is safe to re-run.

Usage:
    python3 apply_outline.py OUTLINE.adoc --repo /path/to/course-repo
    python3 apply_outline.py OUTLINE.adoc --repo . --dry-run
    python3 apply_outline.py OUTLINE.adoc --repo . --name my-course-repo

Only the Python standard library + PyYAML (optional) are required.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quickcourse_lib as q  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Scaffold a QuickCourse from an approved outline.")
    ap.add_argument("outline", help="Path to approved outline file, or '-' for stdin.")
    ap.add_argument("--repo", default=".", help="Course repository root (default: cwd).")
    ap.add_argument("--name", default=None,
                    help="antora.yml component name (default: keep existing value).")
    ap.add_argument("--version", default=None,
                    help="antora.yml version (default: keep existing value).")
    ap.add_argument("--keep-starter-chapters", action="store_true",
                    help="Do NOT remove the template's placeholder chapter1/2/3 modules.")
    ap.add_argument("--overwrite-stubs", action="store_true",
                    help="Overwrite existing section/page content with fresh placeholders.")
    ap.add_argument("--dry-run", action="store_true",
                    help="Print planned actions without touching the filesystem.")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    if not (repo / "antora.yml").exists():
        print(f"ERROR: {repo} does not look like a QuickCourse repo (no antora.yml).")
        return 2

    text = sys.stdin.read() if args.outline == "-" else Path(args.outline).read_text(encoding="utf-8")

    try:
        outline = q.parse_outline(text)
    except q.OutlineError as exc:
        print(f"ERROR parsing outline: {exc}")
        return 1

    problems = q.validate_outline(outline)
    if problems:
        print("ERROR: outline failed validation:")
        for p in problems:
            print(f"  - {p}")
        return 1

    actions = q.scaffold_course(
        repo=repo,
        outline=outline,
        remove_starter=not args.keep_starter_chapters,
        overwrite_stubs=args.overwrite_stubs,
        dry_run=args.dry_run,
        name=args.name,
        version=args.version,
    )

    header = "DRY RUN -- no files changed" if args.dry_run else "Applied"
    print(f"{header}: {outline.course_title} ({len(outline.sections)} sections)\n")
    for a in actions:
        print(f"  {a}")

    if not args.dry_run:
        print("\nNext steps:")
        print("  1. Update modules/ROOT/pages/index.adoc (course home: description, "
              "objectives, prerequisites).")
        print("  2. Run the 'section-summary' skill for each section.")
        print("  3. Run the 'page-content' skill for each topic page.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
