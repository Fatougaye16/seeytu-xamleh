import { request } from './client'
import type { Source } from './rag'

export interface MessageOut {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources: Source[] | null
  duration_ms: number | null
  created_at: string
}

export interface ChatSummary {
  id: string
  title: string
  document_id: string | null
  created_at: string
  updated_at: string
}

export interface ChatDetail extends ChatSummary {
  messages: MessageOut[]
}

export interface Exchange {
  chat: ChatSummary
  question: MessageOut
  answer: MessageOut
  /** The sources had no answer: offer to look for new papers. */
  offer_search: boolean
}

const path = (id: string) => `/api/chats/${encodeURIComponent(id)}`

export const listChats = (token: string | null) => request<ChatDetail[]>('/api/chats', { query: { limit: 200 }, token })

export const getChat = (id: string, token: string | null) => request<ChatDetail>(path(id), { token })

export const createChat = (title: string, documentId: string | undefined, token: string | null) =>
  request<ChatSummary>('/api/chats', { method: 'POST', body: { title, document_id: documentId ?? null }, token })

export const sendMessage = (id: string, question: string, searchPapers: boolean, token: string | null, signal?: AbortSignal) =>
  request<Exchange>(`${path(id)}/messages`, {
    method: 'POST',
    body: { question, search_papers: searchPapers },
    token,
    signal,
  })

export const deleteChat = (id: string, token: string | null) => request<null>(path(id), { method: 'DELETE', token })
