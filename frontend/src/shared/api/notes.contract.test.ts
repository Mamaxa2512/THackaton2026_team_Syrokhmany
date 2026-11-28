// @vitest-environment jsdom

import type { User } from '@/entities/domain'
import { getCurrentUser } from '@/shared/api/auth'
import {
  createNoteFolder,
  deleteNote,
  getFolderWithNotes,
  listNoteFolders,
  saveNote,
} from '@/shared/api/notes'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/auth', () => ({
  getCurrentUser: vi.fn(),
}))

const user: User = {
  id: 'user-1',
  email: 'user@example.com',
  name: 'User',
  locale: 'EN',
  timezone: 'Europe/Berlin',
  globalRole: 'USER',
  status: 'ACTIVE',
  notificationsEnabled: true,
}

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  window.localStorage.clear()
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  vi.mocked(getCurrentUser).mockResolvedValue(user)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('local notes with the live backend', () => {
  it('persists notes locally per user instead of calling missing backend routes', async () => {
    const folder = await createNoteFolder('  Workshop  ')
    const note = await saveNote(folder.id, {
      title: '  Key idea  ',
      body: '  Follow up with the speaker  ',
    })

    await expect(getFolderWithNotes(folder.id)).resolves.toMatchObject({
      folder: { name: 'Workshop', noteCount: 1 },
      notes: [{ id: note.id, title: 'Key idea', body: 'Follow up with the speaker' }],
    })
    expect(await listNoteFolders()).toMatchObject([
      { id: folder.id, name: 'Workshop', noteCount: 1 },
    ])
    expect(
      window.localStorage.getItem('dt-events-local-notes-v1:user-1'),
    ).not.toBeNull()
    expect(fetchMock).not.toHaveBeenCalled()

    await deleteNote(note.id)
    await expect(getFolderWithNotes(folder.id)).resolves.toMatchObject({
      folder: { noteCount: 0 },
      notes: [],
    })
  })

  it('does not expose one user’s local notes to another user', async () => {
    await createNoteFolder('Private folder')
    vi.mocked(getCurrentUser).mockResolvedValue({
      ...user,
      id: 'user-2',
      email: 'other@example.com',
    })

    await expect(listNoteFolders()).resolves.toEqual([])
  })
})
