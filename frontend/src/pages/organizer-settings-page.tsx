import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import type { EventRole } from '@/entities/domain'
import {
  useAddEventStaff,
  useEventDetail,
  useEventStaff,
  useInviteTeammate,
} from '@/features/events/use-events'
import { useInviteOrganizerMember } from '@/features/organizers/use-organizers'
import { USE_MOCK_API } from '@/shared/api/config'
import { DEFAULT_EVENT_TIMEZONE } from '@/shared/lib/date'
import { Avatar } from '@/shared/ui/avatar'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

const ROLE_OPTIONS = [
  'Owner',
  'Staff · Speakers',
  'Staff · Venue',
  'Staff · Ops',
]

const EVENT_ROLE_OPTIONS: Array<{ value: EventRole; label: string }> = [
  { value: 'LEAD', label: 'Event lead' },
  { value: 'STAFF', label: 'Staff' },
  { value: 'VOLUNTEER', label: 'Volunteer' },
  { value: 'SPEAKER', label: 'Speaker' },
]

const EVENT_ROLE_LABELS: Record<EventRole, string> = {
  LEAD: 'Event lead',
  STAFF: 'Staff',
  VOLUNTEER: 'Volunteer',
  SPEAKER: 'Speaker',
}

const STATUS_DISPLAY: Record<string, string> = {
  DRAFT: 'Draft',
  PUBLISHED: 'Published',
  CANCELLED: 'Cancelled',
}

export function OrganizerSettingsPage() {
  const { slug = '' } = useParams()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const eventStaffQuery = useEventStaff(event?.id)
  const addEventStaffMutation = useAddEventStaff(event?.id ?? '', slug)
  const inviteMutation = useInviteTeammate(slug)
  const inviteOrganizerMemberMutation = useInviteOrganizerMember(
    event?.organizer?.id ?? '',
  )

  const [inviteOpen, setInviteOpen] = useState(false)
  const [staffOpen, setStaffOpen] = useState(false)
  const [email, setEmail] = useState('')
  const [roleLabel, setRoleLabel] = useState('Staff · Venue')
  const [staffEmail, setStaffEmail] = useState('')
  const [staffRole, setStaffRole] = useState<EventRole>('STAFF')
  const [staffRoleLabel, setStaffRoleLabel] = useState('')

  const handleInvite = async (e: FormEvent) => {
    e.preventDefault()
    const trimmedEmail = email.trim()
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      showToast('Enter a valid email address.', 'error')
      return
    }

    try {
      if (USE_MOCK_API) {
        const member = await inviteMutation.mutateAsync({
          email: trimmedEmail,
          roleLabel,
        })
        showToast(`Invited ${member.name} as ${member.roleLabel}`, 'success')
      } else {
        if (!event?.organizer?.id) {
          throw new Error('Could not find the organizer team for this event.')
        }
        await inviteOrganizerMemberMutation.mutateAsync(trimmedEmail)
        showToast(`A one-time join link was sent to ${trimmedEmail}.`, 'success')
      }
      setEmail('')
      setInviteOpen(false)
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not invite this teammate.',
        'error',
      )
    }
  }

  const handleAddStaff = async (e: FormEvent) => {
    e.preventDefault()
    if (!event?.id) {
      showToast('Could not find this event.', 'error')
      return
    }
    const trimmedEmail = staffEmail.trim()
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      showToast('Enter a valid email address.', 'error')
      return
    }

    try {
      const member = await addEventStaffMutation.mutateAsync({
        email: trimmedEmail,
        role: staffRole,
        ...(staffRoleLabel.trim() ? { roleLabel: staffRoleLabel.trim() } : {}),
      })
      showToast(`Added ${member.name ?? member.email} to event staff.`, 'success')
      setStaffEmail('')
      setStaffRole('STAFF')
      setStaffRoleLabel('')
      setStaffOpen(false)
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not add event staff.',
        'error',
      )
    }
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Settings"
      tabRole="organizer"
      activeTab="settings"
      eventSlug={slug}
      bottomAction={event?.id ? (
        <Button
          variant="secondary"
          fullWidth
          onClick={() => setStaffOpen(true)}
        >
          Add event staff
        </Button>
      ) : undefined}
    >
      <div className="space-y-5 pt-2">
        <section className="space-y-2.5" aria-labelledby="event-settings-heading">
          <h2
            id="event-settings-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Event
          </h2>
          <div className="space-y-3.5 rounded-[18px] bg-surface p-4 text-[15px]">
            <div className="flex items-center justify-between gap-2">
              <span className="text-muted-foreground">Visibility</span>
              <span className="font-semibold text-foreground">
                {STATUS_DISPLAY[event?.status ?? 'PUBLISHED'] ?? 'Published'}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-muted-foreground">Timezone</span>
              <span className="font-semibold text-foreground">
                {event?.timezone ?? DEFAULT_EVENT_TIMEZONE}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-muted-foreground">Capacity</span>
              <span className="font-semibold text-foreground">
                {event?.capacity ?? '—'}
              </span>
            </div>
          </div>
        </section>

        <section className="space-y-2.5" aria-labelledby="team-settings-heading">
          <h2
            id="team-settings-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Team
          </h2>
          <div className="space-y-3.5 rounded-[18px] bg-surface p-4">
            {(eventStaffQuery.data ?? []).map((member) => (
              <div
                key={member.userId}
                className="flex items-center justify-between gap-3"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <Avatar
                    name={member.name ?? member.email}
                    size={32}
                  />
                  <div className="min-w-0">
                    <span className="block truncate text-[15px] font-bold text-foreground">
                      {member.name ?? member.email}
                    </span>
                    {member.name && (
                      <span className="block truncate text-[12px] text-muted-foreground">
                        {member.email}
                      </span>
                    )}
                  </div>
                </div>
                <span className="shrink-0 text-[13px] text-muted-foreground">
                  {member.roleLabel ?? EVENT_ROLE_LABELS[member.role]}
                </span>
              </div>
            ))}
            {eventStaffQuery.isPending && (
              <p className="text-[13px] text-muted-foreground">
                Loading event staff…
              </p>
            )}
            {eventStaffQuery.isError && (
              <p role="alert" className="text-[13px] text-destructive">
                {eventStaffQuery.error instanceof Error
                  ? eventStaffQuery.error.message
                  : 'Could not load event staff.'}
              </p>
            )}
            {!eventStaffQuery.isPending &&
              !eventStaffQuery.isError &&
              eventStaffQuery.data?.length === 0 && (
                <p className="text-[13px] text-muted-foreground">
                  No event staff assigned yet.
                </p>
              )}
            {(USE_MOCK_API || event?.organizer?.id) && (
              <Button
                type="button"
                variant="ghost"
                fullWidth
                onClick={() => setInviteOpen(true)}
              >
                Invite organizer teammate
              </Button>
            )}
          </div>
        </section>
      </div>

      <BottomSheet
        open={inviteOpen}
        title="Invite organizer teammate"
        onClose={() => setInviteOpen(false)}
      >
        <form onSubmit={handleInvite} className="space-y-4">
          <Input
            label="Teammate email"
            type="email"
            placeholder="colleague@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoFocus
          />
          {USE_MOCK_API ? (
            <div className="space-y-2">
              <span className="block text-[13px] font-medium text-muted-foreground">
                Role
              </span>
              <div className="flex flex-wrap gap-2">
                {ROLE_OPTIONS.map((role) => (
                  <Chip
                    key={role}
                    active={roleLabel === role}
                    onClick={() => setRoleLabel(role)}
                  >
                    {role}
                  </Chip>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-[12px] text-muted-foreground">
              This grants access to the organizer team and its events. The
              one-time link expires after a limited time.
            </p>
          )}
          <Button
            type="submit"
            variant="primary"
            fullWidth
            disabled={
              !email.includes('@') ||
              inviteMutation.isPending ||
              inviteOrganizerMemberMutation.isPending
            }
          >
            {inviteMutation.isPending || inviteOrganizerMemberMutation.isPending
              ? 'Sending invite...'
              : USE_MOCK_API
                ? 'Send invitation'
                : 'Send team invite'}
          </Button>
        </form>
      </BottomSheet>

      <BottomSheet
        open={staffOpen}
        title="Add event staff"
        onClose={() => setStaffOpen(false)}
      >
        <form onSubmit={handleAddStaff} className="space-y-4">
          <Input
            label="Staff email"
            type="email"
            placeholder="colleague@example.com"
            value={staffEmail}
            onChange={(e) => setStaffEmail(e.target.value)}
            autoFocus
          />
          <div className="space-y-1.5">
            <label
              htmlFor="event-staff-role"
              className="block text-[13px] font-medium text-muted-foreground"
            >
              Access role
            </label>
            <select
              id="event-staff-role"
              value={staffRole}
              onChange={(e) => setStaffRole(e.target.value as EventRole)}
              className="min-h-[48px] w-full rounded-[12px] border border-input-border bg-surface/90 px-4 py-3 text-[15px] text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              {EVENT_ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <Input
            label="Role label (optional)"
            placeholder="Venue team"
            maxLength={100}
            value={staffRoleLabel}
            onChange={(e) => setStaffRoleLabel(e.target.value)}
          />
          <p className="text-[12px] text-muted-foreground">
            Access is limited to this event. The person must sign in with this
            email; adding them does not send an email notification.
          </p>
          <Button
            type="submit"
            variant="primary"
            fullWidth
            disabled={
              !staffEmail.includes('@') || addEventStaffMutation.isPending
            }
          >
            {addEventStaffMutation.isPending ? 'Adding staff…' : 'Add staff member'}
          </Button>
        </form>
      </BottomSheet>
    </ScreenLayout>
  )
}
