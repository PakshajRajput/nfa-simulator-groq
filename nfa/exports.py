"""Static SVG and high-resolution PNG exports for NFA diagrams."""
from __future__ import annotations

import io
import math
from html import escape

from .core import NFA
from .layout import bezier_point, compute_layout


def nfa_to_svg(nfa: NFA) -> str:
    layout = compute_layout(nfa)
    width, height = layout.width, layout.height
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="NFA state diagram" '
        f'width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.1f} {height:.1f}">',
        '<defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
        '<path d="M0,0 L10,4 L0,8 z" fill="#475569"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    (sx0, sy0), (sx1, sy1) = layout.start_arrow
    parts.append(f'<path d="M{sx0:.1f},{sy0:.1f} L{sx1:.1f},{sy1:.1f}" fill="none" stroke="#475569" stroke-width="2" marker-end="url(#arrow)"/>')
    for edge in layout.edges:
        label_x, label_y = edge.label_pos
        parts.append(
            f'<g fill="none" stroke="#64748b" stroke-width="1.8"><path d="M{edge.p0[0]:.1f},{edge.p0[1]:.1f} '
            f'C{edge.c1[0]:.1f},{edge.c1[1]:.1f} {edge.c2[0]:.1f},{edge.c2[1]:.1f} {edge.p1[0]:.1f},{edge.p1[1]:.1f}" marker-end="url(#arrow)"/></g>'
            f'<rect x="{label_x - max(12, len(edge.label) * 4):.1f}" y="{label_y - 10:.1f}" width="{max(24, len(edge.label) * 8):.1f}" height="20" rx="5" fill="#fff"/>'
            f'<text x="{label_x:.1f}" y="{label_y + 4:.1f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="13" fill="#263238">{escape(edge.label)}</text>'
        )
    for state, (x, y) in layout.nodes.items():
        fill = "#eef2ff" if state == nfa.start_state else "#ffffff"
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{layout.radius:.1f}" fill="{fill}" stroke="#334155" stroke-width="2"/>')
        if state in nfa.accept_states:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{layout.radius - 5:.1f}" fill="none" stroke="#334155" stroke-width="1.6"/>')
        parts.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="13" font-weight="600" fill="#172033">{escape(state)}</text>')
    parts.append('</svg>')
    return ''.join(parts)


def nfa_to_png(nfa: NFA, scale: int = 3) -> bytes:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("PNG export requires Pillow. Install the Pillow backend dependency.") from exc
    if not 1 <= scale <= 6:
        raise ValueError("PNG scale must be between 1 and 6.")
    layout = compute_layout(nfa)
    width, height = math.ceil(layout.width * scale), math.ceil(layout.height * scale)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = _font(ImageFont, 14 * scale)
    label_font = _font(ImageFont, 12 * scale)

    def point(xy):
        return (round(xy[0] * scale), round(xy[1] * scale))

    def arrow(tip, control):
        dx, dy = tip[0] - control[0], tip[1] - control[1]
        length = math.hypot(dx, dy) or 1
        ux, uy = dx / length, dy / length
        base = (tip[0] - ux * 10 * scale, tip[1] - uy * 10 * scale)
        perp = (-uy * 4 * scale, ux * 4 * scale)
        draw.polygon([point(tip), point((base[0] + perp[0], base[1] + perp[1])), point((base[0] - perp[0], base[1] - perp[1]))], fill="#475569")

    (sx0, sy0), (sx1, sy1) = layout.start_arrow
    draw.line([point((sx0, sy0)), point((sx1, sy1))], fill="#475569", width=2 * scale)
    arrow((sx1, sy1), (sx0, sy0))
    for edge in layout.edges:
        samples = [point(bezier_point(edge.p0, edge.c1, edge.c2, edge.p1, t / 32)) for t in range(33)]
        draw.line(samples, fill="#64748b", width=max(1, 2 * scale), joint="curve")
        arrow(edge.p1, edge.c2)
        x, y = point(edge.label_pos)
        bbox = draw.textbbox((x, y), edge.label, font=label_font, anchor="mm")
        pad = 4 * scale
        draw.rounded_rectangle((bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad), radius=3 * scale, fill="white")
        draw.text((x, y), edge.label, fill="#263238", font=label_font, anchor="mm")
    for state, (x0, y0) in layout.nodes.items():
        x, y = point((x0, y0)); radius = round(layout.radius * scale)
        box = (x - radius, y - radius, x + radius, y + radius)
        draw.ellipse(box, fill="#eef2ff" if state == nfa.start_state else "white", outline="#334155", width=2 * scale)
        if state in nfa.accept_states:
            inner = radius - 5 * scale
            draw.ellipse((x-inner, y-inner, x+inner, y+inner), outline="#334155", width=max(1, scale))
        draw.text((x, y), state, fill="#172033", font=font, anchor="mm")
    output = io.BytesIO()
    image.save(output, format="PNG", dpi=(240, 240), optimize=True)
    return output.getvalue()


def _font(font_module, size: int):
    for name in ("arial.ttf", "segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return font_module.truetype(name, size=size)
        except OSError:
            continue
    return font_module.load_default()
