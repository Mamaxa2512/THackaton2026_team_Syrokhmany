import type { EventSummary, User } from '@/entities/domain'
import { getBackendEvent } from '@/shared/api/backend-events'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

const user: User = {
  id: 'user-id',
  email: 'attendee@telekom.com',
  name: 'Attendee',
  locale: 'EN',
  timezone: 'Europe/Berlin',
  globalRole: 'USER',
  status: 'ACTIVE',
  notificationsEnabled: true,
}

const event: EventSummary & { agenda: []; perks: [] } = {
  id: 'event-id',
  slug: 'ai-hackathon-spring',
  title: 'AI Hackathon Spring',
  description: 'Build something with AI.',
  type: 'HACKATHON',
  status: 'PUBLISHED',
  visibility: 'PUBLIC',
  startAt: '2026-04-01T10:00:00Z',
  endAt: '2026-04-01T12:00:00Z',
  timezone: 'Europe/Berlin',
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
  agenda: [],
  perks: [],
}

const checkedInAt = '2026-11-28T09:12:00Z'

const staffMember = {
  id: 'staff-1',
  eventId: event.id,
  userId: 'user-2',
  name: 'Lea S.',
  email: 'lea@example.com',
  roleLabel: 'Check-in Desk',
  checkedInAt: null,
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

describe('personal registration mapping', () => {
  it('surfaces the pass code and check-in time of the active registration', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(user))
      .mockResolvedValueOnce(
        jsonResponse({
          items: [
            {
              id: 'reg-1',
              eventId: event.id,
              userId: user.id,
              status: 'ATTENDED',
              createdAt: '2026-11-01T10:00:00Z',
              checkedInAt,
              passCode: 'DT-HACK-3104',
              feedbackSubmitted: true,
              event,
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ items: [], total: 0, limit: 100, offset: 0 }),
      )
      .mockResolvedValueOnce(jsonResponse(event))
      .mockResolvedValueOnce(
        jsonResponse({
          eventId: event.id,
          timezone: 'Europe/Berlin',
          days: [],
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ items: [staffMember], total: 1, checkedInCount: 0 }),
      )

    const detail = await getBackendEvent(event.slug)

    expect(
      fetchMock.mock.calls.map(([url]) => String(url)),
    ).toEqual([
      '/api/v1/users/me',
      '/api/v1/users/me/registrations?limit=100&offset=0',
      '/api/v1/users/me/events?limit=100&offset=0',
      `/api/v1/events/${event.slug}`,
      `/api/v1/users/me/agenda-selections?eventId=${event.id}`,
      `/api/v1/events/${event.id}/staff?limit=100`,
    ])
    expect(detail.registrationId).toBe('reg-1')
    expect(detail.myPassCode).toBe('DT-HACK-3104')
    expect(detail.myCheckedInAt).toBe(checkedInAt)
    expect(detail.feedbackSubmitted).toBe(true)
    expect(detail.team).toEqual([
      {
        id: staffMember.id,
        userId: staffMember.userId,
        name: staffMember.name,
        email: staffMember.email,
        roleLabel: staffMember.roleLabel,
        isOwner: false,
        checkedInAt: null,
      },
    ])
  })

  it('keeps the team empty when the staff roster is forbidden', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(user))
      .mockResolvedValueOnce(
        jsonResponse({ items: [], total: 0, limit: 100, offset: 0 }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ items: [], total: 0, limit: 100, offset: 0 }),
      )
      .mockResolvedValueOnce(jsonResponse(event))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: { code: 'FORBIDDEN', message: 'Not allowed' },
          },
          403,
        ),
      )

    const detail = await getBackendEvent(event.slug)

    expect(detail.team).toEqual([])
  })
})
