import {
  Coffee,
  ExternalLink,
  Gift,
  MapPin,
  MessageCircle,
  Target,
  Utensils,
} from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import type { PerkCategory } from '@/entities/domain'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCancelRegistration,
  useEventDetail,
  useEventFeedbackSummary,
  useRegisterForEvent,
} from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
import {
  formatEventDateSpan,
  formatTimeInTimezone,
  getEventPhase,
  getShortTimezoneName,
} from '@/shared/lib/date'
import { getGoogleMapsSearchUrl } from '@/shared/lib/maps'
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

function PerkIcon({ category }: { category: PerkCategory }) {
  if (category === 'DRINK') {
    return <Coffee className="h-4 w-4 text-primary" aria-hidden="true" />
  }
  if (category === 'FOOD') {
    return <Utensils className="h-4 w-4 text-primary" aria-hidden="true" />
  }
  return <Gift className="h-4 w-4 text-primary" aria-hidden="true" />
}

export function EventOverviewPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: user } = useCurrentUser()
  const { data: event, isPending, isError } = useEventDetail(slug)
  const { data: feedbackSummary } = useEventFeedbackSummary(event?.id)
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
        <div className="card-elevated mt-8 space-y-4 rounded-[18px] border border-black/[0.045] bg-surface p-6 text-center">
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
  const activePerks = event.perks.filter((p) => p.isActive)
  const mapsUrl = event.venue
    ? getGoogleMapsSearchUrl(event.venue.name, event.venue.address)
    : null

  const handleRegister = async () => {
    if (!user) {
      navigate(`/auth?next=${encodeURIComponent(`/events/${event.slug}`)}`)
      return
    }
    await registerMutation.mutateAsync()
    showToast(
      USE_MOCK_API ? 'You are registered! Notes folder created.' : 'You are registered!',
      'success',
    )
  }

  const handleCancel = async () => {
    await cancelMutation.mutateAsync()
    showToast('Registration cancelled')
  }

  const handleExportPdf = () => {
    exportAgendaAsPrintablePdf(event, event.agenda)
    showToast('Prepared agenda for PDF export', 'success')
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
      <div className="relative flex h-[180px] w-full items-end overflow-hidden bg-gradient-to-br from-primary via-[#C80066] to-[#18181B] p-4">
        {event.coverUrl ? (
          <img
            src={event.coverUrl}
            alt={event.title}
            className="absolute inset-0 h-full w-full object-cover"
          />
        ) : (
          <span className="glass-toast rounded-full px-3 py-1 text-[12px] font-medium text-white/95">
            {event.organizer?.name ?? 'Deutsche Telekom Events'}
          </span>
        )}
      </div>

      <div className="space-y-4 px-4 pt-5">
        {isCancelled && (
          <div
            role="alert"
            className="rounded-[14px] border border-destructive/30 bg-destructive/10 px-4 py-3 text-[14px] font-medium text-destructive"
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
            <span className="inline-flex h-7 items-center rounded-full border border-border/70 bg-surface px-3 text-[12px] font-medium text-muted-foreground">
              {TYPE_LABELS[event.type] ?? event.type}
            </span>
            {event.agenda.length > 0 && (
              <span className="inline-flex h-7 items-center rounded-full border border-border/70 bg-surface px-3 text-[12px] font-medium text-muted-foreground">
                {event.agenda.length} sessions
              </span>
            )}
          </div>
        </div>

        {feedbackSummary && feedbackSummary.overallRatingCount > 0 && (
          <section
            aria-label="Event and organizer ratings"
            className="card-elevated flex flex-wrap gap-x-6 gap-y-2 rounded-[16px] border border-black/[0.045] bg-surface p-4 text-[14px]"
          >
            <p>
              <span className="font-semibold">Event rating</span>{' '}
              {feedbackSummary.averageOverallRating?.toFixed(1)} / 5 ·{' '}
              {feedbackSummary.overallRatingCount}
            </p>
            <p>
              <span className="font-semibold">Organizer rating</span>{' '}
              {feedbackSummary.averageOrganizerRating?.toFixed(1)} / 5 ·{' '}
              {feedbackSummary.organizerRatingCount}
            </p>
          </section>
        )}

        <section className="card-elevated space-y-3.5 rounded-[18px] border border-black/[0.045] bg-surface p-4">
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
            {event.venue?.address && (
              <p className="mt-0.5 text-[14px] text-muted-foreground">
                {event.venue.address}
              </p>
            )}
            {mapsUrl && (
              <a
                href={mapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-flex min-h-11 items-center gap-2 text-[14px] font-semibold text-primary hover:underline"
              >
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
                Open in Google Maps
              </a>
            )}
          </div>

          <div>
            <p className="text-[13px] text-muted-foreground">Your time</p>
            <p className="mt-0.5 text-[15px] font-semibold text-foreground">
              Shown in {tzShort}, detected from your device
            </p>
          </div>
        </section>

        <section className="card-elevated space-y-2 rounded-[18px] border border-black/[0.045] bg-surface p-4">
          <h3 className="text-[15px] font-bold text-foreground">
            About this event
          </h3>
          <p className="text-[15px] leading-relaxed text-muted-foreground">
            {event.description}
          </p>
        </section>

        {activePerks.length > 0 && (
          <section className="space-y-2.5">
            <h3 className="text-[16px] font-bold text-foreground">
              On-site perks
            </h3>
            <div className="space-y-2.5">
              {activePerks.map((perk) => (
                <div
                  key={perk.id}
                  className="card-elevated flex items-start gap-3 rounded-[16px] border border-black/[0.045] bg-surface p-3.5"
                >
                  <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[10px] bg-primary-soft">
                    <PerkIcon category={perk.category} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-[15px] font-bold text-foreground">
                      {perk.name}
                    </p>
                    {perk.description && (
                      <p className="mt-0.5 text-[13px] leading-snug text-muted-foreground">
                        {perk.description}
                      </p>
                    )}
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[12px] text-muted-foreground">
                      {perk.locationNote && (
                        <span className="inline-flex items-center gap-1">
                          <MapPin className="h-3 w-3" aria-hidden="true" />
                          {perk.locationNote}
                        </span>
                      )}
                      {perk.sizes && perk.sizes.length > 0 && (
                        <span>Sizes: {perk.sizes.join(', ')}</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        <div className="space-y-3 pt-2">
          {!isCancelled && phase !== 'ended' && (
            <>
              {event.isRegistered ? (
                <div className="card-elevated flex items-center justify-between rounded-[14px] border border-black/[0.045] bg-surface px-4 py-3">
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

          <Button
            variant="primary"
            fullWidth
            onClick={() => navigate(`/events/${event.slug}/schedule`)}
          >
            Open schedule ({event.agenda.length})
          </Button>

          <Button
            variant="secondary"
            fullWidth
            onClick={() => navigate(`/events/${event.slug}/expectations`)}
          >
            <Target className="h-4 w-4" aria-hidden="true" />
            Set my expectations
          </Button>

          <Button
            variant="secondary"
            fullWidth
            onClick={() => navigate(`/events/${event.slug}/questions`)}
          >
            <MessageCircle className="h-4 w-4" aria-hidden="true" />
            Report an event issue
          </Button>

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
