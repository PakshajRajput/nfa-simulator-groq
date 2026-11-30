import { beforeEach, describe, expect, it } from 'vitest'
import { toEngineModel } from './model'
import { useStudio } from './store'

const blank = () => ({
  version: 1 as const,
  states: [{ id: 'q0', accepting: false }, { id: 'q1', accepting: true }],
  alphabet: ['a', 'b'], startState: 'q0', transitions: [],
})

describe('canonical NFA editor model', () => {
  beforeEach(() => {
    localStorage.clear()
    useStudio.getState().load(blank(), { q0: { x: 0, y: 0 }, q1: { x: 100, y: 0 } })
  })

  it('keeps layout changes separate from the mathematical automaton', () => {
    const before = structuredClone(useStudio.getState().automaton)
    useStudio.getState().setPosition('q0', { x: 42, y: 17 })
    expect(useStudio.getState().positions.q0).toEqual({ x: 42, y: 17 })
    expect(useStudio.getState().automaton).toEqual(before)
  })

  it('assigns unique IDs to parallel edges and derives their set-valued transition', () => {
    useStudio.getState().connect('q0', 'q1')
    useStudio.getState().connect('q0', 'q1')
    const model = useStudio.getState().automaton
    expect(new Set(model.transitions.map(edge => edge.id)).size).toBe(2)
    expect(toEngineModel(model).transitions.q0.a).toEqual(['q1'])
  })

  it('updates graph transition records from a table cell and supports undo/redo', () => {
    const store = useStudio.getState()
    store.setTransitionCell('q0', 'ε', ['q1'])
    expect(useStudio.getState().automaton.transitions).toEqual([
      expect.objectContaining({ source: 'q0', target: 'q1', symbol: 'ε' }),
    ])
    useStudio.getState().undo()
    expect(useStudio.getState().automaton.transitions).toHaveLength(0)
    useStudio.getState().redo()
    expect(useStudio.getState().automaton.transitions[0].symbol).toBe('ε')
  })

  it('preserves the start state and accepting states in the Python wire model', () => {
    const wire = toEngineModel(useStudio.getState().automaton)
    expect(wire.start_state).toBe('q0')
    expect(wire.accept_states).toEqual(['q1'])
  })
})
