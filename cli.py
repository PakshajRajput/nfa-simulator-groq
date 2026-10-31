"""CLI: python cli.py examples/ends_with_01.json "0101"."""
import argparse
import json
from nfa.core import NFA
from nfa.parse import load_nfa


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate an NFA or epsilon-NFA from JSON.")
    parser.add_argument("json_file", help="Path to automaton JSON file")
    parser.add_argument("input_string", help="Input string; use '' for the empty string")
    args = parser.parse_args()
    nfa = load_nfa(args.json_file)
    result = nfa.simulate(args.input_string)
    print("ACCEPTED" if result.accepted else "REJECTED")
    print("Final states:", sorted(result.final_states))
    print(json.dumps(result.trace, indent=2, ensure_ascii=False))
    if result.accepting_path:
        print("Accepting path:", json.dumps(result.accepting_path, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
