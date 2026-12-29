---
name: page-transcript
context: fork
agent: general-purpose
model: haiku
background: false
description: >-
  Generate a narration-ready audio transcript for each QuickCourse page and wire
  it into the page's AsciiDoc file. Use after pages have content (from the
  page-content skill) when the user wants voiceover/TTS transcripts produced and
  referenced via :page-transcript-src:. Replicates RCB's transcript feature and
  its images/<stem>.txt naming convention. Optional step after
  course-layout -> section-summary -> page-content.
---

# page-transcript

Generate a professional, narration-ready **audio transcript** for each training
page and store it using QuickCourse conventions: the transcript text is saved in
the page's module `images/` directory as `<page-stem>.txt`, and the page's
AsciiDoc header gains `:page-transcript-src: <page-stem>.txt`.

This replicates the Rapid Course Builder (RCB) transcript feature —
`create_transcript_all()`, `create_transcript_adoc()`, and
`update_adocs_for_audio()` in `RCB/rcb_quickcourse.py`, with the
`init_transcript_prompts()` prompt from `RCB/rcb_init.py` — but without the
Streamlit app, TTS engines, or any LLM runtime. You (the agent) produce the
transcript text; the script handles the file naming, placement, and `.adoc`
wiring.

## File-naming convention (reused from RCB)

For a content page `modules/<module>/pages/<stem>.adoc`:

| Artifact | Location |
|----------|----------|
| Transcript | `modules/<module>/images/<stem>.txt` |
| AsciiDoc attribute | `:page-transcript-src: <stem>.txt` (after the `= Title` line) |
| (Future) audio | `modules/<module>/images/<stem>.wav` → `:page-audio-src: <stem>.wav` |

The path is computed exactly as RCB does (`page.parent.parent / "images"`). The
attribute value is the filename only — Antora resolves it against the module's
`images/` directory (matches the template's `modules/chapter1/pages/section1.adoc`).

## Model routing / execution mode

Runs as a **forked subagent on Haiku** (`context: fork`, `model: haiku`) — it
transforms existing page content into narration, a mechanical, well-bounded task
that is a safe, low-risk cost win on a fast model. It executes with a fresh,
self-contained context (no chat history), discovering pages from the repo and
returning a summary of what it wrote. It is designed to transcribe the **entire
course content** in one run. If a page lacks real content, report it in the final
summary instead of blocking. Per-run override: invoke with a different model via
the Agent tool `model` parameter.

## When to use
- After **page-content** (and section summaries) exist, to generate transcripts
  for narration/TTS.
- The user asks for a transcript for a specific page or the whole course.

## Required context (prerequisites)
A scaffolded QuickCourse repo with page content. Discover pages and their
transcript status:

```
python3 .agents/skills/page-transcript/scripts/write_transcript.py --repo . --list
```

Each page is flagged `txt`/`NO-txt` (transcript file present?) and `attr`/`NO-attr`
(`:page-transcript-src:` present?). RCB generates a transcript for **every**
content page (section landing pages, topic pages, ROOT/LABENV/appendix) and skips
`nav.adoc` — this skill follows the same scope. Generate transcripts only for
pages that already have real content; a page still showing `FIXME` placeholders
should get its content from **page-content** first.

## Workflow

### Step 1 — Prompt customization (optional)
The generation instructions are in `prompts/create_transcript.md` (a faithful
port of RCB's transcript prompt). RCB always used the default here; for
consistency with the other skills you may inject
`.development_resources/prompt-overrides/page-transcript.md` into the
`{{USER_CUSTOMIZATION}}` slot. Customization must not override the output rules
(plain narration text only, no AsciiDoc markup, preserve warnings/order/identifiers).

### Step 2 — Generate the transcript for each page
For each target page:
1. Read the page `.adoc` content.
2. Produce a narration-ready transcript following `prompts/create_transcript.md`:
   spoken style, headings/bullets/procedures converted to natural narration,
   warnings and step order preserved, AsciiDoc markup never read aloud, output
   in the page's source language. Output **plain text only** (no markup, no code
   fence).
3. Save it to a temp file (e.g. `/tmp/transcript.txt`).

### Step 3 — Save and wire it into the page
```
# by section/page slug
python3 .agents/skills/page-transcript/scripts/write_transcript.py \
    --repo . --section <section-slug> --page <topic-slug> --transcript-file /tmp/transcript.txt

# or by page path (e.g. a section index page)
python3 .agents/skills/page-transcript/scripts/write_transcript.py \
    --repo . --adoc modules/<module>/pages/index.adoc --transcript-file /tmp/transcript.txt
```
The script writes `modules/<module>/images/<stem>.txt` and idempotently inserts
`:page-transcript-src:` after the page's `= Title` line. Use `--dry-run` to
preview.

Useful flags (RCB parity):
- `--skip-existing` — don't regenerate if the `.txt` already exists (RCB skips
  existing transcripts).
- `--delete-stale-audio` — when re-creating a transcript, delete the existing
  `<stem>.wav`/`.mp3` so audio is regenerated later (RCB does this).
- `--with-audio-attr` — also add `:page-audio-src: <stem>.wav` (only when you
  intend to produce audio; the `.wav` itself is out of scope for this skill).

## Output
- `modules/<module>/images/<stem>.txt` for each processed page.
- `:page-transcript-src: <stem>.txt` added to each corresponding page `.adoc`
  (existing `:page-*:` attributes preserved).

## Scope & limitations
- Produces the **transcript text** and the `.adoc` wiring. It does **not** run
  TTS (PiperTTS/GeminiTTS) to produce `.wav`/`.mp3` — that part of RCB depends on
  external TTS engines and is out of scope for this skill.
- RCB's JSON-timestamp transcript variant is not generated (RCB itself left it
  "to be implemented"); `.txt` is produced, matching RCB's current behavior.

## Independent use
Runs on its own against any QuickCourse repo with page content (uses `--list` to
discover pages). If a page lacks real content, ask for **page-content** to run
first rather than transcribing placeholders.

## Scripts
- `scripts/write_transcript.py` — list pages / save a transcript + wire the
  attribute. Imports the shared `../../course-layout/scripts/quickcourse_lib.py`
  (functions: `transcript_path_for_page`, `audio_path_for_page`,
  `transcript_attr_line`, `ensure_page_attributes`, `list_content_pages`).

Dependencies: Python 3 standard library (PyYAML optional for antora.yml). No
Streamlit/TTS/LLM runtime.
