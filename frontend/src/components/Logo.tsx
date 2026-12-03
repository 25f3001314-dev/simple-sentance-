import { Link } from 'react-router-dom'

export function Logo({ to = '/', invert = false }: { to?: string; invert?: boolean }) {
  return (
    <Link to={to} className={`inline-flex items-center gap-2 font-semibold tracking-tight ${invert ? 'text-white' : 'text-ink'}`}>
      <LogoMark invert={invert} />
      Lexis
    </Link>
  )
}

/** The Lexis "L" mark on its own (also the collapsed sidebar's expand button). */
export function LogoMark({ invert = false }: { invert?: boolean }) {
  return (
    <span className={`grid size-7 place-items-center rounded-lg ${invert ? 'bg-white text-ink' : 'bg-ink text-white'}`}>
      <svg viewBox="0 0 32 32" className="size-5" aria-hidden>
        <path d="M11 8v16h10" stroke="currentColor" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="22" cy="10" r="2.2" fill="#a3e635" />
      </svg>
    </span>
  )
}
