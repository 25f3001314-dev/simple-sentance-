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
  { title: 'Grammar & spelling', body: 'Agreement, tense, articles, punctuation and spelling — each issue explained, never silently changed.', tag: 'Proofreading' },
  { title: 'Clarity & style', body: 'Wordy phrases, overlong sentences and readability, kept separate from real errors.', tag: 'Writing quality' },
  { title: 'AI-content analysis', body: 'See what share of your text looks AI-generated, paragraph by paragraph — from an open, evaluated detector, with its limits shown.', tag: 'AI detection' },
  { title: 'Private by design', body: 'Your documents stay on our server. Nothing is sent to third-party AI services without your consent.', tag: 'Security' },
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
        <p className="animate-fade-up mx-auto mt-6 max-w-md text-sm text-ink/55 sm:text-base" style={{ animationDelay: '120ms' }}>
          Lexis checks grammar, sharpens clarity and analyses AI-written patterns — all in one calm, private workspace.
        </p>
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
          <p>Built on open research —<br />LanguageTool, GECToR, Fast-DetectGPT.</p>
          <p className="text-right">✦<br />Less noise.<br />More clarity.</p>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-ink/10 bg-white">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 className="font-serif text-4xl sm:text-5xl">Everything your writing needs, <em>nothing it doesn't.</em></h2>
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((f) => (
              <article key={f.title} className="rounded-2xl border border-ink/10 bg-paper p-6 transition hover:-translate-y-1 hover:shadow-lg">
                <span className="text-[10px] font-semibold uppercase tracking-widest text-ink/40">{f.tag}</span>
                <h3 className="mt-3 text-lg font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-ink/60">{f.body}</p>
              </article>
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
        <div className="mx-auto grid max-w-6xl gap-10 px-6 py-20 md:grid-cols-2">
          <h2 className="font-serif text-4xl sm:text-5xl">Honest about <em>what AI detection can — and can't — do.</em></h2>
          <div className="space-y-4 text-sm leading-relaxed text-white/70">
            <p>AI-content scores are probabilistic estimates, not proof of authorship. Formal academic and technical writing can look statistically similar to machine text.</p>
            <p>That's why Lexis shows confidence per paragraph, marks text that is too short to classify, and publishes how its detectors are evaluated.</p>
            <Link to={primaryCta} className="inline-block rounded-full bg-white px-5 py-2.5 font-medium text-ink transition hover:bg-white/85">Try it on your document →</Link>
          </div>
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 py-8 text-xs text-ink/50 sm:flex-row">
        <Logo />
        <p>© {CURRENT_YEAR} Lexis. Open-source document intelligence.</p>
      </footer>
    </div>
  )
}
