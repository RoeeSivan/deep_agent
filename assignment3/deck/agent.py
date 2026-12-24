"""The Deep Agent run: brief -> outline -> build_deck -> checks -> limited repair, with a reduced trace.

One agent, no sub-agents and no evaluator model, so every model call counts against one limit.
"""

import json
import time
from pathlib import Path

from deepagents import (FilesystemPermission, GeneralPurposeSubagentProfile, HarnessProfile, create_deep_agent,
                        register_harness_profile)
from deepagents.backends import FilesystemBackend
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware

from deck.session import MAX_REPAIRS, BuildSession

SKILL = "four-levels-he-deck"
SKILL_PATH = f"/skills/{SKILL}/SKILL.md"
MAX_MODEL_CALLS = 40
MAX_OUTPUT_TOKENS = 64000

SYSTEM_PROMPT = """You create teaching decks from a brief, working only with files in this workspace.
Before you start, read the full instructions of the skill that matches the request, and follow them.
build_deck is the only way to create a deck. Report only what the tools returned."""

TASK = """Create the deck described in /brief.json.
Write the outline to {outline} and build the deck from it."""


class Trace(AgentMiddleware):
    """Append one line per model call and tool call. Sizes and paths only: no prompts, file contents or keys."""

    def __init__(self, file: Path):
        super().__init__()
        self.file, self.started, self.events = file, time.time(), []

    def add(self, **event):
        event = {"step": len(self.events) + 1, "seconds": round(time.time() - self.started, 1), **event}
        self.events.append(event)
        with self.file.open("a", encoding="utf-8") as out:
            out.write(json.dumps(event, ensure_ascii=False) + "\n")

    def wrap_model_call(self, request, handler):
        response = handler(request)
        message = response.result[-1]
        usage = message.usage_metadata or {}
        details = usage.get("input_token_details") or {}
        self.add(event="model_call", input_tokens=usage.get("input_tokens", 0), cached_tokens=details.get("cache_read", 0),
                 output_tokens=usage.get("output_tokens", 0), stop_reason=message.response_metadata.get("stop_reason"),
                 requested_tools=[c["name"] for c in message.tool_calls])
        return response

    def wrap_tool_call(self, request, handler):
        name, args = request.tool_call["name"], request.tool_call["args"]
        result = handler(request)
        content = getattr(result, "content", "")
        event = {"event": "tool_call", "tool": name, "ok": getattr(result, "status", "success") != "error"}
        event |= {k: args[k] for k in ("file_path", "path", "pattern", "spec_path", "output_name", "offset", "limit") if k in args}
        if name == "write_file":
            event["characters_written"] = len(args.get("content", ""))
        if name == "build_deck":
            try:
                answer = json.loads(content)
                event |= {k: answer[k] for k in ("status", "slide_count")}
                event["failed"] = sorted({f"{p['check']}:{p['slide_id'] or 'deck'}" for p in answer["problems"]})
            except (ValueError, KeyError, TypeError):
                event["ok"] = False
        elif not event["ok"] or str(content).startswith("Error"):
            event |= {"ok": False, "error": str(content)[:200]}
        self.add(**event)
        return result


def permissions(run: str) -> list:
    """The agent may write one file, its outline, and may not read earlier runs or rebuilds. First match wins."""
    return [
        FilesystemPermission(operations=["write"], paths=[f"{run}/outline.json"]),
        FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
        FilesystemPermission(operations=["read"], paths=[run, f"{run}/**"]),
        FilesystemPermission(operations=["read"], paths=["/runs/**", "/rebuilds/**"], mode="deny"),
    ]


def make_model(name: str):
    from langchain_anthropic import ChatAnthropic
    # No general-purpose sub-agent and no shell tool: they are not needed, and every call stays in one trace.
    register_harness_profile("anthropic", HarnessProfile(
        excluded_tools=frozenset({"execute"}), general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)))
    return ChatAnthropic(model=name, max_tokens=MAX_OUTPUT_TOKENS, streaming=True, timeout=600, max_retries=2)


def skill_evidence(outline: dict | None, events: list) -> dict:
    """Was SKILL.md read before the outline was written, and do rules found only in the Skill appear in the product?"""
    def first(tool, **wanted):
        return next((e["step"] for e in events if e.get("tool") == tool and e["ok"] and all(e.get(k) == v for k, v in wanted.items())), None)

    read, wrote = first("read_file", file_path=SKILL_PATH), first("write_file")
    slides = {s["id"]: s for s in outline["slides"]} if outline else {}
    starts = {1: "מעל קריאת API ישירה:", 2: "לעומת הרמה הקודמת:", 3: "לעומת הרמה הקודמת:", 4: "לעומת הרמה הקודמת:"}
    return {
        "skill_read_at_step": read, "outline_written_at_step": wrote,
        "read_before_writing": bool(read and wrote and read < wrote),
        "references_read": sorted({e["file_path"].rsplit("/", 1)[1] for e in events
                                   if e.get("tool") == "read_file" and e["ok"] and f"{SKILL}/references/" in e.get("file_path", "")}),
        "rules_only_in_the_skill": {
            "level slide ids follow l<level>-mechanism/code/result": all(f"l{n}-{part}" in slides for n in range(1, 5) for part in ("mechanism", "code", "result")),
            "last mechanism bullet states the transition": all(
                slides.get(f"l{n}-mechanism", {}).get("bullets", [""])[-1].startswith(text) for n, text in starts.items()),
        },
    }


def generate(workspace: Path, run_id: str, model, model_name: str) -> dict:
    """Run the agent once in a new folder, workspace/runs/<run_id>, and return the run report."""
    run_dir, run = workspace / "runs" / run_id, f"/runs/{run_id}"
    run_dir.mkdir(parents=True)  # fails if the run already exists
    brief = json.loads((workspace / "brief.json").read_text(encoding="utf-8"))
    session, trace = BuildSession(workspace, run_dir, brief), Trace(run_dir / "trace.jsonl")
    agent = create_deep_agent(
        model=model,
        tools=[session.as_tool()],
        system_prompt=SYSTEM_PROMPT,
        skills=["/skills/"],
        backend=FilesystemBackend(root_dir=workspace, virtual_mode=True),
        permissions=permissions(run),
        middleware=[ModelCallLimitMiddleware(run_limit=MAX_MODEL_CALLS, exit_behavior="end"), trace],
    )
    error, answer = None, ""
    try:
        state = agent.invoke({"messages": [{"role": "user", "content": TASK.format(outline=f"{run}/outline.json")}]},
                             {"recursion_limit": 500})
        answer = state["messages"][-1].text
    except Exception as problem:  # keep the evidence of a broken run
        error = f"{type(problem).__name__}: {str(problem)[:300]}"

    calls = [e for e in trace.events if e["event"] == "model_call"]
    spec = run_dir / session.last["spec"] if session.last else None
    report = {
        "run_id": run_id, "model": model_name, **session.final_status(), "error": error,
        "limits": {"model_calls": MAX_MODEL_CALLS, "repair_rounds": MAX_REPAIRS},
        "usage": {"model_calls": len(calls), "evaluator_calls": 0, "seconds": round(time.time() - trace.started),
                  **{k: sum(c[k] for c in calls) for k in ("input_tokens", "cached_tokens", "output_tokens")}},
        "skill_evidence": skill_evidence(json.loads(spec.read_text(encoding="utf-8")) if spec else None, trace.events),
        "agent_final_message": answer,
    }
    (run_dir / "run_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
