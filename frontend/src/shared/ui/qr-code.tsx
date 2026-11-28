import QRCodeLib from 'qrcode'
import { useMemo } from 'react'

export interface QrCodeProps {
  value: string
  size?: number
  label?: string
}

/**
 * Generates a real, camera-scannable QR code as crisp inline SVG (works 100% offline).
 */
export function QrCode({ value, size = 216, label }: QrCodeProps) {
  const { moduleCount, cells } = useMemo(() => {
    const safeValue = value.trim() || 'https://dt-events.local'
    const qr = QRCodeLib.create(safeValue, { errorCorrectionLevel: 'M' })
    const count = qr.modules.size
    const darkCells: Array<{ x: number; y: number }> = []

    for (let y = 0; y < count; y++) {
      for (let x = 0; x < count; x++) {
        if (qr.modules.get(y, x)) {
          darkCells.push({ x, y })
        }
      }
    }

    return { moduleCount: count, cells: darkCells }
  }, [value])

  const quietZone = 3
  const viewSize = moduleCount + quietZone * 2

  return (
    <div className="inline-flex rounded-[20px] border border-black/[0.06] bg-white p-3.5 shadow-[0_8px_28px_rgba(20,20,22,0.07)]">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${viewSize} ${viewSize}`}
        role="img"
        aria-label={label ?? `QR code for ${value}`}
        shapeRendering="crispEdges"
      >
        <rect width={viewSize} height={viewSize} fill="#FFFFFF" />
        {cells.map((cell) => (
          <rect
            key={`${cell.x}-${cell.y}`}
            x={cell.x + quietZone}
            y={cell.y + quietZone}
            width={1}
            height={1}
            fill="#141416"
          />
        ))}
      </svg>
    </div>
  )
}
