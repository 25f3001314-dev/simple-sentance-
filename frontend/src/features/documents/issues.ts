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

const overlaps = (a: GrammarIssue, b: GrammarIssue) =>
  a.paragraph_index === b.paragraph_index && a.offset < b.offset + b.length && b.offset < a.offset + a.length

/** Issues covered by an accepted rewrite: the rewrite replaces them. */
export const isSuperseded = (issue: GrammarIssue, rewrites: GrammarIssue[]) => rewrites.some((r) => overlaps(issue, r))

/** Accepted rewrites first, then the issues they don't cover. */
export function withRewrites(issues: GrammarIssue[], rewrites: GrammarIssue[]): GrammarIssue[] {
  return [...rewrites, ...issues.filter((i) => !isSuperseded(i, rewrites))]
}

/** Character span of the sentence containing [offset, offset+length) in `text`. */
export function sentenceAround(text: string, offset: number, length: number): [number, number] {
  let start = offset
  while (start > 0 && !/[.!?]\s/.test(text.slice(start - 2, start))) start--
  let end = offset + length
  const next = text.slice(end).search(/[.!?](\s|$)/)
  end = next === -1 ? text.length : end + next + 1
  return [start, end]
}

/**
 * Pick issues whose highlights never nest. Point fixes come first; advice without a
 * fix that spans a whole sentence (e.g. "long sentence") is shown only where nothing
 * inside it is flagged, so it can't hide the errors in that sentence.
 */
export function nonOverlapping(issues: GrammarIssue[]): GrammarIssue[] {
  const advice = (i: GrammarIssue) => Number(i.replacements.length === 0)
  const ordered = [...issues].sort((a, b) => advice(a) - advice(b) || a.offset - b.offset || b.length - a.length)
  const result: GrammarIssue[] = []
  for (const issue of ordered) {
    if (!result.some((r) => overlaps(r, issue))) result.push(issue)
  }
  return result.sort((a, b) => a.offset - b.offset)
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
