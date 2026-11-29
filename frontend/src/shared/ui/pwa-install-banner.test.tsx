import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PwaInstallBanner } from '@/shared/ui/pwa-install-banner'

const originalUserAgent = Object.getOwnPropertyDescriptor(
  navigator,
  'userAgent',
)
const originalIsSecureContext = Object.getOwnPropertyDescriptor(
  window,
  'isSecureContext',
)

function setBrowser(userAgent: string, isSecureContext: boolean) {
  Object.defineProperty(navigator, 'userAgent', {
    configurable: true,
    value: userAgent,
  })
  Object.defineProperty(window, 'isSecureContext', {
    configurable: true,
    value: isSecureContext,
  })
}

function restoreProperty(
  target: object,
  key: string,
  descriptor: PropertyDescriptor | undefined,
) {
  if (descriptor) {
    Object.defineProperty(target, key, descriptor)
  } else {
    Reflect.deleteProperty(target, key)
  }
}

afterEach(() => {
  localStorage.clear()
  restoreProperty(navigator, 'userAgent', originalUserAgent)
  restoreProperty(window, 'isSecureContext', originalIsSecureContext)
})

describe('PWA install banner', () => {
  it('shows Android HTTPS guidance without a native install prompt', () => {
    setBrowser('Mozilla/5.0 (Linux; Android 15)', false)

    render(<PwaInstallBanner />)

    expect(
      screen.getByText('Open this page over HTTPS to install the app.'),
    ).toBeInTheDocument()
  })

  it('shows Android browser-menu guidance on a secure page', () => {
    setBrowser('Mozilla/5.0 (Linux; Android 15)', true)

    render(<PwaInstallBanner />)

    expect(
      screen.getByText('Menu → Install app / Add to Home screen'),
    ).toBeInTheDocument()
  })

  it('hides after the browser reports that the app was installed', async () => {
    setBrowser('Mozilla/5.0 (Linux; Android 15)', true)
    render(<PwaInstallBanner />)

    fireEvent(window, new Event('appinstalled'))

    await waitFor(() => {
      expect(
        screen.queryByLabelText('Install DT Events app'),
      ).not.toBeInTheDocument()
    })
  })
})
