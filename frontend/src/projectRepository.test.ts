import { describe, expect, it } from 'vitest'
import { ProjectRepository, type ProjectBackend, type ProjectRecord } from './projectRepository'
import type { Automaton } from './model'

class MemoryBackend implements ProjectBackend {
  projects = new Map<string, ProjectRecord>()
  async list() { return [...this.projects.values()] }
  async get(id: string) { return this.projects.get(id) }
  async put(project: ProjectRecord) { this.projects.set(project.id, structuredClone(project)) }
  async delete(id: string) { this.projects.delete(id) }
}

const model: Automaton = { version: 1, states: [{ id: 's', accepting: true }], alphabet: ['a'], startState: 's', transitions: [] }

describe('IndexedDB project repository behavior', () => {
  it('creates, duplicates, renames through save, and deletes projects', async () => {
    const repo = new ProjectRepository(new MemoryBackend())
    const first = await repo.create('First', model, { s: { x: 1, y: 2 } }, { x: 0, y: 0, zoom: 1 })
    const duplicate = await repo.duplicate(first)
    expect(duplicate.id).not.toBe(first.id)
    expect(duplicate.name).toBe('First copy')
    await repo.save({ ...duplicate, name: 'Renamed' })
    expect((await repo.list()).map(project => project.name)).toContain('Renamed')
    await repo.delete(first.id)
    expect(await repo.get(first.id)).toBeUndefined()
  })

  it('caps named snapshots at the newest twenty and restores layout data', async () => {
    const repo = new ProjectRepository(new MemoryBackend())
    let project = await repo.create('History', model, { s: { x: 12, y: 34 } }, { x: 5, y: 6, zoom: 1.2 })
    for (let index = 0; index < 22; index++) project = await repo.createSnapshot(project, `Snapshot ${index}`)
    expect(project.snapshots).toHaveLength(20)
    expect(project.snapshots[0].name).toBe('Snapshot 2')
    expect(project.snapshots.at(-1)?.positions.s).toEqual({ x: 12, y: 34 })
    expect(project.snapshots.at(-1)?.viewport).toEqual({ x: 5, y: 6, zoom: 1.2 })
  })
})
