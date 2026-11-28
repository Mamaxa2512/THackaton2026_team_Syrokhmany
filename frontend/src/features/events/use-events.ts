import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { EventFeedbackPayload, UpdateChannelKey } from '@/entities/domain'
import {
  checkInParticipant,
  getEventAttendance,
  setEventStaffPresence,
  setMyEventStaffPresence,
  undoCheckInParticipant,
} from '@/shared/api/attendance'
import {
  cancelEventRegistration,
  createEvent,
  createEventTask,
  getEventFeedbackSummary,
  getEventBySlug,
  inviteTeammate,
  listEventTasks,
  listMyEvents,
  registerForEvent,
  sendEventNotification,
  submitEventFeedback,
  updateEvent,
  updateEventTask,
  type EventWritePayload,
  type SendNotificationPayload,
  type TaskCreatePayload,
  type TaskUpdatePayload,
} from '@/shared/api/events'
import {
  getEventUpdates,
  toggleAgendaSelection,
  updateEventChannelPreference,
} from '@/shared/api/plan'
import { USE_MOCK_API } from '@/shared/api/config'
import { listMyManagedOrganizers } from '@/shared/api/organizers'
import { noteFoldersKey } from '@/features/notes/use-notes'

export const eventsKeys = {
  all: ['events'] as const,
  detail: (slug: string) => ['events', 'detail', slug] as const,
  tasks: (slug: string) => ['events', 'tasks', slug] as const,
  updates: (slug: string) => ['events', 'updates', slug] as const,
  attendance: (slug: string) => ['events', 'attendance', slug] as const,
  feedbackSummary: (eventId: string) => ['events', 'feedback-summary', eventId] as const,
}

export function useMyOrganizers(enabled: boolean) {
  return useQuery({
    queryKey: ['organizers', 'mine'],
    queryFn: listMyManagedOrganizers,
    enabled,
  })
}

export function useMyEvents() {
  return useQuery({
    queryKey: eventsKeys.all,
    queryFn: listMyEvents,
  })
}

export function useEventDetail(slug: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.detail(slug ?? ''),
    queryFn: () => getEventBySlug(slug ?? ''),
    enabled: Boolean(slug),
  })
}

export function useCreateEvent() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: EventWritePayload) => createEvent(payload),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
      void queryClient.invalidateQueries({ queryKey: noteFoldersKey })
      queryClient.setQueryData(eventsKeys.detail(created.slug), created)
    },
  })
}

export function useUpdateEvent(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: Partial<EventWritePayload>) =>
      updateEvent(slug, payload),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
      queryClient.setQueryData(eventsKeys.detail(slug), updated)
      queryClient.setQueryData(eventsKeys.detail(updated.slug), updated)
    },
  })
}

export function useRegisterForEvent(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => registerForEvent(slug),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
      void queryClient.invalidateQueries({ queryKey: noteFoldersKey })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.attendance(slug) })
      queryClient.setQueryData(eventsKeys.detail(slug), updated)
    },
  })
}

export function useCancelRegistration(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => cancelEventRegistration(slug),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.attendance(slug) })
      queryClient.setQueryData(eventsKeys.detail(slug), updated)
    },
  })
}

export function useToggleAgendaSelection(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (agendaItemId: string) =>
      toggleAgendaSelection(slug, agendaItemId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
    },
  })
}

export function useEventUpdates(slug: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.updates(slug ?? ''),
    queryFn: () => getEventUpdates(slug ?? ''),
    enabled: Boolean(slug) && USE_MOCK_API,
  })
}

export function useToggleUpdateChannel(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      channel,
      enabled,
    }: {
      channel: UpdateChannelKey
      enabled: boolean
    }) => updateEventChannelPreference(slug, channel, enabled),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.updates(slug) })
    },
  })
}

export function useSendEventNotification(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: SendNotificationPayload) =>
      sendEventNotification(slug, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.updates(slug) })
    },
  })
}

export function useEventTasks(slug: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.tasks(slug ?? ''),
    queryFn: () => listEventTasks(slug ?? ''),
    enabled: Boolean(slug),
  })
}

export function useCreateEventTask(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: TaskCreatePayload) => createEventTask(slug, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.tasks(slug) })
    },
  })
}

export function useUpdateEventTask(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      taskId,
      payload,
    }: {
      taskId: string
      payload: TaskUpdatePayload
    }) => updateEventTask(slug, taskId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.tasks(slug) })
    },
  })
}

export function useInviteTeammate(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, roleLabel }: { email: string; roleLabel: string }) =>
      inviteTeammate(slug, email, roleLabel),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.attendance(slug) })
    },
  })
}

export function useSubmitFeedback(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: EventFeedbackPayload) =>
      submitEventFeedback(slug, payload),
    onSuccess: (feedback) => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.feedbackSummary(feedback.eventId),
      })
    },
  })
}

export function useEventFeedbackSummary(eventId: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.feedbackSummary(eventId ?? ''),
    queryFn: () => getEventFeedbackSummary(eventId ?? ''),
    enabled: Boolean(eventId),
  })
}

export function useEventAttendance(slug: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.attendance(slug ?? ''),
    queryFn: () => getEventAttendance(slug ?? ''),
    enabled: Boolean(slug),
  })
}

export function useCheckInParticipant(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { registrationId?: string; passCode?: string }) =>
      checkInParticipant(slug, payload),
    onSuccess: (result) => {
      queryClient.setQueryData(eventsKeys.attendance(slug), result.summary)
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
    },
  })
}

export function useUndoCheckIn(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (registrationId: string) =>
      undoCheckInParticipant(slug, registrationId),
    onSuccess: (summary) => {
      queryClient.setQueryData(eventsKeys.attendance(slug), summary)
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
    },
  })
}

export function useSetEventStaffPresence(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { userId: string; checkedIn: boolean }) =>
      setEventStaffPresence(slug, payload.userId, payload.checkedIn),
    onSuccess: (summary) => {
      queryClient.setQueryData(eventsKeys.attendance(slug), summary)
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
    },
  })
}

export function useSetMyEventStaffPresence(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (checkedIn: boolean) => setMyEventStaffPresence(slug, checkedIn),
    onSuccess: (summary) => {
      queryClient.setQueryData(eventsKeys.attendance(slug), summary)
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
    },
  })
}
