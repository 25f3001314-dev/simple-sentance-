/** Drag-and-drop upload area. Validates type/size client-side before sending. */
import { useRef, useState, type DragEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../services/api'

const ACCEPTED_EXTENSIONS = ['pdf', 'docx', 'txt']
// Must match LEXIS_MAX_UPLOAD_BYTES on the backend (which enforces it).
const MAX_SIZE_MB = 15

export function UploadDropzone({ compact = false }: { compact?: boolean }) {
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleFile(file: File) {
    setError(null)
    const ext = file.name.split('.').pop()?.toLowerCase() ?? ''
    if (!ACCEPTED_EXTENSIONS.includes(ext)) return setError('Please choose a PDF, DOCX or TXT file.')
    if (file.size > MAX_SIZE_MB * 1024 * 1024) return setError(`Files must be under ${MAX_SIZE_MB} MB.`)
    setUploading(true)
    try {
      const doc = await api.uploadDocument(file)
      navigate(`/app/documents/${doc.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.')
      setUploading(false)
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) handleFile(file)
  }

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => !uploading && inputRef.current?.click()}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed text-center transition
          ${compact ? 'px-6 py-10' : 'px-6 py-20'}
          ${dragging ? 'border-ink bg-white' : 'border-ink/15 bg-white/60 hover:border-ink/40 hover:bg-white'}`}
      >
        <div className="grid size-14 place-items-center rounded-2xl bg-ink text-2xl text-white shadow-lg">{uploading ? '…' : '↑'}</div>
        <p className="mt-5 font-serif text-2xl sm:text-3xl">{uploading ? 'Uploading…' : <>Drop your document here, <em>or browse.</em></>}</p>
        <p className="mt-2 text-xs text-ink/50">PDF, DOCX or TXT · up to {MAX_SIZE_MB} MB · stays private</p>
        <input ref={inputRef} type="file" accept=".pdf,.docx,.txt" className="hidden"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); e.target.value = '' }} />
      </div>
      {error && <p role="alert" className="mt-3 rounded-xl bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>}
    </div>
  )
}
