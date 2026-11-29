import { updateProfile } from '@/shared/api/auth'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('profile API contract', () => {
  it('persists private profile fields through the live backend', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'user-id',
          email: 'user@example.com',
          name: 'Alex Example',
          nickname: 'alex',
          company: 'Example Inc.',
          contacts: 'example.com/alex',
          avatarUrl: null,
          locale: 'SK',
          timezone: 'Europe/Bratislava',
          globalRole: 'USER',
          status: 'ACTIVE',
          notificationsEnabled: false,
          emailVerifiedAt: null,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await expect(
      updateProfile({
        name: 'Alex Example',
        nickname: 'alex',
        locale: 'SK',
        timezone: 'Europe/Bratislava',
        notificationsEnabled: false,
        company: 'Example Inc.',
        contacts: 'example.com/alex',
        avatarUrl: null,
        showNameToAttendees: false,
      }),
    ).resolves.toMatchObject({
      name: 'Alex Example',
      nickname: 'alex',
      company: 'Example Inc.',
      contacts: 'example.com/alex',
      locale: 'SK',
      notificationsEnabled: false,
    })

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe('/api/v1/users/me')
    expect(options?.method).toBe('PATCH')
    expect(options?.credentials).toBe('include')
    expect(JSON.parse(String(options?.body))).toEqual({
      name: 'Alex Example',
      nickname: 'alex',
      company: 'Example Inc.',
      contacts: 'example.com/alex',
      avatarUrl: null,
      locale: 'SK',
      timezone: 'Europe/Bratislava',
      notificationsEnabled: false,
    })
  })
})
