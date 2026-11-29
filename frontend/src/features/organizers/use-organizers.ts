import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { Organizer } from '@/entities/domain'
import {
  acceptOrganizerInvitation,
  createOrganizer,
  inviteOrganizerMember,
  type OrganizerCreatePayload,
} from '@/shared/api/organizers'

export const myOrganizersKey = ['organizers', 'mine'] as const

export function useCreateOrganizer() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: OrganizerCreatePayload) => createOrganizer(payload),
    onSuccess: (organizer) => {
      queryClient.setQueryData<Organizer[]>(myOrganizersKey, (current) => [
        ...(current ?? []),
        organizer,
      ])
    },
  })
}

export function useInviteOrganizerMember(organizerId: string) {
  return useMutation({
    mutationFn: (email: string) => inviteOrganizerMember(organizerId, email),
  })
}

export function useAcceptOrganizerInvitation() {
  return useMutation({
    mutationFn: ({
      invitationId,
      token,
    }: {
      invitationId: string
      token: string
    }) => acceptOrganizerInvitation(invitationId, token),
  })
}
