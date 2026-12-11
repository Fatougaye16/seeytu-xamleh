<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '@/components/AppIcon.vue'
import { ApiError } from '@/api/client'
import type { DocumentInfo } from '@/api/documents'
import { MAX_UPLOAD_MB, useDocumentsStore } from '@/stores/documents'

const docs = useDocumentsStore()
const router = useRouter()

const fileInput = ref<HTMLInputElement | null>(null)
const dragging = ref(false)
const deleteError = ref<string | null>(null)
const deleting = ref<string | null>(null)

onMounted(() => {
  if (!docs.loaded) void docs.load()
})

function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  if (input.files?.length) void docs.upload([...input.files])
  input.value = '' // picking the same file again should upload it again
}

function onDrop(e: DragEvent) {
  dragging.value = false
  const files = [...(e.dataTransfer?.files ?? [])]
  if (files.length) void docs.upload(files)
}

function askAbout(doc: DocumentInfo) {
  router.push({ name: 'home', query: { doc: doc.id } })
}

async function remove(doc: DocumentInfo) {
  if (!window.confirm(`Delete “${doc.title}”? Chats that already cited it keep their quotes.`)) return
  deleteError.value = null
  deleting.value = doc.id
  try {
    await docs.remove(doc.id)
  } catch (err) {
    deleteError.value = err instanceof ApiError ? err.message : 'Couldn’t delete the document.'
  } finally {
    deleting.value = null
  }
}

function size(bytes: number) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const dateFmt = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
const added = (iso: string) => dateFmt.format(new Date(iso))
const pages = (n: number) => `${n} ${n === 1 ? 'page' : 'pages'}`
</script>

<template>
  <div class="page">
    <header class="page-head">
      <h1>My documents</h1>
      <p>Upload a PDF, then ask questions about it. Answers come only from your document and point to the passages they used.</p>
    </header>

    <div
      class="drop"
      :class="{ 'is-dragging': dragging }"
      @dragenter.prevent="dragging = true"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <span class="drop-icon"><AppIcon name="upload" :size="24" /></span>
      <p class="drop-title">Drop PDF files here</p>
      <p class="drop-hint">PDF only, up to {{ MAX_UPLOAD_MB }} MB each. Scanned documents can’t be read yet.</p>
      <button type="button" class="btn btn-primary" @click="fileInput?.click()">Choose files</button>
      <input
        ref="fileInput"
        class="visually-hidden"
        type="file"
        accept="application/pdf,.pdf"
        multiple
        tabindex="-1"
        aria-hidden="true"
        @change="onPick"
      />
    </div>

    <ul v-if="docs.uploads.length" class="list" aria-label="Uploads in progress">
      <li v-for="u in docs.uploads" :key="u.key" class="row">
        <span class="row-icon"><AppIcon name="file" /></span>
        <div class="row-main">
          <span class="row-title">{{ u.name }}</span>
          <span v-if="u.status === 'uploading'" class="row-meta status" role="status">
            <span class="pulse-dot" aria-hidden="true"></span> Reading and indexing… this can take a minute for long documents.
          </span>
          <span v-else class="row-meta row-error" role="alert">{{ u.error }}</span>
        </div>
        <button
          v-if="u.status === 'error'"
          type="button"
          class="btn btn-icon btn-sm row-action"
          :aria-label="`Dismiss ${u.name}`"
          @click="docs.dismissUpload(u.key)"
        >
          <AppIcon name="close" :size="16" />
        </button>
      </li>
    </ul>

    <p v-if="deleteError" class="alert alert-error" role="alert">{{ deleteError }}</p>

    <div v-if="docs.loadError" class="alert alert-error load-error" role="alert">
      <span>{{ docs.loadError }}</span>
      <button type="button" class="btn btn-ghost btn-sm" @click="docs.load()">Try again</button>
    </div>
    <p v-else-if="docs.loading && !docs.loaded" class="loading" role="status">Loading your documents…</p>
    <p v-else-if="docs.loaded && !docs.documents.length && !docs.uploads.length" class="empty-note">
      No documents yet. Upload one to start asking about it.
    </p>

    <section v-if="docs.documents.length" aria-labelledby="docs-heading" class="docs">
      <h2 id="docs-heading" class="count">
        {{ docs.documents.length }} {{ docs.documents.length === 1 ? 'document' : 'documents' }}
      </h2>
      <ul class="list">
        <li v-for="d in docs.documents" :key="d.id" class="row">
          <span class="row-icon"><AppIcon name="file" /></span>
          <div class="row-main">
            <span class="row-title" :title="d.filename">{{ d.title }}</span>
            <span class="row-meta">{{ pages(d.page_count) }} · {{ size(d.size_bytes) }} · Added {{ added(d.created_at) }}</span>
          </div>
          <div class="row-actions">
            <button type="button" class="btn btn-outline btn-sm" @click="askAbout(d)">
              Ask about it <AppIcon name="arrowRight" :size="14" />
            </button>
            <button
              type="button"
              class="btn btn-ghost btn-sm btn-icon"
              :aria-label="`Delete ${d.title}`"
              title="Delete"
              :disabled="deleting === d.id"
              @click="remove(d)"
            >
              <AppIcon name="trash" :size="15" />
            </button>
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.page { max-width: 1040px; margin: 0 auto; padding: 32px clamp(16px, 4vw, 64px) 64px; display: flex; flex-direction: column; gap: 24px; }
.page-head { display: flex; flex-direction: column; gap: 8px; }
.page-head h1 { font-size: clamp(28px, 3vw, 38px); font-weight: 900; letter-spacing: -0.02em; }
.page-head p { max-width: 640px; color: var(--secondary); }

.drop {
  display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 40px 24px; text-align: center;
  border: 2px dashed var(--line-strong); border-radius: var(--r-lg); background: var(--surface);
  transition: border-color var(--t), background var(--t);
}
.drop.is-dragging { border-color: var(--accent); background: var(--tint); }
.drop-icon { width: 52px; height: 52px; border-radius: var(--r-lg); display: flex; align-items: center; justify-content: center; background: var(--tint); color: var(--accent-text); margin-bottom: 4px; }
.drop-title { font-size: 18px; font-weight: 900; color: var(--text); }
.drop-hint { font-size: 14px; color: var(--dim); margin-bottom: 8px; }

.docs { display: flex; flex-direction: column; gap: 10px; }
.count { font-size: 14px; font-weight: 400; color: var(--dim); }
.loading, .empty-note { color: var(--dim); }
.load-error { align-items: center; justify-content: space-between; }

.list { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); overflow: hidden; }
.row { display: flex; align-items: center; gap: 14px; padding: 14px 16px 14px 20px; border-bottom: 1px solid var(--line); }
.row:last-child { border-bottom: 0; }
.row-icon { flex: none; color: var(--accent-text); display: flex; }
.row-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.row-title { font-size: 15px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row-meta { font-size: 13px; color: var(--dim); }
.status { display: inline-flex; align-items: center; gap: 8px; }
.status .pulse-dot { width: 8px; height: 8px; flex: none; }
.row-error { color: var(--danger); }
.row-actions { display: flex; align-items: center; gap: 8px; flex: none; }
.row-actions .btn-icon { width: 36px; }
.row-action { width: 36px; background: transparent; color: var(--dim); }

@media (max-width: 599px) {
  .row { flex-wrap: wrap; }
  .row-actions { width: 100%; justify-content: flex-end; }
}
</style>
