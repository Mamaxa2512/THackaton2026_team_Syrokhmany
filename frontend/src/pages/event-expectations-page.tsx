import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useMyEventExpectation,
  useSetMyEventExpectation,
} from '@/features/events/use-participation'
import { useEventDetail } from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function EventExpectationsPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: user, isPending: userPending } = useCurrentUser()
  const { data: event, isPending: eventPending, isError: eventError } =
    useEventDetail(slug)
  const expectationQuery = useMyEventExpectation(slug, Boolean(user))
  const saveMutation = useSetMyEventExpectation(slug)
  const [draft, setDraft] = useState<{ slug: string; value: string } | null>(null)
  const expectation =
    draft?.slug === slug
      ? draft.value
      : (expectationQuery.data?.expectation ?? '')

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await saveMutation.mutateAsync(expectation)
      setDraft(null)
      showToast('Your event expectation was saved privately.', 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : 'Could not save your expectation.',
        'error',
      )
    }
  }

  if (userPending || eventPending) {
    return (
      <ScreenLayout headerVariant="back" title="My expectations">
        <div className="mt-4 h-40 animate-pulse rounded-[16px] bg-surface" />
      </ScreenLayout>
    )
  }

  if (!user) {
    return (
      <ScreenLayout headerVariant="back" title="My expectations">
        <div className="mt-6 space-y-4 rounded-[18px] bg-surface p-5 text-center">
          <h2 className="text-[20px] font-bold">Sign in to save your goals</h2>
          <p className="text-[14px] text-muted-foreground">
            Your expectations are private to your account.
          </p>
          <Button
            variant="primary"
            fullWidth
            onClick={() =>
              navigate(
                `/auth?next=${encodeURIComponent(`/events/${slug}/expectations`)}`,
              )
            }
          >
            Sign in with email
          </Button>
        </div>
      </ScreenLayout>
    )
  }

  if (eventError || !event) {
    return (
      <ScreenLayout headerVariant="back" title="My expectations">
        <p role="alert" className="mt-4 rounded-[14px] bg-surface p-4 text-sm">
          Event not found or no longer available.
        </p>
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="My expectations"
      tabRole="attendee"
      eventSlug={slug}
    >
      <form onSubmit={handleSubmit} className="space-y-4 pt-2">
        <div>
          <h2 className="text-[20px] font-bold">{event.title}</h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Note what you hope to learn, experience, or achieve. Only you can see this.
          </p>
        </div>

        {expectationQuery.isError && (
          <p role="alert" className="rounded-[14px] bg-surface p-4 text-sm">
            {expectationQuery.error instanceof ApiError
              ? expectationQuery.error.message
              : 'Could not load your expectation.'}
          </p>
        )}

        <Textarea
          label="What do you hope to get from this event?"
          rows={6}
          maxLength={2000}
          value={expectation}
          onChange={(e) => setDraft({ slug, value: e.target.value })}
          placeholder="For example: learn about accessible design and meet people working on it."
          disabled={expectationQuery.isPending}
        />
        <p className="text-right text-[12px] text-muted-foreground">
          {expectation.length}/2000
        </p>
        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={!expectation.trim() || saveMutation.isPending || expectationQuery.isPending}
        >
          {saveMutation.isPending ? 'Saving...' : 'Save my expectations'}
        </Button>
      </form>
    </ScreenLayout>
  )
}
