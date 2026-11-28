import { useTranslation } from '@/shared/i18n'
import { getUserTimezone } from '@/shared/lib/date'
import { CalendarConnections } from '@/features/calendar/calendar-connections'

export function ProfilePage() {
  const t = useTranslation()
  const timezone = getUserTimezone()

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h1 className="text-2xl font-bold tracking-tight">
          {t.pages.profileTitle}
        </h1>
        <p className="text-sm text-muted-foreground">
          {t.pages.profileDescription}
        </p>
        <div className="rounded-lg border border-border bg-card p-4 text-sm">
          <span className="text-muted-foreground">
            {t.pages.detectedTimezone}:{' '}
          </span>
          <span className="font-medium">{timezone}</span>
        </div>
      </section>

      <CalendarConnections />
    </div>
  )
}
