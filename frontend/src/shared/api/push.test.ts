import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  decodeVapidPublicKey,
  enablePushNotifications,
} from '@/shared/api/push'

const subscription = {
  toJSON: () => ({
    endpoint: 'https://push.example/subscription',
    keys: { p256dh: 'public-key', auth: 'auth-key' },
  }),
} satisfies Pick<PushSubscription, 'toJSON'>

const subscribe = vi.fn().mockResolvedValue(subscription)
const getSubscription = vi.fn().mockResolvedValue(null)
const fetchMock = vi.fn<typeof fetch>()

class TestNotification {
  static permission: NotificationPermission = 'default'
  static requestPermission = vi.fn(
    async () => 'granted' as NotificationPermission,
  )
}

beforeEach(() => {
  vi.stubEnv('VITE_VAPID_PUBLIC_KEY', 'AQIDBA')
  vi.stubGlobal('Notification', TestNotification)
  vi.stubGlobal('fetch', fetchMock)
  Object.defineProperty(window, 'PushManager', {
    configurable: true,
    value: class {},
  })
  Object.defineProperty(window, 'isSecureContext', {
    configurable: true,
    value: true,
  })
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: {
      ready: Promise.resolve({
        pushManager: { getSubscription, subscribe },
      }),
    },
  })
  fetchMock.mockReset().mockResolvedValue(
    new Response(JSON.stringify({ id: 'subscription-id' }), {
      status: 201,
      headers: { 'Content-Type': 'application/json' },
    }),
  )
  subscribe.mockClear()
  getSubscription.mockReset().mockResolvedValue(null)
  TestNotification.permission = 'default'
  TestNotification.requestPermission.mockClear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('VAPID public key decoding', () => {
  it('decodes an unpadded base64url key', () => {
    expect([
      ...new Uint8Array(decodeVapidPublicKey('AQIDBA')),
    ]).toEqual([1, 2, 3, 4])
  })

  it('requests permission on enable, subscribes, and registers with the backend', async () => {
    await enablePushNotifications()

    expect(TestNotification.requestPermission).toHaveBeenCalledOnce()
    expect(subscribe).toHaveBeenCalledWith({
      userVisibleOnly: true,
      applicationServerKey: decodeVapidPublicKey('AQIDBA'),
    })
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/users/me/push-subscriptions',
    )
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      endpoint: 'https://push.example/subscription',
      keys: { p256dh: 'public-key', auth: 'auth-key' },
    })
  })
})
