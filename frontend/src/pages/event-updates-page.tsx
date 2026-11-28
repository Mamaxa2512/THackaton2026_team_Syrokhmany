import { useParams } from 'react-router-dom'
import type { UpdateChannelKey } from '@/entities/domain'
import {
  useEventUpdates,
  useToggleUpdateChannel,
} from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
import { formatRelativeLabel, formatTimeInTimezone, getUserTimezone } from '@/shared/lib/date'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { Switch } from '@/shared/ui/switch'
import { useToast } from '@/shared/ui/toast'

const CHANNELS: Array<{
  key: UpdateChannelKey
  title: string
  description: string
}> = [
  {
    key: 'scheduleChanges',
    title: 'Schedule changes',
    description: 'Room and time updates for sessions in your plan',
  },
  {
    key: 'reminders',
    title: 'Reminders',
    description: '10 minutes before sessions in your plan',
  },
  {
    key: 'announcements',
    title: 'Announcements',
    description: 'General news from organizers',
  },
  {
    key: 'partnersOffers',
    title: 'Partners & offers',
    description: 'Sponsored updates, marked as Partner',
  },
]

const CHANNEL_LABEL: Record<UpdateChannelKey, string> = {
  scheduleChanges: 'Schedule changes',
  reminders: 'Reminders',
  announcements: 'Announcements',
  partnersOffers: 'Partner',
}

export function EventUpdatesPage() {
  const { slug = '' } = useParams()
  const { showToast } = useToast()
  const { data, isPending } = useEventUpdates(slug)
  const toggleChannel = useToggleUpdateChannel(slug)
  const userTz = getUserTimezone()

  const handleToggle = (channel: UpdateChannelKey, enabled: boolean) => {
    toggleChannel.mutate(
      { channel, enabled },
      {
        onSuccess: () => {
          showToast(
            `${CHANNEL_LABEL[channel]} ${enabled ? 'enabled' : 'muted'}`,
          )
        },
      },
    )
  }

  const formatMessageTime = (iso: string) => {
    const label = formatRelativeLabel(iso)
    if (label === 'Today') {
      return formatTimeInTimezone(iso, userTz)
    }
    return label
  }

  if (!USE_MOCK_API) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Updates"
        tabRole="attendee"
        activeTab="updates"
        eventSlug={slug}
      >
        <p
          role="status"
          className="mt-4 rounded-[16px] bg-surface p-4 text-[14px] text-muted-foreground"
        >
          Event update feeds and preferences are not supported by the connected
          backend yet.
        </p>
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Updates"
      tabRole="attendee"
      activeTab="updates"
      eventSlug={slug}
    >
      <div className="space-y-5 pt-2">
        <section className="space-y-2.5" aria-labelledby="channels-heading">
          <h2
            id="channels-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Channels
          </h2>

          <div className="space-y-2.5">
            {CHANNELS.map((channel) => {
              const checked = data?.preferences[channel.key] ?? true
              return (
                <div
                  key={channel.key}
                  className="flex items-center justify-between gap-3 rounded-[16px] bg-surface p-4"
                >
                  <div className="min-w-0">
                    <p className="text-[16px] font-bold text-foreground">
                      {channel.title}
                    </p>
                    <p className="mt-0.5 text-[13px] leading-snug text-muted-foreground">
                      {channel.description}
                    </p>
                  </div>
                  <Switch
                    checked={checked}
                    onChange={(next) => handleToggle(channel.key, next)}
                    ariaLabel={`Toggle ${channel.title}`}
                  />
                </div>
              )
            })}
          </div>
        </section>

        <section className="space-y-2.5" aria-labelledby="recent-heading">
          <h2
            id="recent-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Recent
          </h2>

          {isPending && (
            <div className="h-[88px] animate-pulse rounded-[16px] bg-surface" />
          )}

          {!isPending && data && data.messages.length === 0 && (
            <div className="rounded-[16px] bg-surface p-5 text-center text-[14px] text-muted-foreground">
              No updates yet. Important schedule changes appear here immediately.
            </div>
          )}

          <div className="space-y-2.5">
            {data?.messages.map((msg) => (
              <article
                key={msg.id}
                className="rounded-[16px] border border-border bg-background p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[13px] font-semibold text-primary">
                    {CHANNEL_LABEL[msg.channel]}
                  </span>
                  <span className="text-[13px] text-muted-foreground">
                    {formatMessageTime(msg.sentAt)}
                  </span>
                </div>
                <p className="mt-1.5 text-[15px] leading-snug text-foreground">
                  {msg.body}
                </p>
              </article>
            ))}
          </div>
        </section>
      </div>
    </ScreenLayout>
  )
}
