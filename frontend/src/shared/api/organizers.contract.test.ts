import {
  acceptOrganizerInvitation,
  createOrganizer,
  inviteOrganizerMember,
} from '@/shared/api/organizers'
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

describe('organizer API contract', () => {
  it('creates a personal team through the authenticated API', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'organizer-id',
          name: "Ada Admin's event team",
          slug: 'personal-events-userid',
          description: null,
          logoUrl: null,
          status: 'ACTIVE',
          createdAt: '2026-01-01T00:00:00Z',
        }),
        { status: 201, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await createOrganizer({
      name: "Ada Admin's event team",
      slug: 'personal-events-userid',
    })

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe('/api/v1/organizers')
    expect(options?.method).toBe('POST')
    expect(options?.credentials).toBe('include')
    expect(JSON.parse(String(options?.body))).toEqual({
      name: "Ada Admin's event team",
      slug: 'personal-events-userid',
    })
  })

  it('sends a member invitation that delivers a one-time join link', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'invitation-id',
          organizerId: 'organizer-id',
          userId: 'user-id',
          role: 'MEMBER',
          createdAt: '2026-01-01T00:00:00Z',
          expiresAt: '2026-01-04T00:00:00Z',
          acceptedAt: null,
        }),
        { status: 201, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await inviteOrganizerMember('organizer-id', 'member@example.com')

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe('/api/v1/organizers/organizer-id/invitations')
    expect(options?.method).toBe('POST')
    expect(JSON.parse(String(options?.body))).toEqual({
      email: 'member@example.com',
      role: 'MEMBER',
    })
  })

  it('accepts a team invitation using its link token', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'invitation-id',
          organizerId: 'organizer-id',
          userId: 'user-id',
          role: 'MEMBER',
          createdAt: '2026-01-01T00:00:00Z',
          expiresAt: '2026-01-04T00:00:00Z',
          acceptedAt: '2026-01-02T00:00:00Z',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await acceptOrganizerInvitation('invitation-id', 'secret-link-token')

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe('/api/v1/invitations/invitation-id')
    expect(options?.method).toBe('PATCH')
    expect(JSON.parse(String(options?.body))).toEqual({
      status: 'ACCEPTED',
      token: 'secret-link-token',
    })
  })
})
