/** Renders one paragraph with clickable inline highlights for its grammar issues. */
import type { GrammarIssue, Paragraph } from '../../services/api'
import { CATEGORY_STYLES, issueKey, nonOverlapping, type Decisions } from './issues'

interface Props {
  paragraph: Paragraph
  issues: GrammarIssue[]
  decisions: Decisions
  selectedKey: string | null
  onSelect: (issue: GrammarIssue) => void
}

export function HighlightedParagraph({ paragraph, issues, decisions, selectedKey, onSelect }: Props) {
  const parts: React.ReactNode[] = []
  let cursor = 0
  for (const issue of nonOverlapping(issues)) {
    const key = issueKey(issue)
    const decision = decisions[key]
    if (issue.offset > cursor) parts.push(paragraph.text.slice(cursor, issue.offset))
    const original = paragraph.text.slice(issue.offset, issue.offset + issue.length)

    if (decision === 'accepted' && issue.replacements.length) {
      parts.push(<span key={key} className="rounded bg-lime-100 px-0.5 text-lime-900">{issue.replacements[0]}</span>)
    } else if (decision === 'rejected') {
      parts.push(original)
    } else {
      const style = CATEGORY_STYLES[issue.category]
      parts.push(
        <button key={key} type="button" onClick={() => onSelect(issue)}
          className={`rounded px-0.5 underline decoration-2 decoration-wavy underline-offset-4 transition ${style.mark} ${selectedKey === key ? 'ring-2 ring-ink' : ''}`}>
          {original}
        </button>,
      )
    }
    cursor = issue.offset + issue.length
  }
  parts.push(paragraph.text.slice(cursor))
  return <p className="leading-8 text-ink/85">{parts}</p>
}
