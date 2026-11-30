import type { Automaton, Point } from './model'

export type Viewport = { x: number; y: number; zoom: number }
export type ProjectSnapshot = { id: string; name: string; automaton: Automaton; positions: Record<string, Point>; viewport: Viewport; createdAt: number }
export type ProjectRecord = { id: string; name: string; automaton: Automaton; positions: Record<string, Point>; viewport: Viewport; snapshots: ProjectSnapshot[]; createdAt: number; updatedAt: number }

export interface ProjectBackend {
  list(): Promise<ProjectRecord[]>
  get(id: string): Promise<ProjectRecord | undefined>
  put(project: ProjectRecord): Promise<void>
  delete(id: string): Promise<void>
}

class IndexedDbBackend implements ProjectBackend {
  private database: Promise<IDBDatabase>

  constructor(factory: IDBFactory = indexedDB) {
    this.database = new Promise((resolve, reject) => {
      const request = factory.open('nfa-studio-projects', 1)
      request.onupgradeneeded = () => request.result.createObjectStore('projects', { keyPath: 'id' })
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error ?? new Error('Could not open browser project storage.'))
      request.onblocked = () => reject(new Error('Project storage upgrade is blocked by another tab.'))
    })
  }

  async list() {
    const db = await this.database
    return new Promise<ProjectRecord[]>((resolve, reject) => {
      const request = db.transaction('projects', 'readonly').objectStore('projects').getAll()
      request.onsuccess = () => resolve(request.result as ProjectRecord[])
      request.onerror = () => reject(request.error ?? new Error('Could not read browser projects.'))
    })
  }

  async get(id: string) {
    const db = await this.database
    return new Promise<ProjectRecord | undefined>((resolve, reject) => {
      const request = db.transaction('projects', 'readonly').objectStore('projects').get(id)
      request.onsuccess = () => resolve(request.result as ProjectRecord | undefined)
      request.onerror = () => reject(request.error ?? new Error('Could not read this project.'))
    })
  }

  async put(project: ProjectRecord) {
    const db = await this.database
    return new Promise<void>((resolve, reject) => {
      const transaction = db.transaction('projects', 'readwrite')
      transaction.objectStore('projects').put(project)
      transaction.oncomplete = () => resolve()
      transaction.onerror = () => reject(transaction.error ?? new Error('Could not save this project.'))
      transaction.onabort = () => reject(transaction.error ?? new Error('Project save was aborted.'))
    })
  }

  async delete(id: string) {
    const db = await this.database
    return new Promise<void>((resolve, reject) => {
      const transaction = db.transaction('projects', 'readwrite')
      transaction.objectStore('projects').delete(id)
      transaction.oncomplete = () => resolve()
      transaction.onerror = () => reject(transaction.error ?? new Error('Could not delete this project.'))
      transaction.onabort = () => reject(transaction.error ?? new Error('Project deletion was aborted.'))
    })
  }
}

function id() {
  return globalThis.crypto?.randomUUID?.() ?? `project-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
}

export class ProjectRepository {
  constructor(private readonly backend: ProjectBackend = new IndexedDbBackend()) {}

  async list() { return (await this.backend.list()).sort((a, b) => b.updatedAt - a.updatedAt) }
  get(projectId: string) { return this.backend.get(projectId) }

  async create(name: string, automaton: Automaton, positions: Record<string, Point>, viewport: Viewport): Promise<ProjectRecord> {
    const now = Date.now()
    const project = { id: id(), name: name.trim() || 'Untitled NFA', automaton: structuredClone(automaton), positions: structuredClone(positions), viewport, snapshots: [], createdAt: now, updatedAt: now }
    await this.backend.put(project)
    return project
  }

  async save(project: ProjectRecord) {
    await this.backend.put({ ...project, updatedAt: Date.now() })
  }

  async duplicate(project: ProjectRecord): Promise<ProjectRecord> {
    return this.create(`${project.name} copy`, project.automaton, project.positions, project.viewport)
  }

  delete(projectId: string) { return this.backend.delete(projectId) }

  async createSnapshot(project: ProjectRecord, name: string): Promise<ProjectRecord> {
    const snapshot: ProjectSnapshot = { id: id(), name: name.trim() || `Snapshot ${new Date().toLocaleString()}`, automaton: structuredClone(project.automaton), positions: structuredClone(project.positions), viewport: { ...project.viewport }, createdAt: Date.now() }
    const snapshots = [...project.snapshots, snapshot].slice(-20)
    const updated = { ...project, snapshots, updatedAt: Date.now() }
    await this.backend.put(updated)
    return updated
  }

  async deleteSnapshot(project: ProjectRecord, snapshotId: string): Promise<ProjectRecord> {
    const updated = { ...project, snapshots: project.snapshots.filter(snapshot => snapshot.id !== snapshotId), updatedAt: Date.now() }
    await this.backend.put(updated)
    return updated
  }
}
