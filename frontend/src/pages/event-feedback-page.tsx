import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import type { VenueRating } from '@/entities/domain'
import { useEventDetail, useSubmitFeedback } from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { formatEventDateSpan, formatTimeInTimezone } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { StarRating } from '@/shared/ui/star-rating'
import { useToast } from '@/shared/ui/toast'

const VENUE_OPTIONS: Array<{ value: VenueRating; label: string }> = [
  { value: 'GOOD', label: 'Good' },
  { value: 'OK', label: 'OK' },
  { value: 'POOR', label: 'Poor' },
]

export function EventFeedbackPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const submitMutation = useSubmitFeedback(slug)

  const [overallRating, setOverallRating] = useState(4)
  const [organizerRating, setOrganizerRating] = useState(4)
  const [venueRating, setVenueRating] = useState<VenueRating | null>('GOOD')
  const [sessionRatings, setSessionRatings] = useState<Record<string, number>>(
    {},
  )
  const [comment, setComment] = useState('')

  const handleSessionRating = (sessionId: string, rating: number) => {
    setSessionRatings((prev) => ({ ...prev, [sessionId]: rating }))
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await submitMutation.mutateAsync({
        overallRating,
        organizerRating,
        venueRating,
        sessionRatings,
        comment,
      })
      showToast('Thanks for your feedback!', 'success')
      navigate('/', { replace: true })
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : 'Could not submit feedback. Please try again.',
        'error',
      )
    }
  }

  const dateText = event
    ? formatEventDateSpan(event.startAt, event.endAt, event.timezone)
    : ''

  return (
    <ScreenLayout
      headerVariant="back"
      title="Feedback"
      tabRole="attendee"
      activeTab={null}
      eventSlug={slug}
    >
      <form onSubmit={handleSubmit} className="space-y-5 pt-2 pb-4">
        <div>
          <h2 className="text-[22px] font-bold tracking-tight text-foreground">
            {event?.title ?? 'Event feedback'}
          </h2>
          {event && (
            <p className="mt-1 text-[14px] text-muted-foreground">
              {dateText} · {event.venue?.city ?? 'Online'} · Ended
            </p>
          )}
        </div>

        <section className="flex flex-col items-center rounded-[18px] bg-surface px-4 py-5 text-center">
          <p className="text-[16px] font-bold text-foreground">
            How would you rate the event?
          </p>
          <StarRating
            value={overallRating}
            onChange={setOverallRating}
            size="lg"
            label="Overall event rating"
            className="mt-3"
          />
        </section>

        <section className="flex flex-col items-center rounded-[18px] bg-surface px-4 py-5 text-center">
          <p className="text-[16px] font-bold text-foreground">
            How would you rate the organizer?
          </p>
          <StarRating
            value={organizerRating}
            onChange={setOrganizerRating}
            size="lg"
            label="Organizer rating"
            className="mt-3"
          />
        </section>

        <section className="space-y-2.5">
          <p className="text-[16px] font-bold text-foreground">
            How was the venue?
          </p>
          <div className="flex flex-wrap gap-2">
            {VENUE_OPTIONS.map((opt) => (
              <Chip
                key={opt.value}
                active={venueRating === opt.value}
                onClick={() =>
                  setVenueRating(venueRating === opt.value ? null : opt.value)
                }
              >
                {opt.label}
              </Chip>
            ))}
          </div>
        </section>

        {event && event.agenda.length > 0 && (
          <section className="space-y-2.5">
            <p className="text-[14px] font-medium text-muted-foreground">
              Rate each session
            </p>
            <div className="space-y-2.5">
              {event.agenda.map((item) => (
                <div
                  key={item.id}
                  className="rounded-[16px] bg-surface p-4"
                >
                  <p className="text-[16px] font-bold text-foreground">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-[13px] text-muted-foreground">
                    {formatTimeInTimezone(item.timeSlot.startAt, event.timezone)}
                  </p>
                  <StarRating
                    value={sessionRatings[item.id] ?? 0}
                    onChange={(val) => handleSessionRating(item.id, val)}
                    label={`Rate ${item.title}`}
                    className="mt-2 -ml-1.5"
                  />
                </div>
              ))}
            </div>
          </section>
        )}

        <Input
          label="Anything we should change? (only organizers can see this)"
          placeholder="Short note for the organizers"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />

        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={submitMutation.isPending}
        >
          {submitMutation.isPending ? 'Sending...' : 'Send feedback'}
        </Button>
      </form>
    </ScreenLayout>
  )
}
