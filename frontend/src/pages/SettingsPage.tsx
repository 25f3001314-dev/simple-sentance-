import { useAuth } from '../features/auth/AuthContext'

export function SettingsPage() {
  const { user, logout } = useAuth()
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="font-serif text-4xl sm:text-5xl">Settings</h1>
      <section className="mt-8 rounded-3xl border border-ink/10 bg-white p-6">
        <h2 className="text-sm font-semibold">Account</h2>
        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex justify-between"><dt className="text-ink/50">Name</dt><dd>{user?.full_name}</dd></div>
          <div className="flex justify-between"><dt className="text-ink/50">Email</dt><dd>{user?.email}</dd></div>
        </dl>
      </section>
      <section className="mt-4 rounded-3xl border border-ink/10 bg-white p-6">
        <h2 className="text-sm font-semibold">Privacy</h2>
        <p className="mt-2 text-sm text-ink/60">Documents are processed on this server only. Optional features that use external AI providers will always ask for your consent first.</p>
      </section>
      <button onClick={logout} className="mt-6 rounded-full border border-ink/15 bg-white px-5 py-2 text-sm">Log out</button>
    </div>
  )
}
