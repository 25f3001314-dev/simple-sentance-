const SECTIONS = [
  { title: 'Text extraction', body: 'PDFs are read with pypdf (BSD licence). Each paragraph keeps its page number. Pages without a text layer are reported, never silently dropped.' },
  { title: 'Grammar & writing', body: 'A self-hosted LanguageTool server is the primary engine when configured; a small built-in rule set is used as an offline fallback. Errors and stylistic suggestions are kept separate.' },
  { title: 'AI proofreading (optional)', body: 'If you opt in, each paragraph is also checked by Sarvam AI, which finds errors rules miss and explains them. Every AI suggestion is verified: the quoted text must exist in your document and the fix must change it. Where AI and rules flag the same words, the rule wins.' },
  { title: 'AI-content detection (in development)', body: 'Planned: zero-shot statistical detectors (Fast-DetectGPT, Binoculars) combined through a calibrated model. Paragraphs under 50 words are not scored, because short text cannot be classified reliably.' },
  { title: 'Limitations', body: 'AI-detection scores are probabilistic and can be wrong, especially for formal academic or technical writing, non-native English, and paraphrased text. A score is never proof of authorship.' },
]

export function MethodologyPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="font-serif text-4xl sm:text-5xl">How Lexis <em>analyses your writing</em></h1>
      <div className="mt-8 space-y-4">
        {SECTIONS.map((s) => (
          <section key={s.title} className="rounded-3xl border border-ink/10 bg-white p-6">
            <h2 className="font-semibold">{s.title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-ink/65">{s.body}</p>
          </section>
        ))}
      </div>
    </div>
  )
}
