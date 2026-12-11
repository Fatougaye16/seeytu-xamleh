import { request } from './client'

export interface Source {
  number: number
  document_id: string
  title: string | null
  authors?: string | null
  published?: string | null
  doi?: string | null
  url?: string | null
  content_type?: string | null
  /** "openalex" | "arxiv" for fetched papers, "upload" for the user's own documents. */
  source?: string | null
  passage?: string | null
}

export interface AskResponse {
  answer: string
  sources: Source[]
}

export interface AskOptions {
  signal?: AbortSignal
  /** Signed in, answers also draw on your uploads. */
  token?: string | null
  /** Answer only from this uploaded document. */
  documentId?: string
  topK?: number
}

export function ask(question: string, opts: AskOptions = {}): Promise<AskResponse> {
  return request<AskResponse>('/api/websearch/ask', {
    query: { question, top_k: opts.topK ?? 5, document_id: opts.documentId },
    token: opts.token,
    signal: opts.signal,
  })
}
