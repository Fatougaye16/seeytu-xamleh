import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { ApiError } from '@/api/client'
import * as docsApi from '@/api/documents'
import type { DocumentInfo } from '@/api/documents'
import { useAuthStore } from './auth'

/** A file being uploaded, or one that failed (kept so the error can be shown next to its name). */
export interface PendingUpload {
  key: string
  name: string
  size: number
  status: 'uploading' | 'error'
  error?: string
}

export const MAX_UPLOAD_MB = 20

const errorText = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback)

/** The signed-in user's uploaded documents. Unlike chats, these live on the server. */
export const useDocumentsStore = defineStore('documents', () => {
  const auth = useAuthStore()
  const documents = ref<DocumentInfo[]>([])
  const uploads = ref<PendingUpload[]>([])
  const loaded = ref(false)
  const loading = ref(false)
  const loadError = ref<string | null>(null)

  async function load() {
    if (!auth.token) return
    loading.value = true
    loadError.value = null
    try {
      documents.value = await docsApi.listDocuments(auth.token)
      loaded.value = true
    } catch (err) {
      loadError.value = errorText(err, 'Couldn’t load your documents.')
    } finally {
      loading.value = false
    }
  }

  // A different account (or signing out) must never see the previous user's list.
  watch(
    () => auth.username,
    () => {
      documents.value = []
      uploads.value = []
      loaded.value = false
    },
  )

  const get = (id: string) => documents.value.find((d) => d.id === id)

  /** Upload files one at a time (embedding is CPU-heavy on the server); each shows its own progress. */
  async function upload(files: File[]) {
    const queued = files.map((f) => {
      const entry: PendingUpload = { key: crypto.randomUUID(), name: f.name, size: f.size, status: 'uploading' }
      if (!/\.pdf$/i.test(f.name) && f.type !== 'application/pdf') {
        entry.status = 'error'
        entry.error = 'Only PDF files are supported for now.'
      } else if (f.size > MAX_UPLOAD_MB * 1024 * 1024) {
        entry.status = 'error'
        entry.error = `Larger than ${MAX_UPLOAD_MB} MB.`
      }
      uploads.value.unshift(entry)
      return { file: f, key: entry.key }
    })

    for (const { file, key } of queued) {
      const entry = () => uploads.value.find((u) => u.key === key)
      if (entry()?.status !== 'uploading') continue
      try {
        const doc = await docsApi.uploadDocument(file, auth.token)
        documents.value = [doc, ...documents.value.filter((d) => d.id !== doc.id)]
        uploads.value = uploads.value.filter((u) => u.key !== key)
      } catch (err) {
        const e = entry()
        if (e) {
          e.status = 'error'
          e.error = errorText(err, 'The upload failed.')
        }
      }
    }
  }

  function dismissUpload(key: string) {
    uploads.value = uploads.value.filter((u) => u.key !== key)
  }

  async function remove(id: string) {
    await docsApi.deleteDocument(id, auth.token)
    documents.value = documents.value.filter((d) => d.id !== id)
  }

  return { documents, uploads, loaded, loading, loadError, load, get, upload, dismissUpload, remove }
})
