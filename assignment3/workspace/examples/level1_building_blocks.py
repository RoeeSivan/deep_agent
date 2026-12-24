"""Level 1: the model only *asks* for a tool; our code runs it. Pattern: Lab 1."""

from course_tools import QUESTION, get_course
from langchain_core.messages import HumanMessage, ToolMessage


def default_model():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="gpt-5.4-mini")


def run(model):
    llm = model.bind_tools([get_course])
    messages = [HumanMessage(QUESTION)]
    ai = llm.invoke(messages)
    messages.append(ai)
    for call in ai.tool_calls:
        result = get_course.invoke(call["args"])
        messages.append(ToolMessage(result, tool_call_id=call["id"]))
    messages.append(llm.invoke(messages))
    return messages
