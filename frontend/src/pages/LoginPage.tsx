import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { Logo } from '../components/Logo'
import { WaveBackground } from '../components/WaveBackground'
import { useAuth } from '../features/auth/AuthContext'

const MIN_PASSWORD_LENGTH = 8

export function LoginPage() {
  const [params, setParams] = useSearchParams()
  const isRegister = params.get('mode') === 'register'
  const { user, sessionExpired, login, register } = useAuth()
  const navigate = useNavigate()

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (user) return <Navigate to="/app" replace />

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (isRegister && password.length < MIN_PASSWORD_LENGTH) {
      setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters.`)
      return
    }
    setSubmitting(true)
    try {
      if (isRegister) await register(fullName, email, password)
      else await login(email, password)
      navigate('/app')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.')
    } finally {
      setSubmitting(false)
    }
  }

  const inputClass = 'w-full rounded-full border border-ink/10 bg-white/80 px-5 py-3 text-sm outline-none transition placeholder:text-ink/35 focus:border-ink/40 focus:bg-white'

  return (
    <div className="relative flex min-h-screen flex-col bg-[#e4e4e4]">
      <WaveBackground />

      <header className="relative z-10 mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-7">
        <Logo />
        <nav className="flex items-center gap-8 text-[11px] font-semibold uppercase tracking-widest text-ink/70">
          <Link to="/" className="hover:text-ink">Home</Link>
          <a href="/#features" className="hidden hover:text-ink sm:block">Features</a>
          <a href="/#methodology" className="hidden hover:text-ink sm:block">About</a>
        </nav>
      </header>

      <main className="relative z-10 flex flex-1 items-start justify-center px-6 pb-16 pt-6 sm:pt-12">
        <div className="w-full max-w-sm text-center">
          <h1 className="animate-fade-up text-4xl font-bold tracking-tight text-ink/85 sm:text-5xl">
            {isRegister ? 'Create account' : 'Welcome'}
          </h1>
          <p className="animate-fade-up mt-2 text-base font-medium text-ink/70" style={{ animationDelay: '80ms' }}>
            {isRegister ? 'Start analysing your documents' : 'Back to your workspace'}
          </p>

          <form onSubmit={handleSubmit} className="animate-fade-up mt-8 space-y-3" style={{ animationDelay: '160ms' }}>
            {isRegister && (
              <input className={inputClass} placeholder="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} required autoComplete="name" />
            )}
            <input className={inputClass} type="email" placeholder="Email address" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            <input className={inputClass} type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required
              autoComplete={isRegister ? 'new-password' : 'current-password'} />

            {sessionExpired && !error && (
              <p className="rounded-2xl bg-amber-50 px-4 py-2 text-xs text-amber-800">
                Your session has ended. Please log in again — on the free demo server, accounts reset when the app restarts.
              </p>
            )}
            {error && <p role="alert" className="rounded-2xl bg-red-50 px-4 py-2 text-xs text-red-700">{error}</p>}

            <button type="submit" disabled={submitting}
              className="mx-auto mt-2 block rounded-full bg-[#3a3a3a] px-8 py-2.5 text-[11px] font-bold uppercase tracking-widest text-white shadow-md transition hover:bg-ink disabled:opacity-60">
              {submitting ? 'Please wait…' : isRegister ? 'Create account' : 'Log in'}
            </button>
          </form>

          <p className="mt-6 text-xs text-ink/60">
            {isRegister ? 'Already have an account?' : 'New to Lexis?'}{' '}
            <button type="button" onClick={() => { setError(null); setParams(isRegister ? {} : { mode: 'register' }) }}
              className="font-semibold text-ink underline underline-offset-4">
              {isRegister ? 'Log in' : 'Create an account'}
            </button>
          </p>
        </div>
      </main>
    </div>
  )
}
