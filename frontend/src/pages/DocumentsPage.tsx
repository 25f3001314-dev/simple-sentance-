import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { DocumentTable } from '../features/documents/DocumentTable'
import { api, type DocumentSummary } from '../services/api'

export function DocumentsPage() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.listDocuments().then(setDocs).catch((e: Error) => setError(e.message)) }, [])

  return (
    <div className="mx-auto max-w-5xl">
      <div className="flex items-end justify-between">
        <h1 className="font-serif text-4xl sm:text-5xl">Your <em>documents</em></h1>
        <Link to="/app/upload" className="rounded-full bg-ink px-4 py-2 text-xs font-medium text-white">Upload ↑</Link>
      </div>
      <div className="mt-8">
        {error ? <p className="text-sm text-red-700">{error}</p> : docs ? <DocumentTable documents={docs} /> : <p className="text-sm text-ink/50">Loading…</p>}
      </div>
    </div>
  )
}
