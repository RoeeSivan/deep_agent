"""Level 4: the same assistant plans and writes a study guide file. Pattern: Lab 4."""

from course_tools import get_course
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

TASK = "הכן מדריך לימוד ל-CS420 ושמור אותו בקובץ /study_guide.md"


def build(model, root_dir):
    return create_deep_agent(
        model=model,
        tools=[get_course],
        system_prompt="You are a course assistant. Plan, then write files.",
        backend=FilesystemBackend(root_dir=root_dir, virtual_mode=True),
    )


def run(model, root_dir):
    task = {"messages": [{"role": "user", "content": TASK}]}
    return build(model, root_dir).invoke(task)["messages"]
