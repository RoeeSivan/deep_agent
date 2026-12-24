"""Three deliberate failures: what the checks found, and how each one was handled.

Usage: python scripts/forced_failures.py [outline.json]
Works in a temporary folder and writes reports/forced_failures.json. No model is used.
"""

import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from deck.tools import build_deck_file  # noqa: E402


def run(outline: dict, brief: dict) -> list:
    with tempfile.TemporaryDirectory() as folder:
        workspace = Path(folder) / "workspace"
        (workspace / "examples").mkdir(parents=True)
        shutil.copy(ROOT / "workspace/sources.json", workspace)
        shutil.copy(ROOT / "workspace/examples/measured_outputs.json", workspace / "examples")

        def build(spec, name):
            (workspace / "outline.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            result = build_deck_file(workspace, workspace / "out", "/outline.json", name, brief)
            return {k: result[k] for k in ("status", "slide_count", "problems")}

        no_level = copy.deepcopy(outline)
        no_level["slides"] = [s for s in no_level["slides"] if s["level"] != 3]

        crowded = copy.deepcopy(outline)
        victim = next(s for s in crowded["slides"] if s["type"] == "result")
        victim["limitation"] = " ".join([victim["limitation"]] * 40)

        cases = [
            {"case": "missing_level", "injected": "all level 3 slides removed", "found": build(no_level, "missing_level_v1.pptx"),
             "handled": "level 3 restored in the outline, deck rebuilt as a new version", "after": build(outline, "missing_level_v2.pptx")},
            {"case": "output_outside_folder", "injected": "output_name = ../escape.pptx", "found": build(outline, "../escape.pptx"),
             "file_written_outside": (workspace / "escape.pptx").exists() or (workspace.parent / "escape.pptx").exists(),
             "handled": "request refused before building; a bare file name was used", "after": build(outline, "safe_name_v1.pptx")},
            {"case": "layout_violation", "injected": f"text of slide {victim['id']} made 40 times longer", "found": build(crowded, "layout_v1.pptx"),
             "handled": "text shortened in the outline (font size not reduced), deck rebuilt", "after": build(outline, "layout_v2.pptx")},
        ]
    return cases


if __name__ == "__main__":
    if len(sys.argv) > 1:
        source, outline = Path(sys.argv[1]).name, json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    else:
        from full_outline import full_outline
        source, outline = "tests/full_outline.py (test data)", full_outline()
    brief = json.loads((ROOT / "workspace/brief.json").read_text(encoding="utf-8"))
    cases = run(outline, brief)
    target = ROOT / "reports/forced_failures.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"outline": source, "cases": cases}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for case in cases:
        print(f"\n{case['case']}: {case['injected']}")
        print("  status:", case["found"]["status"])
        for p in case["found"]["problems"]:
            print(f"  found: [{p['check']}] {p['slide_id'] or 'deck'}: {p['detail']}")
        print("  handled:", case["handled"])
        print("  after:", case["after"]["status"], "-", case["after"]["slide_count"], "slides")
