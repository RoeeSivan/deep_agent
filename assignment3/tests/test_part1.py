"""Part 1: the example code and the sources are sound (no API calls)."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_examples import GUIDE, run_all  # noqa: E402

WORKSPACE = ROOT / "workspace"


def test_examples_match_saved_outputs():
    saved = json.loads((WORKSPACE / "examples/measured_outputs.json").read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(run_all()))
    assert fresh == saved
    assert fresh["level4"]["files"] == {"study_guide.md": GUIDE}
    for level in ("level1", "level2", "level3", "level4"):
        tool_text = [m["content"] for m in fresh[level]["messages"] if m["type"] == "tool"]
        assert any('"prerequisites": ["CS201", "CS310"]' in text for text in tool_text)


def test_sources_are_complete_and_notes_cite_known_ids():
    sources = json.loads((WORKSPACE / "sources.json").read_text(encoding="utf-8"))["sources"]
    ids = [s["id"] for s in sources]
    assert len(ids) == len(set(ids))
    assert all(s[k] for s in sources for k in ("id", "title", "url", "type", "checked"))
    notes = (WORKSPACE / "sources/notes.md").read_text(encoding="utf-8")
    cited = {i.strip() for group in re.findall(r"\[([a-z0-9_, ]+)\]", notes) for i in group.split(",")}
    assert cited and cited <= set(ids)
