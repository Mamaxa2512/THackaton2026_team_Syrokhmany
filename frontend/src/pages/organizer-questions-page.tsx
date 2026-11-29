import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { useAnswerEventQuestion, useEventQuestionsForManager } from '@/features/events/use-participation'
import { useEventDetail } from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function OrganizerQuestionsPage() {
  const { slug = '' } = useParams()
  const { showToast } = useToast()
  const { data: event, isPending: eventPending } = useEventDetail(slug)
  const questionsQuery = useEventQuestionsForManager(slug, Boolean(event))
  const answerMutation = useAnswerEventQuestion(slug)
  const [answers, setAnswers] = useState<Record<string, string>>({})

  const handleAnswer = async (
    e: FormEvent,
    questionId: string,
    currentAnswer: string | null,
  ) => {
    e.preventDefault()
    const answer = answers[questionId] ?? currentAnswer ?? ''
    try {
      const updated = await answerMutation.mutateAsync({ questionId, answer })
      setAnswers((current) => ({ ...current, [questionId]: updated.answer ?? '' }))
      showToast('Response sent privately to the attendee.', 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError ? error.message : 'Could not send the response.',
        'error',
      )
    }
  }

  if (eventPending) {
    return (
      <ScreenLayout headerVariant="back" title="Attendee issue reports">
        <div className="mt-4 h-40 animate-pulse rounded-[16px] bg-surface" />
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Attendee issue reports"
      tabRole="organizer"
      activeTab="overview"
      eventSlug={slug}
    >
      <div className="space-y-4 pt-2">
        <div>
          <h2 className="text-[20px] font-bold">{event?.title ?? 'Event'}</h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Attendee reports and your responses are private to the attendee and
            your organizer team.
          </p>
        </div>

        {questionsQuery.isPending ? (
          <div className="h-24 animate-pulse rounded-[16px] bg-surface" />
        ) : questionsQuery.isError ? (
          <p role="alert" className="rounded-[14px] bg-surface p-4 text-sm">
            {questionsQuery.error instanceof ApiError
              ? questionsQuery.error.message
              : 'Could not load attendee issue reports.'}
          </p>
        ) : questionsQuery.data.length === 0 ? (
          <p className="rounded-[14px] bg-surface p-4 text-[14px] text-muted-foreground">
            No attendee issue reports yet.
          </p>
        ) : (
          <section aria-label="Attendee issue reports" className="space-y-3">
            {questionsQuery.data.map((item) => (
              <article key={item.id} className="space-y-3 rounded-[16px] bg-surface p-4">
                <div>
                  <p className="text-[12px] font-medium text-muted-foreground">
                    {item.userName ?? 'Attendee'}
                  </p>
                  <p className="mt-1 text-[15px] font-semibold">{item.question}</p>
                </div>
                <form
                  onSubmit={(e) => handleAnswer(e, item.id, item.answer)}
                  className="space-y-2"
                >
                  <Textarea
                    label="Private response"
                    rows={3}
                    maxLength={2000}
                    value={answers[item.id] ?? item.answer ?? ''}
                    onChange={(e) =>
                      setAnswers((current) => ({
                        ...current,
                        [item.id]: e.target.value,
                      }))
                    }
                    placeholder="Describe the action or response for this attendee..."
                    required
                  />
                  <Button
                    type="submit"
                    variant="secondary"
                    disabled={
                      !(answers[item.id] ?? item.answer ?? '').trim() ||
                      answerMutation.isPending
                    }
                  >
                    {answerMutation.isPending
                      ? 'Sending...'
                      : item.answer
                        ? 'Update response'
                        : 'Send response'}
                  </Button>
                </form>
              </article>
            ))}
          </section>
        )}
      </div>
    </ScreenLayout>
  )
}
