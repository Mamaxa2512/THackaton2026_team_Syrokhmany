import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { useEventDetail, useInviteTeammate } from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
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

const STATUS_DISPLAY: Record<string, string> = {
  DRAFT: 'Draft',
  PUBLISHED: 'Published',
  CANCELLED: 'Cancelled',
}

export function OrganizerSettingsPage() {
  const { slug = '' } = useParams()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const inviteMutation = useInviteTeammate(slug)

  const [inviteOpen, setInviteOpen] = useState(false)
  const [email, setEmail] = useState('')
  const [roleLabel, setRoleLabel] = useState('Staff · Venue')

  const handleInvite = async (e: FormEvent) => {
    e.preventDefault()
    if (!email.trim() || !email.includes('@')) return
    const member = await inviteMutation.mutateAsync({ email, roleLabel })
    setEmail('')
    setInviteOpen(false)
    showToast(`Invited ${member.name} as ${member.roleLabel}`, 'success')
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Settings"
      tabRole="organizer"
      activeTab="settings"
      eventSlug={slug}
      bottomAction={USE_MOCK_API ? (
        <Button
          variant="secondary"
          fullWidth
          onClick={() => setInviteOpen(true)}
        >
          Invite teammate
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
                {event?.timezone ?? 'Europe/Berlin'}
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
            {(event?.team ?? []).map((member) => (
              <div
                key={member.id}
                className="flex items-center justify-between gap-3"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <Avatar
                    initials={member.name === 'You' ? 'ME' : undefined}
                    name={member.name}
                    size={32}
                  />
                  <span className="truncate text-[16px] font-bold text-foreground">
                    {member.name}
                  </span>
                </div>
                <span
                  className={
                    member.isOwner
                      ? 'shrink-0 text-[14px] font-semibold text-primary'
                      : 'shrink-0 text-[14px] text-muted-foreground'
                  }
                >
                  {member.roleLabel}
                </span>
              </div>
            ))}
            {!USE_MOCK_API && (
              <p className="text-[13px] text-muted-foreground">
                Event staff management is not supported by the connected
                backend yet.
              </p>
            )}
          </div>
        </section>
      </div>

      <BottomSheet
        open={inviteOpen}
        title="Invite teammate"
        onClose={() => setInviteOpen(false)}
      >
        <form onSubmit={handleInvite} className="space-y-4">
          <Input
            label="Teammate email"
            type="email"
            placeholder="colleague@telekom.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoFocus
          />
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
          <p className="text-[12px] text-muted-foreground">
            Owner sees all team events. Staff only gets access to this event.
          </p>
          <Button
            type="submit"
            variant="primary"
            fullWidth
            disabled={!email.includes('@') || inviteMutation.isPending}
          >
            {inviteMutation.isPending ? 'Sending invite...' : 'Send invitation'}
          </Button>
        </form>
      </BottomSheet>
    </ScreenLayout>
  )
}
