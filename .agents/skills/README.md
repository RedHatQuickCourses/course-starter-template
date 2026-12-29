# QuickCourse Agent Skills

Three Agent Skills that turn a training topic (or a set of objectives) into an
initial QuickCourse training draft — an Antora course that conforms to this
`course-starter-template` repository.

They are adapted from the Rapid Course Builder (RCB) "Create" workflow
(`RCB/pages/1_QuickCourse.py`, `RCB/rcb_quickcourse.py`, `RCB/rcb_init.py`) but
run **without** RCB's Streamlit app or its LLM+RAG service. The agent does the
reasoning; `.development_resources/` replaces RAG as the reference source.

## The three skills

| Skill | Responsibility | Writes |
|-------|----------------|--------|
| **course-layout** | Course title, sections, topics → Antora skeleton | `antora.yml`, `modules/<section>/nav.adoc`, `pages/index.adoc` + topic stubs, `modules/ROOT/pages/index.adoc` |
| **section-summary** | Concise summary per section | `modules/<section>/pages/index.adoc` |
| **page-content** | Detailed content per page | `modules/<section>/pages/<topic>.adoc` |
| **page-transcript** | Narration transcript per page (optional) | `modules/<section>/images/<page>.txt` + `:page-transcript-src:` in the page |

Each skill works **independently** (it discovers what it needs and asks for
missing prerequisites) and **together** as a sequential pipeline.

## Sequential workflow

```
            user topic / objectives
                     │
            ┌────────▼─────────┐
            │  course-layout   │  derive & VALIDATE outline → user APPROVES →
            │                  │  scaffold modules + antora.yml
            └────────┬─────────┘
                     │  (structure recorded in antora.yml + nav.adoc)
            ┌────────▼─────────┐
            │ section-summary  │  summary → modules/<section>/pages/index.adoc
            └────────┬─────────┘
                     │
            ┌────────▼─────────┐
            │   page-content   │  content → modules/<section>/pages/<topic>.adoc
            └────────┬─────────┘
                     │  (optional)
            ┌────────▼─────────┐
            │ page-transcript  │  transcript → modules/<section>/images/<page>.txt
            │                  │  + :page-transcript-src: in the page
            └──────────────────┘
```

The **approved outline is the shared contract**. course-layout encodes it into
`antora.yml` + each `nav.adoc` + page H1 titles; section-summary and page-content
read it back with `quickcourse_lib.read_structure()` (via their `--list` flags),
so they stay consistent without needing the original outline text.

User approval of the outline is enforced in course-layout before any content is
generated.

## Shared context between skills

| Skill | Context it requires |
|-------|---------------------|
| course-layout | user topic/objectives + `.development_resources/` |
| section-summary | approved outline, objectives, section's topics, `.development_resources/` |
| page-content | approved outline, objectives, parent section + its summary, page topic, `.development_resources/` |
| page-transcript | the page's existing AsciiDoc content (self-contained per page) |

## Reference material: `.development_resources/`

All skills read reference material from `.development_resources/` (PDF, MD,
ADOC, DOCX, TXT, …) and `links.txt` URLs. Inventory + URL check:

```
python3 .agents/skills/course-layout/scripts/list_resources.py --dir .development_resources
```

Inaccessible URLs are reported and must not be used as sources.

## Prompt customization (preserved from RCB)

Users can customize part of the section-summary and page-content prompts by
creating `.development_resources/prompt-overrides/section-summary.md` and/or
`page-content.md`. Overrides adjust tone/depth/structure but cannot override
QuickCourse structural/file-format rules.

## Model routing (cost / quality)

Each skill is wired to a model matched to its task, for cost efficiency without
compromising quality:

| Skill | Model | Mechanism | Why |
|-------|-------|-----------|-----|
| course-layout | **Opus** | `model: opus` (runs in main session, interactive) | Reasoning-heavy; shapes the whole course; needs the approval loop |
| section-summary | **Sonnet** | `context: fork` + `model: sonnet` | Quality-sensitive drafting, isolated/self-contained |
| page-content | **Sonnet** | `context: fork` + `model: sonnet` | Bulk quality-sensitive drafting, isolated/self-contained |
| page-transcript | **Haiku** | `context: fork` + `model: haiku` | Mechanical text→narration transform over the whole course; safe fast-model win |

How it works:
- The three content skills use `context: fork`, so invoking one delegates to a
  background subagent on the specified model with a **fresh, self-contained
  context** that returns a summary — cheaper (summary-only returns, own context
  window) and the model always takes effect. They rely on the repo state
  (`antora.yml`, `nav.adoc`, page files) and `.development_resources/`, not chat
  history, so pass extra guidance via `prompt-overrides/`.
- course-layout keeps `model: opus` **without** forking because it needs the
  interactive outline-approval loop; its `model` field applies on a direct
  `/course-layout` invocation (otherwise run the session on Opus).
- **Per-run override:** spawn any content skill's work via the Agent tool with a
  `model` parameter (aliases: `opus`/`sonnet`/`haiku`/`fable`) to change the model
  for that run. A global override is also possible via
  `CLAUDE_CODE_SUBAGENT_MODEL`.
- **Cost tip:** switching models invalidates the prompt cache, so batch by model
  (all summaries+pages on Sonnet, then all transcripts on Haiku) rather than
  interleaving.

## Code layout

```
.agents/skills/
├── README.md                      (this file)
├── course-layout/
│   ├── SKILL.md
│   ├── prompts/course_outline.md
│   └── scripts/
│       ├── quickcourse_lib.py     (shared library — imported by all 3 skills)
│       ├── validate_outline.py
│       ├── apply_outline.py
│       └── list_resources.py      (shared resource inventory/URL check)
├── section-summary/
│   ├── SKILL.md
│   ├── prompts/page_summary.md
│   └── scripts/write_section_summary.py
├── page-content/
│   ├── SKILL.md
│   ├── prompts/detailed_content.md
│   └── scripts/write_page_content.py
└── page-transcript/
    ├── SKILL.md
    ├── prompts/create_transcript.md
    └── scripts/write_transcript.py
```

`quickcourse_lib.py` is the single source of truth for slugifying, outline
parsing/validation, scaffolding, `antora.yml` I/O, and reading the structure
back. `section-summary` and `page-content` import it via the relative path
`../../course-layout/scripts/`.

## RCB → skill mapping

| RCB (reference) | Skill equivalent |
|-----------------|------------------|
| `generate_filename()` | `quickcourse_lib.slugify()` |
| `multiline_to_csv()` + `read_chapter_list()` | `quickcourse_lib.parse_outline()` + `scaffold_course()` |
| `generate_antora_yml()` + `antora.yml.j2` | `quickcourse_lib.write_antora_yml()` |
| `course_outline` prompt | `course-layout/prompts/course_outline.md` |
| `page_summary` prompt | `section-summary/prompts/page_summary.md` |
| `detailed_content` prompt | `page-content/prompts/detailed_content.md` |
| `create_transcript_all()` + `create_transcript_adoc()` + `update_adocs_for_audio()` | `page-transcript` skill + `quickcourse_lib` transcript helpers |
| `init_transcript_prompts()` prompt | `page-transcript/prompts/create_transcript.md` |
| RAG `retrieve_context()` | reading `.development_resources/` (`list_resources.py`) |
| `use_default_prompts` / custom prompt UI | `prompt-overrides/` |
| LLM call (`call_llm_to_generate_response`) | the agent generating the content |

## Dependencies & limitations

- Python 3 standard library. PyYAML (optional, with fallback) for `antora.yml`;
  `requests` (optional) for URL checks.
- No Streamlit / LangChain / LLM runtime required.
- Binary reference formats (PDF/DOCX/PPTX) are read by the agent natively; the
  scripts do not extract their text.
- The **page-transcript** skill produces narration transcript text and wires
  `:page-transcript-src:` into pages, but does **not** run TTS to produce
  `.wav`/`.mp3` audio (RCB's TTS engines are out of scope). Translation (another
  RCB feature) is also out of scope. Existing `:page-*:` attributes are preserved
  on regeneration.
```
