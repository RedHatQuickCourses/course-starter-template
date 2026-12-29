#!/usr/bin/env python3
"""
write_page_content.py -- Write detailed training content into a topic page.

The page-content skill generates the AsciiDoc body; this script writes it into
the correct QuickCourse location:

    modules/<section-slug>/pages/<topic-slug>.adoc

It preserves the page H1 title and any ':page-*:' attribute lines already
present (audio/transcript/lab attributes), replacing only the body.

Usage:
    python3 write_page_content.py --repo . --section <section-slug> \
        --page <topic-slug> --content-file content.adoc
    cat content.adoc | python3 write_page_content.py --repo . \
        --section <section-slug> --page <topic-slug> --content-file -

Use --list to print sections/pages discovered from antora.yml, and --dry-run
to preview the file content without writing.

Shared logic lives in ../../course-layout/scripts/quickcourse_lib.py.
"""
import argparse
import sys
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2] / "course-layout" / "scripts"
sys.path.insert(0, str(_SHARED))
import quickcourse_lib as q  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Write QuickCourse detailed page content.")
    ap.add_argument("--repo", default=".", help="Course repository root (default: cwd).")
    ap.add_argument("--section", help="Parent section slug (module dir under modules/).")
    ap.add_argument("--page", help="Topic page slug (filename without .adoc).")
    ap.add_argument("--content-file", help="File with the AsciiDoc body, or '-' for stdin.")
    ap.add_argument("--title", default=None,
                    help="Override the page H1 title (default: keep existing/outline title).")
    ap.add_argument("--list", action="store_true", help="List sections/pages and exit.")
    ap.add_argument("--dry-run", action="store_true", help="Print result without writing.")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    structure = q.read_structure(repo)

    if args.list:
        print(f"Course: {structure.course_title}\n")
        for s in structure.sections:
            print(f"  == {s.title}  (section: {s.slug})")
            for t in s.topics:
                page = q.topic_page_path(repo, s.slug, t.slug)
                has = q._has_real_content(page)
                flag = "content present" if has else "EMPTY (needs content)"
                print(f"       - {t.slug:28} {t.title:36} [{flag}]")
        return 0

    if not (args.section and args.page):
        print("ERROR: --section and --page are required (use --list to see them).")
        return 2

    known = {s.slug: s for s in structure.sections}
    if args.section not in known:
        print(f"ERROR: section '{args.section}' not found. Available: "
              f"{', '.join(known) or '(none)'}")
        return 1

    section = known[args.section]
    topic_titles = {t.slug: t.title for t in section.topics}
    if args.page not in topic_titles:
        print(f"ERROR: page '{args.page}' not found in section '{args.section}'. "
              f"Available: {', '.join(topic_titles) or '(none)'}")
        return 1

    if not args.content_file:
        print("ERROR: --content-file is required.")
        return 2

    body = sys.stdin.read() if args.content_file == "-" else Path(args.content_file).read_text(encoding="utf-8")
    title = args.title or topic_titles[args.page]

    page = q.topic_page_path(repo, args.section, args.page)
    content = q.write_adoc_page(page, title, body, preserve_attrs=True, dry_run=args.dry_run)

    if args.dry_run:
        print(f"--- DRY RUN: {page} ---")
        print(content)
    else:
        print(f"Wrote page content: {page}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
