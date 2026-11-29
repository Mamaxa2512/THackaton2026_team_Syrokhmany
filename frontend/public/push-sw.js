self.addEventListener('push', (event) => {
  const parsed = event.data ? event.data.json() : {}
  const payload =
    typeof parsed === 'object' && parsed !== null ? parsed : {}
  const title =
    typeof payload.title === 'string' ? payload.title : 'DT Events'
  const body = typeof payload.body === 'string' ? payload.body : ''
  const url = typeof payload.url === 'string' ? payload.url : '/'
  const tag = typeof payload.tag === 'string' ? payload.tag : undefined

  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      ...(tag ? { tag } : {}),
      data: { url },
    }),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const requestedUrl =
    typeof event.notification.data?.url === 'string'
      ? event.notification.data.url
      : '/'
  const target = new URL(requestedUrl, self.location.origin)
  if (target.origin !== self.location.origin) return

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(
      (windows) => {
        const existing = windows.find((client) => client.url.startsWith(self.location.origin))
        if (existing) {
          void existing.navigate(target.href)
          return existing.focus()
        }
        return self.clients.openWindow(target.href)
      },
    ),
  )
})
