"""Level 3: the loop comes ready-made; we add short-term memory. Pattern: Lab 3."""

from course_tools import QUESTION, get_course
from langchain.agents import create_agent
from langgraph.checkpoint.memory import MemorySaver

FOLLOW_UP = "וכמה נקודות זכות יש בו?"


def build(model):
    return create_agent(
        model=model,
        tools=[get_course],
        system_prompt="You are a course assistant. Answer from the catalog.",
        checkpointer=MemorySaver(),
    )


def run(model):
    agent = build(model)
    config = {"configurable": {"thread_id": "student-1"}}
    for text in (QUESTION, FOLLOW_UP):
        result = agent.invoke({"messages": [{"role": "user", "content": text}]}, config)
    return result["messages"]
