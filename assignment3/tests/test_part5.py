"""Part 5: limits, reports, permissions and trace, tested with a scripted model (no API calls)."""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from deck.agent import SKILL_PATH, SYSTEM_PROMPT, TASK, generate
from deck.session import BuildSession

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from full_outline import full_outline  # noqa: E402


class Scripted(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def workspace(tmp_path):
    shutil.copytree(ROOT / "workspace", tmp_path / "w", ignore=shutil.ignore_patterns("runs", "__pycache__"))
    return tmp_path / "w"


@pytest.fixture
def session(workspace):
    (workspace / "runs/t").mkdir(parents=True)
    return BuildSession(workspace, workspace / "runs/t", json.loads((workspace / "brief.json").read_text(encoding="utf-8")))


def save(workspace, outline):
    (workspace / "runs/t/outline.json").write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")


def broken():
    outline = copy.deepcopy(full_outline())
    outline["slides"][1]["bullets"] = ["מילה " * 40, "נקודה"]
    return outline


def test_two_repairs_then_stop(session, workspace):
    save(workspace, broken())
    assert [session.build("/runs/t/outline.json", f"deck_v{n}.pptx")["status"] for n in range(1, 5)] == ["needs_fix"] * 3 + ["stopped"]
    final = session.final_status()
    assert final["status"] == "needs_fix" and final["repair_rounds"] == 2 and final["remaining_problems"]
    assert not (workspace / "runs/t/deck_v4.pptx").exists()


def test_round_report_says_what_changed_and_what_was_fixed(session, workspace):
    save(workspace, broken())
    session.build("/runs/t/outline.json", "deck_v1.pptx")
    save(workspace, full_outline())
    session.build("/runs/t/outline.json", "deck_v2.pptx")
    report = json.loads((workspace / "runs/t/round_1.json").read_text(encoding="utf-8"))
    assert report["status"] == "ok" and [c["slide_id"] for c in report["changed"]] == ["goals"]
    assert {"check": "text_overflow", "slide_id": "goals"} in report["recheck"]["fixed"]
    assert session.build("/runs/t/outline.json", "deck_v3.pptx")["status"] == "stopped"


def test_invalid_spec_is_limited_and_never_a_success(session, workspace):
    save(workspace, {"title": "x"})
    assert [session.build("/runs/t/outline.json", "deck_v1.pptx")["status"] for _ in range(4)] == ["invalid_spec"] * 3 + ["stopped"]
    assert session.final_status()["status"] == "no_deck"


def test_outline_of_another_run_is_refused(session, workspace):
    (workspace / "runs/old").mkdir()
    (workspace / "runs/old/outline.json").write_text(json.dumps(full_outline(), ensure_ascii=False), encoding="utf-8")
    assert session.build("/runs/old/outline.json", "deck_v1.pptx")["status"] == "rejected_path"
    assert session.final_status()["status"] == "no_deck" and not (workspace / "runs/t/deck_v1.pptx").exists()


def call(name, n, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"c{n}"}])


def test_agent_run_permissions_trace_and_status(workspace):
    (workspace / "runs/old").mkdir(parents=True)
    (workspace / "runs/old/outline.json").write_text("SECRET-OLD", encoding="utf-8")
    shutil.copytree(workspace / "runs/old", workspace / "rebuilds/old")
    outline = json.dumps(full_outline(), ensure_ascii=False)
    script = [call("read_file", 1, file_path=SKILL_PATH),
              call("read_file", 2, file_path="/runs/old/outline.json"),
              call("read_file", 7, file_path="/rebuilds/old/outline.json"),
              call("write_file", 3, file_path="/examples/measured_outputs.json.new", content="x"),
              call("edit_file", 4, file_path="/brief.json", old_string="22", new_string="3"),
              call("write_file", 5, file_path="/runs/new/outline.json", content=outline),
              call("build_deck", 6, spec_path="/runs/new/outline.json", output_name="deck_v1.pptx"),
              AIMessage("done")]
    report = generate(workspace, "new", Scripted(messages=iter(script)), "scripted")
    assert report["error"] is None and report["status"] == "ok" and report["file"] == "deck_v1.pptx"
    text = (workspace / "runs/new/trace.jsonl").read_text(encoding="utf-8")
    tools = [e for e in map(json.loads, text.splitlines()) if e["event"] == "tool_call"]
    assert [e["ok"] for e in tools] == [True, False, False, False, False, True, True]
    assert "SECRET-OLD" not in text and "slide_count" not in json.dumps(tools[4])
    assert json.loads((workspace / "brief.json").read_text(encoding="utf-8"))["slide_count"] == 22
    evidence = report["skill_evidence"]
    assert evidence["read_before_writing"]
    assert not any(evidence["rules_only_in_the_skill"].values())  # this test outline did not come from the Skill


def test_model_call_limit_ends_the_run_without_success(workspace):
    script = (call("read_file", n, file_path="/brief.json") for n in range(100))
    report = generate(workspace, "loop", Scripted(messages=script), "scripted")
    assert report["usage"]["model_calls"] == 40 and report["status"] == "no_deck"


def test_prompt_does_not_repeat_rules_that_prove_the_skill():
    prompt = SYSTEM_PROMPT + TASK
    assert not any(word in prompt for word in ("mechanism", "לעומת", "l1-", "deck_v", "RTL"))
