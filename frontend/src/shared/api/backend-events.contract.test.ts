import type { EventSummary, User } from '@/entities/domain'
import { getCurrentUser } from '@/shared/api/auth'
import { getBackendEvent } from '@/shared/api/backend-events'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/auth', () => ({
  getCurrentUser: vi.fn(),
}))

const user: User = {
  id: 'manager-id',
  email: 'manager@example.com',
  name: 'Lea Lead',
  locale: 'EN',
  timezone: 'Europe/Bratislava',
  globalRole: 'USER',
  status: 'ACTIVE',
  notificationsEnabled: true,
}

const event: EventSummary = {
  id: 'event-id',
  slug: 'sample-event',
  title: 'Sample event',
  description: 'Details',
  type: 'CONFERENCE',
  status: 'PUBLISHED',
  visibility: 'PUBLIC',
  startAt: '2027-05-20T07:00:00Z',
  endAt: '2027-05-20T15:00:00Z',
  timezone: 'Europe/Bratislava',
  defaultLanguage: 'EN',
  registrationRequired: true,
  organizer: {
    id: 'organizer-id',
    name: 'Team',
    slug: 'team',
    description: null,
    logoUrl: null,
  },
  venue: null,
}

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

function pageResponse<T>(items: T[]) {
  return { items, total: items.length, limit: 100, offset: 0 }
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  vi.mocked(getCurrentUser).mockResolvedValue(user)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('backend event team mapping', () => {
  it('loads team members for organizer events so tasks can be assigned', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(pageResponse([])))
      .mockResolvedValueOnce(jsonResponse(pageResponse([event])))
      .mockResolvedValueOnce(
        jsonResponse([{ userId: user.id, role: 'MANAGER', status: 'ACTIVE' }]),
      )
      .mockResolvedValueOnce(jsonResponse({ ...event, agenda: [], perks: [] }))
      .mockResolvedValueOnce(
        jsonResponse(
          pageResponse([
            {
              id: 'staff-id',
              eventId: event.id,
              userId: 'staff-user-id',
              name: 'Sam Staff',
              email: 'staff@example.com',
              role: 'STAFF',
              roleLabel: 'Venue',
              since: '2027-05-01T10:00:00Z',
              checkedInAt: null,
            },
          ]),
        ),
      )

    await expect(getBackendEvent(event.slug)).resolves.toMatchObject({
      team: [
        {
          id: 'staff-id',
          userId: 'staff-user-id',
          name: 'Sam Staff',
          email: 'staff@example.com',
          role: 'STAFF',
          roleLabel: 'Venue',
          isOwner: false,
        },
      ],
    })
    expect(String(fetchMock.mock.calls[4]?.[0])).toBe(
      `/api/v1/events/${event.id}/staff?limit=100&offset=0`,
    )
  })

  it('does not request private team data for public event visitors', async () => {
    vi.mocked(getCurrentUser).mockResolvedValue(null)
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...event, agenda: [], perks: [] }))

    await expect(getBackendEvent(event.slug)).resolves.toMatchObject({
      team: [],
    })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${event.slug}`,
    )
  })

  it('does not request the staff list for event-only staff without team management access', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(pageResponse([])))
      .mockResolvedValueOnce(jsonResponse(pageResponse([event])))
      .mockResolvedValueOnce(jsonResponse([]))
      .mockResolvedValueOnce(jsonResponse({ ...event, agenda: [], perks: [] }))

    await expect(getBackendEvent(event.slug)).resolves.toMatchObject({
      team: [],
    })
    expect(fetchMock).toHaveBeenCalledTimes(4)
  })
})
