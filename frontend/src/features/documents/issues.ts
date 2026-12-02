/** Helpers for grammar issues: stable keys, colours, and applying accepted fixes. */
import type { GrammarIssue, Paragraph } from '../../services/api'

/** 'rejected', or accepted with the index of the chosen replacement (0 = best suggestion). */
export type Decision = 'rejected' | { accepted: number }
export type Decisions = Record<string, Decision>

/** The replacement text the user accepted for this issue, or null if not accepted. */
export function acceptedText(issue: GrammarIssue, decision: Decision | undefined): string | null {
  if (!decision || decision === 'rejected') return null
  return issue.replacements[decision.accepted] ?? null
}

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
    .filter((i) => acceptedText(i, decisions[issueKey(i)]) !== null)
    .sort((a, b) => b.offset - a.offset) // apply from the end so earlier offsets stay valid
  for (const i of accepted) {
    text = text.slice(0, i.offset) + acceptedText(i, decisions[issueKey(i)]) + text.slice(i.offset + i.length)
  }
  return text
}
