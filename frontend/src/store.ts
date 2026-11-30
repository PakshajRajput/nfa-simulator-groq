import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Automaton, Point, Simulation, Transition } from './model'

type Snapshot = { automaton: Automaton; positions: Record<string, Point> }
type Store = {
  automaton: Automaton; positions: Record<string, Point>; selectedState: string | null; selectedEdge: string | null
  input: string; simulation: Simulation | null; busy: boolean; notice: string | null; dark: boolean
  setNotice: (notice: string | null) => void; addState: (point: Point) => void; removeState: (id: string) => void
  setPosition: (id: string, point: Point) => void; setStart: (id: string) => void; setAccepting: (id: string, value: boolean) => void
  renameState: (id: string, name: string) => void; setAlphabet: (symbols: string[]) => void; beginMove: () => void
  connect: (source: string, target: string) => void; updateEdge: (id: string, symbol: string) => void; removeEdge: (id: string) => void
  setTransitionCell: (source: string, symbol: string, targets: string[]) => void
  setSelection: (state: string | null, edge: string | null) => void; setInput: (input: string) => void
  setSimulation: (simulation: Simulation | null) => void; setBusy: (busy: boolean) => void
  load: (automaton: Automaton, positions?: Record<string, Point>) => void; toggleTheme: () => void
  undo: () => void; redo: () => void
}

const initial: Automaton = { version: 1, states: [{ id: 'q0', accepting: false }], alphabet: ['0', '1'], startState: 'q0', transitions: [] }
const history: Snapshot[] = []
const future: Snapshot[] = []
let edgeCounter = 0
const snap = (s: Pick<Store, 'automaton' | 'positions'>): Snapshot => structuredClone({ automaton: s.automaton, positions: s.positions })
const remember = (s: Pick<Store, 'automaton' | 'positions'>) => { history.push(snap(s)); if (history.length > 80) history.shift(); future.length = 0 }

export const useStudio = create<Store>()(persist((set, get) => ({
  automaton: initial, positions: { q0: { x: 320, y: 230 } }, selectedState: 'q0', selectedEdge: null,
  input: '01', simulation: null, busy: false, notice: null, dark: false,
  setNotice: notice => set({ notice }),
  addState: point => { const s = get(); remember(s); let index = 0; while (s.automaton.states.some(state => state.id === `q${index}`)) index++; const id = `q${index}`; set({ automaton: { ...s.automaton, states: [...s.automaton.states, { id, accepting: false }] }, positions: { ...s.positions, [id]: point }, selectedState: id, selectedEdge: null, simulation: null }) },
  removeState: id => { const s = get(); if (s.automaton.states.length < 2) return; remember(s); const states = s.automaton.states.filter(q => q.id !== id); const positions = { ...s.positions }; delete positions[id]; set({ automaton: { ...s.automaton, states, startState: s.automaton.startState === id ? states[0].id : s.automaton.startState, transitions: s.automaton.transitions.filter(e => e.source !== id && e.target !== id) }, positions, selectedState: null, simulation: null }) },
  setPosition: (id, point) => set(s => ({ positions: { ...s.positions, [id]: point } })),
  beginMove: () => { const s = get(); remember(s) },
  renameState: (id, name) => {
    const clean = name.trim()
    const s = get()
    if (!clean || clean === id) return
    if (s.automaton.states.some(state => state.id === clean)) { set({ notice: `A state named ${clean} already exists.` }); return }
    remember(s)
    const positions = { ...s.positions, [clean]: s.positions[id] }
    delete positions[id]
    set({ automaton: { ...s.automaton, states: s.automaton.states.map(state => state.id === id ? { ...state, id: clean } : state), startState: s.automaton.startState === id ? clean : s.automaton.startState, transitions: s.automaton.transitions.map(edge => ({ ...edge, source: edge.source === id ? clean : edge.source, target: edge.target === id ? clean : edge.target })) }, positions, selectedState: clean, notice: null, simulation: null })
  },
  setAlphabet: symbols => {
    const clean = [...new Set(symbols.map(symbol => symbol.trim()).filter(symbol => [...symbol].length === 1 && symbol !== 'ε'))].sort()
    const s = get(); remember(s)
    set({ automaton: { ...s.automaton, alphabet: clean, transitions: s.automaton.transitions.filter(edge => edge.symbol === 'ε' || clean.includes(edge.symbol)) }, simulation: null })
  },
  setStart: id => { const s = get(); remember(s); set({ automaton: { ...s.automaton, startState: id } }) },
  setAccepting: (id, value) => { const s = get(); remember(s); set({ automaton: { ...s.automaton, states: s.automaton.states.map(q => q.id === id ? { ...q, accepting: value } : q) } }) },
  connect: (source, target) => { const s = get(); remember(s); const edge: Transition = { id: `t-${Date.now().toString(36)}-${++edgeCounter}`, source, target, symbol: s.automaton.alphabet[0] ?? 'a' }; set({ automaton: { ...s.automaton, alphabet: s.automaton.alphabet.length ? s.automaton.alphabet : [edge.symbol], transitions: [...s.automaton.transitions, edge] }, selectedEdge: edge.id, selectedState: null, simulation: null }) },
  updateEdge: (id, symbol) => { const s = get(); if (!symbol.trim()) return; remember(s); const clean = symbol.trim() === 'epsilon' || symbol.trim() === 'eps' ? 'ε' : [...symbol.trim()][0]; const transitions = s.automaton.transitions.map(e => e.id === id ? { ...e, symbol: clean } : e); const alphabet = [...new Set([...s.automaton.alphabet, ...transitions.map(e => e.symbol).filter(a => a !== 'ε')])].sort(); set({ automaton: { ...s.automaton, alphabet, transitions }, simulation: null }) },
  setTransitionCell: (source, symbol, targets) => { const s = get(); remember(s); const previous = s.automaton.transitions.filter(edge => edge.source === source && edge.symbol === symbol); const ids = new Map(previous.map(edge => [edge.target, edge.id])); const transitions = s.automaton.transitions.filter(edge => edge.source !== source || edge.symbol !== symbol); for (const target of [...new Set(targets)]) transitions.push({ id: ids.get(target) ?? `t-${Date.now().toString(36)}-${++edgeCounter}`, source, target, symbol }); const alphabet = symbol === 'ε' ? s.automaton.alphabet : [...new Set([...s.automaton.alphabet, symbol])].sort(); set({ automaton: { ...s.automaton, alphabet, transitions }, simulation: null }) },
  removeEdge: id => { const s = get(); remember(s); set({ automaton: { ...s.automaton, transitions: s.automaton.transitions.filter(e => e.id !== id) }, selectedEdge: null, simulation: null }) },
  setSelection: (selectedState, selectedEdge) => set({ selectedState, selectedEdge }),
  setInput: input => set({ input, simulation: null }), setSimulation: simulation => set({ simulation }), setBusy: busy => set({ busy }),
  load: (automaton, positions) => { remember(get()); set({ automaton, positions: positions ?? Object.fromEntries(automaton.states.map((state, i) => [state.id, { x: 120 + (i % 3) * 120, y: 120 + Math.floor(i / 3) * 130 }])), selectedState: automaton.startState, selectedEdge: null, simulation: null }) },
  toggleTheme: () => set(s => ({ dark: !s.dark })),
  undo: () => { const prev = history.pop(); if (!prev) return; future.push(snap(get())); set({ ...prev, simulation: null }) },
  redo: () => { const next = future.pop(); if (!next) return; history.push(snap(get())); set({ ...next, simulation: null }) },
}), { name: 'nfa-studio-project-v1', version: 1, partialize: state => ({ automaton: state.automaton, positions: state.positions, input: state.input, dark: state.dark }) as Store }))
