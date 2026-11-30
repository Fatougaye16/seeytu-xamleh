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
  passage?: string | null
}

export interface AskResponse {
  answer: string
  sources: Source[]
}

export function ask(question: string, signal?: AbortSignal, topK = 5): Promise<AskResponse> {
  return request<AskResponse>('/api/websearch/ask', {
    query: { question, top_k: topK },
    signal,
  })
}
