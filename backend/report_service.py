"""PDF report generation for validated NFA simulations."""
from io import BytesIO
from xml.sax.saxutils import escape

from fastapi import HTTPException
from fastapi.responses import Response

from nfa.core import AutomatonError, NFA


def create_pdf_report(nfa: NFA, word: str, title: str) -> Response:
    try:
        result = nfa.simulate(word)
    except AutomatonError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="PDF reports require the ReportLab dependency.") from exc

    def p(value: object, style: str = "BodyText") -> Paragraph:
        text = str(value).replace("ε", "epsilon").replace("∅", "empty set")
        return Paragraph(escape(text), styles[style])

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=.6*inch, leftMargin=.6*inch,
                            topMargin=.7*inch, bottomMargin=.6*inch, title=title, author="NFA Studio")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="StudioTitle", parent=styles["Title"], textColor=colors.HexColor("#5145b5")))
    styles.add(ParagraphStyle(name="StudioSection", parent=styles["Heading2"], textColor=colors.HexColor("#5145b5"), spaceBefore=12))
    styles.add(ParagraphStyle(name="StudioCell", parent=styles["BodyText"], fontSize=8, leading=10))
    story = [p(title, "StudioTitle"), p("Acceptance result from the authoritative Python NFA engine."), Spacer(1, 10)]
    verdict = "ACCEPTED" if result.accepted else "REJECTED"
    story.extend([p("Simulation result", "StudioSection"), p(f"Input: {word if word else 'epsilon (empty string)'}"), p(f"Verdict: {verdict}")])
    story.append(p("Formal definition", "StudioSection"))
    definition = [["States Q", ", ".join(sorted(nfa.states)), "Alphabet Σ", ", ".join(sorted(nfa.alphabet) or ["∅"])],
                  ["Start state", nfa.start_state, "Accepting states F", ", ".join(sorted(nfa.accept_states) or ["∅"])]]
    story.append(Table([[p(cell, "StudioCell") for cell in row] for row in definition], colWidths=[1.2*inch, 2.1*inch, 1.25*inch, 2.0*inch], repeatRows=0))
    story.append(p("Transition function δ", "StudioSection"))
    transitions = [["From", "Input", "To"]]
    for source in sorted(nfa.states):
        for symbol, destinations in sorted(nfa.transitions.get(source, {}).items()):
            transitions.extend([[source, symbol, target] for target in sorted(destinations)])
    if len(transitions) == 1:
        transitions.append(["—", "—", "No transitions"])
    table = Table([[p(cell, "StudioCell") for cell in row] for row in transitions], colWidths=[2.2*inch]*3, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeafd")),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fafafe")]),
                               ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#ddddE8")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(table)
    story.append(p("Execution trace", "StudioSection"))
    trace = [["Step", "Read", "Before ε closure", "After symbol", "After ε closure"]]
    trace.extend([[str(row["step"]), "start" if row["symbol"] == "START" else row["symbol"],
                   ", ".join(row["before_epsilon_closure"]) or "—", ", ".join(row["after_consuming"]) or "∅",
                   ", ".join(row["after_epsilon_closure"]) or "∅"] for row in result.trace])
    trace_table = Table([[p(cell, "StudioCell") for cell in row] for row in trace],
                        colWidths=[.45*inch, .65*inch, 1.55*inch, 1.35*inch, 1.8*inch], repeatRows=1)
    trace_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf5f3")),
                                    ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#ddddE8")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(trace_table)
    if result.accepting_path:
        path = " → ".join(f'{edge["from"]} —{edge["symbol"]}→ {edge["to"]}' for edge in result.accepting_path)
        story.extend([p("One accepting path", "StudioSection"), p(path)])
    doc.build(story)
    return Response(buffer.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="nfa-simulation-report.pdf"'})

