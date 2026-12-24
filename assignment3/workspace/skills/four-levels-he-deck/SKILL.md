---
name: four-levels-he-deck
description: Plan, build and repair a complete 20-24 slide Hebrew PowerPoint deck that teaches the four LangChain abstraction levels (ChatOpenAI and @tool, StateGraph, create_agent, create_deep_agent) with code, sources and speaker notes. Use for any request to create or fix this teaching deck, before writing outline.json or calling build_deck. Not for a single slide or for other topics.
---

# Four levels Hebrew deck

You write the content as `outline.json`. The `build_deck` tool draws it, saves one PPTX and checks it. Never write PPTX code, and never describe a deck as finished unless `build_deck` said so.

## When to use

A full Hebrew teaching deck about the four abstraction levels, or a repair of one. Do not use it for a single slide or another subject.

## Workflow

1. Read `/brief.json`, `/sources.json` and `/sources/notes.md`. The brief decides audience, scenario and slide count.
2. Read the examples in `/examples/`: the `.py` files and `measured_outputs.json`. They are the base for code and output slides.
3. Read `references/outline-schema.md` (fields and text limits) and `references/hebrew-and-code.md` (language rules), both next to this file.
4. Plan the slide list, then write the whole outline with `write_file` to the path given in the task. Indent the JSON, one field per line, so it is easy to edit later.
5. Compare the outline with "Before building" below and fix it.
6. Call `build_deck(spec_path, output_name)`: the outline path, and a bare file name with a version, such as `deck_v1.pptx`.
7. Act on the returned `status`, as described in "Repair".

## Deck structure

A 22-slide plan that covers everything. Keep the order; adapt it if the brief asks for another count.

| Slides | Content | Type and role |
|---|---|---|
| 1-3 | Cover, learning goals, the four levels as an architecture | `title`/`cover`, `explain`/`goals`, `diagram`/`architecture` |
| 4-15 | Levels 1 to 4, three slides each: mechanism, code, result | `explain`, `code`, `result` with `level` 1-4 |
| 16-17 | Comparison table, how to choose a level | `table`/`comparison` with the main API of each level, `table`/`choice` with three columns: need, level, reason |
| 18-20 | The Skill, how this deck was made, how it was checked | `explain`/`skill`, `diagram`/`process`, `explain`/`checks` |
| 21-22 | Summary, sources | `explain`/`summary`, `sources`/`sources` |

What each level must teach. The Hebrew names are fixed; use them everywhere, also as `topic`:

1. **Building blocks (אבני בניין):** messages, `ChatOpenAI`, `@tool`. The model returns a tool request; our code runs the tool.
2. **Orchestration (תזמור):** `StateGraph`, state, nodes, edges, routing, and how updates are merged into the state.
3. **Agent (סוכן):** `create_agent` supplies the model-tool loop. Show one addition: memory or middleware.
4. **Agent harness (מסגרת עבודה לסוכן):** `create_deep_agent` adds planning, files, Skills and delegation when needed. State the installed version, because planning is included by default in 0.6.8 but is opt-in from 0.7.

Conventions of this deck:

- Ids of level slides are `l1-mechanism`, `l1-code`, `l1-result`, and the same for `l2`, `l3`, `l4`.
- One scenario runs through all levels: the same tool (`get_course`), course (`CS420`) and catalog data. Level 4 extends it to a study guide file.
- The last bullet of every mechanism slide states the transition. In level 1 it starts with `מעל קריאת API ישירה:`; in levels 2-4 it starts with `לעומת הרמה הקודמת:`.
- Every result slide says what the level saves and what the developer still owns.
- Do not present a higher level as better quality or as required. It saves plumbing, at a cost.
- The process slide is a flow diagram: brief, outline, `build_deck`, checks, with a loop back to the outline for repairs.
- The Skill guides the agent; the `build_deck` code builds and checks. For these three slides use the "This generator" section of the notes and cite `generator`.
- Process slides describe only what this system does: brief, outline, `build_deck`, checks, at most two repairs. Do not claim results you have not seen.

## Sources and output

- Take facts from the notes, the examples and the sources in `sources.json`. Leave out anything they do not support.
- `source_ids` must exist in `sources.json` and support that slide. The sources slide lists every id used in the deck.
- Set `output_kind` to `measured` only for text copied from `measured_outputs.json`. That means the `trace` line, tool results, `messages_seen_per_model_call: [...]` and the study guide file. User questions are input, not output. Assistant sentences there are scripted, so mark them `illustration`.

## Before building

- [ ] The slide count equals the brief, ids are unique, and levels appear in order.
- [ ] Each level has mechanism, code and result slides; all required roles are present.
- [ ] Every slide has 20-60 words of Hebrew notes that explain the code, a limitation or the link to the previous slide.
- [ ] Every name used in a code slide is imported there, listed in `given`, or comes from a slide in `depends_on`.
- [ ] The title of every result slide is supported by the output shown on it.
- [ ] Texts are within the limits in `outline-schema.md`, and no unfinished text remains.

## Repair

| Status | What to do |
|---|---|
| `ok` | Stop and report. Do not rebuild. |
| `needs_fix` | A file was saved, with problems. Repair and rebuild: this uses one repair round. |
| `invalid_spec` | Nothing was built. Fix every listed field and call again with the same name. Stop after three such answers. |
| `rejected_path` | Nothing was built. Correct the path or file name only. |
| `failed` | Report the error. Do not claim that a deck exists. |

Call `build_deck` alone, after every edit has returned. An edit and a build in the same step read a half-written file.

For a repair round, read `references/repair-guide.md`, fix **all** listed problems with `edit_file` on the same outline, and build once under the next version name (`deck_v2.pptx`, then `deck_v3.pptx`). **At most two repair rounds.** Shorten or split text that does not fit; never remove a required part to pass a check.

## Final report

State the final status, the file name, the slide count, what was changed in each round, and every problem that remains. If problems remain after the second round, say so plainly.
