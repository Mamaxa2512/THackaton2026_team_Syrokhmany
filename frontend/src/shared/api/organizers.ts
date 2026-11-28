import type { Organizer } from '@/entities/domain'
import { getCurrentUser } from '@/shared/api/auth'
import { getManagedOrganizerIds } from '@/shared/api/backend-events'
import { apiRequest } from '@/shared/api/client'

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
