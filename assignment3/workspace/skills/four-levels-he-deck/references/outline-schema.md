# outline.json: fields and text limits

Unknown fields are rejected. The limits keep text at a readable size; the tool never shrinks fonts.

Top level: `title`, `language` (always `"he"`), `scenario`, `slides`.

## Every slide

| Field | Rule |
|---|---|
| `id` | lowercase English, digits, `-` or `_`; unique |
| `type` | `title`, `explain`, `code`, `result`, `table`, `diagram` or `sources` |
| `title` | up to 45 characters, one line |
| `level` | 1-4 for level slides, 0 for all others |
| `topic` | short Hebrew label above the title, up to 30 characters. On level slides: the exact level name from `SKILL.md`, without the number |
| `role` | level 0 only: `cover`, `goals`, `architecture`, `comparison`, `choice`, `skill`, `process`, `checks`, `summary`, `sources` |
| `notes` | 20-60 words, mostly Hebrew |
| `source_ids` | at least one id from `sources.json` |

Required roles: `goals`, `architecture` (type `diagram`), `comparison` (type `table`), `process`, `sources` (type `sources`).

## Fields by type

**title**: `subtitle` up to 110 characters.

**explain**: `bullets` 2-5 items, up to 90 characters each. `api` (optional) up to 6 names, 30 characters each, shown left to right beside the bullets.

**code**
- `code`: up to 19 lines of up to 62 characters, valid Python.
- `code_origin`: `course_adapted` if it follows a lab, `new_example` if it is ours.
- `depends_on`: ids of earlier slides whose code is needed, or `[]`.
- `given`: up to 4 names defined off the slide, such as `model`; optional.
- `input`: up to 55 characters.
- `expected_output`: up to 4 lines of 34 characters.
- `output_kind`: `measured` or `illustration`.
- `explanation`: 2 items, up to 50 characters each.

**result**
- `output`: up to 5 lines of 95 characters; `output_kind` as above.
- `limitation`, `use_case`, `saved`, `developer_owns`: up to 100 characters each.

**table**: `headers` 2-5, first header is the rightmost column. `rows` 2-7, each as long as `headers`. The first column is wider when there are 2-3 columns. Cells up to 35 characters with 4 rows, up to 18 with more rows.

**diagram**
- `kind`: `flow` (steps, right to left) or `stack` (layers; the first node is the bottom).
- `nodes`: 3-5 objects with `label` and `caption`. In a flow: 3-4 nodes, label up to 18 characters, caption up to 45. In a stack: caption up to 90.
- `loop_label` and `loop_to` (flow only, optional): an arrow from the last node back to the node with index `loop_to`. The first node is 0. An agent loop returns to the model, not to START.
- `takeaway`: one sentence, up to 85 characters.

**sources**: no extra fields. Titles and links come from `sources.json`.

## Format example (another subject, shape only)

```json
{
  "id": "queue-flow",
  "type": "diagram",
  "title": "תור הדפסה",
  "level": 0,
  "topic": "דוגמת מבנה",
  "notes": "כאן מסבירים לקהל מה קורה בכל שלב בתור ההדפסה, מי מחליט על הסדר, ולמה מסמך שנכשל חוזר אל התור במקום להיעלם. בסוף מזכירים את המגבלה המרכזית.",
  "source_ids": ["examples"],
  "kind": "flow",
  "nodes": [
    {"label": "submit", "caption": "מסמך חדש נכנס"},
    {"label": "queue", "caption": "ממתין לתורו"},
    {"label": "print", "caption": "מודפס או נכשל"}
  ],
  "loop_label": "כישלון מחזיר לתור",
  "loop_to": 1,
  "takeaway": "התור שומר על הסדר גם כשהדפסה נכשלת"
}
```
