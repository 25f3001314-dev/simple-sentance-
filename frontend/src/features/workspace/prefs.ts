/**
 * Layout preferences kept in localStorage (sidebar, panel width, zoom, open documents).
 * Values are read once per hook and written on change; bad or old values fall back to defaults.
 */
import { createContext, useCallback, useContext, useEffect, useState } from 'react'

export function useStoredState<T>(key: string, fallback: T, valid: (v: unknown) => v is T): [T, (v: T | ((old: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key)
      const parsed: unknown = raw === null ? null : JSON.parse(raw)
      return valid(parsed) ? parsed : fallback
    } catch {
      return fallback
    }
  })
  useEffect(() => {
    try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* storage full or blocked: keep in memory */ }
  }, [key, value])
  return [value, setValue]
}

export const isBool = (v: unknown): v is boolean => typeof v === 'boolean'
export const isNumber = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

export interface OpenDoc { id: number; name: string }
const isOpenDocs = (v: unknown): v is OpenDoc[] =>
  Array.isArray(v) && v.every((d) => d && typeof d === 'object' && isNumber((d as OpenDoc).id) && typeof (d as OpenDoc).name === 'string')

export const OPEN_DOCS_KEY = 'lexis.openDocs'
export const LAST_DOC_KEY = 'lexis.lastDoc'
const OPEN_DOCS_EVENT = 'lexis:open-docs'
const MAX_OPEN = 8

/** Documents open as workspace tabs, shared between the sidebar and the workspace. */
export function useOpenDocs() {
  const [docs, setDocs] = useStoredState<OpenDoc[]>(OPEN_DOCS_KEY, [], isOpenDocs)
  useEffect(() => {
    const sync = () => {
      try { const v: unknown = JSON.parse(localStorage.getItem(OPEN_DOCS_KEY) ?? '[]'); if (isOpenDocs(v)) setDocs(v) } catch { /* ignore */ }
    }
    window.addEventListener(OPEN_DOCS_EVENT, sync)
    return () => window.removeEventListener(OPEN_DOCS_EVENT, sync)
  }, [setDocs])
  const update = useCallback((fn: (d: OpenDoc[]) => OpenDoc[]) => {
    setDocs((old) => {
      const next = fn(old)
      try { localStorage.setItem(OPEN_DOCS_KEY, JSON.stringify(next)) } catch { /* ignore */ }
      queueMicrotask(() => window.dispatchEvent(new Event(OPEN_DOCS_EVENT)))
      return next
    })
  }, [setDocs])
  const open = useCallback((doc: OpenDoc) => {
    try { localStorage.setItem(LAST_DOC_KEY, String(doc.id)) } catch { /* ignore */ }
    update((d) => {
      const i = d.findIndex((x) => x.id === doc.id)
      if (i >= 0) return d[i].name === doc.name ? d : d.map((x) => (x.id === doc.id ? doc : x))
      return [...d, doc].slice(-MAX_OPEN)
    })
  }, [update])
  const close = useCallback((id: number) => update((d) => d.filter((x) => x.id !== id)), [update])
  return { docs, open, close }
}

export function lastDocumentId(): number | null {
  try {
    const id = Number(localStorage.getItem(LAST_DOC_KEY))
    return Number.isInteger(id) && id > 0 ? id : null
  } catch {
    return null
  }
}

/** Focus mode hides the app sidebar so the document can use the whole window. */
export const FocusContext = createContext<{ focus: boolean; setFocus: (v: boolean) => void }>({ focus: false, setFocus: () => {} })
export const useFocusMode = () => useContext(FocusContext)
