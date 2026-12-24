"""Part 7: rebuilding without a model, and what the README promises."""

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rebuild_deck import SUBMITTED, rebuild  # noqa: E402


def copy_workspace(tmp_path):
    return Path(shutil.copytree(ROOT / "workspace", tmp_path / "workspace", ignore=shutil.ignore_patterns("runs", "rebuilds")))


def test_rebuild_needs_no_key_and_gives_the_submitted_slides(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    before = SUBMITTED.read_bytes()
    result = rebuild(workspace=copy_workspace(tmp_path))
    assert result["status"] == "ok" and result["slide_count"] == 22
    assert len(result["checks"]) == 16 and result["same_slides_as_submitted"] is True
    assert SUBMITTED.read_bytes() == before


def test_rebuild_reports_a_bad_outline(tmp_path):
    outline = json.loads((ROOT / "output/outline.json").read_text(encoding="utf-8"))
    outline["slides"] = [s for s in outline["slides"] if s["level"] != 3]
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(outline, ensure_ascii=False), encoding="utf-8")
    result = rebuild(bad, copy_workspace(tmp_path))
    assert result["status"] != "ok" and result["problems"]
    assert "same_slides_as_submitted" not in result


def test_readme_links_and_scripts_exist():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = [t for t in re.findall(r"\]\(([^)#]+)\)", text) if not t.startswith("http")]
    targets += re.findall(r"python (scripts/\w+\.py)", text)
    assert targets and [t for t in targets if not (ROOT / t).exists()] == []
