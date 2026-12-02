/**
 * Landing-page centrepiece: a document sheet with highlighted passages,
 * surrounded by a curved ring of floating glass "feature" cards.
 * Pure CSS/SVG, no image assets.
 */

const RING_CARDS = [
  // x/y are the card centre as a % of the visual's box; mobileHidden keeps small screens uncluttered.
  { title: 'Grammar', sub: 'Errors, fixed', dot: 'bg-lime-400', x: '13%', y: '22%', r: -12, delay: '0s', mobileHidden: false },
  { title: 'Clarity', sub: 'Say it simpler', dot: 'bg-sky-400', x: '22%', y: '64%', r: -5, delay: '1.2s', mobileHidden: true },
  { title: 'AI insight', sub: 'Pattern analysis', dot: 'bg-violet-400', x: '78%', y: '60%', r: 6, delay: '.6s', mobileHidden: false },
  { title: 'Report', sub: 'Export as PDF', dot: 'bg-orange-400', x: '87%', y: '18%', r: 12, delay: '1.8s', mobileHidden: true },
]

export function HeroVisual() {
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
            <span className="rounded-full bg-ink px-2 py-0.5 text-[9px] font-medium text-white">Analysing</span>
          </div>
          <div className="space-y-2.5 text-[10.5px] leading-relaxed text-ink/70">
            <p>
              Histopathology is <span className="rounded bg-red-100 px-0.5 text-red-700 underline decoration-red-400 decoration-wavy">a important</span> branch
              of medical science that studies tissue.
            </p>
            <p>
              <span className="rounded bg-violet-100 px-0.5 text-violet-800">It provides valuable information about the nature of a disease and its progression.</span>
            </p>
            <p>
              <span className="rounded bg-sky-100 px-0.5 text-sky-800">Due to the fact that</span> samples vary, careful fixation matters.
            </p>
            <div className="space-y-1.5 pt-1">
              <div className="h-1.5 w-full rounded bg-ink/10" />
              <div className="h-1.5 w-5/6 rounded bg-ink/10" />
              <div className="h-1.5 w-2/3 rounded bg-ink/10" />
            </div>
          </div>
        </div>
      </div>

      {/* Ring cards */}
      {RING_CARDS.map((c) => (
        <div
          key={c.title}
          className={`absolute z-10 -translate-x-1/2 ${c.mobileHidden ? 'hidden sm:block' : ''}`}
          style={{ left: c.x, top: c.y }}
        >
          <div className="animate-float" style={{ animationDelay: c.delay }}>
            <div className="glass w-32 rounded-2xl px-3 py-2.5 sm:w-44 sm:px-3.5 sm:py-3" style={{ transform: `rotate(${c.r}deg)` }}>
              <div className="flex items-center gap-2">
                <span className={`size-2.5 rounded-full ${c.dot}`} />
                <span className="text-sm font-semibold">{c.title}</span>
              </div>
              <p className="mt-0.5 pl-[18px] text-[11px] text-ink/50">{c.sub}</p>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
