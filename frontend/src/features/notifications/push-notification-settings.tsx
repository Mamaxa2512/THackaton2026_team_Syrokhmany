import { useEffect, useState } from 'react'
import {
  disablePushNotifications,
  enablePushNotifications,
  getPushSetupStatus,
} from '@/shared/api/push'
import { Button } from '@/shared/ui/button'

const SETUP_MESSAGES = {
  'not-configured': 'Push notifications are not configured on this server.',
  'https-required': 'Push notifications require a secure HTTPS connection.',
  'install-required':
    'On iPhone or iPad, add DT Events to your Home Screen and open the installed app to enable push (iOS/iPadOS 16.4 or newer).',
  unsupported: 'This browser does not support Web Push notifications.',
} as const

export function PushNotificationSettings() {
  const setupStatus = getPushSetupStatus()
  const [isSubscribed, setIsSubscribed] = useState<boolean | null>(null)
  const [isPending, setIsPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    if (setupStatus !== 'ready') return

    void navigator.serviceWorker.ready
      .then((registration) => registration.pushManager.getSubscription())
      .then((subscription) => {
        if (active) setIsSubscribed(Boolean(subscription))
      })
      .catch((cause: unknown) => {
        if (active) {
          setIsSubscribed(false)
          setError(
            cause instanceof Error
              ? cause.message
              : "Could not check this device's push subscription.",
          )
        }
      })

    return () => {
      active = false
    }
  }, [setupStatus])

  const handleToggle = async () => {
    setIsPending(true)
    setError(null)
    try {
      if (isSubscribed) {
        await disablePushNotifications()
        setIsSubscribed(false)
      } else {
        await enablePushNotifications()
        setIsSubscribed(true)
      }
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : 'Could not update push notifications on this device.',
      )
    } finally {
      setIsPending(false)
    }
  }

  return (
    <section
      aria-labelledby="push-notification-heading"
      className="space-y-3 rounded-[16px] border border-border bg-background p-4"
    >
      <div>
        <h3
          id="push-notification-heading"
          className="text-[15px] font-semibold text-foreground"
        >
          Push notifications on this device
        </h3>
        <p className="mt-1 text-[13px] text-muted-foreground" aria-live="polite">
          {setupStatus === 'ready'
            ? isSubscribed === null
              ? 'Checking this device...'
              : isSubscribed
                ? 'Push notifications are enabled on this device.'
                : 'Get event updates even when DT Events is closed.'
            : SETUP_MESSAGES[setupStatus]}
        </p>
      </div>

      {setupStatus === 'ready' && (
        <Button
          type="button"
          variant={isSubscribed ? 'secondary' : 'primary'}
          disabled={isPending || isSubscribed === null}
          onClick={() => void handleToggle()}
        >
          {isPending
            ? 'Updating...'
            : isSubscribed
              ? 'Turn off on this device'
              : 'Enable push notifications'}
        </Button>
      )}

      {error && (
        <p role="alert" className="text-[13px] text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
