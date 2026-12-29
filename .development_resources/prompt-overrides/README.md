# prompt-overrides

Optional prompt customization for the content-generation skills. This preserves
the Rapid Course Builder (RCB) capability that let users customize part of the
section-summary and detailed-content prompts **without editing the skills**.

Create either of these files to inject your own guidance:

- `section-summary.md` — injected into the `{{USER_CUSTOMIZATION}}` slot of the
  section-summary prompt (`.agents/skills/section-summary/prompts/page_summary.md`).
- `page-content.md` — injected into the `{{USER_CUSTOMIZATION}}` slot of the
  page-content prompt (`.agents/skills/page-content/prompts/detailed_content.md`).
- `page-transcript.md` — injected into the `{{USER_CUSTOMIZATION}}` slot of the
  transcript prompt (`.agents/skills/page-transcript/prompts/create_transcript.md`).
  RCB always used the default transcript prompt, so this override is optional.

The override content is retained for the whole generation run.

## Rules

- Customization may adjust **voice, tone, emphasis, depth, audience, and
  structure guidance**.
- Customization must **not** override QuickCourse structural or file-format
  requirements: output is AsciiDoc body only (no `=` H1 line, no surrounding code
  fence), written to the correct module/page location, consistent with the
  approved outline.

## Example `section-summary.md`

```
Write for an audience of experienced Linux administrators new to OpenShift.
Prefer a confident, practical tone. Keep each summary to 3-5 sentences.
```
