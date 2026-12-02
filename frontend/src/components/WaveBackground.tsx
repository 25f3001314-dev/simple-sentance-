/** Fine-line wave pattern with concentric circles, used behind the auth pages. */

function WaveBundle({ flip = false }: { flip?: boolean }) {
  const lines = Array.from({ length: 28 }, (_, i) => i)
  return (
    <svg viewBox="0 0 1200 300" preserveAspectRatio="none" className={`h-full w-full ${flip ? '-scale-x-100' : ''}`}>
      {lines.map((i) => (
        <path
          key={i}
          d={`M0 ${170 + i * 2} C 250 ${40 + i * 5}, 450 ${300 - i * 3}, 700 ${150 + i * 2} S 1050 ${60 + i * 4}, 1200 ${140 + i}`}
          fill="none"
          stroke="currentColor"
          strokeWidth="0.6"
          opacity={0.18 + (i % 4) * 0.04}
        />
      ))}
    </svg>
  )
}

function Rings({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 200 200" className={className}>
      {[96, 86, 76].map((r) => (
        <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="currentColor" strokeWidth="0.6" opacity="0.35" />
      ))}
    </svg>
  )
}

export function WaveBackground() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden text-ink" aria-hidden>
      <div className="absolute inset-x-0 bottom-0 h-[55%]"><WaveBundle /></div>
      <div className="absolute inset-x-0 bottom-[-8%] h-[45%] opacity-70"><WaveBundle flip /></div>
      <Rings className="absolute -left-24 bottom-10 size-80" />
      <Rings className="absolute -right-24 bottom-16 size-80" />
    </div>
  )
}
