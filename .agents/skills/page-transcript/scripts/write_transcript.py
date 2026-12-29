#!/usr/bin/env python3
"""
write_transcript.py -- Save a page's audio transcript and wire it into the .adoc.

Replicates RCB's transcript feature (create_transcript_all /
create_transcript_adoc / update_adocs_for_audio in RCB/rcb_quickcourse.py),
reusing RCB's exact file-naming conventions:

  For a content page   modules/<module>/pages/<stem>.adoc
    transcript file  = modules/<module>/images/<stem>.txt
    adoc attribute   = :page-transcript-src: <stem>.txt   (inserted after the
                                                            '= Title' line)

The page-transcript skill generates the narration text (using the big transcript
prompt); this script performs the deterministic parts:

  * Resolve the images/ path and transcript filename from the page path.
  * Write the transcript .txt.
  * Idempotently insert :page-transcript-src: (and optionally :page-audio-src:)
    into the page's AsciiDoc header.
  * Optionally delete a now-stale audio file so it is regenerated later
    (RCB deletes the .wav when a transcript is re-created).

Usage:
    # List every content page and whether it already has a transcript / attr
    python3 write_transcript.py --repo . --list

    # Write a transcript for a topic page
    python3 write_transcript.py --repo . \
        --section <section-slug> --page <topic-slug> --transcript-file t.txt

    # Write a transcript for any page by path (e.g. a section index / ROOT)
    cat t.txt | python3 write_transcript.py --repo . \
        --adoc modules/<module>/pages/index.adoc --transcript-file -

Options:
    --with-audio-attr     also insert :page-audio-src: <stem>.wav
    --delete-stale-audio  delete existing <stem>.wav/.mp3 (regenerate later)
    --skip-existing       do nothing if the transcript .txt already exists
    --dry-run             show what would happen without writing

Shared logic lives in ../../course-layout/scripts/quickcourse_lib.py.
"""
import argparse
import sys
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2] / "course-layout" / "scripts"
sys.path.insert(0, str(_SHARED))
import quickcourse_lib as q  # noqa: E402


def _resolve_adoc(repo: Path, args) -> Path:
    if args.adoc:
        p = Path(args.adoc)
        return p if p.is_absolute() else (repo / p)
    if args.section and args.page:
        # topic_page_path also resolves 'index' -> the section landing page.
        return q.topic_page_path(repo, args.section, args.page)
    raise SystemExit("ERROR: specify either --adoc PATH or --section SLUG --page SLUG.")


def _do_list(repo: Path) -> int:
    pages = q.list_content_pages(repo)
    if not pages:
        print("No content pages found (is this a scaffolded QuickCourse repo?).")
        return 1
    print(f"Content pages under {q.modules_dir(repo)}:\n")
    for adoc in pages:
        rel = adoc.relative_to(repo)
        tpath = q.transcript_path_for_page(adoc)
        has_txt = tpath.is_file()
        content = adoc.read_text(encoding="utf-8") if adoc.exists() else ""
        has_attr = q.transcript_attr_line(adoc) in content
        flags = []
        flags.append("txt" if has_txt else "NO-txt")
        flags.append("attr" if has_attr else "NO-attr")
        print(f"  [{' '.join(flags):14}] {rel}")
    print("\nTranscript files live in each module's images/ dir as <stem>.txt.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Save a page transcript and wire it into the .adoc.")
    ap.add_argument("--repo", default=".", help="Course repository root (default: cwd).")
    ap.add_argument("--adoc", help="Path to the page .adoc (relative to repo or absolute).")
    ap.add_argument("--section", help="Section slug (alternative to --adoc).")
    ap.add_argument("--page", help="Page slug, e.g. a topic slug or 'index' (with --section).")
    ap.add_argument("--transcript-file", help="File with the transcript text, or '-' for stdin.")
    ap.add_argument("--with-audio-attr", action="store_true",
                    help="Also insert :page-audio-src: <stem>.wav into the page.")
    ap.add_argument("--delete-stale-audio", action="store_true",
                    help="Delete existing <stem>.wav/.mp3 so audio is regenerated (RCB behavior).")
    ap.add_argument("--skip-existing", action="store_true",
                    help="Do nothing if the transcript .txt already exists.")
    ap.add_argument("--list", action="store_true", help="List content pages and exit.")
    ap.add_argument("--dry-run", action="store_true", help="Show actions without writing.")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    if not (repo / "antora.yml").exists():
        print(f"ERROR: {repo} does not look like a QuickCourse repo (no antora.yml).")
        return 2

    if args.list:
        return _do_list(repo)

    adoc = _resolve_adoc(repo, args)
    if not adoc.exists():
        print(f"ERROR: page not found: {adoc}")
        return 1
    if adoc.name == "nav.adoc":
        print("ERROR: nav.adoc is not a content page (RCB skips it).")
        return 1

    tpath = q.transcript_path_for_page(adoc)
    if args.skip_existing and tpath.is_file():
        print(f"SKIP: transcript already exists: {tpath}")
        return 0

    if not args.transcript_file:
        print("ERROR: --transcript-file is required (or '-' for stdin).")
        return 2
    text = sys.stdin.read() if args.transcript_file == "-" else Path(args.transcript_file).read_text(encoding="utf-8")
    text = text.rstrip("\n") + "\n"

    # 1) write the transcript .txt into the module's images/ dir
    actions = []
    if not args.dry_run:
        tpath.parent.mkdir(parents=True, exist_ok=True)
        tpath.write_text(text, encoding="utf-8")
    actions.append(f"write   {tpath}")

    # 2) delete stale audio so it is regenerated (RCB create_transcript_all)
    if args.delete_stale_audio:
        for ext in (".wav", ".mp3"):
            ap_path = q.audio_path_for_page(adoc, ext)
            if ap_path.is_file():
                if not args.dry_run:
                    ap_path.unlink()
                actions.append(f"delete  {ap_path} (stale audio)")

    # 3) insert the attribute(s) into the .adoc header (idempotent)
    attrs = [q.transcript_attr_line(adoc)]
    if args.with_audio_attr:
        attrs.append(q.audio_attr_line(adoc))
    changed = q.ensure_page_attributes(adoc, attrs, dry_run=args.dry_run)
    actions.append((f"update  {adoc} ({', '.join(attrs)})") if changed
                   else f"keep    {adoc} (attributes already present)")

    header = "DRY RUN -- no files changed" if args.dry_run else "Done"
    print(f"{header}:")
    for a in actions:
        print(f"  {a}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
