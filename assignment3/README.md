# Assignment 3 - Hebrew deck generator with a Deep Agent and a Skill

A Deep Agent reads a short brief, follows a Skill written for this task, writes a structured outline and calls `build_deck`, which creates a 22-slide Hebrew PowerPoint deck about four abstraction levels: `ChatOpenAI` / `@tool`, `StateGraph`, `create_agent` and `create_deep_agent`. Python code checks every saved deck and allows at most two repair rounds.

**The result:** [PPTX](output/four_levels_he.pptx) · [PDF](output/four_levels_he.pdf) · [outline](output/outline.json) · [check report](output/checks.json) · [visual review](reports/review.md)

The deck can be opened, checked and rebuilt without an API key and without cost.

## Install

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 (uv downloads it if it is missing). Run all commands from this folder, `assignment3/`:

```bash
uv sync --locked
```

Tested on macOS with Python 3.12.12. Versions are fixed in [`uv.lock`](uv.lock); the main ones are deepagents 0.6.8, langchain 1.3.4, langgraph 1.2.4 and python-pptx 1.0.2. LibreOffice is needed only to export the PDF again.

## Way 1: build and check locally, without an LLM (free)

```bash
uv run python scripts/rebuild_deck.py    # rebuild from output/outline.json and run all 16 checks
uv run pytest                            # all tests, with scripted models
```

`rebuild_deck.py` writes to a new folder under `workspace/rebuilds/` and never changes the submitted files. It ends with `"status": "ok"`, and `"same_slides_as_submitted": true` means that the slides and speaker notes are identical to the submitted deck. Another outline can be given as an argument.

The notebook is free too, unless `RUN_AGENT` is changed to `True`:

```bash
uv run jupyter nbconvert --to notebook --execute --inplace assignment_03.ipynb
```

Other free commands:

```bash
uv run python scripts/run_examples.py                          # the four example levels, with a scripted model
uv run python scripts/forced_failures.py output/outline.json   # the three deliberate failures
```

## Way 2: the full agent process (paid)

```bash
cp .env.example .env     # then add your own key
uv run python scripts/generate_deck.py my_run
uv run python scripts/export_final.py my_run    # optional: replaces the files in output/, needs LibreOffice
```

| Variable | Needed | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | only for way 2 | Anthropic API key |
| `DECK_MODEL` | no | Anthropic model; the default is `claude-opus-5-5` |

The three saved runs took 6-13 model calls and about 3-4 minutes each. Every run needs a new name and is saved in `workspace/runs/<name>/`. The outline is written by a model, so a new run gives a different deck.

## How it works

```
brief.json + sources  ->  Deep Agent + Skill  ->  outline.json  ->  build_deck  ->  16 checks  ->  ok
                                 ^                                                     |
                                 +----------- problems, at most 2 repair rounds -------+
```

| Part | Where |
|---|---|
| Notebook with the whole process | [assignment_03.ipynb](assignment_03.ipynb) |
| Input: brief and sources | [brief.json](workspace/brief.json), [sources.json](workspace/sources.json), [notes.md](workspace/sources/notes.md) |
| The Skill and its references | [SKILL.md](workspace/skills/four-levels-he-deck/SKILL.md), [references](workspace/skills/four-levels-he-deck/references) |
| Agent, prompt, permissions, trace | [agent.py](deck/agent.py) |
| Limits and round reports | [session.py](deck/session.py) |
| Outline schema, builder, `build_deck`, path rules | [schema.py](deck/schema.py), [builder.py](deck/builder.py), [tools.py](deck/tools.py), [paths.py](deck/paths.py) |
| Acceptance checks | [checks.py](deck/checks.py) |
| Example code for the four levels | [examples](workspace/examples) |

Limits enforced in code: 40 model calls, 2 repair rounds after the first saved deck, and 3 refused calls of the same kind. No model evaluates the deck. The final status comes from the checks, not from what the agent says.

## Evidence

- **The submitted run:** [report](workspace/runs/run_03/run_report.json) and [reduced trace](workspace/runs/run_03/trace.jsonl). The trace shows `SKILL.md` being read, the outline being written, and the `build_deck` result. It holds no prompts, file contents or keys. The report also shows that rules found only in the Skill appear in the outline.
- **Repairs:** `run_03` passed on the first build. [run_01](workspace/runs/run_01) used both repair rounds; `round_0.json` to `round_2.json` say what failed, what changed and the result of the new check.
- **Deliberate failures:** [forced_failures.json](reports/forced_failures.json) covers a missing level, an output path outside the folder and a layout violation.
- **Visual review and changes:** [review.md](reports/review.md) and [changes.md](changes.md). Slides were never edited by hand.

## PDF

`export_final.py` converts the submitted PPTX with LibreOffice and does not edit it. [export.json](output/export.json) records the LibreOffice version, page count and file hashes.

## Known limits

- The slides were reviewed in LibreOffice only. PowerPoint was not available, so line breaks may differ slightly there.
- The deck uses Arial and Courier New. A computer without them will substitute other fonts.
- The text-fit check is an estimate, and no check can judge whether an explanation is clear. That needs a person.
- Model replies in the examples are scripted. Tool results, routing, message counts and files were measured in a local run; the assistant's sentences are illustrations.
- The Skill and checks are written for this topic and for the schema in `deck/schema.py`, not for any presentation.

## Attribution

Based on Lab 4 of Ed Donner's [agents course](https://github.com/ed-donner/agents). `deck/builder.py` adapts parts of his `slide_kit.py` under the [MIT license](deck/LICENSE-slide_kit.txt). All sources are listed in [sources.json](workspace/sources.json). The project was developed with the help of an AI assistant (Claude Code).
