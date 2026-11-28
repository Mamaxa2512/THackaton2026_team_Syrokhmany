import type { EventDetail, User } from '@/entities/domain'
import {
  checkInParticipant,
  getEventAttendance,
  setEventStaffPresence,
  setMyEventStaffPresence,
  undoCheckInParticipant,
} from '@/shared/api/attendance'
import {
  getBackendEvent,
  getManagedOrganizerIds,
} from '@/shared/api/backend-events'
import {
  createEvent,
  getEventFeedbackSummary,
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
            email: 'attendee-1@example.com',
            passCode: 'registration-1',
            status: 'CONFIRMED',
            createdAt: '2026-04-01T08:00:00Z',
            checkedInAt: null,
          },
          {
            registrationId: 'registration-2',
            userId: 'attendee-2',
            name: 'Attendee Two',
            email: 'attendee-2@example.com',
            passCode: 'registration-2',
            status: 'ATTENDED',
            createdAt: '2026-04-01T08:05:00Z',
            checkedInAt: '2026-04-01T09:00:00Z',
          },
        ],
        total: 2,
        checkedInCount: 1,
        limit: 100,
        offset: 0,
      }),
    )
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        items: [],
        total: 0,
        checkedInCount: 0,
        limit: 100,
        offset: 0,
      }),
    )

    await expect(getEventAttendance(eventId)).resolves.toMatchObject({
      eventId,
      attendeesRegistered: 2,
      attendeesCheckedIn: 1,
      staffTotal: 0,
      staffCheckedIn: 0,
      records: [
        { name: 'Attendee', registrationId: 'registration-1' },
        { name: 'Attendee Two', registrationId: 'registration-2' },
      ],
    })
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${eventId}/registrations?limit=100&offset=0`,
    )
    expect(String(fetchMock.mock.calls[1]?.[0])).toBe(
      `/api/v1/events/${eventId}/staff?limit=100&offset=0`,
    )
  })

  it('checks in attendees through the backend and refreshes the summary', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    const registrationId = '123e4567-e89b-12d3-a456-426614174001'
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          record: {
            registrationId,
            userId: 'attendee-1',
            name: 'Attendee One',
            email: 'attendee-1@example.com',
            passCode: registrationId.replaceAll('-', ''),
            status: 'ATTENDED',
            createdAt: '2026-04-01T08:00:00Z',
            checkedInAt: '2026-04-01T09:00:00Z',
          },
          alreadyCheckedIn: false,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          items: [
            {
              registrationId,
              userId: 'attendee-1',
              name: 'Attendee One',
              email: 'attendee-1@example.com',
              passCode: registrationId.replaceAll('-', ''),
              status: 'ATTENDED',
              createdAt: '2026-04-01T08:00:00Z',
              checkedInAt: '2026-04-01T09:00:00Z',
            },
          ],
          total: 1,
          checkedInCount: 1,
          limit: 100,
          offset: 0,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )

    await expect(
      checkInParticipant(eventId, { passCode: registrationId }),
    ).resolves.toMatchObject({
      record: { registrationId, status: 'ATTENDED' },
      alreadyCheckedIn: false,
      summary: { attendeesRegistered: 1, attendeesCheckedIn: 1 },
    })
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/check-in`,
    )
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      passCode: registrationId.toUpperCase(),
    })
  })

  it('undoes a backend check-in and refreshes the summary', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    const registrationId = '123e4567-e89b-12d3-a456-426614174001'
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )

    await expect(
      undoCheckInParticipant(eventId, registrationId),
    ).resolves.toMatchObject({ attendeesRegistered: 0, attendeesCheckedIn: 0 })
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/registrations/${registrationId}/check-in`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('DELETE')
  })

  it('updates another staff member presence through the staff API', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    const userId = '123e4567-e89b-12d3-a456-426614174001'
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ id: 'staff-record', userId }))
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )

    await setEventStaffPresence(eventId, userId, true)

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/staff/${userId}`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('PATCH')
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      checkedIn: true,
    })
  })

  it('uses the self check-in endpoints for staff presence', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ id: 'staff-record' }))
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          items: [],
          total: 0,
          checkedInCount: 0,
          limit: 100,
          offset: 0,
        }),
      )

    await setMyEventStaffPresence(eventId, true)

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/staff/me/check-in`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('PUT')
  })

  it('submits event and organizer feedback with the current attendee', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        id: 'feedback-id',
        eventId,
        overallRating: 5,
        organizerRating: 4,
        venueRating: 'GOOD',
        sessionRatings: {},
        comment: 'Great event',
        submittedAt: '2026-04-02T09:00:00Z',
      }),
    )

    await submitEventFeedback(eventId, {
      overallRating: 5,
      organizerRating: 4,
      venueRating: 'GOOD',
      sessionRatings: {},
      comment: 'Great event',
    })

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/feedback/me`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('PUT')
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      overallRating: 5,
      organizerRating: 4,
      venueRating: 'GOOD',
      sessionRatings: {},
      comment: 'Great event',
    })
  })

  it('loads public event and organizer rating aggregates', async () => {
    const eventId = '123e4567-e89b-12d3-a456-426614174000'
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        eventId,
        averageOverallRating: 4.5,
        overallRatingCount: 2,
        averageOrganizerRating: 5,
        organizerRatingCount: 2,
      }),
    )

    await expect(getEventFeedbackSummary(eventId)).resolves.toMatchObject({
      averageOverallRating: 4.5,
      overallRatingCount: 2,
      averageOrganizerRating: 5,
      organizerRatingCount: 2,
    })
    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/feedback/summary`,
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
      () => getEventUpdates(event.slug),
      () => updateEventChannelPreference(event.slug, 'reminders', false),
    ]

    for (const call of unavailableCalls) {
      await expect(call()).rejects.toMatchObject({ status: 501 })
    }
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
