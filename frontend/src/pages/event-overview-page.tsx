import { useNavigate, useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCancelRegistration,
  useEventDetail,
  useRegisterForEvent,
} from '@/features/events/use-events'
import {
  formatEventDateSpan,
  formatTimeInTimezone,
  getEventPhase,
  getShortTimezoneName,
} from '@/shared/lib/date'
import { exportAgendaAsPrintablePdf } from '@/shared/lib/export'
import { Button } from '@/shared/ui/button'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { StatusChip } from '@/shared/ui/status-chip'
import { useToast } from '@/shared/ui/toast'

const TYPE_LABELS: Record<string, string> = {
  CONFERENCE: 'Conference',
  HACKATHON: 'Hackathon',
  WORKSHOP: 'Workshop',
  GAMEJAM: 'Game Jam',
  MEETUP: 'Meetup',
  OTHER: 'Event',
}

export function EventOverviewPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: user } = useCurrentUser()
  const { data: event, isPending, isError } = useEventDetail(slug)
  const registerMutation = useRegisterForEvent(slug)
  const cancelMutation = useCancelRegistration(slug)

  if (isPending) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Event"
        tabRole="attendee"
        activeTab="info"
        eventSlug={slug}
      >
        <div className="space-y-4 pt-2">
          <div className="h-[180px] animate-pulse rounded-[16px] bg-surface" />
          <div className="h-[160px] animate-pulse rounded-[16px] bg-surface" />
        </div>
      </ScreenLayout>
    )
  }

  if (isError || !event) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Event"
        tabRole="global"
        activeTab="home"
      >
        <div className="mt-8 space-y-4 rounded-[18px] bg-surface p-6 text-center">
          <h2 className="text-[20px] font-bold">Event not found</h2>
          <p className="text-[14px] text-muted-foreground">
            Check the QR code or event link and try again.
          </p>
          <Button variant="primary" fullWidth onClick={() => navigate('/')}>
            Back to Home
          </Button>
        </div>
      </ScreenLayout>
    )
  }

  const phase = getEventPhase(event.startAt, event.endAt)
  const isCancelled = event.status === 'CANCELLED'
  const tzShort = getShortTimezoneName()
  const dateSpan = formatEventDateSpan(
    event.startAt,
    event.endAt,
    event.timezone,
  )
  const startTime = formatTimeInTimezone(event.startAt, event.timezone)
  const endTime = formatTimeInTimezone(event.endAt, event.timezone)

  const handleRegister = async () => {
    if (!user) {
      navigate(`/auth?next=${encodeURIComponent(`/events/${event.slug}`)}`)
      return
    }
    await registerMutation.mutateAsync()
    showToast('You are registered! Notes folder created.', 'success')
  }

  const handleCancel = async () => {
    await cancelMutation.mutateAsync()
    showToast('Registration cancelled')
  }

  const handleExportPdf = () => {
    exportAgendaAsPrintablePdf(event, event.agenda)
    showToast('Prepared agenda for PDF export')
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Event"
      tabRole="attendee"
      activeTab="info"
      eventSlug={event.slug}
      noHorizontalPadding
    >
      <div className="relative flex h-[180px] w-full items-end bg-primary p-4">
        {event.coverUrl ? (
          <img
            src={event.coverUrl}
            alt={event.title}
            className="absolute inset-0 h-full w-full object-cover"
          />
        ) : (
          <span className="text-[14px] font-medium text-white/90">
            Cover image
          </span>
        )}
      </div>

      <div className="space-y-4 px-4 pt-5">
        {isCancelled && (
          <div
            role="alert"
            className="rounded-[14px] border border-red-200 bg-red-50 px-4 py-3 text-[14px] font-medium text-destructive"
          >
            This event has been cancelled by the organizer.
          </div>
        )}

        <div className="space-y-3">
          <h2 className="text-[28px] leading-tight font-bold tracking-tight text-foreground">
            {event.title}
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip status={isCancelled ? 'cancelled' : phase} />
            <span className="inline-flex h-7 items-center rounded-full bg-surface px-3 text-[12px] font-medium text-muted-foreground">
              {TYPE_LABELS[event.type] ?? event.type}
            </span>
          </div>
        </div>

        <section className="space-y-3.5 rounded-[18px] bg-surface p-4">
          <div>
            <p className="text-[13px] text-muted-foreground">When</p>
            <p className="mt-0.5 text-[15px] font-semibold text-foreground">
              {dateSpan} · {startTime}–{endTime}
            </p>
          </div>

          <div>
            <p className="text-[13px] text-muted-foreground">Where</p>
            <p className="mt-0.5 text-[15px] font-semibold text-foreground">
              {event.venue
                ? `${event.venue.name}${event.venue.hall ? ` · ${event.venue.hall}` : ''}`
                : 'Online'}
            </p>
          </div>

          <div>
            <p className="text-[13px] text-muted-foreground">Your time</p>
            <p className="mt-0.5 text-[15px] font-semibold text-foreground">
              Shown in {tzShort}, detected from your device
            </p>
          </div>
        </section>

        <p className="text-[15px] leading-relaxed text-muted-foreground">
          {event.description}
        </p>

        <div className="space-y-3 pt-2">
          {!isCancelled && phase !== 'ended' && (
            <>
              {event.isRegistered ? (
                <div className="flex items-center justify-between rounded-[14px] bg-surface px-4 py-3">
                  <StatusChip status="registered" />
                  <button
                    type="button"
                    onClick={handleCancel}
                    disabled={cancelMutation.isPending}
                    className="cursor-pointer text-[13px] font-medium text-muted-foreground hover:text-destructive"
                  >
                    Cancel registration
                  </button>
                </div>
              ) : (
                <Button
                  variant="primary"
                  fullWidth
                  onClick={handleRegister}
                  disabled={registerMutation.isPending}
                >
                  {registerMutation.isPending
                    ? 'Registering...'
                    : 'Register for free'}
                </Button>
              )}
            </>
          )}

          <Button variant="secondary" fullWidth onClick={handleExportPdf}>
            Export agenda as PDF
          </Button>

          <p className="text-[13px] text-muted-foreground">
            Registration is free and personal to you.
          </p>
        </div>
      </div>
    </ScreenLayout>
  )
}
