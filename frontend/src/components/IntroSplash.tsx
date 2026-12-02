/**
 * Short, ad-style opening sequence shown once per browser session:
 * the wordmark rises letter by letter, a loading line fills, then a black
 * curtain lifts to reveal the landing page. Respects reduced-motion
 * (via index.css) and can be skipped.
 */
import { useEffect, useState } from 'react'

const SEEN_KEY = 'lexis.introSeen'
const WORDMARK = 'LEXIS'
const HOLD_MS = 2400 // time before the curtain starts lifting
const CURTAIN_MS = 900 // must match .animate-curtain-up duration

export function useIntroSplash(): [boolean, () => void] {
  const [visible, setVisible] = useState(() => sessionStorage.getItem(SEEN_KEY) !== '1')
  const dismiss = () => {
    sessionStorage.setItem(SEEN_KEY, '1')
    setVisible(false)
  }
  return [visible, dismiss]
}

export function IntroSplash({ onDone }: { onDone: () => void }) {
  const [leaving, setLeaving] = useState(false)

  useEffect(() => {
    const lift = setTimeout(() => setLeaving(true), HOLD_MS)
    const done = setTimeout(onDone, HOLD_MS + CURTAIN_MS)
    return () => { clearTimeout(lift); clearTimeout(done) }
  }, [onDone])

  return (
    <div
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center bg-ink text-white ${leaving ? 'animate-curtain-up' : ''}`}
      role="presentation"
    >
      <div className="flex overflow-hidden font-serif text-7xl leading-none tracking-tight sm:text-9xl">
        {WORDMARK.split('').map((ch, i) => (
          <span key={i} className="animate-letter-rise inline-block" style={{ animationDelay: `${150 + i * 90}ms` }}>
            {ch}
          </span>
        ))}
      </div>
      <p className="animate-fade-up mt-6 text-sm uppercase tracking-[0.35em] text-white/60" style={{ animationDelay: '900ms' }}>
        Read clearer · Write truer
      </p>
      <div className="mt-10 h-px w-56 overflow-hidden bg-white/15">
        <div className="animate-counter-fill h-full bg-accent" style={{ animationDelay: '300ms' }} />
      </div>
      <button
        onClick={onDone}
        className="absolute bottom-8 right-8 text-xs uppercase tracking-widest text-white/50 transition hover:text-white"
      >
        Skip intro
      </button>
    </div>
  )
}
