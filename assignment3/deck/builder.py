"""Build one complete PPTX from a validated outline.

Adapted from slide_kit.py by Ed Donner (MIT, see LICENSE-slide_kit.txt): the blank 16:9 presentation,
the text box helper and the shape styling. New here: many slides in one Presentation, templates per
slide type, right-to-left Hebrew, left-to-right code, speaker notes, and overflow detection.

Shape names carry meaning for the checks: "he:" Hebrew text, "code:" code or console text, "latin:" labels.
"""

import io
import keyword
import re
import tokenize
from dataclasses import dataclass, field

from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from deck import theme as t
from deck.schema import Outline

LEVEL_NAMES = {1: "אבני בניין", 2: "תזמור", 3: "סוכן", 4: "מסגרת עבודה לסוכן"}
OUTPUT_LABELS = {"measured": "פלט שנמדד בהרצה", "illustration": "פלט להמחשה"}
ORIGIN_LABELS = {"course_adapted": "קוד מותאם מהקורס", "new_example": "דוגמה חדשה"}
LRM, RLM, NBSP = "\u200e", "\u200f", "\u00a0"
TITLE_ONLY_LAYOUT = 5
CONTENT_TOP, CONTENT_BOTTOM = 1.75, 6.8
FULL_W = t.SLIDE_W - 2 * t.MARGIN
PATH = re.compile(r"/?[A-Za-z0-9_]+(?:[./][A-Za-z0-9_]+)+|/[A-Za-z0-9_]+")  # /study_guide.md, langchain.agents


@dataclass
class Canvas:
    """One slide being drawn, plus the layout problems found while drawing it."""

    slide: object
    slide_id: str
    accent: object
    problems: list = field(default_factory=list)

    def fit(self, name, needed, available):
        if needed > available + 0.02:
            self.problems.append({
                "slide_id": self.slide_id, "check": "text_overflow",
                "detail": f"{name} needs about {needed:.2f}in but has {available:.2f}in; shorten the text",
            })


def _style(run, size, color, bold=False, mono=False):
    run.font.size, run.font.bold, run.font.color.rgb = Pt(size), bold, color
    font = t.CODE_FONT if mono else t.TEXT_FONT
    run.font.name = font
    props = run._r.get_or_add_rPr()
    props.set("lang", "he-IL" if t.has_hebrew(run.text) else "en-US")
    for tag in ("a:ea", "a:cs"):  # PowerPoint uses the "cs" font for Hebrew
        element = props.makeelement(qn(tag), {"typeface": font})
        props.append(element)


def _direction(para, rtl, align=None):
    props = para._p.get_or_add_pPr()
    props.set("rtl", "1" if rtl else "0")
    para.alignment = align or (PP_ALIGN.RIGHT if rtl else PP_ALIGN.LEFT)


def _isolate(text):
    """Keep file paths and dotted names in one piece inside Hebrew.

    Text with no letters, such as the comma between two code names, gets a right-to-left mark:
    otherwise a list of English names is shown in left-to-right order.
    """
    if not any(c.isalpha() for c in text):
        return RLM + text + RLM
    return PATH.sub(lambda m: LRM + m.group(0) + LRM, text)


def notes_text(text):
    """Speaker notes are plain text: no code marks, but code still needs direction marks."""
    return "".join(LRM + part + LRM if i % 2 else _isolate(part) for i, part in enumerate(re.split(r"`([^`]+)`", text)))


def _measurable(text):
    """The text as it will wrap: inline code never breaks between lines."""
    return re.sub(r"`([^`]+)`", lambda m: m.group(1).replace(" ", NBSP), text)


def _write_hebrew(para, text, size, color, bold=False):
    """Backticks mark inline code. Marks around it keep names such as create_agent() readable inside Hebrew."""
    _direction(para, rtl=True)
    for i, part in enumerate(re.split(r"`([^`]+)`", text)):
        if not part:
            continue
        run = para.add_run()
        run.text = LRM + part.replace(" ", NBSP) + LRM if i % 2 else _isolate(part)
        _style(run, size, color, bold, mono=bool(i % 2))


def _bullet(para, size, accent):
    props = para._p.get_or_add_pPr()
    indent = str(int(Pt(size * 1.1)))
    props.set("marL", indent)
    props.set("indent", f"-{indent}")
    color = props.makeelement(qn("a:buClr"), {})
    color.append(color.makeelement(qn("a:srgbClr"), {"val": str(accent)}))
    props.append(color)
    props.append(props.makeelement(qn("a:buChar"), {"char": "•"}))


def _frame(shape, margin=0.0, anchor=MSO_ANCHOR.TOP):
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Inches(margin)
    return frame


def _box(canvas, name, x, y, w, h):
    shape = canvas.slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    shape.name = name
    return shape


def _rect(canvas, name, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    rect = canvas.slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    rect.name = name
    rect._element.find(qn("p:style")).find(qn("a:effectRef")).set("idx", "0")  # no theme shadow
    rect.fill.solid()
    rect.fill.fore_color.rgb = fill
    if line is None:
        rect.line.fill.background()
    else:
        rect.line.color.rgb, rect.line.width = line, Pt(1)
    return rect


def _hebrew(canvas, name, x, y, w, h, items, size, color=t.INK, bold=False, bullets=False, gap=0,
            anchor=MSO_ANCHOR.TOP, align=None):
    """Right-to-left text box; one paragraph per item."""
    items = [items] if isinstance(items, str) else items
    frame = _frame(_box(canvas, f"he:{name}", x, y, w, h), anchor=anchor)
    width = w - (size * 1.1 / 72 if bullets else 0)
    lines = 0
    for i, item in enumerate(items):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        _write_hebrew(para, item, size, color, bold)
        if align:
            para.alignment = align
        if bullets:
            _bullet(para, size, canvas.accent)
        para.space_after = Pt(gap)
        lines += t.count_lines(_measurable(item), size, width, bold=bold)
    canvas.fit(name, lines * size * t.LINE_HEIGHT / 72 + (len(items) - 1) * gap / 72, h)


def _code_tokens(code):
    """Split each code line into (text, kind) pieces for coloring. The text itself never changes."""
    lines = code.split("\n")
    marks = [["plain"] * len(line) for line in lines]
    for token in tokenize.generate_tokens(io.StringIO(code + "\n").readline):
        kind = {tokenize.COMMENT: "comment", tokenize.STRING: "string"}.get(token.type)
        if "STRING" in tokenize.tok_name[token.type]:
            kind = "string"
        if token.type == tokenize.NAME and keyword.iskeyword(token.string):
            kind = "keyword"
        if not kind:
            continue
        (row, col), (end_row, end_col) = token.start, token.end
        for r in range(row, end_row + 1):
            line = marks[r - 1]
            start, stop = (col if r == row else 0), (end_col if r == end_row else len(line))
            line[start:stop] = [kind] * (stop - start)
    for line, kinds in zip(lines, marks):
        pieces, start = [], 0
        for i in range(1, len(line) + 1):
            if i == len(line) or kinds[i] != kinds[start]:
                pieces.append((line[start:i], kinds[start]))
                start = i
        yield pieces


def _mono(canvas, name, x, y, w, h, text, size=t.CODE_PT, color=t.INK, is_code=False, bold=False, align=None,
          anchor=MSO_ANCHOR.TOP):
    """Left-to-right monospace text box; one paragraph per line, so indentation survives."""
    frame = _frame(_box(canvas, f"code:{name}", x, y, w, h), anchor=anchor)
    rows = _code_tokens(text) if is_code else [[(line, "plain")] for line in text.split("\n")]
    for i, pieces in enumerate(rows):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        _direction(para, rtl=False, align=align)
        if not text.split("\n")[i]:  # an empty line would otherwise be 18pt high
            props = para._p.get_or_add_endParaRPr()
            props.set("sz", str(int(size * 100)))
        for piece, kind in pieces:
            run = para.add_run()
            run.text = piece
            _style(run, size, t.CODE_COLORS[kind] if is_code else color, bold, mono=True)
    if is_code:
        widest = max(t.text_width(line, size, mono=True) for line in text.split("\n"))
        if widest > w:
            canvas.problems.append({"slide_id": canvas.slide_id, "check": "code_line_too_long",
                                    "detail": f"code lines may have at most {int(w / t.text_width('x', size, True))} characters"})
    canvas.fit(name, t.count_lines(text, size, w, mono=True) * size * t.LINE_HEIGHT / 72, h)


def _output(canvas, name, x, y, w, h, text):
    """Console output is monospace LTR; an answer written in Hebrew is RTL. So is any input that has Hebrew in it."""
    first = next((c for c in text if c.isalpha()), "")
    if t.has_hebrew(text if name == "input" else first):
        _hebrew(canvas, name, x, y, w, h, text.split("\n"), t.CARD_PT)
    else:
        _mono(canvas, name, x, y, w, h, text)


def _header(canvas, spec, index, total):
    slide = canvas.slide
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = t.PAPER
    topic = f"רמה {spec.level} · {spec.topic}" if spec.level else spec.topic
    _hebrew(canvas, "topic", 3.6, 0.38, t.SLIDE_W - t.MARGIN - 3.6, 0.3, topic, t.LABEL_PT + 1, canvas.accent, bold=True)

    title = slide.shapes.title
    title.name = "he:title"
    title.left, title.top, title.width, title.height = (Inches(v) for v in (t.MARGIN, 0.72, FULL_W, 0.7))
    frame = _frame(title, anchor=MSO_ANCHOR.MIDDLE)
    _write_hebrew(frame.paragraphs[0], spec.title, t.TITLE_PT, t.INK, bold=True)
    canvas.fit("title", t.count_lines(_measurable(spec.title), t.TITLE_PT, FULL_W, bold=True) * t.TITLE_PT * t.LINE_HEIGHT / 72, 0.7)

    # Four rising steps show where this slide sits in the four levels.
    for level in range(1, 5):
        height = 0.1 * level
        color = t.ACCENTS[level] if level == spec.level else t.LINE
        _rect(canvas, f"step:{level}", t.MARGIN + (level - 1) * 0.3, 0.7 - height, 0.24, height, color)
    _footer(canvas, spec, index, total)


def _footer(canvas, spec, index, total):
    sources = "" if spec.type == "sources" else "Sources: " + ", ".join(spec.source_ids)
    for name, x, w, text, align in (("sources", t.MARGIN, 10.0, sources, PP_ALIGN.LEFT),
                                    ("page", t.SLIDE_W - t.MARGIN - 1.5, 1.5, f"{index} / {total}", PP_ALIGN.RIGHT)):
        if not text:
            continue
        para = _frame(_box(canvas, f"latin:{name}", x, 7.0, w, 0.25)).paragraphs[0]
        _direction(para, rtl=False, align=align)
        run = para.add_run()
        run.text = text
        _style(run, t.FOOTER_PT, t.MUTED)
        canvas.fit(name, t.count_lines(text, t.FOOTER_PT, w) * t.FOOTER_PT * t.LINE_HEIGHT / 72, 0.25)


def _card(canvas, name, x, y, w, h, label, text):
    _rect(canvas, f"panel:{name}", x, y, w, h, t.PANEL)
    _hebrew(canvas, f"{name}_label", x + 0.2, y + 0.13, w - 0.4, 0.28, label, t.LABEL_PT, canvas.accent, bold=True)
    _hebrew(canvas, name, x + 0.2, y + 0.45, w - 0.4, h - 0.55, text, t.CARD_PT)


def _title(canvas, spec, context):
    canvas.slide.background.fill.solid()
    canvas.slide.background.fill.fore_color.rgb = t.INK
    title = canvas.slide.shapes.title
    title.name = "he:title"
    title.left, title.top, title.width, title.height = (Inches(v) for v in (t.MARGIN, 1.5, FULL_W, 1.6))
    _write_hebrew(_frame(title, anchor=MSO_ANCHOR.BOTTOM).paragraphs[0], spec.title, 42, t.WHITE, bold=True)
    canvas.fit("title", t.count_lines(_measurable(spec.title), 42, FULL_W, bold=True) * 42 * t.LINE_HEIGHT / 72, 1.6)
    _hebrew(canvas, "subtitle", t.MARGIN, 3.25, FULL_W, 0.8, spec.subtitle, t.BODY_PT, t.LINE)
    # The four levels as rising steps, lowest on the right because Hebrew reads right to left.
    step_w, gap = 2.9, (FULL_W - 4 * 2.9) / 3
    for level, name in LEVEL_NAMES.items():
        x = t.SLIDE_W - t.MARGIN - step_w - (level - 1) * (step_w + gap)
        height = 0.75 + 0.35 * (level - 1)
        _rect(canvas, f"step:{level}", x, 6.75 - height, step_w, height, t.ACCENTS[level])
        _hebrew(canvas, f"step_label_{level}", x + 0.15, 6.75 - height + 0.2, step_w - 0.3, 0.35,
                f"{level}. {name}", t.CARD_PT, t.WHITE, bold=True)


def _explain(canvas, spec, context):
    width = FULL_W
    if spec.api:
        width = 7.6
        _rect(canvas, "panel:api", t.MARGIN, CONTENT_TOP, 4.1, CONTENT_BOTTOM - CONTENT_TOP, t.PANEL)
        _hebrew(canvas, "api_label", t.MARGIN + 0.25, CONTENT_TOP + 0.2, 3.6, 0.3, "ה־API בקצרה" if spec.level else "שמות מרכזיים", t.LABEL_PT, canvas.accent, bold=True)
        for i, name in enumerate(spec.api):
            _mono(canvas, f"api_{i}", t.MARGIN + 0.25, CONTENT_TOP + 0.65 + i * 0.7, 3.65, 0.55, name, bold=True)
    size, gap = t.BODY_PT, 14
    if not spec.api:  # a full-width list uses larger text when all of it fits
        lines = sum(t.count_lines(_measurable(b), t.LARGE_BODY_PT, width - t.LARGE_BODY_PT * 1.1 / 72) for b in spec.bullets)
        if (lines * t.LARGE_BODY_PT * t.LINE_HEIGHT + (len(spec.bullets) - 1) * 24) / 72 <= CONTENT_BOTTOM - CONTENT_TOP - 0.1:
            size, gap = t.LARGE_BODY_PT, 24
    _hebrew(canvas, "body", t.SLIDE_W - t.MARGIN - width, CONTENT_TOP + 0.1, width, CONTENT_BOTTOM - CONTENT_TOP - 0.1,
            spec.bullets, size, bullets=True, gap=gap)


def _code(canvas, spec, context):
    code_w, side_x = 7.75, t.MARGIN + 7.75 + 0.3
    side_w = t.SLIDE_W - t.MARGIN - side_x
    _rect(canvas, "panel:code", t.MARGIN, CONTENT_TOP, code_w, CONTENT_BOTTOM - CONTENT_TOP, t.PANEL)
    _hebrew(canvas, "origin", t.MARGIN + 0.2, CONTENT_TOP + 0.1, code_w - 0.4, 0.28, ORIGIN_LABELS[spec.code_origin], t.LABEL_PT, t.MUTED)
    _mono(canvas, "main", t.MARGIN + 0.2, CONTENT_TOP + 0.45, code_w - 0.4, CONTENT_BOTTOM - CONTENT_TOP - 0.55, spec.code, is_code=True)

    y = CONTENT_TOP
    _hebrew(canvas, "input_label", side_x, y, side_w, 0.28, "קלט", t.LABEL_PT, canvas.accent, bold=True)
    _output(canvas, "input", side_x, y + 0.3, side_w, 0.6, spec.input)
    _hebrew(canvas, "output_label", side_x, y + 1.0, side_w, 0.28, f"תוצאה צפויה · {OUTPUT_LABELS[spec.output_kind]}", t.LABEL_PT, canvas.accent, bold=True)
    _output(canvas, "output", side_x, y + 1.3, side_w, 1.15, spec.expected_output)
    _rect(canvas, "rule", side_x, y + 2.55, side_w, 0.02, t.LINE)
    _hebrew(canvas, "explanation", side_x, y + 2.7, side_w, 1.55, spec.explanation, t.CARD_PT, bullets=True, gap=6)
    needs = "קוד קודם: אין" if not spec.depends_on else "קוד קודם: שקופית " + ", ".join(str(context["numbers"][i]) for i in spec.depends_on)
    if spec.given:
        needs = [needs, "מוגדר מראש: " + ", ".join(f"`{name}`" for name in spec.given)]
    _hebrew(canvas, "depends", side_x, CONTENT_BOTTOM - 0.75, side_w, 0.75, needs, t.LABEL_PT, t.MUTED, anchor=MSO_ANCHOR.BOTTOM)


def _result(canvas, spec, context):
    _rect(canvas, "panel:output", t.MARGIN, CONTENT_TOP, FULL_W, 1.75, t.PAPER, line=canvas.accent)
    _hebrew(canvas, "output_label", t.MARGIN + 0.2, CONTENT_TOP + 0.12, FULL_W - 0.4, 0.28, OUTPUT_LABELS[spec.output_kind], t.LABEL_PT, canvas.accent, bold=True)
    _output(canvas, "output", t.MARGIN + 0.2, CONTENT_TOP + 0.48, FULL_W - 0.4, 1.2, spec.output)
    card_w, right = (FULL_W - 0.25) / 2, t.MARGIN + (FULL_W - 0.25) / 2 + 0.25
    top, height = CONTENT_TOP + 1.95, 1.45
    _card(canvas, "use_case", right, top, card_w, height, "מתי מתאים", spec.use_case)
    _card(canvas, "limitation", t.MARGIN, top, card_w, height, "מגבלה", spec.limitation)
    _card(canvas, "saved", right, top + height + 0.2, card_w, height, "מה נחסך", spec.saved)
    _card(canvas, "developer_owns", t.MARGIN, top + height + 0.2, card_w, height, "מה נשאר באחריות המפתח", spec.developer_owns)


def _table(canvas, spec, context):
    columns, widths = len(spec.headers), []
    first = {2: 5.0, 3: 3.6}.get(columns, 2.2)
    widths = [first] + [(FULL_W - first) / (columns - 1)] * (columns - 1)
    rows = [spec.headers, *spec.rows]
    heights = [max(t.count_lines(_measurable(cell), t.TABLE_PT, widths[c] - 0.24, bold=True) for c, cell in enumerate(row))
               * t.TABLE_PT * t.LINE_HEIGHT / 72 + 0.22 for row in rows]
    canvas.fit("table", sum(heights), CONTENT_BOTTOM - CONTENT_TOP)
    spare = CONTENT_BOTTOM - CONTENT_TOP - 0.4 - sum(heights)
    heights = [h + min(0.35, max(0, spare / len(rows))) for h in heights]  # use free space for taller rows
    shape = canvas.slide.shapes.add_table(len(rows), columns, Inches(t.MARGIN), Inches(CONTENT_TOP), Inches(FULL_W), Inches(sum(heights)))
    shape.name = "table:main"
    table = shape.table
    table.horz_banding = False
    for c, width in enumerate(widths):  # logical column 0 is drawn on the right
        table.columns[columns - 1 - c].width = Inches(width)
    for r, row in enumerate(rows):
        table.rows[r].height = Inches(heights[r])
        for c, text in enumerate(row):
            cell = table.cell(r, columns - 1 - c)
            cell.margin_left = cell.margin_right = Inches(0.12)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = t.INK if r == 0 else (t.PANEL if r % 2 else t.PAPER)
            _write_hebrew(cell.text_frame.paragraphs[0], text, t.TABLE_PT, t.WHITE if r == 0 else t.INK, bold=r == 0 or c == 0)


def _arrow(canvas, name, points):
    """A line through the points, with an arrow head at the end."""
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(points, points[1:])):
        line = canvas.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        line.name = f"arrow:{name}_{i}"
        line._element.find(qn("p:style")).find(qn("a:effectRef")).set("idx", "0")
        line.line.color.rgb, line.line.width = t.MUTED, Pt(2)
        if i == len(points) - 2:
            props = line.line._get_or_add_ln()
            props.append(props.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def _label(canvas, name, x, y, w, h, text, color, align):
    """Diagram labels are API names (LTR) or Hebrew."""
    if t.has_hebrew(text):
        _hebrew(canvas, name, x, y, w, h, text, 18, color, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=align)
    else:
        _mono(canvas, name, x, y, w, h, text.replace("`", ""), 15, color, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=align)


def _diagram(canvas, spec, context):
    count = len(spec.nodes)
    if spec.kind == "flow":
        gap = 0.55
        width = (FULL_W - gap * (count - 1)) / count
        top, height = 2.4, 1.05
        for i, node in enumerate(spec.nodes):
            x = t.SLIDE_W - t.MARGIN - width - i * (width + gap)
            _rect(canvas, f"node:{i}", x, top, width, height, canvas.accent, shape=MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.12
            _label(canvas, f"node_label_{i}", x + 0.08, top + 0.1, width - 0.16, height - 0.2, node.label, t.WHITE, PP_ALIGN.CENTER)
            _hebrew(canvas, f"node_caption_{i}", x, top + height + (0.95 if spec.loop_label else 0.2), width, 1.5, node.caption, t.CARD_PT, align=PP_ALIGN.CENTER)
            if i < count - 1:
                _arrow(canvas, f"flow_{i}", [(x - 0.05, top + height / 2), (x - gap + 0.05, top + height / 2)])
        if spec.loop_label:
            last, low = t.MARGIN + width / 2, top + height + 0.5
            first = t.SLIDE_W - t.MARGIN - width / 2 - spec.loop_to * (width + gap)
            _arrow(canvas, "loop", [(last, top + height + 0.03), (last, low), (first, low), (first, top + height + 0.05)])
            _hebrew(canvas, "loop_label", last + 0.2, low - 0.34, first - last - 0.4, 0.3, spec.loop_label, 15, t.MUTED, align=PP_ALIGN.CENTER)
    else:
        height = min(0.95, (5.95 - CONTENT_TOP) / count - 0.12)
        for i, node in enumerate(spec.nodes):
            y = 5.85 - (i + 1) * height - i * 0.12
            color = t.ACCENTS[i + 1] if count == 4 else canvas.accent
            _rect(canvas, f"node:{i}", t.MARGIN, y, FULL_W, height, t.PANEL)
            _rect(canvas, f"node_tag:{i}", t.SLIDE_W - t.MARGIN - 3.6, y, 3.6, height, color)
            _label(canvas, f"node_label_{i}", t.SLIDE_W - t.MARGIN - 3.5, y + 0.05, 3.4, height - 0.1, node.label, t.WHITE, PP_ALIGN.CENTER)
            _hebrew(canvas, f"node_caption_{i}", t.MARGIN + 0.25, y + 0.05, FULL_W - 4.1, height - 0.1, node.caption, 17, anchor=MSO_ANCHOR.MIDDLE)
    _hebrew(canvas, "takeaway", t.MARGIN, 6.1, FULL_W, 0.7, spec.takeaway, 18, canvas.accent, bold=True, anchor=MSO_ANCHOR.MIDDLE)


def _sources(canvas, spec, context):
    half, column_w = (len(spec.source_ids) + 1) // 2, (FULL_W - 0.4) / 2
    row_h = min(0.75, (CONTENT_BOTTOM - CONTENT_TOP) / max(half, 1))
    for i, source_id in enumerate(spec.source_ids):
        source = context["sources"][source_id]
        x = t.MARGIN + (i // half) * (column_w + 0.4)
        y = CONTENT_TOP + (i % half) * row_h
        frame = _frame(_box(canvas, f"latin:source_{source_id}", x, y, column_w, row_h - 0.05))
        text = f"[{source_id}] {source['title']}"
        para = frame.paragraphs[0]
        _direction(para, rtl=False)
        run = para.add_run()
        run.text = text
        _style(run, t.LABEL_PT, t.INK)
        run.hyperlink.address = source["url"]
        canvas.fit(f"source {source_id}", t.count_lines(text, t.LABEL_PT, column_w) * t.LABEL_PT * t.LINE_HEIGHT / 72, row_h - 0.05)


TEMPLATES = {"title": _title, "explain": _explain, "code": _code, "result": _result,
             "table": _table, "diagram": _diagram, "sources": _sources}


def add_slide(prs, spec, context) -> list:
    """Add one slide to an existing presentation. Returns the layout problems it found."""
    slide = prs.slides.add_slide(prs.slide_layouts[TITLE_ONLY_LAYOUT])
    canvas = Canvas(slide, spec.id, t.ACCENTS[spec.level])
    if spec.type != "title":
        _header(canvas, spec, context["numbers"][spec.id], len(context["numbers"]))
    TEMPLATES[spec.type](canvas, spec, context)
    notes = slide.notes_slide.notes_text_frame
    notes.text = notes_text(spec.notes)
    for para in notes.paragraphs:
        _direction(para, rtl=True)
    return canvas.problems


def build_presentation(outline: Outline, sources: dict):
    """One Presentation, all slides. Saving is left to the caller, once."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(t.SLIDE_W), Inches(t.SLIDE_H)
    prs.core_properties.title = outline.title
    prs.core_properties.author = "Deep Agent deck generator"
    prs.core_properties.language = "he-IL"
    context = {"sources": sources, "numbers": {s.id: i for i, s in enumerate(outline.slides, 1)}}
    problems = [p for spec in outline.slides for p in add_slide(prs, spec, context)]
    return prs, problems
