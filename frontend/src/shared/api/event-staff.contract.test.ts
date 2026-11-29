import { addEventStaff, listEventStaff } from '@/shared/api/event-staff'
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

describe('event staff API contract', () => {
  const eventId = '123e4567-e89b-12d3-a456-426614174000'
  const staff = {
    id: 'staff-id',
    eventId,
    userId: 'user-id',
    name: 'Sam Staff',
    email: 'sam@example.com',
    role: 'STAFF',
    roleLabel: 'Venue team',
    since: '2026-11-29T00:00:00Z',
    checkedInAt: null,
  }

  it('lists staff assigned to the selected event', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ items: [staff], total: 1, limit: 100, offset: 0 }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await expect(listEventStaff(eventId)).resolves.toEqual([staff])
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${eventId}/staff?limit=100&offset=0`,
    )
  })

  it('adds staff with an event-scoped role', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify(staff), {
        status: 201,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await expect(
      addEventStaff(eventId, {
        email: 'sam@example.com',
        role: 'STAFF',
        roleLabel: 'Venue team',
      }),
    ).resolves.toEqual(staff)

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe(`/api/v1/events/${eventId}/staff`)
    expect(options?.method).toBe('POST')
    expect(options?.credentials).toBe('include')
    expect(JSON.parse(String(options?.body))).toEqual({
      email: 'sam@example.com',
      role: 'STAFF',
      roleLabel: 'Venue team',
    })
  })
})
