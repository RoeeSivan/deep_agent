# Changes made by hand

Slides are never edited by hand. This file lists manual changes to the generator between runs.

## 2026-12-24 - builder, after rendering the sample deck
- Inline code inside Hebrew broke across lines (`{"messages": [...]}`): it now uses non-breaking spaces and direction marks.
- The loop arrow in flow diagrams always returned to the first node: added `loop_to`.
- Removed theme shadows; tables now use the free height of the slide.

## 2026-12-24 - after reviewing every slide of `run_01`
The slides were not edited. These changes were made to the generator, and the deck was generated again.
- Builder: empty code lines were 18pt high, so code touched the edge of its panel; they now have the code size. Paths such as `/study_guide.md` keep their order inside Hebrew. Speaker notes no longer show backticks. Slides without a side panel use larger text. Tables with 2-3 columns have a wider first column.
- Checks: the text-fit check counts the real height of empty lines. `messages_seen_per_model_call` is accepted as measured output (it was rejected although it is real). The topic of a level slide must be the fixed level name.
- Skill: fixed Hebrew level names, process slide as a diagram, three-column choice table, what counts as measured, result titles supported by the output, no "left/right" when describing tables, and `build_deck` is called alone after all edits.

## 2026-12-24 - after reviewing every slide of `run_02`
`run_02` passed all checks on the first build, but the review found problems the checks had missed. Again only the generator changed.
- Checks: the code of each level must show its key calls (level 2 had no `compile()`).
- Builder: a comma-separated list of English names keeps its Hebrew order; input that contains Hebrew is always right to left; the side panel of general slides is no longer titled "API".
- Skill: key calls come before imports when space is short; one Hebrew word for "slide"; plain user request as input.
- Sources: added `generator`, with notes on how this system works, because slides 18-20 described the checks inaccurately.

## 2026-12-24 - before submission, after `run_03`
No slide, Skill, prompt or builder change, and no new agent run.
- Access: `build_deck` now refuses an outline that was not written in the current run, and the agent cannot read `workspace/rebuilds/`. In all three saved runs the agent built only from its own outline, as each `trace.jsonl` and `outline.json` show.
- Added `scripts/rebuild_deck.py`, which builds and checks the deck from `output/outline.json` without a model.
