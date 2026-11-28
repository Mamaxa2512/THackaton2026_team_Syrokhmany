import type {
  CalendarConnection,
  CalendarProvider,
} from '@/entities/domain'
import { apiRequest } from './client'

export interface CalendarAuthorization {
  authorizationUrl: string
}

export function listCalendarConnections(): Promise<CalendarConnection[]> {
  return apiRequest<CalendarConnection[]>('/users/me/calendar-connections')
}

export function startCalendarConnection(
  provider: CalendarProvider,
): Promise<CalendarAuthorization> {
  return apiRequest<CalendarAuthorization>('/users/me/calendar-connections', {
    method: 'POST',
    body: { provider },
  })
}

export function updateCalendarConnection(
  connectionId: string,
  syncEnabled: boolean,
): Promise<CalendarConnection> {
  return apiRequest<CalendarConnection>(
    `/users/me/calendar-connections/${connectionId}`,
    {
      method: 'PATCH',
      body: { syncEnabled },
    },
  )
}

export function disconnectCalendarConnection(
  connectionId: string,
  deleteCalendar: boolean,
): Promise<void> {
  const query = deleteCalendar ? '?deleteCalendar=true' : ''
  return apiRequest<void>(
    `/users/me/calendar-connections/${connectionId}${query}`,
    { method: 'DELETE' },
  )
}
