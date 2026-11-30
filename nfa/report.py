"""PDF report for an NFA, built with reportlab (pure Python: no Graphviz binary needed).

The diagram is drawn from the same layout engine as the interactive animation. If a Unicode TrueType font
(Arial, Segoe UI, DejaVu Sans...) is found, symbols such as epsilon and sigma are printed as they are; otherwise
they fall back to plain ASCII spellings so the PDF is always readable.
"""
from __future__ import annotations

import datetime
import io
import math
import os
from typing import Iterable, Sequence
from xml.sax.saxutils import escape

from .convert import automaton_kind, language_sample, nfa_to_dfa
from .core import NFA, EPSILON, AutomatonError
from .layout import compute_layout

try:  # reportlab is an optional dependency: the rest of the app works without it
    from reportlab.graphics.shapes import Circle, Drawing, Line, Path, Polygon, Rect, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)
    REPORTLAB_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only when the package is missing
    REPORTLAB_AVAILABLE = False

ALL_SECTIONS = ("definition", "diagram", "table", "sample", "runs", "dfa", "examples")

_NAVY = "#0D47A1"
_font_cache: tuple[str, str, bool] | None = None


def _font_candidates() -> list[tuple[str, str | None]]:
    windir = os.environ.get("WINDIR", "C:\\Windows")
    win = os.path.join(windir, "Fonts")
    return [
        (os.path.join(win, "arial.ttf"), os.path.join(win, "arialbd.ttf")),
        (os.path.join(win, "segoeui.ttf"), os.path.join(win, "segoeuib.ttf")),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ]


def _fonts() -> tuple[str, str, bool]:
    """(regular, bold, unicode_ok)."""
    global _font_cache
    if _font_cache is not None:
        return _font_cache
    for regular, bold in _font_candidates():
        if not os.path.exists(regular):
            continue
        try:
            pdfmetrics.registerFont(TTFont("NFA-Regular", regular))
            bold_name = "NFA-Regular"
            if bold and os.path.exists(bold):
                pdfmetrics.registerFont(TTFont("NFA-Bold", bold))
                bold_name = "NFA-Bold"
            pdfmetrics.registerFontFamily("NFA-Regular", normal="NFA-Regular", bold=bold_name,
                                          italic="NFA-Regular", boldItalic=bold_name)
            _font_cache = ("NFA-Regular", bold_name, True)
            return _font_cache
        except Exception:
            continue
    _font_cache = ("Helvetica", "Helvetica-Bold", False)
    return _font_cache


def _t(text: str) -> str:
    """Text safe for the selected font."""
    if _fonts()[2]:
        return text
    for source, target in (("\u03b5", "eps"), ("\u03a3", "Sigma"), ("\u03b4", "delta"), ("\u2192", "->"),
                           ("\u2205", "{}"), ("\u2713", "yes"), ("\u2717", "no")):
        text = text.replace(source, target)
    return text


def _nat(name: str):
    """Natural sort key: q2 before q10."""
    import re
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def _set(states: Iterable[str]) -> str:
    items = sorted(states, key=_nat)
    return "{" + ", ".join(items) + "}" if items else "{ }"


def _word(word: str) -> str:
    return word if word else "\u03b5"


def _p(text: str, style) -> "Paragraph":
    return Paragraph(escape(_t(text)), style)


# ---------------------------------------------------------------- diagram

def _diagram(nfa: NFA, max_width: float, max_height: float) -> "Drawing":
    regular, bold, _ = _fonts()
    layout = compute_layout(nfa)
    width, height = layout.width, layout.height
    drawing = Drawing(width, height)

    def flip(point):
        return point[0], height - point[1]

    ink = colors.HexColor("#37474F")
    muted = colors.HexColor("#78909C")

    def arrow(tip, source, color, size=9.0):
        dx, dy = tip[0] - source[0], tip[1] - source[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        base = (tip[0] - ux * size, tip[1] - uy * size)
        drawing.add(Polygon([tip[0], tip[1], base[0] + nx * 3.8, base[1] + ny * 3.8,
                             base[0] - nx * 3.8, base[1] - ny * 3.8],
                            fillColor=color, strokeColor=color, strokeWidth=0.5))

    (sx0, sy0), (sx1, sy1) = layout.start_arrow
    a0, a1 = flip((sx0, sy0)), flip((sx1, sy1))
    drawing.add(Line(a0[0], a0[1], a1[0] - 6, a1[1], strokeColor=ink, strokeWidth=1.6))
    arrow(a1, a0, ink)

    for edge in layout.edges:
        p0, c1, c2, p1 = (flip(edge.p0), flip(edge.c1), flip(edge.c2), flip(edge.p1))
        path = Path(strokeColor=muted, strokeWidth=1.5, fillColor=None)
        path.moveTo(*p0)
        path.curveTo(c1[0], c1[1], c2[0], c2[1], p1[0], p1[1])
        drawing.add(path)
        arrow(p1, c2 if c2 != p1 else c1, muted)
        label = _t(edge.label)
        lx, ly = flip(edge.label_pos)
        box = max(10.0, len(label) * 6.4 + 4)
        drawing.add(Rect(lx - box / 2, ly - 7, box, 13, fillColor=colors.white, strokeColor=None))
        drawing.add(String(lx, ly - 3.5, label, fontName=regular, fontSize=10, textAnchor="middle",
                           fillColor=colors.HexColor("#263238")))

    for name, position in layout.nodes.items():
        x, y = flip(position)
        fill = colors.HexColor("#E3F2FD") if name == nfa.start_state else colors.white
        drawing.add(Circle(x, y, layout.radius, fillColor=fill, strokeColor=ink, strokeWidth=1.8))
        if name in nfa.accept_states:
            drawing.add(Circle(x, y, layout.radius - 4.5, fillColor=None, strokeColor=ink, strokeWidth=1.3))
        drawing.add(String(x, y - 4, name, fontName=bold, fontSize=11, textAnchor="middle", fillColor=ink))

    scale = min(1.0, max_width / width, max_height / height)
    drawing.scale(scale, scale)
    drawing.width, drawing.height = width * scale, height * scale
    return drawing


# ---------------------------------------------------------------- tables

def _table(rows, col_widths=None, header_color=_NAVY, zebra=True, font_size=9):
    regular, bold, _ = _fonts()
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    style = [
        ("FONTNAME", (0, 0), (-1, -1), regular),
        ("FONTNAME", (0, 0), (-1, 0), bold),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CFD8DC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if zebra:
        for row in range(1, len(rows)):
            if row % 2 == 0:
                style.append(("BACKGROUND", (0, row), (-1, row), colors.HexColor("#F4F7FA")))
    table.setStyle(TableStyle(style))
    return table


def _transition_rows(nfa: NFA):
    symbols = sorted(nfa.alphabet)
    has_epsilon = any(EPSILON in row for row in nfa.transitions.values())
    header = [_t("State")] + [_t(s) for s in symbols] + ([_t("\u03b5")] if has_epsilon else [])
    rows = [header]
    for state in sorted(nfa.states, key=_nat):
        marker = ("\u2192 " if state == nfa.start_state else "") + ("* " if state in nfa.accept_states else "")
        row = [_t(marker + state)]
        for symbol in symbols + ([EPSILON] if has_epsilon else []):
            destinations = nfa.transitions.get(state, {}).get(symbol, set())
            row.append(_t(_set(destinations)) if destinations else "-")
        rows.append(row)
    return rows


# ---------------------------------------------------------------- report

def build_pdf_report(
    nfa: NFA,
    *,
    title: str = "NFA Report",
    description: str = "",
    regex: str | None = None,
    test_strings: Sequence[str] = (),
    accepted_examples: Sequence[str] = (),
    rejected_examples: Sequence[str] = (),
    notes: str = "",
    sections: Iterable[str] | None = None,
) -> bytes:
    """Build the report and return the PDF bytes."""
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("The PDF report needs the 'reportlab' package: pip install reportlab")
    wanted = set(ALL_SECTIONS if sections is None else sections)
    regular, bold, _ = _fonts()

    base = ParagraphStyle("base", fontName=regular, fontSize=10, leading=14, textColor=colors.HexColor("#263238"))
    title_style = ParagraphStyle("title", parent=base, fontName=bold, fontSize=22, leading=26,
                                 textColor=colors.HexColor(_NAVY), spaceAfter=2)
    sub_style = ParagraphStyle("sub", parent=base, fontSize=9, textColor=colors.HexColor("#607D8B"), spaceAfter=10)
    h2 = ParagraphStyle("h2", parent=base, fontName=bold, fontSize=13, leading=17, textColor=colors.HexColor(_NAVY),
                        spaceBefore=14, spaceAfter=6)
    small = ParagraphStyle("small", parent=base, fontSize=8.5, leading=11, textColor=colors.HexColor("#546E7A"))
    code = ParagraphStyle("code", parent=base, fontSize=10.5, leading=15, backColor=colors.HexColor("#F1F5F9"),
                          borderPadding=(5, 7, 5, 7), spaceBefore=4, spaceAfter=6)

    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                                 topMargin=15 * mm, bottomMargin=16 * mm, title=_t(title), author="NFA Studio")
    content_width = A4[0] - 32 * mm
    story: list = []

    # --- title block
    story.append(_p(title, title_style))
    story.append(_p(f"Generated {datetime.date.today():%d %B %Y} by NFA Studio", sub_style))
    if description.strip():
        story.append(_p(description.strip(), base))
        story.append(Spacer(1, 4))
    if regex:
        story.append(_p(f"Regular expression:  {regex}", code))
    _, kind_text = automaton_kind(nfa)
    has_epsilon = any(EPSILON in row for row in nfa.transitions.values())
    summary = [[_t("States"), _t("Alphabet"), _t("Start"), _t("Accepting"), _t("Type")],
               [str(len(nfa.states)), _t(_set(nfa.alphabet)), nfa.start_state, _t(_set(nfa.accept_states)),
                _t("\u03b5-NFA" if has_epsilon else "NFA")]]
    story.append(_table(summary, [content_width * f for f in (0.14, 0.2, 0.14, 0.32, 0.2)], zebra=False, font_size=9.5))
    story.append(Spacer(1, 4))
    story.append(_p(kind_text, small))

    # --- formal definition
    if "definition" in wanted:
        story.append(_p("1. Formal definition", h2))
        story.append(_p("M = (Q, \u03a3, \u03b4, q0, F)", code))
        for line in (f"Q = {_set(nfa.states)}", f"\u03a3 = {_set(nfa.alphabet)}", f"q0 = {nfa.start_state}",
                     f"F = {_set(nfa.accept_states)}",
                     "\u03b4 : Q \u00d7 (\u03a3 \u222a {\u03b5}) \u2192 subsets of Q  (see the transition table)"
                     if has_epsilon else "\u03b4 : Q \u00d7 \u03a3 \u2192 subsets of Q  (see the transition table)"):
            story.append(_p(line.replace("\u00d7", "x").replace("\u222a", "U") if not _fonts()[2] else line, base))

    # --- diagram
    if "diagram" in wanted:
        story.append(_p("2. State diagram", h2))
        story.append(KeepTogether([_diagram(nfa, content_width, 300),
                                   _p("Double circle = accepting state; the arrow from nowhere marks the start state.", small)]))

    # --- transition table
    if "table" in wanted:
        story.append(_p("3. Transition table", h2))
        rows = _transition_rows(nfa)
        columns = len(rows[0])
        first = content_width * 0.22
        story.append(_table(rows, [first] + [(content_width - first) / (columns - 1)] * (columns - 1)))
        story.append(_p("\u2192 marks the start state and * an accepting state. '-' means no transition.", small))

    # --- language sample
    if "sample" in wanted:
        story.append(_p("4. Language sample (all short strings)", h2))
        rows = language_sample(nfa)
        accepted = [_word(w) for w, ok in rows if ok][:16]
        rejected = [_word(w) for w, ok in rows if not ok][:16]
        max_len = max((len(w) for w, _ in rows), default=0)
        story.append(_p(f"Every string up to length {max_len} was run through the machine ({len(rows)} strings). "
                        "\u03b5 is the empty string.", small))
        story.append(Spacer(1, 3))
        sample = [[_t("Shortest accepted"), _t("Shortest rejected")],
                  [Paragraph(escape(_t(", ".join(accepted) or "none")), base),
                   Paragraph(escape(_t(", ".join(rejected) or "none")), base)]]
        story.append(_table(sample, [content_width / 2] * 2, zebra=False))

    # --- test runs
    words = list(test_strings)[:12]
    if "runs" in wanted and words:
        story.append(_p("5. Test runs", h2))
        for word in words:
            heading = f"Input: {_word(word)}"
            try:
                result = nfa.simulate(word)
            except AutomatonError as exc:
                story.append(KeepTogether([_p(heading + "  -  skipped", base), _p(str(exc), small)]))
                continue
            verdict = "ACCEPTED" if result.accepted else "REJECTED"
            colour = "#2E7D32" if result.accepted else "#C62828"
            rows = [[_t("Step"), _t("Symbol read"), _t("Active states after \u03b5-closure")]]
            for step in result.trace:
                symbol = "(start)" if step["symbol"] == "START" else step["symbol"]
                rows.append([str(step["step"]), _t(symbol), _t(_set(step["after_epsilon_closure"]))])
            block = [Paragraph(f"{escape(_t(heading))}  \u2192  <font color='{colour}'><b>{verdict}</b></font>"
                               .replace("\u2192", "-&gt;" if not _fonts()[2] else "\u2192"), base),
                     Spacer(1, 3),
                     _table(rows, [content_width * 0.12, content_width * 0.22, content_width * 0.66], font_size=8.5)]
            if result.accepted and result.accepting_path:
                hops = result.accepting_path
                path = hops[0]["from"] + "".join(f" -{hop['symbol']}\u2192 {hop['to']}" for hop in hops)
                block.append(_p("Accepting path: " + path, small))
            block.append(Spacer(1, 8))
            story.append(KeepTogether(block))

    # --- DFA equivalent
    if "dfa" in wanted:
        dfa = nfa_to_dfa(nfa)
        story.append(_p("6. Equivalent DFA (subset construction)", h2))
        symbols = dfa["alphabet"]
        rows = [[_t("DFA state"), _t("NFA states")] + [_t(s) for s in symbols]]
        accepting = set(dfa["accept_states"])
        for state in dfa["states"][:40]:
            marker = ("\u2192 " if state == dfa["start_state"] else "") + ("* " if state in accepting else "")
            rows.append([_t(marker + state), _t(_set(dfa["subsets"][state]))]
                        + [_t(dfa["transitions"].get(state, {}).get(s, "-")) for s in symbols])
        count = len(dfa["states"])
        first, second = content_width * 0.2, content_width * 0.4
        rest = (content_width - first - second) / max(len(symbols), 1)
        story.append(_table(rows, [first, second] + [rest] * len(symbols)))
        story.append(_p(f"The NFA has {len(nfa.states)} states; the equivalent DFA has {count}."
                        + (" Only the first 40 rows are shown." if count > 40 else ""), small))

    # --- verification examples
    examples = [(w, True) for w in accepted_examples] + [(w, False) for w in rejected_examples]
    if "examples" in wanted and examples:
        story.append(_p("7. Verification examples", h2))
        rows = [[_t("String"), _t("Expected"), _t("Simulator"), _t("Match")]]
        for word, expected in examples[:20]:
            try:
                actual = nfa.simulate(word, include_path=False).accepted
                rows.append([_t(_word(word)), "accept" if expected else "reject",
                             "accept" if actual else "reject", "yes" if actual == expected else "NO"])
            except AutomatonError:
                rows.append([_t(_word(word)), "accept" if expected else "reject", "outside alphabet", "NO"])
        story.append(_table(rows, [content_width * f for f in (0.34, 0.22, 0.26, 0.18)]))

    if notes.strip():
        story.append(_p("Notes", h2))
        story.append(_p(notes.strip(), base))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(regular, 8)
        canvas.setFillColor(colors.HexColor("#90A4AE"))
        canvas.drawString(16 * mm, 9 * mm, "NFA Studio")
        canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
