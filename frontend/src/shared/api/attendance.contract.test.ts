import {
  checkInParticipant,
  getEventAttendance,
  undoCheckInParticipant,
} from '@/shared/api/attendance'
import { resolveEventId } from '@/shared/api/backend-events'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/backend-events', async (importOriginal) => {
  const actual =
    await importOriginal<typeof import('@/shared/api/backend-events')>()
  return { ...actual, resolveEventId: vi.fn() }
})

const eventId = '11111111-1111-4111-8111-111111111111'

const registrationsPage = {
  items: [
    {
      registrationId: 'reg-1',
      userId: 'user-1',
      name: 'Jonas Lindner',
      email: 'jonas@example.com',
      passCode: 'DT-DEV-1003',
      status: 'CONFIRMED',
      createdAt: '2026-11-01T10:00:00Z',
      checkedInAt: null,
    },
  ],
  total: 12,
  limit: 20,
  offset: 0,
  checkedInCount: 4,
}

const staffList = {
  items: [
    {
      id: 'staff-1',
      eventId,
      userId: 'user-2',
      name: 'Lea S.',
      email: 'lea@example.com',
      roleLabel: 'Check-in Desk',
      checkedInAt: '2026-11-28T08:00:00Z',
    },
    {
      id: 'staff-2',
      eventId,
      userId: 'user-3',
      name: 'Mert K.',
      email: 'mert@example.com',
      roleLabel: 'Catering',
      checkedInAt: null,
    },
  ],
  total: 5,
  checkedInCount: 4,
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
  vi.mocked(resolveEventId).mockReset()
  vi.mocked(resolveEventId).mockResolvedValue(eventId)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('attendance API contract mapping', () => {
  it('resolves the slug and maps registrations plus staff into one summary', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(registrationsPage))
      .mockResolvedValueOnce(jsonResponse(staffList))

    const summary = await getEventAttendance('sample-event')

    expect(resolveEventId).toHaveBeenCalledWith('sample-event')
    expect(
      fetchMock.mock.calls.map(([url]) => String(url)),
    ).toEqual([
      `/api/v1/events/${eventId}/registrations?limit=100`,
      `/api/v1/events/${eventId}/staff?limit=100`,
    ])
    expect(summary).toMatchObject({
      eventId,
      eventSlug: 'sample-event',
      attendeesRegistered: 12,
      attendeesCheckedIn: 4,
      staffTotal: 5,
      staffCheckedIn: 4,
    })
    expect(summary.records).toHaveLength(3)
    expect(summary.records[0]).toMatchObject({
      registrationId: 'reg-1',
      eventId,
      role: 'ATTENDEE',
      passCode: 'DT-DEV-1003',
      checkedInAt: null,
    })
    expect(summary.records[0]).not.toHaveProperty('roleLabel')
    expect(summary.records[1]).toMatchObject({
      registrationId: 'staff-1',
      eventId,
      role: 'STAFF',
      roleLabel: 'Check-in Desk',
      status: 'ATTENDED',
      passCode: '',
      createdAt: '',
      checkedInAt: '2026-11-28T08:00:00Z',
    })
    expect(summary.records[2]).toMatchObject({
      registrationId: 'staff-2',
      role: 'STAFF',
      status: 'CONFIRMED',
      passCode: '',
      createdAt: '',
      checkedInAt: null,
    })
  })

  it('posts the pass code, then returns the refreshed record and summary', async () => {
    const checkedInAt = '2026-11-28T09:12:00Z'
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          registrationId: 'reg-1',
          userId: 'user-1',
          name: 'Jonas Lindner',
          email: 'jonas@example.com',
          passCode: 'DT-DEV-1003',
          status: 'ATTENDED',
          checkedInAt,
          alreadyCheckedIn: false,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          ...registrationsPage,
          items: [
            {
              ...registrationsPage.items[0],
              status: 'ATTENDED',
              checkedInAt,
            },
          ],
          checkedInCount: 5,
        }),
      )
      .mockResolvedValueOnce(jsonResponse(staffList))

    const result = await checkInParticipant('sample-event', {
      passCode: 'DT-DEV-1003',
    })

    expect(
      fetchMock.mock.calls.map(([url, options]) => [
        String(url),
        options?.method,
      ]),
    ).toEqual([
      [`/api/v1/events/${eventId}/check-in`, 'POST'],
      [`/api/v1/events/${eventId}/registrations?limit=100`, undefined],
      [`/api/v1/events/${eventId}/staff?limit=100`, undefined],
    ])
    expect(
      JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)),
    ).toEqual({ passCode: 'DT-DEV-1003' })
    expect(result.alreadyCheckedIn).toBe(false)
    expect(result.record).toMatchObject({
      registrationId: 'reg-1',
      role: 'ATTENDEE',
      checkedInAt,
    })
    expect(result.summary.attendeesCheckedIn).toBe(5)
  })

  it('reports already checked-in passes without a second mutation', async () => {
    const checkedInAt = '2026-11-28T09:12:00Z'
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          registrationId: 'reg-1',
          userId: 'user-1',
          name: 'Jonas Lindner',
          email: 'jonas@example.com',
          passCode: 'DT-DEV-1003',
          status: 'ATTENDED',
          checkedInAt,
          alreadyCheckedIn: true,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          ...registrationsPage,
          items: [
            {
              ...registrationsPage.items[0],
              status: 'ATTENDED',
              checkedInAt,
            },
          ],
          checkedInCount: 5,
        }),
      )
      .mockResolvedValueOnce(jsonResponse(staffList))

    const result = await checkInParticipant('sample-event', {
      registrationId: 'reg-1',
    })

    expect(result.alreadyCheckedIn).toBe(true)
    expect(result.record.registrationId).toBe('reg-1')
    expect(result.summary.attendeesCheckedIn).toBe(5)
  })

  it('deletes the check-in and returns the refreshed summary', async () => {
    fetchMock
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse(registrationsPage))
      .mockResolvedValueOnce(jsonResponse(staffList))

    const summary = await undoCheckInParticipant('sample-event', 'reg-1')

    expect(
      fetchMock.mock.calls.map(([url, options]) => [
        String(url),
        options?.method,
      ]),
    ).toEqual([
      [`/api/v1/events/${eventId}/registrations/reg-1/check-in`, 'DELETE'],
      [`/api/v1/events/${eventId}/registrations?limit=100`, undefined],
      [`/api/v1/events/${eventId}/staff?limit=100`, undefined],
    ])
    expect(summary).toMatchObject({
      eventId,
      eventSlug: 'sample-event',
      attendeesRegistered: 12,
      attendeesCheckedIn: 4,
    })
    expect(summary.records[0]).toMatchObject({
      registrationId: 'reg-1',
      checkedInAt: null,
    })
  })
})
