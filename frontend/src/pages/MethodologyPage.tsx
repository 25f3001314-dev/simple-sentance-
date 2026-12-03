const SECTIONS = [
  { title: 'Text extraction', body: 'PDFs are read with pypdf (BSD licence). Each paragraph keeps its page number. Pages without a text layer are reported, never silently dropped.' },
  { title: 'Grammar & writing', body: 'A self-hosted LanguageTool server is the primary engine when configured; a small built-in rule set is used as an offline fallback. Errors and stylistic suggestions are kept separate.' },
  { title: 'Grammar model (on the server)', body: 'Every document is also checked by GECToR (Omelianchuk et al., 2020), a grammar model that tags each word with an edit instead of rewriting the sentence — proofbird/gector-bert-en, Apache-2.0, run on our server, so nothing is sent anywhere. Only edits that tested precise are shown (agreement, articles, verb form, singular/plural, easily confused words, repeated words), and never ones that change a number, negation, citation or content word. On published human writing it changed 0.8% of sentences; it does not check spelling.' },
  { title: 'AI proofreading (optional)', body: 'If you opt in, Sarvam AI works like a careful editor, in order: the document’s purpose and audience, then what each paragraph says and its role, then whether it fits the topic, and only then grammar judged in context — keeping meaning, intent and facts unchanged. It also reviews each grammar-model suggestion in context and removes the ones it rejects. Every AI suggestion is verified: the quoted text must exist in your document and the fix must change it. Where AI and rules flag the same words, the rule wins.' },
  { title: 'Claims that may need a source', body: 'On our server, nothing sent anywhere. A sentence is flagged only when it plainly relies on outside evidence — “previous studies have shown…”, a statistic about a population, “it is well known that…” — and has no citation, and the next sentence has none either. Your own results (“we found…”, “in this study…”) and pointers to your figures are never flagged. Measured on CiteWorth (sentences from published papers, citations removed): when Lexis flags a sentence, the authors had cited it 71% of the time, against 32% for a sentence picked at random. It finds about 1 in 16 cited sentences, so it is a prompt, not a full audit: select any other sentence to look for sources too.' },
  { title: 'Finding sources', body: 'Only when you click “Find sources”: the sentence’s topic words (not the sentence) are searched in OpenAlex, a free index of over 250 million scholarly works, or Crossref if OpenAlex is busy. Lexis re-ranks the results by how closely the title and abstract match your claim and shows the abstract sentence closest to it, with the citation in APA 7, MLA 9 or Chicago. In a test with 200 published conclusions, the paper they came from was the first suggestion for 137. A source on the same topic does not always back your exact claim — read it before you cite it. With AI proofreading on, Sarvam AI also labels each source as supporting, contradicting or only related, from its abstract.' },
  { title: 'Originality check', body: 'Only when you click “Check originality”: up to 40 sentences, spread over the document, are searched as exact 8-word phrases in Wikipedia and in scholarly titles and abstracts (OpenAlex). Each hit is compared on our server, word by word; a sentence counts as matching only where at least 10 words in a row are identical and they cover 40% of it, so common phrases are ignored. The score is the share of checked words that match. In testing it found 96% of sentences copied from scholarly abstracts and about half of those copied from (2016) Wikipedia, and wrongly matched 1 of 190 unpublished sentences. It does not cover paywalled full texts, most websites or other students’ work, and it does not catch reworded copying, so a low score is not proof of originality, and a match may be a quotation you have cited.' },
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
