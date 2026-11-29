import type { EventPhase } from '@/entities/domain'

export const DEFAULT_EVENT_TIMEZONE = 'Europe/Bratislava'

/**
 * Detects the user's IANA timezone from the browser (e.g. "Europe/Bratislava").
 */
export function getUserTimezone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
}

/**
 * Returns the short timezone abbreviation for the user's browser timezone (e.g. "CET").
 */
export function getShortTimezoneName(
  timeZone: string = getUserTimezone(),
  locale = 'en-GB',
): string {
  try {
    const parts = new Intl.DateTimeFormat(locale, {
      timeZone,
      timeZoneName: 'short',
    }).formatToParts(new Date())
    return parts.find((p) => p.type === 'timeZoneName')?.value ?? timeZone
  } catch {
    return timeZone
  }
}

/**
 * Formats an ISO timestamp in the browser's local timezone.
 */
export function formatLocalDateTime(isoDate: string, locale?: string): string {
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(isoDate))
}

/**
 * Formats an ISO UTC timestamp in a given IANA timezone using native Intl.
 */
export function formatTimeInTimezone(
  isoDate: string,
  timeZone: string,
  locale = 'en-GB',
): string {
  return new Intl.DateTimeFormat(locale, {
    hour: '2-digit',
    minute: '2-digit',
    timeZone,
  }).format(new Date(isoDate))
}

/**
 * Formats a date range (day + start-end time) in a specific timezone.
 */
export function formatDateTimeRange(
  startIso: string,
  endIso: string,
  timeZone: string,
  locale = 'en-GB',
): string {
  const start = new Date(startIso)
  const datePart = new Intl.DateTimeFormat(locale, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    timeZone,
  }).format(start)

  const startTime = formatTimeInTimezone(startIso, timeZone, locale)
  const endTime = formatTimeInTimezone(endIso, timeZone, locale)

  return `${datePart}, ${startTime}–${endTime}`
}

/**
 * Formats compact event date span, e.g. "28–29 Nov 2026" or "12 Mar 2027".
 */
export function formatEventDateSpan(
  startIso: string,
  endIso: string,
  timeZone: string,
  locale = 'en-GB',
): string {
  const start = new Date(startIso)
  const end = new Date(endIso)
  const startDay = new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    timeZone,
  }).format(start)
  const endDay = new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    timeZone,
  }).format(end)
  const startMonthYear = new Intl.DateTimeFormat(locale, {
    month: 'short',
    year: 'numeric',
    timeZone,
  }).format(start)
  const endMonthYear = new Intl.DateTimeFormat(locale, {
    month: 'short',
    year: 'numeric',
    timeZone,
  }).format(end)

  if (startMonthYear === endMonthYear) {
    if (startDay === endDay) return `${startDay} ${startMonthYear}`
    return `${startDay}–${endDay} ${startMonthYear}`
  }

  return `${startDay} ${startMonthYear} – ${endDay} ${endMonthYear}`
}

/**
 * Formats a day chip label, e.g. "Sat 28 Nov".
 */
export function formatDayChip(
  isoDate: string,
  timeZone: string,
  locale = 'en-GB',
): string {
  return new Intl.DateTimeFormat(locale, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    timeZone,
  }).format(new Date(isoDate))
}

/**
 * Returns YYYY-MM-DD key for grouping agenda items by day in the event's timezone.
 */
export function getDayKeyInTimezone(isoDate: string, timeZone: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone,
  }).format(new Date(isoDate))
}

interface ZonedDateTimeParts {
  year: number
  month: number
  day: number
  hour: number
  minute: number
  second: number
}

function getZonedDateTimeParts(date: Date, timeZone: string): ZonedDateTimeParts {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(date)
  const part = (type: string) => {
    const value = parts.find((item) => item.type === type)?.value
    if (value === undefined) throw new RangeError(`Missing ${type} date part`)
    return Number(value)
  }

  return {
    year: part('year'),
    month: part('month'),
    day: part('day'),
    hour: part('hour'),
    minute: part('minute'),
    second: part('second'),
  }
}

function toUtcTimestamp(parts: ZonedDateTimeParts): number {
  const date = new Date(0)
  date.setUTCFullYear(parts.year, parts.month - 1, parts.day)
  date.setUTCHours(parts.hour, parts.minute, parts.second, 0)
  return date.getTime()
}

export function dateTimeLocalToIso(value: string, timeZone: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value)
  if (!match) throw new RangeError('Enter a valid date and time')

  const [, year, month, day, hour, minute] = match.map(Number)
  const localParts = {
    year,
    month,
    day,
    hour,
    minute,
    second: 0,
  }
  const wallTimestamp = toUtcTimestamp(localParts)
  const normalized = new Date(wallTimestamp)
  if (
    normalized.getUTCFullYear() !== year ||
    normalized.getUTCMonth() !== month - 1 ||
    normalized.getUTCDate() !== day ||
    normalized.getUTCHours() !== hour ||
    normalized.getUTCMinutes() !== minute
  ) {
    throw new RangeError('Enter a valid date and time')
  }

  let timestamp = wallTimestamp
  for (let attempt = 0; attempt < 4; attempt += 1) {
    const zonedParts = getZonedDateTimeParts(new Date(timestamp), timeZone)
    const adjustment = wallTimestamp - toUtcTimestamp(zonedParts)
    if (adjustment === 0) break
    timestamp += adjustment
  }

  const resolved = getZonedDateTimeParts(new Date(timestamp), timeZone)
  if (
    resolved.year !== year ||
    resolved.month !== month ||
    resolved.day !== day ||
    resolved.hour !== hour ||
    resolved.minute !== minute
  ) {
    throw new RangeError(`That local time does not exist in ${timeZone}`)
  }

  return new Date(timestamp).toISOString()
}

/**
 * Returns duration between two timestamps in minutes.
 */
export function getDurationMinutes(startIso: string, endIso: string): number {
  return Math.max(
    1,
    Math.round(
      (new Date(endIso).getTime() - new Date(startIso).getTime()) / 60000,
    ),
  )
}

export function formatDurationMinutes(
  durationMinutes: number,
  locale = 'en-GB',
): string {
  const day = 24 * 60
  const hour = 60
  const unit =
    durationMinutes >= day
      ? 'day'
      : durationMinutes >= hour
        ? 'hour'
        : 'minute'
  const divisor = unit === 'day' ? day : unit === 'hour' ? hour : 1
  const count = Math.max(1, Math.floor(durationMinutes / divisor))

  return new Intl.NumberFormat(locale, {
    style: 'unit',
    unit,
    unitDisplay: 'long',
  }).format(count)
}

export type EventCountdown = {
  count: number
  unit: 'day' | 'hour' | 'minute'
}

export function getEventCountdown(
  startIso: string,
  now: Date = new Date(),
): EventCountdown | null {
  const millisecondsUntilStart =
    new Date(startIso).getTime() - now.getTime()
  if (!Number.isFinite(millisecondsUntilStart)) {
    throw new RangeError('Event start time must be a valid ISO timestamp')
  }
  if (millisecondsUntilStart <= 0) return null

  const hour = 60 * 60 * 1000
  const day = 24 * hour

  if (millisecondsUntilStart >= day) {
    return { count: Math.floor(millisecondsUntilStart / day), unit: 'day' }
  }
  if (millisecondsUntilStart >= hour) {
    return { count: Math.floor(millisecondsUntilStart / hour), unit: 'hour' }
  }
  return {
    count: Math.max(1, Math.floor(millisecondsUntilStart / 60000)),
    unit: 'minute',
  }
}

/**
 * Formats relative date labels like "Today", "Yesterday", "Mon", or "9 Mar".
 */
export function formatRelativeLabel(
  isoDate: string,
  now: Date = new Date(),
): string {
  const target = new Date(isoDate)
  const startOfToday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate(),
  ).getTime()
  const startOfTarget = new Date(
    target.getFullYear(),
    target.getMonth(),
    target.getDate(),
  ).getTime()
  const diffDays = Math.round((startOfToday - startOfTarget) / 86400000)

  if (diffDays === 0) return 'Today'
  if (diffDays === 1) return 'Yesterday'
  if (diffDays > 1 && diffDays < 7) {
    return new Intl.DateTimeFormat('en-GB', { weekday: 'short' }).format(target)
  }
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
  }).format(target)
}

export function formatShortDueDate(isoDate: string | null): string {
  if (!isoDate) return 'No due date'
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
  }).format(new Date(isoDate))
}

/**
 * Derives event phase from startAt / endAt instead of storing it in the DB.
 */
export function getEventPhase(
  startAt: string,
  endAt: string,
  now: Date = new Date(),
): EventPhase {
  const nowMs = now.getTime()
  const startMs = new Date(startAt).getTime()
  const endMs = new Date(endAt).getTime()

  if (nowMs < startMs) return 'upcoming'
  if (nowMs <= endMs) return 'live'
  return 'ended'
}
