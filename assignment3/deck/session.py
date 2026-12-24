"""One generation session: enforces the repair limit in code and writes a report for every build."""

import json
import shutil
from collections import Counter
from pathlib import Path

from langchain_core.tools import tool

from deck.paths import PathRejected, resolve_spec
from deck.tools import build_deck_file

MAX_REPAIRS = 2          # repair builds after the first saved deck
MAX_SAME_REFUSAL = 3     # calls that saved nothing, per status (invalid_spec, rejected_path, failed)


def spec_changes(before: dict, after: dict) -> list:
    """What changed between two outlines, slide by slide."""
    old, new = ({s["id"]: s for s in spec["slides"]} for spec in (before, after))
    changes = [{"slide_id": i, "change": "removed"} for i in old if i not in new]
    for slide_id, slide in new.items():
        if slide_id not in old:
            changes.append({"slide_id": slide_id, "change": "added"})
            continue
        fields = {k: {"before": old[slide_id].get(k), "after": slide.get(k)}
                  for k in {**old[slide_id], **slide} if old[slide_id].get(k) != slide.get(k)}
        if fields:
            changes.append({"slide_id": slide_id, "change": "edited", "fields": fields})
    if [i for i in old if i in new] != [i for i in new if i in old]:
        changes.append({"slide_id": None, "change": "reordered"})
    return changes


class BuildSession:
    def __init__(self, workspace: Path, run_dir: Path, brief: dict):
        self.workspace, self.run_dir, self.brief = workspace, run_dir, brief
        self.rounds, self.refused = [], Counter()

    @property
    def last(self):
        return self.rounds[-1] if self.rounds else None

    def _stop_reason(self):
        if self.last and self.last["status"] == "ok":
            return "the deck already passed every check"
        if len(self.rounds) > MAX_REPAIRS:
            return f"the limit of {MAX_REPAIRS} repair rounds is used up"
        for status, count in self.refused.items():
            if count >= MAX_SAME_REFUSAL:
                return f"{count} calls ended with {status}"
        return None

    def build(self, spec_path: str, output_name: str) -> dict:
        reason = self._stop_reason()
        if reason:
            return {"status": "stopped", "path": None, "slide_count": 0,
                    "problems": self.last["problems"] if self.last else [],
                    "message": f"No build: {reason}. Write the final report now."}
        if self._outside_run(spec_path):
            result = {"status": "rejected_path", "path": None, "slide_count": 0, "problems": [
                {"check": "path", "slide_id": None, "detail": "spec_path must be an outline written in this run"}]}
        else:
            result = build_deck_file(self.workspace, self.run_dir, spec_path, output_name, self.brief)
        if result["status"] in ("ok", "needs_fix"):
            self._report_round(result, output_name)
            result["repair_rounds_left"] = MAX_REPAIRS + 1 - len(self.rounds)
        else:
            self._report_refusal(result, spec_path, output_name)
        return result

    def _outside_run(self, spec_path: str) -> bool:
        """True for an existing outline of another run. Bad or missing paths are reported by build_deck_file."""
        try:
            return not resolve_spec(self.workspace, spec_path).is_relative_to(self.run_dir.resolve())
        except PathRejected:
            return False

    def _report_round(self, result, output_name):
        spec_file = (self.run_dir / output_name).with_suffix(".spec.json")
        spec, previous = json.loads(spec_file.read_text(encoding="utf-8")), self.last
        key = lambda p: (p["check"], p["slide_id"])  # noqa: E731
        now = {key(p) for p in result["problems"]}
        before = {key(p) for p in previous["problems"]} if previous else set()
        entry = {
            "round": len(self.rounds), "kind": "repair" if previous else "first build", "file": output_name, "spec": spec_file.name,
            "status": result["status"], "slide_count": result["slide_count"], "problems": result["problems"],
            "failed_checks": sorted(name for name, state in result.get("checks", {}).items() if state == "failed"),
        }
        if previous:
            old = json.loads((self.run_dir / previous["spec"]).read_text(encoding="utf-8"))
            entry["changed"] = spec_changes(old, spec)
            entry["recheck"] = {name: [{"check": c, "slide_id": s} for c, s in sorted(group, key=str)]
                                for name, group in (("fixed", before - now), ("still_failing", before & now), ("new", now - before))}
        self.rounds.append(entry)
        self._write(f"round_{entry['round']}.json", entry)

    def _report_refusal(self, result, spec_path, output_name):
        status = result["status"]
        self.refused[status] += 1
        name = f"{status}_{self.refused[status]}"
        self._write(f"{name}.json", {"requested_file": output_name, **result})
        if status != "rejected_path":
            try:
                shutil.copyfile(resolve_spec(self.workspace, spec_path), self.run_dir / f"{name}.spec.json")
            except PathRejected:
                pass

    def _write(self, name, data):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def final_status(self) -> dict:
        """Decided from the last saved file and its checks, never from what the model says."""
        if not self.last:
            return {"status": "no_deck", "file": None, "repair_rounds": 0, "refused_calls": dict(self.refused), "remaining_problems": []}
        return {"status": self.last["status"], "file": self.last["file"], "repair_rounds": len(self.rounds) - 1,
                "refused_calls": dict(self.refused), "remaining_problems": self.last["problems"]}

    def as_tool(self):
        @tool
        def build_deck(spec_path: str, output_name: str) -> dict:
            """Build one complete PowerPoint deck from an outline JSON file, then reopen and check it.

            Args:
                spec_path: Workspace path of the outline JSON file.
                output_name: Bare .pptx file name. Existing files are not overwritten.
            """
            return self.build(spec_path, output_name)

        return build_deck
