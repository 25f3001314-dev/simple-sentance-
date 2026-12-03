import { Link } from 'react-router-dom'
import type { DocumentSummary } from '../../services/api'
import { formatBytes, formatDate, formatDisplayFilename, formatPercent } from '../../utils/format'
import { StatusBadge } from './StatusBadge'

/** `tab` opens each document on that workspace tab (grammar or sources). */
export function DocumentTable({ documents, tab }: { documents: DocumentSummary[]; tab?: 'grammar' | 'sources' }) {
  if (documents.length === 0) {
    return <p className="rounded-2xl border border-ink/10 bg-white p-8 text-center text-sm text-ink/50">No documents yet. Upload one to get started.</p>
  }
  return (
    <ul className="divide-y divide-ink/5 overflow-hidden rounded-2xl border border-ink/10 bg-white">
      {documents.map((d) => (
        <li key={d.id}>
          <Link to={`/app/documents/${d.id}${tab ? `?tab=${tab}` : ''}`} className="flex items-center gap-4 px-5 py-4 transition hover:bg-paper">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-paper text-[10px] font-bold uppercase text-ink/60">{d.file_type}</span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{formatDisplayFilename(d.original_filename)}</p>
              <p className="text-xs text-ink/45">{formatDate(d.created_at)} · {formatBytes(d.size_bytes)}{d.word_count ? ` · ${d.word_count.toLocaleString()} words` : ''}</p>
            </div>
            {d.ai_text_share !== null && (
              <span className="hidden rounded-full bg-violet-100 px-2.5 py-0.5 text-[11px] font-medium text-violet-700 sm:inline" title="Share of text that appears AI-generated">
                AI {formatPercent(d.ai_text_share)}
              </span>
            )}
            <StatusBadge status={d.status} />
          </Link>
        </li>
      ))}
    </ul>
  )
}
