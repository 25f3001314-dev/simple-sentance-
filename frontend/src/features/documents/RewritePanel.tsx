/**
 * Rewriting: pick a goal (clearer / shorter / professional / natural) for a
 * passage and choose one of the rewrites the server has meaning-checked.
 * Also: turning the user's text selection into a passage inside one paragraph.
 */
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api, ApiError, type Paragraph, type RewriteGoal, type RewriteResult } from '../../services/api'

export interface RewriteTarget {
  paragraphIndex: number
  start: number
  end: number
  /** Where to show the panel, in page coordinates. */
  anchor: { top: number; left: number }
}

const GOALS: { goal: RewriteGoal; label: string }[] = [
  { goal: 'clearer', label: 'Clearer' },
  { goal: 'concise', label: 'Shorter' },
  { goal: 'professional', label: 'Professional' },
  { goal: 'natural', label: 'Natural' },
]

const PANEL_WIDTH = 360

/** Page coordinates just below a rectangle, kept inside the viewport horizontally. */
export function anchorBelow(rect: DOMRect): RewriteTarget['anchor'] {
  const left = Math.min(Math.max(8, rect.left), window.innerWidth - PANEL_WIDTH - 8)
  return { top: rect.bottom + window.scrollY + 8, left: left + window.scrollX }
}

/**
 * Map the current text selection to a passage of one paragraph's original text.
 * Returns a message instead when the selection can't be rewritten.
 */
export function selectionTarget(paragraphs: Paragraph[]): RewriteTarget | string | null {
  const sel = window.getSelection()
  if (!sel || sel.isCollapsed || sel.rangeCount === 0) return null
  const range = sel.getRangeAt(0)
  const container = (n: Node) => (n instanceof Element ? n : n.parentElement)?.closest('[data-paragraph-index]')
  const host = container(range.startContainer)
  if (!host || host !== container(range.endContainer)) return 'Select text inside one paragraph to rewrite it.'
  if ((range.startContainer.parentElement ?? host).closest('[role=dialog]')) return null

  const raw = sel.toString()
  const passage = raw.trim()
  if (passage.split(/\s+/).length < 2) return null
  const paragraph = paragraphs.find((p) => p.index === Number(host.getAttribute('data-paragraph-index')))
  if (!paragraph) return null

  // Rough offset of the selection start, used to pick the right occurrence of repeated text.
  const before = document.createRange()
  before.selectNodeContents(host)
  before.setEnd(range.startContainer, range.startOffset)
  const approx = before.toString().length + (raw.length - raw.trimStart().length)
  let best = -1
  for (let pos = paragraph.text.indexOf(passage); pos !== -1; pos = paragraph.text.indexOf(passage, pos + 1)) {
    if (best === -1 || Math.abs(pos - approx) < Math.abs(best - approx)) best = pos
  }
  if (best === -1) return 'This passage includes changes you already accepted — select original text.'
  return { paragraphIndex: paragraph.index, start: best, end: best + passage.length, anchor: anchorBelow(range.getBoundingClientRect()) }
}

interface Props {
  docId: number
  target: RewriteTarget
  original: string
  onAccept: (text: string, explanation: string) => void
  onClose: () => void
}

export function RewritePanel({ docId, target, original, onAccept, onClose }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [goal, setGoal] = useState<RewriteGoal | null>(null)
  const [result, setResult] = useState<RewriteResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const loading = goal !== null && result === null && error === null

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    const onDown = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) onClose() }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
    }
  }, [onClose])

  const run = (g: RewriteGoal) => {
    setGoal(g)
    setResult(null)
    setError(null)
    api.rewrite(docId, { paragraph_index: target.paragraphIndex, start: target.start, end: target.end, goal: g })
      .then(setResult)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.message : 'Rewrite failed.'))
  }

  return createPortal(
    <div ref={ref} role="dialog" aria-label="Rewrite passage"
      className="animate-fade-up absolute z-50 rounded-2xl border border-ink/10 bg-white p-4 text-sm shadow-[0_24px_60px_-20px_rgba(10,10,10,.35)]"
      style={{ top: target.anchor.top, left: target.anchor.left, width: PANEL_WIDTH, animationDuration: '.25s' }}>
      <div className="flex items-center gap-2 text-[11px]">
        <span className="font-semibold">✦ Rewrite</span>
        <span className="rounded-full bg-violet-100 px-2 py-0.5 text-[10px] font-semibold text-violet-700">AI</span>
        <button type="button" onClick={onClose} aria-label="Close" className="ml-auto text-ink/35 hover:text-ink">✕</button>
      </div>
      <p className="mt-2 line-clamp-3 rounded-xl bg-paper px-3 py-2 text-[12px] text-ink/60">“{original}”</p>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {GOALS.map((g) => (
          <button key={g.goal} type="button" onClick={() => run(g.goal)} disabled={loading}
            className={`rounded-full border px-3 py-1 text-[12px] font-medium transition disabled:opacity-50 ${goal === g.goal ? 'border-ink bg-ink text-white' : 'border-ink/15 hover:border-ink/40'}`}>
            {g.label}
          </button>
        ))}
      </div>

      {loading && <p className="mt-3 text-[12px] text-ink/50">Rewriting, then checking the meaning is unchanged…</p>}
      {error && <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-[12px] text-red-700">{error}</p>}
      {result && result.rewrites.length === 0 && (
        <p className="mt-3 text-[12px] text-ink/55">No rewrite kept your exact meaning for this goal — your text may already be fine.</p>
      )}
      {result && result.rewrites.length > 0 && (
        <ul className="mt-3 space-y-2">
          {result.rewrites.map((r) => (
            <li key={r.text}>
              <button type="button" onClick={() => onAccept(r.text, r.explanation)}
                className="w-full rounded-xl px-3 py-2 text-left ring-1 ring-ink/10 transition hover:bg-lime-50 hover:ring-lime-300">
                <span className="block text-[13px] text-ink">{r.text}</span>
                <span className="mt-0.5 block text-[11px] text-ink/45">{r.explanation}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <p className="mt-3 text-[10px] leading-relaxed text-ink/40">
        Sends this passage and its paragraph to Sarvam AI. Options that change a number, negation, certainty,
        citation or technical term — or that a second check finds change the meaning — are not shown.
      </p>
    </div>,
    document.body,
  )
}
