import { Bell, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useMatch, useNavigate } from 'react-router-dom'
import type { EventUpdateMessage } from '@/entities/domain'
import { useEventUpdates } from '@/features/events/use-events'
import { useTranslation } from '@/shared/i18n'

interface QueuedAnnouncement {
  eventSlug: string
  message: EventUpdateMessage
}

export function EventAnnouncementPopup() {
  const eventPathMatch = useMatch('/events/:slug/*')
  const eventRootMatch = useMatch('/events/:slug')
  const eventSlug =
    eventPathMatch?.params.slug ?? eventRootMatch?.params.slug
  const { data } = useEventUpdates(eventSlug)
  const navigate = useNavigate()
  const t = useTranslation()
  const seenByEvent = useRef(new Map<string, Set<string>>())
  const [queue, setQueue] = useState<QueuedAnnouncement[]>([])
  const notification = queue[0]

  useEffect(() => {
    if (!eventSlug || !data) return

    const announcements = data.messages.filter(
      (message) => message.channel === 'announcements',
    )
    let seen = seenByEvent.current.get(eventSlug)

    if (!seen) {
      seen = new Set(announcements.map((message) => message.id))
      seenByEvent.current.set(eventSlug, seen)
      return
    }

    const newAnnouncements = announcements.filter(
      (message) => !seen.has(message.id),
    )

    if (!data.preferences.announcements) {
      newAnnouncements.forEach((message) => seen.add(message.id))
      return
    }

    newAnnouncements.forEach((message) => seen.add(message.id))
    if (newAnnouncements.length > 0) {
      setQueue((current) => [
        ...current,
        ...newAnnouncements
          .reverse()
          .map((message) => ({ eventSlug, message })),
      ])
    }
  }, [data, eventSlug])

  if (!notification) return null

  const dismiss = () => setQueue((current) => current.slice(1))

  return (
    <div className="pt-safe pointer-events-none fixed inset-x-0 top-0 z-[60] mx-auto max-w-[430px] px-4">
      <section
        aria-live="polite"
        className="glass-toast pointer-events-auto rounded-[18px] border border-white/20 p-4 text-white shadow-xl backdrop-blur-xl"
        role="status"
      >
        <div className="flex items-start gap-3">
          <Bell
            aria-hidden="true"
            className="mt-0.5 h-5 w-5 shrink-0 text-[#F472B6]"
          />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-bold">
              {notification.message.title ??
                t.eventAnnouncementPopup.title}
            </p>
            <p className="mt-1 max-h-36 overflow-y-auto whitespace-pre-wrap text-sm leading-relaxed text-white/90">
              {notification.message.body}
            </p>
          </div>
          <button
            type="button"
            aria-label={t.eventAnnouncementPopup.dismiss}
            className="inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full text-white/70 transition-colors hover:bg-white/15 hover:text-white"
            onClick={dismiss}
          >
            <X aria-hidden="true" className="h-4 w-4" />
          </button>
        </div>
        <button
          type="button"
          className="mt-3 min-h-11 w-full cursor-pointer rounded-xl bg-white/15 px-3 text-sm font-semibold text-white transition-colors hover:bg-white/25"
          onClick={() => {
            navigate(
              `/events/${encodeURIComponent(notification.eventSlug)}/updates`,
            )
            dismiss()
          }}
        >
          {t.eventAnnouncementPopup.viewUpdates}
        </button>
      </section>
    </div>
  )
}
