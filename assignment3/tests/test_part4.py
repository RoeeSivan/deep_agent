"""Part 4: the Skill loads through the agent's backend, and its rules match the real schema, checks and layout."""

import json
import re
import shutil
from pathlib import Path

from deepagents.backends import FilesystemBackend
from deepagents.middleware.skills import SkillsMiddleware

from deck import schema
from deck.checks import CHECKS, REQUIRED_ROLES
from deck.tools import build_deck_file

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "workspace/skills/four-levels-he-deck"
TEXT = {p.name: p.read_text(encoding="utf-8") for p in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]}


def words(length):
    """Realistic Hebrew text of exactly this length."""
    return ("הסבר על `invoke()` עם טקסט ברור " * 9)[:length - 1].replace("`", "") + "ת"


def test_agent_backend_finds_the_skill():
    backend = FilesystemBackend(root_dir=ROOT / "workspace", virtual_mode=True)
    update = SkillsMiddleware(backend=backend, sources=["/skills/"]).before_agent({}, None, {})
    (skill,) = update["skills_metadata"]
    assert skill["name"] == SKILL.name == "four-levels-he-deck"
    assert skill["path"] == "/skills/four-levels-he-deck/SKILL.md"
    assert "Hebrew" in skill["description"] and len(skill["description"]) <= 1024


def test_default_read_returns_whole_files():
    """read_file returns 100 lines by default; no rule may be hidden after that."""
    assert all(len(text.splitlines()) <= 100 for text in TEXT.values())


def test_references_exist():
    named = set(re.findall(r"references/([\w-]+\.md)", TEXT["SKILL.md"]))
    assert named == set(TEXT) - {"SKILL.md"}


def test_schema_reference_names_every_field_and_role():
    models = [schema.Outline, schema.Node, *(getattr(schema, n) for n in dir(schema) if n.endswith("Slide") and n != "Slide")]
    fields = {name for model in models for name in model.model_fields}
    missing = {f for f in fields if f"`{f}`" not in TEXT["outline-schema.md"]}
    assert not missing
    assert all(f"`{role}`" in TEXT["outline-schema.md"] for role in REQUIRED_ROLES)


def test_repair_guide_covers_every_problem_the_tool_can_return():
    names = {name for _, name, _ in CHECKS} | {"schema", "source_id", "path", "build", "code_line_too_long"}
    assert not {n for n in names if f"`{n}`" not in TEXT["repair-guide.md"]}


def test_texts_at_the_documented_limits_fit(tmp_path):
    example = json.loads(re.search(r"```json\n(.*?)```", TEXT["outline-schema.md"], re.S).group(1))
    slides = [example]

    def add(type, **fields):
        slides.append({"id": f"s{len(slides)}", "type": type, "title": words(45), "level": 1, "topic": words(30),
                       "notes": example["notes"], "source_ids": ["examples"], **fields})

    line = "x = '" + "a" * 56 + "'"
    assert len(line) == 62
    add("title", subtitle=words(110))
    add("explain", bullets=[words(90)] * 5, api=["a" * 30] * 6)
    add("code", code="\n".join([line] * 19), code_origin="new_example", depends_on=[], given=["get_course", "model", "QUESTION", "agent"],
        input=words(55), expected_output="\n".join(["a" * 34] * 4), output_kind="illustration", explanation=[words(50)] * 2)
    add("result", output="\n".join(["a" * 95] * 5), output_kind="illustration", limitation=words(100), use_case=words(100),
        saved=words(100), developer_owns=words(100))
    add("table", headers=[words(12)] * 5, rows=[[words(35)] * 5] * 4)
    add("table", headers=[words(12)] * 5, rows=[[words(18)] * 5] * 7)
    add("diagram", kind="flow", nodes=[{"label": "a" * 18, "caption": words(45)}] * 4, takeaway=words(85))
    add("diagram", kind="stack", nodes=[{"label": "create_deep_agent", "caption": words(90)}] * 5, takeaway=words(85))
    shutil.copy(ROOT / "workspace/sources.json", tmp_path)
    outline = {"title": "בדיקת גבולות", "language": "he", "scenario": "בדיקה", "slides": slides}
    (tmp_path / "outline.json").write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")
    result = build_deck_file(tmp_path, tmp_path / "out", "/outline.json", "limits_v1.pptx")
    assert result["status"] == "ok", result["problems"]
