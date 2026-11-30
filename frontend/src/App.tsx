import { useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent, type PointerEvent as ReactPointerEvent } from 'react'
import { ReactFlow, Background, Handle, Position, BaseEdge, EdgeLabelRenderer, useReactFlow, type Node, type Edge, type NodeProps, type EdgeProps, type Connection, type NodeMouseHandler, type EdgeMouseHandler, type OnNodesChange } from '@xyflow/react'
import { Activity, Bot, Check, ChevronDown, CircleHelp, Download, FileDown, FlaskConical, Gauge, GitBranch, Maximize2, Moon, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Pause, Play, Plus, Redo2, RotateCcw, Sparkles, StepBack, StepForward, Sun, Trash2, Undo2, Upload, Waypoints, X, ZoomIn, ZoomOut } from 'lucide-react'
import { useStudio } from './store'
import { toEngineModel, type Automaton, type Simulation } from './model'
import { randomTestStrings } from './testStrings'
import { ProjectRepository, type ProjectRecord, type ProjectSnapshot, type Viewport } from './projectRepository'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function StateNode({ data, selected }: NodeProps<Node<{ label: string; start: boolean; accepting: boolean; active: boolean }>>) {
  return <div className={`state-node ${data.start ? 'is-start' : ''} ${data.accepting ? 'is-accepting' : ''} ${data.active ? 'is-active' : ''} ${selected ? 'is-selected' : ''}`}>
    <Handle type="target" position={Position.Left} />
    {data.start && <span className="start-mark">START <i>→</i></span>}
    <span>{data.label}</span>
    <Handle type="source" position={Position.Right} />
  </div>
}

function LabeledEdge(props: EdgeProps<Edge<{ label: string; offset: number; active?: boolean; successful?: boolean }>>) {
  const { sourceX, sourceY, targetX, targetY, data } = props
  let path: string, x: number, y: number
  if (props.source === props.target) {
    const height = 68 + Math.abs(data?.offset ?? 0)
    path = `M ${sourceX} ${sourceY} C ${sourceX + 58} ${sourceY - height}, ${targetX - 58} ${targetY - height}, ${targetX} ${targetY}`
    x = (sourceX + targetX) / 2; y = Math.min(sourceY, targetY) - height * 0.57
  } else {
    const dx = targetX - sourceX, dy = targetY - sourceY
    const length = Math.max(1, Math.hypot(dx, dy)), offset = data?.offset ?? 0
    const cx = (sourceX + targetX) / 2 - (dy / length) * offset
    const cy = (sourceY + targetY) / 2 + (dx / length) * offset
    path = `M ${sourceX} ${sourceY} Q ${cx} ${cy} ${targetX} ${targetY}`
    x = (sourceX + 2 * cx + targetX) / 4; y = (sourceY + 2 * cy + targetY) / 4
  }
  return <>
    <BaseEdge id={props.id} path={path} markerEnd={props.markerEnd} style={{ stroke: props.selected ? '#6558c8' : props.data?.active ? '#3b9a83' : props.data?.successful ? '#269978' : '#8993a6', strokeWidth: props.selected || props.data?.active || props.data?.successful ? 2.7 : 1.9, strokeLinecap: 'round' }} />
    <EdgeLabelRenderer><div className={`edge-label nodrag nopan ${props.selected ? 'edge-label-selected' : ''} ${props.data?.active ? 'edge-label-active' : ''} ${props.data?.successful ? 'edge-label-success' : ''}`} style={{ transform: `translate(-50%, -50%) translate(${x}px,${y}px)` }}>{props.data?.label}</div></EdgeLabelRenderer>
  </>
}
const nodeTypes = { nfaState: StateNode }
const edgeTypes = { labeled: LabeledEdge }

function fromEngineModel(data: any, editorTransitions?: any): Automaton {
  const states = (data.states as string[]).map(id => ({ id, accepting: data.accept_states.includes(id) }))
  const derived = Object.entries(data.transitions as Record<string, Record<string, string[]>>).flatMap(([source, row]) => Object.entries(row).flatMap(([symbol, destinations]) => destinations.map(target => ({ id: `import-${crypto.randomUUID()}`, source, target, symbol }))))
  const seen = new Set<string>()
  const metadataValid = Array.isArray(editorTransitions) && editorTransitions.every((edge: any) => {
    if (!edge || typeof edge.id !== 'string' || !edge.id || seen.has(edge.id) || !data.states.includes(edge.source) || !data.states.includes(edge.target) || (edge.symbol !== 'ε' && !data.alphabet.includes(edge.symbol))) return false
    seen.add(edge.id); return true
  })
  const mathKeys = new Set(derived.map(edge => `${edge.source}\0${edge.symbol}\0${edge.target}`))
  const editorKeys = new Set((editorTransitions ?? []).map((edge: any) => `${edge.source}\0${edge.symbol}\0${edge.target}`))
  const transitions = metadataValid && [...mathKeys].every(key => editorKeys.has(key)) ? editorTransitions : derived
  return { version: 1, states, alphabet: data.alphabet, startState: data.start_state, transitions }
}

function layoutByReachability(data: any): Record<string, { x: number; y: number }> {
  const ids = [...data.states].sort((left: string, right: string) => {
    const a = Number(left.match(/\d+$/)?.[0]), b = Number(right.match(/\d+$/)?.[0])
    return Number.isFinite(a) && Number.isFinite(b) ? a - b : left.localeCompare(right)
  })
  const levels = new Map<string, number>([[data.start_state, 0]])
  const queue = [data.start_state]
  while (queue.length) {
    const source = queue.shift()!
    const row = data.transitions[source] ?? {}
    for (const symbol of Object.keys(row).sort()) for (const destination of row[symbol]) {
      if (!levels.has(destination)) { levels.set(destination, (levels.get(source) ?? 0) + 1); queue.push(destination) }
    }
  }
  const lastLevel = Math.max(...levels.values(), 0)
  for (const id of ids) if (!levels.has(id)) levels.set(id, lastLevel + 1)
  const groups = new Map<number, string[]>()
  for (const id of ids) { const level = levels.get(id)!; groups.set(level, [...(groups.get(level) ?? []), id]) }
  const points: Record<string, { x: number; y: number }> = {}
  if (ids.length > 10) {
    const radius = 230
    ids.forEach((id, index) => {
      const angle = -Math.PI / 2 + (2 * Math.PI * index) / ids.length
      points[id] = { x: 360 + Math.cos(angle) * radius, y: 300 + Math.sin(angle) * radius }
    })
    return points
  }
  for (const [level, group] of groups) group.forEach((id, index) => {
    points[id] = { x: 120 + level * 190, y: 180 + (index - (group.length - 1) / 2) * 118 }
  })
  return points
}

type ComputationNode = { id: string; state: string; inputIndex: number; symbol: string; accepted: boolean; dead: boolean; cycle: boolean; reason: string | null; children: ComputationNode[] }
type AiProposal = { automaton: any; explanation: string; source: 'generated' | 'improvement'; verification_passed?: boolean; baseFingerprint: string; stale: boolean; sample_verification?: { tested: number; passed: boolean; mismatch_count: number; mismatches: { input: string; current_accepts: boolean; proposal_accepts: boolean }[]; formal_equivalence_proven: false } }
function buildComputationTree(automaton: Automaton, word: string, maxNodes = 180) {
  const accepting = new Set(automaton.states.filter(state => state.accepting).map(state => state.id))
  let created = 0
  let truncated = false
  const expand = (state: string, inputIndex: number, symbol: string, seen: Set<string>): ComputationNode => {
    const key = `${inputIndex}:${state}`
    const node: ComputationNode = { id: `${key}:${created++}`, state, inputIndex, symbol, accepted: inputIndex === word.length && accepting.has(state), dead: false, cycle: false, reason: null, children: [] }
    if (node.accepted) return node
    const options = automaton.transitions.filter(edge => edge.source === state && (edge.symbol === 'ε' || (inputIndex < word.length && edge.symbol === word[inputIndex])))
    if (!options.length) { node.dead = true; node.reason = inputIndex < word.length ? `no transition on ${word[inputIndex]}` : 'input ended before acceptance'; return node }
    for (const edge of options) {
      if (created >= maxNodes) { truncated = true; break }
      const nextIndex = edge.symbol === 'ε' ? inputIndex : inputIndex + 1
      const nextKey = `${nextIndex}:${edge.target}`
      if (seen.has(nextKey)) {
        node.children.push({ id: `${nextKey}:cycle:${created++}`, state: edge.target, inputIndex: nextIndex, symbol: edge.symbol, accepted: false, dead: false, cycle: true, reason: 'configuration repeats at this input position', children: [] })
        continue
      }
      const branch = new Set(seen); branch.add(nextKey)
      node.children.push(expand(edge.target, nextIndex, edge.symbol, branch))
    }
    return node
  }
  const startKey = `0:${automaton.startState}`
  const root = expand(automaton.startState, 0, 'START', new Set([startKey]))
  return { root, truncated }
}

function TreeBranch({ node, depth = 0 }: { node: ComputationNode; depth?: number }) {
  const stateClass = node.accepted ? 'tree-accepted' : node.dead || node.cycle ? 'tree-dead' : ''
  const symbolText = node.symbol === 'START' ? 'Start' : node.symbol === 'ε' ? 'epsilon' : `read ${node.symbol}`
  const label = node.cycle ? node.reason : node.accepted ? 'accepting leaf' : node.dead ? node.reason : `input ${node.inputIndex}`
  return <div className="tree-branch">
    {node.children.length ? <details className="tree-node">
      <summary className={stateClass}><span className="tree-step">{symbolText}</span><strong>{node.state}</strong><span className="tree-position">{label}</span></summary>
      <div className="tree-children">{node.children.map(child => <TreeBranch key={child.id} node={child} depth={depth + 1} />)}</div>
    </details> : <div className={`tree-leaf ${stateClass}`}><span className="tree-step">{symbolText}</span><strong>{node.state}</strong><span className="tree-position">{label}</span></div>}
  </div>
}

async function api<T>(route: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API}${route}`, { method: body ? 'POST' : 'GET', headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined })
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try { const error = await response.json(); message = typeof error.detail === 'string' ? error.detail : error.detail?.message || message } catch { /* Keep the status message. */ }
    throw new Error(message)
  }
  return response.json()
}

export default function App() {
  const { fitView, zoomIn, zoomOut, screenToFlowPosition, setViewport } = useReactFlow()
  const { automaton, positions, selectedState, selectedEdge, input, simulation, busy, notice, dark, setNotice, addState, removeState, setPosition, setStart, setAccepting, renameState, setAlphabet, beginMove, connect, updateEdge, removeEdge, setTransitionCell, setSelection, setInput, setSimulation, setBusy, load, toggleTheme, undo, redo } = useStudio()
  const [leftOpen, setLeftOpen] = useState(() => window.innerWidth >= 1120)
  const [rightOpen, setRightOpen] = useState(() => window.innerWidth >= 1120)
  const [fullscreen, setFullscreen] = useState(false)
  const [simHeight, setSimHeight] = useState(210)
  const [simTab, setSimTab] = useState<'trace' | 'tree'>('trace')
  const [playbackSpeed, setPlaybackSpeed] = useState(650)
  const [resizing, setResizing] = useState(false)
  const [validation, setValidation] = useState<{ diagnostics: Array<{ code: string; severity: string; message: string }> } | null>(null)
  const [projectName, setProjectName] = useState('Untitled NFA')
  const [projectId, setProjectId] = useState<string | null>(null)
  const [projectRecords, setProjectRecords] = useState<ProjectRecord[]>([])
  const [snapshots, setSnapshots] = useState<ProjectSnapshot[]>([])
  const [snapshotName, setSnapshotName] = useState('')
  const [projectMenuOpen, setProjectMenuOpen] = useState(false)
  const [storageStatus, setStorageStatus] = useState('Opening projects…')
  const [storageReady, setStorageReady] = useState(false)
  const [reportMode, setReportMode] = useState<'quick' | 'academic'>('quick')
  const [viewport, setSavedViewport] = useState<Viewport>({ x: 0, y: 0, zoom: 1 })
  const repository = useRef<ProjectRepository | null>(null)
  const [alphabetText, setAlphabetText] = useState(automaton.alphabet.join(', '))
  const [description, setDescription] = useState('')
  const [proposal, setProposal] = useState<AiProposal | null>(null)
  const [aiExplanation, setAiExplanation] = useState('')
  const [batchText, setBatchText] = useState('')
  const [batchCount, setBatchCount] = useState(20)
  const [batchMaxLength, setBatchMaxLength] = useState(8)
  const [batchSeed, setBatchSeed] = useState('')
  const [batchResults, setBatchResults] = useState<{ input: string; accepted: boolean; final_states: string[] }[]>([])
  const [examples, setExamples] = useState<any[]>([])
  const [examplesOpen, setExamplesOpen] = useState(false)
  const [edgeSymbol, setEdgeSymbol] = useState('')
  const [playing, setPlaying] = useState(false)
  const [connectingFrom, setConnectingFrom] = useState<string | null>(null)
  const [playbackStep, setPlaybackStep] = useState(0)
  const [serviceStatus, setServiceStatus] = useState<'checking' | 'online' | 'offline'>('checking')
  const [cellEditor, setCellEditor] = useState<{ source: string; symbol: string; left: number; top: number } | null>(null)
  const lastPaneClick = useRef(0)
  const fitAfterLoad = useRef(false)
  const canvasRef = useRef<HTMLDivElement | null>(null)
  const resizeStart = useRef<{ y: number; height: number } | null>(null)
  const focusGraph = () => { fitAfterLoad.current = true }
  useEffect(() => {
    if (!fitAfterLoad.current) return
    fitAfterLoad.current = false
    requestAnimationFrame(() => requestAnimationFrame(() => void fitView({ duration: 260, padding: 0.3, minZoom: 0.35, maxZoom: 1.05 })))
  }, [automaton, positions, fitView])
  useEffect(() => {
    let active = true
    const hydrate = async () => {
      const repo = new ProjectRepository()
      repository.current = repo
      let projects = await repo.list()
      if (!projects.length) {
        let recovered: { automaton?: Automaton; positions?: Record<string, { x: number; y: number }> } = {}
        try {
          const saved = localStorage.getItem('nfa-studio-project-v1')
          if (saved) recovered = JSON.parse(saved)?.state ?? {}
        } catch { /* An unreadable legacy project should not prevent a new project. */ }
        const initialAutomaton = recovered.automaton ?? useStudio.getState().automaton
        const initialPositions = recovered.positions ?? useStudio.getState().positions
        const created = await repo.create('Untitled NFA', initialAutomaton, initialPositions, { x: 0, y: 0, zoom: 1 })
        projects = [created]
      }
      if (!active) return
      const current = projects[0]
      useStudio.getState().resetHistory(); useStudio.getState().load(current.automaton, current.positions); useStudio.getState().resetHistory()
      setProjectId(current.id); setProjectName(current.name); setSavedViewport(current.viewport); setSnapshots(current.snapshots ?? [])
      setProjectRecords(projects); setStorageStatus('Saved to this browser'); setStorageReady(true)
      requestAnimationFrame(() => void setViewport(current.viewport, { duration: 0 }))
    }
    hydrate().catch(error => {
      if (!active) return
      setStorageStatus('Browser storage unavailable'); setStorageReady(true)
      setNotice(error instanceof Error ? error.message : 'Could not open browser project storage.')
    })
    return () => { active = false }
  }, [setViewport])
  useEffect(() => {
    if (!storageReady || !projectId || !repository.current) return
    setStorageStatus('Saving…')
    const timer = window.setTimeout(async () => {
      try {
        const existing = await repository.current?.get(projectId)
        if (!existing) return
        const record: ProjectRecord = { ...existing, name: projectName.trim() || 'Untitled NFA', automaton, positions, viewport, snapshots, updatedAt: Date.now() }
        await repository.current?.save(record)
        setProjectRecords(all => all.map(item => item.id === projectId ? record : item).sort((a, b) => b.updatedAt - a.updatedAt))
        setStorageStatus('Saved to this browser')
      } catch (error) {
        setStorageStatus('Save failed')
        setNotice(error instanceof Error ? error.message : 'Could not save this project to browser storage.')
      }
    }, 350)
    return () => window.clearTimeout(timer)
  }, [automaton, positions, projectId, projectName, snapshots, storageReady, viewport])
  useEffect(() => {
    const media = window.matchMedia('(max-width: 1119px)')
    const collapseForTablet = (event: MediaQueryListEvent | MediaQueryList) => {
      if (event.matches) { setLeftOpen(false); setRightOpen(false) }
    }
    collapseForTablet(media)
    media.addEventListener('change', collapseForTablet)
    return () => media.removeEventListener('change', collapseForTablet)
  }, [])
  useEffect(() => {
    const element = canvasRef.current
    if (!element || typeof ResizeObserver === 'undefined') return
    let frame = 0
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => void fitView({ duration: 180, padding: 0.3, minZoom: 0.35, maxZoom: 1.05 }))
    })
    observer.observe(element)
    return () => { observer.disconnect(); cancelAnimationFrame(frame) }
  }, [fitView])
  useEffect(() => { setValidation(null); setBatchResults([]) }, [automaton])
  useEffect(() => {
    const current = JSON.stringify(toEngineModel(automaton))
    setProposal(value => value ? { ...value, stale: value.baseFingerprint !== current } : value)
  }, [automaton])
  useEffect(() => { setAlphabetText(automaton.alphabet.join(', ')) }, [automaton.alphabet])
  useEffect(() => {
    if (!fullscreen) return
    const exitOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setFullscreen(false) }
    window.addEventListener('keydown', exitOnEscape)
    return () => window.removeEventListener('keydown', exitOnEscape)
  }, [fullscreen])
  useEffect(() => {
    let active = true
    const check = () => { api<{ status: string }>('/api/health').then(() => { if (active) setServiceStatus('online') }).catch(() => { if (active) setServiceStatus('offline') }) }
    check()
    const timer = window.setInterval(check, 12000)
    return () => { active = false; window.clearInterval(timer) }
  }, [])
  useEffect(() => {
    if (!playing || !simulation) return
    if (playbackStep >= simulation.trace.length - 1) { setPlaying(false); return }
    const timer = window.setTimeout(() => setPlaybackStep(step => step + 1), playbackSpeed)
    return () => window.clearTimeout(timer)
  }, [playing, simulation, playbackStep, playbackSpeed])
  const activeStates = new Set(simulation?.trace[playbackStep]?.after_epsilon_closure ?? [])
  const computation = useMemo(() => simulation ? buildComputationTree(automaton, input) : null, [simulation, automaton, input])
  const states = useMemo<Node[]>(() => automaton.states.map(state => ({ id: state.id, type: 'nfaState', position: positions[state.id] ?? { x: 200, y: 160 }, data: { label: state.id, start: state.id === automaton.startState, accepting: state.accepting, active: activeStates.has(state.id) } })), [automaton.states, automaton.startState, positions, simulation, playbackStep])
  const edges = useMemo<Edge[]>(() => {
    const groups = new Map<string, typeof automaton.transitions>()
    for (const edge of automaton.transitions) { const key = `${edge.source}\u0000${edge.target}`; groups.set(key, [...(groups.get(key) ?? []), edge]) }
    const offsets = new Map<string, number>()
    for (const group of groups.values()) group.forEach((item, index) => offsets.set(item.id, (index - (group.length - 1) / 2) * 34))
    return automaton.transitions.map(edge => {
    const row = simulation?.trace[playbackStep]
    const moving = Boolean(row && ([...(row.transitions_taken ?? []), ...(row.epsilon_transitions ?? [])].some(move => move.from === edge.source && move.to === edge.target && move.symbol === edge.symbol)))
    const successful = Boolean(simulation?.accepted && simulation.accepting_path?.some(move => move.from === edge.source && move.to === edge.target && move.symbol === edge.symbol))
    return { id: edge.id, source: edge.source, target: edge.target, type: 'labeled', label: edge.symbol, data: { label: edge.symbol, offset: offsets.get(edge.id) ?? 0, active: moving, successful }, animated: moving }
  })}, [automaton.transitions, simulation, playbackStep])
  const nodeChanges: OnNodesChange = changes => { for (const change of changes) if (change.type === 'position' && change.position) setPosition(change.id, change.position) }
  const onConnect = (connection: Connection) => { if (connection.source && connection.target) connect(connection.source, connection.target) }
  const onNodeClick: NodeMouseHandler = (_event, node) => {
    if (connectingFrom) { connect(connectingFrom, node.id); setConnectingFrom(null); return }
    if (connectingFrom === '') { setConnectingFrom(node.id); setNotice(`Choose a destination for ${node.id}.`) ; return }
    setSelection(node.id, null)
  }
  const onEdgeClick: EdgeMouseHandler = (_event, edge) => { setSelection(null, edge.id); setEdgeSymbol(String(edge.label ?? '')) }

  const run = async () => {
    setBusy(true); setNotice(null)
    try { setSimulation(await api<Simulation>('/api/nfa/simulate', { automaton: toEngineModel(automaton), input })); setPlaybackStep(0); setPlaying(true) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Simulation could not run.') }
    finally { setBusy(false) }
  }
  const runBatch = async (inputs: string[]) => {
    if (!inputs.length) { setNotice('Enter at least one test string. Use ε on a line for the empty string.'); return }
    if (inputs.length > 200) { setNotice('Batch testing supports at most 200 strings at a time.'); return }
    setBusy(true); setNotice(null)
    try {
      const result = await api<{ results: typeof batchResults }>('/api/nfa/batch-simulate', { automaton: toEngineModel(automaton), inputs })
      setBatchResults(result.results)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Batch simulation failed.') }
    finally { setBusy(false) }
  }
  const runManualBatch = () => {
    const inputs = batchText.split(/\r?\n/).filter(line => line.trim() !== '').map(line => line.trim() === 'ε' || line.trim().toLowerCase() === 'epsilon' ? '' : line)
    void runBatch(inputs)
  }
  const runRandomBatch = () => {
    const requestedSeed = batchSeed.trim() ? Number(batchSeed) : undefined
    if (requestedSeed !== undefined && !Number.isSafeInteger(requestedSeed)) { setNotice('Seed must be a whole number.'); return }
    const { seed, strings } = randomTestStrings(automaton.alphabet, Math.max(1, Math.min(200, batchCount)), Math.max(0, Math.min(64, batchMaxLength)), requestedSeed)
    setBatchSeed(String(seed))
    void runBatch(strings)
  }
  const restart = () => { setPlaying(false); setPlaybackStep(0) }
  const stepForward = () => { setPlaying(false); setPlaybackStep(step => Math.min(step + 1, Math.max(0, (simulation?.trace.length ?? 1) - 1))) }
  const stepBackward = () => { setPlaying(false); setPlaybackStep(step => Math.max(0, step - 1)) }
  const validateCurrent = async () => {
    setBusy(true)
    try { setValidation(await api('/api/nfa/validate', { automaton: toEngineModel(automaton) })) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Validation could not run.') }
    finally { setBusy(false) }
  }
  const beginResize = (event: ReactPointerEvent<HTMLDivElement>) => {
    event.preventDefault()
    resizeStart.current = { y: event.clientY, height: simHeight }
    setResizing(true)
    event.currentTarget.setPointerCapture(event.pointerId)
  }
  const updateResize = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!resizeStart.current) return
    setSimHeight(Math.max(132, Math.min(window.innerHeight * 0.56, resizeStart.current.height - (event.clientY - resizeStart.current.y))))
  }
  const endResize = () => { resizeStart.current = null; setResizing(false) }
  const generate = async () => {
    if (description.trim().length < 3) { setNotice('Describe the language you want this NFA to recognize.'); return }
    setBusy(true); setNotice(null)
    try { const result = await api<any>('/api/nfa/generate', { description }); setProposal({ automaton: result.automaton, explanation: result.explanation, verification_passed: result.verification_passed, source: 'generated', baseFingerprint: JSON.stringify(toEngineModel(automaton)), stale: false }); setNotice('Generated NFA is ready for review. Your current project was left untouched.') }
    catch (error) { setNotice(error instanceof Error ? error.message : 'NFA generation failed.') }
    finally { setBusy(false) }
  }
  const explainCurrent = async () => {
    setBusy(true); setAiExplanation('')
    try { const result = await api<{ explanation: string }>('/api/nfa/explain', { automaton: toEngineModel(automaton) }); setAiExplanation(result.explanation) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'NFA explanation failed.') }
    finally { setBusy(false) }
  }
  const explainCurrentTrace = async () => {
    setBusy(true); setAiExplanation('')
    try { const result = await api<{ explanation: string }>('/api/nfa/explain-trace', { automaton: toEngineModel(automaton), input }); setAiExplanation(result.explanation) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Trace explanation failed.') }
    finally { setBusy(false) }
  }
  const suggestImprovements = async () => {
    setBusy(true); setProposal(null)
    try { const result = await api<any>('/api/nfa/suggest-improvements', { automaton: toEngineModel(automaton) }); setProposal({ ...result, source: 'improvement', baseFingerprint: JSON.stringify(toEngineModel(automaton)), stale: false }); setNotice('Improvement proposal is ready. Review its bounded sample check before applying.') }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Could not suggest improvements.') }
    finally { setBusy(false) }
  }
  const applyProposal = () => {
    if (!proposal) return
    if (proposal.stale) { setNotice('This proposal was checked against an earlier NFA. Recheck it before applying.'); return }
    focusGraph(); load(fromEngineModel(proposal.automaton), layoutByReachability(proposal.automaton))
    if (proposal.source === 'generated') setProjectName(description.slice(0, 32) || 'Generated NFA')
    setProposal(null); setAiExplanation(''); setNotice('Reviewed NFA proposal applied to the editor.')
  }
  const openProjectRecord = (project: ProjectRecord) => {
    useStudio.getState().resetHistory(); useStudio.getState().load(project.automaton, project.positions); useStudio.getState().resetHistory()
    setProjectId(project.id); setProjectName(project.name); setSnapshots(project.snapshots ?? []); setSavedViewport(project.viewport)
    setProjectMenuOpen(false); setStorageStatus('Saved to this browser')
    requestAnimationFrame(() => void setViewport(project.viewport, { duration: 0 }))
  }
  const createProject = async () => {
    if (!repository.current) return
    try {
      const blank: Automaton = { version: 1, states: [{ id: 'q0', accepting: false }], alphabet: ['0', '1'], startState: 'q0', transitions: [] }
      const project = await repository.current.create('Untitled NFA', blank, { q0: { x: 320, y: 230 } }, { x: 0, y: 0, zoom: 1 })
      const all = await repository.current.list(); setProjectRecords(all); openProjectRecord(project)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not create a project.') }
  }
  const duplicateProject = async () => {
    if (!repository.current || !projectId) return
    try {
      const project = await repository.current.create(`${projectName} copy`, automaton, positions, viewport)
      project.snapshots = structuredClone(snapshots); await repository.current.save(project)
      setProjectRecords(await repository.current.list()); openProjectRecord(project)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not duplicate this project.') }
  }
  const deleteCurrentProject = async () => {
    if (!repository.current || !projectId || projectRecords.length < 2) return
    if (!window.confirm(`Delete “${projectName}” and its snapshots?`)) return
    try {
      await repository.current.delete(projectId)
      const remaining = await repository.current.list(); setProjectRecords(remaining)
      if (remaining[0]) openProjectRecord(remaining[0])
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not delete this project.') }
  }
  const createSnapshot = async () => {
    if (!repository.current || !projectId) return
    try {
      const project = await repository.current.get(projectId)
      if (!project) throw new Error('The active project could not be found.')
      const updated = await repository.current.createSnapshot({ ...project, name: projectName, automaton, positions, viewport }, snapshotName)
      setSnapshots(updated.snapshots); setSnapshotName(''); setProjectRecords(await repository.current.list())
      setNotice('Named snapshot saved.')
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not save snapshot.') }
  }
  const restoreSnapshot = (snapshot: ProjectSnapshot) => {
    useStudio.getState().load(snapshot.automaton, snapshot.positions)
    setSavedViewport(snapshot.viewport); setProjectMenuOpen(false)
    requestAnimationFrame(() => void setViewport(snapshot.viewport, { duration: 0 }))
    setNotice(`Restored snapshot “${snapshot.name}”.`)
  }
  const removeSnapshot = async (snapshotId: string) => {
    if (!repository.current || !projectId) return
    try {
      const project = await repository.current.get(projectId)
      if (!project) return
      const updated = await repository.current.deleteSnapshot(project, snapshotId)
      setSnapshots(updated.snapshots); setProjectRecords(await repository.current.list())
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not delete snapshot.') }
  }
  const recheckProposal = async () => {
    if (!proposal) return
    setBusy(true)
    try {
      const sample_verification = await api<NonNullable<AiProposal['sample_verification']>>('/api/nfa/verify-suggestion', { automaton: toEngineModel(automaton), candidate: proposal.automaton })
      setProposal({ ...proposal, sample_verification, baseFingerprint: JSON.stringify(toEngineModel(automaton)), stale: false })
      setNotice('Proposal was rechecked against the current NFA on bounded samples. This is not a proof of equivalence.')
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Proposal verification failed.') }
    finally { setBusy(false) }
  }
  const exportPdf = async () => {
    setBusy(true); setNotice(null)
    try {
      const response = await fetch(`${API}/api/reports/pdf`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ automaton: toEngineModel(automaton), input, title: `${projectName} — ${reportMode === 'academic' ? 'Academic' : 'Quick'} Report`, report_type: reportMode }) })
      if (!response.ok) {
        let message = `Report generation failed (${response.status})`
        try { const error = await response.json(); message = typeof error.detail === 'string' ? error.detail : error.detail?.message || message } catch { /* Keep the status message. */ }
        throw new Error(message)
      }
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a'); link.href = url; link.download = `${projectName.toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'nfa'}-${reportMode}-report.pdf`; link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      setNotice(`${reportMode === 'academic' ? 'Academic' : 'Quick'} PDF report downloaded.`)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'PDF report generation failed.') }
    finally { setBusy(false) }
  }
  const exportDiagram = async (format: 'svg' | 'png') => {
    setBusy(true); setNotice(null)
    try {
      const response = await fetch(`${API}/api/reports/${format}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ automaton: toEngineModel(automaton) }) })
      if (!response.ok) { const error = await response.json().catch(() => ({})); throw new Error(typeof error.detail === 'string' ? error.detail : `Diagram export failed (${response.status})`) }
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a'); link.href = url; link.download = `${projectName.toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'nfa'}.${format}`; link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      setNotice(`${format.toUpperCase()} diagram exported.`)
    } catch (error) { setNotice(error instanceof Error ? error.message : `Could not export ${format.toUpperCase()}.`) }
    finally { setBusy(false) }
  }
  const loadExamples = async () => {
    if (examples.length) { setExamplesOpen(open => !open); return }
    setBusy(true)
    try { setExamples(await api<any[]>('/api/nfa/examples')); setExamplesOpen(true) }
    catch (error) { setNotice(error instanceof Error ? error.message : 'Could not load examples.') }
    finally { setBusy(false) }
  }
  const chooseExample = async (example: any) => {
    const next = fromEngineModel(example.automaton)
    const layout = layoutByReachability(example.automaton)
    try {
      const project = await repository.current?.create(example.title, next, layout, { x: 0, y: 0, zoom: 1 })
      if (project && repository.current) { setProjectRecords(await repository.current.list()); openProjectRecord(project) }
      else { focusGraph(); load(next, layout); setProjectName(example.title) }
      setInput(example.accepted_examples?.[0] ?? ''); setExamplesOpen(false); setNotice(`Opened ${example.title} as a new editable project.`)
    } catch (error) { setNotice(error instanceof Error ? error.message : 'Could not open this example as a project.') }
  }
  const editCell = (event: MouseEvent<HTMLButtonElement>, source: string, symbol: string) => {
    const rect = event.currentTarget.getBoundingClientRect()
    setCellEditor({ source, symbol, left: Math.max(12, Math.min(rect.left, window.innerWidth - 236)), top: Math.max(70, Math.min(rect.bottom + 6, window.innerHeight - 280)) })
  }
  const exportJson = () => {
    const bundle = { schema_version: 1, name: projectName, automaton: toEngineModel(automaton), editor: { transitions: automaton.transitions }, layout: positions, viewport }
    const url = URL.createObjectURL(new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a'); a.href = url; a.download = `${projectName.toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'nfa'}.json`; a.click(); URL.revokeObjectURL(url)
  }
  const importJson = async (file?: File) => {
    if (!file) return
    try {
      const raw = JSON.parse(await file.text()); const data = raw.automaton ?? raw
      const checked = await api<any>('/api/nfa/validate', { automaton: data })
      const next = fromEngineModel(checked.automaton, raw.editor?.transitions)
      const layout = raw.layout ?? layoutByReachability(checked.automaton)
      const name = raw.name || file.name.replace(/\.json$/i, '')
      const project = await repository.current?.create(name, next, layout, raw.viewport ?? { x: 0, y: 0, zoom: 1 })
      if (project && repository.current) { setProjectRecords(await repository.current.list()); openProjectRecord(project) }
      else { focusGraph(); load(next, layout); setProjectName(name) }
      setNotice('Imported and validated the NFA as a new project.')
    }
    catch (error) { setNotice(error instanceof Error ? error.message : 'That file is not a valid NFA project.') }
  }
  const selected = automaton.states.find(state => state.id === selectedState)
  const edge = automaton.transitions.find(item => item.id === selectedEdge)

  return <div className={`studio ${dark ? 'dark' : ''} ${fullscreen ? 'is-fullscreen' : ''} ${resizing ? 'is-resizing' : ''}`} style={{ '--dock-height': `${simulation ? simHeight : Math.min(simHeight, 88)}px` } as CSSProperties}>
    <header className="topbar">
      <div className="brand"><div className="brand-icon"><Waypoints size={19} /></div><div><strong>NFA Studio</strong><span>Automata workspace</span></div></div>
      <div className="project-title"><span className="live-dot" /><input aria-label="Project name" value={projectName} onChange={event => setProjectName(event.target.value)} /><button className="project-menu-toggle" aria-label="Open project manager" aria-expanded={projectMenuOpen} onClick={() => setProjectMenuOpen(open => !open)}><ChevronDown size={15} /></button></div>
      <div className="top-actions">
        <button className="icon-button" title="Undo" aria-label="Undo" onClick={undo}><Undo2 size={17} /></button><button className="icon-button" title="Redo" aria-label="Redo" onClick={redo}><Redo2 size={17} /></button><span className="toolbar-separator" />
        <button className="icon-button" title={dark ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}>{dark ? <Sun size={17} /> : <Moon size={17} />}</button>
        <button className="button button-quiet" onClick={exportJson}><Download size={15} /> Export</button>
        <select className="report-mode" aria-label="PDF report type" value={reportMode} onChange={event => setReportMode(event.target.value as 'quick' | 'academic')}><option value="quick">Quick</option><option value="academic">Academic</option></select>
        <button className="button button-quiet report-button" onClick={exportPdf} disabled={busy} title="Download a PDF simulation report"><FileDown size={15} /> PDF</button><button className="button button-quiet diagram-export" onClick={() => void exportDiagram('svg')} disabled={busy}>SVG</button><button className="button button-quiet diagram-export" onClick={() => void exportDiagram('png')} disabled={busy}>PNG</button>
        <label className="button button-primary upload-button"><Upload size={15} /> Import<input type="file" accept="application/json,.json" onChange={event => importJson(event.target.files?.[0])} /></label>
      </div>
    </header>
    {projectMenuOpen && <div className="project-menu" role="dialog" aria-label="Projects and snapshots"><div className="project-menu-heading"><strong>Projects</strong><button className="button button-primary" onClick={() => void createProject()}>New project</button></div><p className="storage-note">Stored in this browser only. Clearing browser site data removes these projects.</p><div className="project-list">{projectRecords.map(project => <button key={project.id} className={`project-list-item ${project.id === projectId ? 'current' : ''}`} onClick={() => openProjectRecord(project)}><strong>{project.name}</strong><small>{project.automaton.states.length} states · Updated {new Date(project.updatedAt).toLocaleDateString()}</small></button>)}</div><div className="project-actions"><button className="button button-quiet" onClick={() => void duplicateProject()}>Duplicate current</button><button className="button button-quiet danger-quiet" onClick={() => void deleteCurrentProject()} disabled={projectRecords.length < 2}>Delete current</button></div><div className="snapshot-heading"><strong>Named snapshots</strong><span>{snapshots.length}/20</span></div><div className="snapshot-create"><input aria-label="Snapshot name" value={snapshotName} onChange={event => setSnapshotName(event.target.value)} placeholder="Checkpoint name" maxLength={80} /><button className="button button-quiet" onClick={() => void createSnapshot()} disabled={snapshots.length >= 20}>Save snapshot</button></div><div className="snapshot-list">{[...snapshots].reverse().map(snapshot => <div className="snapshot-item" key={snapshot.id}><button onClick={() => restoreSnapshot(snapshot)}>{snapshot.name}</button><button aria-label={`Delete snapshot ${snapshot.name}`} onClick={() => void removeSnapshot(snapshot.id)}>×</button></div>)}</div></div>}
    <div className="workspace">
      {leftOpen && <aside className="left-rail">
        <div className="rail-heading"><div><span className="eyebrow">STUDIO</span><h2>Workspace</h2></div><button className="icon-button" onClick={() => setLeftOpen(false)} title="Collapse sidebar"><PanelLeftClose size={17} /></button></div>
        <div className="rail-group"><span className="eyebrow">PROJECT</span><button className="nav-item active"><GitBranch size={17} /><span>Graph editor</span><span className="nav-badge">NFA</span></button></div>
        <button className={`nav-item ${examplesOpen ? 'active' : ''}`} onClick={loadExamples}><FlaskConical size={17} /><span>Textbook library</span><ChevronDown className={examplesOpen ? 'chevron-open' : ''} size={14} /></button>
        {examplesOpen && <div className="example-library">{examples.map(example => <button className="example-card" key={example.id} onClick={() => chooseExample(example)}><span className="example-code">{example.id}</span><span className="example-copy"><strong>{example.title}</strong><small>{example.description}</small></span></button>)}</div>}
        <div className="section-divider" />
        <div className="rail-section-title"><span className="eyebrow">AI ASSISTANT</span><Sparkles size={15} /></div>
        <div className="assistant-card"><div className="assistant-icon"><Bot size={17} /></div><strong>AI assistant</strong><p>Generate, explain, or review this NFA. Generated changes stay staged until you apply them.</p><textarea value={description} onChange={event => setDescription(event.target.value)} placeholder="Strings over {0,1} ending in 01…" rows={3} /><button className="button button-primary full" onClick={generate} disabled={busy}><Sparkles size={15} />{busy ? 'Working…' : 'Generate NFA'}</button><div className="ai-actions"><button className="button button-quiet full" onClick={explainCurrent} disabled={busy}>Explain NFA</button><button className="button button-quiet full" onClick={explainCurrentTrace} disabled={busy}>Explain Trace</button><button className="button button-quiet full" onClick={suggestImprovements} disabled={busy}>Suggest Improvements</button></div>{aiExplanation && <div className="ai-explanation"><strong>Explanation</strong><p>{aiExplanation}</p></div>}{proposal && <div className="ai-proposal"><strong>{proposal.source === 'generated' ? 'Generated NFA proposal' : 'Improvement proposal'}</strong><p>{proposal.explanation}</p>{proposal.source === 'generated' ? <p>{proposal.verification_passed ? 'Python structural and sample verification passed.' : 'Generator verification needs review.'} Sample checks are not a proof of language equivalence.</p> : <p>{proposal.sample_verification?.passed ? `Matched the current NFA on ${proposal.sample_verification.tested} bounded sample strings.` : `Found ${proposal.sample_verification?.mismatch_count ?? 0} sample mismatches.`} Formal equivalence has not been proven.</p>}{proposal.stale && <p className="stale-warning">The active NFA changed after this proposal was checked. Recheck before applying.</p>}{proposal.stale && <button className="button button-quiet full" onClick={recheckProposal} disabled={busy}>Recheck against current NFA</button>}<details className="proposal-inspector"><summary>Inspect proposed automaton</summary><pre>{JSON.stringify(proposal.automaton, null, 2)}</pre>{proposal.sample_verification?.mismatches.map(item => <p key={item.input}>Sample difference on <code>{item.input || "ε"}</code>: current {item.current_accepts ? "accepts" : "rejects"}, proposal {item.proposal_accepts ? "accepts" : "rejects"}.</p>)}</details><button className="button button-primary full" onClick={applyProposal} disabled={proposal.stale || busy}>Review and apply proposal</button><button className="button button-quiet full" onClick={() => setProposal(null)}>Dismiss proposal</button></div>}<span className="privacy-note"><span className="live-dot" /> API key stays on the backend</span></div>
        <div className="section-divider" />
        <div className="rail-section-title"><span className="eyebrow">CANVAS TOOLS</span></div>
        <button className="nav-item" onClick={() => addState({ x: 400 + Math.random() * 150, y: 190 + Math.random() * 130 })}><Plus size={17} /><span>Add state</span><kbd>N</kbd></button>
        <button className={`nav-item ${connectingFrom !== null ? 'active' : ''}`} onClick={() => { setConnectingFrom(connectingFrom === null ? '' : null); setNotice(connectingFrom === null ? 'Click a source state, then a destination state. Click the same state twice for a self-loop.' : null) }}><GitBranch size={17} /><span>{connectingFrom === null ? 'Click to connect' : connectingFrom === '' ? 'Choose source…' : `From ${connectingFrom}…`}</span></button>
        <div className="rail-footer"><div className="connection-status"><span className={`live-dot ${serviceStatus}`} /><div><strong>{serviceStatus === 'online' ? 'Python engine online' : serviceStatus === 'checking' ? 'Connecting…' : 'Engine offline'}</strong><small>Validation & simulation service</small></div></div><button className="icon-button" title="About NFA Studio" onClick={() => setNotice('NFA Studio uses the repository’s Python engine for all validation and simulation.')}><CircleHelp size={17} /></button></div>
      </aside>}
      <main className="main-area">
        <div className="canvas-toolbar">
          {!leftOpen && <button className="icon-button" onClick={() => setLeftOpen(true)} title="Open sidebar" aria-label="Open sidebar"><PanelLeftOpen size={17} /></button>}
          <div className="canvas-title"><h1>Graph editor</h1><span className={`status-pill ${storageStatus.includes('unavailable') || storageStatus.includes('failed') ? 'storage-error' : ''}`}><span className={`live-dot ${storageStatus.includes('unavailable') || storageStatus.includes('failed') ? 'offline' : 'local'}`} />{storageStatus}</span></div>
          <div className="canvas-tools"><button className="icon-button" title="Zoom out" aria-label="Zoom out" onClick={() => zoomOut({ duration: 120 })}><ZoomOut size={16} /></button><button className="icon-button" title="Zoom in" aria-label="Zoom in" onClick={() => zoomIn({ duration: 120 })}><ZoomIn size={16} /></button><button className="icon-button" title="Fit graph" aria-label="Fit graph" onClick={() => void fitView({ duration: 250, padding: 0.3, minZoom: 0.35, maxZoom: 1.05 })}><Gauge size={17} /></button><button className="icon-button" title={fullscreen ? 'Exit full screen' : 'Full screen'} aria-label="Toggle full screen" onClick={() => setFullscreen(!fullscreen)}><Maximize2 size={16} /></button><button className="icon-button" title="Simulation settings" onClick={() => { setSimulation(null); setPlaying(false); setPlaybackStep(0) }}><RotateCcw size={16} /></button>{!rightOpen && <button className="icon-button" title="Open inspector" aria-label="Open inspector" onClick={() => setRightOpen(true)}><PanelRightOpen size={17} /></button>}</div>
        </div>
        <div ref={canvasRef} className="canvas-wrap" onKeyDown={event => { if (event.key.toLowerCase() === 'n' && !(event.target instanceof HTMLInputElement)) addState({ x: 430, y: 240 }); if ((event.key === 'Delete' || event.key === 'Backspace') && selectedState) removeState(selectedState); if ((event.key === 'Delete' || event.key === 'Backspace') && selectedEdge) removeEdge(selectedEdge) }} tabIndex={0}>
          <ReactFlow nodes={states} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} onNodesChange={nodeChanges} onNodeDragStart={beginMove} onMoveEnd={(_event, nextViewport) => setSavedViewport(nextViewport)} onConnect={onConnect} onNodeClick={onNodeClick} onEdgeClick={onEdgeClick} onPaneClick={event => { const now = Date.now(); if (now - lastPaneClick.current < 320) { addState(screenToFlowPosition({ x: event.clientX, y: event.clientY })); lastPaneClick.current = 0 } else lastPaneClick.current = now; setSelection(null, null) }} fitView fitViewOptions={{ padding: 0.3, minZoom: 0.35, maxZoom: 1.05 }} minZoom={0.2} maxZoom={2} defaultEdgeOptions={{ type: 'labeled' }} deleteKeyCode={['Backspace', 'Delete']}>
            <Background color={dark ? '#303247' : '#e7e8f1'} gap={22} size={1} />
          </ReactFlow>
          <div className="canvas-hint"><span className="hint-dot" />Double click to add a state <span>·</span> Drag between handles to connect</div>
          {!rightOpen && <button className="reopen-panel" onClick={() => setRightOpen(true)}>Open properties <PanelRightClose size={15} /></button>}
        </div>
        <div className="dock-resize" role="separator" aria-label="Resize simulation panel" aria-orientation="horizontal" onPointerDown={beginResize} onPointerMove={updateResize} onPointerUp={endResize} onPointerCancel={endResize}><span /></div>
        <section className={`simulation-dock ${simulation ? 'has-results' : ''}`}>
          <div className="sim-head"><div className="sim-label"><div className="sim-icon"><Activity size={17} /></div><div><strong>Simulation</strong><small>{simulation ? `${simulation.trace.length - 1} input steps` : 'Run an input string through the Python engine'}</small></div></div>
            <div className="sim-controls"><span className="input-prefix">INPUT</span><input value={input} onChange={event => setInput(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') run() }} placeholder="Enter a string…" aria-label="Simulation input" /><button className="button button-primary run-button" disabled={busy} onClick={run}><Play size={14} fill="currentColor" />{busy ? 'Running…' : 'Run'}</button></div>
            <button className="text-button" onClick={() => setSimulation(null)}>Clear</button>
          </div>
          <details className="batch-panel"><summary>Batch and random string testing</summary><div className="batch-editor"><label>One string per line<textarea value={batchText} onChange={event => setBatchText(event.target.value)} placeholder={'01\n001\nε'} rows={3} /></label><button className="button button-quiet" onClick={runManualBatch} disabled={busy}>Test entered strings</button><div className="random-controls"><label>Count<input type="number" min="1" max="200" value={batchCount} onChange={event => setBatchCount(Number(event.target.value))} /></label><label>Max length<input type="number" min="0" max="64" value={batchMaxLength} onChange={event => setBatchMaxLength(Number(event.target.value))} /></label><label>Seed<input type="number" value={batchSeed} onChange={event => setBatchSeed(event.target.value)} placeholder="optional" /></label><button className="button button-secondary" onClick={runRandomBatch} disabled={busy}>Generate and test</button></div>{batchResults.length > 0 && <div className="batch-results"><strong>{batchResults.filter(result => result.accepted).length} accepted · {batchResults.filter(result => !result.accepted).length} rejected</strong>{batchResults.map((result, index) => <span key={`${result.input}-${index}`} className={result.accepted ? 'accepted' : 'rejected'}><code>{result.input || 'ε'}</code>{result.accepted ? 'Accepted' : 'Rejected'}</span>)}</div>}</div></details>
          {simulation && <><div className="playback-row"><div className="playback-controls"><button className="icon-button" onClick={restart} title="Restart" aria-label="Restart"><RotateCcw size={15} /></button><button className="icon-button" onClick={stepBackward} title="Previous step" aria-label="Previous step"><StepBack size={15} /></button><button className="icon-button playback-primary" onClick={() => setPlaying(!playing)} title={playing ? 'Pause' : 'Play'} aria-label={playing ? 'Pause' : 'Play'}>{playing ? <Pause size={15} /> : <Play size={14} fill="currentColor" />}</button><button className="icon-button" onClick={stepForward} title="Next step" aria-label="Next step"><StepForward size={15} /></button><label className="speed-control">Speed <input type="range" min="180" max="1200" step="60" value={1380 - playbackSpeed} onChange={event => setPlaybackSpeed(1380 - Number(event.target.value))} /></label><span className={`verdict ${simulation.accepted ? 'accepted' : 'rejected'}`}>{simulation.accepted ? <Check size={14} /> : <X size={14} />}{simulation.accepted ? 'Accepted' : 'Rejected'}</span><span className="step-counter">Step {playbackStep}/{Math.max(0, simulation.trace.length - 1)}</span></div></div><div className="sim-tabs"><button className={simTab === 'trace' ? 'selected' : ''} onClick={() => setSimTab('trace')}>Execution trace</button><button className={simTab === 'tree' ? 'selected' : ''} onClick={() => setSimTab('tree')}>Computation tree</button></div><div className="sim-detail-scroll">{simTab === 'trace' ? <><div className="trace-steps"><div className="trace-start">{automaton.startState}</div>{simulation.trace.slice(1).map(step => <button className={`trace-step ${playbackStep === step.step ? 'trace-current' : ''}`} key={step.step} onClick={() => { setPlaying(false); setPlaybackStep(step.step) }}><span className="trace-symbol">{step.symbol}</span><span className="trace-state">{`{${step.after_epsilon_closure.join(', ') || '∅'}}`}</span></button>)}</div><table className="trace-table"><thead><tr><th>Step</th><th>Read</th><th>States before</th><th>After symbol</th><th>After ε closure</th></tr></thead><tbody>{simulation.trace.map(step => <tr key={step.step} className={playbackStep === step.step ? 'current' : ''} onClick={() => { setPlaying(false); setPlaybackStep(step.step) }}><td>{step.step}</td><td>{step.symbol || '—'}</td><td>{`{${step.before_epsilon_closure.join(', ') || '∅'}}`}</td><td>{`{${step.after_consuming.join(', ') || '∅'}}`}</td><td>{`{${step.after_epsilon_closure.join(', ') || '∅'}}`}</td></tr>)}</tbody></table><div className="trace-move-details">{simulation.trace.map(step => <details key={`moves-${step.step}`}><summary>Step {step.step} transition details</summary><p>Transitions taken: {(step.transitions_taken ?? []).map(move => `${move.from} —${move.symbol}→ ${move.to}`).join(", ") || "none"}</p><p>Epsilon moves: {(step.epsilon_transitions ?? []).map(move => `${move.from} —ε→ ${move.to}`).join(", ") || "none"}</p></details>)}</div></> : computation && <div className="computation-tree"><TreeBranch node={computation.root} />{computation.truncated && <p className="tree-truncated">Tree shortened after 180 configurations.</p>}</div>}</div></>}
        </section>
      </main>
      {rightOpen && <aside className="right-rail">
        <div className="properties-heading"><div><span className="eyebrow">INSPECTOR</span><h2>Properties</h2></div><button className="icon-button" onClick={() => setRightOpen(false)} title="Collapse properties"><PanelRightClose size={17} /></button></div>
        {selected && <div className="property-content"><div className="selected-card"><div className="state-glyph">{selected.accepting ? <span className="double-ring" /> : <span className="single-ring" />}</div><div><strong>{selected.id}</strong><small>{selected.id === automaton.startState ? 'Start state' : 'State'}</small></div><button className="icon-button danger-quiet" onClick={() => removeState(selected.id)} title="Delete state"><Trash2 size={16} /></button></div>
          <label className="field-label">State name <input aria-label="State name" defaultValue={selected.id} key={selected.id} maxLength={64} onBlur={event => renameState(selected.id, event.target.value)} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur() }} /></label>
          <label className="toggle-row"><div><strong>Initial state</strong><small>Start processing here</small></div><input type="radio" name="initialState" checked={selected.id === automaton.startState} onChange={() => setStart(selected.id)} /></label>
          <label className="toggle-row"><div><strong>Accepting state</strong><small>Accept if input ends here</small></div><input type="checkbox" checked={selected.accepting} onChange={event => setAccepting(selected.id, event.target.checked)} /></label>
          <div className="property-section"><div className="section-label"><span className="eyebrow">ALPHABET</span><span>{automaton.alphabet.length} symbols</span></div><label className="field-label">Symbols, comma separated <input aria-label="Alphabet symbols" value={alphabetText} onChange={event => setAlphabetText(event.target.value)} onBlur={() => setAlphabet(alphabetText.split(','))} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur() }} placeholder="0, 1" /></label><div className="symbol-list">{automaton.alphabet.map(symbol => <span className="symbol-chip" key={symbol}>{symbol}</span>)}<span className="symbol-chip epsilon-chip">ε</span></div><p className="helper-text">Each input symbol is one character. Removing a symbol also removes its transitions.</p></div>
        </div>}
        {edge && <div className="property-content"><div className="selected-card"><div className="edge-glyph"><GitBranch size={18} /></div><div><strong>Transition</strong><small>{edge.source} → {edge.target}</small></div><button className="icon-button danger-quiet" onClick={() => removeEdge(edge.id)} title="Delete transition"><Trash2 size={16} /></button></div><label className="field-label">Input symbol <input value={edgeSymbol} maxLength={8} onChange={event => setEdgeSymbol(event.target.value)} onBlur={() => updateEdge(edge.id, edgeSymbol)} onKeyDown={event => { if (event.key === 'Enter') updateEdge(edge.id, edgeSymbol) }} placeholder="0, 1, or ε" /></label><p className="helper-text">Use ε to move without consuming input. Multiple transitions between the same states remain separate.</p></div>}
        {!selected && !edge && <div className="empty-inspector"><div className="empty-orbit"><Waypoints size={21} /></div><strong>Select a state or transition</strong><p>Inspect state properties, update transitions, and see the live transition table here.</p></div>}
        <div className="table-section"><div className="table-header"><div><span className="eyebrow">DELTA</span><h3>Transition table</h3></div><span className="count-badge">{automaton.transitions.length}</span></div>
          <div className="matrix-scroll"><table className="delta-table"><thead><tr><th>State</th>{[...automaton.alphabet, 'ε'].map(symbol => <th key={symbol}>{symbol}</th>)}</tr></thead><tbody>{automaton.states.map(state => <tr key={state.id}><th>{state.id === automaton.startState ? '→ ' : ''}{state.accepting ? '* ' : ''}{state.id}</th>{[...automaton.alphabet, 'ε'].map(symbol => { const targets = [...new Set(automaton.transitions.filter(item => item.source === state.id && item.symbol === symbol).map(item => item.target))]; return <td key={symbol}><button className={`delta-cell-value ${targets.length ? 'has-targets' : ''}`} aria-label={`Edit transitions from ${state.id} on ${symbol}`} onClick={event => editCell(event, state.id, symbol)}>{targets.length ? targets.map(target => <span className="target-chip" key={target}>{target}</span>) : <span className="no-target">—</span>}</button></td> })}</tr>)}</tbody></table></div>
          {automaton.transitions.length === 0 && <p className="no-transitions">Connect state handles or edit an empty cell to add transitions.</p>}
        </div>
        <div className="validation-section"><div className="section-label"><span className="eyebrow">VALIDATION</span><button className="text-button" onClick={validateCurrent} disabled={busy}>Check automaton</button></div>{validation ? <div className={`validation-result ${validation.diagnostics.length ? 'has-diagnostics' : 'is-valid'}`}>{validation.diagnostics.length ? validation.diagnostics.map((item, index) => <p key={`${item.code}-${index}`}><strong>{item.severity}</strong> {item.message}</p>) : <p><Check size={14} /> NFA definition is valid.</p>}</div> : <p className="helper-text">Check for unreachable states and structural issues.</p>}</div>
        <div className="right-footer"><span className={`live-dot ${serviceStatus}`} /><span>Python API {serviceStatus}</span><span className="footer-spacer" /><span>{automaton.states.length} states</span></div>
      </aside>}
    </div>
    {cellEditor && <div className="cell-editor-backdrop" onClick={() => setCellEditor(null)}><section className="cell-editor" style={{ left: cellEditor.left, top: cellEditor.top }} onClick={event => event.stopPropagation()} role="dialog" aria-label={`Edit δ(${cellEditor.source}, ${cellEditor.symbol})`}><div className="cell-editor-heading"><div><span className="eyebrow">EDIT TRANSITION CELL</span><strong>δ({cellEditor.source}, {cellEditor.symbol})</strong></div><button className="icon-button" onClick={() => setCellEditor(null)} aria-label="Close editor">×</button></div><div className="cell-target-options">{automaton.states.map(target => { const cellTargets = automaton.transitions.filter(item => item.source === cellEditor.source && item.symbol === cellEditor.symbol).map(item => item.target); const checked = cellTargets.includes(target.id); return <label key={target.id}><span className="target-dot" />{target.id}<input type="checkbox" checked={checked} onChange={() => setTransitionCell(cellEditor.source, cellEditor.symbol, checked ? cellTargets.filter(id => id !== target.id) : [...cellTargets, target.id])} /></label> })}</div><div className="cell-editor-foot"><span>Changes update the graph immediately</span><button className="button button-primary" onClick={() => setCellEditor(null)}>Done</button></div></section></div>}
    {notice && <div className="toast"><span>{notice}</span><button onClick={() => setNotice(null)}>×</button></div>}
    <footer className="app-footer"><span>NFA Studio <i>·</i> Explore nondeterminism, one path at a time</span><span>Python API <strong className={`service-text ${serviceStatus}`}>{serviceStatus}</strong><code>/api</code></span></footer>
  </div>
}
