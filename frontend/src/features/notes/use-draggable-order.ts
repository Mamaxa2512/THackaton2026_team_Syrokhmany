import { useCallback, useRef, useState, type PointerEvent } from 'react'

interface DragState {
  id: string
  startY: number
  currentY: number
  offsetY: number
  moved: boolean
}

export interface DraggableOrderResult<T extends { id: string }> {
  orderedItems: T[]
  draggingId: string | null
  dragOffsetY: number
  registerItemRef: (id: string, node: HTMLElement | null) => void
  getPointerHandlers: (id: string) => {
    onPointerDown: (e: PointerEvent<HTMLElement>) => void
    onPointerMove: (e: PointerEvent<HTMLElement>) => void
    onPointerUp: (e: PointerEvent<HTMLElement>) => void
    onPointerCancel: (e: PointerEvent<HTMLElement>) => void
  }
  wasDraggedRecently: () => boolean
}

/**
 * Lightweight touch + mouse pointer drag-to-reorder hook with smooth live swapping.
 */
export function useDraggableOrder<T extends { id: string }>(
  items: T[],
  onCommitOrder: (orderedIds: string[]) => void,
): DraggableOrderResult<T> {
  const [localOrder, setLocalOrder] = useState<string[] | null>(null)
  const [drag, setDrag] = useState<DragState | null>(null)
  const itemRefs = useRef<Map<string, HTMLElement>>(new Map())
  const lastDragEndRef = useRef<number>(0)
  const activeOrderRef = useRef<string[]>([])

  const orderedItems = (() => {
    if (!localOrder) return items
    const byId = new Map(items.map((item) => [item.id, item]))
    const result: T[] = []
    for (const id of localOrder) {
      const found = byId.get(id)
      if (found) {
        result.push(found)
        byId.delete(id)
      }
    }
    for (const remaining of byId.values()) {
      result.push(remaining)
    }
    return result
  })()

  const registerItemRef = useCallback((id: string, node: HTMLElement | null) => {
    if (node) {
      itemRefs.current.set(id, node)
    } else {
      itemRefs.current.delete(id)
    }
  }, [])

  const finishDrag = useCallback(
    (e: PointerEvent<HTMLElement>, currentDrag: DragState | null) => {
      if (!currentDrag) return
      try {
        e.currentTarget.releasePointerCapture(e.pointerId)
      } catch {
        // Pointer capture may not have been active
      }

      const finalOrder = activeOrderRef.current
      const didMove = currentDrag.moved
      setDrag(null)

      if (didMove) {
        lastDragEndRef.current = Date.now()
        const originalIds = items.map((i) => i.id)
        const changed =
          finalOrder.length === originalIds.length &&
          finalOrder.some((id, idx) => id !== originalIds[idx])

        if (changed) {
          onCommitOrder(finalOrder)
        }
      }
      setLocalOrder(null)
    },
    [items, onCommitOrder],
  )

  const getPointerHandlers = useCallback(
    (id: string) => ({
      onPointerDown: (e: PointerEvent<HTMLElement>) => {
        if (e.button !== 0 && e.pointerType === 'mouse') return
        const currentIds = items.map((i) => i.id)
        activeOrderRef.current = currentIds
        setLocalOrder(currentIds)
        setDrag({
          id,
          startY: e.clientY,
          currentY: e.clientY,
          offsetY: 0,
          moved: false,
        })
        try {
          e.currentTarget.setPointerCapture(e.pointerId)
        } catch {
          // Ignore environments without pointer capture (e.g. jsdom)
        }
      },
      onPointerMove: (e: PointerEvent<HTMLElement>) => {
        setDrag((prev) => {
          if (!prev || prev.id !== id) return prev
          const deltaY = e.clientY - prev.startY
          const moved = prev.moved || Math.abs(deltaY) > 6
          if (!moved) {
            return { ...prev, currentY: e.clientY }
          }

          const order = [...activeOrderRef.current]
          const currentIndex = order.indexOf(id)
          if (currentIndex !== -1) {
            // Check swap with previous item
            if (currentIndex > 0) {
              const prevId = order[currentIndex - 1]
              const prevEl = itemRefs.current.get(prevId)
              if (prevEl) {
                const rect = prevEl.getBoundingClientRect()
                if (e.clientY < rect.top + rect.height * 0.55) {
                  order[currentIndex - 1] = id
                  order[currentIndex] = prevId
                  activeOrderRef.current = order
                  setLocalOrder(order)
                  return {
                    ...prev,
                    startY: e.clientY,
                    currentY: e.clientY,
                    offsetY: 0,
                    moved: true,
                  }
                }
              }
            }
            // Check swap with next item
            if (currentIndex < order.length - 1) {
              const nextId = order[currentIndex + 1]
              const nextEl = itemRefs.current.get(nextId)
              if (nextEl) {
                const rect = nextEl.getBoundingClientRect()
                if (e.clientY > rect.top + rect.height * 0.45) {
                  order[currentIndex + 1] = id
                  order[currentIndex] = nextId
                  activeOrderRef.current = order
                  setLocalOrder(order)
                  return {
                    ...prev,
                    startY: e.clientY,
                    currentY: e.clientY,
                    offsetY: 0,
                    moved: true,
                  }
                }
              }
            }
          }

          return {
            ...prev,
            currentY: e.clientY,
            offsetY: deltaY,
            moved: true,
          }
        })
      },
      onPointerUp: (e: PointerEvent<HTMLElement>) => {
        finishDrag(e, drag)
      },
      onPointerCancel: (e: PointerEvent<HTMLElement>) => {
        finishDrag(e, drag)
      },
    }),
    [drag, finishDrag, items],
  )

  const wasDraggedRecently = useCallback(
    () => Date.now() - lastDragEndRef.current < 240,
    [],
  )

  return {
    orderedItems,
    draggingId: drag?.moved ? drag.id : null,
    dragOffsetY: drag?.moved ? drag.offsetY : 0,
    registerItemRef,
    getPointerHandlers,
    wasDraggedRecently,
  }
}
