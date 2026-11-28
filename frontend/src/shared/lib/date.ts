import type { EventPhase } from '@/entities/domain'

/**
 * Detects the user's IANA timezone from the browser (e.g. "Europe/Bratislava").
 */
export function getUserTimezone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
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
