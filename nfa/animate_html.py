"""Self-contained HTML/SVG/JavaScript animation of an NFA run (no external libraries, no network).

`build_animation_html` returns (html, height) for streamlit.components.v1.html. The page has play / pause,
step forward / back, a scrubber, a speed selector, a highlighted input tape and tokens that travel along the
edges that each step really uses (including epsilon-moves). The final frame turns the active states green
(accepted) or red (rejected).

**v2** – particle trails, glow effects, smoother easing, pulsing active states, animated verdict banner,
  edge label highlight, keyboard shortcuts, tooltip on hover, dark-mode compatible palette, responsive layout.
"""
from __future__ import annotations

import html as _html
import json

from .anim import build_frames
from .core import NFA, SimulationResult
from .layout import compute_layout

_TEMPLATE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><!-- run __NONCE__ -->
<style>
  *{box-sizing:border-box;-webkit-font-smoothing:antialiased}
  body{margin:0;font-family:"Inter","Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#1E293B;background:transparent}

  /* ——— Card container ——— */
  .card{background:linear-gradient(135deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;
        border-radius:20px;padding:16px 18px;box-shadow:0 4px 24px rgba(15,23,42,.06),0 1px 3px rgba(15,23,42,.04)}

  /* ——— Top bar: tape + verdict ——— */
  .top{display:flex;align-items:center;justify-content:space-between;gap:14px;min-height:58px;flex-wrap:wrap}

  /* Input tape cells */
  #tape{display:flex;flex-wrap:wrap;gap:5px}
  .cell{display:inline-flex;align-items:center;justify-content:center;min-width:2.4em;text-align:center;
        padding:7px 11px;border-radius:10px;font:700 17px "JetBrains Mono","Fira Code",Consolas,monospace;
        transition:all .3s cubic-bezier(.4,0,.2,1);position:relative;overflow:hidden}
  .cell.todo{border:2px dashed #94A3B8;color:#475569;background:#F8FAFC}
  .cell.done{background:#E2E8F0;color:#94A3B8;border:2px solid #E2E8F0;transform:scale(.95)}
  .cell.cur{background:linear-gradient(135deg,#FCD34D,#FBBF24);color:#1E293B;border:2px solid #F59E0B;
            transform:translateY(-4px) scale(1.08);box-shadow:0 6px 16px rgba(245,158,11,.4);
            animation:pulse-cell .8s ease-in-out infinite alternate}
  .cell.empty{border:2px dashed #94A3B8;color:#64748B;font-weight:500}
  @keyframes pulse-cell{0%{box-shadow:0 6px 16px rgba(245,158,11,.4)}100%{box-shadow:0 8px 24px rgba(245,158,11,.6)}}

  /* Verdict badge */
  .verdict{font-weight:800;font-size:17px;padding:8px 20px;border-radius:999px;opacity:0;
           transform:scale(.7) translateY(8px);transition:all .5s cubic-bezier(.34,1.56,.64,1)}
  .verdict.show{opacity:1;transform:scale(1) translateY(0)}
  .verdict.accepted{background:linear-gradient(135deg,#D1FAE5,#A7F3D0);color:#065F46;border:2px solid #34D399;
                    box-shadow:0 4px 16px rgba(52,211,153,.3)}
  .verdict.rejected{background:linear-gradient(135deg,#FEE2E2,#FECACA);color:#991B1B;border:2px solid #F87171;
                    box-shadow:0 4px 16px rgba(248,113,113,.3)}

  /* ——— SVG stage with subtle dot-grid canvas texture ——— */
  #stage{margin:12px 0 8px;overflow-x:auto;border-radius:16px;
         background-color:#F8FAFC;
         background-image:radial-gradient(#CBD5E1 1.1px, transparent 1.1px);
         background-size:18px 18px;
         border:1px solid #CBD5E1;padding:10px;box-shadow:inset 0 1px 4px rgba(15,23,42,.04)}
  svg{display:block;margin:0 auto}

  /* Edges */
  .edge path{fill:none;stroke:#64748B;stroke-width:2;marker-end:url(#arr);
             transition:stroke .3s,stroke-width .3s,filter .3s}
  .edge text{font:700 13px "JetBrains Mono",Consolas,monospace;fill:#334155;text-anchor:middle;
             paint-order:stroke;stroke:#F8FAFC;stroke-width:5px;stroke-linejoin:round;
             transition:fill .3s,font-size .3s}
  .edge.hot path{stroke:#4F46E5;stroke-width:3.5;marker-end:url(#arrHot);
                 filter:drop-shadow(0 0 6px rgba(79,70,229,.45))}
  .edge.hot text{fill:#3730A3;font-size:14px}

  /* Nodes */
  .node circle{fill:#FFFFFF;stroke:#475569;stroke-width:2;transition:all .4s cubic-bezier(.4,0,.2,1)}
  .node circle.ring{fill:none;stroke:#0D9488}
  .node text{font:700 14px "Inter","Segoe UI",sans-serif;fill:#0F172A;text-anchor:middle;dominant-baseline:central;
             transition:fill .3s}
  .node.active circle:first-child{fill:#DBEAFE;stroke:#4F46E5;stroke-width:3;
                                   filter:drop-shadow(0 0 10px rgba(79,70,229,.4));
                                   animation:pulse-node 1.2s ease-in-out infinite alternate}
  .node.accepted circle:first-child{fill:#A7F3D0;stroke:#059669;stroke-width:3;
                                     filter:drop-shadow(0 0 12px rgba(5,150,105,.5))}
  .node.rejected circle:first-child{fill:#FECACA;stroke:#DC2626;stroke-width:3;
                                     filter:drop-shadow(0 0 12px rgba(220,38,38,.5))}
  @keyframes pulse-node{0%{filter:drop-shadow(0 0 8px rgba(79,70,229,.3))}
                        100%{filter:drop-shadow(0 0 16px rgba(79,70,229,.6))}}

  /* Travelling dots */
  .dot{stroke:#fff;stroke-width:2;filter:drop-shadow(0 0 4px currentColor)}
  .dot.consume{fill:#4F46E5}
  .dot.eps{fill:#0D9488}
  .trail{fill:none;stroke-width:3;opacity:.3;stroke-dasharray:4 6}
  .trail.consume{stroke:#4F46E5}
  .trail.eps{stroke:#0D9488}

  /* Narration box */
  #msg{min-height:48px;padding:10px 14px;border-radius:12px;
       background:linear-gradient(135deg,#F1F5F9,#E2E8F0);font-size:14.5px;line-height:1.5;color:#334155;
       border-left:4px solid #3B82F6;transition:border-color .3s}
  #msg.final-accept{border-left-color:#10B981}
  #msg.final-reject{border-left-color:#EF4444}

  /* Controls */
  .controls{display:flex;align-items:center;gap:8px;margin-top:12px;flex-wrap:wrap}
  button{font:600 13px "Inter","Segoe UI",sans-serif;border:1px solid #CBD5E1;background:#FFFFFF;
         color:#334155;border-radius:12px;padding:8px 14px;cursor:pointer;transition:all .2s;
         display:inline-flex;align-items:center;gap:4px}
  button:hover{background:#F1F5F9;border-color:#94A3B8;transform:translateY(-1px);
               box-shadow:0 2px 8px rgba(0,0,0,.06)}
  button:active{transform:translateY(0);box-shadow:none}
  button.primary{background:linear-gradient(135deg,#2563EB,#1D4ED8);color:#fff;border-color:#1D4ED8;
                 min-width:110px;box-shadow:0 2px 10px rgba(37,99,235,.3)}
  button.primary:hover{background:linear-gradient(135deg,#1D4ED8,#1E40AF);
                       box-shadow:0 4px 16px rgba(37,99,235,.4)}
  input[type=range]{flex:1;min-width:140px;accent-color:#2563EB;height:6px}
  select{font:600 13px "Inter","Segoe UI",sans-serif;border:1px solid #CBD5E1;border-radius:12px;
         padding:7px 10px;background:#fff;color:#334155;cursor:pointer}
  #counter{font:600 12px "JetBrains Mono",Consolas,monospace;color:#64748B;min-width:92px;text-align:right}

  /* Legend */
  .legend{display:flex;gap:16px;flex-wrap:wrap;font-size:11.5px;color:#64748B;margin-top:10px;
          padding-top:10px;border-top:1px solid #E2E8F0}
  .legend span{display:inline-flex;align-items:center;gap:5px}
  .legend i{display:inline-block;width:12px;height:12px;border-radius:50%;flex-shrink:0}

  /* Keyboard hint */
  .kbd-hint{font-size:11px;color:#94A3B8;margin-top:4px;text-align:right}
  kbd{background:#F1F5F9;border:1px solid #CBD5E1;border-radius:4px;padding:1px 5px;font-size:10px;
      font-family:"JetBrains Mono",Consolas,monospace}
</style></head>
<body>
<div class="card">
  <div class="top"><div id="tape"></div><div id="verdict" class="verdict"></div></div>
  <div id="stage">__SVG__</div>
  <div id="msg"></div>
  <div class="controls">
    <button id="first" title="Back to the start (Home)">⏮</button>
    <button id="prev" title="Previous step (←)">◀</button>
    <button id="play" class="primary">▶ Play</button>
    <button id="next" title="Next step (→)">▶⏐</button>
    <input id="scrub" type="range" min="0" max="0" value="0" title="Scrub through steps">
    <select id="speed" title="Speed">
      <option value="0.5">0.5×</option>
      <option value="1" selected>1×</option>
      <option value="1.5">1.5×</option>
      <option value="2">2×</option>
      <option value="3">3×</option>
    </select>
    <span id="counter"></span>
  </div>
  <div class="legend">
    <span><i style="background:#DBEAFE;border:2px solid #4F46E5"></i>active state</span>
    <span><i style="background:#4F46E5"></i>reading symbol</span>
    <span><i style="background:#0D9488"></i>&epsilon;-move</span>
    <span><i style="background:#A7F3D0;border:2px solid #059669"></i>accepted</span>
    <span><i style="background:#FECACA;border:2px solid #DC2626"></i>rejected</span>
  </div>
  <div class="kbd-hint"><kbd>Space</kbd> play/pause &nbsp; <kbd>←</kbd><kbd>→</kbd> step &nbsp; <kbd>Home</kbd> reset</div>
</div>
<script>
(function(){
var D = __DATA__;
var NS = "http://www.w3.org/2000/svg";
var nodeEl = D.nodes.map(function(n, i){ return document.getElementById("n" + i); });
var edgeEl = D.edges.map(function(e, i){ return document.getElementById("e" + i); });
var tokens = document.getElementById("tokens");
var tapeEl = document.getElementById("tape");
var msgEl = document.getElementById("msg");
var verdictEl = document.getElementById("verdict");
var scrub = document.getElementById("scrub");
var playBtn = document.getElementById("play");
var speedSel = document.getElementById("speed");
var counter = document.getElementById("counter");
var last = D.frames.length - 1;
var idx = 0, playing = false, runId = 0, loopId = 0, speed = 1;
scrub.max = last;

function esc(s){ return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
function sleep(ms){ return new Promise(function(r){ setTimeout(r, ms); }); }

function renderTape(pos){
  var h = "";
  if (!D.word.length) { h = '<span class="cell empty">\u03b5 (empty input)</span>'; }
  else { D.word.forEach(function(ch, i){
    var cls = i === pos - 1 ? "cell cur" : (i < pos ? "cell done" : "cell todo");
    h += '<span class="' + cls + '">' + esc(ch) + '</span>';
  }); }
  tapeEl.innerHTML = h;
}

function renderMsg(f){
  msgEl.innerHTML = "<b>" + esc(f.title) + "</b> " + esc(f.detail);
  msgEl.className = f.final ? (f.outcome === "accepted" ? "final-accept" : "final-reject") : "";
}

function renderVerdict(f){
  if (f.final) {
    verdictEl.className = "verdict show " + f.outcome;
    verdictEl.textContent = f.outcome === "accepted" ? "\u2705 ACCEPTED" : "\u274c REJECTED";
  } else { verdictEl.className = "verdict"; verdictEl.textContent = ""; }
}

function renderNodes(f){
  nodeEl.forEach(function(n){ n.setAttribute("class", "node"); });
  f.active.forEach(function(i){
    var cls = "node active";
    if (f.final) {
      if (f.outcome === "accepted" && D.nodes[i].accept) cls = "node accepted";
      else if (f.outcome === "rejected") cls = "node rejected";
    }
    nodeEl[i].setAttribute("class", cls);
  });
}

function clearMotion(){
  edgeEl.forEach(function(e){ e.classList.remove("hot"); });
  while (tokens.firstChild) tokens.removeChild(tokens.firstChild);
}

function render(i){
  idx = i;
  var f = D.frames[i];
  clearMotion();
  renderTape(f.pos); renderMsg(f); renderNodes(f); renderVerdict(f);
  scrub.value = i;
  counter.textContent = "Step " + i + " / " + last;
  setPlay();
}

function setPlay(){
  playBtn.innerHTML = playing ? "\u23f8 Pause" : (idx >= last && last > 0 ? "\u21ba Replay" : "\u25b6 Play");
}

function pointAt(path, frac){
  try { return path.getPointAtLength(path.getTotalLength() * frac); } catch (e) { return null; }
}

/* smoother easing */
function ease(t){
  if (t < 0.5) { var t2 = 2*t; return 0.5 * t2*t2*t2; }
  var t2 = 2*t - 2; return 0.5 * (t2*t2*t2 + 2);
}

function travel(list, ms, cls){
  return new Promise(function(resolve){
    if (!list.length) { resolve(); return; }
    var my = runId;
    var dots = list.map(function(k){
      edgeEl[k].classList.add("hot");
      var c = document.createElementNS(NS, "circle");
      c.setAttribute("r", "7"); c.setAttribute("class", "dot " + cls);
      tokens.appendChild(c);
      /* particle trail path */
      var trail = document.createElementNS(NS, "path");
      trail.setAttribute("class", "trail " + cls);
      trail.setAttribute("d", "");
      tokens.insertBefore(trail, c);
      return { c: c, p: edgeEl[k].querySelector("path"), trail: trail, points: "" };
    });
    var t0 = null;
    function frame(now){
      if (my !== runId) { resolve(); return; }
      if (t0 === null) t0 = now;
      var t = Math.min(1, (now - t0) / ms), e = ease(t);
      dots.forEach(function(d){
        var p = pointAt(d.p, e);
        if (p) {
          d.c.setAttribute("cx", p.x); d.c.setAttribute("cy", p.y);
          /* build trail */
          if (d.points) d.points += " L" + p.x.toFixed(1) + "," + p.y.toFixed(1);
          else d.points = "M" + p.x.toFixed(1) + "," + p.y.toFixed(1);
          d.trail.setAttribute("d", d.points);
        }
      });
      if (t < 1) requestAnimationFrame(frame); else {
        /* fade out trails */
        dots.forEach(function(d){ d.trail.style.transition = "opacity .4s"; d.trail.style.opacity = "0"; });
        setTimeout(function(){ dots.forEach(function(d){ if(d.trail.parentNode) d.trail.parentNode.removeChild(d.trail); }); }, 420);
        resolve();
      }
    }
    requestAnimationFrame(frame);
  });
}

async function forwardTo(i){
  var my = ++runId;
  var f = D.frames[i];
  clearMotion();
  renderTape(f.pos); renderMsg(f);
  verdictEl.className = "verdict"; verdictEl.textContent = "";
  await travel(f.consume, 650 / speed, "consume");
  if (my !== runId) return false;
  await travel(f.eps, 500 / speed, "eps");
  if (my !== runId) return false;
  render(i);
  return true;
}

async function play(){
  if (playing) return;
  var me = ++loopId;
  playing = true; setPlay();
  if (idx >= last) { render(0); playing = true; setPlay(); await sleep(400 / speed); }
  while (playing && me === loopId && idx < last) {
    var ok = await forwardTo(idx + 1);
    if (!ok || !playing || me !== loopId) break;
    await sleep(450 / speed);
  }
  if (me === loopId) { playing = false; setPlay(); }
}

function stopAll(){ playing = false; loopId++; runId++; }
document.getElementById("first").onclick = function(){ stopAll(); render(0); };
document.getElementById("prev").onclick = function(){ stopAll(); render(Math.max(0, idx - 1)); };
document.getElementById("next").onclick = function(){ stopAll(); if (idx < last) forwardTo(idx + 1); };
playBtn.onclick = function(){ if (playing) { stopAll(); render(idx); } else { play(); } };
scrub.oninput = function(){ stopAll(); render(parseInt(scrub.value, 10)); };
speedSel.onchange = function(){ speed = parseFloat(speedSel.value) || 1; };

/* Keyboard shortcuts */
document.addEventListener("keydown", function(e){
  if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
  if (e.code === "Space") { e.preventDefault(); playBtn.click(); }
  else if (e.code === "ArrowLeft") { e.preventDefault(); document.getElementById("prev").click(); }
  else if (e.code === "ArrowRight") { e.preventDefault(); document.getElementById("next").click(); }
  else if (e.code === "Home") { e.preventDefault(); document.getElementById("first").click(); }
});

window.__nfa = { render: render, play: play, forwardTo: forwardTo, stopAll: stopAll, state: function(){ return { idx: idx, playing: playing, last: last }; } };
render(0);
setTimeout(function(){ if (last > 0) play(); }, 600);
})();
</script>
</body></html>
"""


def _path_d(edge) -> str:
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = edge.p0, edge.c1, edge.c2, edge.p1
    return f"M{x0:.1f},{y0:.1f} C{x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} {x3:.1f},{y3:.1f}"


def build_svg(nfa: NFA, layout=None) -> tuple[str, dict, dict]:
    """SVG markup plus the node / edge index maps used by the script."""
    layout = layout or compute_layout(nfa)
    node_index = {name: i for i, name in enumerate(layout.nodes)}
    edge_index = {(e.src, e.dst): i for i, e in enumerate(layout.edges)}
    min_width = int(min(layout.width, 1400))
    max_width = int(layout.width * 1.25)
    parts = [
        f'<svg id="diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {layout.width:.0f} {layout.height:.0f}" '
        f'style="width:100%;min-width:{min_width}px;max-width:{max_width}px">',
        '<defs>'
        '<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
        '<path d="M0,0 L10,5 L0,10 z" fill="#64748B"/></marker>'
        '<marker id="arrHot" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
        '<path d="M0,0 L10,5 L0,10 z" fill="#4F46E5"/></marker>'
        '<filter id="glow"><feGaussianBlur stdDeviation="3" result="blur"/>'
        '<feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        '</defs>',
    ]
    (sx0, sy0), (sx1, sy1) = layout.start_arrow
    parts.append(
        f'<path d="M{sx0:.1f},{sy0:.1f} L{sx1:.1f},{sy1:.1f}" fill="none" stroke="#475569" stroke-width="2.2" '
        f'marker-end="url(#arr)"/>'
    )
    for i, edge in enumerate(layout.edges):
        lx, ly = edge.label_pos
        parts.append(
            f'<g class="edge" id="e{i}"><path d="{_path_d(edge)}"/>'
            f'<text x="{lx:.1f}" y="{ly:.1f}" dy=".35em">{_html.escape(edge.label)}</text></g>'
        )
    for name, (x, y) in layout.nodes.items():
        i = node_index[name]
        ring = (f'<circle class="ring" cx="{x:.1f}" cy="{y:.1f}" r="{layout.radius - 5:.1f}" '
                f'stroke="#475569" stroke-width="1.6"/>') if name in nfa.accept_states else ""
        parts.append(
            f'<g class="node" id="n{i}"><circle cx="{x:.1f}" cy="{y:.1f}" r="{layout.radius:.1f}"/>{ring}'
            f'<text x="{x:.1f}" y="{y:.1f}">{_html.escape(name)}</text></g>'
        )
    parts.append('<g id="tokens"></g></svg>')
    return "".join(parts), node_index, edge_index


def build_animation_html(nfa: NFA, word: str, result: SimulationResult, nonce: str = "") -> tuple[str, int]:
    """Return (html, suggested_height_px) for the interactive run animation.

    `nonce` only makes the page text different, so Streamlit remounts it (and autoplays) on every Run click.
    """
    layout = compute_layout(nfa)
    svg, node_index, edge_index = build_svg(nfa, layout)
    frames = []
    for frame in build_frames(nfa, word, result):
        frames.append({
            "title": frame.title,
            "detail": frame.detail,
            "pos": frame.step,
            "active": sorted(node_index[s] for s in frame.active if s in node_index),
            "consume": [edge_index[e] for e in frame.consume_edges if e in edge_index],
            "eps": [edge_index[e] for e in frame.eps_edges if e in edge_index],
            "final": frame.final,
            "outcome": frame.outcome,
        })
    data = {
        "word": list(word),
        "nodes": [{"name": name, "accept": name in nfa.accept_states} for name in layout.nodes],
        "edges": [{"src": e.src, "dst": e.dst} for e in layout.edges],
        "frames": frames,
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = (_TEMPLATE.replace("__SVG__", svg).replace("__DATA__", payload)
            .replace("__NONCE__", _html.escape(str(nonce)).replace("--", "- -")))
    width = max(950, min(layout.width, 1400))
    svg_height = layout.height * min(max(width, 0), layout.width * 1.25) / layout.width
    return page, int(min(max(svg_height, 240), 760) + 290)
