"""Mandatory Benchmark Suite from Tutorial 4: Solution Sheet.

Implements all 10 problems from Tutorial 4 (CSET302 - Automata Theory & Computability):
- Part A: NFA Construction (Q1 - Q4)
- Part B: ε-NFA Construction (Q5 - Q6)
- Part C: NFA to DFA Conversion (Q7 - Q9)
- Part D: ε-NFA to DFA Conversion (Q10)

Includes exact mathematical constructions, construction intuitions (from lecture principles),
state roles, Tutorial 4 expected subset tables, test vectors, and pedagogical discrepancy notes.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .core import NFA, EPSILON


@dataclass
class BenchmarkCase:
    id: str
    title: str
    part: str
    mode: int
    description: str
    alphabet: list[str]
    regex: str
    nfa: NFA
    smallest_accepted_string: str
    intuition: str
    state_roles: dict[str, str]
    nondeterminism_explanation: str
    test_cases: list[tuple[str, bool, str]]
    expected_dfa_subsets: dict[str, list[str]] = field(default_factory=dict)
    expected_dfa_transitions: dict[str, dict[str, str]] = field(default_factory=dict)
    expected_dfa_accept: list[str] = field(default_factory=list)
    notes: str = ""


# Q1: Contains "ab" as a substring
Q1_NFA = NFA(
    states={"p0", "p1", "p2"},
    alphabet={"a", "b"},
    transitions={
        "p0": {"a": {"p0", "p1"}, "b": {"p0"}},
        "p1": {"b": {"p2"}},
        "p2": {"a": {"p2"}, "b": {"p2"}},
    },
    start_state="p0",
    accept_states={"p2"},
)

# Q2: Second-to-last symbol is 'a'
Q2_NFA = NFA(
    states={"p0", "p1", "p2"},
    alphabet={"a", "b"},
    transitions={
        "p0": {"a": {"p0", "p1"}, "b": {"p0"}},
        "p1": {"a": {"p2"}, "b": {"p2"}},
        "p2": {},
    },
    start_state="p0",
    accept_states={"p2"},
)

# Q3: Strings ending in "01" or ending in "10"
Q3_NFA = NFA(
    states={"p0", "pA1", "pA2", "pB1", "pB2"},
    alphabet={"0", "1"},
    transitions={
        "p0": {"0": {"p0", "pA1"}, "1": {"p0", "pB1"}},
        "pA1": {"1": {"pA2"}},
        "pA2": {},
        "pB1": {"0": {"pB2"}},
        "pB2": {},
    },
    start_state="p0",
    accept_states={"pA2", "pB2"},
)

# Q4: Contains "aba" as a substring
Q4_NFA = NFA(
    states={"p0", "p1", "p2", "p3"},
    alphabet={"a", "b"},
    transitions={
        "p0": {"a": {"p0", "p1"}, "b": {"p0"}},
        "p1": {"b": {"p2"}},
        "p2": {"a": {"p3"}},
        "p3": {"a": {"p3"}, "b": {"p3"}},
    },
    start_state="p0",
    accept_states={"p3"},
)

# Q5: Thompson's ε-NFA for a*b*
Q5_NFA = NFA(
    states={"i", "sa1", "sa2", "f", "sb1", "sb2", "end"},
    alphabet={"a", "b"},
    transitions={
        "i": {EPSILON: {"sa1", "f"}},
        "sa1": {"a": {"sa2"}},
        "sa2": {EPSILON: {"sa1", "f"}},
        "f": {EPSILON: {"sb1", "end"}},
        "sb1": {"b": {"sb2"}},
        "sb2": {EPSILON: {"sb1", "end"}},
        "end": {},
    },
    start_state="i",
    accept_states={"end"},
)

# Q6: Thompson's ε-NFA for (ab)*
Q6_NFA = NFA(
    states={"i", "f", "s1", "s2"},
    alphabet={"a", "b"},
    transitions={
        "i": {EPSILON: {"f", "s1"}},
        "s1": {"a": {"s2"}},
        "s2": {"b": {"f"}},
        "f": {EPSILON: {"s1"}},
    },
    start_state="i",
    accept_states={"f"},
)

# Q7: Contains "11" NFA
Q7_NFA = NFA(
    states={"p0", "p1", "p2"},
    alphabet={"0", "1"},
    transitions={
        "p0": {"0": {"p0"}, "1": {"p0", "p1"}},
        "p1": {"1": {"p2"}},
        "p2": {"0": {"p2"}, "1": {"p2"}},
    },
    start_state="p0",
    accept_states={"p2"},
)

# Q8: Contains "ab" NFA (same structure as Q1)
Q8_NFA = NFA(
    states={"p0", "p1", "p2"},
    alphabet={"a", "b"},
    transitions={
        "p0": {"a": {"p0", "p1"}, "b": {"p0"}},
        "p1": {"b": {"p2"}},
        "p2": {"a": {"p2"}, "b": {"p2"}},
    },
    start_state="p0",
    accept_states={"p2"},
)

# Q9: Ends in "ba" NFA
Q9_NFA = NFA(
    states={"p0", "p1", "p2"},
    alphabet={"a", "b"},
    transitions={
        "p0": {"a": {"p0"}, "b": {"p0", "p1"}},
        "p1": {"a": {"p2"}},
        "p2": {},
    },
    start_state="p0",
    accept_states={"p2"},
)

# Q10: ε-NFA for (a|b)*abb
Q10_NFA = NFA(
    states={"i", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10"},
    alphabet={"a", "b"},
    transitions={
        "i": {EPSILON: {"s1", "s7"}},
        "s1": {EPSILON: {"s2", "s4"}},
        "s2": {"a": {"s3"}},
        "s3": {EPSILON: {"s6"}},
        "s4": {"b": {"s5"}},
        "s5": {EPSILON: {"s6"}},
        "s6": {EPSILON: {"s1", "s7"}},
        "s7": {"a": {"s8"}},
        "s8": {"b": {"s9"}},
        "s9": {"b": {"s10"}},
        "s10": {},
    },
    start_state="i",
    accept_states={"s10"},
)


BENCHMARKS: dict[str, BenchmarkCase] = {
    "Q1": BenchmarkCase(
        id="Q1",
        title="Q1: Substring 'ab'",
        part="Part A: NFA Construction",
        mode=1,
        description="Σ = {a, b}, strings containing 'ab' as a substring.",
        alphabet=["a", "b"],
        regex="(a|b)*ab(a|b)*",
        nfa=Q1_NFA,
        smallest_accepted_string="ab",
        intuition=(
            "Start with the smallest accepted string 'ab'. State p0 loops on {a,b} to consume any prefix. "
            "On 'a', p0 nondeterministically branches to p1, guessing that this 'a' is the start of the 'ab' substring. "
            "State p1 confirms the pattern on 'b' by moving to p2. Finally, p2 is accepting and loops on {a,b} "
            "to absorb arbitrary subsequent symbols."
        ),
        state_roles={
            "p0": "Initial state and arbitrary prefix consumer (loops on a,b).",
            "p1": "Pattern guess state: saw 'a', waiting for 'b' to confirm substring.",
            "p2": "Accepting state: 'ab' substring confirmed; absorbs arbitrary suffix (loops on a,b).",
        },
        nondeterminism_explanation=(
            "State p0 has transitions on 'a' to both {p0, p1}. The loop keeps searching, while the branch to p1 "
            "guesses the target substring begins right here."
        ),
        test_cases=[
            ("ab", True, "Smallest accepted substring"),
            ("aab", True, "Prefix 'a' followed by 'ab'"),
            ("bab", True, "Prefix 'b' followed by 'ab'"),
            ("aba", True, "Contains 'ab' with trailing 'a'"),
            ("bbab", True, "Arbitrary prefix 'bb' before 'ab'"),
            ("abab", True, "Multiple occurrences of 'ab'"),
            ("", False, "Empty string has no 'ab'"),
            ("a", False, "Only 'a'"),
            ("b", False, "Only 'b'"),
            ("ba", False, "'ba' is not 'ab'"),
            ("bba", False, "No 'ab' substring present"),
            ("bbbb", False, "Only 'b's"),
        ],
    ),
    "Q2": BenchmarkCase(
        id="Q2",
        title="Q2: Second-to-last symbol is 'a'",
        part="Part A: NFA Construction",
        mode=1,
        description="Σ = {a, b}, strings whose second-to-last symbol is 'a'.",
        alphabet=["a", "b"],
        regex="(a|b)*a(a|b)",
        nfa=Q2_NFA,
        smallest_accepted_string="aa / ab",
        intuition=(
            "The smallest strings satisfying the condition are 2-symbol strings starting with 'a': 'aa' and 'ab'. "
            "State p0 loops on {a,b}. On reading 'a', it nondeterministically guesses 'this is the second-to-last symbol' "
            "and branches to p1. From p1, exactly one symbol (either 'a' or 'b') is consumed to reach accept state p2. "
            "State p2 has no outgoing transitions, so guesses that are not followed by exactly one symbol fail."
        ),
        state_roles={
            "p0": "Initial state: absorbs prefix symbols on {a,b}.",
            "p1": "Guessed second-to-last 'a': exactly one symbol remaining.",
            "p2": "Accepting state: consumed final symbol (no outgoing transitions allowed).",
        },
        nondeterminism_explanation=(
            "p0 branches on 'a' to both {p0, p1}. Since the NFA cannot look ahead to know which 'a' is the "
            "second-to-last, it guesses at every 'a'."
        ),
        test_cases=[
            ("aa", True, "2-character string starting with 'a'"),
            ("ab", True, "2-character string starting with 'a'"),
            ("aaa", True, "Second-to-last is 'a'"),
            ("baa", True, "Prefix 'b', second-to-last 'a'"),
            ("bab", True, "Prefix 'b', second-to-last 'a'"),
            ("bbab", True, "Arbitrary prefix, second-to-last 'a'"),
            ("", False, "Length < 2"),
            ("a", False, "Length 1"),
            ("b", False, "Length 1"),
            ("bb", False, "Second-to-last is 'b'"),
            ("ba", False, "Second-to-last is 'b'"),
            ("aba", False, "Second-to-last is 'b'"),
            ("bba", False, "Second-to-last is 'b'"),
        ],
    ),
    "Q3": BenchmarkCase(
        id="Q3",
        title="Q3: Ends in '01' or '10'",
        part="Part A: NFA Construction",
        mode=1,
        description="Σ = {0, 1}, strings ending in '01' or ending in '10'.",
        alphabet=["0", "1"],
        regex="(0|1)*(01|10)",
        nfa=Q3_NFA,
        smallest_accepted_string="01 / 10",
        intuition=(
            "The language is the union of two ending patterns: '01' and '10'. In an NFA, this union is modeled "
            "directly by branching into two independent 2-state verification pipelines: p0 --0--> pA1 --1--> pA2 "
            "and p0 --1--> pB1 --0--> pB2. p0 loops on {0, 1} to consume any prefix. The accepting states pA2 and pB2 "
            "have no outgoing edges, ensuring acceptance occurs strictly when the string ends."
        ),
        state_roles={
            "p0": "Initial state: absorbs arbitrary prefix on {0, 1}.",
            "pA1": "Pipeline A: saw '0', checking if pattern '01' completes.",
            "pA2": "Accepting state: string ended in '01'.",
            "pB1": "Pipeline B: saw '1', checking if pattern '10' completes.",
            "pB2": "Accepting state: string ended in '10'.",
        },
        nondeterminism_explanation=(
            "p0 branches on '0' to {p0, pA1} and on '1' to {p0, pB1}. This allows simultaneously testing "
            "whether the current symbol continues the prefix or begins the terminal 2-symbol suffix."
        ),
        notes=(
            "Academic Note on Tutorial 4 Solution: The PDF text explains arbitrary-length strings ending in '01' or '10'. "
            "The initial state p0 has a self-loop on {0,1} to consume the prefix. Accepting states have no outgoing transitions."
        ),
        test_cases=[
            ("01", True, "Smallest accepted suffix '01'"),
            ("10", True, "Smallest accepted suffix '10'"),
            ("001", True, "Prefix '0' + '01'"),
            ("110", True, "Prefix '1' + '10'"),
            ("101", True, "Prefix '1' + '01'"),
            ("010", True, "Prefix '0' + '10'"),
            ("11101", True, "Ends with '01'"),
            ("00010", True, "Ends with '10'"),
            ("", False, "Empty string"),
            ("0", False, "Single 0"),
            ("1", False, "Single 1"),
            ("00", False, "Ends in '00'"),
            ("11", False, "Ends in '11'"),
            ("0100", False, "Ends in '00'"),
            ("1011", False, "Ends in '11'"),
        ],
    ),
    "Q4": BenchmarkCase(
        id="Q4",
        title="Q4: Substring 'aba'",
        part="Part A: NFA Construction",
        mode=1,
        description="Σ = {a, b}, strings containing 'aba' as a substring.",
        alphabet=["a", "b"],
        regex="(a|b)*aba(a|b)*",
        nfa=Q4_NFA,
        smallest_accepted_string="aba",
        intuition=(
            "Extension of Question 1 to a 3-symbol pattern. p0 loops on {a,b}. On 'a', it nondeterministically "
            "branches to p1, guessing 'aba' starts here. p1 confirms 'b' (reaching p2), p2 confirms the final 'a' "
            "(reaching p3), and p3 absorbs all remaining input."
        ),
        state_roles={
            "p0": "Initial state and prefix loop on {a,b}.",
            "p1": "Matched first 'a', waiting for 'b'.",
            "p2": "Matched 'ab', waiting for final 'a'.",
            "p3": "Accepting state: 'aba' confirmed, absorbing suffix on {a,b}.",
        },
        nondeterminism_explanation=(
            "p0 transitions on 'a' to both {p0, p1}. If the guess at p1 fails on subsequent characters, the NFA "
            "computation path silently terminates without affecting other concurrent guesses."
        ),
        test_cases=[
            ("aba", True, "Smallest accepted string"),
            ("aaba", True, "Prefix 'a' + 'aba'"),
            ("baba", True, "Prefix 'b' + 'aba'"),
            ("ababa", True, "Overlapping 'aba' instances"),
            ("babab", True, "'aba' inside string"),
            ("bbabaaa", True, "Prefix 'bb' + 'aba' + suffix 'aa'"),
            ("", False, "Empty string"),
            ("a", False, "Too short"),
            ("b", False, "Too short"),
            ("ab", False, "Missing final 'a'"),
            ("ba", False, "Not 'aba'"),
            ("abba", False, "Two 'b's"),
            ("aab", False, "Ends in 'b'"),
        ],
    ),
    "Q5": BenchmarkCase(
        id="Q5",
        title="Q5: Thompson's ε-NFA for a*b*",
        part="Part B: ε-NFA Construction",
        mode=2,
        description="Construct an ε-NFA for the regular expression a*b* using Thompson's construction.",
        alphabet=["a", "b"],
        regex="a*b*",
        nfa=Q5_NFA,
        smallest_accepted_string="ε (empty string)",
        intuition=(
            "Two independent Kleene-star blocks (a* and b*) are concatenated via an ε-edge. The entry state i can "
            "skip straight past the a* block (ε to f) or loop on 'a' any number of times (sa1 -> sa2 -> sa1). "
            "From f, the same pattern repeats for b* (sb1 -> sb2 -> sb1) before ε-transitioning to accept state end."
        ),
        state_roles={
            "i": "Global start state. Can skip a* to f on ε, or enter a* at sa1.",
            "sa1": "Entry of a-block.",
            "sa2": "Exit of a-block: loops back to sa1 on ε or exits to f on ε.",
            "f": "Intermediate concatenation state. Can skip b* to end on ε, or enter b* at sb1.",
            "sb1": "Entry of b-block.",
            "sb2": "Exit of b-block: loops back to sb1 on ε or exits to end on ε.",
            "end": "Global accept state.",
        },
        nondeterminism_explanation=(
            "ε-transitions allow zero repetitions of either block (e.g., ε path directly from i to f to end matches empty string) "
            "without consuming any input characters."
        ),
        test_cases=[
            ("", True, "Zero repetitions of both a and b"),
            ("a", True, "1 'a', 0 'b's"),
            ("b", True, "0 'a's, 1 'b'"),
            ("aa", True, "Multiple 'a's"),
            ("bb", True, "Multiple 'b's"),
            ("ab", True, "1 'a' then 1 'b'"),
            ("aabbb", True, "Multiple 'a's then multiple 'b's"),
            ("ba", False, "'b' before 'a' violates order"),
            ("bba", False, "Violates order"),
            ("aba", False, "'a' after 'b' violates order"),
            ("bab", False, "Alternating symbols"),
        ],
    ),
    "Q6": BenchmarkCase(
        id="Q6",
        title="Q6: Thompson's ε-NFA for (ab)*",
        part="Part B: ε-NFA Construction",
        mode=2,
        description="Construct an ε-NFA for the regular expression (ab)* using Thompson's construction.",
        alphabet=["a", "b"],
        regex="(ab)*",
        nfa=Q6_NFA,
        smallest_accepted_string="ε (empty string)",
        intuition=(
            "The 2-symbol block for 'ab' (s1 --a--> s2 --b--> f) is wrapped in a Kleene star: ε-edges allow skipping it "
            "entirely (i --ε--> f directly for zero repetitions) or looping back through it any number of times (f --ε--> s1)."
        ),
        state_roles={
            "i": "Start state: allows zero repetitions (ε to f) or entering block (ε to s1).",
            "s1": "First symbol of block: consumes 'a'.",
            "s2": "Second symbol of block: consumes 'b'.",
            "f": "Accepting state: pattern matched; loops back to s1 on ε for further repetitions.",
        },
        nondeterminism_explanation=(
            "ε-transitions from start state i to f allow immediate acceptance of the empty string. "
            "ε-transition from f to s1 allows repeating the 'ab' unit indefinitely."
        ),
        test_cases=[
            ("", True, "Zero repetitions (empty string)"),
            ("ab", True, "One repetition"),
            ("abab", True, "Two repetitions"),
            ("ababab", True, "Three repetitions"),
            ("abababab", True, "Four repetitions"),
            ("a", False, "Incomplete block 'a'"),
            ("b", False, "Missing 'a'"),
            ("ba", False, "Wrong order"),
            ("aab", False, "Extra 'a'"),
            ("abb", False, "Extra 'b'"),
            ("aba", False, "Incomplete trailing 'ab'"),
        ],
    ),
    "Q7": BenchmarkCase(
        id="Q7",
        title="Q7: NFA to DFA — Contains '11'",
        part="Part C: NFA to DFA",
        mode=3,
        description="Σ = {0, 1}. NFA accepting strings containing '11'. Convert to an equivalent DFA using Subset Construction.",
        alphabet=["0", "1"],
        regex="(0|1)*11(0|1)*",
        nfa=Q7_NFA,
        smallest_accepted_string="11",
        intuition=(
            "Subset construction explores all reachable sets of NFA states. Starting from A = {p0}, each symbol "
            "computes the union of transitions. Because p0 has limited nondeterminism (only on '1'), only 4 subsets "
            "are reachable: A={p0}, B={p0,p1}, C={p0,p1,p2}, D={p0,p2}. C and D are accepting because they contain p2."
        ),
        state_roles={
            "p0": "Initial loop on 0,1; forks to p1 on 1.",
            "p1": "Saw first '1', moves to p2 on second '1'.",
            "p2": "Accepting state: '11' found, loops on 0,1.",
        },
        nondeterminism_explanation=(
            "Nondeterminism on reading '1' from p0 branches to {p0, p1}. In the DFA, this becomes state B = {p0, p1}."
        ),
        expected_dfa_subsets={
            "A": ["p0"],
            "B": ["p0", "p1"],
            "C": ["p0", "p1", "p2"],
            "D": ["p0", "p2"],
        },
        expected_dfa_transitions={
            "A": {"0": "A", "1": "B"},
            "B": {"0": "A", "1": "C"},
            "C": {"0": "D", "1": "C"},
            "D": {"0": "D", "1": "C"},
        },
        expected_dfa_accept=["C", "D"],
        test_cases=[
            ("11", True, "Smallest accepted string"),
            ("011", True, "Prefix 0 + 11"),
            ("110", True, "11 + suffix 0"),
            ("111", True, "Three 1s"),
            ("010110", True, "11 embedded"),
            ("", False, "Empty string"),
            ("0", False, "No 1s"),
            ("1", False, "Single 1"),
            ("0101", False, "Alternating 0 and 1, no adjacent 1s"),
            ("10101", False, "No adjacent 1s"),
        ],
    ),
    "Q8": BenchmarkCase(
        id="Q8",
        title="Q8: NFA to DFA — Contains 'ab'",
        part="Part C: NFA to DFA",
        mode=3,
        description="Σ = {a, b}. NFA accepting strings containing 'ab'. Convert to an equivalent DFA using Subset Construction.",
        alphabet=["a", "b"],
        regex="(a|b)*ab(a|b)*",
        nfa=Q8_NFA,
        smallest_accepted_string="ab",
        intuition=(
            "Starting from A = {p0}: on 'a' we reach B = {p0, p1}; on 'b' we loop back to A. "
            "From B: on 'b' we reach C = {p0, p2}. From C: on 'a' we reach D = {p0, p1, p2}. "
            "Both C and D contain accept state p2. Exactly 4 reachable subsets form the minimal DFA."
        ),
        state_roles={
            "p0": "Initial state and prefix consumer.",
            "p1": "Guessed start of 'ab'.",
            "p2": "Accepting state, suffix consumer.",
        },
        nondeterminism_explanation=(
            "Branching on 'a' from p0 generates DFA state B = {p0, p1}."
        ),
        expected_dfa_subsets={
            "A": ["p0"],
            "B": ["p0", "p1"],
            "C": ["p0", "p2"],
            "D": ["p0", "p1", "p2"],
        },
        expected_dfa_transitions={
            "A": {"a": "B", "b": "A"},
            "B": {"a": "B", "b": "C"},
            "C": {"a": "D", "b": "C"},
            "D": {"a": "D", "b": "C"},
        },
        expected_dfa_accept=["C", "D"],
        test_cases=[
            ("ab", True, "Smallest match"),
            ("aab", True, "Multiple 'a's then 'b'"),
            ("bab", True, "'b' prefix"),
            ("aba", True, "'a' suffix"),
            ("bbab", True, "Prefix 'bb'"),
            ("", False, "Empty string"),
            ("a", False, "Single 'a'"),
            ("b", False, "Single 'b'"),
            ("ba", False, "'ba' is not 'ab'"),
            ("bba", False, "No 'ab'"),
        ],
    ),
    "Q9": BenchmarkCase(
        id="Q9",
        title="Q9: NFA to DFA — Ends in 'ba'",
        part="Part C: NFA to DFA",
        mode=3,
        description="Σ = {a, b}. NFA accepting strings ending in 'ba'. Convert to an equivalent DFA using Subset Construction.",
        alphabet=["a", "b"],
        regex="(a|b)*ba",
        nfa=Q9_NFA,
        smallest_accepted_string="ba",
        intuition=(
            "Only 3 reachable subsets: A = {p0}, B = {p0, p1}, C = {p0, p2}. "
            "Because p1 has only an outgoing move on 'a' (to p2), there is less branching to track than in substring NFAs. "
            "C is accepting because it contains p2."
        ),
        state_roles={
            "p0": "Loops on {a,b}; on 'b' also guesses 'ba' ending by branching to p1.",
            "p1": "Saw 'b', waiting for final 'a'.",
            "p2": "Accepting state: pattern 'ba' completed.",
        },
        nondeterminism_explanation=(
            "On 'b', p0 stays in p0 and branches to p1."
        ),
        expected_dfa_subsets={
            "A": ["p0"],
            "B": ["p0", "p1"],
            "C": ["p0", "p2"],
        },
        expected_dfa_transitions={
            "A": {"a": "A", "b": "B"},
            "B": {"a": "C", "b": "B"},
            "C": {"a": "A", "b": "B"},
        },
        expected_dfa_accept=["C"],
        test_cases=[
            ("ba", True, "Smallest match"),
            ("aba", True, "Prefix 'a' + 'ba'"),
            ("bba", True, "Prefix 'b' + 'ba'"),
            ("aaba", True, "Prefix 'aa' + 'ba'"),
            ("abba", True, "Prefix 'ab' + 'ba'"),
            ("", False, "Empty string"),
            ("a", False, "Single 'a'"),
            ("b", False, "Single 'b'"),
            ("ab", False, "Ends in 'ab', not 'ba'"),
            ("bab", False, "Ends in 'b'"),
            ("baa", False, "Ends in 'a' but preceded by 'a'"),
        ],
    ),
    "Q10": BenchmarkCase(
        id="Q10",
        title="Q10: ε-NFA to DFA — (a|b)*abb",
        part="Part D: ε-NFA to DFA",
        mode=4,
        description="Σ = {a, b}. ε-NFA for (a|b)*abb (from Question 6). Convert to an equivalent DFA.",
        alphabet=["a", "b"],
        regex="(a|b)*abb",
        nfa=Q10_NFA,
        smallest_accepted_string="abb",
        intuition=(
            "The extra work here is computing the ε-closure at every step. The start state i alone ε-closes to 5 states: "
            "{i, s1, s2, s4, s7}. On 'a' or 'b', we compute target moves and then take their ε-closure again. "
            "Exactly 5 reachable subsets are generated: A, B, C, D, E. Subset E is accepting because it contains "
            "original accept state s10."
        ),
        state_roles={
            "i": "Entry state; ε-transitions to loop block s1 and target sequence s7.",
            "s1-s6": "Thompson union & loop block for (a|b)*.",
            "s7-s10": "Linear pipeline for 'abb': s7 --a--> s8 --b--> s9 --b--> s10.",
            "s10": "Original accept state.",
        },
        nondeterminism_explanation=(
            "Multiple ε-transitions create large subset closures at each step, representing all possible current "
            "positions across the loop and pattern."
        ),
        expected_dfa_subsets={
            "A": ["i", "s1", "s2", "s4", "s7"],
            "B": ["s1", "s2", "s3", "s4", "s6", "s7", "s8"],
            "C": ["s1", "s2", "s4", "s5", "s6", "s7"],
            "D": ["s1", "s2", "s4", "s5", "s6", "s7", "s9"],
            "E": ["s1", "s10", "s2", "s4", "s5", "s6", "s7"],
        },
        expected_dfa_transitions={
            "A": {"a": "B", "b": "C"},
            "B": {"a": "B", "b": "D"},
            "C": {"a": "B", "b": "C"},
            "D": {"a": "B", "b": "E"},
            "E": {"a": "B", "b": "C"},
        },
        expected_dfa_accept=["E"],
        test_cases=[
            ("abb", True, "Smallest accepted string"),
            ("aabb", True, "Prefix 'a' + 'abb'"),
            ("babb", True, "Prefix 'b' + 'abb'"),
            ("ababb", True, "Repeated prefix 'ab' + 'abb'"),
            ("bbabb", True, "Prefix 'bb' + 'abb'"),
            ("aabbabb", True, "Ends with 'abb'"),
            ("", False, "Empty string"),
            ("a", False, "Incomplete"),
            ("b", False, "Incomplete"),
            ("ab", False, "Missing second 'b'"),
            ("ba", False, "Wrong ending"),
            ("abba", False, "Ends in 'a'"),
            ("abbb", False, "Ends in 'bbb'"),
        ],
    ),
}
