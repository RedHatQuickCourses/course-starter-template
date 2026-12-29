# .development_resources

This directory holds the **reference material** the QuickCourse Agent Skills use
as their primary source when drafting training content. It replaces the LLM+RAG
retrieval pipeline used by the original Rapid Course Builder (RCB): instead of a
vector store, the agent reads these files and links directly.

All three skills — `course-layout`, `section-summary`, and `page-content` —
consult this directory when:

- Curating training objectives / the course outline
- Drafting section summaries
- Drafting detailed page content

## What to put here

Drop in any of the following (select material relevant to your course):

- PDF documents (`.pdf`)
- Markdown files (`.md`)
- AsciiDoc files (`.adoc`)
- Word documents (`.docx`)
- Plain text (`.txt`)
- Other suitable document formats (`.pptx`, `.html`, `.csv`, …)
- `links.txt` — one reference URL per line (blank lines and `#` comments ignored)

## How the skills use it

1. They first inventory this directory and check `links.txt` URLs:
   ```
   python3 ../.agents/skills/course-layout/scripts/list_resources.py --dir .
   ```
2. They read the files relevant to the current topic (not every file is relevant
   to every course — resources are selected by topic/objectives).
3. URLs are checked for accessibility **before** use. If a link is inaccessible,
   the agent tells you and does **not** fabricate its content.

## prompt-overrides/

Optional per-skill prompt customization (preserves RCB's "customize prompts"
capability). See `prompt-overrides/README.md`.
