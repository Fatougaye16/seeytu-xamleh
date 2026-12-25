<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import AppIcon from '@/components/AppIcon.vue'
import ChatComposer from '@/components/ChatComposer.vue'
import VoiceConversation from '@/components/VoiceConversation.vue'
import { useVoiceInput } from '@/composables/useVoiceInput'
import { useChatsStore } from '@/stores/chats'
import { useDocumentsStore } from '@/stores/documents'

const chats = useChatsStore()
const docs = useDocumentsStore()
const route = useRoute()
const router = useRouter()

// Spoken questions land in the box as text, so the user can fix a misheard word before asking.
const composer = ref<InstanceType<typeof ChatComposer> | null>(null)
const voice = useVoiceInput((text) => {
  composer.value?.setText(text)
  composer.value?.focus()
})

/** Hands-free conversation, in place of the composer. */
const talking = ref(false)
function startTalking() {
  voice.cancel()
  talking.value = true
}
function endTalking(chatId: string | null) {
  talking.value = false
  if (chatId) router.push({ name: 'chat', params: { id: chatId } })
}

/** ?doc=<id> (from "Ask about it") scopes the new chat to one uploaded document. */
const docId = computed(() => (typeof route.query.doc === 'string' ? route.query.doc : null))
watch(docId, () => (talking.value = false)) // so it doesn't start listening again on the way back
const selectedDoc = computed(() => (docId.value ? docs.get(docId.value) ?? null : null))
const docMissing = computed(() => !!docId.value && docs.loaded && !selectedDoc.value)

onMounted(() => {
  if (docId.value && !docs.loaded) void docs.load()
})

function clearDoc() {
  router.replace({ name: 'home' })
}

const examples = [
  'How do retrieval-augmented models decide when to search?',
  'What makes a vector database fast?',
  'Can small language models run well on a laptop GPU?',
]

const askError = ref('')
async function ask(question: string) {
  if (docId.value && !selectedDoc.value) return // still loading, or gone: don't silently ask everything
  askError.value = ''
  try {
    const id = await chats.start(question, selectedDoc.value?.id)
    router.push({ name: 'chat', params: { id } })
  } catch (err) {
    askError.value = err instanceof ApiError ? err.message : 'Couldn’t start the chat. Try again.'
    composer.value?.setText(question)
  }
}
</script>

<template>
  <div class="home">
    <div class="home-inner">
      <div v-if="docId" class="intro">
        <span class="eyebrow intro-eyebrow">Ask your document</span>
        <h1>What do you want to understand?</h1>
        <div v-if="selectedDoc" class="doc-chip">
          <AppIcon name="file" :size="16" />
          <span class="doc-chip-title" :title="selectedDoc.filename">{{ selectedDoc.title }}</span>
          <button type="button" class="doc-chip-clear" aria-label="Stop asking about this document" @click="clearDoc">
            <AppIcon name="close" :size="14" />
          </button>
        </div>
        <p v-else-if="docMissing" class="alert alert-error" role="alert">
          This document no longer exists.
          <button type="button" class="btn btn-ghost btn-sm" @click="clearDoc">Ask about anything instead</button>
        </p>
        <p v-else-if="docs.loadError" class="alert alert-error" role="alert">{{ docs.loadError }}</p>
        <p v-else role="status">Loading your document…</p>
      </div>
      <div v-else class="intro">
        <span class="eyebrow intro-eyebrow">Ask the papers</span>
        <h1>What do you want to understand?</h1>
        <p>
          We find relevant research papers, read them, and answer with every claim linked to its source.
          Have your own PDF? <RouterLink :to="{ name: 'documents' }">Upload it</RouterLink> and ask about it.
        </p>
      </div>

      <VoiceConversation v-if="talking && !docId" @close="endTalking" />
      <ChatComposer
        v-else
        label="Your question"
        size="large"
        :placeholder="selectedDoc ? 'e.g. What is this document about?' : 'e.g. How do retrieval-augmented models decide when to search?'"
        :disabled="!!docId && !selectedDoc"
        autofocus
        ref="composer"
        :voice="voice.supported"
        :voice-state="voice.state.value"
        :voice-elapsed="voice.elapsed.value"
        :voice-error="voice.error.value"
        @submit="ask"
        @voice-start="voice.start"
        @voice-stop="voice.stop"
        @voice-cancel="voice.cancel"
      />

      <p v-if="askError" class="alert alert-error" role="alert">{{ askError }}</p>

      <div v-if="!docId && !talking && voice.supported" class="talk-start">
        <button type="button" class="btn btn-outline" @click="startTalking">
          <AppIcon name="mic" :size="18" /> Start a conversation
        </button>
        <span class="examples-label">Just talk. No more buttons to press.</span>
      </div>

      <div v-if="!docId && !talking" class="examples">
        <h2 class="examples-label">Or try one of these</h2>
        <ul>
          <li v-for="q in examples" :key="q">
            <button type="button" class="chip" @click="ask(q)">{{ q }}</button>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<style scoped>
.home { min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 64px 24px; }
.home-inner { width: 100%; max-width: 760px; display: flex; flex-direction: column; gap: 32px; }

.intro { display: flex; flex-direction: column; align-items: center; gap: 12px; text-align: center; }
.intro-eyebrow { color: var(--accent-text); }
.intro h1 { font-size: clamp(30px, 3.4vw, 44px); line-height: 1.15; font-weight: 900; letter-spacing: -0.02em; text-wrap: balance; }
.intro p { max-width: 560px; font-size: 17px; color: var(--secondary); }

.doc-chip {
  display: inline-flex; align-items: center; gap: 8px; max-width: 100%;
  padding: 6px 6px 6px 14px; border-radius: var(--pill);
  background: var(--tint); color: var(--accent-text); font-size: 15px; font-weight: 700;
}
.doc-chip-title { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--text); }
.doc-chip-clear {
  width: 28px; height: 28px; flex: none; border: 0; border-radius: var(--pill); cursor: pointer;
  display: flex; align-items: center; justify-content: center; background: transparent; color: var(--dim);
}
.doc-chip-clear:hover { background: var(--tint-strong); color: var(--text); }
.intro .alert { align-items: center; flex-wrap: wrap; }

.talk-start { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 12px; }

.examples { display: flex; flex-direction: column; align-items: center; gap: 12px; }
.examples-label { font-size: 13px; font-weight: 400; color: var(--dim); }
.examples ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
.chip {
  min-height: 44px; padding: 8px 16px; border-radius: var(--pill);
  border: 1px solid var(--line-strong); background: var(--surface); color: var(--secondary);
  font-size: 14px; text-align: left; cursor: pointer;
  transition: border-color var(--t), color var(--t);
}
.chip:hover { border-color: var(--accent); color: var(--text); }

@media (max-width: 899px) {
  .home { min-height: calc(100vh - 60px); align-items: flex-start; padding-top: 40px; }
}
</style>
