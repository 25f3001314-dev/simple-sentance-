/**
 * Typed client for the Lexis backend API. All HTTP calls go through `request`
 * so auth headers and error handling live in one place.
 */

const TOKEN_KEY = 'lexis.token'
/** Fired on window when the server rejects the stored token (expired, or account no longer exists). */
export const SESSION_EXPIRED_EVENT = 'lexis:session-expired'

export interface User { id: number; email: string; full_name: string }
interface TokenResponse { access_token: string; user: User }

export type DocumentStatus = 'uploaded' | 'extracted' | 'analyzed' | 'failed'

export interface DocumentSummary {
  id: number
  original_filename: string
  file_type: 'pdf' | 'docx' | 'txt'
  size_bytes: number
  page_count: number
  word_count: number
  status: DocumentStatus
  ai_proofreading: boolean
  /** 0..1 share of analysed text in AI-like paragraphs; null if detection unavailable. */
  ai_text_share: number | null
  created_at: string
}

export interface Paragraph { index: number; page: number; text: string }

export interface GrammarIssue {
  paragraph_index: number
  offset: number
  length: number
  category: 'spelling' | 'grammar' | 'punctuation' | 'style' | 'clarity'
  severity: 'error' | 'suggestion'
  message: string
  replacements: string[]
  rule_id: string
  source: string
}

export interface WritingContext {
  document: {
    domain: string; topic: string; english_variety: string; tone?: string; key_terms: string[]
    purpose?: string; audience?: string
  }
  key_points: Record<string, string[]>
  /** Per paragraph: its job in the document and whether it serves the document's topic. */
  paragraphs?: Record<string, { role?: string; topic_alignment?: 'on-topic' | 'partly' | 'off-topic'; alignment_note?: string }>
}

export type RewriteGoal = 'clearer' | 'concise' | 'professional' | 'natural'
export interface RewriteResult { original: string; goal: RewriteGoal; rewrites: { text: string; explanation: string }[] }

export interface ParagraphDetection { paragraph_index: number; ai_probability: number | null; reason: string | null }

/** A sentence that may need a source: it relies on outside evidence and has no citation. */
export interface Claim { paragraph_index: number; offset: number; length: number; kind: string; message: string }
export type CitationStyle = 'apa' | 'mla' | 'chicago'
export interface FoundSource {
  title: string; authors: string[]; year: number | null; venue: string; doi: string; url: string
  open_access_url: string; cited_by: number; index: 'openalex' | 'crossref'
  relevance: number; closest_sentence: string
  citations: Record<CitationStyle, string>; in_text: Record<CitationStyle, string>
  /** From the optional AI review (only with AI proofreading consent). */
  verdict: 'supports' | 'contradicts' | 'related' | null; verdict_reason: string
}
export interface SourcesResult { claim: string; query: string; sources: FoundSource[]; index: string | null; ai_reviewed: boolean }
export interface OriginalityReport {
  status: 'running' | 'done' | 'failed'
  message?: string
  started_at?: string
  matched_share?: number
  checked_sentences?: number
  eligible_sentences?: number
  checked_words?: number
  matched_words?: number
  sources?: { title: string; url: string; index: 'wikipedia' | 'openalex'; matched_words: number }[]
  matches?: { paragraph_index: number; offset: number; length: number; matched_words: number; words: number; source: number; spans: [number, number][] }[]
  indexes_unavailable?: string[]
}

export interface Analysis {
  word_count: number
  pages_without_text: number[]
  grammar: {
    engine: string
    issues: GrammarIssue[]
    error_count: number
    suggestion_count: number
    by_category: Record<string, number>
    /** Present when AI proofreading ran: document domain/topic and each paragraph's key points. */
    context?: WritingContext | null
  }
  ai_detection: {
    status: 'ok' | 'not_configured'
    message?: string
    detector?: string
    ai_threshold?: number
    ai_text_share?: number | null
    coverage?: number
    overall_ai_probability: number | null
    paragraphs: ParagraphDetection[]
  }
  /** Missing on documents analysed before citations were added. */
  citations?: { claims: Claim[]; cited_sentences: number; has_references: boolean }
  originality?: OriginalityReport
}

export interface DocumentDetail extends DocumentSummary {
  error_message: string | null
  paragraphs: Paragraph[]
  analysis: Analysis | null
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(path, { ...init, headers })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?')
  }
  if (response.status === 401 && token) {
    tokenStore.clear()
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    // FastAPI puts messages in `detail`: a string, or a list of validation errors.
    const detail = body?.detail
    const message = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg).join(' ')
      : `Request failed (${response.status}).`
    throw new ApiError(response.status, message)
  }
  return body as T
}

export const api = {
  register: (full_name: string, email: string, password: string) =>
    request<TokenResponse>('/api/auth/register', { method: 'POST', body: JSON.stringify({ full_name, email, password }) }),
  login: (email: string, password: string) =>
    request<TokenResponse>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  me: () => request<User>('/api/auth/me'),

  listDocuments: () => request<DocumentSummary[]>('/api/documents'),
  getDocument: (id: number) => request<DocumentDetail>(`/api/documents/${id}`),
  health: () => request<{ status: string; ai_proofreading: boolean }>('/api/health'),

  /** `aiProofreading` is the user's consent to send this document's text to the AI provider. */
  uploadDocument: (file: File, aiProofreading: boolean) => {
    const form = new FormData()
    form.append('file', file)
    form.append('ai_proofreading', String(aiProofreading))
    return request<DocumentSummary>('/api/documents', { method: 'POST', body: form })
  },
  reanalyzeDocument: (id: number) => request<DocumentSummary>(`/api/documents/${id}/reanalyze`, { method: 'POST' }),
  deleteDocument: (id: number) => request<void>(`/api/documents/${id}`, { method: 'DELETE' }),
  /** Explicit user request: sends this passage and its paragraph to the AI provider. */
  rewrite: (id: number, body: { paragraph_index: number; start: number; end: number; goal: RewriteGoal }) =>
    request<RewriteResult>(`/api/documents/${id}/rewrite`, { method: 'POST', body: JSON.stringify(body) }),
  /** Explicit user request: sends the passage's topic words to OpenAlex (or Crossref). */
  findSources: (id: number, body: { paragraph_index: number; start: number; end: number }) =>
    request<SourcesResult>(`/api/documents/${id}/sources`, { method: 'POST', body: JSON.stringify(body) }),
  /** Explicit user request: sends short phrases from the document to Wikipedia and OpenAlex search. */
  startOriginality: (id: number) => request<OriginalityReport>(`/api/documents/${id}/originality`, { method: 'POST' }),
}
