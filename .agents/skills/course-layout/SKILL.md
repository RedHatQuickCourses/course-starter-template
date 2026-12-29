---
name: course-layout
model: opus
description: >-
  Generate and maintain the overall QuickCourse structure (course title,
  sections, and topics) as an Antora course. Use when a user wants to start a
  new training course, derive a course outline from a topic, restructure their
  own objectives into QuickCourse format, or update the course skeleton
  (antora.yml, module directories, nav.adoc, section/page stubs). First skill in
  the course-layout -> section-summary -> page-content workflow.
---

# course-layout

Generate and maintain the overall structure of a QuickCourse training course:
the course title, its sections, and the topics (pages) under each section. This
produces the Antora skeleton (`antora.yml`, module directories, `nav.adoc`,
and placeholder pages) that the **section-summary** and **page-content** skills
later fill in.

This skill is adapted from the Rapid Course Builder (RCB) "Create" workflow:
`RCB/pages/1_QuickCourse.py`, `read_chapter_list`/`generate_antora_yml` in
`RCB/rcb_quickcourse.py`, and the `course_outline` prompt in
`RCB/rcb_init.py`. Unlike RCB it does **not** use an LLM+RAG service — you (the
agent) do the reasoning, and `.development_resources/` replaces RAG retrieval.

## Model routing

Pinned to **Opus** (`model: opus`) — outline design is the reasoning-heavy step
that shapes the whole course. This skill is **interactive** (it requires your
explicit approval of the outline before scaffolding), so it runs in the main
session rather than a background fork. The `model` field takes effect when you
invoke it directly as `/course-layout`; if it is auto-invoked instead, run your
session on Opus so the outline work happens on the intended model.

## When to use

- The user gives a **training topic** and wants a course outline derived.
- The user gives **their own objectives/outline** to be restructured into
  QuickCourse format.
- The user wants to add/remove/rename sections or topics in an existing course.

## Inputs & required context

- A training topic **or** proposed objectives/outline from the user.
- Relevant reference material in `.development_resources/` (see below).
- A QuickCourse repository (contains `antora.yml` and `modules/`). Default to
  the current working directory; if it is not a QuickCourse repo, ask the user
  for the path.

## QuickCourse structure (source of truth: this template)

Each `==` section becomes an Antora **module directory**; each `-` topic becomes
a **page** in that module:

```
= Course Title                  -> antora.yml `title:` + modules/ROOT/pages/index.adoc
== Section A                     -> modules/<slug>/  with pages/index.adoc (summary)
- Topic 1 under section A         -> modules/<slug>/pages/<topic-slug>.adoc
- Topic 2 under section A         -> modules/<slug>/pages/<topic-slug>.adoc
```

- `=` = course heading, `==` = section heading, `-` = topic/page. One topic
  level only.
- Slugs are produced by `slugify()` (ported from RCB `generate_filename`):
  lowercase, special chars removed, spaces → hyphens.
- `modules/<slug>/nav.adoc` wires `* xref:index.adoc[]` + `** xref:<topic>.adoc[]`.
- `antora.yml` `nav:` lists modules in order: `ROOT`, `LABENV`, each section,
  `appendix`. **`ROOT`, `LABENV`, and `appendix` are reserved** — never turn
  them into course sections and never delete them.

## Workflow

### Step 0 — Inspect reference resources
Run the resource inventory and URL check:

```
python3 .agents/skills/course-layout/scripts/list_resources.py --dir .development_resources
```

Read the files relevant to the requested topic (PDF, DOCX, MD, ADOC, TXT — read
these natively). For any `links.txt` URL reported **inaccessible**, tell the
user and do not use it as a source. Do not assume every file is relevant —
select by topic.

### Step 1 — Derive / normalize the outline
- If the user gave a **topic**: use the reference material to understand scope,
  then derive sections and topics that cover the subject adequately. Follow
  `prompts/course_outline.md` for the generation instructions.
- If the user gave **their own outline/objectives**: use it as the starting
  point and restructure it into the exact format above. If it is already in the
  expected syntax, keep it as is.

Produce the outline as plain AsciiDoc text (the `= / == / -` structure).

### Step 2 — Validate and present for review
Save the outline to a file (e.g. `/tmp/outline.adoc`) and validate it:

```
python3 .agents/skills/course-layout/scripts/validate_outline.py /tmp/outline.adoc
```

Fix any reported problems. Then present the proposed outline (and the module/
page layout it will create) to the user.

### Step 3 — Get explicit approval (REQUIRED)
The user may approve, change the title, add/remove/modify sections or topics, or
supply an alternative outline. Incorporate changes, re-validate, and present
again. **Do not scaffold or generate content until the user explicitly approves.**

### Step 4 — Apply the approved outline
Preview first, then apply:

```
python3 .agents/skills/course-layout/scripts/apply_outline.py /tmp/outline.adoc --repo . --dry-run
python3 .agents/skills/course-layout/scripts/apply_outline.py /tmp/outline.adoc --repo .
```

This creates module dirs, `nav.adoc`, `pages/index.adoc` (summary placeholder)
and topic page stubs, rewrites `antora.yml`, and removes the starter template's
placeholder `chapter1/2/3` modules (pass `--keep-starter-chapters` to keep
them). It never overwrites pages that already contain real content unless you
pass `--overwrite-stubs`.

### Step 5 — Update the course home page
Edit `modules/ROOT/pages/index.adoc`: set the `=` title to the course title, and
fill the Description, Objectives, and Prerequisites (replace `FIXME`s). Keep the
existing AI-usage `NOTE:` admonition.

## Output
- Updated `antora.yml` (name/title/nav).
- `modules/<section>/` for every section, each with `nav.adoc`, `pages/index.adoc`
  (summary placeholder), and a stub page per topic.
- Updated `modules/ROOT/pages/index.adoc`.

## Handing off
Tell the user the layout is ready and that the **section-summary** skill should
run next (then **page-content**). The outline you approved here is the shared
contract: later skills read it back from `antora.yml` + `nav.adoc`.

## Independent use
If invoked without prior context, this skill is self-sufficient: it only needs a
topic/outline and a QuickCourse repo. If no QuickCourse repo is present, ask the
user where it is (or to create one from the course-starter-template).

## Scripts
- `scripts/quickcourse_lib.py` — shared library (slugify, outline parse/validate,
  scaffolding, antora.yml I/O, structure read-back). Imported by all three skills.
- `scripts/validate_outline.py` — parse + validate an outline, show the layout.
- `scripts/apply_outline.py` — scaffold the repo from an approved outline.
- `scripts/list_resources.py` — inventory `.development_resources/` + check URLs.

Dependencies: Python 3 standard library; PyYAML (optional, with fallback) for
`antora.yml`; `requests` (optional) for URL checks. No Streamlit/LLM runtime.
