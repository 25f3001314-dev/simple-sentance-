/**
 * Suggestion popover shown under a clicked highlight: the best fix, up to two
 * alternatives, the explanation, and (with AI proofreading) the paragraph's key
 * points and the document domain the suggestion was checked against.
 */
import { useEffect, useRef } from 'react'
import type { GrammarIssue, WritingContext } from '../../services/api'
import { CATEGORY_STYLES } from './issues'

const ALIGNMENT_STYLES = {
  'on-topic': 'bg-lime-100 text-lime-800',
  partly: 'bg-amber-100 text-amber-800',
  'off-topic': 'bg-red-100 text-red-700',
} as const

interface Props {
  issue: GrammarIssue
  original: string
  context: WritingContext | null | undefined
  onAccept: (choice: number) => void
  onDismiss: () => void
  onClose: () => void
  /** Offered when AI rewriting is available: rewrite the sentence around this issue. */
  onRewriteSentence?: (rect: DOMRect) => void
}

export function IssuePopover({ issue, original, context, onAccept, onDismiss, onClose, onRewriteSentence }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const style = CATEGORY_STYLES[issue.category]
  const [best, ...alternatives] = issue.replacements
  const keyPoints = context?.key_points[String(issue.paragraph_index)] ?? []
  const paragraph = context?.paragraphs?.[String(issue.paragraph_index)]
  const doc = context?.document

  // Close on Escape or a click anywhere outside the popover and the highlights.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    const onDown = (e: MouseEvent) => {
      const target = e.target as Element
      if (!ref.current?.contains(target) && !target.closest('[data-issue-highlight]')) onClose()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
    }
  }, [onClose])

  useEffect(() => { ref.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }, [])

  return (
    <div ref={ref} role="dialog" aria-label={`${style.label} suggestion`}
      className="animate-fade-up absolute left-0 top-full z-30 mt-2 w-[min(22rem,80vw)] rounded-2xl border border-ink/10 bg-white p-4 text-left text-sm leading-normal text-ink shadow-[0_24px_60px_-20px_rgba(10,10,10,.35)]"
      style={{ animationDuration: '.25s' }}>
      <div className="flex items-center gap-2 text-[11px]">
        <span className={`size-2 rounded-full ${style.dot}`} />
        <span className="font-semibold">{style.label}</span>
        <span className="text-ink/40">· {issue.severity === 'error' ? 'Error' : 'Suggestion'}</span>
        {issue.source === 'sarvam-ai' && <span className="rounded-full bg-violet-100 px-2 py-0.5 text-[10px] font-semibold text-violet-700">AI</span>}
        {issue.source === 'gector' && <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-semibold text-sky-700">Grammar model</span>}
        <button type="button" onClick={onClose} aria-label="Close" className="ml-auto text-ink/35 hover:text-ink">✕</button>
      </div>

      {best !== undefined ? (
        <div className="mt-3 w-full rounded-xl bg-lime-50 px-3 py-2 text-left ring-1 ring-lime-200">
          <span className="block text-[11px] text-ink/45 line-through">{original.length > 80 ? `${original.slice(0, 80)}…` : original}</span>
          <span className="font-semibold text-lime-800">{best}</span>
        </div>
      ) : (
        <p className="mt-3 text-[13px] text-ink/60">No automatic fix — consider rephrasing.</p>
      )}

      {alternatives.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-ink/40">Or:</span>
          {alternatives.map((alt, i) => (
            <button key={alt} type="button" onClick={() => onAccept(i + 1)}
              className="rounded-full border border-ink/15 px-2.5 py-0.5 text-[12px] transition hover:border-ink/40 hover:bg-paper">
              {alt}
            </button>
          ))}
        </div>
      )}

      <p className="mt-3 text-[12px] text-ink/60">{issue.message}</p>

      {(keyPoints.length > 0 || paragraph?.role || (doc && doc.domain !== 'general')) && (
        <details className="mt-3 rounded-xl bg-paper p-3">
          <summary className="cursor-pointer text-[11px] font-medium text-ink/60">Writing context</summary>
          {paragraph?.role && (
            <p className="mt-2 text-[12px] text-ink/70">
              <span className="text-[10px] font-semibold uppercase tracking-widest text-ink/40">Paragraph role </span>
              {paragraph.role}
              {paragraph.topic_alignment && (
                <span title={paragraph.alignment_note}
                  className={`ml-1.5 rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${ALIGNMENT_STYLES[paragraph.topic_alignment]}`}>
                  {paragraph.topic_alignment}
                </span>
              )}
            </p>
          )}
          {keyPoints.length > 0 && (
            <>
              <p className="text-[10px] font-semibold uppercase tracking-widest text-ink/40">Paragraph key points</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[12px] text-ink/70">
                {keyPoints.map((point) => <li key={point}>{point}</li>)}
              </ul>
            </>
          )}
          {doc && doc.domain !== 'general' && (
            <p className="mt-2 text-[11px] text-ink/45">
              Checked as <span className="font-medium capitalize text-ink/70">{doc.domain}</span> writing
              {doc.tone && <> · {doc.tone} tone</>}
              {doc.topic && <> · {doc.topic}</>}
            </p>
          )}
        </details>
      )}

      <div className="mt-3 flex gap-2">
        {best !== undefined && (
          <button type="button" onClick={() => onAccept(0)} className="rounded-full bg-ink px-3 py-1 text-[11px] font-medium text-white">Use suggestion</button>
        )}
        <button type="button" onClick={onDismiss} className="rounded-full border border-ink/15 px-3 py-1 text-[11px] font-medium">Dismiss</button>
        {onRewriteSentence && (
          <button type="button" onClick={() => ref.current && onRewriteSentence(ref.current.getBoundingClientRect())}
            className="ml-auto rounded-full px-3 py-1 text-[11px] font-medium text-violet-700 hover:bg-violet-50">
            ✦ Rewrite sentence
          </button>
        )}
      </div>
    </div>
  )
}
