import type { User } from '@/entities/domain'
import { updateProfile } from '@/shared/api/auth'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

const user: User = {
  id: 'user-id',
  email: 'ada@telekom.com',
  name: 'Ada Admin',
  locale: 'SK',
  timezone: 'Europe/Bratislava',
  globalRole: 'USER',
  status: 'ACTIVE',
  notificationsEnabled: true,
}

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('profile API contract mapping', () => {
  it('patches /users/me with only the backend-supported fields', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(user))

    const result = await updateProfile({
      nickname: 'ada',
      name: 'Ada Admin',
      company: 'Deutsche Telekom',
      contacts: 'linkedin.com/in/ada',
      avatarUrl: 'data:image/png;base64,AAAA',
      locale: 'SK',
      showNameToAttendees: false,
    })

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe('/api/v1/users/me')
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('PATCH')
    expect(
      JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)),
    ).toEqual({ name: 'Ada Admin', locale: 'SK' })
    expect(result).toEqual(user)
  })

  it('forwards timezone and the global notification toggle when given', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(user))

    await updateProfile({
      timezone: 'Europe/Bratislava',
      notificationsEnabled: false,
    })

    expect(
      JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)),
    ).toEqual({
      timezone: 'Europe/Bratislava',
      notificationsEnabled: false,
    })
  })
})
