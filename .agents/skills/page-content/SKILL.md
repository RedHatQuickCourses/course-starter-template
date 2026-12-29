---
name: page-content
context: fork
agent: general-purpose
model: sonnet
background: false
description: >-
  Generate detailed training content for individual QuickCourse pages and write
  it to the topic page files (modules/<section>/pages/<topic>.adoc). Use after a
  course outline is approved/scaffolded (course-layout) and, ideally, section
  summaries exist (section-summary), when the user wants full AsciiDoc page
  content written for topics. Final skill in the
  course-layout -> section-summary -> page-content workflow.
---

# page-content

Generate detailed, technically accurate training content for individual course
**pages** (topics) and write it to `modules/<section-slug>/pages/<topic-slug>.adoc`
following QuickCourse AsciiDoc conventions.

Adapted from RCB's `detailed_content` prompts in `init_quickcourse_prompts()`
(`RCB/rcb_init.py`) and the page creation in `read_chapter_list`
(`RCB/rcb_quickcourse.py`). RAG retrieval is replaced by reading
`.development_resources/`.

## Model routing / execution mode

Runs as a **forked subagent on Sonnet** (`context: fork`, `model: sonnet`): a
fresh, self-contained context with no chat history that returns a summary of what
it wrote. This is why the skill reconstructs the course structure from
`antora.yml` + `nav.adoc`, reads the parent section summary, and reads reference
material from `.development_resources/` rather than relying on the conversation.
Put any ad-hoc guidance in `.development_resources/prompt-overrides/page-content.md`
(chat-only instructions won't reach the fork). If a prerequisite is missing
(e.g. the course isn't scaffolded), report it in the final summary instead of
blocking. Per-run override: invoke with a different model via the Agent tool
`model` parameter.

## When to use
- After **course-layout** has scaffolded the course (and ideally after
  **section-summary** has written section summaries), to fill in page content.
- The user asks for full content on a specific topic/page.

## Required context (prerequisites)
Discover the approved structure and which pages still need content:

```
python3 .agents/skills/page-content/scripts/write_page_content.py --repo . --list
```

This prints each section, its topic pages, and whether each page already has
content. If it fails or shows no pages, the course has not been scaffolded —
ask the user to run **course-layout** first. Required context per the workflow:
- Approved course outline + full course structure (from `antora.yml` + `nav.adoc`).
- Learning objectives.
- The page's **parent section** and its **section summary**
  (`modules/<section>/pages/index.adoc` — read it; if it is still a FIXME
  placeholder, consider running **section-summary** first for consistency).
- Relevant reference material from `.development_resources/`.

## Workflow

### Step 0 — Resources
```
python3 .agents/skills/course-layout/scripts/list_resources.py --dir .development_resources
```
Read the files/URLs relevant to each page's topic. Skip inaccessible URLs
(inform the user; never fabricate their content).

### Step 1 — Prompt customization (preserve RCB capability)
Default instructions are in `prompts/detailed_content.md`. RCB let users
customize part of the detailed-content prompt; preserve that:

- Check `.development_resources/prompt-overrides/page-content.md`.
- If present, inject its content into the `{{USER_CUSTOMIZATION}}` slot and keep
  it for the whole run.
- Customization may change voice/depth/structure guidance but **must not**
  override QuickCourse structural or file-format requirements (AsciiDoc body
  only, no H1, no code fence, correct file location).

### Step 2 — Generate each page
For each page (iterate in `antora.yml` / nav order):
1. Identify the page topic and its parent section.
2. Consider the complete course structure and objectives.
3. Read the parent section summary for alignment.
4. Use the relevant reference material.
5. Write detailed content following `prompts/detailed_content.md`. Output the
   **AsciiDoc body only** — no `= Topic Title` line (the writer adds it), no code
   fence. Use AsciiDoc source blocks for commands/code, admonitions
   (`NOTE:`/`WARNING:`) where appropriate, and keep pages to a manageable size.

### Step 3 — Write to the correct location
```
python3 .agents/skills/page-content/scripts/write_page_content.py \
    --repo . --section <section-slug> --page <topic-slug> --content-file /tmp/page.adoc
```
Use `--dry-run` to preview. The script writes into
`modules/<section>/pages/<topic>.adoc`, preserving the H1 title and any
`:page-*:` attribute lines already present.

## Output
`modules/<section>/pages/<topic>.adoc` populated with detailed training content
for each topic, in QuickCourse AsciiDoc conventions.

## Consistency rules
The generated content must:
- Cover the assigned topic comprehensively.
- Be technically accurate and grounded in the reference materials.
- Stay consistent with the section summary and course objectives.
- Follow a logical instructional progression.
- Avoid unnecessary repetition of material covered elsewhere in the course.
- Follow QuickCourse AsciiDoc conventions.

## Independent use
Can run on its own against any scaffolded QuickCourse repo (uses `--list`). If
structure or a section summary is missing, request the earlier skills be run, or
ask the user for the missing context rather than assuming it.

## Scripts
- `scripts/write_page_content.py` — list pages / write content to a topic page.
  Imports the shared `../../course-layout/scripts/quickcourse_lib.py`.

Dependencies: Python 3 standard library (PyYAML optional for antora.yml). No
Streamlit/LLM runtime.
