/** Authenticated app shell: sidebar on desktop, top bar + bottom tabs on mobile. */
import { NavLink, Navigate, Outlet } from 'react-router-dom'
import { Logo } from '../components/Logo'
import { useAuth } from '../features/auth/AuthContext'

const LINKS = [
  { to: '/app', label: 'Dashboard', icon: '◧', end: true },
  { to: '/app/upload', label: 'Upload', icon: '↑', end: false },
  { to: '/app/documents', label: 'Documents', icon: '☰', end: false },
  { to: '/app/methodology', label: 'Methodology', icon: '◎', end: false },
  { to: '/app/settings', label: 'Settings', icon: '⚙', end: false },
]

export function AppLayout() {
  const { user, loading, logout } = useAuth()
  if (loading) return <div className="grid min-h-screen place-items-center text-sm text-ink/50">Loading…</div>
  if (!user) return <Navigate to="/login" replace />

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${isActive ? 'bg-ink text-white' : 'text-ink/65 hover:bg-ink/5 hover:text-ink'}`

  return (
    <div className="flex min-h-screen bg-paper">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-ink/10 bg-white px-4 py-6 md:flex">
        <div className="px-2"><Logo to="/app" /></div>
        <nav className="mt-10 space-y-1">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end} className={linkClass}>
              <span className="w-4 text-center">{l.icon}</span>{l.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto rounded-2xl bg-paper p-3">
          <p className="truncate text-sm font-semibold">{user.full_name}</p>
          <p className="truncate text-xs text-ink/50">{user.email}</p>
          <button onClick={logout} className="mt-3 text-xs font-medium text-ink/60 underline underline-offset-4 hover:text-ink">Log out</button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-ink/10 bg-white px-5 py-4 md:hidden">
          <Logo to="/app" />
          <button onClick={logout} className="text-xs font-medium text-ink/60">Log out</button>
        </header>
        <main className="flex-1 px-5 pb-24 pt-6 sm:px-8 md:pb-10">
          <Outlet />
        </main>
        <nav className="fixed inset-x-0 bottom-0 z-20 flex justify-around border-t border-ink/10 bg-white py-2 md:hidden">
          {LINKS.slice(0, 4).map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}
              className={({ isActive }) => `flex flex-col items-center px-2 text-[10px] ${isActive ? 'text-ink' : 'text-ink/45'}`}>
              <span className="text-base">{l.icon}</span>{l.label}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  )
}
