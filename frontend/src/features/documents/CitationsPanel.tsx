/**
 * Sources tab: claims that may need a citation, published sources for any passage,
 * and the originality check. Nothing here leaves the server until the user clicks.
 */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type CitationStyle, type DocumentDetail, type FoundSource, type SourcesResult } from '../../services/api'
import { formatPercent } from '../../utils/format'
import { passageKey, type Passage } from './passage'


const STYLES: { id: CitationStyle; label: string }[] = [{ id: 'apa', label: 'APA 7' }, { id: 'mla', label: 'MLA 9' }, { id: 'chicago', label: 'Chicago' }]
/** "Supports" only ever comes from a reading of the abstract (AI review), never from topic overlap. */
const VERDICT_LABELS = { supports: 'Supports (abstract)', contradicts: 'Contradicts', related: 'Related only' }
const VERDICT_STYLES = {
  supports: 'bg-lime-100 text-lime-800',
  contradicts: 'bg-red-100 text-red-700',
  related: 'bg-ink/10 text-ink/60',
}

interface Props {
  doc: DocumentDetail
  /** A passage the user selected in the text and asked sources for. */
  selected: Passage | null
  activeKey: string | null
  onFocus: (p: Passage) => void
  onInsert: (p: Passage, inText: string) => void
  onReload: () => void
}

export function CitationsPanel({ doc, selected, activeKey, onFocus, onInsert, onReload }: Props) {
  const [style, setStyle] = useState<CitationStyle>('apa')
  const [results, setResults] = useState<Record<string, { loading: boolean; error?: string; data?: SourcesResult }>>({})
  const [originalityError, setOriginalityError] = useState<string | null>(null)
  const claims = doc.analysis?.citations?.claims ?? []
  const text = (p: Passage) => doc.paragraphs.find((x) => x.index === p.paragraphIndex)?.text.slice(p.start, p.end) ?? ''

  const search = (p: Passage) => {
    const key = passageKey(p)
    setResults((r) => ({ ...r, [key]: { loading: true } }))
    api.findSources(doc.id, { paragraph_index: p.paragraphIndex, start: p.start, end: p.end })
      .then((data) => setResults((r) => ({ ...r, [key]: { loading: false, data } })))
      .catch((e: Error) => setResults((r) => ({ ...r, [key]: { loading: false, error: e.message } })))
  }

  const passages: { passage: Passage; message: string; kind?: string }[] = claims.map((c) => ({
    passage: { paragraphIndex: c.paragraph_index, start: c.offset, end: c.offset + c.length }, message: c.message, kind: c.kind,
  }))
  if (selected && !passages.some((x) => passageKey(x.passage) === passageKey(selected))) {
    passages.unshift({ passage: selected, message: 'Your selection.' })
  }

  return (
    <div className="mt-4 space-y-4">
      <OriginalityCard doc={doc} error={originalityError}
        onStart={() => { setOriginalityError(null); api.startOriginality(doc.id).then(onReload).catch((e: Error) => setOriginalityError(e.message)) }} />

      <div className="rounded-3xl border border-ink/10 bg-white p-5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-serif text-xl">Claims that may need a source</h3>
          <select value={style} onChange={(e) => setStyle(e.target.value as CitationStyle)} aria-label="Citation style"
            className="rounded-full border border-ink/15 bg-white px-2 py-1 text-[11px]">
            {STYLES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </div>
        <p className="mt-1 text-[11px] leading-relaxed text-ink/50">
          Sentences that rely on outside evidence and have no citation. Select any other sentence in the text to look for sources too.
        </p>
        {passages.length === 0 && <p className="mt-4 rounded-2xl bg-paper p-4 text-center text-xs text-ink/50">No uncited claims found. ✦</p>}
        <div className="mt-3 space-y-3">
          {passages.map(({ passage, message }) => {
            const key = passageKey(passage)
            const r = results[key]
            return (
              <div key={key} className={`rounded-2xl border p-3 transition ${activeKey === key ? 'border-ink shadow-md' : 'border-ink/10'}`}>
                <button type="button" onClick={() => onFocus(passage)} className="text-left text-[13px] leading-snug text-ink/80 hover:text-ink">
                  “{truncate(text(passage), 180)}”
                </button>
                <p className="mt-1 text-[11px] text-ink/50">{message}</p>
                {!r?.data && (
                  <button type="button" disabled={r?.loading} onClick={() => search(passage)}
                    className="mt-2 rounded-full bg-ink px-3 py-1 text-[11px] font-medium text-white disabled:opacity-50">
                    {r?.loading ? 'Searching…' : 'Find sources'}
                  </button>
                )}
                {r?.error && <p className="mt-2 text-[11px] text-red-700">{r.error}</p>}
                {r?.data && <SourceList result={r.data} style={style} onInsert={(inText) => onInsert(passage, inText)} />}
              </div>
            )
          })}
        </div>
        <p className="mt-3 text-[10px] leading-relaxed text-ink/40">
          “Find sources” sends the sentence's topic words to OpenAlex, a free index of scholarly works (Crossref if it is busy).
          Read a source before you cite it: a match on the topic does not mean it backs your exact claim.
        </p>
      </div>
    </div>
  )
}

function SourceList({ result, style, onInsert }: { result: SourcesResult; style: CitationStyle; onInsert: (inText: string) => void }) {
  if (result.sources.length === 0) {
    const q = encodeURIComponent(result.query)
    return (
      <p className="mt-2 text-[11px] text-ink/55">
        No close match found. Try <a className="underline" target="_blank" rel="noreferrer" href={`https://scholar.google.com/scholar?q=${q}`}>Google Scholar</a> or{' '}
        <a className="underline" target="_blank" rel="noreferrer" href={`https://openalex.org/works?search=${q}`}>OpenAlex</a> with these words: <i>{result.query}</i>.
      </p>
    )
  }
  return (
    <ul className="mt-3 space-y-3">
      {result.sources.map((s) => <SourceItem key={s.url || s.title} source={s} style={style} onInsert={onInsert} />)}
      {result.ai_reviewed && <li className="text-[10px] text-ink/40">Support labels come from the AI provider reading the abstracts. Check them.</li>}
    </ul>
  )
}

function SourceItem({ source: s, style, onInsert }: { source: FoundSource; style: CitationStyle; onInsert: (inText: string) => void }) {
  const [copied, setCopied] = useState<string | null>(null)
  const copy = (what: string, value: string) => navigator.clipboard?.writeText(value).then(() => { setCopied(what); setTimeout(() => setCopied(null), 1500) })
  const authors = s.authors.length > 2 ? `${s.authors[0]} et al.` : s.authors.join(' & ')
  return (
    <li className="rounded-xl bg-paper p-3">
      <div className="flex items-start gap-2">
        <a href={s.url} target="_blank" rel="noreferrer" className="flex-1 text-[12px] font-semibold leading-snug hover:underline">{s.title}</a>
        {s.verdict
          ? <span title={s.verdict_reason} className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${VERDICT_STYLES[s.verdict]}`}>{VERDICT_LABELS[s.verdict]}</span>
          : <span title="Found by topic words only. Nobody has checked whether it backs your exact claim." className="shrink-0 rounded-full bg-ink/5 px-2 py-0.5 text-[10px] font-medium text-ink/50">Related · not checked</span>}
      </div>
      <p className="mt-0.5 text-[11px] text-ink/50">
        {[authors, s.year, s.venue].filter(Boolean).join(' · ')}{s.cited_by > 0 && ` · cited ${s.cited_by.toLocaleString()}×`}
        {s.open_access_url && <> · <a href={s.open_access_url} target="_blank" rel="noreferrer" className="underline">free PDF</a></>}
      </p>
      {s.closest_sentence !== s.title
        ? <p className="mt-2 border-l-2 border-ink/20 pl-2 text-[11px] italic leading-snug text-ink/65">{truncate(s.closest_sentence, 260)}</p>
        : <p className="mt-2 text-[11px] text-ink/40">No abstract available — open the source to check it.</p>}
      <div className="mt-2 flex flex-wrap gap-1.5">
        <button type="button" onClick={() => onInsert(s.in_text[style])} className="rounded-full bg-ink px-2.5 py-1 text-[10px] font-medium text-white">Insert {s.in_text[style]}</button>
        <button type="button" onClick={() => copy('ref', s.citations[style])} className="rounded-full border border-ink/15 px-2.5 py-1 text-[10px] font-medium">
          {copied === 'ref' ? 'Copied ✓' : 'Copy reference'}
        </button>
      </div>
    </li>
  )
}

function OriginalityCard({ doc, error, onStart }: { doc: DocumentDetail; error: string | null; onStart: () => void }) {
  const report = doc.analysis?.originality
  const running = report?.status === 'running'
  return (
    <div className="rounded-3xl border border-ink/10 bg-white p-5">
      <h3 className="font-serif text-xl">Originality check</h3>
      {report?.status === 'done' ? (
        <>
          <p className="mt-2 font-serif text-5xl">{formatPercent(report.matched_share ?? 0)}</p>
          <p className="text-sm text-ink/70">of the checked text matches published text word for word</p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink/10">
            <div className="h-full rounded-full bg-amber-500" style={{ width: formatPercent(report.matched_share ?? 0) }} />
          </div>
          <p className="mt-2 text-[11px] text-ink/45">
            Checked {report.checked_sentences} of {report.eligible_sentences} sentences · matching passages are highlighted in amber.
            {report.indexes_unavailable && report.indexes_unavailable.length > 0 && ` ${report.indexes_unavailable.map((i) => (i === 'wikipedia' ? 'Wikipedia' : 'OpenAlex')).join(' and ')} could not be reached this time, so the score covers less.`}
          </p>
          {report.sources && report.sources.length > 0 && (
            <ul className="mt-3 space-y-1.5">
              {report.sources.map((s, i) => (
                <li key={s.url} className="flex items-center gap-2 text-[11px]">
                  <span className="grid size-5 shrink-0 place-items-center rounded-full bg-amber-100 text-[10px] font-semibold text-amber-800">{i + 1}</span>
                  <a href={s.url} target="_blank" rel="noreferrer" className="flex-1 truncate hover:underline">{s.title}</a>
                  <span className="shrink-0 text-ink/45">{s.matched_words} words · {s.index === 'wikipedia' ? 'Wikipedia' : 'Scholarly'}</span>
                </li>
              ))}
            </ul>
          )}
          <button type="button" onClick={onStart} className="mt-3 text-[11px] underline text-ink/50">Run again</button>
        </>
      ) : (
        <>
          <p className="mt-1 text-[12px] leading-relaxed text-ink/60">
            Compares up to 40 sentences with Wikipedia and with scholarly titles and abstracts, and shows how much matches word for word.
          </p>
          {report?.status === 'failed' && <p className="mt-2 text-[11px] text-red-700">{report.message}</p>}
          {error && <p className="mt-2 text-[11px] text-red-700">{error}</p>}
          <button type="button" disabled={running} onClick={onStart}
            className="mt-3 rounded-full bg-ink px-4 py-2 text-xs font-medium text-white disabled:opacity-50">
            {running ? 'Checking… (up to a minute or two)' : 'Check originality'}
          </button>
          <p className="mt-2 text-[10px] leading-relaxed text-ink/40">This sends short 8-word phrases from your document to Wikipedia and OpenAlex search.</p>
        </>
      )}
      <p className="mt-3 rounded-xl bg-paper p-3 text-[10px] leading-relaxed text-ink/55">
        Not the whole web: paywalled papers, most websites and other students' work are not covered, and reworded copying is not
        detected. A low score does not prove the text is original, and a match may be a quotation you have already cited.{' '}
        <Link to="/app/how-it-works" className="underline">How it works</Link>
      </p>
    </div>
  )
}

function truncate(s: string, n: number) {
  return s.length > n ? `${s.slice(0, n)}…` : s
}
