import { apiRequest } from '@/shared/api/client'

export type PushSetupStatus =
  | 'ready'
  | 'not-configured'
  | 'https-required'
  | 'install-required'
  | 'unsupported'

function isAppleMobileDevice(): boolean {
  return (
    /iPhone|iPad|iPod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  )
}

export function getPushSetupStatus(): PushSetupStatus {
  if (typeof window === 'undefined') return 'unsupported'

  if (
    isAppleMobileDevice() &&
    !window.matchMedia('(display-mode: standalone)').matches
  ) {
    return 'install-required'
  }
  if (!window.isSecureContext) return 'https-required'
  if (
    !('serviceWorker' in navigator) ||
    !('PushManager' in window) ||
    !('Notification' in window)
  ) {
    return 'unsupported'
  }
  if (!(import.meta.env.VITE_VAPID_PUBLIC_KEY ?? '').trim()) {
    return 'not-configured'
  }
  return 'ready'
}

export function decodeVapidPublicKey(value: string): ArrayBuffer {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/')
  const normalized = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')
  const binary = window.atob(normalized)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index)
  }
  return bytes.buffer
}

function assertPushReady(): void {
  const status = getPushSetupStatus()
  if (status !== 'ready') {
    throw new Error(
      status === 'install-required'
        ? 'Install DT Events to your Home Screen and open it there to enable push notifications.'
        : status === 'https-required'
          ? 'Push notifications require a secure HTTPS connection.'
          : status === 'not-configured'
            ? 'Push notifications are not configured on this server.'
            : 'This browser does not support Web Push notifications.',
    )
  }
}

async function saveSubscription(
  subscription: Pick<PushSubscription, 'toJSON'>,
): Promise<string> {
  const serialized = subscription.toJSON()
  const endpoint = serialized.endpoint
  const p256dh = serialized.keys?.p256dh
  const auth = serialized.keys?.auth
  if (!endpoint || !p256dh || !auth) {
    throw new Error('The browser returned an incomplete push subscription.')
  }

  const result = await apiRequest<{ id: string }>('/users/me/push-subscriptions', {
    method: 'POST',
    body: { endpoint, keys: { p256dh, auth } },
  })
  return result.id
}

export async function enablePushNotifications(): Promise<void> {
  assertPushReady()
  if (Notification.permission === 'denied') {
    throw new Error("Notifications are blocked in this browser's settings.")
  }
  if (Notification.permission !== 'granted') {
    const permission = await Notification.requestPermission()
    if (permission !== 'granted') {
      throw new Error('Allow notifications to enable push on this device.')
    }
  }

  const registration = await navigator.serviceWorker.ready
  const subscription =
    (await registration.pushManager.getSubscription()) ??
    (await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: decodeVapidPublicKey(
        import.meta.env.VITE_VAPID_PUBLIC_KEY,
      ),
    }))
  await saveSubscription(subscription)
}

export async function disablePushNotifications(): Promise<void> {
  assertPushReady()
  const registration = await navigator.serviceWorker.ready
  const subscription = await registration.pushManager.getSubscription()
  if (!subscription) return

  const subscriptionId = await saveSubscription(subscription)
  await apiRequest<void>(
    `/users/me/push-subscriptions/${encodeURIComponent(subscriptionId)}`,
    { method: 'DELETE' },
  )
  if (!(await subscription.unsubscribe())) {
    throw new Error("The browser could not remove this device's push subscription.")
  }
}
