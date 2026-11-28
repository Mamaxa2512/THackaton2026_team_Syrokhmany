import { describe, expect, it } from 'vitest'
import {
  formatDateTimeRange,
  formatTimeInTimezone,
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
})
