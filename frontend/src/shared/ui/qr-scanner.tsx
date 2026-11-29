import jsQR from 'jsqr'
import {
  Camera,
  CameraOff,
  ImagePlus,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react'
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
} from 'react'
import { cn } from '@/shared/lib/cn'
import { Button } from '@/shared/ui/button'

export interface QrScannerProps {
  /** Whether the camera should automatically request permission and scan. */
  active?: boolean
  /** Stop the camera immediately after the first decoded QR code. */
  stopOnScan?: boolean
  /** Callback fired when a QR code payload is decoded. */
  onScan: (decodedText: string) => void
  /** Optional hint displayed below the viewfinder frame. */
  hint?: string
  /** Optional height class for the viewfinder container. */
  className?: string
}

type ScannerState =
  | 'idle'
  | 'requesting'
  | 'scanning'
  | 'paused'
  | 'insecure'
  | 'unsupported'
  | 'denied'

const SCAN_INTERVAL_MS = 180
const DUPLICATE_COOLDOWN_MS = 2200
const MAX_DECODE_DIMENSION = 640
const MAX_PHOTO_DIMENSION = 1280

export function QrScanner({
  active = true,
  stopOnScan = false,
  onScan,
  hint = 'Point camera at QR code',
  className,
}: QrScannerProps) {
  const [state, setState] = useState<ScannerState>('idle')
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [photoStatus, setPhotoStatus] = useState<string | null>(null)
  const [scanFlash, setScanFlash] = useState(false)

  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)
  const lastDecodedRef = useRef<{ value: string; at: number } | null>(null)
  const onScanRef = useRef(onScan)

  useEffect(() => {
    onScanRef.current = onScan
  }, [onScan])

  const stopStream = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop()
      }
      streamRef.current = null
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
  }, [])

  const startScanner = useCallback(async () => {
    stopStream()
    setErrorMessage(null)
    setPhotoStatus(null)

    if (typeof window !== 'undefined' && !window.isSecureContext) {
      setState('insecure')
      setErrorMessage(
        'Live video requires HTTPS on mobile. Use "Scan from camera photo" below, or start with HTTPS (`bun run dev:https` / tunnel).',
      )
      return
    }

    if (
      typeof navigator === 'undefined' ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setState('unsupported')
      setErrorMessage(
        'Live camera stream is not available in this browser. Use "Scan from camera photo" or enter the code below.',
      )
      return
    }

    setState('requesting')

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      })

      streamRef.current = stream
      const video = videoRef.current
      if (video) {
        video.srcObject = stream
        video.setAttribute('playsinline', 'true')
        await video.play()
      }

      setState('scanning')

      timerRef.current = window.setInterval(() => {
        const videoEl = videoRef.current
        const canvasEl = canvasRef.current
        if (
          !videoEl ||
          !canvasEl ||
          videoEl.readyState < HTMLMediaElement.HAVE_CURRENT_DATA ||
          videoEl.videoWidth === 0 ||
          videoEl.videoHeight === 0
        ) {
          return
        }

        const scale = Math.min(
          1,
          MAX_DECODE_DIMENSION /
            Math.max(videoEl.videoWidth, videoEl.videoHeight),
        )
        const width = Math.max(1, Math.round(videoEl.videoWidth * scale))
        const height = Math.max(1, Math.round(videoEl.videoHeight * scale))

        if (canvasEl.width !== width || canvasEl.height !== height) {
          canvasEl.width = width
          canvasEl.height = height
        }

        const ctx = canvasEl.getContext('2d', { willReadFrequently: true })
        if (!ctx) return

        ctx.drawImage(videoEl, 0, 0, width, height)
        const imageData = ctx.getImageData(0, 0, width, height)
        const decoded = jsQR(imageData.data, width, height, {
          inversionAttempts: 'dontInvert',
        })

        if (!decoded?.data) return

        const payload = decoded.data.trim()
        if (!payload) return

        const now = Date.now()
        if (
          lastDecodedRef.current &&
          lastDecodedRef.current.value === payload &&
          now - lastDecodedRef.current.at < DUPLICATE_COOLDOWN_MS
        ) {
          return
        }

        lastDecodedRef.current = { value: payload, at: now }
        if (typeof navigator !== 'undefined' && 'vibrate' in navigator) {
          navigator.vibrate(70)
        }
        setScanFlash(true)
        window.setTimeout(() => setScanFlash(false), 600)

        if (stopOnScan) {
          stopStream()
          setState('paused')
        }

        onScanRef.current(payload)
      }, SCAN_INTERVAL_MS)
    } catch (err) {
      stopStream()
      const name = err instanceof DOMException ? err.name : ''
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setState('denied')
        setErrorMessage(
          'Camera permission was denied. Allow camera access in browser settings or scan from a photo below.',
        )
      } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
        setState('unsupported')
        setErrorMessage(
          'No camera detected on this device. Upload a QR photo or enter the code below.',
        )
      } else {
        setState('denied')
        setErrorMessage(
          'Could not start live camera right now. Try again or scan from a photo below.',
        )
      }
    }
  }, [stopOnScan, stopStream])

  const handlePhotoCapture = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return

    setPhotoStatus('Reading QR from photo...')
    const objectUrl = URL.createObjectURL(file)
    const img = new Image()

    img.onload = () => {
      try {
        const canvasEl = canvasRef.current
        if (!canvasEl) return
        const scale = Math.min(
          1,
          MAX_PHOTO_DIMENSION / Math.max(img.width, img.height),
        )
        const width = Math.max(1, Math.round(img.width * scale))
        const height = Math.max(1, Math.round(img.height * scale))
        canvasEl.width = width
        canvasEl.height = height
        const ctx = canvasEl.getContext('2d', { willReadFrequently: true })
        if (!ctx) return
        ctx.drawImage(img, 0, 0, width, height)
        const imageData = ctx.getImageData(0, 0, width, height)
        const decoded = jsQR(imageData.data, width, height, {
          inversionAttempts: 'attemptBoth',
        })
        if (decoded?.data?.trim()) {
          setPhotoStatus(null)
          if (typeof navigator !== 'undefined' && 'vibrate' in navigator) {
            navigator.vibrate(70)
          }
          onScanRef.current(decoded.data.trim())
        } else {
          setPhotoStatus(
            'No QR code found in photo. Move closer and make sure the QR is in focus.',
          )
        }
      } finally {
        URL.revokeObjectURL(objectUrl)
      }
    }

    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      setPhotoStatus('Could not read the selected image.')
    }

    img.src = objectUrl
  }

  useEffect(() => {
    if (!active) {
      stopStream()
      return
    }

    const startTimeout = window.setTimeout(() => {
      void startScanner()
    }, 0)

    return () => {
      window.clearTimeout(startTimeout)
      stopStream()
    }
  }, [active, startScanner, stopStream])

  const isLive = state === 'scanning'

  return (
    <div
      className={cn(
        'relative overflow-hidden rounded-[20px] border border-white/10 bg-dark-card text-white',
        className,
      )}
    >
      {/* Hidden canvas used for jsQR frame & photo decoding on iOS Safari & Android */}
      <canvas ref={canvasRef} className="hidden" aria-hidden="true" />
      {/* Native camera photo fallback — works even on plain HTTP LAN */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        capture="environment"
        onChange={handlePhotoCapture}
        className="hidden"
        aria-label="Scan QR from camera photo"
      />

      <div className="relative min-h-[235px] w-full overflow-hidden bg-[#121216]">
        <video
          ref={videoRef}
          playsInline
          muted
          autoPlay
          className={cn(
            'h-[235px] w-full object-cover transition-opacity duration-200',
            isLive ? 'opacity-100' : 'opacity-0',
          )}
        />

        {isLive && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <div
              className={cn(
                'relative h-40 w-40 rounded-[20px] transition-colors duration-200',
                scanFlash
                  ? 'ring-4 ring-[#22C55E]'
                  : 'ring-1 ring-white/25',
              )}
            >
              {/* Telekom Magenta corner brackets */}
              <span className="absolute -top-0.5 -left-0.5 h-6 w-6 rounded-tl-[12px] border-t-4 border-l-4 border-primary" />
              <span className="absolute -top-0.5 -right-0.5 h-6 w-6 rounded-tr-[12px] border-t-4 border-r-4 border-primary" />
              <span className="absolute -bottom-0.5 -left-0.5 h-6 w-6 rounded-bl-[12px] border-b-4 border-l-4 border-primary" />
              <span className="absolute -right-0.5 -bottom-0.5 h-6 w-6 rounded-br-[12px] border-r-4 border-b-4 border-primary" />
              <span className="absolute inset-x-3 top-1/2 h-0.5 -translate-y-1/2 animate-pulse rounded-full bg-primary/90 shadow-[0_0_12px_#E20074]" />
            </div>
            <span className="mt-3 rounded-full bg-black/55 px-3 py-1 text-[12px] font-medium text-white/90 backdrop-blur-md">
              {scanFlash ? 'QR code detected!' : hint}
            </span>
          </div>
        )}

        {!isLive && (
          <div className="absolute inset-0 flex flex-col items-center justify-center px-5 py-4 text-center">
            {state === 'requesting' ? (
              <>
                <span className="inline-flex h-11 w-11 animate-pulse items-center justify-center rounded-2xl bg-primary/20 text-primary">
                  <Camera className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-2.5 text-[14px] font-semibold text-white">
                  Requesting camera access...
                </p>
                <p className="mt-1 text-[12px] text-white/70">
                  Allow camera permission to scan QR passes automatically.
                </p>
              </>
            ) : state === 'paused' ? (
              <>
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10 text-white">
                  <Camera className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-2.5 text-[14px] font-semibold text-white">
                  Scanner paused
                </p>
                <div className="mt-3">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => void startScanner()}
                  >
                    <RefreshCw className="h-4 w-4" aria-hidden="true" />
                    Scan another QR
                  </Button>
                </div>
              </>
            ) : (
              <>
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10 text-amber-300">
                  {state === 'insecure' ? (
                    <ShieldAlert className="h-5 w-5" aria-hidden="true" />
                  ) : (
                    <CameraOff className="h-5 w-5" aria-hidden="true" />
                  )}
                </span>
                <p className="mt-2 text-[14px] font-semibold text-white">
                  {state === 'insecure'
                    ? 'HTTPS needed for live video'
                    : 'Live camera unavailable'}
                </p>
                {errorMessage && (
                  <p className="mt-1 max-w-[300px] text-[12px] leading-snug text-white/75">
                    {errorMessage}
                  </p>
                )}
                {photoStatus && (
                  <p className="mt-1.5 rounded-lg bg-amber-400/15 px-2.5 py-1 text-[11px] font-medium text-amber-200">
                    {photoStatus}
                  </p>
                )}
                <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <ImagePlus className="h-4 w-4" aria-hidden="true" />
                    Scan from camera photo
                  </Button>
                  {state !== 'insecure' && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => void startScanner()}
                    >
                      <RefreshCw className="h-4 w-4" aria-hidden="true" />
                      Retry
                    </Button>
                  )}
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
