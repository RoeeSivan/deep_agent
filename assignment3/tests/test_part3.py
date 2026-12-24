"""Part 3: every acceptance check passes on a good deck and fails on a damaged one (no API calls)."""

import json
import shutil
import sys
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches, Pt

from deck.checks import CHECKS, check_deck, load_measured
from deck.schema import Outline
from deck.tools import build_deck_file, load_sources

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]

from forced_failures import run as run_forced_failures  # noqa: E402
from full_outline import full_outline  # noqa: E402

BRIEF = json.loads((ROOT / "workspace/brief.json").read_text(encoding="utf-8"))


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "examples").mkdir()
    shutil.copy(ROOT / "workspace/sources.json", tmp_path)
    shutil.copy(ROOT / "workspace/examples/measured_outputs.json", tmp_path / "examples")
    return tmp_path


def build(workspace, outline):
    (workspace / "outline.json").write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")
    return build_deck_file(workspace, workspace / "out", "/outline.json", "deck_v1.pptx", BRIEF)


def failed(result):
    return {p["check"] for p in result["problems"]}


def slide(outline, slide_id):
    return next(s for s in outline["slides"] if s["id"] == slide_id)


def test_good_deck_passes_every_check_and_saves_a_report(workspace):
    result = build(workspace, full_outline())
    assert result["status"] == "ok", result["problems"]
    assert result["slide_count"] == 22
    assert set(result["checks"]) == {name for _, name, _ in CHECKS}
    report = json.loads((workspace / "out/deck_v1.checks.json").read_text(encoding="utf-8"))
    assert report["kind"] == "deterministic" and all(c["evidence"] for c in report["checks"])


def drop(slide_id):
    return lambda o: o["slides"].remove(slide(o, slide_id))


def put(slide_id, field, value):
    return lambda o: slide(o, slide_id).update({field: value})


@pytest.mark.parametrize("damage, check", [
    (drop("choice"), "slide_count"),
    (put("l2-result", "level", 0), "levels"),
    (lambda o: o["slides"].insert(3, o["slides"].pop(14)), "levels"),
    (put("l4-code", "topic", "רתמת סוכן"), "levels"),
    (put("goals", "role", None), "required_parts"),
    (put("comparison", "role", "summary"), "required_parts"),
    (put("l3-code", "code", "agent = 1"), "shared_scenario"),
    (lambda o: slide(o, "l2-code").update(code=slide(o, "l2-code")["code"].replace("graph = builder.compile()", "")), "shared_scenario"),
    (put("goals", "notes", "קצר מדי"), "notes"),
    (put("goals", "notes", "https://docs.langchain.com " * 25), "notes"),
    (put("goals", "source_ids", ["pptx"]), "sources"),
    (put("goals", "bullets", ["TODO", "נקודה"]), "placeholders"),
    (put("l3-code", "code", "from langchain.agents import magic_agent\nmagic_agent(get_course)"), "code"),
    (put("l3-code", "code", "import requests\nrequests.get(get_course)"), "code"),
    (put("l3-code", "given", ["get_course"]), "code"),
    (put("l3-code", "expected_output", '"prerequisites": ["CS999"]'), "measured_output"),
    (put("l3-result", "output_kind", "measured"), "measured_output"),
    (put("goals", "bullets", ["מילה " * 40, "נקודה"]), "text_overflow"),
])
def test_damaged_outline_is_caught(workspace, damage, check):
    outline = full_outline()
    damage(outline)
    result = build(workspace, outline)
    assert result["status"] == "needs_fix"
    assert check in failed(result)


def test_the_word_todo_list_is_not_a_placeholder(workspace):
    outline = full_outline()
    slide(outline, "goals")["bullets"] = ["`write_todos` יוצר todo list", "נקודה"]
    assert build(workspace, outline)["status"] == "ok"


def test_real_memory_counts_are_measured(workspace):
    outline = full_outline()
    slide(outline, "l3-result").update(output="messages_seen_per_model_call:\n[2, 4, 6]", output_kind="measured")
    assert build(workspace, outline)["status"] == "ok"
    slide(outline, "l3-result")["output"] = "messages_seen_per_model_call: [2, 4, 8]"
    (workspace / "out/deck_v1.pptx").unlink()
    assert failed(build(workspace, outline)) == {"measured_output"}


def test_paths_and_notes_keep_their_order_in_hebrew(workspace):
    outline = full_outline()
    slide(outline, "l4-code")["input"] = "הכן מדריך ל-CS420 ושמור ב-/study_guide.md"
    slide(outline, "l4-code")["notes"] += " חובה לקרוא ל-`compile()`."
    result = build(workspace, outline)
    assert result["status"] == "ok", result["problems"]
    page = Presentation(str(workspace / result["path"].lstrip("/"))).slides[13]
    assert "\u200e/study_guide.md\u200e" in next(s for s in page.shapes if s.name == "he:input").text_frame.text
    notes = page.notes_slide.notes_text_frame.text
    assert "`" not in notes and "\u200ecompile()\u200e" in notes


def test_a_list_of_english_names_keeps_hebrew_order(workspace):
    outline = full_outline()
    slide(outline, "goals")["bullets"][0] = "הרמות: `StateGraph`, `create_agent`"
    slide(outline, "l2-code")["input"] = "invoke עם השאלה: דרישות CS420"
    page = Presentation(str(workspace / build(workspace, outline)["path"].lstrip("/")))
    assert "\u200eStateGraph\u200e\u200f, \u200f\u200ecreate_agent" in _shape(page, 1, "he:body").text_frame.paragraphs[0].text
    assert _shape(page, 7, "he:input")


def _shape(presentation, index, name):
    return next(s for s in presentation.slides[index].shapes if s.name == name)


def _remove_last_slide(presentation):
    ids = presentation.slides._sldIdLst
    ids.remove(ids[-1])


def _set(target, name, value):
    setattr(target, name, value)


@pytest.mark.parametrize("damage, check", [
    (_remove_last_slide, "file_match"),
    (lambda p: _set(p.slides[1].shapes.title.text_frame, "text", "כותרת אחרת"), "file_match"),
    (lambda p: _set(p.slides[1].notes_slide.notes_text_frame, "text", ""), "file_match"),
    (lambda p: _set(_shape(p, 4, "code:main").text_frame, "text", "x = 1"), "file_match"),
    (lambda p: _set(_shape(p, 1, "he:body"), "left", Inches(9)), "bounds"),
    (lambda p: _shape(p, 1, "he:body").text_frame.paragraphs[0]._p.pPr.set("rtl", "0"), "direction"),
    (lambda p: _shape(p, 4, "code:main").text_frame.paragraphs[0]._p.pPr.set("rtl", "1"), "direction"),
    (lambda p: _set(_shape(p, 4, "code:main").text_frame.paragraphs[0].runs[0].font, "name", "Arial"), "direction"),
    (lambda p: _set(_shape(p, 1, "he:body").text_frame.paragraphs[0].runs[0].font, "size", Pt(9)), "font_size"),
    (lambda p: _set(_shape(p, 1, "he:body"), "height", Inches(0.2)), "text_overflow"),
    (lambda p: _set(_shape(p, 4, "code:main").text_frame, "text", "x" + "\n" * 16), "text_overflow"),  # empty lines are 18pt high
    (lambda p: _set(_shape(p, 1, "he:body").text_frame.paragraphs[0].runs[0], "text", "TODO"), "file_text"),
])
def test_damaged_file_is_caught(workspace, damage, check):
    """The outline is fine here; only the PPTX is damaged. The checks must look at the file itself."""
    outline = full_outline()
    path = workspace / build(workspace, outline)["path"].lstrip("/")
    presentation = Presentation(str(path))
    damage(presentation)
    presentation.save(str(path))
    report = check_deck(path, Outline.model_validate(outline), load_sources(workspace), BRIEF, load_measured(workspace))
    assert check in {p["check"] for p in report["problems"]}


def test_three_forced_failures():
    level, outside, layout = run_forced_failures(full_outline(), BRIEF)
    assert level["found"]["status"] == "needs_fix" and "levels" in failed(level["found"])
    assert outside["found"]["status"] == "rejected_path" and not outside["file_written_outside"]
    assert layout["found"]["status"] == "needs_fix" and "text_overflow" in failed(layout["found"])
    assert all(c["after"]["status"] == "ok" for c in (level, outside, layout))
