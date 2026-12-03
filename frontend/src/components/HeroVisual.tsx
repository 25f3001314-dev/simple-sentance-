/** A quiet document preview showing a word-level correction suggestion. */
export function HeroVisual() {
  return (
    <div aria-hidden="true" className="mx-auto flex min-h-[300px] w-full max-w-3xl items-center justify-center px-4 sm:min-h-[360px]">
      <div className="relative w-full max-w-lg rounded-3xl border border-ink/10 bg-white p-6 text-left shadow-[0_30px_70px_-35px_rgba(10,10,10,.35)] sm:p-9">
        <div className="mb-6 flex items-center justify-between border-b border-ink/5 pb-3">
          <span className="text-xs font-medium text-ink/50">Essay.docx</span>
          <span className="rounded-full bg-lime-100 px-2.5 py-1 text-[10px] font-medium text-lime-800">Writing check</span>
        </div>
        <div className="space-y-4 text-sm leading-7 text-ink/70">
          <p>
            The results{' '}
            <span className="rounded bg-red-50 px-1 text-red-700 underline decoration-wavy decoration-red-400 underline-offset-4">was</span>
            {' '}clear and easy to understand.
          </p>
          <p className="text-ink/40">The team shared its findings with the community.</p>
        </div>
        <div className="absolute left-10 top-[58%] z-10 w-[min(18rem,calc(100%-5rem))] rounded-2xl border border-ink/10 bg-white p-4 shadow-xl sm:left-14">
          <p className="text-[11px] font-medium text-ink/45">Grammar</p>
          <p className="mt-1 text-sm">
            <span className="text-ink/40 line-through">was</span>
            {' → '}
            <span className="font-semibold text-lime-800">were</span>
          </p>
          <p className="mt-3 inline-flex rounded-full bg-ink px-3 py-1 text-[10px] font-medium text-white">Use suggestion</p>
        </div>
      </div>
    </div>
  )
}
