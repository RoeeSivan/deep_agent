"""Colors, fonts, sizes and text measuring. Thresholds are fixed here, before any deck is built."""

import unicodedata

from pptx.dml.color import RGBColor


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


INK, MUTED, PAPER, PANEL, LINE, WHITE = (rgb(c) for c in ("1B2333", "5B6475", "FFFFFF", "F2F4F8", "D5DAE3", "FFFFFF"))
ACCENTS = {0: rgb("334155"), 1: rgb("B45309"), 2: rgb("0F766E"), 3: rgb("4338CA"), 4: rgb("BE185D")}
CODE_COLORS = {"keyword": rgb("7C3AED"), "string": rgb("0F766E"), "comment": rgb("5B6475"), "plain": INK}

TEXT_FONT = "Arial"
CODE_FONT = "Courier New"

SLIDE_W, SLIDE_H, MARGIN = 13.333, 7.5, 0.6

# Font sizes in points. MIN_* are the acceptance thresholds.
TITLE_PT, BODY_PT, CARD_PT, TABLE_PT, CODE_PT, LABEL_PT, FOOTER_PT = 30, 20, 16, 15, 14, 13, 11
LARGE_BODY_PT = 24  # bullets on slides without a side panel
MIN_BODY_PT, MIN_CODE_PT, MIN_LABEL_PT, MIN_FOOTER_PT = 15, 14, 13, 11
LINE_HEIGHT = 1.2


def has_hebrew(text: str) -> bool:
    return any("\u0590" <= c <= "\u05FF" for c in text)


def text_width(text: str, size: float, mono: bool = False, bold: bool = False) -> float:
    """Estimated width in inches. Deliberately a little wide, and the same on every computer."""
    total = 0.0
    for char in text:
        if unicodedata.category(char) in ("Cf", "Mn"):
            continue
        if mono:
            total += 0.6
        elif char in " .,:;'|!()[]ilj":
            total += 0.31
        elif char.isupper() or char in "mwMW@%":
            total += 0.74
        else:
            total += 0.56
    return total * size / 72 * (1.05 if bold and not mono else 1.0)


def count_lines(text: str, size: float, width: float, mono: bool = False, bold: bool = False) -> int:
    """Number of lines after word wrap."""
    lines = 0
    for paragraph in text.split("\n"):
        used, lines = 0.0, lines + 1
        for word in paragraph.split(" "):
            word_width = text_width(word, size, mono, bold)
            space = text_width(" ", size, mono, bold) if used else 0.0
            if used and used + space + word_width > width:
                lines, used, space = lines + 1, 0.0, 0.0
            used += space + word_width
            while used > width:
                lines, used = lines + 1, used - width
    return lines
