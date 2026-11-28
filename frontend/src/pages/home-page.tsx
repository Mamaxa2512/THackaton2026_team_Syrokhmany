import { CheckCircle2, LogIn } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { UserEventItem } from '@/entities/domain'
import { useCurrentUser } from '@/features/auth/use-auth'
import { useMyEvents } from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
import { getEventPhase } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { EventCard } from '@/shared/ui/event-card'
import { PwaInstallBanner } from '@/shared/ui/pwa-install-banner'
import { ScreenLayout } from '@/shared/ui/screen-layout'

export function HomePage() {
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const { data: events = [], isPending } = useMyEvents()

  const handleOpenEvent = (event: UserEventItem) => {
    if (event.role === 'ORGANIZER') {
      navigate(`/organizer/events/${event.slug}`)
      return
    }
    const phase = getEventPhase(event.startAt, event.endAt)
    if (phase === 'live' && event.status === 'PUBLISHED') {
      navigate(`/events/${event.slug}/now`)
      return
    }
    navigate(`/events/${event.slug}`)
  }

  return (
    <ScreenLayout headerVariant="home" tabRole="global" activeTab="home">
      <div className="space-y-4 pt-1">
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-[32px] leading-none font-bold tracking-tight text-foreground">
            Home
          </h1>
          {!user && (
            <button
              type="button"
              onClick={() => navigate('/auth')}
              className="inline-flex min-h-10 cursor-pointer items-center gap-1.5 rounded-full bg-primary-soft px-3.5 text-[13px] font-semibold text-primary hover:bg-primary-soft/80"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              Sign in
            </button>
          )}
        </div>

        <PwaInstallBanner />

        <div className="space-y-3">
          <Button
            variant="primary"
            fullWidth
            onClick={() => navigate('/organizer/events/new')}
          >
            Create event
          </Button>
          <Button
            variant="secondary"
            fullWidth
            onClick={() => navigate('/join')}
          >
            Join with QR code or link
          </Button>
        </div>

        <section className="space-y-3 pt-2" aria-labelledby="your-events-heading">
          <h2
            id="your-events-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Your events
          </h2>

          {isPending && (
            <div className="space-y-3">
              {[1, 2, 3].map((idx) => (
                <div
                  key={idx}
                  className="h-[112px] animate-pulse rounded-[18px] bg-surface"
                />
              ))}
            </div>
          )}

          {!isPending && events.length === 0 && (
            <div className="rounded-[18px] bg-surface p-6 text-center text-[14px] text-muted-foreground">
              No events yet. Create your first event or join via QR code.
            </div>
          )}

          <div className="space-y-3">
            {events.map((event) => {
              const phase = getEventPhase(event.startAt, event.endAt)
              const showFeedbackCta =
                USE_MOCK_API &&
                phase === 'ended' &&
                event.role === 'PARTICIPANT'

              return (
                <div key={event.id} className="space-y-2.5">
                  <EventCard
                    event={event}
                    onClick={() => handleOpenEvent(event)}
                  />

                  {showFeedbackCta && !event.feedbackSubmitted && (
                    <Button
                      variant="secondary"
                      fullWidth
                      onClick={() =>
                        navigate(`/events/${event.slug}/feedback`)
                      }
                    >
                      Share feedback
                    </Button>
                  )}

                  {showFeedbackCta && event.feedbackSubmitted && (
                    <div className="flex items-center gap-2 rounded-[12px] bg-emerald-50 px-4 py-2.5 text-[13px] font-medium text-emerald-900">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      <span>Thanks for your feedback</span>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </section>
      </div>
    </ScreenLayout>
  )
}
