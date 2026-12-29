---
name: section-summary
context: fork
agent: general-purpose
model: sonnet
background: false
description: >-
  Generate concise summaries for QuickCourse course sections and write them to
  each section's landing page (modules/<section>/pages/index.adoc). Use after a
  course outline has been approved and scaffolded (by the course-layout skill),
  when the user wants section introductions/overviews generated or refreshed.
  Second skill in the course-layout -> section-summary -> page-content workflow.
---

# section-summary

Generate a concise summary for each course **section** and write it to the
section's Antora landing page: `modules/<section-slug>/pages/index.adoc`. A good
summary introduces the section, explains its relevance, and gives context for the
topics it covers — **without** duplicating the detailed page content.

Adapted from RCB's `page_summary` prompts in `init_quickcourse_prompts()`
(`RCB/rcb_init.py`) and the section-page creation in `read_chapter_list`
(`RCB/rcb_quickcourse.py`). RAG retrieval is replaced by reading
`.development_resources/`.

## Model routing / execution mode

Runs as a **forked subagent on Sonnet** (`context: fork`, `model: sonnet`): a
fresh, self-contained context with no chat history that returns a summary of what
it wrote. This is why the skill reconstructs the course structure from
`antora.yml` + `nav.adoc` and reads reference material from
`.development_resources/` rather than relying on the conversation. Put any
ad-hoc guidance in `.development_resources/prompt-overrides/section-summary.md`
(chat-only instructions won't reach the fork). If a prerequisite is missing
(e.g. the course isn't scaffolded), report it in the final summary instead of
blocking. Per-run override: invoke with a different model via the Agent tool
`model` parameter.

## When to use
- After **course-layout** has scaffolded the course (sections exist in
  `antora.yml`), to generate or refresh section summaries.
- The user asks for a section overview/introduction.

## Required context (prerequisites)
This skill needs the approved course structure. It reads it back from the repo:

```
python3 .agents/skills/section-summary/scripts/write_section_summary.py --repo . --list
```

This prints the course title, every section (with its topics), and whether each
section already has a summary. If this fails or shows no sections, the course has
not been scaffolded yet — ask the user to run the **course-layout** skill first,
or provide the outline. Required context per the workflow:
- Approved course outline (read from `antora.yml` + `nav.adoc`).
- Learning objectives (the course home page / outline).
- The topics belonging to the section being summarized.
- Relevant reference material from `.development_resources/`.

## Workflow

### Step 0 — Resources
```
python3 .agents/skills/course-layout/scripts/list_resources.py --dir .development_resources
```
Read the files/URLs relevant to each section. Skip inaccessible URLs (inform the
user; never fabricate their content).

### Step 1 — Prompt customization (preserve RCB capability)
The default generation instructions are in `prompts/page_summary.md`. RCB let
users customize part of the summary prompt; preserve that here:

- Check `.development_resources/prompt-overrides/section-summary.md`.
- If present, inject its content into the `{{USER_CUSTOMIZATION}}` slot of the
  prompt and keep it for the whole run.
- Customization may add emphasis/voice/depth guidance but **must not** override
  QuickCourse structural or file-format requirements (AsciiDoc body only, no H1,
  no code fence, correct file location).

### Step 2 — Generate each summary
For each section (iterate in `antora.yml` order):
1. Identify its position and purpose in the overall course.
2. Identify the topics/pages it covers (from `--list`).
3. Consider the relevant learning objectives.
4. Use the relevant reference material.
5. Write a concise summary following `prompts/page_summary.md`. Output the
   **AsciiDoc body only** — do not include the `= Section Title` line (the
   writer script adds it) and do not wrap it in a code fence.

### Step 3 — Write to the correct location
```
python3 .agents/skills/section-summary/scripts/write_section_summary.py \
    --repo . --section <section-slug> --summary-file /tmp/summary.adoc
```
Use `--dry-run` to preview. The script writes the body into
`modules/<section-slug>/pages/index.adoc`, preserving the section's H1 title and
any `:page-*:` attribute lines already present.

## Output
`modules/<section>/pages/index.adoc` populated with the section summary for each
section, in QuickCourse AsciiDoc conventions.

## Consistency rules
- Summaries must reflect the overall course structure and the approved objectives.
- Keep terminology and instructional depth consistent across sections.
- Do not pre-empt the detailed page content; summarize scope and relevance only.

## Independent use
Can run on its own against any scaffolded QuickCourse repo (uses `--list` to
discover structure). If the structure is missing, request that course-layout be
run first, or ask the user for the outline.

## Scripts
- `scripts/write_section_summary.py` — list sections / write a summary to the
  section landing page. Imports the shared
  `../../course-layout/scripts/quickcourse_lib.py`.

Dependencies: Python 3 standard library (PyYAML optional for antora.yml). No
Streamlit/LLM runtime.
