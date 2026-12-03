import { Fragment } from 'react'
import { Link } from 'react-router-dom'
import { HeroVisual } from '../components/HeroVisual'
import { IntroSplash, useIntroSplash } from '../components/IntroSplash'
import { Logo } from '../components/Logo'
import { useAuth } from '../features/auth/AuthContext'

const NAV = [
  { label: 'Features', href: '#features' },
  { label: 'How it works', href: '#how' },
  { label: 'Methodology', href: '#methodology' },
]

const FEATURES = [
  'Grammar & spelling',
  'Clarity & style',
  'AI detection',
  'Private by design',
]

const STEPS = [
  { n: '01', title: 'Upload', body: 'Drop a PDF, DOCX or TXT file. Text is extracted page by page.' },
  { n: '02', title: 'Analyse', body: 'Grammar, clarity and AI-pattern checks run on every paragraph.' },
  { n: '03', title: 'Review', body: 'Inspect highlights, accept or reject each suggestion, download the report.' },
]

const CURRENT_YEAR = new Date().getFullYear()

export function LandingPage() {
  const [showIntro, dismissIntro] = useIntroSplash()
  const { user } = useAuth()
  const primaryCta = user ? '/app' : '/login?mode=register'

  return (
    <div className="min-h-screen overflow-x-hidden bg-paper">
      {showIntro && <IntroSplash onDone={dismissIntro} />}

      {/* Header */}
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <Logo />
        <nav className="hidden items-center gap-1 rounded-full border border-ink/10 bg-white/60 p-1 text-xs font-medium md:flex">
          {NAV.map((item) => (
            <a key={item.href} href={item.href} className="rounded-full px-4 py-1.5 text-ink/70 transition hover:bg-white hover:text-ink">
              {item.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          {!user && <Link to="/login" className="hidden text-sm font-medium text-ink/70 hover:text-ink sm:block">Log in</Link>}
          <Link to={primaryCta} className="rounded-full bg-ink px-4 py-2 text-xs font-medium text-white transition hover:bg-ink/85">
            {user ? 'Open dashboard ↗' : 'Get started ↗'}
          </Link>
        </div>
      </header>

      {/* Hero */}
      <section className="relative mx-auto max-w-6xl px-6 pt-10 text-center sm:pt-16">
        <h1 className="animate-fade-up font-serif text-5xl leading-[0.95] tracking-tight sm:text-7xl lg:text-8xl">
          A clearer read<br />
          <em className="italic">for every document.</em>
        </h1>
        <div className="animate-fade-up mt-8 flex items-center justify-center gap-3" style={{ animationDelay: '220ms' }}>
          <Link to={primaryCta} className="whitespace-nowrap rounded-full bg-ink px-4 py-2.5 text-xs font-medium text-white transition hover:bg-ink/85 sm:px-5 sm:text-sm">
            Upload a document →
          </Link>
          <a href="#how" className="flex items-center gap-2 whitespace-nowrap rounded-full border border-ink/10 bg-white px-4 py-2.5 text-xs font-medium transition hover:border-ink/30 sm:px-5 sm:text-sm">
            <span className="grid size-4 place-items-center rounded-full bg-ink text-[7px] text-white">▶</span>
            See how it works
          </a>
        </div>

        {/* Side cards (desktop) */}
        <div className="glass animate-float-slow absolute left-6 top-56 hidden w-44 rounded-2xl p-4 text-left lg:block">
          <div className="mb-2 text-ink/40">✎</div>
          <p className="text-sm font-semibold leading-tight">Turn drafts into polished work.</p>
          <p className="mt-1 text-[11px] text-ink/50">Check, refine and export.</p>
        </div>
        <div className="glass animate-float absolute right-6 top-72 hidden w-44 rounded-2xl p-4 text-left lg:block" style={{ animationDelay: '1s' }}>
          <div className="mb-2 flex gap-1">
            {['bg-lime-400', 'bg-violet-400', 'bg-sky-400'].map((c) => <span key={c} className={`size-3 rounded-full ${c}`} />)}
          </div>
          <p className="text-sm font-semibold leading-tight">Every issue, explained.</p>
          <p className="mt-1 text-[11px] text-ink/50">Accept or reject each one.</p>
        </div>

        <div className="mt-6"><HeroVisual /></div>

        <div className="flex items-end justify-between pb-10 text-left text-[11px] text-ink/45">
          <p>Built on open research —<br />rule-based checks, GECToR, Fast-DetectGPT, optional Sarvam AI.</p>
          <p className="text-right">✦<br />Less noise.<br />More clarity.</p>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-ink/10 bg-white">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 className="font-serif text-4xl sm:text-5xl">Everything your writing needs, <em>nothing it doesn't.</em></h2>
          <div className="mt-12 flex flex-col items-center lg:flex-row lg:items-center">
            {FEATURES.map((feature, i) => (
              <Fragment key={feature}>
                {i > 0 && <FlowArrow flip={i % 2 === 0} />}
                <article className="w-full max-w-xs rounded-2xl border border-ink/10 bg-paper p-5 text-center transition hover:-translate-y-1 hover:shadow-lg lg:max-w-none lg:flex-1">
                  <h3 className="whitespace-nowrap text-sm font-semibold">{feature}</h3>
                </article>
              </Fragment>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="mx-auto max-w-6xl px-6 py-20">
        <h2 className="font-serif text-4xl sm:text-5xl">Three steps. <em>One clear report.</em></h2>
        <div className="mt-12 grid gap-8 md:grid-cols-3">
          {STEPS.map((s) => (
            <div key={s.n} className="border-t border-ink pt-5">
              <span className="font-serif text-3xl italic text-ink/40">{s.n}</span>
              <h3 className="mt-2 text-xl font-semibold">{s.title}</h3>
              <p className="mt-2 text-sm text-ink/60">{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Methodology */}
      <section id="methodology" className="bg-ink text-white">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-8 px-6 py-20 text-center">
          <h2 className="font-serif text-4xl sm:text-5xl">Honest about <em>what AI detection can — and can't — do.</em></h2>
          <Link to={primaryCta} className="rounded-full bg-white px-5 py-2.5 text-sm font-medium text-ink transition hover:bg-white/85">Try it on your document →</Link>
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 py-8 text-xs text-ink/50 sm:flex-row">
        <Logo />
        <p>© {CURRENT_YEAR} Lexis. Open-source document intelligence.</p>
      </footer>
    </div>
  )
}

/** Dotted curved arrow linking two feature pills: horizontal on desktop, vertical on mobile. */
function FlowArrow({ flip }: { flip: boolean }) {
  return (
    <>
      <svg viewBox="0 0 64 32" className={`hidden h-8 w-16 shrink-0 text-ink/35 lg:block ${flip ? '-scale-y-100' : ''}`} fill="none" aria-hidden="true">
        <path d="M4 22 C 20 2, 40 2, 56 18" stroke="currentColor" strokeWidth="1.5" strokeDasharray="3 4" strokeLinecap="round" />
        <path d="M49 17 L57 19 L54 11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <svg viewBox="0 0 32 48" className={`h-12 w-8 shrink-0 text-ink/35 lg:hidden ${flip ? '-scale-x-100' : ''}`} fill="none" aria-hidden="true">
        <path d="M12 4 C 28 16, 28 30, 15 42" stroke="currentColor" strokeWidth="1.5" strokeDasharray="3 4" strokeLinecap="round" />
        <path d="M13 34 L14 43 L22 40" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </>
  )
}
