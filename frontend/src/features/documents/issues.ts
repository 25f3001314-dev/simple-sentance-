/** Helpers for grammar issues: stable keys, colours, and applying accepted fixes. */
import type { GrammarIssue, Paragraph } from '../../services/api'

export type Decision = 'accepted' | 'rejected'
export type Decisions = Record<string, Decision>

export const issueKey = (i: GrammarIssue) => `${i.paragraph_index}:${i.offset}:${i.length}:${i.rule_id}`

export const CATEGORY_STYLES: Record<GrammarIssue['category'], { label: string; mark: string; dot: string }> = {
  spelling: { label: 'Spelling', mark: 'decoration-red-500 bg-red-50', dot: 'bg-red-500' },
  grammar: { label: 'Grammar', mark: 'decoration-red-500 bg-red-50', dot: 'bg-red-500' },
  punctuation: { label: 'Punctuation', mark: 'decoration-amber-500 bg-amber-50', dot: 'bg-amber-500' },
  style: { label: 'Style', mark: 'decoration-sky-500 bg-sky-50', dot: 'bg-sky-500' },
  clarity: { label: 'Clarity', mark: 'decoration-sky-500 bg-sky-50', dot: 'bg-sky-500' },
}

/** Drop issues that overlap an earlier one so highlights never nest. */
export function nonOverlapping(issues: GrammarIssue[]): GrammarIssue[] {
  const sorted = [...issues].sort((a, b) => a.offset - b.offset || b.length - a.length)
  const result: GrammarIssue[] = []
  let end = -1
  for (const issue of sorted) {
    if (issue.offset >= end) {
      result.push(issue)
      end = issue.offset + issue.length
    }
  }
  return result
}

/** Return the paragraph text with every accepted replacement applied. */
export function applyAccepted(paragraph: Paragraph, issues: GrammarIssue[], decisions: Decisions): string {
  let text = paragraph.text
  const accepted = nonOverlapping(issues)
    .filter((i) => decisions[issueKey(i)] === 'accepted' && i.replacements.length > 0)
    .sort((a, b) => b.offset - a.offset) // apply from the end so earlier offsets stay valid
  for (const i of accepted) {
    text = text.slice(0, i.offset) + i.replacements[0] + text.slice(i.offset + i.length)
  }
  return text
}
