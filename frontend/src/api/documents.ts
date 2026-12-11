import { request } from './client'

export interface DocumentInfo {
  id: string
  filename: string
  title: string
  size_bytes: number
  page_count: number
  chunk_count: number
  created_at: string
}

/** Upload one PDF. Resolves once it is extracted and embedded, so it can be asked about right away. */
export function uploadDocument(file: File, token: string | null): Promise<DocumentInfo> {
  const form = new FormData()
  form.append('file', file)
  return request<DocumentInfo>('/api/documents', { method: 'POST', form, token })
}

export function listDocuments(token: string | null): Promise<DocumentInfo[]> {
  return request<DocumentInfo[]>('/api/documents', { token })
}

export function deleteDocument(id: string, token: string | null): Promise<null> {
  return request<null>(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE', token })
}
