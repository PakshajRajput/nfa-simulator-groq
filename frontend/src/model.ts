export type State = { id: string; accepting: boolean }
export type Transition = { id: string; source: string; target: string; symbol: string }
export type Point = { x: number; y: number }
export type Automaton = { version: 1; states: State[]; alphabet: string[]; startState: string; transitions: Transition[] }
export type TraceRow = {
  step: number; symbol: string; before_epsilon_closure: string[]; after_consuming: string[]; after_epsilon_closure: string[]
  input_position?: number; consumed_symbol?: string | null; active_states_before_consumption?: string[]
  transitions_taken?: { from: string; symbol: string; to: string }[]; states_reached_after_consumption?: string[]
  epsilon_transitions?: { from: string; symbol: string; to: string }[]; active_states_after_epsilon_closure?: string[]
}
export type Simulation = { accepted: boolean; final_states: string[]; trace: TraceRow[]; accepting_path: { from: string; to: string; symbol: string; input_position?: string }[] | null; frames: { step: number; message: string; active_states: string[]; final: boolean; outcome: string | null }[] }

export function toEngineModel(model: Automaton) {
  const transitions: Record<string, Record<string, Set<string>>> = {}
  for (const edge of model.transitions) {
    transitions[edge.source] ??= {}
    transitions[edge.source][edge.symbol] ??= new Set<string>()
    transitions[edge.source][edge.symbol].add(edge.target)
  }
  return {
    states: model.states.map(state => state.id), alphabet: model.alphabet,
    start_state: model.startState,
    accept_states: model.states.filter(state => state.accepting).map(state => state.id),
    transitions: Object.fromEntries(Object.entries(transitions).map(([state, row]) => [
      state, Object.fromEntries(Object.entries(row).map(([symbol, destinations]) => [symbol, [...destinations]])),
    ])),
  }
}
