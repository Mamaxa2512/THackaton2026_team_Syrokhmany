import type { EventDetail, User, VenueRating } from '@/entities/domain'
import {
  getBackendEvent,
  getManagedOrganizerIds,
  resolveEventId,
} from '@/shared/api/backend-events'
import {
  assignEventStaff,
  checkInSelfAsStaff,
  checkOutSelfAsStaff,
  createEvent,
  getEventStaff,
  inviteTeammate,
  removeEventStaff,
  sendEventNotification,
  submitEventFeedback,
  updateEvent,
  updateEventStaff,
} from '@/shared/api/events'
import { toggleAgendaSelection } from '@/shared/api/plan'
import { getUserTimezone } from '@/shared/lib/date'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/backend-events', async (importOriginal) => {
  const actual =
    await importOriginal<typeof import('@/shared/api/backend-events')>()
  return {
    ...actual,
    getBackendEvent: vi.fn(),
    resolveEventId: vi.fn(),
  }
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
  vi.mocked(resolveEventId).mockReset()
  vi.mocked(resolveEventId).mockResolvedValue(event.id)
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
})

describe('event staff API contract', () => {
  const staffMember = {
    id: 'staff-1',
    eventId: event.id,
    userId: 'user-2',
    name: 'Lea S.',
    email: 'lea@example.com',
    roleLabel: 'Check-in Desk',
    checkedInAt: null,
  }

  it('resolves the slug and lists staff with an explicit limit', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ items: [staffMember], total: 4, checkedInCount: 1 }),
    )

    const list = await getEventStaff(event.slug)

    expect(resolveEventId).toHaveBeenCalledWith(event.slug)
    expect(
      fetchMock.mock.calls.map(([url, options]) => [
        String(url),
        options?.method,
      ]),
    ).toEqual([
      [`/api/v1/events/${event.id}/staff?limit=100`, undefined],
    ])
    expect(list).toMatchObject({ total: 4, checkedInCount: 1 })
    expect(list.items).toEqual([staffMember])
  })

  it('accepts a UUID without resolving the slug again', async () => {
    const eventUuid = '33333333-3333-4333-8333-333333333333'
    vi.mocked(resolveEventId).mockResolvedValueOnce(eventUuid)
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ items: [], total: 0, checkedInCount: 0 }),
    )

    await getEventStaff(eventUuid)

    expect(resolveEventId).toHaveBeenCalledWith(eventUuid)
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${eventUuid}/staff?limit=100`,
    )
  })

  it('checks the current user in and out through the staff self endpoints', async () => {
    const checkedInAt = '2026-11-29T08:30:00Z'
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...staffMember, checkedInAt }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))

    const member = await checkInSelfAsStaff(event.slug)
    await checkOutSelfAsStaff(event.slug)

    expect(
      fetchMock.mock.calls.map(([url, options]) => [
        String(url),
        options?.method,
      ]),
    ).toEqual([
      [`/api/v1/events/${event.id}/staff/me/check-in`, 'PUT'],
      [`/api/v1/events/${event.id}/staff/me/check-in`, 'DELETE'],
    ])
    expect(member).toMatchObject({
      userId: staffMember.userId,
      checkedInAt,
    })
  })

  it('assigns staff with the roleLabel body key', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(staffMember, 201))

    const member = await assignEventStaff(event.slug, {
      email: 'lea@example.com',
      roleLabel: 'Check-in Desk',
    })

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${event.id}/staff`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('POST')
    const body: unknown = JSON.parse(
      String(fetchMock.mock.calls[0]?.[1]?.body),
    )
    expect(body).toEqual({
      email: 'lea@example.com',
      roleLabel: 'Check-in Desk',
    })
    expect(body).not.toHaveProperty('role')
    expect(member).toEqual(staffMember)
  })

  it('invites a teammate with roleLabel and maps the member for the team list', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(staffMember, 201))

    const teamMember = await inviteTeammate(
      event.slug,
      'lea@example.com',
      'Check-in Desk',
    )

    expect(
      JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)),
    ).toEqual({
      email: 'lea@example.com',
      roleLabel: 'Check-in Desk',
    })
    expect(teamMember).toEqual({
      id: staffMember.id,
      userId: staffMember.userId,
      name: staffMember.name,
      email: staffMember.email,
      roleLabel: staffMember.roleLabel,
      isOwner: false,
      checkedInAt: null,
    })
  })

  it('updates and removes a staff member by user id', async () => {
    const checkedInAt = '2026-11-29T09:00:00Z'
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ ...staffMember, checkedInAt }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))

    const updated = await updateEventStaff(event.slug, staffMember.userId, {
      checkedIn: true,
    })
    await removeEventStaff(event.slug, staffMember.userId)

    expect(
      fetchMock.mock.calls.map(([url, options]) => [
        String(url),
        options?.method,
      ]),
    ).toEqual([
      [`/api/v1/events/${event.id}/staff/${staffMember.userId}`, 'PATCH'],
      [`/api/v1/events/${event.id}/staff/${staffMember.userId}`, 'DELETE'],
    ])
    expect(
      JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)),
    ).toEqual({ checkedIn: true })
    expect(updated).toMatchObject({ checkedInAt })
  })
})

describe('event notification and feedback API contract', () => {
  it('maps the notification payload to the announcement contract', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          id: 'notification-1',
          sentAt: '2026-11-29T10:00:00Z',
          recipientCount: 42,
        },
        202,
      ),
    )

    const result = await sendEventNotification(event.slug, {
      audience: 'SESSION_PLANS',
      email: true,
      webPush: false,
      message: '  Doors open early  ',
    })

    expect(resolveEventId).toHaveBeenCalledWith(event.slug)
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${event.id}/notifications`,
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('POST')
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      audience: 'SESSION_PLANS',
      channel: 'ANNOUNCEMENT',
      body: 'Doors open early',
      sendEmail: true,
      sendWebPush: false,
    })
    expect(result).toEqual({ deliveredTo: 42 })
  })

  const feedbackResponse = (venueRating: number | null): unknown => ({
    id: 'feedback-1',
    eventId: event.id,
    userId: user.id,
    overallRating: 4,
    venueRating,
    sessionRatings: [
      { agendaItemId: 'agenda-1', rating: 5 },
      { agendaItemId: 'agenda-2', rating: 3 },
    ],
    comment: 'Great event',
    submittedAt: '2026-11-29T10:00:00Z',
  })

  const feedbackPayload = {
    overallRating: 4,
    sessionRatings: { 'agenda-1': 5, 'agenda-2': 3 },
    comment: 'Great event',
  }

  it('submits feedback through PUT feedback/me and maps venue ratings to scores', async () => {
    const cases: Array<{ venue: VenueRating | null; score: number | null }> = [
      { venue: 'GOOD', score: 5 },
      { venue: 'OK', score: 3 },
      { venue: 'POOR', score: 1 },
      { venue: null, score: null },
    ]

    for (const item of cases) {
      fetchMock.mockResolvedValueOnce(jsonResponse(feedbackResponse(3)))

      await submitEventFeedback(event.slug, {
        ...feedbackPayload,
        venueRating: item.venue,
      })

      const call = fetchMock.mock.calls[fetchMock.mock.calls.length - 1]
      expect(String(call?.[0])).toBe(
        `/api/v1/events/${event.id}/feedback/me`,
      )
      expect(call?.[1]?.method).toBe('PUT')
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({
        overallRating: 4,
        venueRating: item.score,
        sessionRatings: [
          { agendaItemId: 'agenda-1', rating: 5 },
          { agendaItemId: 'agenda-2', rating: 3 },
        ],
        comment: 'Great event',
      })
    }
  })

  it('maps the feedback response back to the prototype record', async () => {
    const cases: Array<{ score: number | null; venue: VenueRating | null }> = [
      { score: 5, venue: 'GOOD' },
      { score: 4, venue: 'GOOD' },
      { score: 3, venue: 'OK' },
      { score: 2, venue: 'POOR' },
      { score: 1, venue: 'POOR' },
      { score: null, venue: null },
    ]

    for (const item of cases) {
      fetchMock.mockResolvedValueOnce(jsonResponse(feedbackResponse(item.score)))

      const record = await submitEventFeedback(event.slug, {
        ...feedbackPayload,
        venueRating: 'GOOD',
      })

      expect(record).toEqual({
        id: 'feedback-1',
        eventId: event.id,
        overallRating: 4,
        venueRating: item.venue,
        sessionRatings: { 'agenda-1': 5, 'agenda-2': 3 },
        comment: 'Great event',
        submittedAt: '2026-11-29T10:00:00Z',
      })
    }
  })
})
