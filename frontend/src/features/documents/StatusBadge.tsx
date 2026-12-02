import type { DocumentStatus } from '../../services/api'

const STYLES: Record<DocumentStatus, { label: string; cls: string }> = {
  uploaded: { label: 'Queued', cls: 'bg-amber-100 text-amber-800' },
  extracted: { label: 'Analysing', cls: 'bg-sky-100 text-sky-800' },
  analyzed: { label: 'Ready', cls: 'bg-lime-100 text-lime-800' },
  failed: { label: 'Failed', cls: 'bg-red-100 text-red-700' },
}

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const s = STYLES[status]
  return <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${s.cls}`}>{s.label}</span>
}
