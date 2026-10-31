"""Streamlit UI for an NFA simulator with optional Groq natural-language mode."""
from __future__ import annotations
import json
from pathlib import Path
import streamlit as st
from nfa.core import NFA, AutomatonError
from nfa.convert import nfa_to_dfa, dfa_accepts, automaton_kind
from nfa.llm import generate_nfa, generate_nfa_from_regex, explain_nfa, explain_trace, GenerationError
from nfa.regex import regex_to_nfa
from nfa.compact import compact_nfa
from nfa.viz import nfa_to_dot
from nfa.parse import save_nfa

st.set_page_config(page_title="NFA Studio", page_icon="🔀", layout="wide")
st.title("🔀 NFA Studio")
st.caption("Natural-language generation is optional. NFA simulation, traces, and DFA conversion run locally in deterministic Python.")

EXAMPLES = {
    "Ends with 01": {
        "states": ["q0", "q1", "q2"], "alphabet": ["0", "1"], "start_state": "q0",
        "accept_states": ["q2"],
        "transitions": {"q0": {"0": ["q0", "q1"], "1": ["q0"]}, "q1": {"1": ["q2"]}},
    },
    "Contains 101": {
        "states": ["q0", "q1", "q2", "q3"], "alphabet": ["0", "1"], "start_state": "q0",
        "accept_states": ["q3"],
        "transitions": {"q0": {"0": ["q0"], "1": ["q0", "q1"]},
                        "q1": {"0": ["q2"]}, "q2": {"1": ["q3"]},
                        "q3": {"0": ["q3"], "1": ["q3"]}},
    },
    "Ends with aba": {
        "states": ["q0", "q1", "q2", "q3"], "alphabet": ["a", "b"], "start_state": "q0",
        "accept_states": ["q3"],
        "transitions": {"q0": {"a": ["q0", "q1"], "b": ["q0"]},
                        "q1": {"b": ["q2"]}, "q2": {"a": ["q3"]}},
    },
    "ε-NFA for (a|b)*abb": {
        "states": ["q0", "q1", "q2", "q3", "q4"], "alphabet": ["a", "b"], "start_state": "q0",
        "accept_states": ["q4"],
        "transitions": {"q0": {"a": ["q0"], "b": ["q0"], "ε": ["q1"]},
                        "q1": {"a": ["q2"]}, "q2": {"b": ["q3"]}, "q3": {"b": ["q4"]}},
    },
}
if "automaton_data" not in st.session_state:
    st.session_state.automaton_data = EXAMPLES["Ends with 01"]
if "explanation" not in st.session_state:
    st.session_state.explanation = "Load an example or describe a language to generate an automaton."

with st.sidebar:
    st.header("Examples & files")
    example_name = st.selectbox("Load example", list(EXAMPLES))
    if st.button("Load selected example", width="stretch"):
        st.session_state.automaton_data = EXAMPLES[example_name]
        st.session_state.explanation = f"Loaded example: {example_name}"
    upload = st.file_uploader("Upload NFA JSON", type=["json"])
    if upload is not None and st.button("Load uploaded JSON"):
        try:
            data = json.load(upload)
            NFA.from_dict(data)
            st.session_state.automaton_data = data
            st.session_state.explanation = "Loaded and validated JSON."
        except Exception as exc:
            st.error(f"Could not load JSON: {exc}")
    st.download_button(
        "Download current NFA JSON",
        data=json.dumps(st.session_state.automaton_data, indent=2, ensure_ascii=False),
        file_name="nfa.json", mime="application/json", width="stretch",
    )
    st.divider()
    st.caption("Optional Groq key: set GROQ_API_KEY in .env or Streamlit secrets. Never commit .env.")

natural_tab, regex_tab = st.tabs(["✨ Natural language", "∑ Regex → NFA"])

with natural_tab:
    st.subheader("Generate an NFA from a description")
    st.caption("Groq is used only for generation and explanations. The simulator continues to work without an API key.")
    with st.form("natural_language_form"):
        description = st.text_area(
            "Describe the language",
            placeholder="Example: Accept all strings over {a,b} that end with aba.",
            height=100,
            key="nl_description",
        )
        method = st.radio(
            "Method",
            ["Regex → NFA (recommended: the code builds the NFA from a regex)", "LLM designs the NFA directly"],
            horizontal=True,
        )
        compact = st.checkbox(
            "Simplify to a compact NFA (remove ε-moves, merge equivalent states)", value=True,
            help="Turns the large Thompson NFA into the small textbook NFA, e.g. 3 states for 'ends with 01'.",
        )
        submitted = st.form_submit_button("Generate and verify NFA", type="primary")
    if submitted:
        try:
            with st.spinner("Generating and checking examples (up to 3 attempts)..."):
                if method.startswith("Regex"):
                    generation = generate_nfa_from_regex(description, compact=compact)
                else:
                    generation = generate_nfa(description)
            st.session_state.automaton_data = generation.nfa.to_dict()
            st.session_state.explanation = generation.explanation
            st.session_state.generation_attempt_log = generation.attempt_log
            st.session_state.generation_examples = {
                "accepted": generation.accepted_examples,
                "rejected": generation.rejected_examples,
            }
            st.session_state.generation_verified = generation.verification_passed
            st.session_state.regex_verification_status = generation.regex_verification_status
            st.session_state.generated_regex = generation.regex
            st.success("Generated NFA passed verification and is loaded into the simulator below.")
        except (GenerationError, RuntimeError, ValueError) as exc:
            st.error(str(exc))
            failed_log = getattr(exc, "attempt_log", None)
            if failed_log:
                with st.expander("What the model tried (attempt log)", expanded=True):
                    st.dataframe(failed_log, width="stretch", hide_index=True)
        except Exception as exc:
            st.error(f"Groq request failed: {type(exc).__name__}: {exc}")

    if st.session_state.get("generation_attempt_log"):
        regex_status = st.session_state.get("regex_verification_status", "not_run")
        if st.session_state.get("generated_regex"):
            st.markdown("**Regular expression used:**")
            st.code(st.session_state.generated_regex, language=None)
        if regex_status.startswith("constructed:"):
            st.success("NFA built from the regex: " + regex_status.removeprefix("constructed: ") + ".")
        elif regex_status.startswith("passed:"):
            st.success("Verified against regex on all strings up to length 6.")
        elif regex_status.startswith("skipped:"):
            st.warning(f"Regex equivalence check skipped: {regex_status.removeprefix('skipped: ')}.")
        else:
            st.info("Regex equivalence was not run; verification relies on structural checks and the model-provided examples.")
        st.markdown("**Verification attempt log**")
        st.dataframe(st.session_state.generation_attempt_log, width="stretch", hide_index=True)
        for entry in st.session_state.generation_attempt_log:
            if entry.get("example_checks"):
                st.caption(f"Attempt {entry['attempt']} — example checks")
                st.dataframe(entry["example_checks"], width="stretch", hide_index=True)
    if st.session_state.get("generation_examples"):
        examples = st.session_state.generation_examples
        col_a, col_r = st.columns(2)
        with col_a:
            st.markdown("**Accepted examples**")
            for word in examples["accepted"]:
                st.write(f"`{word}`")
        with col_r:
            st.markdown("**Rejected examples**")
            for word in examples["rejected"]:
                st.write(f"`{word}`")
    if st.button("Explain this NFA", key="explain_nfa_button"):
        try:
            current_nfa = NFA.from_dict(st.session_state.automaton_data)
            with st.spinner("Asking Groq to explain the automaton..."):
                st.session_state.nfa_explanation = explain_nfa(current_nfa)
        except Exception as exc:
            st.error(f"Could not explain this NFA: {exc}")
    if st.session_state.get("nfa_explanation"):
        st.info(st.session_state.nfa_explanation)

    trace_input = st.text_input("Input to explain (for Explain trace)", value="01", key="explain_trace_input")
    if st.button("Explain trace", key="explain_trace_button"):
        try:
            current_nfa = NFA.from_dict(st.session_state.automaton_data)
            simulation_result = current_nfa.simulate(trace_input)
            with st.spinner("Narrating the trace..."):
                st.session_state.trace_explanation = explain_trace(simulation_result)
        except Exception as exc:
            st.error(f"Could not explain this trace: {exc}")
    if st.session_state.get("trace_explanation"):
        st.info(st.session_state.trace_explanation)

st.info(st.session_state.explanation)

with regex_tab:
    st.subheader("Compile a regular expression")
    st.caption("Uses Thompson's construction locally; no API key or LLM is needed.")
    with st.form("regex_form"):
        regex_pattern = st.text_input("Regular expression", value="(a|b)*abb")
        regex_compact = st.checkbox("Simplify to a compact NFA (remove ε-moves, merge equivalent states)", value=True)
        regex_submit = st.form_submit_button("Compile regex to NFA")
    if regex_submit:
        try:
            regex_nfa = regex_to_nfa(regex_pattern)
            if regex_compact:
                regex_nfa = compact_nfa(regex_nfa)
            st.session_state.automaton_data = regex_nfa.to_dict()
            st.session_state.explanation = f"Compiled regular expression {regex_pattern!r} using Thompson's construction."
            st.success("Regex compiled and loaded into the simulator below.")
        except Exception as exc:
            st.error(str(exc))

try:
    nfa = NFA.from_dict(st.session_state.automaton_data)
except Exception as exc:
    st.error(f"Current automaton is invalid: {exc}")
    st.stop()

st.subheader("2. Automaton")
col1, col2, col3 = st.columns(3)
col1.metric("States", len(nfa.states))
col2.metric("Alphabet symbols", len(nfa.alphabet))
col3.metric("Accept states", len(nfa.accept_states))
_deterministic, _kind_label = automaton_kind(nfa)
if _deterministic:
    st.warning(_kind_label)
else:
    st.success(_kind_label)
with st.expander("Edit automaton JSON"):
    edited = st.text_area("Edit JSON then apply", value=json.dumps(nfa.to_dict(), indent=2, ensure_ascii=False), height=280)
    if st.button("Apply JSON edits"):
        try:
            updated = NFA.from_dict(json.loads(edited))
            st.session_state.automaton_data = updated.to_dict()
            st.success("Updated automaton.")
            st.rerun()
        except Exception as exc:
            st.error(f"Invalid JSON/automaton: {exc}")

st.graphviz_chart(nfa_to_dot(nfa), width="stretch")
transition_rows = []
for state in sorted(nfa.states):
    row = {"State": state, "Start": "→" if state == nfa.start_state else "",
           "Accept": "✓" if state in nfa.accept_states else ""}
    for symbol in sorted(nfa.alphabet) + ["ε"]:
        destinations = nfa.transitions.get(state, {}).get(symbol, set())
        row[symbol] = ", ".join(sorted(destinations)) if destinations else "—"
    transition_rows.append(row)
st.dataframe(transition_rows, width="stretch", hide_index=True)

st.subheader("3. Test a string")
input_string = st.text_input("Input string (empty string is allowed)", value="0101")
try:
    result = nfa.simulate(input_string)
    if result.accepted:
        st.success("ACCEPTED")
    else:
        st.error("REJECTED")
    st.write("Final active states:", sorted(result.final_states) or "∅")
    st.dataframe(result.trace, width="stretch", hide_index=True)
    if result.accepting_path:
        with st.expander("One accepting path"):
            st.dataframe(result.accepting_path, width="stretch", hide_index=True)
    selected_step = st.slider("Highlight states after step", 0, len(result.trace) - 1, len(result.trace) - 1)
    active = set(result.trace[selected_step]["after_epsilon_closure"])
    st.graphviz_chart(nfa_to_dot(nfa, active), width="stretch")
except AutomatonError as exc:
    st.warning(str(exc))

st.subheader("4. Convert to DFA")
dfa = nfa_to_dfa(nfa)
dfa_rows = []
for state in dfa["states"]:
    row = {"DFA state": state, "NFA subset": ", ".join(dfa["subsets"][state]) or "∅",
           "Start": "→" if state == dfa["start_state"] else "",
           "Accept": "✓" if state in dfa["accept_states"] else ""}
    for symbol in dfa["alphabet"]:
        row[symbol] = dfa["transitions"][state][symbol]
    dfa_rows.append(row)
st.dataframe(dfa_rows, width="stretch", hide_index=True)
st.caption("The LLM proposes an automaton. Structural validation and all simulation/conversion logic run in Python; formal language equivalence is not guaranteed for arbitrary generated descriptions.")
