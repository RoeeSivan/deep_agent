"""Deterministic acceptance checks: ordinary code, no model.

Two kinds of evidence are examined: the outline, and the saved PPTX after reopening it.
Every problem names the check, the slide and what to change, so the agent can repair it.
"""

import ast
import builtins
import importlib
import json
import re
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Emu

from deck import theme as t
from deck.builder import LEVEL_NAMES, LRM, NBSP, RLM
from deck.schema import CodeSlide, Outline

MIN_SLIDES, MAX_SLIDES, MIN_LEVEL_SLIDES = 20, 24, 3
MIN_NOTE_WORDS, MAX_NOTE_WORDS = 20, 60
MAX_BULLET_CHARS = 140
CONTENT_TYPES = {"explain", "code", "result", "table", "diagram"}
REQUIRED_ROLES = {"goals": None, "architecture": "diagram", "comparison": "table", "process": None, "sources": "sources"}
PLACEHOLDER = re.compile(r"\bTODO\b|\bTBD\b|\bFIXME\b|\bXXX\b|[Ll]orem ipsum|\[placeholder\]|<placeholder>|תוכן דמה|להשלים כאן")
LIBRARIES = {"langchain", "langchain_core", "langchain_openai", "langchain_anthropic", "langgraph", "deepagents",
             "typing", "typing_extensions", "json", "pathlib", "os", "pydantic", "dotenv", "operator", "dataclasses"}
COURSE_TOOLS = {"get_course", "QUESTION", "CATALOG"}
KEY_API = {1: ("ChatOpenAI", "bind_tools"), 2: ("StateGraph", ".compile("), 3: ("create_agent",), 4: ("create_deep_agent",)}
LABELS = ("label", "topic", "origin", "depends")


def plain(text: str) -> str:
    """Text without direction marks and code marks, for comparing the file with the outline."""
    return text.replace(LRM, "").replace(RLM, "").replace(NBSP, " ").replace("`", "").strip()


def problem(check, slide_id, detail):
    return {"check": check, "slide_id": slide_id, "detail": detail}


def load_measured(workspace: Path) -> str:
    """Text that was really produced by running the examples. Scripted assistant sentences are left out."""
    file = workspace / "examples" / "measured_outputs.json"
    if not file.is_file():
        return ""
    data, parts = json.loads(file.read_text(encoding="utf-8")), []
    for level in (v for v in data.values() if isinstance(v, dict)):
        parts.append(level["trace"])
        if "messages_seen_per_model_call" in level:
            parts.append(f"messages_seen_per_model_call: {level['messages_seen_per_model_call']}")
        parts += [m["content"] for m in level["messages"] if m["type"] == "tool"]
        parts += [text for item in level.get("files", {}).items() for text in item]
    return "\n".join(parts)


# ---------- coverage ----------

def check_slide_count(outline, brief, **_):
    count, wanted = len(outline.slides), brief["slide_count"]
    found = []
    if not MIN_SLIDES <= count <= MAX_SLIDES:
        found.append(problem("slide_count", None, f"{count} slides; the deck needs {MIN_SLIDES}-{MAX_SLIDES}"))
    elif count != wanted:
        found.append(problem("slide_count", None, f"{count} slides; the brief asks for {wanted}"))
    return f"{count} slides, brief asks for {wanted}", found


def check_unique_ids(outline, **_):
    ids = [s.id for s in outline.slides]
    return f"{len(set(ids))} unique ids", [problem("unique_ids", i, "id is used more than once") for i in sorted({i for i in ids if ids.count(i) > 1})]


def check_levels(outline, **_):
    found, counts = [], {}
    for level in range(1, 5):
        slides = [s for s in outline.slides if s.level == level and s.type in CONTENT_TYPES]
        counts[level] = len(slides)
        if len(slides) < MIN_LEVEL_SLIDES:
            found.append(problem("levels", None, f"level {level} has {len(slides)} content slides; it needs at least {MIN_LEVEL_SLIDES}"))
        missing = {"explain", "code", "result"} - {s.type for s in slides}
        if missing:
            found.append(problem("levels", None, f"level {level} has no slide of type: {', '.join(sorted(missing))}"))
    found += [problem("levels", s.id, f"topic of level {s.level} slides must be '{LEVEL_NAMES[s.level]}'")
              for s in outline.slides if s.level and s.topic != LEVEL_NAMES[s.level]]
    order = [s.level for s in outline.slides if s.level]
    if order != sorted(order):
        found.append(problem("levels", None, "level slides must appear in order 1, 2, 3, 4"))
    return "content slides per level: " + ", ".join(f"{k}: {v}" for k, v in counts.items()), found


def check_required_parts(outline, **_):
    found, seen = [], {}
    for role, kind in REQUIRED_ROLES.items():
        slides = [s for s in outline.slides if s.role == role]
        seen[role] = [s.id for s in slides]
        if not slides:
            found.append(problem("required_parts", None, f"no slide has role '{role}'"))
        elif kind and not any(s.type == kind for s in slides):
            found.append(problem("required_parts", slides[0].id, f"the '{role}' slide must have type '{kind}'"))
    return "slides by role: " + ", ".join(f"{k}={'/'.join(v) or 'missing'}" for k, v in seen.items()), found


def check_scenario(outline, **_):
    """The same course and tool in the code of every level, and the calls without which that level is not shown."""
    found = []
    for level in range(1, 5):
        text = "\n".join(f"{s.code}\n{s.input}" for s in outline.slides if s.type == "code" and s.level == level)
        missing = [name for name in ("get_course", "CS420") if text and name not in text]
        if missing:
            found.append(problem("shared_scenario", None, f"code slides of level {level} never mention {', '.join(missing)}"))
        code = "\n".join(s.code for s in outline.slides if s.type == "code" and s.level == level)
        absent = [name for name in KEY_API[level] if code and name not in code]
        if absent:
            found.append(problem("shared_scenario", None, f"code of level {level} must show {', '.join(absent)}"))
    return "get_course, CS420 and the key API calls looked up in the code of each level", found


# ---------- integrity ----------

def check_notes(outline, **_):
    found, counts = [], []
    for slide in outline.slides:
        words = slide.notes.split()
        counts.append(len(words))
        if not MIN_NOTE_WORDS <= len(words) <= MAX_NOTE_WORDS:
            found.append(problem("notes", slide.id, f"notes have {len(words)} words; use {MIN_NOTE_WORDS}-{MAX_NOTE_WORDS}"))
        elif sum(t.has_hebrew(w) for w in words) < len(words) / 2:
            found.append(problem("notes", slide.id, "notes must be a Hebrew explanation, not a list of links or names"))
    return f"notes have {min(counts)}-{max(counts)} words", found


def check_sources(outline, sources, **_):
    used = {i for s in outline.slides if s.type != "sources" for i in s.source_ids}
    listed = {i for s in outline.slides if s.type == "sources" for i in s.source_ids}
    found = [problem("sources", s.id, f"unknown source id: {i}") for s in outline.slides for i in s.source_ids if i not in sources]
    found += [problem("sources", None, f"source '{i}' is cited but missing from the sources slide") for i in sorted(used - listed)]
    return f"{len(used)} sources cited, {len(listed)} listed", found


def check_placeholders(outline, **_):
    found = []
    for slide in outline.slides:
        match = PLACEHOLDER.search(json.dumps(slide.model_dump(), ensure_ascii=False))
        if match:
            found.append(problem("placeholders", slide.id, f"unfinished text: {match.group(0)}"))
    return "all outline fields searched", found


def _missing_imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            wanted = [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            wanted = [(node.module or "", alias.name) for alias in node.names]
        else:
            continue
        for module, name in wanted:
            if module == "course_tools":
                exists = name in COURSE_TOOLS
            elif module.split(".")[0] not in LIBRARIES:
                exists = False
            else:
                try:
                    loaded = importlib.import_module(module)
                    exists = name is None or hasattr(loaded, name) or bool(importlib.import_module(f"{module}.{name}"))
                except ImportError:
                    exists = False
            if not exists:
                yield f"{module}.{name}" if name else module


def _names(tree):
    """Names a piece of code defines, and names it uses."""
    defined, used = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            (used if isinstance(node.ctx, ast.Load) else defined).add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            defined.update((a.asname or a.name).split(".")[0] for a in node.names)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            defined.add(node.name)
    return defined, used


def check_code(outline, **_):
    """Code parses, its imports exist in the installed versions, and every outside name is declared."""
    found, by_id = [], {s.id: s for s in outline.slides if isinstance(s, CodeSlide)}

    def available(slide, visited):
        names = set(slide.given) | _names(ast.parse(slide.code))[0]
        for other in slide.depends_on:
            if other in by_id and other not in visited:
                names |= available(by_id[other], visited | {other})
        return names

    for slide in by_id.values():
        tree = ast.parse(slide.code)
        found += [problem("code", slide.id, f"import does not exist in the installed version: {name}") for name in _missing_imports(tree)]
        unknown = _names(tree)[1] - available(slide, {slide.id}) - set(dir(builtins))
        if unknown:
            found.append(problem("code", slide.id, f"names not defined on the slide: {', '.join(sorted(unknown))}; "
                                                   "import them, add the slide to depends_on, or list them in given"))
    return f"{len(by_id)} code slides parsed, imports and names resolved", found


def check_measured(outline, measured, **_):
    """An output may be called measured only if it appears in the saved run of the examples."""
    corpus, found, count = " ".join(measured.split()), [], 0
    for slide in outline.slides:
        if getattr(slide, "output_kind", None) != "measured":
            continue
        count += 1
        text = slide.expected_output if slide.type == "code" else slide.output
        for line in text.split("\n"):
            for part in re.split(r"\.\.\.|…", line):
                part = " ".join(part.split())
                if part and part not in corpus:
                    found.append(problem("measured_output", slide.id, f"not in measured_outputs.json: {part[:80]}; quote the real output or use illustration"))
    return f"{count} measured outputs compared with the saved run", found


# ---------- the saved file ----------

def verify_file(path: Path, outline: Outline) -> list:
    """Reopen the saved file and compare slide count, titles, notes and code with the outline."""
    slides = list(Presentation(str(path)).slides)
    found = []
    if len(slides) != len(outline.slides):
        found.append(problem("file_match", None, f"file has {len(slides)} slides, outline has {len(outline.slides)}"))
    for slide, spec in zip(slides, outline.slides):
        if slide.shapes.title is None or plain(slide.shapes.title.text_frame.text) != plain(spec.title):
            found.append(problem("file_match", spec.id, "title in the file differs from the outline"))
        if not slide.has_notes_slide or plain(slide.notes_slide.notes_text_frame.text) != plain(spec.notes):
            found.append(problem("file_match", spec.id, "notes in the file differ from the outline"))
        if spec.type == "code" and [s.text_frame.text for s in slide.shapes if s.name == "code:main"] != [spec.code]:
            found.append(problem("file_match", spec.id, "code in the file differs from the outline"))
    return found


def _text_areas(slide):
    """(name, paragraphs) of every text box and table cell."""
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            yield shape.name, shape.text_frame.paragraphs
        elif getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    yield "he:table_cell", cell.text_frame.paragraphs


def _minimum_size(name):
    if name.startswith("latin:"):
        return t.MIN_FOOTER_PT
    if name.startswith("code:"):
        return t.MIN_CODE_PT
    return t.MIN_LABEL_PT if any(word in name for word in LABELS) and "node_label" not in name else t.MIN_BODY_PT


def check_bounds(outline, presentation, **_):
    found, count, tolerance = [], 0, Emu(9525)
    for slide, spec in zip(presentation.slides, outline.slides):
        for shape in slide.shapes:
            count += 1
            if (shape.left < -tolerance or shape.top < -tolerance or shape.left + shape.width > presentation.slide_width + tolerance
                    or shape.top + shape.height > presentation.slide_height + tolerance):
                found.append(problem("bounds", spec.id, f"{shape.name} is outside the slide"))
    return f"{count} shapes compared with the slide edges", found


def check_direction(outline, presentation, **_):
    found, counts = [], {"he": 0, "code": 0}
    for slide, spec in zip(presentation.slides, outline.slides):
        for name, paragraphs in _text_areas(slide):
            group = name.split(":")[0]
            if group not in counts:
                continue
            for para in paragraphs:
                if not para.text.strip():
                    continue
                counts[group] += 1
                props = para._p.pPr
                rtl, align = (props.get("rtl"), props.get("algn")) if props is not None else (None, None)
                if group == "he" and (rtl != "1" or align not in ("r", "ctr")):
                    found.append(problem("direction", spec.id, f"{name} must be right to left and aligned right"))
                if group == "code" and rtl != "0":
                    found.append(problem("direction", spec.id, f"{name} must be left to right"))
                if group == "code" and any(r.font.name != t.CODE_FONT for r in para.runs):
                    found.append(problem("direction", spec.id, f"{name} must use {t.CODE_FONT}"))
    return f"{counts['he']} Hebrew paragraphs RTL, {counts['code']} code paragraphs LTR", found


def check_font_sizes(outline, presentation, **_):
    found, smallest = [], {}
    for slide, spec in zip(presentation.slides, outline.slides):
        for name, paragraphs in _text_areas(slide):
            sizes = [r.font.size.pt if r.font.size else 0 for p in paragraphs for r in p.runs]
            group = name.split(":")[0]
            if sizes:
                smallest[group] = min(smallest.get(group, 99), min(sizes))
                if min(sizes) < _minimum_size(name):
                    found.append(problem("font_size", spec.id, f"{name} is {min(sizes)}pt; minimum {_minimum_size(name)}pt"))
    return "smallest sizes: " + ", ".join(f"{k} {v}pt" for k, v in smallest.items()), found


def check_text_fits(outline, presentation, **_):
    """Estimate wrapped height from the saved file, independently of the builder. An estimate: rendering is reviewed too."""
    found, count = [], 0
    for slide, spec in zip(presentation.slides, outline.slides):
        for shape in slide.shapes:
            if not shape.has_text_frame or not shape.text_frame.text.strip():
                continue
            count += 1
            frame, needed = shape.text_frame, 0.0
            width = (shape.width - frame.margin_left - frame.margin_right) / 914400
            for i, para in enumerate(frame.paragraphs):
                end = para._p.find(qn("a:endParaRPr"))
                empty = int(end.get("sz", 1800)) / 100 if end is not None else 18  # 18pt is the PowerPoint default
                size = max([r.font.size.pt for r in para.runs if r.font.size] or [empty])
                indent = int(para._p.pPr.get("marL", 0)) / 914400 if para._p.pPr is not None else 0
                lines = t.count_lines(para.text, size, width - indent, mono=shape.name.startswith("code:"))
                gap = para.space_after.pt if para.space_after and i < len(frame.paragraphs) - 1 else 0
                needed += (lines * size * t.LINE_HEIGHT + gap) / 72
            if needed > shape.height / 914400 + 0.03:
                found.append(problem("text_overflow", spec.id, f"{shape.name} needs about {needed:.2f}in but has {shape.height / 914400:.2f}in; shorten the text"))
        for text in getattr(spec, "bullets", []):
            if len(text) > MAX_BULLET_CHARS:
                found.append(problem("text_overflow", spec.id, f"a bullet has {len(text)} characters; maximum {MAX_BULLET_CHARS}"))
    return f"{count} text boxes measured", found


def check_file_text(outline, presentation, **_):
    """Unfinished text or empty placeholders in the final product."""
    found = []
    for slide, spec in zip(presentation.slides, outline.slides):
        texts = [p.text for _, paragraphs in _text_areas(slide) for p in paragraphs] + [slide.notes_slide.notes_text_frame.text]
        found += [problem("file_text", spec.id, f"unfinished text in the file: {x[:60]}") for x in texts if PLACEHOLDER.search(x)]
        found += [problem("file_text", spec.id, f"empty placeholder: {p.name}") for p in slide.placeholders if p.has_text_frame and not p.text_frame.text.strip()]
    return "text of every slide and note searched", found


def check_file_match(outline, path, presentation, **_):
    return f"reopened {path.name}: {len(presentation.slides)} slides; titles, notes and code compared", verify_file(path, outline)


CHECKS = [
    ("coverage", "slide_count", check_slide_count), ("coverage", "unique_ids", check_unique_ids),
    ("coverage", "levels", check_levels), ("coverage", "required_parts", check_required_parts),
    ("coverage", "shared_scenario", check_scenario),
    ("integrity", "notes", check_notes), ("integrity", "sources", check_sources),
    ("integrity", "placeholders", check_placeholders), ("integrity", "code", check_code),
    ("integrity", "measured_output", check_measured),
    ("file", "file_match", check_file_match), ("file", "file_text", check_file_text),
    ("layout", "bounds", check_bounds), ("layout", "direction", check_direction),
    ("layout", "font_size", check_font_sizes), ("layout", "text_overflow", check_text_fits),
]


def check_deck(path: Path, outline: Outline, sources: dict, brief: dict, measured: str) -> dict:
    """Run every check. The evidence line says what was actually examined."""
    data = {"path": path, "outline": outline, "sources": sources, "brief": brief, "measured": measured,
            "presentation": Presentation(str(path))}
    checks = []
    for group, name, function in CHECKS:
        evidence, found = function(**data)
        checks.append({"group": group, "name": name, "passed": not found, "evidence": evidence, "problems": found})
    return {"kind": "deterministic", "file": path.name, "checks": checks, "problems": [p for c in checks for p in c["problems"]]}
