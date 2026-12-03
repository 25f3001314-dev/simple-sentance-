/**
 * Renders one paragraph with clickable inline highlights for its grammar issues.
 * The selected highlight shows its suggestion popover right under the text.
 */
import type { ReactNode } from 'react'
import type { GrammarIssue, Paragraph } from '../../services/api'
import { acceptedText, CATEGORY_STYLES, issueKey, nonOverlapping, type Decisions } from './issues'

interface Props {
  paragraph: Paragraph
  issues: GrammarIssue[]
  decisions: Decisions
  selectedKey: string | null
  onSelect: (issue: GrammarIssue) => void
  renderPopover: (issue: GrammarIssue) => ReactNode
}

export function HighlightedParagraph({ paragraph, issues, decisions, selectedKey, onSelect, renderPopover }: Props) {
  const parts: ReactNode[] = []
  let cursor = 0
  for (const issue of nonOverlapping(issues)) {
    const key = issueKey(issue)
    const decision = decisions[key]
    if (issue.offset > cursor) parts.push(paragraph.text.slice(cursor, issue.offset))
    const original = paragraph.text.slice(issue.offset, issue.offset + issue.length)
    const accepted = acceptedText(issue, decision)

    if (accepted !== null) {
      parts.push(<span key={key} className="rounded bg-lime-100 px-0.5 text-lime-900">{accepted}</span>)
    } else if (decision === 'rejected') {
      parts.push(original)
    } else {
      const style = CATEGORY_STYLES[issue.category]
      const selected = selectedKey === key
      parts.push(
        <span key={key} className="relative">
          <button type="button" data-issue-highlight onClick={() => onSelect(issue)} aria-expanded={selected}
            className={`rounded px-0.5 underline decoration-2 decoration-wavy underline-offset-4 transition ${style.mark} ${selected ? 'ring-2 ring-ink' : ''}`}>
            {original}
          </button>
          {selected && renderPopover(issue)}
        </span>,
      )
    }
    cursor = issue.offset + issue.length
  }
  parts.push(paragraph.text.slice(cursor))
  // A div (not <p>) because the popover contains block elements.
  return <div data-paragraph-index={paragraph.index} className="leading-8 text-ink/85">{parts}</div>
}
