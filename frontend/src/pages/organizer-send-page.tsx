import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import {
  useEventDetail,
  useSendEventNotification,
} from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SegmentedControl } from '@/shared/ui/segmented-control'
import { Switch } from '@/shared/ui/switch'
import { useToast } from '@/shared/ui/toast'

type AudienceMode = 'ALL_REGISTERED' | 'SESSION_PLANS'

export function OrganizerSendPage() {
  const { slug = '' } = useParams()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const sendMutation = useSendEventNotification(slug)

  const [audience, setAudience] = useState<AudienceMode>('ALL_REGISTERED')
  const [emailEnabled, setEmailEnabled] = useState(true)
  const [pushEnabled, setPushEnabled] = useState(true)
  const [message, setMessage] = useState('')

  const recipientCount =
    audience === 'ALL_REGISTERED'
      ? (event?.registeredCount ?? (USE_MOCK_API ? 824 : null))
      : (event?.inPlansCount ?? (USE_MOCK_API ? 412 : null))

  const canSend =
    message.trim().length > 0 &&
    (emailEnabled || pushEnabled) &&
    !sendMutation.isPending

  const handleSend = async (e: FormEvent) => {
    e.preventDefault()
    if (!canSend) return
    try {
      const result = await sendMutation.mutateAsync({
        audience,
        email: emailEnabled,
        webPush: pushEnabled,
        message,
      })
      showToast(
        `Announcement queued for ${result.recipientCount} attendees`,
        'success',
      )
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not queue the update.',
        'error',
      )
    }
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Announcements"
      tabRole="organizer"
      activeTab="send"
      eventSlug={slug}
      bottomAction={
        <Button
          variant="primary"
          fullWidth
          disabled={!canSend}
          onClick={handleSend}
        >
          {sendMutation.isPending
            ? 'Queueing announcement...'
            : recipientCount === null
              ? 'Queue announcement'
              : `Queue announcement for ${recipientCount} attendees`}
        </Button>
      }
    >
      <form onSubmit={handleSend} className="space-y-4 pt-2">
        <p className="text-[14px] leading-snug text-muted-foreground">
          Announcements appear in the event feed immediately. By default, the
          audience is all registered attendees. Email and Web Push deliveries
          respect attendee preferences; push requires an active subscription.
        </p>

        <div className="space-y-2">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Audience
          </span>
          <SegmentedControl<AudienceMode>
            ariaLabel="Notification audience"
            value={audience}
            onChange={setAudience}
            options={[
              { value: 'ALL_REGISTERED', label: 'All registered' },
              { value: 'SESSION_PLANS', label: 'Session plans' },
            ]}
          />
        </div>

        <div className="space-y-2.5">
          <div className="flex items-center justify-between rounded-[16px] bg-surface p-4">
            <span className="text-[16px] font-medium text-foreground">
              Email
            </span>
            <Switch
              checked={emailEnabled}
              onChange={setEmailEnabled}
              ariaLabel="Send via Email"
            />
          </div>

          <div className="flex items-center justify-between rounded-[16px] bg-surface p-4">
            <span className="text-[16px] font-medium text-foreground">
              Web Push (opted in)
            </span>
            <Switch
              checked={pushEnabled}
              onChange={setPushEnabled}
              ariaLabel="Send via Web Push"
            />
          </div>
        </div>

        <Textarea
          label="Announcement"
          rows={3}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Write an announcement for attendees..."
        />

        <section className="space-y-2">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Preview on attendee phone
          </span>
          <div className="flex items-start gap-3 rounded-[16px] border border-border bg-background p-3.5">
            <span
              aria-hidden="true"
              className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[8px] bg-primary text-[15px] font-bold text-white"
            >
              T
            </span>
            <div className="min-w-0">
              <p className="truncate text-[13px] font-bold text-foreground">
                {event?.title ?? 'Telekom Developer Day'} · Announcement
              </p>
              <p className="mt-0.5 text-[13px] leading-snug text-muted-foreground">
                {message.trim() || 'Your notification message preview...'}
              </p>
            </div>
          </div>
        </section>
      </form>
    </ScreenLayout>
  )
}
