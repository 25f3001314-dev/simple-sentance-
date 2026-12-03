/**
 * Draggable divider between the document and the side panel (desktop). Drag, or focus it and use
 * the arrow keys; double-click restores the default width.
 */
import { useRef } from 'react'

interface Props {
  /** Current width of the panel to the right of the divider, in px. */
  width: number
  min: number
  max: number
  onChange: (width: number) => void
  onReset: () => void
}

export function Splitter({ width, min, max, onChange, onReset }: Props) {
  const drag = useRef<{ x: number; width: number } | null>(null)
  const clamp = (w: number) => Math.round(Math.min(max, Math.max(min, w)))
  return (
    <div role="separator" aria-orientation="vertical" aria-label="Resize side panel" tabIndex={0}
      aria-valuenow={width} aria-valuemin={min} aria-valuemax={max}
      title="Drag to resize · double-click to reset"
      onPointerDown={(e) => {
        e.preventDefault()
        drag.current = { x: e.clientX, width }
        e.currentTarget.setPointerCapture(e.pointerId)
        document.body.style.userSelect = 'none'
      }}
      onPointerMove={(e) => {
        if (!drag.current) return
        // The panel is on the right, so moving the divider left makes it wider.
        onChange(clamp(drag.current.width + drag.current.x - e.clientX))
      }}
      onPointerUp={(e) => {
        drag.current = null
        e.currentTarget.releasePointerCapture(e.pointerId)
        document.body.style.userSelect = ''
      }}
      onDoubleClick={onReset}
      onKeyDown={(e) => {
        const step = e.shiftKey ? 80 : 20
        if (e.key === 'ArrowLeft') { e.preventDefault(); onChange(clamp(width + step)) }
        if (e.key === 'ArrowRight') { e.preventDefault(); onChange(clamp(width - step)) }
        if (e.key === 'Home') { e.preventDefault(); onReset() }
      }}
      className="group sticky top-16 hidden h-[calc(100vh-5rem)] w-3 shrink-0 cursor-col-resize touch-none items-center justify-center self-start outline-none lg:flex">
      <span className="h-16 w-1 rounded-full bg-ink/15 transition group-hover:h-24 group-hover:bg-ink/40 group-focus-visible:bg-ink group-active:bg-ink" />
    </div>
  )
}
