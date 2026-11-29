import type { Organizer, OrganizerRole } from '@/entities/domain'
import { getCurrentUser } from '@/shared/api/auth'
import { getManagedOrganizerIds } from '@/shared/api/backend-events'
import { apiRequest } from '@/shared/api/client'

export interface OrganizerInvitation {
  id: string
  organizerId: string
  userId: string
  role: OrganizerRole
  createdAt: string
  expiresAt: string
  acceptedAt: string | null
}

export interface OrganizerCreatePayload {
  name: string
  slug: string
}

async function listMyOrganizers(): Promise<Organizer[]> {
  const organizers: Organizer[] = []
  let offset = 0

  while (true) {
    const page = await apiRequest<Organizer[]>(
      `/users/me/organizers?limit=100&offset=${offset}`,
    )
    organizers.push(...page)
    if (page.length < 100) return organizers
    offset += page.length
  }
}

export async function listMyManagedOrganizers(): Promise<Organizer[]> {
  const [organizers, user] = await Promise.all([
    listMyOrganizers(),
    getCurrentUser(),
  ])
  const managedIds = await getManagedOrganizerIds(
    organizers.map((organizer) => organizer.id),
    user,
  )
  return organizers.filter((organizer) => managedIds.has(organizer.id))
}

export async function createOrganizer(
  payload: OrganizerCreatePayload,
): Promise<Organizer> {
  return apiRequest<Organizer>('/organizers', {
    method: 'POST',
    body: payload,
  })
}

export async function inviteOrganizerMember(
  organizerId: string,
  email: string,
): Promise<OrganizerInvitation> {
  return apiRequest<OrganizerInvitation>(
    `/organizers/${encodeURIComponent(organizerId)}/invitations`,
    {
      method: 'POST',
      body: { email, role: 'MEMBER' },
    },
  )
}

export async function acceptOrganizerInvitation(
  invitationId: string,
  token: string,
): Promise<OrganizerInvitation> {
  return apiRequest<OrganizerInvitation>(
    `/invitations/${encodeURIComponent(invitationId)}`,
    {
      method: 'PATCH',
      body: { status: 'ACCEPTED', token },
    },
  )
}
