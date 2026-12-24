"""Run the four example levels locally, with no API call.

The model's replies are scripted, so its words are an illustration. What is really
measured: tool results, message order, graph routing, memory and the file on disk.
"""

import json
import sys
import tempfile
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

EXAMPLES = Path(__file__).resolve().parents[1] / "workspace" / "examples"
sys.path.insert(0, str(EXAMPLES))

import level1_building_blocks as level1  # noqa: E402
import level2_stategraph as level2  # noqa: E402
import level3_create_agent as level3  # noqa: E402
import level4_deep_agent as level4  # noqa: E402

ANSWER = "דרישות הקדם של CS420 הן CS201 ו-CS310."
GUIDE = "# מדריך לימוד: CS420\n\n1. כלים\n2. גרפים\n3. Skills\n"


class ScriptedModel(BaseChatModel):
    """Returns prepared replies in order and records how many messages it saw."""

    replies: list
    seen: list = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(len(messages))
        reply = self.replies[len(self.seen) - 1]
        return ChatResult(generations=[ChatGeneration(message=reply)])


def ask(name, call_id, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


def lookup():
    return ask("get_course", "call_1", course_id="CS420")


def describe(messages):
    rows = []
    for m in messages:
        calls = [c["name"] for c in getattr(m, "tool_calls", None) or []]
        rows.append({"type": m.type, "tool_calls": calls, "content": m.text})
    return rows


def trace(rows):
    """One line that shows who acted, in order."""
    return " -> ".join(f"{r['type']}[{', '.join(r['tool_calls'])}]" if r["tool_calls"] else r["type"] for r in rows)


def run_all() -> dict:
    out = {}
    for name, module in (("level1", level1), ("level2", level2)):
        out[name] = {"messages": describe(module.run(ScriptedModel(replies=[lookup(), AIMessage(ANSWER)], seen=[])))}
    model = ScriptedModel(replies=[lookup(), AIMessage(ANSWER), AIMessage("3 נקודות זכות.")], seen=[])
    out["level3"] = {"messages": describe(level3.run(model)), "messages_seen_per_model_call": model.seen}
    with tempfile.TemporaryDirectory() as root:
        todos = [{"content": "קריאת הקטלוג", "status": "in_progress"}, {"content": "כתיבת המדריך", "status": "pending"}]
        replies = [ask("write_todos", "call_0", todos=todos), lookup(),
                   ask("write_file", "call_2", file_path="/study_guide.md", content=GUIDE), AIMessage("המדריך נשמר.")]
        messages = level4.run(ScriptedModel(replies=replies, seen=[]), root)
        out["level4"] = {"messages": describe(messages),
                         "files": {p.name: p.read_text(encoding="utf-8") for p in Path(root).glob("*.md")}}
    for result in out.values():
        result["trace"] = trace(result["messages"])
    return {"note": "Assistant text is scripted (illustration). Tool results, routing, memory and files are measured.", **out}


if __name__ == "__main__":
    target = EXAMPLES / "measured_outputs.json"
    data = run_all()
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for level in ("level1", "level2", "level3", "level4"):
        print(f"{level}: {data[level]['trace']}")
    print("level3 messages seen per model call:", data["level3"]["messages_seen_per_model_call"])
    print("level4 files:", list(data["level4"]["files"]))
