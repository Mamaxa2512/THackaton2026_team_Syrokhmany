import { useTranslation } from '@/shared/i18n'

export function MyPlanPage() {
  const t = useTranslation()

  return (
    <section className="space-y-3">
      <h1 className="text-2xl font-bold tracking-tight">
        {t.pages.myPlanTitle}
      </h1>
      <p className="text-sm text-muted-foreground">
        {t.pages.myPlanDescription}
      </p>
    </section>
  )
}
