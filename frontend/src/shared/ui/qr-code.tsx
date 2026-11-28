import { useMemo } from 'react'

export interface QrCodeProps {
  value: string
  size?: number
  className?: string
}

/**
 * Deterministic offline SVG QR-like matrix for the attendee Pass card.
 * Works 100% offline with zero external network dependencies.
 */
export function QrCode({ value, size = 200, className }: QrCodeProps) {
  const cells = useMemo(() => {
    const gridSize = 21
    const matrix: boolean[][] = Array.from({ length: gridSize }, () =>
      Array.from({ length: gridSize }, () => false),
    )

    const drawFinder = (r0: number, c0: number) => {
      for (let r = 0; r < 7; r++) {
        for (let c = 0; c < 7; c++) {
          const isBorder = r === 0 || r === 6 || c === 0 || c === 6
          const isCenter = r >= 2 && r <= 4 && c >= 2 && c <= 4
          matrix[r0 + r][c0 + c] = isBorder || isCenter
        }
      }
    }

    drawFinder(0, 0)
    drawFinder(0, gridSize - 7)
    drawFinder(gridSize - 7, 0)

    let hash = 2166136261
    for (let i = 0; i < value.length; i++) {
      hash ^= value.charCodeAt(i)
      hash = Math.imul(hash, 16777619)
    }

    const isFinderZone = (r: number, c: number) =>
      (r < 8 && c < 8) ||
      (r < 8 && c >= gridSize - 8) ||
      (r >= gridSize - 8 && c < 8)

    let state = hash >>> 0
    for (let r = 0; r < gridSize; r++) {
      for (let c = 0; c < gridSize; c++) {
        if (isFinderZone(r, c)) continue
        state = (Math.imul(state, 1664525) + 1013904223) >>> 0
        matrix[r][c] = (state & 3) !== 0 && (state & 1) === 1
      }
    }

    return matrix
  }, [value])

  return (
    <svg
      role="img"
      aria-label={`QR code for ${value}`}
      width={size}
      height={size}
      viewBox="0 0 21 21"
      className={className}
    >
      <rect width="21" height="21" fill="#ffffff" />
      {cells.map((row, r) =>
        row.map((filled, c) =>
          filled ? (
            <rect
              key={`${r}-${c}`}
              x={c}
              y={r}
              width="1"
              height="1"
              rx="0.16"
              fill="#141416"
            />
          ) : null,
        ),
      )}
    </svg>
  )
}
