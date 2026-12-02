import { UploadDropzone } from '../features/documents/UploadDropzone'

const TIPS = [
  'PDFs with selectable text give the best results. Scanned PDFs need OCR (coming soon).',
  'Every paragraph keeps its page number, so you can find issues in the original.',
  'Nothing is changed automatically — you accept or dismiss each suggestion.',
]

export function UploadPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="font-serif text-4xl sm:text-5xl">Upload <em>a document</em></h1>
      <p className="mt-2 text-sm text-ink/55">We'll extract the text and check grammar, clarity and style.</p>
      <div className="mt-8"><UploadDropzone /></div>
      <ul className="mt-8 grid gap-3 sm:grid-cols-3">
        {TIPS.map((t) => <li key={t} className="rounded-2xl border border-ink/10 bg-white p-4 text-xs leading-relaxed text-ink/60">{t}</li>)}
      </ul>
    </div>
  )
}
