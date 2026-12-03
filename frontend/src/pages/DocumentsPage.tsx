import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { DocumentTable } from '../features/documents/DocumentTable'
import { api, type DocumentSummary } from '../services/api'

export function DocumentsPage() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const pick = useSearchParams()[0].get('pick')
  const tab = pick === 'grammar' || pick === 'sources' ? pick : undefined
  useEffect(() => { api.listDocuments().then(setDocs).catch((e: Error) => setError(e.message)) }, [])

  return (
    <div className="mx-auto max-w-5xl">
      <div className="flex items-end justify-between">
        <h1 className="font-serif text-4xl sm:text-5xl">Your <em>documents</em></h1>
        <Link to="/app/upload" className="rounded-full bg-ink px-4 py-2 text-xs font-medium text-white">Upload ↑</Link>
      </div>
      {tab && (
        <p className="mt-6 rounded-2xl bg-white px-4 py-3 text-sm text-ink/65 ring-1 ring-ink/10">
          Choose a document to open its {tab === 'grammar' ? 'grammar suggestions' : 'sources and originality check'}.
        </p>
      )}
      <div className="mt-8">
        {error ? <p className="text-sm text-red-700">{error}</p> : docs ? <DocumentTable documents={docs} tab={tab} /> : <p className="text-sm text-ink/50">Loading…</p>}
      </div>
    </div>
  )
}
