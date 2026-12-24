# Repair guide

Each problem has `check`, `slide_id` and `detail`. Fix the outline, not the PPTX. Fix the cause on that slide, then look for the same mistake on other slides before rebuilding.

| `check` | Fix |
|---|---|
| `schema` | Correct the field named in `detail`; see `outline-schema.md`. |
| `source_id`, `sources` | Use an id from `sources.json`; add every cited id to the sources slide. |
| `path` | Bare file name with a new version; outline path inside the workspace. |
| `slide_count` | Add or merge slides until the count equals the brief. Keep every required part. |
| `unique_ids` | Rename the repeated id, also in `depends_on`. |
| `levels` | Add the missing `explain`, `code` or `result` slide; put levels in order 1-4; set `topic` to the exact level name. |
| `required_parts` | Add the missing role, or use the type that role requires. |
| `shared_scenario` | Put the names listed in `detail` back into that level's code slide. |
| `notes` | Rewrite to 20-60 words, mostly Hebrew explanation. |
| `placeholders`, `file_text` | Replace unfinished text with real content. |
| `code` | Correct the import, or declare the name: import it, `given`, or `depends_on`. |
| `measured_output` | Quote `measured_outputs.json` exactly, or change `output_kind` to `illustration`. |
| `code_line_too_long` | Break the line inside parentheses; keep valid Python. |
| `text_overflow` | Shorten the named text. If the idea needs the space, move part of it to the notes. |

These problems come from the tool, not from the outline: `build`, `file_match`, `bounds`, `direction`, `font_size`. Do not work around them. Finish the other repairs and report them as remaining problems.

Never hide a problem by deleting a required slide, marking invented output as measured, or listing an undefined name in `given` when the slide should define it.
