"""Part 2: schema, path rules and builder (no API calls)."""

import json
import shutil
from pathlib import Path

import pytest
from pptx import Presentation

from deck.checks import plain
from deck.tools import build_deck_file, make_build_deck

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "tests/fixtures/sample_outline.json").read_text(encoding="utf-8"))


@pytest.fixture
def workspace(tmp_path):
    folder = tmp_path / "workspace"
    (folder / "runs/r1").mkdir(parents=True)
    shutil.copy(ROOT / "workspace/sources.json", folder)
    return folder


def build(workspace, outline=None, name="deck_v1.pptx", spec="/runs/r1/outline.json"):
    (workspace / "runs/r1/outline.json").write_text(json.dumps(outline or SAMPLE, ensure_ascii=False), encoding="utf-8")
    return build_deck_file(workspace, workspace / "runs/r1", spec, name)


def sample():
    return json.loads(json.dumps(SAMPLE))


def test_one_call_builds_all_slides(workspace):
    result = build(workspace)
    assert result["status"] == "ok", result["problems"]
    assert result["slide_count"] == len(SAMPLE["slides"])
    path = workspace / result["path"].lstrip("/")
    slides = list(Presentation(str(path)).slides)
    assert [plain(s.shapes.title.text_frame.text) for s in slides] == [plain(s["title"]) for s in SAMPLE["slides"]]
    assert json.loads(path.with_suffix(".spec.json").read_text(encoding="utf-8")) == SAMPLE


def test_code_is_written_unchanged(workspace):
    path = workspace / build(workspace)["path"].lstrip("/")
    texts = [sh.text_frame.text for s in Presentation(str(path)).slides for sh in s.shapes if sh.name == "code:main"]
    assert texts == [s["code"] for s in SAMPLE["slides"] if s["type"] == "code"]


@pytest.mark.parametrize("name", ["../x.pptx", "/tmp/x.pptx", "a/b.pptx", "..", "x.txt", "", "a\\b.pptx", ".pptx"])
def test_bad_output_names_are_rejected(workspace, name):
    result = build(workspace, name=name)
    assert result["status"] == "rejected_path"
    assert not list(workspace.parent.rglob("*.pptx"))


@pytest.mark.parametrize("spec", ["../secret.json", "/../secret.json", "/etc/passwd", "/runs/r1/missing.json", "/link/secret.json"])
def test_bad_spec_paths_are_rejected(workspace, spec):
    (workspace.parent / "secret.json").write_text(json.dumps(SAMPLE), encoding="utf-8")
    (workspace / "link").symlink_to(workspace.parent)
    assert build(workspace, spec=spec)["status"] == "rejected_path"


def test_existing_version_is_not_overwritten(workspace):
    first = build(workspace)
    before = (workspace / first["path"].lstrip("/")).read_bytes()
    assert build(workspace)["status"] == "rejected_path"
    assert (workspace / first["path"].lstrip("/")).read_bytes() == before
    assert build(workspace, name="deck_v2.pptx")["status"] == "ok"


def test_bad_specs_build_nothing(workspace):
    broken_code, duplicate, bad_source, bad_dependency = sample(), sample(), sample(), sample()
    broken_code["slides"][4]["code"] = "def broken(:"
    duplicate["slides"][1]["id"] = duplicate["slides"][0]["id"]
    bad_source["slides"][0]["source_ids"] = ["made_up"]
    bad_dependency["slides"][4]["depends_on"] = ["sources"]
    for outline, words in ((broken_code, "syntax error"), (duplicate, "duplicate slide id"),
                           (bad_source, "unknown source id"), (bad_dependency, "do not come before")):
        result = build(workspace, outline)
        assert result["status"] == "invalid_spec"
        assert words in result["problems"][0]["detail"]
    assert not list(workspace.rglob("*.pptx"))


def test_long_text_is_reported_not_hidden(workspace):
    outline = sample()
    outline["slides"][5]["limitation"] = "מגבלה ארוכה מאוד שלא נכנסת בכרטיס " * 12
    outline["slides"][4]["code"] = "x = '" + "a" * 90 + "'"
    result = build(workspace, outline)
    assert result["status"] == "needs_fix"
    assert {(p["slide_id"], p["check"]) for p in result["problems"]} >= {("l2-result", "text_overflow"), ("l2-code", "code_line_too_long")}


def test_inline_code_does_not_wrap_and_stays_ltr(workspace):
    path = workspace / build(workspace)["path"].lstrip("/")
    runs = [r for s in Presentation(str(path)).slides for sh in s.shapes if sh.name == "he:body"
            for p in sh.text_frame.paragraphs for r in p.runs if r.font.name == "Courier New"]
    assert runs
    assert all(r.text[0] == r.text[-1] == "\u200e" and " " not in r.text for r in runs)


def test_loop_must_return_to_an_earlier_node(workspace):
    outline = sample()
    outline["slides"][3]["loop_to"] = 2
    assert build(workspace, outline)["status"] == "invalid_spec"


def test_agent_tool_returns_the_report(workspace):
    build(workspace, name="deck_v1.pptx")
    tool = make_build_deck(workspace, workspace / "runs/r1")
    result = tool.invoke({"spec_path": "/runs/r1/outline.json", "output_name": "deck_v2.pptx"})
    assert result["status"] == "ok" and result["path"] == "/runs/r1/deck_v2.pptx"
