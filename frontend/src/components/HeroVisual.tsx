/**
 * Landing-page centrepiece: a document sheet that fixes a random handful of
 * spelling mistakes live, surrounded by a ring of glass "feature" cards that
 * hop between positions with a pixel-dissolve effect.
 * Pure CSS/SVG, no image assets. Static when the user prefers reduced motion.
 */
import { useEffect, useMemo, useState } from 'react'
import { pickFixes } from './heroSpellings'

// Positions on the ring: card centre as a % of the visual's box. mobileHidden keeps small screens uncluttered.
const SLOTS = [
  { x: '13%', y: '22%', r: -12, mobileHidden: false },
  { x: '87%', y: '18%', r: 12, mobileHidden: true },
  { x: '78%', y: '60%', r: 6, mobileHidden: false },
  { x: '22%', y: '64%', r: -5, mobileHidden: true },
]

const RING_CARDS = [
  { title: 'Grammar', sub: 'Errors, fixed', dot: 'bg-lime-400' },
  { title: 'Report', sub: 'Export as PDF', dot: 'bg-orange-400' },
  { title: 'AI insight', sub: 'Pattern analysis', dot: 'bg-violet-400' },
  { title: 'Clarity', sub: 'Say it simpler', dot: 'bg-sky-400' },
]

const HOP_EVERY_MS = 3500
const HOP_OUT_MS = 750 // pixel-out (.45s) + the largest per-card stagger

// One spelling fix: show the mistake, dissolve it, show the correction, move on.
const PHASE_MS = { wrong: 1300, fixing: 450, right: 1400 } as const
type Phase = keyof typeof PHASE_MS

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = () => setReduced(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return reduced
}

function useSpellingCycle(count: number, enabled: boolean) {
  const [index, setIndex] = useState(0)
  const [phase, setPhase] = useState<Phase>(enabled ? 'wrong' : 'right')
  const done = !enabled || (index === count - 1 && phase === 'right')

  useEffect(() => {
    if (done) return
    const timer = window.setTimeout(() => {
      if (phase === 'wrong') setPhase('fixing')
      else if (phase === 'fixing') setPhase('right')
      else {
        setIndex((i) => i + 1)
        setPhase('wrong')
      }
    }, PHASE_MS[phase])
    return () => window.clearTimeout(timer)
  }, [phase, done])

  return { index, phase, done }
}

function useRingHops(enabled: boolean) {
  const [tick, setTick] = useState(0)
  const [leaving, setLeaving] = useState(false)

  useEffect(() => {
    if (!enabled) return
    let swap: number | undefined
    const hop = window.setInterval(() => {
      setLeaving(true)
      swap = window.setTimeout(() => {
        setTick((t) => t + 1)
        setLeaving(false)
      }, HOP_OUT_MS)
    }, HOP_EVERY_MS)
    return () => {
      window.clearInterval(hop)
      window.clearTimeout(swap)
    }
  }, [enabled])

  return { tick, leaving }
}

export function HeroVisual() {
  const reducedMotion = usePrefersReducedMotion()
  const fixes = useMemo(() => pickFixes(), [])
  const { index, phase, done } = useSpellingCycle(fixes.length, !reducedMotion)
  const { tick, leaving } = useRingHops(!reducedMotion)
  const [before, wrong, right, after] = fixes[index]
  const fixedCount = index + (phase === 'right' ? 1 : 0)

  return (
    <div className="relative mx-auto h-[340px] w-full max-w-3xl sm:h-[420px]" aria-hidden>
      {/* Soft ring the cards sit on */}
      <div className="absolute left-1/2 top-[58%] h-40 w-[88%] -translate-x-1/2 -translate-y-1/2 rounded-[50%] border border-ink/10" />
      <div className="absolute left-1/2 top-[58%] h-56 w-[70%] -translate-x-1/2 -translate-y-1/2 rounded-[50%] border border-dashed border-ink/10" />

      {/* Document sheet */}
      <div className="animate-float-slow absolute left-1/2 top-4 w-[230px] -translate-x-1/2 sm:w-[270px]">
        <div className="rotate-[-3deg] rounded-2xl bg-white p-5 shadow-[0_40px_80px_-30px_rgba(10,10,10,.45)] ring-1 ring-ink/5">
          <div className="mb-4 flex items-center justify-between">
            <span className="text-[10px] font-semibold uppercase tracking-widest text-ink/40">Essay.pdf</span>
            <span className={`rounded-full px-2 py-0.5 text-[9px] font-medium text-white transition-colors ${done ? 'bg-lime-600' : 'bg-ink'}`}>
              {done ? `${fixes.length} fixed ✓` : 'Analysing'}
            </span>
          </div>
          <div className="space-y-2.5 text-[10.5px] leading-relaxed text-ink/70">
            {/* Live spelling fix */}
            <p key={index} className={`min-h-[2.6em] ${reducedMotion ? '' : 'animate-pixel-in'}`}>
              {before}{' '}
              {phase === 'right' ? (
                <span key="right" className={`rounded bg-lime-100 px-0.5 font-medium text-lime-800 ${reducedMotion ? '' : 'animate-pixel-in'}`}>
                  {right}
                </span>
              ) : (
                <span
                  key="wrong"
                  className={`rounded bg-red-100 px-0.5 text-red-700 underline decoration-red-400 decoration-wavy ${phase === 'fixing' ? 'animate-pixel-out' : ''}`}
                >
                  {wrong}
                </span>
              )}{' '}
              {after}
            </p>
            <p>
              <span className="rounded bg-violet-100 px-0.5 text-violet-800">It provides valuable information about the nature of a disease and its progression.</span>
            </p>
            <p>
              <span className="rounded bg-sky-100 px-0.5 text-sky-800">Due to the fact that</span> samples vary, careful fixation matters.
            </p>
            <div className="flex items-center gap-2 pt-1">
              <div className="h-1 flex-1 overflow-hidden rounded bg-ink/10">
                <div className="h-full rounded bg-lime-500 transition-[width] duration-500" style={{ width: `${(fixedCount / fixes.length) * 100}%` }} />
              </div>
              <span className="text-[9px] tabular-nums text-ink/40">Spelling {fixedCount}/{fixes.length}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Ring cards: each hops to the next slot with a pixel dissolve */}
      {RING_CARDS.map((c, i) => {
        const slot = SLOTS[(i + tick) % SLOTS.length]
        const motion = reducedMotion ? '' : leaving ? 'animate-pixel-out' : 'animate-pixel-in'
        return (
          <div
            key={`${c.title}-${tick}-${leaving}`}
            className={`absolute z-10 -translate-x-1/2 ${slot.mobileHidden ? 'hidden sm:block' : ''}`}
            style={{ left: slot.x, top: slot.y }}
          >
            <div className={motion} style={{ animationDelay: `${i * 90}ms` }}>
              <div className="animate-float" style={{ animationDelay: `${i * 0.6}s` }}>
                <div className="glass w-32 rounded-2xl px-3 py-2.5 sm:w-44 sm:px-3.5 sm:py-3" style={{ transform: `rotate(${slot.r}deg)` }}>
                  <div className="flex items-center gap-2">
                    <span className={`size-2.5 rounded-full ${c.dot}`} />
                    <span className="text-sm font-semibold">{c.title}</span>
                  </div>
                  <p className="mt-0.5 pl-[18px] text-[11px] text-ink/50">{c.sub}</p>
                </div>
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}
