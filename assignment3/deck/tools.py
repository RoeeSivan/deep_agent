"""build_deck: validate the spec, build one deck, save once, reopen it and report what is really on disk."""

import json
import shutil
from pathlib import Path

from langchain_core.tools import tool
from pptx import Presentation
from pydantic import ValidationError

from deck.builder import LRM, NBSP, build_presentation
from deck.paths import PathRejected, resolve_output, resolve_spec
from deck.schema import Outline


def load_sources(workspace: Path) -> dict:
    data = json.loads((workspace / "sources.json").read_text(encoding="utf-8"))
    return {s["id"]: s for s in data["sources"]}


def plain(text: str) -> str:
    """Text without direction marks and code marks, for comparing the file with the outline."""
    return text.replace(LRM, "").replace(NBSP, " ").replace("`", "").strip()


def schema_problems(error: ValidationError) -> list:
    return [{"check": "schema", "slide_id": None, "detail": f"{'.'.join(map(str, e['loc'])) or 'outline'}: {e['msg']}"}
            for e in error.errors()]


def verify_file(path: Path, outline: Outline) -> list:
    """Reopen the saved file and compare slide count, titles and notes with the outline."""
    slides = list(Presentation(str(path)).slides)
    problems = []
    if len(slides) != len(outline.slides):
        problems.append({"check": "slide_count", "slide_id": None, "detail": f"file has {len(slides)}, outline has {len(outline.slides)}"})
    for slide, spec in zip(slides, outline.slides):
        if slide.shapes.title is None or plain(slide.shapes.title.text_frame.text) != plain(spec.title):
            problems.append({"check": "title_written", "slide_id": spec.id, "detail": "title in the file differs from the outline"})
        if not slide.has_notes_slide or slide.notes_slide.notes_text_frame.text.strip() != spec.notes:
            problems.append({"check": "notes_written", "slide_id": spec.id, "detail": "notes in the file differ from the outline"})
    return problems


def build_deck_file(workspace: Path, output_dir: Path, spec_path: str, output_name: str) -> dict:
    """The logic behind the tool; also used without an LLM.

    status: ok | needs_fix (file exists, problems listed) | invalid_spec | rejected_path | failed
    """
    def report(status, problems, path=None, count=0):
        return {"status": status, "path": path, "slide_count": count, "problems": problems}

    try:
        spec_file = resolve_spec(workspace, spec_path)
        output = resolve_output(output_dir, output_name)
    except PathRejected as error:
        return report("rejected_path", [{"check": "path", "slide_id": None, "detail": str(error)}])

    try:
        outline = Outline.model_validate_json(spec_file.read_text(encoding="utf-8"))
    except ValidationError as error:
        return report("invalid_spec", schema_problems(error))

    sources = load_sources(workspace)
    unknown = [{"check": "source_id", "slide_id": s.id, "detail": f"unknown source id: {i}"}
               for s in outline.slides for i in s.source_ids if i not in sources]
    if unknown:
        return report("invalid_spec", unknown)

    try:
        presentation, problems = build_presentation(outline, sources)
        output.parent.mkdir(parents=True, exist_ok=True)
        presentation.save(str(output))
        problems += verify_file(output, outline)
        count = len(Presentation(str(output)).slides)
    except Exception as error:  # the agent must get a clear failure, never a false success
        return report("failed", [{"check": "build", "slide_id": None, "detail": f"{type(error).__name__}: {error}"}])
    shutil.copyfile(spec_file, output.with_suffix(".spec.json"))
    return report("needs_fix" if problems else "ok", problems, "/" + str(output.relative_to(workspace.resolve())), count)


def make_build_deck(workspace: Path, output_dir: Path):
    """Create the agent tool, fixed to one workspace and one output folder."""

    @tool
    def build_deck(spec_path: str, output_name: str) -> dict:
        """Build one complete PowerPoint deck from an outline JSON file, then reopen and verify it.

        Args:
            spec_path: Workspace path of the outline, for example /runs/<run>/outline.json.
            output_name: Bare file name with a version, for example deck_v1.pptx. Existing files are not overwritten.
        """
        return build_deck_file(workspace, output_dir, spec_path, output_name)

    return build_deck
