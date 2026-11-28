import { useTranslation } from '@/shared/i18n'

export function EventsPage() {
  const t = useTranslation()

  return (
    <section className="space-y-3">
      <h1 className="text-2xl font-bold tracking-tight">
        {t.pages.eventsTitle}
      </h1>
      <p className="text-sm text-muted-foreground">
        {t.pages.eventsDescription}
      </p>
    </section>
  )
}
