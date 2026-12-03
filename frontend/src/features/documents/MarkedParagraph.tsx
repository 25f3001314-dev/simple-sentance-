/**
 * One paragraph for the Sources tab: claims that may need a source are underlined,
 * passages that match published text are shaded. Marks never nest; matches win.
 */
import type { ReactNode } from 'react'
import type { Paragraph } from '../../services/api'
import { passageKey, type Passage } from './passage'

export interface Mark { start: number; end: number; kind: 'claim' | 'match'; passage?: Passage; title?: string }

export function MarkedParagraph({ paragraph, marks, activeKey, onClaim }: {
  paragraph: Paragraph; marks: Mark[]; activeKey: string | null; onClaim: (p: Passage) => void
}) {
  const ordered = [...marks].sort((a, b) => (a.kind === b.kind ? 0 : a.kind === 'match' ? -1 : 1) || a.start - b.start)
  const kept: Mark[] = []
  for (const m of ordered) if (!kept.some((k) => m.start < k.end && k.start < m.end)) kept.push(m)
  kept.sort((a, b) => a.start - b.start)

  const parts: ReactNode[] = []
  let cursor = 0
  for (const m of kept) {
    if (m.start > cursor) parts.push(paragraph.text.slice(cursor, m.start))
    const text = paragraph.text.slice(m.start, m.end)
    if (m.kind === 'match') {
      parts.push(<mark key={`m${m.start}`} title={m.title} className="rounded bg-amber-200/70 px-0.5 text-ink">{text}</mark>)
    } else {
      const active = m.passage && activeKey === passageKey(m.passage)
      parts.push(
        <button key={`c${m.start}`} type="button" onClick={() => m.passage && onClaim(m.passage)}
          className={`inline rounded px-0.5 text-left underline decoration-teal-600 decoration-dotted decoration-2 underline-offset-4 ${active ? 'bg-teal-50 ring-2 ring-ink' : 'hover:bg-teal-50'}`}>
          {text}
        </button>,
      )
    }
    cursor = m.end
  }
  parts.push(paragraph.text.slice(cursor))
  return <div data-paragraph-index={paragraph.index} className="leading-8 text-ink/85">{parts}</div>
}
