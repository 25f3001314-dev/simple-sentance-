/** Open documents as tabs (like editor tabs). Closing the current one opens its neighbour. */
import { Link, useNavigate } from 'react-router-dom'
import type { OpenDoc } from './prefs'

export function DocumentTabs({ docs, activeId, search, onClose }: {
  docs: OpenDoc[]; activeId: number; search: string; onClose: (id: number) => void
}) {
  const navigate = useNavigate()
  const close = (id: number) => {
    const i = docs.findIndex((d) => d.id === id)
    onClose(id)
    if (id !== activeId) return
    const next = docs[i + 1] ?? docs[i - 1]
    navigate(next ? `/app/documents/${next.id}${search}` : '/app/documents')
  }
  return (
    <div role="tablist" aria-label="Open documents" className="flex min-w-0 flex-1 items-end gap-1 overflow-x-auto">
      {docs.map((d) => {
        const active = d.id === activeId
        return (
          <div key={d.id} role="presentation"
            className={`group flex max-w-56 shrink-0 items-center rounded-t-xl border border-b-0 text-xs transition ${active ? 'border-ink/10 bg-white font-medium text-ink' : 'border-transparent text-ink/55 hover:bg-white/60 hover:text-ink'}`}>
            <Link role="tab" aria-selected={active} to={`/app/documents/${d.id}${search}`} title={d.name}
              className="truncate py-2 pl-3 pr-1">{d.name}</Link>
            <button type="button" onClick={() => close(d.id)} aria-label={`Close ${d.name}`}
              className={`mr-1.5 grid size-5 place-items-center rounded text-ink/40 hover:bg-ink/10 hover:text-ink ${active ? '' : 'opacity-0 group-hover:opacity-100 focus:opacity-100'}`}>×</button>
          </div>
        )
      })}
      <Link to="/app/documents" aria-label="Open another document" title="Open another document"
        className="mb-0.5 grid size-7 shrink-0 place-items-center rounded-lg text-ink/45 hover:bg-white hover:text-ink">+</Link>
    </div>
  )
}
