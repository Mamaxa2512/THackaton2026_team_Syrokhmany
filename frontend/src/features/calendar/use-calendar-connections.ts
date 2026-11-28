import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { CalendarConnection, CalendarProvider } from '@/entities/domain'
import type { ApiError } from '@/shared/api/client'
import {
  disconnectCalendarConnection,
  listCalendarConnections,
  startCalendarConnection,
  updateCalendarConnection,
  type CalendarAuthorization,
} from '@/shared/api/calendar'

export const calendarConnectionsKey = ['calendar-connections'] as const

export function useCalendarConnections() {
  return useQuery<CalendarConnection[], ApiError>({
    queryKey: calendarConnectionsKey,
    queryFn: listCalendarConnections,
    retry: false,
  })
}

export function useStartCalendarConnection() {
  return useMutation<CalendarAuthorization, ApiError, CalendarProvider>({
    mutationFn: startCalendarConnection,
  })
}

export function useUpdateCalendarConnection() {
  const queryClient = useQueryClient()
  return useMutation<
    CalendarConnection,
    ApiError,
    { connectionId: string; syncEnabled: boolean }
  >({
    mutationFn: ({ connectionId, syncEnabled }) =>
      updateCalendarConnection(connectionId, syncEnabled),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: calendarConnectionsKey })
    },
  })
}

export function useDisconnectCalendarConnection() {
  const queryClient = useQueryClient()
  return useMutation<
    void,
    ApiError,
    { connectionId: string; deleteCalendar: boolean }
  >({
    mutationFn: ({ connectionId, deleteCalendar }) =>
      disconnectCalendarConnection(connectionId, deleteCalendar),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: calendarConnectionsKey })
    },
  })
}
