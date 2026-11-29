import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import type {
  CalendarConnectionStatus,
  CalendarProvider,
} from '@/entities/domain'
import { ApiError } from '@/shared/api/client'
import { useTranslation } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'
import { formatLocalDateTime } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import {
  calendarConnectionsKey,
  useCalendarConnections,
  useDisconnectCalendarConnection,
  useStartCalendarConnection,
  useUpdateCalendarConnection,
} from './use-calendar-connections'

const PROVIDERS: CalendarProvider[] = ['GOOGLE', 'MICROSOFT']

const STATUS_CLASSES: Record<CalendarConnectionStatus, string> = {
  ACTIVE: 'bg-success-surface text-success',
  REAUTH_REQUIRED: 'bg-warning-surface text-warning-foreground',
  ERROR: 'bg-destructive/15 text-destructive',
  REVOKED: 'bg-secondary text-muted-foreground',
}

function providerName(
  provider: CalendarProvider,
  labels: { google: string; microsoft: string },
): string {
  return provider === 'GOOGLE' ? labels.google : labels.microsoft
}

export function CalendarConnections() {
  const t = useTranslation()
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [notice] = useState<'connected' | 'error' | null>(() => {
    const outcome = searchParams.get('calendar')
    if (outcome === 'connected') return 'connected'
    return outcome === null ? null : 'error'
  })
  const [confirmingId, setConfirmingId] = useState<string | null>(null)
  const [deleteCalendar, setDeleteCalendar] = useState(false)

  const connectionsQuery = useCalendarConnections()
  const startMutation = useStartCalendarConnection()
  const updateMutation = useUpdateCalendarConnection()
  const disconnectMutation = useDisconnectCalendarConnection()

  useEffect(() => {
    const outcome = searchParams.get('calendar')
    if (outcome === null) return

    void queryClient.invalidateQueries({ queryKey: calendarConnectionsKey })

    const next = new URLSearchParams(searchParams)
    next.delete('calendar')
    next.delete('reason')
    setSearchParams(next, { replace: true })
  }, [queryClient, searchParams, setSearchParams])

  const connections = connectionsQuery.data ?? []
  const providersInUse = new Set(
    connections
      .filter((connection) => connection.status !== 'REVOKED')
      .map((connection) => connection.provider),
  )
  const bothProvidersConnected =
    providersInUse.has('GOOGLE') && providersInUse.has('MICROSOFT')

  const connect = (provider: CalendarProvider) => {
    startMutation.mutate(provider, {
      onSuccess: ({ authorizationUrl }) => {
        window.location.assign(authorizationUrl)
      },
    })
  }

  const confirmDisconnect = () => {
    if (confirmingId === null) return
    disconnectMutation.mutate(
      { connectionId: confirmingId, deleteCalendar },
      {
        onSuccess: () => {
          setConfirmingId(null)
          setDeleteCalendar(false)
        },
      },
    )
  }

  const heading = (
    <>
      <h2 className="text-lg font-semibold">{t.calendar.title}</h2>
      <p className="text-sm text-muted-foreground">{t.calendar.description}</p>
    </>
  )

  if (connectionsQuery.isPending) {
    return (
      <section className="space-y-3" aria-busy="true">
        {heading}
        <p className="text-sm text-muted-foreground">{t.app.loading}</p>
      </section>
    )
  }

  if (connectionsQuery.isError) {
    const unauthenticated =
      connectionsQuery.error instanceof ApiError &&
      connectionsQuery.error.status === 401
    return (
      <section className="space-y-3">
        {heading}
        <p role="alert" className="text-sm text-destructive">
          {unauthenticated ? t.calendar.signInRequired : t.calendar.loadError}
        </p>
        {!unauthenticated && (
          <Button variant="outline" onClick={() => void connectionsQuery.refetch()}>
            {t.calendar.retry}
          </Button>
        )}
      </section>
    )
  }

  return (
    <section className="space-y-4">
      {heading}

      {notice === 'connected' && (
        <p
          role="status"
          className="rounded-lg border border-success/30 bg-success-surface p-3 text-sm text-success"
        >
          {t.calendar.connectedNotice}
        </p>
      )}
      {notice === 'error' && (
        <p
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
        >
          {t.calendar.errorNotice}
        </p>
      )}

      {bothProvidersConnected && (
        <p
          role="alert"
          className="rounded-lg border border-warning-foreground/30 bg-warning-surface p-3 text-sm text-warning-foreground"
        >
          {t.calendar.bothProvidersWarning}
        </p>
      )}

      <p className="rounded-lg border border-border bg-card p-3 text-xs text-muted-foreground">
        {t.calendar.hint}
      </p>

      {connections.length === 0 && (
        <p className="text-sm text-muted-foreground">{t.calendar.noConnections}</p>
      )}

      <ul className="space-y-3">
        {connections.map((connection) => (
          <li
            key={connection.id}
            className="space-y-3 rounded-lg border border-border bg-card p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-medium">
                  {providerName(connection.provider, {
                    google: t.calendar.googleName,
                    microsoft: t.calendar.microsoftName,
                  })}
                </p>
                <p className="break-all text-sm text-muted-foreground">
                  {t.calendar.connectedAs}: {connection.account}
                </p>
              </div>
              <span
                className={cn(
                  'rounded-full px-2 py-1 text-xs font-medium',
                  STATUS_CLASSES[connection.status],
                )}
              >
                {statusLabel(connection.status, t)}
              </span>
            </div>

            {connection.status === 'REAUTH_REQUIRED' && (
              <p role="alert" className="text-sm text-warning-foreground">
                {t.calendar.reauthBanner}
              </p>
            )}
            {connection.status === 'ERROR' && (
              <p role="alert" className="text-sm text-destructive">
                {t.calendar.errorBanner}
              </p>
            )}
            {connection.missingEventCount > 0 && (
              <p role="alert" className="text-sm text-warning-foreground">
                {t.calendar.missingEvents}
              </p>
            )}

            <p className="text-xs text-muted-foreground">
              {t.calendar.lastSynced}:{' '}
              {connection.lastSyncedAt
                ? formatLocalDateTime(connection.lastSyncedAt)
                : t.calendar.neverSynced}
            </p>

            <div className="flex flex-wrap items-center gap-3">
              {connection.status === 'REAUTH_REQUIRED' && (
                <Button
                  variant="primary"
                  onClick={() => connect(connection.provider)}
                  disabled={startMutation.isPending}
                >
                  {t.calendar.reconnect}
                </Button>
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  role="switch"
                  aria-checked={connection.syncEnabled}
                  aria-label={
                    connection.syncEnabled
                      ? t.calendar.disableSync
                      : t.calendar.enableSync
                  }
                  disabled={
                    updateMutation.isPending ||
                    connection.status === 'REVOKED'
                  }
                  onClick={() =>
                    updateMutation.mutate({
                      connectionId: connection.id,
                      syncEnabled: !connection.syncEnabled,
                    })
                  }
                  className="relative inline-flex h-11 w-12 shrink-0 items-center rounded-full border border-border bg-secondary p-1 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50"
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      'block h-8 w-8 rounded-full bg-primary transition-transform',
                      connection.syncEnabled && 'translate-x-3',
                    )}
                  />
                </button>
                <span className="text-sm">{t.calendar.syncEnabled}</span>
              </div>

              <Button
                variant="outline"
                onClick={() => {
                  setConfirmingId(connection.id)
                  setDeleteCalendar(false)
                }}
                disabled={connection.status === 'REVOKED'}
              >
                {t.calendar.disconnect}
              </Button>
            </div>

            {confirmingId === connection.id && (
              <div
                role="group"
                aria-label={t.calendar.confirmDisconnect}
                className="space-y-3 rounded-lg border border-border p-3"
              >
                <p className="text-sm">{t.calendar.confirmDisconnect}</p>
                <label className="flex min-h-11 items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={deleteCalendar}
                    onChange={(event) => setDeleteCalendar(event.target.checked)}
                    className="h-5 w-5"
                  />
                  {t.calendar.deleteCalendar}
                </label>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="ghost"
                    onClick={() => {
                      setConfirmingId(null)
                      setDeleteCalendar(false)
                    }}
                  >
                    {t.calendar.cancel}
                  </Button>
                  <Button
                    variant="primary"
                    onClick={confirmDisconnect}
                    disabled={disconnectMutation.isPending}
                  >
                    {t.calendar.disconnect}
                  </Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>

      <div className="flex flex-col gap-2 sm:flex-row">
        {PROVIDERS.filter((provider) => !providersInUse.has(provider)).map(
          (provider) => (
            <Button
              key={provider}
              variant="outline"
              onClick={() => connect(provider)}
              disabled={startMutation.isPending}
            >
              {provider === 'GOOGLE'
                ? t.calendar.connectGoogle
                : t.calendar.connectMicrosoft}
            </Button>
          ),
        )}
      </div>

      {startMutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {t.calendar.errorNotice}
        </p>
      )}
      {updateMutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {t.calendar.errorNotice}
        </p>
      )}
      {disconnectMutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {t.calendar.errorNotice}
        </p>
      )}
    </section>
  )
}

function statusLabel(
  status: CalendarConnectionStatus,
  t: ReturnType<typeof useTranslation>,
): string {
  switch (status) {
    case 'ACTIVE':
      return t.calendar.statusActive
    case 'REAUTH_REQUIRED':
      return t.calendar.statusReauth
    case 'ERROR':
      return t.calendar.statusError
    case 'REVOKED':
      return t.calendar.statusRevoked
  }
}
