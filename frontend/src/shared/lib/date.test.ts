import { describe, expect, it } from 'vitest'
import {
  dateTimeLocalToIso,
  formatDateTimeRange,
  formatDurationMinutes,
  formatTimeInTimezone,
  getEventCountdown,
  getEventPhase,
} from './date'

describe('date & timezone helpers', () => {
  it('formats a UTC ISO timestamp in different IANA timezones', () => {
    const utcIso = '2026-11-28T09:00:00Z'

    expect(formatTimeInTimezone(utcIso, 'Europe/Bratislava')).toBe('10:00')
    expect(formatTimeInTimezone(utcIso, 'UTC')).toBe('09:00')
  })

  it('formats a readable date-time range in the event timezone', () => {
    const formatted = formatDateTimeRange(
      '2026-11-28T09:00:00Z',
      '2026-11-28T10:30:00Z',
      'Europe/Bratislava',
    )

    expect(formatted).toContain('10:00–11:30')
  })

  it('converts an event-local date and time to UTC', () => {
    expect(dateTimeLocalToIso('2026-11-28T10:00', 'Europe/Bratislava')).toBe(
      '2026-11-28T09:00:00.000Z',
    )
  })

  it('rejects local times that do not exist during a daylight-saving change', () => {
    expect(() =>
      dateTimeLocalToIso('2026-03-29T02:30', 'Europe/Berlin'),
    ).toThrow('That local time does not exist in Europe/Berlin')
  })

  it('derives upcoming / live / ended event phases deterministically', () => {
    const startAt = '2026-11-28T09:00:00Z'
    const endAt = '2026-11-28T17:00:00Z'

    expect(getEventPhase(startAt, endAt, new Date('2026-11-28T08:59:59Z'))).toBe(
      'upcoming',
    )
    expect(getEventPhase(startAt, endAt, new Date('2026-11-28T12:00:00Z'))).toBe(
      'live',
    )
    expect(getEventPhase(startAt, endAt, new Date('2026-11-28T17:00:01Z'))).toBe(
      'ended',
    )
  })

  it('counts down in days, hours, then minutes as the event approaches', () => {
    const now = new Date('2026-11-29T12:00:00Z')

    expect(getEventCountdown('2026-11-30T12:00:00Z', now)).toEqual({
      count: 1,
      unit: 'day',
    })
    expect(getEventCountdown('2026-12-01T12:00:00Z', now)).toEqual({
      count: 2,
      unit: 'day',
    })
    expect(getEventCountdown('2026-11-29T13:00:00Z', now)).toEqual({
      count: 1,
      unit: 'hour',
    })
    expect(getEventCountdown('2026-11-30T11:00:00Z', now)).toEqual({
      count: 23,
      unit: 'hour',
    })
    expect(getEventCountdown('2026-11-29T12:59:00Z', now)).toEqual({
      count: 59,
      unit: 'minute',
    })
  })

  it('returns no countdown once an event has started', () => {
    expect(
      getEventCountdown(
        '2026-11-29T11:59:59Z',
        new Date('2026-11-29T12:00:00Z'),
      ),
    ).toBeNull()
  })

  it('formats long agenda-item durations as days and hours instead of huge minute counts', () => {
    expect(formatDurationMinutes(11520)).toBe('8 days')
    expect(formatDurationMinutes(60)).toBe('1 hour')
    expect(formatDurationMinutes(59)).toBe('59 minutes')
  })
})
