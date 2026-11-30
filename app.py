"""NFA Studio: build, visualize, animate and document Non-Deterministic Finite Automata.

Tabs
  1. AI Generate   - describe a language in English (Groq) -> NFA
  2. Regex -> NFA  - Thompson's construction, compact view, side-by-side comparison, batch testing
  3. Build / Edit  - build an NFA by hand, or edit the current one (including an AI-generated NFA)
  4. Overview      - explanation, diagram, transition table, language sample, equivalent DFA
  5. Simulate      - interactive run animation (play / pause / step / scrub) and trace
  6. PDF Report    - export a report with diagram, tables, test runs and the equivalent DFA
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import os
import re

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from nfa.animate_html import build_animation_html
from nfa.benchmarks import BENCHMARKS
from nfa.compact import compact_nfa
from nfa.convert import automaton_kind, is_deterministic, language_sample, nfa_to_dfa
from nfa.core import NFA, AutomatonError, EPSILON
from nfa.llm import (
    GenerationError,
    explain_nfa,
    explain_trace,
    generate_nfa,
    generate_nfa_from_regex,
)
from nfa.regex import regex_to_nfa
from nfa.report import REPORTLAB_AVAILABLE, build_pdf_report
from nfa.viz import nfa_to_dot

st.set_page_config(page_title="NFA Studio", page_icon="🔀", layout="wide", initial_sidebar_state="expanded")

# ------------------------------------------------------------------ Global Styles (Slate / Indigo / Teal)
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    /* Root page */
    .block-container { padding-top: 1rem; max-width: 1320px; }
    html, body, p, h1, h2, h3, h4, label, input, textarea { font-family: 'Inter', 'Segoe UI', Roboto, sans-serif; }
    [data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
        font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
    }

    /* Hero header */
    .hero { background: linear-gradient(135deg, #0F172A 0%, #312E81 48%, #0D9488 100%); color: #fff;
            padding: 22px 28px 20px; border-radius: 20px; margin-bottom: 16px;
            box-shadow: 0 10px 30px rgba(15,23,42,.22); position: relative; overflow: hidden; }
    .hero::before { content: ''; position: absolute; top: -50%; right: -20%; width: 60%; height: 200%;
                    background: radial-gradient(circle, rgba(45,212,191,0.14) 0%, transparent 65%);
                    pointer-events: none; }
    .hero h1 { margin: 0; font-size: 1.9rem; font-weight: 800; letter-spacing: -0.3px; color: #fff; }
    .hero p { margin: 5px 0 0; opacity: .92; font-size: .92rem; color: #E2E8F0; }
    .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
    .chip { background: rgba(255,255,255,.14); backdrop-filter: blur(6px); border: 1px solid rgba(255,255,255,.24);
            color: #fff; padding: 5px 14px; border-radius: 999px; font-size: .82rem; font-weight: 600;
            transition: all .2s; }
    .chip:hover { background: rgba(255,255,255,.24); }

    /* Graphviz dot-grid canvas */
    [data-testid="stGraphVizChart"] {
        background-color: #F8FAFC;
        background-image: radial-gradient(#CBD5E1 1.1px, transparent 1.1px);
        background-size: 18px 18px;
        border: 1px solid #CBD5E1;
        border-radius: 16px;
        padding: 12px;
        box-shadow: inset 0 1px 4px rgba(15,23,42,.04);
    }

    /* Badges */
    .badge-pass { background: linear-gradient(135deg, #D1FAE5, #A7F3D0); color: #065F46;
                  padding: 4px 12px; border-radius: 999px; font-weight: 700; font-size: .85rem; }
    .badge-info { background: linear-gradient(135deg, #E0E7FF, #C7D2FE); color: #3730A3;
                  padding: 4px 12px; border-radius: 999px; font-weight: 700; font-size: .85rem; }
    .badge-warn { background: linear-gradient(135deg, #FEF3C7, #FDE68A); color: #92400E;
                  padding: 4px 12px; border-radius: 999px; font-weight: 700; font-size: .85rem; }

    /* Rounded alerts */
    .stAlert { border-radius: 12px; }

    /* Metrics */
    [data-testid="stMetric"] { background: linear-gradient(135deg, #FFFFFF, #F8FAFC); border: 1px solid #E2E8F0;
                                border-radius: 14px; padding: 12px 16px; box-shadow: 0 2px 8px rgba(15,23,42,.03); }
    [data-testid="stMetricLabel"] { font-weight: 600; color: #64748B; }
    [data-testid="stMetricValue"] { font-weight: 800; color: #0F172A; }

    /* Dataframes */
    .stDataFrame { border-radius: 12px; overflow: hidden; border: 1px solid #E2E8F0; }

    /* Buttons (override Streamlit default red primary button with Indigo-Teal) */
    .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
        border-radius: 12px; font-weight: 600; transition: all .2s;
    }
    .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
        transform: translateY(-1px); box-shadow: 0 4px 12px rgba(15,23,42,.10);
    }
    button[kind="primary"], [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
        background: linear-gradient(135deg, #4F46E5 0%, #0D9488 100%) !important;
        border: none !important;
        color: #FFFFFF !important;
        box-shadow: 0 4px 14px rgba(79,70,229,.28) !important;
    }
    button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {
        background: linear-gradient(135deg, #4338CA 0%, #0F766E 100%) !important;
        box-shadow: 0 6px 18px rgba(79,70,229,.38) !important;
    }

    /* Forms */
    .stForm { border: 1px solid #E2E8F0; border-radius: 16px; padding: 14px; background: #FFFFFF; }

    /* Sidebar */
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #F8FAFC, #F1F5F9); border-right: 1px solid #E2E8F0; }
    [data-testid="stSidebar"] .stButton > button { border-radius: 12px; }

    /* Expanders */
    [data-testid="stExpander"] { border: 1px solid #E2E8F0; border-radius: 14px; background: #FFFFFF; }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ helpers

def natural_key(name: str):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def fmt_set(states) -> str:
    return "{" + ", ".join(sorted(states, key=natural_key)) + "}" if states else "∅"


def parse_alphabet(text: str) -> list[str]:
    """Adaptably parse alphabet strings like '01', 'ab', '0, 1', '{a, b}', etc. into single-char symbols."""
    cleaned = text.replace("{", " ").replace("}", " ").strip()
    if not cleaned or cleaned.lower() == "auto":
        return []
    seen: list[str] = []
    for token in re.split(r"[,\s;]+", cleaned):
        if not token or token == EPSILON:
            continue
        if len(token) == 1:
            if token not in seen:
                seen.append(token)
        else:
            for ch in token:
                if ch != EPSILON and ch not in seen:
                    seen.append(ch)
    return seen


def _detect_alphabet_from_prompt(prompt: str) -> list[str]:
    """Infer alphabet from natural-language prompt when user leaves alphabet on 'auto'."""
    low = prompt.lower()
    brace = re.search(r"\{([^}]+)\}", prompt)
    if brace:
        parsed = parse_alphabet(brace.group(1))
        if parsed:
            return parsed
    if re.search(r"\b[01]{2,}\b", prompt) or "binary" in low or ("0" in prompt and "1" in prompt):
        return ["0", "1"]
    if re.search(r"\b[ab]{2,}\b", low) or ("'a'" in low and "'b'" in low):
        return ["a", "b"]
    return []


def _with_alphabet(nfa: NFA, declared: str) -> NFA:
    """Make sure every symbol the user declared is in the alphabet, so test strings over it never error."""
    extra = set(parse_alphabet(declared))
    if not extra or extra <= nfa.alphabet:
        return nfa
    return NFA(nfa.states, nfa.alphabet | extra, nfa.transitions, nfa.start_state, nfa.accept_states)


def automaton_key() -> str:
    return json.dumps(st.session_state.automaton_data, sort_keys=True)


def short_hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()[:8]


def load_automaton(nfa: NFA, name: str, *, explanation: str = "", intuition: str = "", smallest: str = "",
                   roles: dict | None = None, nondet: str = "", accepted: list[str] | None = None,
                   rejected: list[str] | None = None, notes: str = "", regex: str | None = None,
                   flash: tuple[str, str] | None = None) -> None:
    """Make `nfa` the current automaton and reset everything that describes it."""
    sample = language_sample(nfa)
    good = [w for w, ok in sample if ok]
    bad = [w for w, ok in sample if not ok]
    st.session_state.automaton_data = nfa.to_dict()
    st.session_state.current_name = name
    st.session_state.explanation = explanation
    st.session_state.intuition = intuition
    st.session_state.smallest_str = smallest or (
        ("ε (empty string)" if good[0] == "" else good[0]) if good else "none up to length 5")
    st.session_state.state_roles = roles or {}
    st.session_state.nondet_explanation = nondet
    st.session_state.accepted_examples = accepted if accepted is not None else good[:5]
    st.session_state.rejected_examples = rejected if rejected is not None else bad[:5]
    st.session_state.custom_notes = notes
    st.session_state.generated_regex = (regex, json.dumps(nfa.to_dict(), sort_keys=True)) if regex else None
    st.session_state.sim_word = next((w for w in good if w), good[0] if good else "")
    if flash:
        st.session_state.flash = flash


def table_rows(nfa: NFA) -> list[dict]:
    has_eps = any(EPSILON in row for row in nfa.transitions.values())
    rows = []
    for state in sorted(nfa.states, key=natural_key):
        is_start, is_acc = state == nfa.start_state, state in nfa.accept_states
        prefix = "→ * " if (is_start and is_acc) else ("→ " if is_start else ("* " if is_acc else ""))
        row = {"State": f"{prefix}{state}"}
        for symbol in sorted(nfa.alphabet):
            dests = nfa.transitions.get(state, {}).get(symbol, set())
            row[symbol] = fmt_set(dests) if dests else "—"
        if has_eps:
            dests = nfa.transitions.get(state, {}).get(EPSILON, set())
            row["ε"] = fmt_set(dests) if dests else "—"
        rows.append(row)
    return rows


def show_nfa(nfa: NFA) -> None:
    """Diagram next to the transition table."""
    left, right = st.columns([3, 2])
    with left:
        st.graphviz_chart(nfa_to_dot(nfa), use_container_width=True)
        st.caption("Double circle = accepting state; the arrow from nowhere marks the start state.")
    with right:
        st.markdown("**Transition table δ**")
        st.dataframe(table_rows(nfa), use_container_width=True, hide_index=True)
        st.caption("Each cell is the set of destination states; '—' means no transition.")


def render_inline_simulator(nfa: NFA, key_prefix: str) -> None:
    """Interactive animated simulation widget usable inside any tab."""
    nfa_sig = short_hash(json.dumps(nfa.to_dict(), sort_keys=True))
    word_key = f"{key_prefix}_sim_word_{nfa_sig}"
    nonce_key = f"{key_prefix}_sim_nonce_{nfa_sig}"
    st.session_state.setdefault(nonce_key, 0)

    sample = language_sample(nfa, limit=31)
    good = [w for w, ok in sample if ok]
    bad = [w for w, ok in sample if not ok]
    if word_key not in st.session_state:
        st.session_state[word_key] = next((w for w in good if w), good[0] if good else "")

    picks: dict[str, str] = {}
    for w in good[:2]:
        picks[f"✅ {w or 'ε'}"] = w
    for w in bad[:2]:
        picks[f"❌ {w or 'ε'}"] = w
    if picks:
        picked = st.pills(
            "Try an example",
            list(picks),
            selection_mode="single",
            key=f"{key_prefix}_pick_{nfa_sig}",
        )
        if picked in picks and st.session_state.get(f"{key_prefix}_last_pick_{nfa_sig}") != picked:
            st.session_state[f"{key_prefix}_last_pick_{nfa_sig}"] = picked
            st.session_state[word_key] = picks[picked]
            st.session_state[nonce_key] += 1

    with st.form(f"{key_prefix}_sim_form_{nfa_sig}"):
        c1, c2 = st.columns([4, 1])
        with c1:
            word = st.text_input("Simulate string (empty = ε)", key=word_key)
        with c2:
            st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            if st.form_submit_button("▶ Animate", type="primary", use_container_width=True):
                st.session_state[nonce_key] += 1

    try:
        res = nfa.simulate(word)
    except AutomatonError as exc:
        st.warning(str(exc))
        return
    page, page_height = build_animation_html(nfa, word, res, nonce=f"{key_prefix}_{st.session_state[nonce_key]}")
    components.html(page, height=page_height, scrolling=True)


def dfa_table(nfa: NFA) -> tuple[list[dict], int]:
    dfa = nfa_to_dfa(nfa)
    accepting = set(dfa["accept_states"])
    rows = []
    for state in dfa["states"]:
        marker = ("→ " if state == dfa["start_state"] else "") + ("* " if state in accepting else "")
        row = {"DFA state": marker + state, "NFA states": fmt_set(dfa["subsets"][state])}
        for symbol in dfa["alphabet"]:
            row[symbol] = dfa["transitions"].get(state, {}).get(symbol, "∅")
        rows.append(row)
    return rows, len(dfa["states"])


def parse_names(text: str) -> list[str]:
    seen: list[str] = []
    for token in re.split(r"[,\s;]+", text.replace("{", " ").replace("}", " ").strip()):
        if token and token not in seen:
            seen.append(token)
    return seen


# ------------------------------------------------------------------ presets and state

NFA_PRESETS = {
    "Q1": {"title": "Q1: Substring 'ab'", "case": BENCHMARKS["Q1"]},
    "Q2": {"title": "Q2: Second-to-last symbol is 'a'", "case": BENCHMARKS["Q2"]},
    "Q3": {"title": "Q3: Ends in '01' or '10' (Prefix-loop corrected)", "case": BENCHMARKS["Q3"]},
    "Q4": {"title": "Q4: Substring 'aba'", "case": BENCHMARKS["Q4"]},
}


def load_preset(key: str) -> None:
    case = NFA_PRESETS[key]["case"]
    load_automaton(
        case.nfa, NFA_PRESETS[key]["title"], explanation=case.description, intuition=case.intuition,
        smallest=case.smallest_accepted_string, roles=case.state_roles, nondet=case.nondeterminism_explanation,
        accepted=[w for w, exp, _ in case.test_cases if exp][:5],
        rejected=[w for w, exp, _ in case.test_cases if not exp][:5], notes=case.notes,
    )


if "automaton_data" not in st.session_state:
    load_preset("Q1")
    st.session_state.sim_nonce = 0

has_groq = bool(os.getenv("GROQ_API_KEY"))

# ------------------------------------------------------------------ sidebar

with st.sidebar:
    st.markdown("### 📚 Tutorial Presets")
    preset_key = st.selectbox("Choose an NFA preset", list(NFA_PRESETS), format_func=lambda k: NFA_PRESETS[k]["title"])
    if st.button("📂 Load preset", use_container_width=True):
        load_preset(preset_key)
        st.session_state.flash = ("success", f"Loaded {NFA_PRESETS[preset_key]['title']}")
        st.rerun()

    if st.button("📂 Load ε-NFA example: (a|b)*abb", use_container_width=True):
        load_automaton(
            regex_to_nfa("(a|b)*abb"), "ε-NFA: (a|b)*abb",
            explanation="Strings over {a, b} ending in abb, built with Thompson's construction (ε-moves kept).",
            intuition=("Thompson's construction glues small automata together with ε-moves: jumps that read no input. "
                       "The star loop and the final 'abb' chain are joined by ε-moves."),
            smallest="abb",
            nondet="From a state with an ε-move the machine may take it or read a symbol: both branches run at once.",
            accepted=["abb", "aabb", "babb", "ababb"], rejected=["", "ab", "abba", "bab"],
            notes="Use the 🛠 Build / Edit tab to add your own ε-moves (ε is a column in the grid).",
            regex="(a|b)*abb",
        )
        st.rerun()

    st.divider()
    st.markdown("### 💾 Import / Export")
    uploaded = st.file_uploader("Upload NFA JSON", type=["json"])
    if uploaded is not None and st.button("📥 Load uploaded JSON", use_container_width=True):
        try:
            loaded = NFA.from_dict(json.load(uploaded))
            load_automaton(loaded, "Uploaded NFA", explanation="Imported NFA specification.",
                           intuition="Loaded from a JSON file.", flash=("success", "Loaded and validated the NFA JSON."))
            st.rerun()
        except Exception as exc:
            st.error(f"Invalid NFA JSON: {exc}")
    st.download_button("📤 Download current NFA JSON", data=json.dumps(st.session_state.automaton_data, indent=2, ensure_ascii=False),
                       file_name="nfa.json", mime="application/json", use_container_width=True)

    st.divider()
    st.markdown("### 🔌 API Status")
    if has_groq:
        st.markdown("**Groq AI:** <span class='badge-pass'>● Connected</span>", unsafe_allow_html=True)
        st.caption(f"Model: `{os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b')}`")
    else:
        st.markdown("**Groq AI:** <span class='badge-warn'>○ Offline</span>", unsafe_allow_html=True)
        st.caption("Everything except AI generation works offline. Set GROQ_API_KEY in .env to enable it.")

    st.divider()
    st.markdown("### ℹ️ Quick Help")
    with st.expander("Tab guide"):
        st.markdown("""
        - **🤖 AI Generate** – Describe a language, get an NFA
        - **🔤 Regex → NFA** – Type a regex, see Thompson's construction
        - **🛠 Build / Edit** – Manual NFA builder + edit AI results
        - **📊 Overview** – Formal definition, diagram, samples
        - **▶ Simulate** – Animated step-by-step string processing
        - **📄 PDF Report** – Export professional reports
        """)

# ------------------------------------------------------------------ current automaton + header

try:
    current_nfa = NFA.from_dict(st.session_state.automaton_data)
except Exception as exc:
    st.error(f"The current automaton is invalid: {exc}")
    st.stop()

has_eps_moves = any(EPSILON in row for row in current_nfa.transitions.values())
kind_label = "ε-NFA" if has_eps_moves else ("DFA-style" if is_deterministic(current_nfa) else "NFA")
chips = [
    f"{len(current_nfa.states)} states",
    "Σ = " + fmt_set(current_nfa.alphabet),
    f"start {current_nfa.start_state}",
    "accept " + fmt_set(current_nfa.accept_states),
    kind_label,
]
st.markdown(
    "<div class='hero'><h1>🔀 NFA Studio</h1>"
    f"<p>Current automaton: <b>{html_lib.escape(st.session_state.current_name)}</b></p>"
    "<div class='chips'>" + "".join(f"<span class='chip'>{html_lib.escape(c)}</span>" for c in chips) + "</div></div>",
    unsafe_allow_html=True,
)

flash = st.session_state.pop("flash", None)
if flash:
    {"success": st.success, "warning": st.warning, "error": st.error, "info": st.info}[flash[0]](flash[1])

TABS = ["🤖 AI Generate", "🔤 Regex → NFA", "🛠 Build / Edit", "📊 Overview", "▶ Simulate", "📄 PDF Report"]
st.session_state.setdefault("active_tab", TABS[0])
st.session_state.setdefault("_last_tab", TABS[0])
active_tab = st.segmented_control(
    "Navigation",
    TABS,
    default=st.session_state["_last_tab"],
    key="active_tab",
    label_visibility="collapsed",
    width="stretch",
)
if not active_tab:
    active_tab = st.session_state["_last_tab"]
else:
    st.session_state["_last_tab"] = active_tab

# ================================================================== TAB 1: AI GENERATE
if active_tab == "🤖 AI Generate":
    st.markdown("### 🤖 Describe a language, get an NFA")
    st.caption("Groq turns your description into a regular expression or NFA, and the Python engine verifies it before you see it.")

    with st.form("nfa_construction_form"):
        col_input, col_alph = st.columns([3, 1])
        with col_input:
            user_prompt = st.text_area(
                "Language description",
                value="Construct an NFA over {a,b} accepting strings containing ab as a substring.",
                height=80,
                help="Examples: 'Even number of 0s and even number of 1s', 'Starts and ends with 1', 'Third symbol from the right is a'.",
            )
        with col_alph:
            user_alphabet = st.text_input(
                "Alphabet (auto, or e.g. 01 / ab / a, b)",
                value="auto",
                help="Leave 'auto' to detect from your description (e.g. 01 or ab), or type symbols like '01', 'ab', or 'a, b, c'.",
            )

        opt1, opt2, opt3 = st.columns(3)
        with opt1:
            method = st.radio(
                "Method", ["Regex → NFA (fast, recommended)", "LLM designs NFA directly (slower)"],
                help="Regex route: the model writes only a regular expression and the code builds the NFA, "
                     "so it is always a real NFA and usually needs one call.")
        with opt2:
            nfa_kind = st.radio(
                "Result type", ["Compact NFA (no ε)", "ε-NFA (Thompson, shows ε-moves)"],
                help="Compact: small textbook NFA. ε-NFA: the construction with ε-moves kept. Applies to the regex method.")
        with opt3:
            use_audit = st.checkbox(
                "Extra check (+1 API call)", value=False,
                help="A second model pass reviews every short string against your description. Slower, catches subtle mistakes.")
        submit_gen = st.form_submit_button("🔨 Generate NFA", type="primary", use_container_width=True)

    if submit_gen:
        if not user_prompt.strip():
            st.warning("Please enter a language description.")
        else:
            with st.spinner("Building the NFA and verifying it with the Python engine..."):
                try:
                    explicit_alph = parse_alphabet(user_alphabet)
                    effective_alph = explicit_alph or _detect_alphabet_from_prompt(user_prompt)
                    alph_hint = f"Alphabet: {', '.join(effective_alph)}. " if effective_alph else ""
                    full_prompt = f"{alph_hint}{user_prompt.strip()}"
                    use_regex = method.startswith("Regex")
                    compact_result = nfa_kind.startswith("Compact")
                    if use_regex:
                        try:
                            gen_result = generate_nfa_from_regex(full_prompt, compact=compact_result, audit=use_audit)
                        except GenerationError:
                            gen_result = generate_nfa(full_prompt)
                            use_regex = False
                    else:
                        gen_result = generate_nfa(full_prompt)
                    built_nfa = _with_alphabet(gen_result.nfa, ", ".join(effective_alph)) if effective_alph else gen_result.nfa
                    if use_regex and gen_result.regex:
                        how = ("Thompson's construction, then ε-moves removed and equivalent states merged."
                               if compact_result else "Thompson's construction (ε-moves kept).")
                        intuition = f"Regular expression `{gen_result.regex}` → {how}"
                    else:
                        intuition = gen_result.intuition or gen_result.explanation
                    if not gen_result.verification_passed:
                        notice = ("warning",
                                  "NFA built from the regex, but NOT fully verified: the model's own examples disagreed with it ("
                                  + " ".join(gen_result.audit_warnings[:3])
                                  + ") Check the language sample in the 📊 Overview tab against your description.")
                    elif gen_result.audit_warnings:
                        notice = ("warning", "Built, but the extra check flagged: " + " ".join(gen_result.audit_warnings))
                    else:
                        notice = ("success", "✅ NFA generated and verified! Open ▶ Simulate to run strings on it, or 🛠 Build / Edit to modify it.")
                    load_automaton(
                        built_nfa, user_prompt.strip()[:45] + ("..." if len(user_prompt.strip()) > 45 else ""),
                        explanation=gen_result.explanation, intuition=intuition,
                        smallest=gen_result.smallest_accepted_string, roles=gen_result.state_roles,
                        nondet=gen_result.nondeterminism_explanation, accepted=gen_result.accepted_examples,
                        rejected=gen_result.rejected_examples, regex=gen_result.regex, flash=notice,
                    )
                    st.rerun()
                except GenerationError as exc:
                    st.error(f"Generation error: {exc}")
                    failed_log = getattr(exc, "attempt_log", None)
                    if failed_log:
                        with st.expander("What the model tried (attempt log)", expanded=True):
                            st.dataframe(failed_log, use_container_width=True, hide_index=True)
                except Exception as exc:
                    st.error(f"Failed to generate NFA: {exc}")

    st.markdown("#### Current NFA")
    show_nfa(current_nfa)
    st.info("💡 Not quite right? Open the **🛠 Build / Edit** tab to change any transition by hand, "
            "or **▶ Simulate** to watch it run.")

# ================================================================== TAB 2: REGEX -> NFA
RX_EXAMPLES = {
    "Ends with abb": "(a|b)*abb",
    "Even 0s and even 1s": "((00|11)|(01|10)(00|11)*(01|10))*",
    "Starts and ends with 1": "1|1(0|1)*1",
    "Starts and ends with same symbol": "0|1|0(0|1)*0|1(0|1)*1",
    "No consecutive 1s": "(0|10)*1?",
    "Contains 01": "(0|1)*01(0|1)*",
    "Ends with 01": "(0|1)*01",
    "Starts with 01 or ends with 10": "01(0|1)*|(0|1)*10",
    "Even length": "((0|1)(0|1))*",
    "One or more a, then any b's": "a+b*",
    "Optional prefix": "(ab)?c+",
}
st.session_state.setdefault("rx_input", "(a|b)*abb")


def _pick_rx_example() -> None:
    choice = st.session_state.get("rx_pick")
    if choice in RX_EXAMPLES:
        st.session_state.rx_input = RX_EXAMPLES[choice]


if active_tab == "🔤 Regex → NFA":
    st.markdown("### 🔤 Regular Expression → NFA")
    st.caption("Thompson's construction builds an ε-NFA. The compact view removes ε-moves and merges equivalent states.")

    # Auto-sync with the currently loaded automaton's regex when it changes
    stored_rx = st.session_state.get("generated_regex")
    cur_key = automaton_key()
    if stored_rx and stored_rx[1] == cur_key and st.session_state.get("_rx_synced_key") != cur_key:
        st.session_state.rx_input = stored_rx[0]
        st.session_state._rx_synced_key = cur_key

    pick_col, input_col = st.columns([1, 2])
    with pick_col:
        st.selectbox("Load an example", ["—", *RX_EXAMPLES], key="rx_pick", on_change=_pick_rx_example)
    with input_col:
        pattern = st.text_input("Regular expression", key="rx_input",
                                help="Literals, ( ), | (or), * + ? and concatenation. Use \\ to escape a symbol.")

    view_col, alpha_col = st.columns([2, 1])
    with view_col:
        rx_view = st.radio("Show", ["Compact NFA", "ε-NFA (Thompson)", "Compare both"], horizontal=True, key="rx_view")
    with alpha_col:
        rx_extra = st.text_input("Extra alphabet symbols", value="", key="rx_alpha",
                                 help="Symbols that belong to Σ even if the pattern never uses them, e.g. b or 01")

    with st.expander("📖 Syntax help"):
        st.markdown(
            "- `ab` concatenation · `a|b` union · `a*` zero or more · `a+` one or more · `a?` optional · `( )` grouping\n"
            "- `\\*` matches a literal `*` · an empty pattern matches only the empty string\n"
            "- ε is not typed in a pattern: write `(ab)?` for 'ab or nothing'")

    rx_thompson = rx_compact = None
    try:
        rx_thompson = _with_alphabet(regex_to_nfa(pattern), rx_extra)
        rx_compact = compact_nfa(rx_thompson)
    except ValueError as exc:
        st.error(str(exc))

    if rx_thompson is not None and rx_compact is not None:
        m1, m2, m3 = st.columns(3)
        m1.metric("ε-NFA states (Thompson)", len(rx_thompson.states))
        m2.metric("Compact NFA states", len(rx_compact.states))
        m3.metric("Equivalent DFA states", len(nfa_to_dfa(rx_compact)["states"]))

        if rx_view == "Compare both":
            c_left, c_right = st.columns(2)
            with c_left:
                st.markdown("**Compact NFA**")
                st.graphviz_chart(nfa_to_dot(rx_compact), use_container_width=True)
            with c_right:
                st.markdown("**ε-NFA (Thompson)**")
                st.graphviz_chart(nfa_to_dot(rx_thompson), use_container_width=True)
            chosen = rx_compact
        else:
            chosen = rx_thompson if rx_view.startswith("ε") else rx_compact
            show_nfa(chosen)

        st.markdown("#### 🧪 Test strings")
        rx_tests = st.text_area("One string per line (a blank line is the empty string ε)",
                                value="abb\naabb\nab\nabba", key="rx_tests", height=110)
        rows = []
        for line in rx_tests.split("\n")[:60]:
            word = line.strip("\r")
            try:
                verdict = chosen.simulate(word, include_path=False).accepted
                nfa_text = "✅ accept" if verdict else "❌ reject"
            except AutomatonError:
                verdict, nfa_text = False, "❌ reject (symbol outside Σ)"
            try:
                py_verdict = re.fullmatch(pattern, word) is not None
                py_text = "✅ accept" if py_verdict else "❌ reject"
                agree = "✓" if py_verdict == verdict else "✗ differs"
            except re.error:
                py_text, agree = "n/a", "—"
            rows.append({"String": word if word else "ε", "NFA": nfa_text, "Python re": py_text, "Agree": agree})
        if rows:
            st.dataframe(rows, use_container_width=True, hide_index=True)

        if st.button("📥 Use this NFA in the simulator", type="primary", key="rx_load"):
            load_automaton(
                chosen, f"Regex: {pattern}"[:48],
                explanation=f"The language of the regular expression {pattern}.",
                intuition=("Thompson's construction, then ε-moves removed and equivalent states merged." if chosen is rx_compact
                           else "Thompson's construction (ε-moves kept)."),
                regex=pattern,
                flash=("success", "Loaded into the simulator. Open ▶ Simulate to animate a run, or 🛠 Build / Edit to modify."),
            )
            st.rerun()

        st.markdown("#### ▶ Simulate & Animate")
        render_inline_simulator(chosen, "rx")

# ================================================================== TAB 3: BUILD / EDIT
if active_tab == "🛠 Build / Edit":
    st.markdown("### 🛠 Build or Edit an NFA")
    st.caption("Build from scratch or tweak an AI-generated / regex-built NFA. "
               "Type `01` or `ab` (or comma-separated symbols) — the alphabet adapts automatically.")

    mode_col, name_col = st.columns([2, 1])
    with mode_col:
        mode = st.radio(
            "Workspace mode",
            ["Edit current automaton (including AI-generated)", "Start blank NFA"],
            horizontal=True,
            key="mb_mode",
        )
    editing_current = mode.startswith("Edit current")
    base = (current_nfa.to_dict() if editing_current else
            {"states": ["q0", "q1"], "alphabet": ["a", "b"], "start_state": "q0", "accept_states": ["q1"], "transitions": {}})
    base_id = short_hash(("cur" if editing_current else "blank") + json.dumps(base, sort_keys=True))
    with name_col:
        custom_nfa_name = st.text_input(
            "Automaton name",
            value=st.session_state.current_name if editing_current else "Manual NFA",
            key=f"mb_name_{base_id}",
        )

    memory = st.session_state.setdefault(f"mb_mem_{base_id}", {})

    # Quick structure bar: states, adaptable alphabet, quick presets
    f1, f2 = st.columns([1.15, 1.15])
    with f1:
        states_key = f"mb_states_{base_id}"
        if states_key not in st.session_state:
            st.session_state[states_key] = ", ".join(sorted(base["states"], key=natural_key))
        sc1, sc2 = st.columns([4, 1])
        with sc1:
            states_text = st.text_input("States (comma-separated)", key=states_key, help="e.g. q0, q1, q2")
        with sc2:
            st.markdown("<div style='height:1.72rem'></div>", unsafe_allow_html=True)
            if st.button("＋ State", key=f"mb_add_state_{base_id}", use_container_width=True):
                cur_list = parse_names(st.session_state[states_key])
                idx_s = len(cur_list)
                while f"q{idx_s}" in cur_list:
                    idx_s += 1
                cur_list.append(f"q{idx_s}")
                st.session_state[states_key] = ", ".join(cur_list)
                st.rerun()

    with f2:
        alpha_key = f"mb_alpha_{base_id}"
        if alpha_key not in st.session_state:
            st.session_state[alpha_key] = ", ".join(sorted(base["alphabet"]))
        ac1, ac2, ac3 = st.columns([3.2, 0.9, 0.9])
        with ac1:
            alphabet_text = st.text_input(
                "Alphabet Σ (type 01, ab, or a, b)",
                key=alpha_key,
                help="Adaptable: '01' → {0, 1}, 'ab' → {a, b}, or comma-separated like 'a, b, c'.",
            )
        with ac2:
            st.markdown("<div style='height:1.72rem'></div>", unsafe_allow_html=True)
            if st.button("0, 1", key=f"mb_preset_01_{base_id}", use_container_width=True, help="Set alphabet to {0, 1}"):
                st.session_state[alpha_key] = "0, 1"
                st.rerun()
        with ac3:
            st.markdown("<div style='height:1.72rem'></div>", unsafe_allow_html=True)
            if st.button("a, b", key=f"mb_preset_ab_{base_id}", use_container_width=True, help="Set alphabet to {a, b}"):
                st.session_state[alpha_key] = "a, b"
                st.rerun()

    b_states = parse_names(states_text)
    b_alphabet = parse_alphabet(alphabet_text)

    g1, g2 = st.columns(2)
    with g1:
        start_default = base["start_state"] if base["start_state"] in b_states else (b_states[0] if b_states else None)
        b_start = st.selectbox("Start state (q₀)", b_states, index=b_states.index(start_default) if start_default in b_states else 0,
                               key=f"mb_start_{base_id}_{short_hash(states_text)}") if b_states else None
    with g2:
        b_accept = st.multiselect("Accepting states (F)", b_states, default=[s for s in base["accept_states"] if s in b_states],
                                  key=f"mb_accept_{base_id}_{short_hash(states_text)}")

    columns = b_alphabet + [EPSILON]

    def base_cell(state: str, symbol: str) -> str:
        return ", ".join(sorted(base["transitions"].get(state, {}).get(symbol, []), key=natural_key))

    # Side-by-side workspace: Editor (left) + Live Visual Preview & Quick Test (right)
    left_ed, right_prev = st.columns([1.2, 1])

    with left_ed:
        st.markdown("#### 🔀 Quick Transition Builder")
        if b_states and columns:
            qb1, qb2, qb3 = st.columns(3)
            q_src = qb1.selectbox("From", b_states, key=f"qb_src_{base_id}_{short_hash(states_text)}")
            q_sym = qb2.selectbox(
                "On symbol", columns,
                key=f"qb_sym_{base_id}_{short_hash(alphabet_text)}",
                format_func=lambda s: "ε (epsilon)" if s == EPSILON else f"'{s}'",
            )
            q_dst = qb3.multiselect("To state(s)", b_states, key=f"qb_dst_{base_id}_{short_hash(states_text)}")
            ba1, ba2 = st.columns(2)
            if ba1.button("➕ Add edge", key=f"qb_add_{base_id}", use_container_width=True):
                if not q_dst:
                    st.warning("Pick at least one destination state.")
                else:
                    existing = parse_names(memory.get(f"{q_src}|{q_sym}", base_cell(q_src, q_sym)))
                    merged = sorted(set(existing) | set(q_dst), key=natural_key)
                    memory[f"{q_src}|{q_sym}"] = ", ".join(merged)
                    st.session_state[f"mb_grid_ver_{base_id}"] = st.session_state.get(f"mb_grid_ver_{base_id}", 0) + 1
                    st.rerun()
            if ba2.button("➖ Remove edge", key=f"qb_rem_{base_id}", use_container_width=True):
                existing = parse_names(memory.get(f"{q_src}|{q_sym}", base_cell(q_src, q_sym)))
                remaining = [s for s in existing if s not in set(q_dst)] if q_dst else []
                memory[f"{q_src}|{q_sym}"] = ", ".join(remaining)
                st.session_state[f"mb_grid_ver_{base_id}"] = st.session_state.get(f"mb_grid_ver_{base_id}", 0) + 1
                st.rerun()

        st.markdown("#### 📋 Transition Table Grid")
        st.caption("Edit cells directly (comma-separated targets for nondeterminism; blank = no transition).")
        grid_ver = st.session_state.get(f"mb_grid_ver_{base_id}", 0)
        grid_sig = short_hash(f"{states_text}|{','.join(b_alphabet)}|{grid_ver}")
        frame = pd.DataFrame(
            {symbol: [memory.get(f"{state}|{symbol}", base_cell(state, symbol)) for state in b_states] for symbol in columns},
            index=pd.Index(b_states, name="State"),
        )
        edited = st.data_editor(
            frame, key=f"mb_grid_{base_id}_{grid_sig}", use_container_width=True, num_rows="fixed",
            column_config={symbol: st.column_config.TextColumn(
                "ε (no input)" if symbol == EPSILON else f"on '{symbol}'",
                help="Destination states, separated by commas. Leave empty for no transition.") for symbol in columns},
        )
        for state in b_states:
            for symbol in columns:
                value = edited.at[state, symbol] if state in edited.index else ""
                memory[f"{state}|{symbol}"] = "" if pd.isna(value) else str(value)

    built_nfa, build_errors = None, []
    if not b_states:
        build_errors.append("Add at least one state.")
    if not b_alphabet:
        build_errors.append("Add at least one alphabet symbol (e.g. `01` or `ab`).")
    if not build_errors:
        transitions: dict[str, dict[str, list[str]]] = {}
        for state in b_states:
            for symbol in columns:
                targets = parse_names(memory.get(f"{state}|{symbol}", ""))
                unknown = [t for t in targets if t not in b_states]
                if unknown:
                    build_errors.append(f"Cell ({state}, {symbol}) mentions unknown state(s): {', '.join(unknown)}")
                elif targets:
                    transitions.setdefault(state, {})[symbol] = targets
        if not build_errors:
            try:
                built_nfa = NFA.from_dict({"states": b_states, "alphabet": b_alphabet, "start_state": b_start,
                                           "accept_states": b_accept, "transitions": transitions})
            except (AutomatonError, KeyError, TypeError, ValueError) as exc:
                build_errors.append(str(exc))

    with right_prev:
        st.markdown("#### 👁 Live Preview")
        if build_errors:
            for message in build_errors:
                st.error(message)
        elif built_nfa is not None:
            if not b_accept:
                st.warning("No accepting state selected: this NFA accepts nothing.")
            st.graphviz_chart(nfa_to_dot(built_nfa), use_container_width=True)
            st.caption(f"Σ = {fmt_set(built_nfa.alphabet)} · {len(built_nfa.states)} states · "
                       f"{'ε-NFA' if any(EPSILON in r for r in built_nfa.transitions.values()) else ('DFA-style' if is_deterministic(built_nfa) else 'NFA')}")

            apply_col, reset_col = st.columns(2)
            with apply_col:
                if st.button("✅ Apply to simulator", type="primary", key="mb_apply", use_container_width=True):
                    load_automaton(
                        built_nfa, custom_nfa_name.strip() or ("Edited NFA" if editing_current else "Manual NFA"),
                        explanation=("Edited by hand from: " + st.session_state.current_name) if editing_current else "Built by hand.",
                        intuition="Built or edited in the 🛠 Build / Edit tab.",
                        flash=("success", "Applied! Open ▶ Simulate to run strings on it."),
                    )
                    st.rerun()
            with reset_col:
                if st.button("↩ Reset changes", key="mb_reset", use_container_width=True):
                    st.session_state.pop(f"mb_mem_{base_id}", None)
                    st.session_state.pop(states_key, None)
                    st.session_state.pop(alpha_key, None)
                    st.rerun()

            st.markdown("#### 🧪 Quick Test")
            test_word = st.text_input("Test string (empty = ε)", key=f"mb_test_word_{base_id}", placeholder="e.g. 01 or ab")
            try:
                result = built_nfa.simulate(test_word, include_path=False)
                if result.accepted:
                    st.success(f"✅ **ACCEPTED** — `{test_word or 'ε'}` (ends in {fmt_set(result.final_states)})")
                else:
                    st.error(f"❌ **REJECTED** — `{test_word or 'ε'}` (ends in {fmt_set(result.final_states)})")
            except AutomatonError as exc:
                st.warning(str(exc))

    if not build_errors and built_nfa is not None:
        st.markdown("#### ▶ Simulate & Animate Current / Edited NFA")
        render_inline_simulator(built_nfa, f"mb_{base_id}")

    with st.expander("✏️ Edit the JSON directly"):
        st.caption("ε is not on the keyboard: in the JSON you can type eps, epsilon or lambda as the symbol and it is converted to ε.")
        edited_json = st.text_area("NFA JSON", value=json.dumps(current_nfa.to_dict(), indent=2, ensure_ascii=False),
                                   height=220, key=f"json_edit_{short_hash(automaton_key())}")
        if st.button("Apply JSON changes", key="json_apply"):
            try:
                load_automaton(NFA.from_dict(json.loads(edited_json)), "Manually Edited NFA",
                               explanation="Edited from JSON.", intuition="Edited in the JSON editor.",
                               flash=("success", "Automaton updated."))
                st.rerun()
            except Exception as exc:
                st.error(f"JSON validation error: {exc}")

# ================================================================== TAB 4: OVERVIEW
if active_tab == "📊 Overview":
    st.markdown("### 📊 Overview of the current NFA")
    col_exp1, col_exp2 = st.columns([3, 2])
    with col_exp1:
        if st.session_state.explanation:
            st.markdown("**Language interpretation**")
            st.write(st.session_state.explanation)
        if st.session_state.intuition:
            st.markdown("**Construction intuition**")
            st.info(st.session_state.intuition)
        stored_regex = st.session_state.get("generated_regex")
        if stored_regex and stored_regex[1] == automaton_key():
            st.markdown("**Regular expression used**")
            st.code(stored_regex[0], language=None)
        if st.session_state.smallest_str:
            st.markdown(f"**Smallest accepted string:** `{st.session_state.smallest_str}`")
        if st.session_state.nondet_explanation:
            st.markdown(f"**Nondeterministic guessing point:** {st.session_state.nondet_explanation}")
        if st.session_state.custom_notes:
            st.warning(f"**Note:** {st.session_state.custom_notes}")
    with col_exp2:
        if st.session_state.state_roles:
            st.markdown("**State-by-state roles**")
            st.dataframe([{"State": s, "Role in recognition": r} for s, r in sorted(st.session_state.state_roles.items())],
                         use_container_width=True, hide_index=True)
        if st.session_state.accepted_examples or st.session_state.rejected_examples:
            st.markdown("**Verified test cases**")
            ex1, ex2 = st.columns(2)
            with ex1:
                st.markdown("✅ Accepted")
                for w in st.session_state.accepted_examples[:4]:
                    st.code(w or "ε (empty)")
            with ex2:
                st.markdown("❌ Rejected")
                for w in st.session_state.rejected_examples[:4]:
                    st.code(w or "ε (empty)")
        if has_groq and st.button("💬 Ask Groq to explain this NFA", use_container_width=True):
            with st.spinner("Asking Groq..."):
                try:
                    st.success(explain_nfa(current_nfa))
                except Exception as exc:
                    st.error(f"Groq explanation failed: {exc}")

    st.markdown("#### State diagram and transition table")
    show_nfa(current_nfa)
    is_det, kind_text = automaton_kind(current_nfa)
    (st.warning if is_det else st.success)(kind_text)

    with st.expander("🔎 Language sample: every short string and what this machine does with it"):
        rows = language_sample(current_nfa)
        st.write("**Shortest accepted:**", ", ".join(repr(w) for w in [w for w, ok in rows if ok][:12]) or "none up to this length")
        st.write("**Shortest rejected:**", ", ".join(repr(w) for w in [w for w, ok in rows if not ok][:12]) or "none up to this length")
        st.caption("'' is the empty string. A wrongly accepted short string points to a wrong transition.")

    with st.expander("🧮 Equivalent DFA (subset construction)"):
        dfa_rows, dfa_count = dfa_table(current_nfa)
        st.dataframe(dfa_rows, use_container_width=True, hide_index=True)
        st.caption(f"The NFA has {len(current_nfa.states)} states; the equivalent DFA has {dfa_count}.")

# ================================================================== TAB 5: SIMULATE
st.session_state.setdefault("sim_nonce", 0)
picks_map: dict[str, str] = {}
for w in st.session_state.accepted_examples[:3]:
    picks_map[f"✅ {w or 'ε'}"] = w
for w in st.session_state.rejected_examples[:3]:
    picks_map[f"❌ {w or 'ε'}"] = w
st.session_state.sim_picks_map = picks_map


def _apply_pick() -> None:
    choice = st.session_state.get(f"sim_pick_{short_hash(automaton_key())}")
    mapping = st.session_state.get("sim_picks_map", {})
    if choice in mapping:
        st.session_state.sim_word = mapping[choice]
        st.session_state.sim_autorun = True


if active_tab == "▶ Simulate":
    st.markdown("### ▶ Run a string and watch it")
    st.caption("The machine tracks the complete **set of active states**. A string is accepted if at least one path "
               "ends in an accepting state after the last symbol. Use ⌨ keyboard shortcuts: **Space** to play/pause, "
               "**← →** to step, **Home** to reset.")

    if picks_map:
        st.pills("Try an example", list(picks_map), selection_mode="single", key=f"sim_pick_{short_hash(automaton_key())}",
                 on_change=_apply_pick)

    with st.form("run_string_form"):
        run_col, button_col = st.columns([4, 1])
        with run_col:
            test_string = st.text_input("Input string (leave empty for ε), then press Enter or Run", key="sim_word")
        with button_col:
            st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            run_clicked = st.form_submit_button("▶ Run & animate", type="primary", use_container_width=True)
    if run_clicked or st.session_state.pop("sim_autorun", False):
        st.session_state.sim_nonce += 1

    try:
        sim_result = current_nfa.simulate(test_string)
    except AutomatonError as exc:
        st.warning(str(exc))
        sim_result = None

    if sim_result is not None:
        page, page_height = build_animation_html(current_nfa, test_string, sim_result, nonce=str(st.session_state.sim_nonce))
        components.html(page, height=page_height, scrolling=True)

        res_badge_col, res_stats_col = st.columns([1, 2])
        with res_badge_col:
            if sim_result.accepted:
                st.success("### ✅ ACCEPTED")
                st.caption("At least one active state after the last symbol is accepting.")
            else:
                st.error("### ❌ REJECTED")
                st.caption("No computation path ended in an accepting state.")
        with res_stats_col:
            st.write("**Final active states:**", fmt_set(sim_result.final_states) if sim_result.final_states else "∅ (no paths remain)")
            if sim_result.accepted and sim_result.accepting_path:
                with st.expander("View one accepting computation path"):
                    st.dataframe(sim_result.accepting_path, use_container_width=True, hide_index=True)

        with st.expander("Computation trace (active-state tracking)", expanded=False):
            st.dataframe(sim_result.trace, use_container_width=True, hide_index=True)
        if has_groq and st.button("🎙️ Explain this run with Groq", key="explain_trace_btn"):
            with st.spinner("Generating a plain-English explanation..."):
                try:
                    st.info(explain_trace(sim_result))
                except Exception as exc:
                    st.error(f"Trace narration failed: {exc}")

# ================================================================== TAB 6: PDF REPORT
if active_tab == "📄 PDF Report":
    st.markdown("### 📄 Export a PDF Report")
    st.caption("Generate a professional, shareable document with definition, diagram, transition table, "
               "language sample, step-by-step test runs, and the equivalent DFA.")
    if not REPORTLAB_AVAILABLE:
        st.warning("PDF export needs the `reportlab` package. Install it, then restart the app:")
        st.code("pip install reportlab", language="bash")
    else:
        report_id = short_hash(automaton_key())
        r1, r2 = st.columns([2, 1])
        with r1:
            report_title = st.text_input("Report title", value=st.session_state.current_name, key=f"rp_title_{report_id}")
            report_desc = st.text_area("Description", value=st.session_state.explanation, height=90, key=f"rp_desc_{report_id}")
        with r2:
            section_labels = {
                "definition": "📐 Formal definition", "diagram": "🔀 State diagram", "table": "📊 Transition table",
                "sample": "🔎 Language sample", "runs": "▶ Test runs (step by step)", "dfa": "🧮 Equivalent DFA",
                "examples": "✅ Verification examples",
            }
            chosen_sections = st.multiselect("Sections to include", list(section_labels), default=list(section_labels),
                                             format_func=lambda k: section_labels[k], key=f"rp_sections_{report_id}")

        default_words: list[str] = []
        for w in [st.session_state.get("sim_word", "")] + st.session_state.accepted_examples[:2] + st.session_state.rejected_examples[:2]:
            if w not in default_words:
                default_words.append(w)
        report_words = st.text_area("Strings to include as test runs (one per line, a blank line is ε)",
                                    value="\n".join(default_words), height=120, key=f"rp_words_{report_id}")
        report_notes = st.text_input("Notes (optional)", key=f"rp_notes_{report_id}",
                                     placeholder="e.g. Created for Tutorial 4 submission")

        if st.button("📄 Generate PDF", type="primary", key="rp_generate"):
            with st.spinner("Building the PDF..."):
                try:
                    stored = st.session_state.get("generated_regex")
                    pdf_bytes = build_pdf_report(
                        current_nfa, title=report_title or "NFA Report", description=report_desc,
                        regex=stored[0] if stored and stored[1] == automaton_key() else None,
                        test_strings=report_words.split("\n")[:12],
                        accepted_examples=st.session_state.accepted_examples[:6],
                        rejected_examples=st.session_state.rejected_examples[:6],
                        notes=report_notes, sections=chosen_sections,
                    )
                    st.session_state.report_pdf = (report_id, pdf_bytes,
                                                   re.sub(r"[^A-Za-z0-9_-]+", "_", report_title or "nfa_report").strip("_") or "nfa_report")
                except Exception as exc:
                    st.error(f"Could not build the PDF: {exc}")

        ready = st.session_state.get("report_pdf")
        if ready and ready[0] == report_id:
            st.success(f"✅ PDF ready ({len(ready[1]) / 1024:.0f} KB).")
            dl1, dl2 = st.columns(2)
            with dl1:
                st.download_button("⬇ Download PDF", data=ready[1], file_name=f"{ready[2]}.pdf", mime="application/pdf",
                                   type="primary", key="rp_download", use_container_width=True)
            with dl2:
                st.download_button("📋 Download NFA JSON", data=json.dumps(st.session_state.automaton_data, indent=2, ensure_ascii=False),
                                   file_name="nfa_definition.json", mime="application/json", key="rp_dl_json", use_container_width=True)

            with st.expander("📋 Report preview (what's included)"):
                prev_cols = st.columns(3)
                with prev_cols[0]:
                    st.markdown("**Formal Definition**")
                    st.markdown(f"- Q = {fmt_set(current_nfa.states)}")
                    st.markdown(f"- Σ = {fmt_set(current_nfa.alphabet)}")
                    st.markdown(f"- q₀ = {current_nfa.start_state}")
                    st.markdown(f"- F = {fmt_set(current_nfa.accept_states)}")
                with prev_cols[1]:
                    st.markdown("**Test strings included**")
                    for w in report_words.split("\n")[:6]:
                        w = w.strip("\r")
                        try:
                            r = current_nfa.simulate(w, include_path=False)
                            icon = "✅" if r.accepted else "❌"
                        except AutomatonError:
                            icon = "⚠"
                        st.markdown(f"- {icon} `{w or 'ε'}`")
                with prev_cols[2]:
                    st.markdown("**Machine type**")
                    st.markdown(f"- {kind_label}")
                    st.markdown(f"- {len(current_nfa.states)} NFA states")
                    dfa_st = len(nfa_to_dfa(current_nfa)["states"])
                    st.markdown(f"- {dfa_st} equivalent DFA states")
