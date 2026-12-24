"""The one tool shared by all four levels: look up a course in the local catalog."""

import json
from pathlib import Path

from langchain_core.tools import tool

CATALOG = Path(__file__).with_name("catalog.json")
QUESTION = "מה דרישות הקדם של CS420?"


@tool
def get_course(course_id: str) -> str:
    """Return the catalog entry of one course, by its id (for example CS420)."""
    courses = json.loads(CATALOG.read_text(encoding="utf-8"))["courses"]
    for course in courses:
        if course["id"] == course_id.upper():
            return json.dumps(course, ensure_ascii=False)
    return f"Course {course_id} was not found"
