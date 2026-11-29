import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { QrScanner } from '@/shared/ui/qr-scanner'

const mocks = vi.hoisted(() => ({
  decode: vi.fn(),
}))

vi.mock('jsqr', () => ({
  default: mocks.decode,
}))

class MockImage {
  width = 640
  height = 480
  onload: (() => void) | null = null
  onerror: (() => void) | null = null

  set src(_value: string) {
    this.onload?.()
  }
}

class MockURL extends URL {
  static createObjectURL = vi.fn(() => 'blob:qr-photo')
  static revokeObjectURL = vi.fn()
}

function renderScanner(onScan = vi.fn()) {
  render(<QrScanner active={false} onScan={onScan} />)
  return onScan
}

function uploadPhoto() {
  const photo = new File(['qr image'], 'pass.png', { type: 'image/png' })
  fireEvent.change(screen.getByLabelText('Scan QR from camera photo'), {
    target: { files: [photo] },
  })
}

describe('QR scanner photo fallback', () => {
  beforeEach(() => {
    mocks.decode.mockReset()
    vi.stubGlobal('Image', MockImage)
    vi.stubGlobal('URL', MockURL)
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      drawImage: vi.fn(),
      getImageData: vi.fn(() => ({ data: new Uint8ClampedArray(4) })),
    } as unknown as CanvasRenderingContext2D)
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('passes a decoded QR payload to the caller', async () => {
    mocks.decode.mockReturnValue({ data: ' pass-code ' })
    const onScan = renderScanner()

    uploadPhoto()

    await waitFor(() => expect(onScan).toHaveBeenCalledWith('pass-code'))
    expect(MockURL.revokeObjectURL).toHaveBeenCalledWith('blob:qr-photo')
  })

  it('shows feedback when the image contains no QR code', async () => {
    mocks.decode.mockReturnValue(null)
    renderScanner()

    uploadPhoto()

    expect(
      await screen.findByText(/No QR code found in photo/),
    ).toBeInTheDocument()
  })

  it('shows feedback when image processing fails', async () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
    renderScanner()

    uploadPhoto()

    expect(
      await screen.findByText(/Could not process this image/),
    ).toBeInTheDocument()
    expect(MockURL.revokeObjectURL).toHaveBeenCalledWith('blob:qr-photo')
  })
})
