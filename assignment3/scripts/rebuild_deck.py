"""Rebuild and check the deck from an existing outline. No model, no API key, no cost.

Usage: python scripts/rebuild_deck.py [outline.json]
The default outline is output/outline.json. Each rebuild goes to a new folder under workspace/rebuilds/;
the submitted files are never changed. Exit code 0 means that every check passed.
"""

import json
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deck.tools import build_deck_file  # noqa: E402

SUBMITTED = ROOT / "output/four_levels_he.pptx"
SUBMITTED_OUTLINE = ROOT / "output/outline.json"


def slide_parts(deck: Path) -> dict:
    """Slides and speaker notes as stored in the file, without archive dates."""
    with zipfile.ZipFile(deck) as archive:
        return {n: archive.read(n) for n in archive.namelist() if n.startswith(("ppt/slides/", "ppt/notesSlides/"))}


def rebuild(outline: Path = SUBMITTED_OUTLINE, workspace: Path = ROOT / "workspace") -> dict:
    folder = workspace / "rebuilds" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    shutil.copyfile(outline, folder / "outline.json")
    brief = json.loads((workspace / "brief.json").read_text(encoding="utf-8"))
    result = build_deck_file(workspace, folder, f"/rebuilds/{folder.name}/outline.json", "deck_v1.pptx", brief)
    if result["path"] and outline.read_bytes() == SUBMITTED_OUTLINE.read_bytes():
        result["same_slides_as_submitted"] = slide_parts(folder / "deck_v1.pptx") == slide_parts(SUBMITTED)
    return result


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit(__doc__)
    source = Path(sys.argv[1]) if len(sys.argv) == 2 else SUBMITTED_OUTLINE
    if not source.is_file():
        sys.exit(f"outline not found: {source}")
    report = rebuild(source)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["status"] == "ok" else 1)
