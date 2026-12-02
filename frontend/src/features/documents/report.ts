/** Builds downloadable files (Markdown report, corrected text) in the browser. */
import type { DocumentDetail } from '../../services/api'
import { applyAccepted, type Decisions } from './issues'

export function downloadFile(filename: string, content: string, type = 'text/plain') {
  const url = URL.createObjectURL(new Blob([content], { type: `${type};charset=utf-8` }))
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  URL.revokeObjectURL(url)
}

const baseName = (doc: DocumentDetail) => doc.original_filename.replace(/\.[^.]+$/, '')

function issuesFor(doc: DocumentDetail, index: number) {
  return (doc.analysis?.grammar.issues ?? []).filter((i) => i.paragraph_index === index)
}

export function buildCorrectedText(doc: DocumentDetail, decisions: Decisions): string {
  return doc.paragraphs.map((p) => applyAccepted(p, issuesFor(doc, p.index), decisions)).join('\n\n')
}

export function buildMarkdownReport(doc: DocumentDetail): string {
  const a = doc.analysis
  const lines = [
    `# Lexis analysis report — ${doc.original_filename}`,
    '',
    `- Generated: ${new Date().toLocaleString()}`,
    `- Pages: ${doc.page_count} · Words: ${doc.word_count} · Paragraphs: ${doc.paragraphs.length}`,
    '',
    '## Grammar & writing',
    '',
    `Engine: ${a?.grammar.engine ?? 'n/a'} — ${a?.grammar.error_count ?? 0} errors, ${a?.grammar.suggestion_count ?? 0} suggestions.`,
    '',
  ]
  for (const p of doc.paragraphs) {
    const issues = issuesFor(doc, p.index)
    if (!issues.length) continue
    lines.push(`### Paragraph ${p.index + 1} (page ${p.page})`, '')
    for (const i of issues) {
      const original = p.text.slice(i.offset, i.offset + i.length)
      const fix = i.replacements.length ? ` → **${i.replacements[0]}**` : ''
      lines.push(`- [${i.severity}/${i.category}] "${original}"${fix} — ${i.message}`)
    }
    lines.push('')
  }
  lines.push('## AI-content analysis', '')
  if (a?.ai_detection.status === 'ok' && a.ai_detection.overall_ai_probability !== null) {
    lines.push(`Estimated AI-likeness: ${(a.ai_detection.overall_ai_probability * 100).toFixed(0)}% (detector: ${a.ai_detection.detector}).`)
  } else {
    lines.push(a?.ai_detection.message ?? 'Not available.')
  }
  lines.push('', '> AI-detection scores are probabilistic estimates and cannot prove authorship.')
  return lines.join('\n')
}

export function downloadReport(doc: DocumentDetail) {
  downloadFile(`${baseName(doc)}-lexis-report.md`, buildMarkdownReport(doc), 'text/markdown')
}

export function downloadCorrected(doc: DocumentDetail, decisions: Decisions) {
  downloadFile(`${baseName(doc)}-corrected.txt`, buildCorrectedText(doc, decisions))
}
