/**
 * Analysis workspace: document text with inline highlights on the left,
 * grammar / AI-detection panels on the right. Polls while analysis runs.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { CitationsPanel, passageKey, type Passage } from '../features/documents/CitationsPanel'
import { HighlightedParagraph } from '../features/documents/HighlightedParagraph'
import { MarkedParagraph, type Mark } from '../features/documents/MarkedParagraph'
import { CATEGORY_STYLES, isSuperseded, issueKey, sentenceAround, withRewrites, type Decisions } from '../features/documents/issues'
import { IssuePopover } from '../features/documents/IssuePopover'
import { anchorBelow, RewritePanel, selectionTarget, type RewriteTarget } from '../features/documents/RewritePanel'
import { downloadCorrected, downloadReport } from '../features/documents/report'
import { StatusBadge } from '../features/documents/StatusBadge'
import { api, type DocumentDetail, type GrammarIssue, type ParagraphDetection } from '../services/api'
import { formatPercent } from '../utils/format'

const POLL_INTERVAL_MS = 1500
type Tab = 'grammar' | 'ai' | 'sources'

export function DocumentWorkspacePage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [doc, setDoc] = useState<DocumentDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('grammar')
  const [decisions, setDecisions] = useState<Decisions>({})
  const [selected, setSelected] = useState<GrammarIssue | null>(null)
  const [filter, setFilter] = useState<'all' | 'error' | 'suggestion'>('all')
  // Accepted rewrites, stored as issues so highlights, stats and downloads treat them like fixes.
  const [rewrites, setRewrites] = useState<GrammarIssue[]>([])
  const [rewriteTarget, setRewriteTarget] = useState<RewriteTarget | null>(null)
  const [selectionHint, setSelectionHint] = useState<{ target: RewriteTarget | null; message: string | null; top: number; left: number } | null>(null)
  const [aiAvailable, setAiAvailable] = useState(false)
  const [sourcePassage, setSourcePassage] = useState<Passage | null>(null)
  const [activeSource, setActiveSource] = useState<string | null>(null)

  const load = useCallback(() => api.getDocument(id).then(setDoc).catch((e: Error) => setError(e.message)), [id])

  useEffect(() => { load() }, [load])
  // The "Rewrite selection" chip disappears on any click outside it.
  useEffect(() => {
    if (!selectionHint) return
    const onDown = (e: MouseEvent) => { if (!(e.target as Element).closest('[data-selection-hint]')) setSelectionHint(null) }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [selectionHint])
  useEffect(() => { api.health().then((h) => setAiAvailable(h.ai_proofreading)).catch(() => setAiAvailable(false)) }, [])
  const processing = doc?.status === 'uploaded' || doc?.status === 'extracted'
  // Also poll while an originality check runs in the background.
  const checking = doc?.analysis?.originality?.status === 'running'
  useEffect(() => {
    if (!processing && !checking) return
    const t = setInterval(load, POLL_INTERVAL_MS)
    return () => clearInterval(t)
  }, [processing, checking, load])

  const issues = useMemo(() => doc?.analysis?.grammar.issues ?? [], [doc])
  const detections = useMemo(() => {
    const map = new Map<number, ParagraphDetection>()
    for (const d of doc?.analysis?.ai_detection.paragraphs ?? []) map.set(d.paragraph_index, d)
    return map
  }, [doc])
  const aiThreshold = doc?.analysis?.ai_detection.ai_threshold ?? 0.5
  const isResolved = (i: GrammarIssue) => decisions[issueKey(i)] !== undefined || isSuperseded(i, rewrites)
  const openIssues = issues.filter((i) => !isResolved(i) && (filter === 'all' || i.severity === filter))
  const writingContext = doc?.analysis?.grammar.context
  const claims = useMemo(() => doc?.analysis?.citations?.claims ?? [], [doc])
  const marks = useMemo(() => {
    const map = new Map<number, Mark[]>()
    const add = (i: number, m: Mark) => map.set(i, [...(map.get(i) ?? []), m])
    for (const c of claims) {
      const passage = { paragraphIndex: c.paragraph_index, start: c.offset, end: c.offset + c.length }
      add(c.paragraph_index, { start: passage.start, end: passage.end, kind: 'claim', passage })
    }
    const report = doc?.analysis?.originality
    for (const m of report?.status === 'done' ? report.matches ?? [] : []) {
      for (const [start, end] of m.spans) add(m.paragraph_index, { start, end, kind: 'match', title: `Matches source ${m.source + 1}: ${report?.sources?.[m.source]?.title ?? ''}` })
    }
    return map
  }, [claims, doc])
  const focusPassage = (p: Passage) => {
    setActiveSource(passageKey(p))
    document.getElementById(`para-${p.paragraphIndex}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const decide = (issue: GrammarIssue, decision: 'accepted' | 'rejected', choice = 0) => {
    setDecisions((d) => ({ ...d, [issueKey(issue)]: decision === 'accepted' ? { accepted: choice } : 'rejected' }))
    setSelected(null)
  }
  const closePopover = useCallback(() => setSelected(null), [])
  const closeRewrite = useCallback(() => setRewriteTarget(null), [])

  const acceptRewrite = (target: RewriteTarget, text: string, explanation: string, source = 'sarvam-ai') => {
    const rewrite: GrammarIssue = {
      paragraph_index: target.paragraphIndex, offset: target.start, length: target.end - target.start,
      category: 'clarity', severity: 'suggestion', message: explanation, replacements: [text],
      rule_id: `REWRITE_${Date.now()}`, source,
    }
    // A new rewrite replaces any earlier one it overlaps.
    setRewrites((list) => [...list.filter((r) => !isSuperseded(r, [rewrite])), rewrite])
    setDecisions((d) => ({ ...d, [issueKey(rewrite)]: { accepted: 0 } }))
    setRewriteTarget(null)
  }

  /** Puts an in-text citation before the sentence's final punctuation, like an accepted rewrite. */
  const insertCitation = (p: Passage, inText: string) => {
    const text = doc?.paragraphs.find((x) => x.index === p.paragraphIndex)?.text ?? ''
    const last = text[p.end - 1] ?? ''
    const replacement = /[.!?]/.test(last) ? ` ${inText}${last}` : `${last} ${inText}`
    acceptRewrite({ paragraphIndex: p.paragraphIndex, start: p.end - 1, end: p.end, anchor: { top: 0, left: 0 } }, replacement, `Citation added: ${inText}`, 'citation')
  }

  const onTextMouseUp = () => {
    if (!doc) return
    const target = selectionTarget(doc.paragraphs)
    if (target === null) { setSelectionHint(null); return }
    const rect = window.getSelection()?.getRangeAt(0).getBoundingClientRect()
    if (!rect) return
    const at = anchorBelow(rect)
    setSelectionHint(typeof target === 'string'
      ? { target: null, message: target, ...at }
      : { target, message: null, ...at })
  }

  if (error) return <p className="rounded-2xl bg-red-50 p-6 text-sm text-red-700">{error}</p>
  if (!doc) return <p className="text-sm text-ink/50">Loading document…</p>

  return (
    <div className="mx-auto max-w-7xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <Link to="/app/documents" className="text-xs text-ink/50 hover:text-ink">← All documents</Link>
          <h1 className="mt-1 truncate font-serif text-3xl sm:text-4xl">{doc.original_filename}</h1>
          <div className="mt-2 flex items-center gap-3 text-xs text-ink/50">
            <StatusBadge status={doc.status} />
            <span>{doc.page_count} {doc.page_count === 1 ? 'page' : 'pages'} · {doc.word_count.toLocaleString()} words</span>
            {doc.ai_proofreading && <span className="rounded-full bg-violet-100 px-2.5 py-0.5 text-[11px] font-medium text-violet-700">AI proofreading</span>}
          </div>
        </div>
        {doc.status === 'analyzed' && (
          <div className="flex flex-wrap gap-2">
            <button onClick={() => downloadCorrected(doc, decisions, rewrites)} className="rounded-full border border-ink/15 bg-white px-4 py-2 text-xs font-medium hover:border-ink/40">Download corrected text</button>
            <button onClick={() => downloadReport(doc)} className="rounded-full bg-ink px-4 py-2 text-xs font-medium text-white hover:bg-ink/85">Download report</button>
          </div>
        )}
      </div>

      {processing && (
        <div className="mt-8 rounded-3xl border border-ink/10 bg-white p-10 text-center">
          <div className="mx-auto h-1 w-48 overflow-hidden rounded bg-ink/10"><div className="animate-counter-fill h-full bg-ink" /></div>
          <p className="mt-4 font-serif text-2xl">{doc.status === 'uploaded' ? 'Extracting text…' : 'Analysing your writing…'}</p>
          <p className="mt-1 text-xs text-ink/50">{doc.ai_proofreading ? 'AI proofreading can take up to a minute for long documents.' : 'This usually takes a few seconds.'}</p>
        </div>
      )}

      {doc.status === 'failed' && (
        <div className="mt-8 rounded-3xl bg-red-50 p-8 text-sm text-red-800">
          <p className="font-semibold">We couldn't analyse this document.</p>
          <p className="mt-1">{doc.error_message}</p>
          <div className="mt-4 flex gap-3">
            <button onClick={() => api.reanalyzeDocument(doc.id).then(load)} className="rounded-full bg-red-700 px-4 py-2 text-xs text-white">Try again</button>
            <button onClick={() => api.deleteDocument(doc.id).then(() => navigate('/app/documents'))} className="rounded-full border border-red-300 px-4 py-2 text-xs">Delete</button>
          </div>
        </div>
      )}

      {doc.status === 'analyzed' && doc.analysis && (
        <>
          <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Grammar errors" value={doc.analysis.grammar.error_count} />
            <Stat label="Suggestions" value={doc.analysis.grammar.suggestion_count} />
            <Stat label="AI-like text" value={formatPercent(doc.analysis.ai_detection.ai_text_share)} hint={doc.analysis.ai_detection.status === 'not_configured' ? 'Not available' : 'Estimate'} />
            <Stat label="Resolved" value={`${issues.filter(isResolved).length}/${issues.length}`} />
          </div>

          {doc.analysis.pages_without_text.length > 0 && (
            <p className="mt-4 rounded-2xl bg-amber-50 px-4 py-3 text-xs text-amber-800">
              Pages {doc.analysis.pages_without_text.join(', ')} had no selectable text (possibly scanned) and were not analysed.
            </p>
          )}

          <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_380px]">
            {/* Document text */}
            <article onMouseUp={onTextMouseUp} className="rounded-3xl border border-ink/10 bg-white p-6 sm:p-10">
              <p className="mb-6 text-[11px] text-ink/40">
                {aiAvailable ? 'Tip: select any sentence to rewrite it or to find published sources for it.' : 'Tip: select any sentence to find published sources for it.'}
              </p>
              {doc.paragraphs.map((p, i) => (
                <section key={p.index} id={`para-${p.index}`}
                  className={`mb-5 transition ${tab === 'ai' && (detections.get(p.index)?.ai_probability ?? -1) >= aiThreshold ? '-mx-3 rounded-xl border-l-4 border-violet-400 bg-violet-50 px-3 py-1' : ''}`}>
                  {(i === 0 || doc.paragraphs[i - 1].page !== p.page) && (
                    <p className="mb-3 text-[10px] font-semibold uppercase tracking-widest text-ink/35">Page {p.page}</p>
                  )}
                  {tab === 'sources' ? (
                    <MarkedParagraph paragraph={p} marks={marks.get(p.index) ?? []} activeKey={activeSource} onClaim={focusPassage} />
                  ) : (
                  <HighlightedParagraph paragraph={p}
                    issues={withRewrites(issues.filter((x) => x.paragraph_index === p.index), rewrites.filter((r) => r.paragraph_index === p.index))}
                    decisions={decisions} selectedKey={selected ? issueKey(selected) : null} onSelect={(x) => { setTab('grammar'); setSelected(x) }}
                    renderPopover={(x) => (
                      <IssuePopover issue={x} original={p.text.slice(x.offset, x.offset + x.length)} context={writingContext}
                        onAccept={(choice) => decide(x, 'accepted', choice)} onDismiss={() => decide(x, 'rejected')} onClose={closePopover}
                        onRewriteSentence={aiAvailable ? (rect) => {
                          const [start, end] = sentenceAround(p.text, x.offset, x.length)
                          setSelected(null)
                          setRewriteTarget({ paragraphIndex: p.index, start, end, anchor: { top: rect.top + window.scrollY, left: rect.left + window.scrollX } })
                        } : undefined} />
                    )} />
                  )}
                </section>
              ))}
            </article>

            {/* Side panel */}
            <aside className="lg:sticky lg:top-6 lg:self-start">
              <div className="flex rounded-full border border-ink/10 bg-white p-1 text-xs font-medium">
                {(['grammar', 'sources', 'ai'] as Tab[]).map((t) => (
                  <button key={t} onClick={() => setTab(t)} className={`flex-1 rounded-full py-2 transition ${tab === t ? 'bg-ink text-white' : 'text-ink/60'}`}>
                    {t === 'grammar' ? `Writing (${openIssues.length})` : t === 'sources' ? `Sources (${claims.length})` : 'AI detection'}
                  </button>
                ))}
              </div>

              {tab === 'grammar' ? (
                <div className="mt-4 space-y-3">
                  <div className="flex gap-2 text-[11px]">
                    {(['all', 'error', 'suggestion'] as const).map((f) => (
                      <button key={f} onClick={() => setFilter(f)} className={`rounded-full px-3 py-1 capitalize ${filter === f ? 'bg-ink/10 font-semibold' : 'text-ink/50'}`}>{f === 'all' ? 'All' : `${f}s`}</button>
                    ))}
                  </div>
                  {openIssues.length === 0 && <p className="rounded-2xl bg-white p-6 text-center text-sm text-ink/50">Nothing left to review here. ✦</p>}
                  <div className="max-h-[65vh] space-y-3 overflow-y-auto pr-1">
                    {openIssues.map((issue) => (
                      <IssueCard key={issueKey(issue)} issue={issue} text={doc.paragraphs[issue.paragraph_index]?.text ?? ''}
                        active={selected !== null && issueKey(selected) === issueKey(issue)}
                        onSelect={() => setSelected(issue)} onDecide={(d) => decide(issue, d)} />
                    ))}
                  </div>
                </div>
              ) : tab === 'sources' ? (
                <CitationsPanel doc={doc} selected={sourcePassage} activeKey={activeSource} onFocus={focusPassage}
                  onInsert={insertCitation} onReload={load} />
              ) : (
                <AIDetectionPanel doc={doc} threshold={aiThreshold} />
              )}
            </aside>
          </div>

          {selectionHint && !rewriteTarget && createPortal(
            <div data-selection-hint className="absolute z-40" style={{ top: selectionHint.top, left: selectionHint.left }}>
              {selectionHint.target ? (
                <div className="flex gap-1.5">
                  {aiAvailable && (
                    <button type="button" onMouseDown={(e) => e.preventDefault()}
                      onClick={() => { setRewriteTarget(selectionHint.target); setSelectionHint(null) }}
                      className="rounded-full bg-ink px-3 py-1.5 text-[12px] font-medium text-white shadow-lg hover:bg-ink/85">
                      ✦ Rewrite selection
                    </button>
                  )}
                  <button type="button" onMouseDown={(e) => e.preventDefault()}
                    onClick={() => {
                      const t = selectionHint.target!
                      const p = { paragraphIndex: t.paragraphIndex, start: t.start, end: t.end }
                      setSourcePassage(p); setActiveSource(passageKey(p)); setTab('sources'); setSelectionHint(null)
                    }}
                    className="rounded-full bg-white px-3 py-1.5 text-[12px] font-medium text-ink shadow-lg ring-1 ring-ink/15 hover:ring-ink/40">
                    Find sources
                  </button>
                </div>
              ) : (
                <p className="rounded-full bg-white px-3 py-1.5 text-[11px] text-ink/60 shadow-lg ring-1 ring-ink/10">{selectionHint.message}</p>
              )}
            </div>,
            document.body,
          )}
          {rewriteTarget && (
            <RewritePanel docId={doc.id} target={rewriteTarget}
              original={doc.paragraphs.find((p) => p.index === rewriteTarget.paragraphIndex)?.text.slice(rewriteTarget.start, rewriteTarget.end) ?? ''}
              onAccept={(text, explanation) => acceptRewrite(rewriteTarget, text, explanation)} onClose={closeRewrite} />
          )}
        </>
      )}
    </div>
  )
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-2xl border border-ink/10 bg-white p-4">
      <p className="text-[11px] text-ink/50">{label}</p>
      <p className="mt-1 font-serif text-3xl">{value}</p>
      {hint && <p className="text-[10px] uppercase tracking-wider text-ink/35">{hint}</p>}
    </div>
  )
}

function IssueCard({ issue, text, active, onSelect, onDecide }: {
  issue: GrammarIssue; text: string; active: boolean; onSelect: () => void; onDecide: (d: 'accepted' | 'rejected') => void
}) {
  const style = CATEGORY_STYLES[issue.category]
  // Make whitespace-only fixes visible (e.g. " ." -> ".").
  const original = text.slice(issue.offset, issue.offset + issue.length).replace(/ /g, '␣')
  return (
    <div onClick={onSelect} className={`cursor-pointer rounded-2xl border bg-white p-4 transition ${active ? 'border-ink shadow-md' : 'border-ink/10 hover:border-ink/30'}`}>
      <div className="flex items-center gap-2 text-[11px]">
        <span className={`size-2 rounded-full ${style.dot}`} />
        <span className="font-semibold">{style.label}</span>
        <span className="text-ink/40">· {issue.severity === 'error' ? 'Error' : 'Suggestion'}</span>
        {issue.source === 'sarvam-ai' && <span className="ml-auto rounded-full bg-violet-100 px-2 py-0.5 text-[10px] font-semibold text-violet-700">AI</span>}
        {issue.source === 'gector' && <span className="ml-auto rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-semibold text-sky-700">Grammar model</span>}
      </div>
      <p className="mt-2 text-sm">
        <span className="text-ink/45 line-through">{original.length > 60 ? `${original.slice(0, 60)}…` : original}</span>
        {issue.replacements[0] !== undefined && <> → <span className="font-semibold text-lime-800">{issue.replacements[0]}</span></>}
        {issue.replacements.length > 1 && <span className="ml-1 text-[11px] text-ink/40">+{issue.replacements.length - 1} more</span>}
      </p>
      <p className="mt-1 text-xs text-ink/55">{issue.message}</p>
      <div className="mt-3 flex gap-2">
        {issue.replacements.length > 0 && (
          <button onClick={(e) => { e.stopPropagation(); onDecide('accepted') }} className="rounded-full bg-ink px-3 py-1 text-[11px] font-medium text-white">Accept</button>
        )}
        <button onClick={(e) => { e.stopPropagation(); onDecide('rejected') }} className="rounded-full border border-ink/15 px-3 py-1 text-[11px] font-medium">Dismiss</button>
      </div>
    </div>
  )
}

function AIDetectionPanel({ doc, threshold }: { doc: DocumentDetail; threshold: number }) {
  const ai = doc.analysis!.ai_detection
  if (ai.status === 'not_configured') {
    return (
      <div className="mt-4 rounded-3xl border border-ink/10 bg-white p-6">
        <div className="grid size-10 place-items-center rounded-xl bg-violet-100 text-violet-700">◎</div>
        <h3 className="mt-4 font-serif text-2xl">AI-content analysis is not available</h3>
        <p className="mt-2 text-sm text-ink/60">{ai.message}</p>
      </div>
    )
  }
  const scrollTo = (index: number) => document.getElementById(`para-${index}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  return (
    <div className="mt-4 space-y-4 rounded-3xl border border-ink/10 bg-white p-6">
      <div>
        <p className="font-serif text-6xl">{formatPercent(ai.ai_text_share)}</p>
        <p className="mt-1 text-sm text-ink/70">of this text appears AI-generated</p>
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink/10">
          <div className="h-full rounded-full bg-violet-500" style={{ width: formatPercent(ai.ai_text_share ?? 0) }} />
        </div>
        <p className="mt-2 text-[11px] text-ink/45">
          {formatPercent(ai.coverage)} of the document was long enough to analyse · AI-like paragraphs are highlighted.
        </p>
      </div>

      <ul className="space-y-1.5">
        {ai.paragraphs.map((p) => {
          const aiLike = p.ai_probability !== null && p.ai_probability >= threshold
          return (
            <li key={p.paragraph_index}>
              <button onClick={() => scrollTo(p.paragraph_index)} className="flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left text-xs hover:bg-paper">
                <span className="w-20 shrink-0 text-ink/60">Paragraph {p.paragraph_index + 1}</span>
                {p.ai_probability === null ? (
                  <span className="text-ink/40">{p.reason ?? 'Not classified'}</span>
                ) : (
                  <>
                    <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink/10">
                      <span className={`block h-full rounded-full ${aiLike ? 'bg-violet-500' : 'bg-ink/30'}`} style={{ width: formatPercent(p.ai_probability) }} />
                    </span>
                    <span className={`w-20 shrink-0 whitespace-nowrap text-right ${aiLike ? 'font-semibold text-violet-700' : 'text-ink/55'}`}>{aiLike ? 'AI-like' : 'Human-like'}</span>
                  </>
                )}
              </button>
            </li>
          )
        })}
      </ul>

      <p className="rounded-xl bg-paper p-3 text-[11px] leading-relaxed text-ink/55">
        This is a statistical estimate ({ai.detector}), not proof of authorship. Formal academic writing can look AI-like,
        and edited AI text can look human. <Link to="/app/methodology" className="underline">How it works</Link>
      </p>
    </div>
  )
}
