import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import { DocumentTable } from '../features/documents/DocumentTable'
import { UploadDropzone } from '../features/documents/UploadDropzone'
import { api, type DocumentSummary } from '../services/api'
import { formatDisplayFilename, formatPercent } from '../utils/format'

const RECENT_LIMIT = 5

export function DashboardPage() {
  const { user } = useAuth()
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null)
  useEffect(() => { api.listDocuments().then(setDocs).catch(() => setDocs([])) }, [])

  const analysed = docs?.filter((d) => d.status === 'analyzed') ?? []
  const totalWords = analysed.reduce((sum, d) => sum + d.word_count, 0)
  // Documents are sorted newest first, so this is the latest AI-scored document.
  const latestScored = analysed.find((d) => d.ai_text_share !== null)

  return (
    <div className="mx-auto max-w-5xl">
      <p className="text-sm text-ink/50">Good to see you,</p>
      <h1 className="font-serif text-4xl sm:text-5xl">{user?.full_name.split(' ')[0]} <em>— what are we reading today?</em></h1>

      <div className="mt-8"><UploadDropzone compact /></div>

      <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: 'Documents', value: docs?.length ?? '—' },
          { label: 'Analysed', value: docs ? analysed.length : '—' },
          { label: 'Words reviewed', value: docs ? totalWords.toLocaleString() : '—' },
          { label: 'AI-like text (latest)', value: latestScored ? formatPercent(latestScored.ai_text_share) : '—',
            hint: latestScored ? `${formatDisplayFilename(latestScored.original_filename)} · ${latestScored.word_count.toLocaleString()} words` : 'No AI analysis yet' },
        ].map((s) => (
          <div key={s.label} className="rounded-2xl border border-ink/10 bg-white p-4">
            <p className="text-[11px] text-ink/50">{s.label}</p>
            <p className="mt-1 font-serif text-3xl">{s.value}</p>
            {'hint' in s && <p className="mt-0.5 truncate text-[10px] text-ink/40">{s.hint}</p>}
          </div>
        ))}
      </div>

      <div className="mt-10 flex items-end justify-between">
        <h2 className="font-serif text-2xl">Recent documents</h2>
        <Link to="/app/documents" className="text-xs font-medium text-ink/60 hover:text-ink">View all →</Link>
      </div>
      <div className="mt-4">{docs ? <DocumentTable documents={docs.slice(0, RECENT_LIMIT)} /> : <p className="text-sm text-ink/50">Loading…</p>}</div>
    </div>
  )
}
