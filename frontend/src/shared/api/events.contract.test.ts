import type { EventDetail, User } from '@/entities/domain'
import {
  checkInParticipant,
  getEventAttendance,
  undoCheckInParticipant,
} from '@/shared/api/attendance'
import {
  getBackendEvent,
  getManagedOrganizerIds,
} from '@/shared/api/backend-events'
import {
  createEvent,
  inviteTeammate,
  sendEventNotification,
  submitEventFeedback,
  updateEvent,
} from '@/shared/api/events'
import {
  getEventUpdates,
  toggleAgendaSelection,
  updateEventChannelPreference,
} from '@/shared/api/plan'
import { getUserTimezone } from '@/shared/lib/date'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/backend-events', async (importOriginal) => {
  const actual =
    await importOriginal<typeof import('@/shared/api/backend-events')>()
  return { ...actual, getBackendEvent: vi.fn() }
})

const event: EventDetail = {
  id: 'event-id',
  slug: 'sample-event',
  title: 'Sample event',
  description: 'Details',
  type: 'CONFERENCE',
  status: 'DRAFT',
  visibility: 'PRIVATE',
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
  venue: {
    id: 'venue-id',
    name: 'Campus',
    address: 'Street 1',
  },
  role: 'ORGANIZER',
  isRegistered: false,
  feedbackSubmitted: false,
  registeredCount: null,
  inPlansCount: null,
  tracks: [],
  agenda: [],
  perks: [],
  team: [],
  selectedAgendaItemIds: [],
}

const venue = {
  id: 'venue-id',
  name: 'Campus',
  address: 'Street 1',
}

const user: User = {
  id: 'user-id',
  email: 'user@example.com',
  name: 'User',
  locale: 'EN',
  timezone: 'Europe/Berlin',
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
  vi.mocked(getBackendEvent).mockResolvedValue(event)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('event API contract mapping', () => {
  it('creates an event using the selected organizer and backend venue reference', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({ items: [venue], total: 1, limit: 100, offset: 0 }),
      )
      .mockResolvedValueOnce(jsonResponse({ slug: event.slug }, 201))

    await createEvent({
      organizerId: 'organizer-id',
      title: '  Sample event  ',
      type: 'CONFERENCE',
      description: '  Details  ',
      startAt: '2026-04-01T10:00:00Z',
      endAt: '2026-04-01T12:00:00Z',
      venueName: venue.name,
      venueAddress: venue.address,
      status: 'DRAFT',
    })

    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(String(fetchMock.mock.calls[1]?.[0])).toBe(
      '/api/v1/organizers/organizer-id/events',
    )
    expect(JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body))).toEqual({
      title: 'Sample event',
      type: 'CONFERENCE',
      description: 'Details',
      visibility: 'PRIVATE',
      startAt: '2026-04-01T10:00:00Z',
      endAt: '2026-04-01T12:00:00Z',
      timezone: getUserTimezone(),
      defaultLanguage: 'EN',
      registrationRequired: true,
      venueId: venue.id,
    })
  })

  it('updates events by UUID and publishes them publicly', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ id: event.id }))

    await updateEvent(event.slug, {
      title: '  Updated event  ',
      status: 'PUBLISHED',
    })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${event.id}`,
    )
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      title: 'Updated event',
      status: 'PUBLISHED',
      visibility: 'PUBLIC',
    })
  })

  it('removes selected overlaps before adding a session to the backend plan', async () => {
    const scheduledEvent: EventDetail = {
      ...event,
      selectedAgendaItemIds: ['agenda-old'],
      agenda: [
        {
          id: 'agenda-old',
          title: 'Earlier choice',
          type: 'SESSION',
          order: 0,
          timeSlot: {
            startAt: '2026-04-01T10:00:00Z',
            endAt: '2026-04-01T11:00:00Z',
            timezone: 'Europe/Berlin',
          },
        },
        {
          id: 'agenda-new',
          title: 'New choice',
          type: 'SESSION',
          order: 1,
          timeSlot: {
            startAt: '2026-04-01T10:30:00Z',
            endAt: '2026-04-01T11:30:00Z',
            timezone: 'Europe/Berlin',
          },
        },
      ],
    }
    vi.mocked(getBackendEvent).mockResolvedValueOnce(scheduledEvent)
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse({ id: 'new-selection' }, 201))
      .mockResolvedValueOnce(
        jsonResponse({
          eventId: event.id,
          timezone: 'Europe/Berlin',
          days: [
            { date: '2026-04-01', items: [{ agendaItemId: 'agenda-new' }] },
          ],
        }),
      )

    await expect(
      toggleAgendaSelection(event.slug, 'agenda-new'),
    ).resolves.toEqual(['agenda-new'])

    expect(fetchMock.mock.calls.map(([url, options]) => [
      String(url),
      options?.method,
    ])).toEqual([
      ['/api/v1/users/me/agenda-selections/agenda-old', 'DELETE'],
      ['/api/v1/users/me/agenda-selections/agenda-new', 'PUT'],
      [`/api/v1/users/me/agenda-selections?eventId=${event.id}`, undefined],
    ])
  })

  it('only treats active owner, admin, and manager memberships as manageable', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse([{ userId: user.id, role: 'MEMBER', status: 'ACTIVE' }]),
      )
      .mockResolvedValueOnce(
        jsonResponse([{ userId: user.id, role: 'MANAGER', status: 'ACTIVE' }]),
      )
      .mockResolvedValueOnce(
        jsonResponse([{ userId: user.id, role: 'OWNER', status: 'REMOVED' }]),
      )

    await expect(
      getManagedOrganizerIds(
        ['member-organizer', 'manager-organizer', 'removed-organizer'],
        user,
      ),
    ).resolves.toEqual(new Set(['manager-organizer']))
  })

  it('maps the backend attendee list to a read-only attendance summary', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        items: [
          {
            registrationId: 'registration-1',
            userId: 'attendee-1',
            name: null,
            status: 'CONFIRMED',
            createdAt: '2026-04-01T08:00:00Z',
            checkedInAt: null,
          },
          {
            registrationId: 'registration-2',
            userId: 'attendee-2',
            name: 'Attendee Two',
            status: 'ATTENDED',
            createdAt: '2026-04-01T08:05:00Z',
            checkedInAt: '2026-04-01T09:00:00Z',
          },
        ],
        total: 2,
        limit: 100,
        offset: 0,
      }),
    )

    await expect(getEventAttendance(eventId)).resolves.toMatchObject({
      eventId,
      attendeesRegistered: 2,
      attendeesCheckedIn: 1,
      staffTotal: null,
      staffCheckedIn: null,
      records: [
        { name: 'Attendee', registrationId: 'registration-1' },
        { name: 'Attendee Two', registrationId: 'registration-2' },
      ],
    })
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${eventId}/registrations?limit=100&offset=0`,
    )
  })

  it('does not send requests to backend features that are not implemented', async () => {
    const unavailableCalls = [
      () => inviteTeammate(event.id, 'staff@example.com', 'Check-in'),
      () =>
        sendEventNotification(event.id, {
          audience: 'ALL_REGISTERED',
          email: true,
          webPush: false,
          message: 'Update',
        }),
      () =>
        submitEventFeedback(event.id, {
          overallRating: 5,
          venueRating: null,
          sessionRatings: {},
          comment: '',
        }),
      () => getEventUpdates(event.slug),
      () => updateEventChannelPreference(event.slug, 'reminders', false),
      () => checkInParticipant(event.id, { registrationId: 'registration-1' }),
      () => undoCheckInParticipant(event.id, 'registration-1'),
    ]

    for (const call of unavailableCalls) {
      await expect(call()).rejects.toMatchObject({ status: 501 })
    }
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
