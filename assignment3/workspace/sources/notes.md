# Source notes

Short summaries, in our own words, of the sources in `sources.json`. The id in brackets is the source id.
Facts were checked against the installed versions (deepagents 0.6.8, langchain 1.3.4, langgraph 1.2.4).

## Level 1 - building blocks
- A chat model takes messages and returns an `AIMessage`, which can hold text, tool calls and metadata. [lc_messages]
- `@tool` turns a function into a tool. Type hints define the input schema; the docstring becomes the description. [lc_tools]
- `bind_tools` only tells the model which tools exist. The model returns `tool_calls`; it does not run anything. [lab1]
- Our code runs the tool and returns a `ToolMessage` whose `tool_call_id` matches the call id. [lab1, lc_messages]
- Limitation: `level1_building_blocks.py` handles one round of tool calls. More rounds need a loop that we write. [examples]

## Level 2 - orchestration
- `StateGraph` is parameterized by a state schema. Nodes are functions that return partial state updates. [lg_graph]
- Without a reducer an update overwrites the key. `add_messages` merges messages into the list. [lg_graph, lab2]
- Normal edges always go to the same node; conditional edges call a routing function. [lg_graph]
- `compile()` is required before `invoke`. It checks structure, but does not flag a node that no edge reaches. [lg_graph]
- `ToolNode` runs the requested tools; `tools_condition` routes to `tools` or to `END`. [lab2]
- Limitation: more code for a standard loop; the developer owns state design, routing and stop conditions. [examples]

## Level 3 - agent
- An agent is a model calling tools in a loop until the task is complete. `create_agent` supplies that loop. [lc_agents]
- `create_agent` returns a compiled LangGraph graph. [lab3]
- Short-term memory needs a `checkpointer`, and a `thread_id` that identifies the conversation. [lc_memory, lab3]
- `MemorySaver` keeps state in process memory only, so it is lost when the process ends. [lab2, lab3]
- Middleware adds hooks around model and tool steps: logging, retries, call limits, guardrails. [lc_middleware, lab3]
- Limitation: less direct control of the flow than an explicit graph; tools, prompt and limits stay ours. [examples]

## Level 4 - agent harness
- `create_deep_agent` keeps the same tool-calling loop and adds planning, files, sub-agents and Skills. [da_overview, lab4]
- VERSION NOTE: in deepagents 0.6.8 (used here and in the course) `write_todos` is included by default.
  The current docs say that from 0.7 planning is opt-in. Say which version is meant. [da_overview]
- Delegation uses the built-in `task` tool. A custom sub-agent does not inherit the main agent's Skills. [da_skills]
- Skills use progressive disclosure: name and description at startup, the full `SKILL.md` via `read_file` when relevant,
  then references only when needed. [da_skills, lab4]
- `FilesystemBackend(root_dir=..., virtual_mode=True)` maps the agent's `/` to a real folder. [da_backends, lab4]
- It does not restrict custom Python tools; each tool must check its own paths. [da_backends]
- Limitation: more steps and tokens; overkill for a short question with one or two tools. [lab4]

## All levels
- A higher level saves plumbing. It does not promise better quality, and it is not required in every system.
- The developer still owns tools, data, permissions, limits and checks.

## Original slide builder
- `build_slide` creates a new `Presentation` and saves it on every call, so a second call with the same file name
  overwrites the first result. `build_deck` must create one `Presentation`, add all slides, and save once. [slide_kit]
- The original Skill asks for exactly one slide, so a new Skill is required. [fleet_skill]

## This generator
- One Deep Agent reads the brief, the Skill, the sources and the examples, and writes `outline.json`. [generator]
- The Skill is instructions: structure, language rules, limits and how to repair. It does not run anything. [generator]
- `build_deck` is ordinary Python. It validates the outline against a schema, creates one `Presentation`, adds all
  slides, saves once, reopens the file and runs the checks. [generator]
- The checks are code, not a model: coverage, notes and sources, code and imports, measured output, file match,
  slide bounds, text direction, font size, and an estimate of text overflow. [generator]
- After the first saved deck there are at most two repair rounds. A repair changes the outline and builds a new
  version. The final status comes from the checks, not from what the agent says. [generator]
- The checks cannot judge whether an explanation is good or a slide looks right, so a person reviews every
  rendered slide. [generator]

## Measured and illustrative output
- `examples/measured_outputs.json`: tool results, message order, routing, memory growth and files are measured.
- Assistant sentences there are scripted. Present them as an illustration, never as a real model answer.
