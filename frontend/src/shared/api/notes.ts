import type { NoteFolder, NoteItem } from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'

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

  return apiRequest<NoteFolder[]>('/users/me/note-folders')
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

  return apiRequest<NoteFolder>('/users/me/note-folders', {
    method: 'POST',
    body: { name },
  })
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

  return apiRequest<NoteFolder[]>('/users/me/note-folders/reorder', {
    method: 'PUT',
    body: { orderedIds },
  })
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

  return apiRequest<{ folder: NoteFolder; notes: NoteItem[] }>(
    `/users/me/note-folders/${encodeURIComponent(folderId)}`,
  )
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

  return apiRequest<NoteItem[]>(
    `/users/me/note-folders/${encodeURIComponent(folderId)}/notes/reorder`,
    {
      method: 'PUT',
      body: { orderedIds },
    },
  )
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

  return apiRequest<NoteItem>(
    `/users/me/note-folders/${encodeURIComponent(folderId)}/notes`,
    {
      method: payload.id ? 'PATCH' : 'POST',
      body: payload,
    },
  )
}

export async function deleteNote(noteId: string): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(100)
    const db = readMockDb()
    db.notes = db.notes.filter((n) => n.id !== noteId)
    writeMockDb(db)
    return
  }

  await apiRequest<void>(`/users/me/notes/${encodeURIComponent(noteId)}`, {
    method: 'DELETE',
  })
}
