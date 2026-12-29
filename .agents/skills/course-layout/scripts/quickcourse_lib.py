"""
quickcourse_lib.py
==================

Shared, Streamlit-free business logic for the QuickCourse Agent Skills
(course-layout, section-summary, page-content).

This module is the single source of truth for:

  * Slugifying titles into Antora module / page names
    (ported from RCB ``generate_filename`` in ``rcb_quickcourse.py``).
  * Parsing and validating a QuickCourse *course outline*
    (the ``= / == / -`` AsciiDoc structure produced by RCB's
    ``course_outline`` prompt and consumed by ``read_chapter_list``).
  * Scaffolding the Antora module tree (module dirs, ``nav.adoc``,
    ``pages/index.adoc``, topic page stubs) the way the
    ``course-starter-template`` repository organizes content.
  * Reading / updating ``antora.yml`` while preserving the template's
    reserved modules (``ROOT``, ``LABENV``, ``appendix``).
  * Reading back the approved course structure from ``antora.yml`` +
    ``nav.adoc`` so the section-summary and page-content skills can
    operate independently.
  * Writing AsciiDoc pages while preserving ``:page-*:`` attribute lines.

It has **no** dependency on Streamlit, LangChain, or any LLM/RAG runtime.
Only the Python standard library is required (PyYAML is used if present but
there is a safe fallback). The RCB application is a *reference*, not a
runtime dependency.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

# Modules that the course-starter-template ships with and that are NOT
# derived from the course outline. They must be preserved and kept in a
# fixed position inside antora.yml's nav list.
RESERVED_MODULES = ("ROOT", "LABENV", "appendix")

# Placeholder chapter modules shipped by the starter template. They are
# safe to remove when scaffolding a real course (unless the new outline
# happens to reuse the same slug).
STARTER_CHAPTER_MODULES = ("chapter1", "chapter2", "chapter3")


# --------------------------------------------------------------------------
# Slugify  (ported verbatim from RCB rcb_quickcourse.generate_filename)
# --------------------------------------------------------------------------
def slugify(text: str) -> str:
    """Convert a human title into an Antora-safe file/dir name.

    Identical behaviour to RCB's ``generate_filename`` so that content
    generated here stays compatible with the original QuickCourse pipeline.
    """
    text = text.lower()
    # Replace special characters (anything not word/space/hyphen) with nothing.
    text = re.sub(r"[^\w\s-]", "", text)
    # Collapse whitespace to a single hyphen.
    text = re.sub(r"\s+", "-", text.strip())
    # Remove leading/trailing hyphens.
    text = text.strip("-")
    return text


# --------------------------------------------------------------------------
# Outline data model
# --------------------------------------------------------------------------
@dataclass
class Topic:
    title: str
    slug: str


@dataclass
class Section:
    title: str
    slug: str
    topics: List[Topic] = field(default_factory=list)


@dataclass
class Outline:
    course_title: str
    sections: List[Section] = field(default_factory=list)

    def section_slugs(self) -> List[str]:
        return [s.slug for s in self.sections]


# --------------------------------------------------------------------------
# Outline parsing
# --------------------------------------------------------------------------
def _strip_marker(line: str, marker: str) -> str:
    """Remove a leading AsciiDoc marker (``=``, ``==`` or ``-``) and spaces."""
    return line[len(marker):].strip()


def parse_outline(text: str) -> Outline:
    """Parse the QuickCourse outline format into an :class:`Outline`.

    Expected format (AsciiDoc, one level of topics)::

        = Course Title

        == Section 1
        - Topic 1 under section 1
        - Topic 2 under section 1

        == Section 2
        - Topic 1 under section 2

    A fenced ```` ``` ```` code block around the outline (as produced by the
    RCB ``course_outline`` LLM prompt) is tolerated and stripped.
    """
    text = _extract_code_block(text)

    course_title: Optional[str] = None
    sections: List[Section] = []

    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            continue

        # Order matters: check the longest marker first.
        if stripped.startswith("==="):
            # Deeper nesting is not allowed in QuickCourse outlines.
            raise OutlineError(
                f"Nested sub-topics are not supported (only one topic level): {stripped!r}"
            )
        if stripped.startswith("=="):
            title = _strip_marker(stripped, "==")
            if not title:
                raise OutlineError("Empty section heading ('==' with no title).")
            sections.append(Section(title=title, slug=slugify(title)))
        elif stripped.startswith("="):
            title = _strip_marker(stripped, "=")
            if course_title is not None:
                raise OutlineError(
                    "Multiple course headings ('=') found; exactly one is allowed."
                )
            if not title:
                raise OutlineError("Empty course heading ('=' with no title).")
            course_title = title
        elif stripped.startswith(("-", "*")):
            marker = stripped[0]
            title = _strip_marker(stripped, marker)
            if not title:
                raise OutlineError("Empty topic ('-' with no title).")
            if not sections:
                raise OutlineError(
                    f"Topic {title!r} appears before any section ('==') heading."
                )
            sections[-1].topics.append(Topic(title=title, slug=slugify(title)))
        else:
            raise OutlineError(
                f"Unrecognized outline line (must start with '=', '==' or '-'): {stripped!r}"
            )

    if course_title is None:
        raise OutlineError("No course heading ('= Course Title') found.")

    return Outline(course_title=course_title, sections=sections)


def _extract_code_block(text: str) -> str:
    """Return the first fenced code block body, else the original text.

    Mirrors RCB ``extract_code_blocks`` so LLM responses wrapped in
    ```` ```adoc ... ``` ```` are handled transparently.
    """
    blocks = re.findall(r"```(?:[a-zA-Z0-9_-]*\n)?(.*?)```", text, re.DOTALL)
    if blocks:
        return blocks[0]
    return text


# --------------------------------------------------------------------------
# Outline validation
# --------------------------------------------------------------------------
class OutlineError(ValueError):
    """Raised when an outline cannot be parsed or fails validation."""


def validate_outline(outline: Outline) -> List[str]:
    """Return a list of human-readable problems. Empty list == valid."""
    problems: List[str] = []

    if not outline.course_title.strip():
        problems.append("Course title is empty.")
    if not outline.sections:
        problems.append("Outline has no sections ('==').")

    seen_sections = {}
    for section in outline.sections:
        if not section.slug:
            problems.append(f"Section {section.title!r} produces an empty slug.")
            continue
        if section.slug in (m.lower() for m in RESERVED_MODULES):
            problems.append(
                f"Section {section.title!r} slug '{section.slug}' collides with a "
                f"reserved module ({', '.join(RESERVED_MODULES)})."
            )
        if section.slug in seen_sections:
            problems.append(
                f"Duplicate section slug '{section.slug}' "
                f"({section.title!r} and {seen_sections[section.slug]!r})."
            )
        seen_sections[section.slug] = section.title

        if not section.topics:
            problems.append(f"Section {section.title!r} has no topics.")

        seen_topics = {}
        for topic in section.topics:
            if not topic.slug:
                problems.append(
                    f"Topic {topic.title!r} in section {section.title!r} "
                    f"produces an empty slug."
                )
                continue
            if topic.slug == "index":
                problems.append(
                    f"Topic {topic.title!r} slug 'index' collides with the section "
                    f"landing page (pages/index.adoc)."
                )
            if topic.slug in seen_topics:
                problems.append(
                    f"Duplicate topic slug '{topic.slug}' in section "
                    f"{section.title!r}."
                )
            seen_topics[topic.slug] = topic.title

    return problems


# --------------------------------------------------------------------------
# Path helpers
# --------------------------------------------------------------------------
def modules_dir(repo: Path) -> Path:
    return Path(repo) / "modules"


def section_dir(repo: Path, section_slug: str) -> Path:
    return modules_dir(repo) / section_slug


def section_index_path(repo: Path, section_slug: str) -> Path:
    """pages/index.adoc for a section = the section-summary landing page."""
    return section_dir(repo, section_slug) / "pages" / "index.adoc"


def section_nav_path(repo: Path, section_slug: str) -> Path:
    return section_dir(repo, section_slug) / "nav.adoc"


def topic_page_path(repo: Path, section_slug: str, topic_slug: str) -> Path:
    return section_dir(repo, section_slug) / "pages" / f"{topic_slug}.adoc"


def root_index_path(repo: Path) -> Path:
    return modules_dir(repo) / "ROOT" / "pages" / "index.adoc"


# --------------------------------------------------------------------------
# antora.yml read / write
# --------------------------------------------------------------------------
def _load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore
        with open(path, "r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except Exception:
        # Minimal fallback: parse only the top-level scalar keys we need.
        data: dict = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^(name|title|version)\s*:\s*(.+)$", line)
                if m:
                    data[m.group(1)] = m.group(2).strip()
        return data


def read_antora(repo: Path) -> dict:
    path = Path(repo) / "antora.yml"
    return _load_yaml(path)


def build_antora_yml(name: str, title: str, version, section_slugs: List[str],
                     include_labenv: bool, include_appendix: bool) -> str:
    """Render antora.yml text, matching the template's key order and nav layout."""
    lines = [
        f"name: {name}",
        f"title: {title}",
        f"version: {version}",
        "nav:",
        "- modules/ROOT/nav.adoc",
    ]
    if include_labenv:
        lines.append("- modules/LABENV/nav.adoc")
    for slug in section_slugs:
        lines.append(f"- modules/{slug}/nav.adoc")
    if include_appendix:
        lines.append("- modules/appendix/nav.adoc")
    return "\n".join(lines) + "\n"


def write_antora_yml(repo: Path, outline: Outline, name: Optional[str] = None,
                     version=None, dry_run: bool = False) -> Tuple[str, str]:
    """Update antora.yml for *outline*. Returns (path, rendered_text)."""
    repo = Path(repo)
    path = repo / "antora.yml"
    existing = read_antora(repo)

    if name is None:
        name = existing.get("name") or "REPLACEREPONAME"
    if version is None:
        version = existing.get("version", 1)

    include_labenv = (modules_dir(repo) / "LABENV").is_dir()
    include_appendix = (modules_dir(repo) / "appendix").is_dir()

    rendered = build_antora_yml(
        name=name,
        title=outline.course_title,
        version=version,
        section_slugs=outline.section_slugs(),
        include_labenv=include_labenv,
        include_appendix=include_appendix,
    )
    if not dry_run:
        path.write_text(rendered, encoding="utf-8")
    return str(path), rendered


# --------------------------------------------------------------------------
# AsciiDoc page writing (attribute-preserving)
# --------------------------------------------------------------------------
_ATTR_RE = re.compile(r"^:[\w-]+:")


def write_adoc_page(path: Path, title: str, body: str,
                    preserve_attrs: bool = True, dry_run: bool = False) -> str:
    """Write an AsciiDoc page with a single ``= title`` H1 and *body*.

    If the file already exists and *preserve_attrs* is True, any ``:page-*:``
    style attribute lines that immediately follow the existing H1 title are
    kept (so audio/transcript/lab attributes added later survive regeneration).
    """
    path = Path(path)
    attrs: List[str] = []
    if preserve_attrs and path.exists():
        attrs = _existing_attr_lines(path)

    parts = [f"= {title}"]
    parts.extend(attrs)
    parts.append("")  # blank line after header block
    parts.append(body.rstrip("\n"))
    content = "\n".join(parts).rstrip("\n") + "\n"

    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return content


def _existing_attr_lines(path: Path) -> List[str]:
    attrs: List[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    seen_title = False
    for line in lines:
        stripped = line.strip()
        if not seen_title:
            if stripped.startswith("= "):
                seen_title = True
            continue
        if _ATTR_RE.match(stripped):
            attrs.append(stripped)
        elif stripped == "":
            # blank line may separate attrs; keep scanning until a non-attr,
            # non-blank line is found.
            continue
        else:
            break
    return attrs


def read_page_title(path: Path) -> Optional[str]:
    """Return the H1 title (text after '= ') of an adoc page, if present."""
    path = Path(path)
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("= "):
            return line.strip()[2:].strip()
    return None


# --------------------------------------------------------------------------
# Transcript / audio naming conventions
# (ported from RCB create_transcript_all / generate_audio_all /
#  update_adocs_for_audio in rcb_quickcourse.py)
#
# For a content page   modules/<module>/pages/<stem>.adoc
#   transcript file  = modules/<module>/images/<stem>.txt
#   audio file       = modules/<module>/images/<stem>.wav  (and .mp3)
# The adoc references them by filename only (Antora resolves against the
# module's images/ directory):
#   :page-transcript-src: <stem>.txt
#   :page-audio-src: <stem>.wav
# --------------------------------------------------------------------------
def page_images_dir(adoc_path: Path) -> Path:
    """images/ dir for a page = <page>.parent.parent / 'images' (RCB logic)."""
    p = Path(adoc_path)
    return p.parent.parent / "images"


def transcript_path_for_page(adoc_path: Path) -> Path:
    """modules/<module>/images/<stem>.txt for a given page .adoc."""
    p = Path(adoc_path)
    return page_images_dir(p) / f"{p.stem}.txt"


def audio_path_for_page(adoc_path: Path, ext: str = ".wav") -> Path:
    """modules/<module>/images/<stem>.wav (or .mp3) for a given page .adoc."""
    p = Path(adoc_path)
    return page_images_dir(p) / f"{p.stem}{ext}"


def transcript_attr_line(adoc_path: Path) -> str:
    return f":page-transcript-src: {Path(adoc_path).stem}.txt"


def audio_attr_line(adoc_path: Path) -> str:
    return f":page-audio-src: {Path(adoc_path).stem}.wav"


def list_content_pages(repo: Path) -> List[Path]:
    """All content .adoc files under modules/, excluding nav.adoc.

    Mirrors RCB create_transcript_all, which iterates every page .adoc
    (section landing pages, topic pages, ROOT/LABENV/appendix pages) and
    skips nav.adoc.
    """
    md = modules_dir(Path(repo))
    if not md.is_dir():
        return []
    return sorted(p for p in md.rglob("*.adoc") if p.name != "nav.adoc")


def ensure_page_attributes(adoc_path: Path, attr_lines: List[str],
                           dry_run: bool = False) -> bool:
    """Insert each attribute line right after the page's '= ' title if absent.

    Idempotent port of RCB update_adocs_for_audio: existing attributes are
    left untouched; missing ones are inserted immediately after the first
    H1 title line. Returns True if the file was (or would be) modified.
    """
    path = Path(adoc_path)
    if not path.exists():
        return False
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    content = "".join(lines)

    missing = [a for a in attr_lines if a not in content]
    if not missing:
        return False

    new_lines: List[str] = []
    inserted = False
    for line in lines:
        new_lines.append(line)
        if not inserted and line.startswith("= "):
            if not line.endswith("\n"):
                new_lines[-1] = line + "\n"
            for attr in missing:
                new_lines.append(attr + "\n")
            inserted = True

    if not inserted:
        # No H1 title found; cannot safely place attributes.
        return False

    if not dry_run:
        path.write_text("".join(new_lines), encoding="utf-8")
    return True


def has_transcript(adoc_path: Path) -> bool:
    return transcript_path_for_page(adoc_path).is_file()


# --------------------------------------------------------------------------
# Scaffolding
# --------------------------------------------------------------------------
def _nav_adoc_text(topic_slugs_with_titles: List[Tuple[str, str]]) -> str:
    lines = ["* xref:index.adoc[]"]
    for slug, _title in topic_slugs_with_titles:
        lines.append(f"** xref:{slug}.adoc[]")
    return "\n".join(lines) + "\n"


def scaffold_section(repo: Path, section: Section, dry_run: bool = False,
                     overwrite_stubs: bool = False) -> List[str]:
    """Create the module dir, nav.adoc, pages/index.adoc and topic stubs.

    Existing non-empty content is NOT overwritten unless *overwrite_stubs*
    is True, so re-running course-layout never destroys generated summaries
    or page content.
    """
    actions: List[str] = []
    repo = Path(repo)

    sdir = section_dir(repo, section.slug)
    pages = sdir / "pages"
    if not dry_run:
        pages.mkdir(parents=True, exist_ok=True)

    # nav.adoc (always regenerated from the outline — it is pure structure)
    nav_path = section_nav_path(repo, section.slug)
    nav_text = _nav_adoc_text([(t.slug, t.title) for t in section.topics])
    if not dry_run:
        nav_path.write_text(nav_text, encoding="utf-8")
    actions.append(f"write   {nav_path}")

    # pages/index.adoc  (section landing / summary placeholder)
    idx = section_index_path(repo, section.slug)
    if overwrite_stubs or not _has_real_content(idx):
        body = (
            "// FIXME: Section summary placeholder. "
            "Generate with the 'section-summary' skill.\n"
            "In this section, we cover... FIXME"
        )
        write_adoc_page(idx, section.title, body, dry_run=dry_run)
        actions.append(f"write   {idx}")
    else:
        actions.append(f"keep    {idx} (has content)")

    # topic pages
    for topic in section.topics:
        page = topic_page_path(repo, section.slug, topic.slug)
        if overwrite_stubs or not _has_real_content(page):
            body = (
                "// FIXME: Page content placeholder. "
                "Generate with the 'page-content' skill.\n"
                "FIXME"
            )
            write_adoc_page(page, topic.title, body, dry_run=dry_run)
            actions.append(f"write   {page}")
        else:
            actions.append(f"keep    {page} (has content)")

    return actions


def _has_real_content(path: Path) -> bool:
    """True if the page exists and has body content beyond the title/attrs/FIXME."""
    path = Path(path)
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("="):
            continue
        if _ATTR_RE.match(s):
            continue
        if s.startswith("//"):  # comment
            continue
        if "FIXME" in s:
            continue
        return True
    return False


def remove_starter_chapters(repo: Path, keep_slugs: List[str],
                            dry_run: bool = False) -> List[str]:
    """Delete the template's placeholder chapter modules not reused by outline."""
    import shutil
    actions: List[str] = []
    for name in STARTER_CHAPTER_MODULES:
        if name in keep_slugs:
            continue
        d = modules_dir(repo) / name
        if d.is_dir():
            actions.append(f"remove  {d}")
            if not dry_run:
                shutil.rmtree(d)
    return actions


def scaffold_course(repo: Path, outline: Outline, remove_starter: bool = True,
                    overwrite_stubs: bool = False, dry_run: bool = False,
                    name: Optional[str] = None, version=None) -> List[str]:
    """Full course-layout scaffold: modules + nav + antora.yml."""
    actions: List[str] = []
    keep = outline.section_slugs()

    if remove_starter:
        actions += remove_starter_chapters(repo, keep, dry_run=dry_run)

    for section in outline.sections:
        actions += scaffold_section(repo, section, dry_run=dry_run,
                                    overwrite_stubs=overwrite_stubs)

    path, _ = write_antora_yml(repo, outline, name=name, version=version,
                               dry_run=dry_run)
    actions.append(f"write   {path}")
    return actions


# --------------------------------------------------------------------------
# Read structure back from a scaffolded repo (for section-summary/page-content
# running independently).
# --------------------------------------------------------------------------
def read_structure(repo: Path) -> Outline:
    """Reconstruct the course structure from antora.yml + each nav.adoc.

    Section titles come from each module's pages/index.adoc H1 (falling back
    to the slug); topic titles come from each topic page H1 (falling back to
    the slug). This lets section-summary / page-content discover the approved
    structure without being handed the original outline text.
    """
    repo = Path(repo)
    meta = read_antora(repo)
    course_title = str(meta.get("title", "")).strip()

    section_slugs = _nav_module_order(repo)
    sections: List[Section] = []
    for slug in section_slugs:
        if slug in RESERVED_MODULES:
            continue
        idx = section_index_path(repo, slug)
        stitle = read_page_title(idx) or slug
        section = Section(title=stitle, slug=slug)
        for tslug in _section_topic_slugs(repo, slug):
            tpath = topic_page_path(repo, slug, tslug)
            ttitle = read_page_title(tpath) or tslug
            section.topics.append(Topic(title=ttitle, slug=tslug))
        sections.append(section)

    return Outline(course_title=course_title, sections=sections)


def _nav_module_order(repo: Path) -> List[str]:
    """Return module dir names in antora.yml nav order."""
    meta = read_antora(repo)
    order: List[str] = []
    nav = meta.get("nav")
    if isinstance(nav, list):
        for entry in nav:
            m = re.match(r"modules/([^/]+)/nav\.adoc", str(entry).strip())
            if m:
                order.append(m.group(1))
    if order:
        return order
    # Fallback: scan modules dir.
    md = modules_dir(repo)
    if md.is_dir():
        return [p.name for p in sorted(md.iterdir()) if p.is_dir()]
    return []


def _section_topic_slugs(repo: Path, section_slug: str) -> List[str]:
    """Topic page slugs for a section, in nav.adoc order (excluding index)."""
    nav = section_nav_path(repo, section_slug)
    slugs: List[str] = []
    if nav.exists():
        for line in nav.read_text(encoding="utf-8").splitlines():
            m = re.search(r"xref:([^#\[]+)\.adoc", line)
            if m:
                name = m.group(1).strip()
                if name != "index":
                    slugs.append(name)
    if slugs:
        return slugs
    # Fallback: list page files.
    pages = section_dir(repo, section_slug) / "pages"
    if pages.is_dir():
        return [p.stem for p in sorted(pages.glob("*.adoc")) if p.stem != "index"]
    return []
