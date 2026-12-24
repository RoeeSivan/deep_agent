"""Part 6: the submitted files. The code on the slides is executed with a scripted model (no API calls)."""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from deck.checks import check_deck, load_measured
from deck.schema import Outline
from deck.tools import load_sources

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "workspace/examples")]
from run_examples import ScriptedModel, ask, lookup  # noqa: E402

OUTPUT = ROOT / "output"
OUTLINE = json.loads((OUTPUT / "outline.json").read_text(encoding="utf-8"))
BRIEF = json.loads((ROOT / "workspace/brief.json").read_text(encoding="utf-8"))


def trace(messages):
    return " -> ".join(m.type + (f"[{m.tool_calls[0]['name']}]" if getattr(m, "tool_calls", None) else "") for m in messages)


REPLIES = {
    1: [lookup(), AIMessage("a")],
    2: [lookup(), AIMessage("a")],
    3: [lookup(), AIMessage("a"), AIMessage("b")],
    4: [ask("write_todos", "c0", todos=[{"content": "plan", "status": "in_progress"}]), lookup(),
        ask("write_file", "c2", file_path="/study_guide.md", content="# CS420"), AIMessage("done")],
}


@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_slide_code_runs_and_gives_the_output_on_the_slide(level, tmp_path, monkeypatch):
    from typing import Annotated
    from typing_extensions import TypedDict
    slide = next(s for s in OUTLINE["slides"] if s["id"] == f"l{level}-code")
    model = ScriptedModel(replies=REPLIES[level], seen=[])
    monkeypatch.setattr("langchain_openai.ChatOpenAI", lambda **_: model)
    given = {"model": model, "FOLLOW_UP": "וכמה נקודות זכות יש בו?", "TASK": "מדריך", "root_dir": tmp_path,
             "Annotated": Annotated, "TypedDict": TypedDict}
    scope = {name: given[name] for name in slide.get("given", [])}
    exec(compile(slide["code"], slide["id"], "exec"), scope)
    messages = scope["messages"] if level == 1 else scope["result"]["messages"]
    shown = " ".join(slide["expected_output"].split())
    assert shown.startswith(trace(messages))
    if "messages_seen_per_model_call" in shown:
        assert shown.endswith(str(model.seen))
    assert level != 4 or (tmp_path / "study_guide.md").is_file()


def test_submitted_deck_passes_every_check():
    report = check_deck(OUTPUT / "four_levels_he.pptx", Outline.model_validate(OUTLINE), load_sources(ROOT / "workspace"),
                        BRIEF, load_measured(ROOT / "workspace"))
    assert report["problems"] == [] and len(report["checks"]) == 16


def test_submitted_files_are_the_files_of_the_run():
    record = json.loads((OUTPUT / "export.json").read_text(encoding="utf-8"))
    run = ROOT / "workspace/runs" / record["run_id"]
    for name, key in (("four_levels_he.pptx", "pptx_sha256"), ("four_levels_he.pdf", "pdf_sha256")):
        assert hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest() == record[key]
    assert (OUTPUT / "four_levels_he.pptx").read_bytes() == (run / record["source_file"]).read_bytes()
    assert OUTLINE == json.loads((run / "outline.json").read_text(encoding="utf-8"))
    assert record["pdf_pages"] == record["slides"] == 22
