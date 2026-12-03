/**
 * Authenticated app shell. Desktop: a sidebar that collapses to a single Lexis button
 * (state kept in localStorage). Mobile: top bar + bottom tabs. Focus mode (set by the
 * document workspace) hides the sidebar so a document can use the whole window.
 */
import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom'
import { Logo, LogoMark } from '../components/Logo'
import { useAuth } from '../features/auth/AuthContext'
import { FocusContext, isBool, lastDocumentId, useStoredState } from '../features/workspace/prefs'

interface NavItem { key: string; label: string; icon: string; to: string; tab?: 'grammar' | 'sources' }

function useNavItems(): NavItem[] {
  // Grammar and Sources open the last document you worked on, on that tab; with none yet, the document list.
  const last = lastDocumentId()
  const doc = (tab: string) => (last ? `/app/documents/${last}?tab=${tab}` : `/app/documents?pick=${tab}`)
  return [
    { key: 'dashboard', label: 'Dashboard', icon: '◧', to: '/app' },
    { key: 'upload', label: 'Upload', icon: '↑', to: '/app/upload' },
    { key: 'documents', label: 'Documents', icon: '☰', to: '/app/documents' },
    { key: 'grammar', label: 'Grammar', icon: '✎', to: doc('grammar'), tab: 'grammar' },
    { key: 'sources', label: 'Sources', icon: '❝', to: doc('sources'), tab: 'sources' },
    { key: 'settings', label: 'Settings', icon: '⚙', to: '/app/settings' },
  ]
}

function useActiveKey(): string {
  const { pathname, search } = useLocation()
  const params = new URLSearchParams(search)
  if (pathname.startsWith('/app/documents/')) {
    // The workspace opens on the Grammar tab unless the URL names another one.
    const tab = params.get('tab')
    return tab === 'sources' ? 'sources' : tab === 'ai' ? 'documents' : 'grammar'
  }
  if (pathname.startsWith('/app/documents')) {
    const pick = params.get('pick')
    return pick === 'grammar' || pick === 'sources' ? pick : 'documents'
  }
  if (pathname.startsWith('/app/upload')) return 'upload'
  if (pathname.startsWith('/app/settings')) return 'settings'
  return pathname === '/app' || pathname === '/app/' ? 'dashboard' : ''
}

export function AppLayout() {
  const { user, loading, logout } = useAuth()
  const [collapsed, setCollapsed] = useStoredState('lexis.sidebarCollapsed', false, isBool)
  const [focusWanted, setFocus] = useState(false)
  const items = useNavItems()
  const active = useActiveKey()
  const { pathname } = useLocation()
  // Focus mode and full screen apply only inside the document workspace.
  const inWorkspace = pathname.startsWith('/app/documents/')
  const focus = focusWanted && inWorkspace
  useEffect(() => {
    if (!inWorkspace && document.fullscreenElement) void document.exitFullscreen().catch(() => {})
  }, [inWorkspace])

  if (loading) return <div className="grid min-h-screen place-items-center text-sm text-ink/50">Loading…</div>
  if (!user) return <Navigate to="/login" replace />

  const showSidebar = !focus
  return (
    <FocusContext.Provider value={{ focus, setFocus }}>
      <div className="flex min-h-screen bg-paper">
        {showSidebar && (
          <aside aria-label="Main navigation"
            className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r border-ink/10 bg-white py-5 transition-[width] duration-200 ease-out md:flex ${collapsed ? 'w-16 items-center px-2' : 'w-60 px-4'}`}>
            {collapsed ? (
              <button type="button" onClick={() => setCollapsed(false)} aria-label="Expand sidebar" aria-expanded="false"
                title="Expand sidebar" className="rounded-xl p-1.5 transition hover:bg-ink/5 focus-visible:outline-2">
                <LogoMark />
              </button>
            ) : (
              <>
                <div className="flex items-center justify-between px-2">
                  <Logo to="/app" />
                  <button type="button" onClick={() => setCollapsed(true)} aria-label="Collapse sidebar" aria-expanded="true"
                    title="Collapse sidebar" className="grid size-8 place-items-center rounded-lg text-ink/45 transition hover:bg-ink/5 hover:text-ink">
                    <span aria-hidden className="text-lg leading-none">«</span>
                  </button>
                </div>
                <nav className="mt-9 space-y-1">
                  {items.map((l) => (
                    <Link key={l.key} to={l.to} aria-current={active === l.key ? 'page' : undefined}
                      className={`flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${active === l.key ? 'bg-ink text-white' : 'text-ink/65 hover:bg-ink/5 hover:text-ink'}`}>
                      <span aria-hidden className="w-4 text-center">{l.icon}</span>{l.label}
                    </Link>
                  ))}
                </nav>
                <AccountMenu name={user.full_name} email={user.email} onLogout={logout} />
              </>
            )}
          </aside>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          {!focus && (
            <header className="flex items-center justify-between border-b border-ink/10 bg-white px-5 py-4 md:hidden">
              <Logo to="/app" />
              <button onClick={logout} className="text-xs font-medium text-ink/60">Log out</button>
            </header>
          )}
          <main className={`flex-1 ${focus ? 'px-3 pb-4 pt-3' : 'px-5 pb-24 pt-6 sm:px-8 md:pb-10'}`}>
            <Outlet />
          </main>
          {!focus && (
            <nav className="fixed inset-x-0 bottom-0 z-20 flex justify-around border-t border-ink/10 bg-white py-2 md:hidden">
              {items.filter((l) => l.key !== 'settings').map((l) => (
                <Link key={l.key} to={l.to} aria-current={active === l.key ? 'page' : undefined}
                  className={`flex flex-col items-center px-2 text-[10px] ${active === l.key ? 'text-ink' : 'text-ink/45'}`}>
                  <span aria-hidden className="text-base">{l.icon}</span>{l.label}
                </Link>
              ))}
            </nav>
          )}
        </div>
      </div>
    </FocusContext.Provider>
  )
}

function AccountMenu({ name, email, onLogout }: { name: string; email: string; onLogout: () => void }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey) }
  }, [open])
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join('') || '?'
  return (
    <div ref={ref} className="relative mt-auto">
      {open && (
        <div role="menu" className="animate-fade-up absolute inset-x-0 bottom-full mb-2 rounded-2xl border border-ink/10 bg-white p-1.5 text-sm shadow-lg">
          <Link role="menuitem" to="/app/settings" onClick={() => setOpen(false)} className="block rounded-xl px-3 py-2 hover:bg-paper">Settings</Link>
          <Link role="menuitem" to="/app/how-it-works" onClick={() => setOpen(false)} className="block rounded-xl px-3 py-2 hover:bg-paper">How Lexis works</Link>
          <button role="menuitem" type="button" onClick={onLogout} className="block w-full rounded-xl px-3 py-2 text-left text-red-700 hover:bg-red-50">Log out</button>
        </div>
      )}
      <button type="button" onClick={() => setOpen((v) => !v)} aria-haspopup="menu" aria-expanded={open}
        className="flex w-full items-center gap-3 rounded-2xl bg-paper p-3 text-left transition hover:bg-ink/5">
        <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-ink text-[11px] font-semibold text-white">{initials}</span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold">{name}</span>
          <span className="block truncate text-xs text-ink/50">{email}</span>
        </span>
        <span aria-hidden className="text-ink/40">⋯</span>
      </button>
    </div>
  )
}
