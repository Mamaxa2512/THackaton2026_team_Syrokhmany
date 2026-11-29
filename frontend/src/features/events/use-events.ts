import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type {
  AgendaItem,
  EventFeedbackPayload,
  UpdateChannelKey,
} from '@/entities/domain'
import {
  checkInParticipant,
  getEventAttendance,
  setEventStaffPresence,
  setMyEventStaffPresence,
  undoCheckInParticipant,
} from '@/shared/api/attendance'
import {
  addEventStaff,
  listEventStaff,
  type EventStaffCreatePayload,
} from '@/shared/api/event-staff'
import {
  assignSpeakerToSession,
  createAgendaItem,
  detachSpeakerFromSession,
  listEventSpeeches,
  listManagedAgenda,
  updateAgendaSessionSpeech,
  type AgendaItemCreatePayload,
  type SpeakerAssignmentPayload,
} from '@/shared/api/agenda'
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
import { listMyManagedOrganizers } from '@/shared/api/organizers'
import { noteFoldersKey } from '@/features/notes/use-notes'
import { myOrganizersKey } from '@/features/organizers/use-organizers'

export const eventsKeys = {
  all: ['events'] as const,
  detail: (slug: string) => ['events', 'detail', slug] as const,
  tasks: (slug: string) => ['events', 'tasks', slug] as const,
  updates: (slug: string) => ['events', 'updates', slug] as const,
  attendance: (slug: string) => ['events', 'attendance', slug] as const,
  agenda: (eventId: string) => ['events', 'agenda', eventId] as const,
  speeches: (eventId: string) => ['events', 'speeches', eventId] as const,
  staff: (eventId: string) => ['events', 'staff', eventId] as const,
  feedbackSummary: (eventId: string) => ['events', 'feedback-summary', eventId] as const,
}

export function useMyOrganizers(enabled: boolean) {
  return useQuery({
    queryKey: myOrganizersKey,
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

export function useManagedAgenda(eventId: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.agenda(eventId ?? ''),
    queryFn: () => listManagedAgenda(eventId ?? ''),
    enabled: Boolean(eventId),
  })
}

export function useEventSpeeches(eventId: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.speeches(eventId ?? ''),
    queryFn: () => listEventSpeeches(eventId ?? ''),
    enabled: Boolean(eventId),
  })
}

export function useUpdateAgendaSpeech(
  slug: string,
  eventId: string | undefined,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { sessionId: string; speechText: string | null }) => {
      if (!eventId) throw new Error('Could not find this event.')
      return updateAgendaSessionSpeech(payload.sessionId, payload.speechText)
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.speeches(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.agenda(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.detail(slug),
      })
    },
  })
}

export function useAssignEventSpeaker(
  slug: string,
  eventId: string | undefined,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { sessionId: string } & SpeakerAssignmentPayload) => {
      if (!eventId) throw new Error('Could not find this event.')
      return assignSpeakerToSession(payload.sessionId, payload)
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.speeches(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.agenda(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.detail(slug),
      })
    },
  })
}

export function useDetachEventSpeaker(
  slug: string,
  eventId: string | undefined,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { sessionId: string; speakerId: string }) => {
      if (!eventId) throw new Error('Could not find this event.')
      return detachSpeakerFromSession(payload.sessionId, payload.speakerId)
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.speeches(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.agenda(eventId ?? ''),
      })
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.detail(slug),
      })
    },
  })
}

export function useCreateAgendaItem(
  eventId: string | undefined,
  slug: string,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: AgendaItemCreatePayload) => {
      if (!eventId) throw new Error('Could not find this event.')
      return createAgendaItem(eventId, payload)
    },
    onSuccess: (created) => {
      queryClient.setQueryData<AgendaItem[]>(
        eventsKeys.agenda(eventId ?? ''),
        (current) =>
          [...(current ?? []), created].sort(
            (a, b) =>
              new Date(a.timeSlot.startAt).getTime() -
                new Date(b.timeSlot.startAt).getTime() ||
              a.order - b.order,
          ),
      )
      void queryClient.invalidateQueries({
        queryKey: eventsKeys.detail(slug),
      })
    },
  })
}

export function useEventStaff(eventId: string | undefined) {
  return useQuery({
    queryKey: eventsKeys.staff(eventId ?? ''),
    queryFn: () => listEventStaff(eventId ?? ''),
    enabled: Boolean(eventId),
  })
}

export function useAddEventStaff(eventId: string, slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: EventStaffCreatePayload) => {
      if (!eventId) throw new Error('Could not find this event.')
      return addEventStaff(eventId, payload)
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: eventsKeys.staff(eventId) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.detail(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.attendance(slug) })
      void queryClient.invalidateQueries({ queryKey: eventsKeys.all })
    },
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
    enabled: Boolean(slug),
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
