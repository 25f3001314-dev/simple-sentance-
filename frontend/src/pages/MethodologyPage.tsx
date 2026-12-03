const SECTIONS = [
  { title: 'Text extraction', body: 'PDFs are read with pypdf (BSD licence). Each paragraph keeps its page number. Pages without a text layer are reported, never silently dropped.' },
  { title: 'Grammar & writing', body: 'A self-hosted LanguageTool server is the primary engine when configured; a small built-in rule set is used as an offline fallback. Errors and stylistic suggestions are kept separate.' },
  { title: 'Grammar model (on the server)', body: 'Every document is also checked by GECToR (Omelianchuk et al., 2020), a grammar model that tags each word with an edit instead of rewriting the sentence — proofbird/gector-bert-en, Apache-2.0, run on our server, so nothing is sent anywhere. Only edits that tested precise are shown (agreement, articles, verb form, singular/plural, easily confused words, repeated words), and never ones that change a number, negation, citation or content word. On published human writing it changed 0.8% of sentences; it does not check spelling.' },
  { title: 'AI proofreading (optional)', body: 'If you opt in, Sarvam AI works like a careful editor, in order: the document’s purpose and audience, then what each paragraph says and its role, then whether it fits the topic, and only then grammar judged in context — keeping meaning, intent and facts unchanged. It also reviews each grammar-model suggestion in context and removes the ones it rejects. Every AI suggestion is verified: the quoted text must exist in your document and the fix must change it. Where AI and rules flag the same words, the rule wins.' },
  { title: 'AI-content detection', body: 'Each paragraph of 50+ words is scored with Fast-DetectGPT (Bao et al., ICLR 2024) using GPT-2: AI text tends to choose words the model itself finds unusually likely. Scores are turned into probabilities with a calibration fitted on the HC3 dataset (human vs ChatGPT answers). The headline percentage is the share of analysed words in paragraphs at or above 50% probability. Shorter paragraphs are not scored.' },
  { title: 'Measured accuracy', body: 'On held-out ChatGPT-3.5 answers (HC3) the detector reached ROC-AUC 0.99 with 3% of human paragraphs wrongly flagged. On unseen GPT-4 text it caught 74% of AI paragraphs but flagged 12% of human ones, and on paraphrased GPT-4 text it caught only 11%.' },
  { title: 'Limitations', body: 'AI-detection scores are probabilistic and can be wrong, especially for formal academic or technical writing, non-native English, newer AI models and paraphrased text. A score is never proof of authorship and should not be used on its own to accuse anyone.' },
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
