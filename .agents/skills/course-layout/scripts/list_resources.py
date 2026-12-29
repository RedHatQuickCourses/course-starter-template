#!/usr/bin/env python3
"""
list_resources.py -- Inventory .development_resources/ and check links.txt URLs.

All three QuickCourse skills (course-layout, section-summary, page-content)
use the files and links in `.development_resources/` as their PRIMARY
reference material (this replaces RCB's LLM+RAG retrieval pipeline).

This helper does the deterministic part:

  * Lists every reference file, grouped by type (pdf / docx / md / adoc / txt /
    pptx / other), so the agent knows what exists and can read the relevant
    ones natively.
  * Reads links.txt (one URL per line; blank lines and '#' comments ignored)
    and checks each URL's accessibility with an HTTP request.

It does NOT try to extract text from binary formats (PDF/DOCX/PPTX) -- the
calling agent reads those directly with its own file-reading capability.

Usage:
    python3 list_resources.py --dir /path/to/.development_resources
    python3 list_resources.py --dir . --json
    python3 list_resources.py --dir . --no-check-urls

Exit code is always 0 unless the resources dir is missing (2). Inaccessible
URLs are reported, not fatal -- the agent must simply not fabricate content
from them.
"""
import argparse
import json
import sys
from pathlib import Path

TEXT_EXT = {".md", ".markdown", ".adoc", ".asciidoc", ".txt", ".rst", ".csv"}
DOC_EXT = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".odt", ".rtf", ".html", ".htm"}


def categorize(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return "text"      # agent can read directly as plain text
    if ext in DOC_EXT:
        return "document"  # agent reads natively (PDF/DOCX/etc.)
    return "other"


def check_url(url: str, timeout: float = 10.0):
    try:
        import requests  # type: ignore
    except Exception:
        return ("unknown", "python 'requests' not installed; verify manually")
    try:
        # Do not leak any user/project identity in the User-Agent.
        headers = {"User-Agent": "quickcourse-skill-linkcheck/1.0"}
        resp = requests.get(url, headers=headers, timeout=timeout,
                            allow_redirects=True, stream=True)
        code = resp.status_code
        resp.close()
        if 200 <= code < 400:
            return ("ok", f"HTTP {code}")
        return ("inaccessible", f"HTTP {code}")
    except Exception as exc:  # noqa: BLE001
        return ("inaccessible", f"{type(exc).__name__}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Inventory QuickCourse reference resources.")
    ap.add_argument("--dir", default=".development_resources",
                    help="Path to the .development_resources directory.")
    ap.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    ap.add_argument("--no-check-urls", action="store_true",
                    help="Skip HTTP accessibility checks for links.txt URLs.")
    args = ap.parse_args()

    root = Path(args.dir)
    if not root.is_dir():
        print(f"ERROR: resources directory not found: {root}")
        print("Create it and add reference material (PDF/MD/ADOC/DOCX/TXT) "
              "and an optional links.txt before generating content.")
        return 2

    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root)
            if p.name == "links.txt":
                continue
            # skip skill-config files, not reference material
            if rel.parts and rel.parts[0] == "prompt-overrides":
                continue
            if str(rel) == "README.md":
                continue
            # skip hidden housekeeping files
            if any(part.startswith(".") for part in rel.parts):
                continue
            files.append({
                "path": str(p),
                "relative": str(p.relative_to(root)),
                "type": categorize(p),
                "size_bytes": p.stat().st_size,
            })

    links_file = root / "links.txt"
    links = []
    if links_file.exists():
        for raw in links_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            entry = {"url": line, "status": "unchecked", "detail": ""}
            if not args.no_check_urls:
                status, detail = check_url(line)
                entry["status"] = status
                entry["detail"] = detail
            links.append(entry)

    result = {"resources_dir": str(root), "files": files, "links": links}

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Reference resources in {root}:\n")
    if not files:
        print("  (no files found)")
    for f in files:
        print(f"  [{f['type']:8}] {f['relative']}  ({f['size_bytes']} bytes)")

    print(f"\nLinks (links.txt): {len(links)} URL(s)")
    for l in links:
        print(f"  [{l['status']:12}] {l['url']}  {l['detail']}")
    if any(l["status"] == "inaccessible" for l in links):
        print("\nNOTE: inaccessible URLs must NOT be used as a source. "
              "Inform the user; do not fabricate their content.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
