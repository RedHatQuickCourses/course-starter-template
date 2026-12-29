#!/usr/bin/env python3
"""
validate_outline.py -- Parse and validate a QuickCourse course outline.

Usage:
    python3 validate_outline.py OUTLINE.adoc
    cat OUTLINE.adoc | python3 validate_outline.py -

Exit code 0 = valid, 1 = invalid. Prints a normalized view of the parsed
course (title, sections, topics, and the slugs that will become module
directories and page filenames) so the structure can be reviewed before
scaffolding.

Run with `python3 -I` when the outline file originates from untrusted input.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quickcourse_lib as q  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate a QuickCourse outline.")
    ap.add_argument("outline", help="Path to outline file, or '-' for stdin.")
    args = ap.parse_args()

    text = sys.stdin.read() if args.outline == "-" else Path(args.outline).read_text(encoding="utf-8")

    try:
        outline = q.parse_outline(text)
    except q.OutlineError as exc:
        print(f"INVALID: {exc}")
        return 1

    problems = q.validate_outline(outline)

    print(f"Course title : {outline.course_title}")
    print(f"Sections     : {len(outline.sections)}")
    for section in outline.sections:
        print(f"\n== {section.title}   -> modules/{section.slug}/")
        print(f"   pages/index.adoc  (section summary)")
        for topic in section.topics:
            print(f"   - {topic.title}   -> pages/{topic.slug}.adoc")

    if problems:
        print("\nVALIDATION FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1

    print("\nVALID: outline is well-formed and ready to scaffold.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
