"""A complete 22-slide outline for testing the checks.

Hand-written test data with generic text. It is NOT the submitted deck, and the agent never sees it.
"""

NOTES = ("הערה לבדיקה בלבד: השקופית מדגימה את התבנית, מסבירה את הקשר לשלב הקודם ומזכירה את המגבלה "
         "המרכזית, כדי שאפשר יהיה לוודא שההערות נכתבות לקובץ הסופי.")
TOOL_LINE = '"prerequisites": ["CS201", "CS310"]'
CODE = {
    1: "from course_tools import get_course\nfrom langchain_openai import ChatOpenAI\n\nllm = ChatOpenAI(model='m').bind_tools([get_course])\nprint(get_course.invoke({'course_id': 'CS420'}))",
    2: "from langgraph.graph import START, MessagesState, StateGraph\nfrom langgraph.prebuilt import ToolNode\n\n"
       "builder = StateGraph(MessagesState)\nbuilder.add_node('tools', ToolNode([get_course]))\nbuilder.add_edge(START, 'tools')\ngraph = builder.compile()",
    3: "from langchain.agents import create_agent\n\nagent = create_agent(model=model, tools=[get_course])",
    4: "from deepagents import create_deep_agent\n\nagent = create_deep_agent(model=model, tools=[get_course])",
}
NAMES = {0: "בדיקה", 1: "אבני בניין", 2: "תזמור", 3: "סוכן", 4: "מסגרת עבודה לסוכן"}
GIVEN = {1: [], 2: ["get_course"], 3: ["model", "get_course"], 4: ["model", "get_course"]}


def full_outline() -> dict:
    slides = []

    def add(id, type, title, level=0, sources=("lab1",), **fields):
        slides.append({"id": id, "type": type, "title": title, "level": level, "topic": NAMES[level],
                       "notes": NOTES, "source_ids": list(sources), **fields})

    bullets = ["נקודה ראשונה לבדיקה", "נקודה שנייה עם `compile()`"]
    nodes = [{"label": name, "caption": "תיאור קצר"} for name in ("ChatOpenAI", "StateGraph", "create_agent", "create_deep_agent")]
    add("cover", "title", "מצגת בדיקה מלאה", role="cover", subtitle="נתוני בדיקה בלבד")
    add("goals", "explain", "מטרות", role="goals", bullets=bullets)
    add("architecture", "diagram", "ארכיטקטורה", role="architecture", kind="stack", nodes=nodes, takeaway="משפט מסכם")
    for level in range(1, 5):
        lab = f"lab{level}"
        add(f"l{level}-explain", "explain", f"רמה {level}: מנגנון", level, [lab], bullets=bullets, api=["invoke()"])
        add(f"l{level}-code", "code", f"רמה {level}: קוד", level, [lab, "examples"], code=CODE[level], code_origin="new_example",
            depends_on=[], given=GIVEN[level], input="מה דרישות הקדם של CS420?", expected_output=TOOL_LINE,
            output_kind="measured", explanation=["הסבר קצר"])
        add(f"l{level}-result", "result", f"רמה {level}: תוצאה", level, [lab, "examples"], output="תשובה לדוגמה",
            output_kind="illustration", limitation="מגבלה", use_case="מקרה שימוש", saved="מה נחסך", developer_owns="אחריות המפתח")
    add("comparison", "table", "השוואה", role="comparison", headers=["רמה", "API"], rows=[["1", "`invoke`"], ["2", "`compile`"]])
    add("choice", "explain", "בחירה", role="choice", bullets=bullets)
    add("skill", "explain", "Skill", role="skill", bullets=bullets)
    add("process", "explain", "תהליך", role="process", bullets=bullets)
    add("checks", "explain", "בדיקות", role="checks", bullets=bullets)
    add("summary", "explain", "סיכום", role="summary", bullets=bullets)
    add("sources", "sources", "מקורות", role="sources", sources=["lab1", "lab2", "lab3", "lab4", "examples"])
    return {"title": "מצגת בדיקה מלאה", "language": "he", "scenario": "עוזר קורס", "slides": slides}
