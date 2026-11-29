import {
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  LogIn,
  MapPin,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import type { UserEventItem } from '@/entities/domain'
import { useCurrentUser } from '@/features/auth/use-auth'
import { useMyEvents } from '@/features/events/use-events'
import { USE_MOCK_API } from '@/shared/api/config'
import { formatEventDateSpan, getEventPhase } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { EventCard } from '@/shared/ui/event-card'
import { PwaInstallBanner } from '@/shared/ui/pwa-install-banner'
import { ScreenLayout } from '@/shared/ui/screen-layout'

export function HomePage() {
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const { data: events = [], isPending } = useMyEvents()
  const featuredEvent = events[0]
  const remainingEvents = featuredEvent ? events.slice(1) : events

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
      <div className="space-y-6 pt-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="mb-1 text-[10px] font-bold tracking-[0.16em] text-primary uppercase">
              Discover · For you
            </p>
            <h1 className="text-[32px] leading-none font-bold tracking-tight text-foreground">
              Find your next moment.
            </h1>
            <p className="mt-2 hidden max-w-xl text-[14px] text-muted-foreground sm:block">
              Discover events, build a personal plan, and keep every follow-up close by.
            </p>
          </div>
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

        <div className="grid gap-3 sm:grid-cols-2 sm:max-w-2xl">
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

        {isPending && (
          <div
            role="status"
            aria-label="Loading your events"
            className="h-[280px] animate-pulse rounded-[24px] bg-surface"
          />
        )}

        {!isPending && featuredEvent && (
          <button
            type="button"
            onClick={() => handleOpenEvent(featuredEvent)}
            className="group relative isolate grid min-h-[300px] w-full cursor-pointer overflow-hidden rounded-[24px] bg-gradient-to-br from-[#251b2b] via-[#5a1640] to-primary p-6 text-left text-white shadow-[0_22px_55px_rgba(74,14,53,0.2)] transition-transform duration-200 hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary md:min-h-[330px] md:grid-cols-[minmax(0,1.3fr)_minmax(240px,0.7fr)] md:items-center md:p-9"
          >
            <span
              aria-hidden="true"
              className="absolute -top-32 -right-20 -z-10 h-96 w-96 rounded-full border-[44px] border-white/[0.06] transition-transform duration-500 group-hover:scale-105"
            />
            <span
              aria-hidden="true"
              className="absolute right-[20%] bottom-[-12rem] -z-10 h-96 w-96 rounded-full bg-primary/30 blur-3xl"
            />
            <div className="relative max-w-2xl">
              <span className="inline-flex rounded-full border border-white/25 bg-white/10 px-3 py-1 text-[10px] font-bold tracking-wide text-white/90 uppercase backdrop-blur">
                Featured event ·{' '}
                {featuredEvent.venue?.name ??
                  featuredEvent.venue?.city ??
                  'Online'}
              </span>
              <h2 className="mt-5 max-w-xl text-[28px] leading-tight font-bold tracking-tight sm:text-[34px] md:text-[40px]">
                {featuredEvent.title}
              </h2>
              {featuredEvent.description && (
                <p className="mt-3 line-clamp-2 max-w-xl text-[13px] leading-relaxed text-white/75 sm:text-[14px]">
                  {featuredEvent.description}
                </p>
              )}
              <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] font-medium text-white/85 sm:text-[12px]">
                <span className="inline-flex items-center gap-2">
                  <CalendarDays className="h-4 w-4" aria-hidden="true" />
                  {formatEventDateSpan(
                    featuredEvent.startAt,
                    featuredEvent.endAt,
                    featuredEvent.timezone,
                  )}
                </span>
                <span className="inline-flex items-center gap-2">
                  <MapPin className="h-4 w-4" aria-hidden="true" />
                  {featuredEvent.venue?.city ??
                    featuredEvent.venue?.name ??
                    'Online'}
                </span>
              </div>
              <span className="mt-6 inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 text-[13px] font-bold text-[#3a1930] shadow-sm transition-colors group-hover:bg-white/90">
                Explore the event
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </span>
            </div>
            <div className="relative mt-6 hidden justify-self-end md:block">
              <div className="w-56 rounded-2xl border border-white/20 bg-white/10 p-5 shadow-xl backdrop-blur-md">
                <span className="text-[10px] font-semibold tracking-[0.14em] text-white/65 uppercase">
                  Event at a glance
                </span>
                <p className="mt-3 text-[14px] leading-snug font-semibold">
                  {formatEventDateSpan(
                    featuredEvent.startAt,
                    featuredEvent.endAt,
                    featuredEvent.timezone,
                  )}
                </p>
                <p className="mt-4 border-t border-white/15 pt-3 text-[11px] text-white/70">
                  {featuredEvent.status === 'PUBLISHED'
                    ? 'Published event'
                    : featuredEvent.status}
                </p>
              </div>
            </div>
          </button>
        )}

        <section className="space-y-3 pt-1" aria-labelledby="your-events-heading">
          <h2
            id="your-events-heading"
            className="text-[18px] font-semibold tracking-tight text-foreground"
          >
            {featuredEvent ? 'More of your events' : 'Your events'}
          </h2>

          {!isPending && events.length === 0 && (
            <div className="rounded-[20px] border border-black/[0.045] bg-surface p-7 text-center text-[14px] text-muted-foreground shadow-sm">
              No events yet. Create your first event or join via QR code.
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            {remainingEvents.map((event) => {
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
