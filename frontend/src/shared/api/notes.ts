import type { NoteFolder, NoteItem } from '@/entities/domain'
import { ApiError } from '@/shared/api/client'
import { getCurrentUser } from '@/shared/api/auth'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'

interface LocalNoteStore {
  folders: NoteFolder[]
  notes: NoteItem[]
}

const LOCAL_NOTES_KEY = 'dt-events-local-notes-v1'
const localMemoryStores = new Map<string, LocalNoteStore>()

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isNoteFolder(value: unknown): value is NoteFolder {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    (value.eventId === null || typeof value.eventId === 'string') &&
    (value.eventSlug === null || typeof value.eventSlug === 'string') &&
    typeof value.name === 'string' &&
    typeof value.createdAt === 'string' &&
    typeof value.noteCount === 'number' &&
    (value.position === undefined || typeof value.position === 'number')
  )
}

function isNoteItem(value: unknown): value is NoteItem {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.folderId === 'string' &&
    typeof value.title === 'string' &&
    typeof value.body === 'string' &&
    typeof value.updatedAt === 'string' &&
    (value.position === undefined || typeof value.position === 'number')
  )
}

function isLocalNoteStore(value: unknown): value is LocalNoteStore {
  return (
    isRecord(value) &&
    Array.isArray(value.folders) &&
    value.folders.every(isNoteFolder) &&
    Array.isArray(value.notes) &&
    value.notes.every(isNoteItem)
  )
}

async function localOwnerId(): Promise<string> {
  const user = await getCurrentUser()
  return user?.id ?? 'anonymous'
}

function localStorageKey(ownerId: string): string {
  return `${LOCAL_NOTES_KEY}:${encodeURIComponent(ownerId)}`
}

function getBrowserStorage(): Storage | null {
  if (typeof window === 'undefined') return null
  try {
    return window.localStorage
  } catch {
    throw new ApiError(
      0,
      'LOCAL_NOTES_UNAVAILABLE',
      'Local note storage is unavailable in this browser.',
    )
  }
}

function readLocalNotes(ownerId: string): LocalNoteStore {
  const storage = getBrowserStorage()
  if (!storage) {
    return localMemoryStores.get(ownerId) ?? { folders: [], notes: [] }
  }

  let raw: string | null
  try {
    raw = storage.getItem(localStorageKey(ownerId))
  } catch {
    throw new ApiError(
      0,
      'LOCAL_NOTES_UNAVAILABLE',
      'Local note storage is unavailable in this browser.',
    )
  }
  if (raw === null) return { folders: [], notes: [] }

  let value: unknown
  try {
    value = JSON.parse(raw)
  } catch {
    throw new ApiError(
      500,
      'LOCAL_NOTES_CORRUPT',
      'Saved notes could not be read. Clear this browser’s local notes and try again.',
    )
  }
  if (!isLocalNoteStore(value)) {
    throw new ApiError(
      500,
      'LOCAL_NOTES_INVALID',
      'Saved notes have an invalid format and cannot be loaded.',
    )
  }
  return value
}

function writeLocalNotes(ownerId: string, store: LocalNoteStore): void {
  const storage = getBrowserStorage()
  if (!storage) {
    localMemoryStores.set(ownerId, store)
    return
  }

  try {
    storage.setItem(localStorageKey(ownerId), JSON.stringify(store))
  } catch {
    throw new ApiError(
      0,
      'LOCAL_NOTES_UNAVAILABLE',
      'Notes could not be saved in this browser.',
    )
  }
  localMemoryStores.set(ownerId, store)
}

function newLocalId(prefix: string): string {
  const id = globalThis.crypto?.randomUUID?.() ??
    `${Date.now()}-${Math.random().toString(36).slice(2)}`
  return `${prefix}-${id}`
}

export async function listNoteFolders(): Promise<NoteFolder[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    return db.noteFolders.map((folder, index) => ({
      ...folder,
      position: folder.position ?? index,
      noteCount: db.notes.filter((n) => n.folderId === folder.id).length,
    }))
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  return store.folders.map((folder, index) => ({
    ...folder,
    position: folder.position ?? index,
    noteCount: store.notes.filter((note) => note.folderId === folder.id).length,
  }))
}

export async function createNoteFolder(name: string): Promise<NoteFolder> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const folder: NoteFolder = {
      id: `folder-${Date.now()}`,
      eventId: null,
      eventSlug: null,
      name: name.trim(),
      createdAt: new Date().toISOString(),
      noteCount: 0,
      position: db.noteFolders.length,
    }
    db.noteFolders = [...db.noteFolders, folder]
    writeMockDb(db)
    return folder
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  const folder: NoteFolder = {
    id: newLocalId('folder'),
    eventId: null,
    eventSlug: null,
    name: name.trim(),
    createdAt: new Date().toISOString(),
    noteCount: 0,
    position: store.folders.length,
  }
  store.folders = [...store.folders, folder]
  writeLocalNotes(ownerId, store)
  return folder
}

export async function reorderNoteFolders(
  orderedIds: string[],
): Promise<NoteFolder[]> {
  if (USE_MOCK_API) {
    const db = readMockDb()
    const byId = new Map(db.noteFolders.map((f) => [f.id, f]))
    const reordered: NoteFolder[] = []

    orderedIds.forEach((id, idx) => {
      const folder = byId.get(id)
      if (folder) {
        reordered.push({ ...folder, position: idx })
        byId.delete(id)
      }
    })
    for (const remaining of byId.values()) {
      reordered.push({ ...remaining, position: reordered.length })
    }

    db.noteFolders = reordered
    writeMockDb(db)
    return reordered.map((folder) => ({
      ...folder,
      noteCount: db.notes.filter((n) => n.folderId === folder.id).length,
    }))
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  const byId = new Map(store.folders.map((folder) => [folder.id, folder]))
  const reordered: NoteFolder[] = []
  for (const id of orderedIds) {
    const folder = byId.get(id)
    if (!folder) continue
    reordered.push({ ...folder, position: reordered.length })
    byId.delete(id)
  }
  for (const folder of byId.values()) {
    reordered.push({ ...folder, position: reordered.length })
  }
  store.folders = reordered
  writeLocalNotes(ownerId, store)
  return reordered.map((folder) => ({
    ...folder,
    noteCount: store.notes.filter((note) => note.folderId === folder.id).length,
  }))
}

export async function getFolderWithNotes(
  folderId: string,
): Promise<{ folder: NoteFolder; notes: NoteItem[] }> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const folder = db.noteFolders.find((f) => f.id === folderId)
    if (!folder) {
      throw new ApiError(404, 'FOLDER_NOT_FOUND', 'Note folder not found.')
    }
    const notes = db.notes
      .filter((n) => n.folderId === folder.id)
      .sort((a, b) => {
        if (a.position !== undefined && b.position !== undefined) {
          return a.position - b.position
        }
        return new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime()
      })
    return {
      folder: { ...folder, noteCount: notes.length },
      notes,
    }
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  const folder = store.folders.find((item) => item.id === folderId)
  if (!folder) {
    throw new ApiError(404, 'FOLDER_NOT_FOUND', 'Note folder not found.')
  }
  const notes = store.notes
    .filter((note) => note.folderId === folder.id)
    .sort((a, b) => {
      if (a.position !== undefined && b.position !== undefined) {
        return a.position - b.position
      }
      return new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime()
    })
  return {
    folder: { ...folder, noteCount: notes.length },
    notes,
  }
}

export async function reorderNotes(
  folderId: string,
  orderedIds: string[],
): Promise<NoteItem[]> {
  if (USE_MOCK_API) {
    const db = readMockDb()
    const orderMap = new Map(orderedIds.map((id, idx) => [id, idx]))
    db.notes = db.notes.map((note) => {
      if (note.folderId !== folderId) return note
      const nextPos = orderMap.get(note.id)
      return nextPos === undefined ? note : { ...note, position: nextPos }
    })
    writeMockDb(db)
    return db.notes
      .filter((n) => n.folderId === folderId)
      .sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  const folder = store.folders.find((item) => item.id === folderId)
  if (!folder) {
    throw new ApiError(404, 'FOLDER_NOT_FOUND', 'Note folder not found.')
  }
  const orderMap = new Map(orderedIds.map((id, index) => [id, index]))
  store.notes = store.notes.map((note) => {
    if (note.folderId !== folderId) return note
    const position = orderMap.get(note.id)
    return position === undefined ? note : { ...note, position }
  })
  writeLocalNotes(ownerId, store)
  return store.notes
    .filter((note) => note.folderId === folderId)
    .sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
}

export async function saveNote(
  folderId: string,
  payload: { id?: string; title: string; body: string },
): Promise<NoteItem> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const now = new Date().toISOString()

    if (payload.id) {
      const idx = db.notes.findIndex((n) => n.id === payload.id)
      if (idx !== -1) {
        db.notes[idx] = {
          ...db.notes[idx],
          title: payload.title.trim(),
          body: payload.body.trim(),
          updatedAt: now,
        }
        writeMockDb(db)
        return db.notes[idx]
      }
    }

    const folderNotes = db.notes.filter((n) => n.folderId === folderId)
    const note: NoteItem = {
      id: `note-${Date.now()}`,
      folderId,
      title: payload.title.trim(),
      body: payload.body.trim(),
      updatedAt: now,
      position: 0,
    }
    db.notes = [
      note,
      ...db.notes.map((n) =>
        n.folderId === folderId
          ? { ...n, position: (n.position ?? folderNotes.indexOf(n)) + 1 }
          : n,
      ),
    ]
    writeMockDb(db)
    return note
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  if (!store.folders.some((folder) => folder.id === folderId)) {
    throw new ApiError(404, 'FOLDER_NOT_FOUND', 'Note folder not found.')
  }
  const now = new Date().toISOString()
  if (payload.id) {
    const index = store.notes.findIndex(
      (note) => note.id === payload.id && note.folderId === folderId,
    )
    if (index === -1) {
      throw new ApiError(404, 'NOTE_NOT_FOUND', 'Note not found.')
    }
    const updated: NoteItem = {
      ...store.notes[index],
      title: payload.title.trim(),
      body: payload.body.trim(),
      updatedAt: now,
    }
    store.notes[index] = updated
    writeLocalNotes(ownerId, store)
    return updated
  }

  const folderNotes = store.notes.filter((note) => note.folderId === folderId)
  const note: NoteItem = {
    id: newLocalId('note'),
    folderId,
    title: payload.title.trim(),
    body: payload.body.trim(),
    updatedAt: now,
    position: 0,
  }
  store.notes = [
    note,
    ...store.notes.map((existing) =>
      existing.folderId === folderId
        ? { ...existing, position: (existing.position ?? folderNotes.indexOf(existing)) + 1 }
        : existing,
    ),
  ]
  writeLocalNotes(ownerId, store)
  return note
}

export async function deleteNote(noteId: string): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(100)
    const db = readMockDb()
    db.notes = db.notes.filter((n) => n.id !== noteId)
    writeMockDb(db)
    return
  }

  const ownerId = await localOwnerId()
  const store = readLocalNotes(ownerId)
  store.notes = store.notes.filter((note) => note.id !== noteId)
  writeLocalNotes(ownerId, store)
}
