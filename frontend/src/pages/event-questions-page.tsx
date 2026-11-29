import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCreateEventQuestion,
  useMyEventQuestions,
} from '@/features/events/use-participation'
import {
  useEventDetail,
  useRegisterForEvent,
} from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function EventQuestionsPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: user, isPending: userPending } = useCurrentUser()
  const { data: event, isPending: eventPending, isError: eventError } =
    useEventDetail(slug)
  const questionsQuery = useMyEventQuestions(slug, Boolean(user))
  const createMutation = useCreateEventQuestion(slug)
  const registerMutation = useRegisterForEvent(slug)
  const [question, setQuestion] = useState('')

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await createMutation.mutateAsync(question)
      setQuestion('')
      showToast('Your private issue report was sent to the organizers.', 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError ? error.message : 'Could not send your issue report.',
        'error',
      )
    }
  }

  const handleRegister = async () => {
    if (!user) {
      navigate(`/auth?next=${encodeURIComponent(`/events/${slug}/questions`)}`)
      return
    }
    try {
      await registerMutation.mutateAsync()
      showToast('You are registered for this event.', 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError ? error.message : 'Could not register for this event.',
        'error',
      )
    }
  }

  if (userPending || eventPending) {
    return (
      <ScreenLayout headerVariant="back" title="Report an issue">
        <div className="mt-4 h-40 animate-pulse rounded-[16px] bg-surface" />
      </ScreenLayout>
    )
  }

  if (!user) {
    return (
      <ScreenLayout headerVariant="back" title="Report an issue">
        <div className="mt-6 space-y-4 rounded-[18px] bg-surface p-5 text-center">
          <h2 className="text-[20px] font-bold">Sign in to report an issue</h2>
          <p className="text-[14px] text-muted-foreground">
            Your report and the organizer&apos;s response are private to you and
            the event team.
          </p>
          <Button
            variant="primary"
            fullWidth
            onClick={() =>
              navigate(`/auth?next=${encodeURIComponent(`/events/${slug}/questions`)}`)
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
      <ScreenLayout headerVariant="back" title="Report an issue">
        <p role="alert" className="mt-4 rounded-[14px] bg-surface p-4 text-sm">
          Event not found or no longer available.
        </p>
      </ScreenLayout>
    )
  }

  if (!event.isRegistered) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Report an issue"
        tabRole="attendee"
        eventSlug={slug}
      >
        <div className="mt-4 space-y-4 rounded-[18px] bg-surface p-5 text-center">
          <h2 className="text-[20px] font-bold">Register to report an event issue</h2>
          <p className="text-[14px] text-muted-foreground">
            Issue reports are private and can be sent by registered attendees.
          </p>
          <Button
            variant="primary"
            fullWidth
            disabled={registerMutation.isPending}
            onClick={handleRegister}
          >
            {registerMutation.isPending ? 'Registering...' : 'Register for free'}
          </Button>
        </div>
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Report an issue"
      tabRole="attendee"
      eventSlug={slug}
    >
      <div className="space-y-5 pt-2">
        <div>
          <h2 className="text-[20px] font-bold">{event.title}</h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Report problems with the venue, schedule, accessibility, or event
            experience. Your report and replies stay private to you and the
            event team.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3 rounded-[16px] bg-surface p-4">
          <Textarea
            label="What problem are you experiencing at this event?"
            rows={4}
            maxLength={2000}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Describe what happened, where, and when..."
            required
          />
          <Button
            type="submit"
            variant="primary"
            fullWidth
            disabled={!question.trim() || createMutation.isPending}
          >
            {createMutation.isPending ? 'Sending...' : 'Send private issue report'}
          </Button>
        </form>

        {questionsQuery.isPending ? (
          <div className="h-24 animate-pulse rounded-[16px] bg-surface" />
        ) : questionsQuery.isError ? (
          <p role="alert" className="rounded-[14px] bg-surface p-4 text-sm">
            {questionsQuery.error instanceof ApiError
              ? questionsQuery.error.message
              : 'Could not load your questions.'}
          </p>
        ) : questionsQuery.data.length === 0 ? (
          <p className="rounded-[14px] bg-surface p-4 text-[14px] text-muted-foreground">
            You have not reported an issue yet.
          </p>
        ) : (
          <section aria-label="Your issue reports" className="space-y-3">
            {questionsQuery.data.map((item) => (
              <article key={item.id} className="space-y-2 rounded-[16px] bg-surface p-4">
                <p className="text-[15px] font-semibold">{item.question}</p>
                <p className="text-[12px] text-muted-foreground">
                  {item.answeredAt ? 'Response from the organizers' : 'Waiting for organizer response'}
                </p>
                {item.answer && (
                  <p className="rounded-[12px] bg-background p-3 text-[14px] leading-relaxed">
                    {item.answer}
                  </p>
                )}
              </article>
            ))}
          </section>
        )}
      </div>
    </ScreenLayout>
  )
}
