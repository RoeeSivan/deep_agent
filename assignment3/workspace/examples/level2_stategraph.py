"""Level 2: the same loop as an explicit graph. Pattern: Lab 2."""

from typing import Annotated

from course_tools import QUESTION, get_course
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from typing_extensions import TypedDict


class State(TypedDict):
    messages: Annotated[list, add_messages]


def build(model):
    llm = model.bind_tools([get_course])

    def assistant(state: State) -> dict:
        return {"messages": [llm.invoke(state["messages"])]}

    builder = StateGraph(State)
    builder.add_node("assistant", assistant)
    builder.add_node("tools", ToolNode([get_course]))
    builder.add_edge(START, "assistant")
    builder.add_conditional_edges("assistant", tools_condition)
    builder.add_edge("tools", "assistant")
    return builder.compile()


def run(model):
    question = {"messages": [{"role": "user", "content": QUESTION}]}
    return build(model).invoke(question)["messages"]
