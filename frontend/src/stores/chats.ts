import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import * as api from '@/api/chats'
import type { Source } from '@/api/rag'
import { ApiError } from '@/api/client'
import { useAuthStore } from './auth'

export interface UserMessage {
  id: string
  role: 'user'
  text: string
  at: number
}

export interface AssistantMessage {
  id: string
  role: 'assistant'
  status: 'pending' | 'done' | 'error' | 'stopped'
  question: string
  answer?: string
  sources?: Source[]
  error?: string
  startedAt: number
  durationMs?: number
  /** Asked with a search for new papers. */
  searchPapers?: boolean
  /** No answer was found: offer to search for new papers. */
  offerSearch?: boolean
}

export type Message = UserMessage | AssistantMessage

export interface Conversation {
  id: string
  title: string
  createdAt: number
  updatedAt: number
  messages: Message[]
  /** Set when the chat is about one uploaded document: every question is answered from it alone. */
  documentId?: string
}

export interface LibraryPaper {
  source: Source
  conversations: { id: string; title: string }[]
  lastUsed: number
}

const uid = () => crypto.randomUUID()
const titleFrom = (q: string) => (q.length > 80 ? `${q.slice(0, 77).trimEnd()}…` : q)

/** The server's times are UTC, but may come without a timezone. */
const toMs = (iso: string) => Date.parse(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)

function fromServer(chat: api.ChatDetail): Conversation {
  let question = ''
  const messages = chat.messages.map((m): Message => {
    const at = toMs(m.created_at)
    if (m.role === 'user') {
      question = m.content
      return { id: m.id, role: 'user', text: m.content, at }
    }
    return {
      id: m.id,
      role: 'assistant',
      status: 'done',
      question,
      answer: m.content,
      sources: m.sources ?? [],
      startedAt: at,
      durationMs: m.duration_ms ?? undefined,
    }
  })
  return {
    id: chat.id,
    title: chat.title,
    createdAt: toMs(chat.created_at),
    updatedAt: toMs(chat.updated_at),
    messages,
    documentId: chat.document_id ?? undefined,
  }
}

/** Conversations are stored on the server; this keeps the signed-in user's copy for the UI. */
export const useChatsStore = defineStore('chats', () => {
  const auth = useAuthStore()
  const conversations = ref<Conversation[]>([])
  const controllers = new Map<string, AbortController>() // not reactive on purpose
  const busyIds = ref(new Set<string>()) // reactive mirror of controllers' keys, for the UI

  const loaded = ref(false)
  const loadError = ref('')

  async function load() {
    const token = auth.token
    controllers.forEach((c) => c.abort())
    conversations.value = []
    loaded.value = false
    loadError.value = ''
    if (!token) return
    try {
      const chats = await api.listChats(token)
      if (token !== auth.token) return // someone else signed in meanwhile
      const started = conversations.value // asked while the list was loading: our copy is newer
      conversations.value = [...chats.filter((c) => !started.some((s) => s.id === c.id)).map(fromServer), ...started]
      loaded.value = true
    } catch (err) {
      if (token === auth.token) loadError.value = err instanceof ApiError ? err.message : 'Couldn’t load your chats.'
    }
  }

  watch(() => auth.token, load, { immediate: true })

  /** Fetch one chat again after the server changed it (a voice conversation). */
  async function refresh(id: string) {
    const fresh = fromServer(await api.getChat(id, auth.token))
    conversations.value = [...conversations.value.filter((c) => c.id !== id), fresh]
  }

  const sorted = computed(() => [...conversations.value].sort((a, b) => b.updatedAt - a.updatedAt))

  const library = computed<LibraryPaper[]>(() => {
    const byId = new Map<string, LibraryPaper>()
    for (const conv of conversations.value) {
      for (const m of conv.messages) {
        if (m.role !== 'assistant' || !m.sources) continue
        for (const s of m.sources) {
          const entry = byId.get(s.document_id) ?? { source: s, conversations: [], lastUsed: 0 }
          entry.source = { ...entry.source, ...s }
          if (!entry.conversations.some((c) => c.id === conv.id)) {
            entry.conversations.push({ id: conv.id, title: conv.title })
          }
          entry.lastUsed = Math.max(entry.lastUsed, m.startedAt)
          byId.set(s.document_id, entry)
        }
      }
    }
    return [...byId.values()].sort((a, b) => b.lastUsed - a.lastUsed)
  })

  const get = (id: string) => conversations.value.find((c) => c.id === id)

  function isBusy(id: string) {
    return busyIds.value.has(id)
  }

  async function runAsk(conv: Conversation, question: string, searchPapers = false) {
    const pending: AssistantMessage = {
      id: uid(),
      role: 'assistant',
      status: 'pending',
      question,
      searchPapers,
      startedAt: Date.now(),
    }
    conv.messages.push({ id: uid(), role: 'user', text: question, at: Date.now() }, pending)
    conv.updatedAt = Date.now()
    // Work on the reactive copy so updates re-render.
    const msg = conv.messages[conv.messages.length - 1] as AssistantMessage

    const controller = new AbortController()
    controllers.set(conv.id, controller)
    busyIds.value.add(conv.id)
    try {
      const res = await api.sendMessage(conv.id, question, searchPapers, auth.token, controller.signal)
      msg.answer = res.answer.content
      msg.sources = res.answer.sources ?? []
      msg.offerSearch = res.offer_search
      msg.status = 'done'
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        msg.status = 'stopped'
      } else {
        msg.status = 'error'
        msg.error = err instanceof ApiError ? err.message : 'Something went wrong while answering.'
      }
    } finally {
      msg.durationMs = Date.now() - msg.startedAt
      conv.updatedAt = Date.now()
      controllers.delete(conv.id)
      busyIds.value.delete(conv.id)
    }
  }

  /** Start a new conversation; resolves with its id once it exists (the answer keeps loading). */
  async function start(question: string, documentId?: string): Promise<string> {
    const chat = await api.createChat(titleFrom(question), documentId, auth.token)
    conversations.value.push(fromServer({ ...chat, messages: [] }))
    void runAsk(get(chat.id)!, question)
    return chat.id
  }

  function followUp(id: string, question: string) {
    const conv = get(id)
    if (conv && !isBusy(id)) void runAsk(conv, question)
  }

  /** Ask again, fetching new papers first. */
  function searchPapers(id: string, messageId: string) {
    const conv = get(id)
    const msg = conv?.messages.find((m) => m.id === messageId)
    if (!conv || isBusy(id) || msg?.role !== 'assistant') return
    msg.offerSearch = false
    void runAsk(conv, msg.question, true)
  }

  function retry(id: string, messageId: string) {
    const conv = get(id)
    if (!conv || isBusy(id)) return
    const idx = conv.messages.findIndex((m) => m.id === messageId)
    const failed = conv.messages[idx]
    if (!failed || failed.role !== 'assistant') return
    conv.messages.splice(idx - 1, 2) // drop the question + failed answer, then ask again
    void runAsk(conv, failed.question, failed.searchPapers)
  }

  function stop(id: string) {
    controllers.get(id)?.abort()
  }

  async function remove(id: string) {
    stop(id)
    await api.deleteChat(id, auth.token)
    conversations.value = conversations.value.filter((c) => c.id !== id)
  }

  return { conversations, loaded, loadError, load, refresh, sorted, library, get, isBusy, start, followUp, searchPapers, retry, stop, remove }
})
