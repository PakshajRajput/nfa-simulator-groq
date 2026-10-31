# NFA Studio — Natural Language + Regex

A Python 3.10+ Streamlit NFA simulator. It preserves the existing deterministic NFA engine and adds:
- Optional Groq-powered natural-language generation with a maximum-three-attempt verify-and-retry loop.
- Generated accepted/rejected examples that are run through the local NFA simulator.
- Plain-English NFA and trace explanations.
- Regular-expression-to-NFA compilation using Thompson's construction (`|`, `*`, `+`, `?`, grouping, concatenation, escaped literals).
- NFA/ε-NFA simulation, ε-closure, trace data, accepting paths, Graphviz diagrams, JSON import/export, CLI, and NFA-to-DFA subset construction.

## Install (Windows PowerShell)

```powershell
cd D:\path\to\groq-nfa-simulator
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
notepad .env
```

Set your Groq key in `.env`:

```text
GROQ_API_KEY=your_actual_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

You can alternatively set `GROQ_API_KEY` as an environment variable or in Streamlit secrets (for deployed Streamlit apps, add `GROQ_API_KEY = "..."` to `.streamlit/secrets.toml`). Never commit `.env` or share the key. The app and all local automaton features still work without a key; only LLM features need it.

Install packages:

```powershell
python -m pip install -r requirements.txt
```

If your C: drive is full, redirect pip temporary storage to a drive with space before installing:

```powershell
New-Item -ItemType Directory -Force D:\pip-temp, D:\pip-cache
$env:TEMP = "D:\pip-temp"
$env:TMP = "D:\pip-temp"
$env:PIP_CACHE_DIR = "D:\pip-cache"
python -m pip install --no-cache-dir -r requirements.txt
```

Run the app:

```powershell
python -m streamlit run app.py
```

Run tests (no real API calls are made):

```powershell
python -m pytest -q
```

## Verify-and-retry loop

For each natural-language request, `nfa/llm.py` asks Groq to return a tool-schema-constrained object containing the automaton, 4–6 accepted examples, 4–6 rejected examples, and a one-line explanation. Python then:
1. Parses the fields into the existing `NFA` class.
2. Calls `NFA.validate()`.
3. Runs every claimed accepted and rejected example through `NFA.simulate()`.
4. If validation or any example fails, sends the exact errors/failing examples to Groq and tries again, up to three attempts.
5. Returns the attempt log or raises a readable `GenerationError`.

This verifies structure and the generated examples, not full language equivalence. Review automata and test additional strings for important uses. The client is injectable, so unit tests use a fake Groq-compatible client and do not call the real API.

## Regex syntax

Supported operators:
- `|` union, e.g. `a|b`
- `*` zero or more, e.g. `a*`
- `+` one or more, e.g. `a+`
- `?` optional, e.g. `a?`
- `(...)` grouping, e.g. `(a|b)*abb`
- concatenation, e.g. `ab`
- backslash escapes a metacharacter, e.g. `a\|b`

The regex compiler uses Thompson's construction and doesn't need an API key. Each literal symbol is one character. The empty regex matches only the empty string.

## JSON format

```json
{
  "states": ["q0", "q1"],
  "alphabet": ["a", "b"],
  "start_state": "q0",
  "accept_states": ["q1"],
  "transitions": {
    "q0": {"a": ["q1"], "ε": ["q0"]},
    "q1": {"b": ["q1"]}
  }
}
```

Epsilon transitions use the literal `ε`; do not include epsilon in the alphabet. The engine uses one start state.

## CLI

```powershell
python cli.py examples/ends_with_01.json "0101"
```

## Difference from the reference

This project extends the existing NFA engine instead of rewriting it. It adds Groq structured tool use with an injectable client, bounded verification/retry, plain-English explanations, and Thompson regex compilation. The core simulation, epsilon closure, traces, and DFA subset construction remain deterministic Python.
