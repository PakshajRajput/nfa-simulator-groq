"""NFA-only SVG, PNG, and paginated PDF report generation."""
from io import BytesIO
from itertools import product
from xml.sax.saxutils import escape

from fastapi import HTTPException
from fastapi.responses import Response

from nfa.core import AutomatonError, EPSILON, NFA
from nfa.exports import nfa_to_png, nfa_to_svg
from .nfa_service import diagnose


def _simulate(nfa: NFA, word: str):
    try:
        return nfa.simulate(word)
    except AutomatonError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def svg_response(nfa: NFA) -> Response:
    return Response(nfa_to_svg(nfa), media_type="image/svg+xml", headers={"Content-Disposition": 'attachment; filename="nfa-diagram.svg"'})


def png_response(nfa: NFA) -> Response:
    try:
        data = nfa_to_png(nfa)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503 if isinstance(exc, RuntimeError) else 422, detail=str(exc)) from exc
    return Response(data, media_type="image/png", headers={"Content-Disposition": 'attachment; filename="nfa-diagram.png"'})


def create_pdf_report(
    nfa: NFA,
    word: str,
    title: str,
    report_type: str = "quick",
    description: str = "",
    accepted_examples: list[str] | None = None,
    rejected_examples: list[str] | None = None,
) -> Response:
    result = _simulate(nfa, word)
    if report_type not in {"quick", "academic"}:
        raise HTTPException(status_code=422, detail="Report type must be 'quick' or 'academic'.")
    try:
        from reportlab.graphics.shapes import Circle, Drawing, Line, Path, Polygon, Rect, String
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="PDF reports require the ReportLab dependency.") from exc

    def safe(value: object) -> str:
        return escape(str(value).replace("ε", "epsilon").replace("∅", "empty set").replace("Σ", "Sigma").replace("δ", "delta").replace("→", "->").replace("—", "-").replace("–", "-").replace("’", "'"))

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="StudioTitle", parent=styles["Title"], textColor=colors.HexColor("#5145b5"), fontSize=20, leading=25, spaceAfter=6))
    styles.add(ParagraphStyle(name="StudioSection", parent=styles["Heading2"], textColor=colors.HexColor("#5145b5"), fontSize=12, leading=15, spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="StudioCell", parent=styles["BodyText"], fontSize=8, leading=10, wordWrap="CJK"))
    styles.add(ParagraphStyle(name="StudioSmall", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#687184")))
    page_width, page_height = A4
    margin = 15 * mm
    content_width = page_width - 2 * margin
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=margin, rightMargin=margin, topMargin=17*mm,
                                 bottomMargin=16*mm, title=title, author="NFA Studio", allowSplitting=1)

    def p(value: object, style="StudioCell"):
        return Paragraph(safe(value), styles[style])

    def table(rows, widths, repeat=1):
        shaped = [[p(cell) for cell in row] for row in rows]
        result_table = Table(shaped, colWidths=widths, repeatRows=repeat, splitByRow=1, hAlign="LEFT")
        result_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeafd")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#443a9e")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f8fb")]),
            ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#d9dce5")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return result_table

    # Build the diagram from the same NFA layout used by the SVG export.
    from nfa.layout import compute_layout
    layout = compute_layout(nfa)
    drawing = Drawing(layout.width, layout.height)

    def arrow(tip, control):
        tx, ty = tip[0], layout.height-tip[1]
        cx, cy = control[0], layout.height-control[1]
        dx, dy = tx-cx, ty-cy
        length = (dx*dx+dy*dy)**.5 or 1
        ux, uy = dx/length, dy/length
        base_x, base_y = tx-7*ux, ty-7*uy
        nx, ny = -uy*3.2, ux*3.2
        drawing.add(Polygon([tx,ty,base_x+nx,base_y+ny,base_x-nx,base_y-ny], fillColor=colors.HexColor("#64748b"), strokeColor=None))

    (sx0, sy0), (sx1, sy1) = layout.start_arrow
    drawing.add(Line(sx0, layout.height-sy0, sx1, layout.height-sy1, strokeColor=colors.HexColor("#475569"), strokeWidth=1.8))
    arrow((sx1, sy1), (sx0, sy0))
    for edge in layout.edges:
        path = Path(strokeColor=colors.HexColor("#64748b"), strokeWidth=1.4, fillColor=None)
        path.moveTo(edge.p0[0], layout.height-edge.p0[1])
        path.curveTo(edge.c1[0], layout.height-edge.c1[1], edge.c2[0], layout.height-edge.c2[1], edge.p1[0], layout.height-edge.p1[1])
        drawing.add(path)
        arrow(edge.p1, edge.c2)
        lx, ly = edge.label_pos
        drawing.add(Rect(lx-max(12,len(edge.label)*3.4), layout.height-ly-8, max(24,len(edge.label)*6.8), 14, fillColor=colors.white, strokeColor=None))
        drawing.add(String(lx, layout.height-ly-3.5, edge.label, fontName="Helvetica", fontSize=9, textAnchor="middle", fillColor=colors.HexColor("#263238")))
    for state, (x, y) in layout.nodes.items():
        cy = layout.height-y
        drawing.add(Circle(x, cy, layout.radius, fillColor=colors.HexColor("#eef2ff") if state == nfa.start_state else colors.white, strokeColor=colors.HexColor("#334155"), strokeWidth=1.6))
        if state in nfa.accept_states:
            drawing.add(Circle(x, cy, layout.radius-5, fillColor=None, strokeColor=colors.HexColor("#334155"), strokeWidth=1.2))
        drawing.add(String(x, cy-3.5, state, fontName="Helvetica-Bold", fontSize=9, textAnchor="middle", fillColor=colors.HexColor("#172033")))
    scale = min(1.0, content_width / max(1, layout.width), 100*mm / max(1, layout.height))
    drawing.scale(scale, scale); drawing.width = layout.width*scale; drawing.height = layout.height*scale

    diagnostics = diagnose(nfa)
    rows, tree_truncated = _computation_tree(nfa, word, limit=120) if report_type == "academic" else ([], False)
    story = [p(title, "StudioTitle")]
    if description.strip(): story.append(p(description.strip(), "StudioSmall"))
    story.extend([p("Acceptance calculated by the authoritative Python NFA engine.", "StudioSmall"), Spacer(1, 6),
                  p("Simulation result", "StudioSection"),
                  table([["Verdict", "Input", "Final active states"],
                         ["ACCEPTED" if result.accepted else "REJECTED", word if word else "epsilon (empty string)", ", ".join(sorted(result.final_states)) or "empty set"]],
                        [content_width*.2, content_width*.36, content_width*.44], repeat=1),
                  p("Formal definition", "StudioSection"),
                  p("M = (Q, Sigma, delta, q0, F)"),
                  table([["Set", "Definition"], ["Q", ", ".join(sorted(nfa.states))],
                         ["Sigma", ", ".join(sorted(nfa.alphabet)) or "empty set"], ["q0", nfa.start_state],
                         ["F", ", ".join(sorted(nfa.accept_states)) or "empty set"]], [content_width*.18, content_width*.82]),
                  p("State diagram", "StudioSection"), drawing,
                  p("Transition table", "StudioSection")])
    symbols = sorted(nfa.alphabet)
    has_epsilon = any(EPSILON in row for row in nfa.transitions.values())
    headings = ["State"] + symbols + (["epsilon"] if has_epsilon else [])
    transitions = [headings]
    for state in sorted(nfa.states):
        label = ("-> " if state == nfa.start_state else "") + ("* " if state in nfa.accept_states else "") + state
        destinations = [", ".join(sorted(nfa.transitions.get(state, {}).get(symbol, set()))) or "-" for symbol in symbols]
        if has_epsilon: destinations.append(", ".join(sorted(nfa.transitions.get(state, {}).get(EPSILON, set()))) or "-" )
        transitions.append([label] + destinations)
    first_width = content_width*.22
    story.append(table(transitions, [first_width] + [(content_width-first_width)/max(1,len(headings)-1)]*(len(headings)-1)))

    if report_type == "academic":
        story.append(p("State explanations", "StudioSection"))
        explanation_rows = [["State", "Role and behavior"]]
        reachable = set(nfa.epsilon_closure({nfa.start_state})); pending = list(reachable)
        while pending:
            source = pending.pop()
            for dests in nfa.transitions.get(source, {}).values():
                for dest in dests:
                    if dest not in reachable: reachable.add(dest); pending.append(dest)
        for state in sorted(nfa.states):
            outgoing = nfa.transitions.get(state, {})
            roles = ["start state" if state == nfa.start_state else "reachable" if state in reachable else "unreachable"]
            if state in nfa.accept_states: roles.append("accepting when all input is consumed")
            if not outgoing: roles.append("no outgoing transitions")
            else: roles.append("can move on " + ", ".join(sorted(outgoing)))
            explanation_rows.append([state, "; ".join(roles)])
        story.append(table(explanation_rows, [content_width*.2, content_width*.8]))
        story.append(p("Transition explanations", "StudioSection"))
        move_rows = [["From", "Condition", "Destination", "Meaning"]]
        for source in sorted(nfa.transitions):
            for symbol, destinations in sorted(nfa.transitions[source].items()):
                for dest in sorted(destinations):
                    move_rows.append([source, "epsilon" if symbol == EPSILON else symbol, dest,
                                      "move without consuming input" if symbol == EPSILON else f"consume {symbol}"])
        if len(move_rows) == 1: move_rows.append(["-", "-", "-", "No transitions are defined."])
        story.append(table(move_rows, [content_width*.18, content_width*.16, content_width*.2, content_width*.46]))

    story.append(p("Execution trace", "StudioSection"))
    trace_rows = [["Step", "Read", "Active before", "Moves taken", "After symbol", "After epsilon closure"]]
    for step in result.trace:
        taken = ", ".join(f'{move["from"]}->{move["to"]}' for move in step.get("transitions_taken", [])) or "-"
        closure_moves = ", ".join(f'{move["from"]}->{move["to"]}' for move in step.get("epsilon_transitions", [])) or "-"
        trace_rows.append([str(step["step"]), "start" if step["symbol"] == "START" else step["symbol"],
                           ", ".join(step["before_epsilon_closure"]) or "empty set", taken,
                           ", ".join(step["after_consuming"]) or "empty set",
                           ", ".join(step["after_epsilon_closure"]) or "empty set"])
        if report_type == "academic" and closure_moves != "-":
            trace_rows.append(["", "epsilon moves", "", closure_moves, "", ""])
    story.append(table(trace_rows, [content_width*.07, content_width*.1, content_width*.19, content_width*.24, content_width*.16, content_width*.24]))
    if result.accepted and result.accepting_path:
        path = " -> ".join([result.accepting_path[0]["from"]] + [edge["to"] for edge in result.accepting_path])
        story.extend([p("One reconstructed accepting path", "StudioSection"), p(path)])
    if report_type == "academic":
        story.append(p("Computation tree", "StudioSection"))
        tree_rows = [["Parent", "Position", "Move", "State", "Branch result"]]
        tree_rows.extend([[str(row["parent"] or "root"), str(row["position"]), row["via"], row["state"], row["status"]] for row in rows])
        story.append(table(tree_rows, [content_width*.12, content_width*.12, content_width*.14, content_width*.18, content_width*.44]))
        if tree_truncated:
            story.append(p("Computation tree truncated at 120 configurations. The acceptance result above is computed independently by the active-state-set simulator.", "StudioSmall"))
        story.append(p("Diagnostics", "StudioSection"))
        diagnostic_rows = [["Severity", "State / symbol", "Finding"]]
        diagnostic_rows.extend([[item["severity"], item.get("state", item.get("symbol", "-")), item["message"]] for item in diagnostics])
        if len(diagnostic_rows) == 1: diagnostic_rows.append(["ok", "-", "No non-blocking diagnostic warnings."])
        story.append(table(diagnostic_rows, [content_width*.16, content_width*.2, content_width*.64]))
        story.append(p("Sample verification", "StudioSection"))
        examples = [(sample, True) for sample in (accepted_examples or [])[:20]] + [(sample, False) for sample in (rejected_examples or [])[:20]]
        if examples:
            sample_rows = [["String", "Expected", "Engine result", "Match"]]
            for sample, expected in examples:
                try: actual = nfa.simulate(sample, include_path=False).accepted
                except AutomatonError: actual = False
                sample_rows.append([sample or "epsilon", "accept" if expected else "reject", "accept" if actual else "reject", "yes" if actual == expected else "no"])
            story.append(table(sample_rows, [content_width*.3, content_width*.2, content_width*.25, content_width*.25]))
            story.append(p("These supplied examples are sample checks only; they do not prove language equivalence.", "StudioSmall"))
        else:
            story.append(p("No independently labeled sample set was supplied with this report. The verdict and trace above are exact for the selected input; they do not establish language equivalence.", "StudioSmall"))
        story.extend([p("Conclusion and limitations", "StudioSection"),
                      p(f"The selected input is {('accepted' if result.accepted else 'rejected')} by the NFA. Acceptance is based on the complete active-state set after consuming the entire input. The report shows one reconstructed accepting path when available; it does not imply that only one computation exists. Computation-tree display is bounded and does not affect the verdict.", "StudioSmall")])

    def footer(canvas, doc):
        canvas.saveState(); canvas.setFont("Helvetica", 8); canvas.setFillColor(colors.HexColor("#81879a"))
        canvas.drawString(margin, 9*mm, "NFA Studio · Python engine result")
        canvas.drawRightString(page_width-margin, 9*mm, f"Page {doc.page}"); canvas.restoreState()
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    filename = "nfa-academic-report.pdf" if report_type == "academic" else "nfa-quick-report.pdf"
    return Response(buffer.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _computation_tree(nfa: NFA, word: str, limit: int) -> tuple[list[dict[str, object]], bool]:
    rows: list[dict[str, object]] = []
    accepting = nfa.accept_states
    truncated = False

    def expand(state: str, position: int, via: str, parent: int | None, seen: set[tuple[int, str]]):
        nonlocal truncated
        if len(rows) >= limit: return
        key = (position, state)
        row: dict[str, object] = {"parent": parent, "position": position, "via": via, "state": state, "status": "active"}
        index = len(rows); rows.append(row)
        if position == len(word) and state in accepting:
            row["status"] = "accepting leaf"; return
        moves = [(EPSILON, target, position) for target in sorted(nfa.transitions.get(state, {}).get(EPSILON, set()))]
        if position < len(word):
            moves.extend((word[position], target, position+1) for target in sorted(nfa.transitions.get(state, {}).get(word[position], set())))
        if not moves:
            row["status"] = f"dead: no transition on {word[position]}" if position < len(word) else "dead: input ended before acceptance"
            return
        children = 0
        for symbol, target, next_position in moves:
            next_key = (next_position, target)
            if next_key in seen:
                if len(rows) < limit:
                    rows.append({"parent": index, "position": next_position, "via": "epsilon" if symbol == EPSILON else symbol,
                                 "state": target, "status": "cycle stopped (configuration repeats)"})
                else:
                    truncated = True
                continue
            if len(rows) >= limit:
                row["status"] = "expanded until tree display limit"; truncated = True; return
            children += 1; expand(target, next_position, "epsilon" if symbol == EPSILON else symbol, index, seen | {next_key})
        if children == 0 and row["status"] == "active": row["status"] = "cycle stopped"

    expand(nfa.start_state, 0, "start", None, {(0, nfa.start_state)})
    return rows, truncated
