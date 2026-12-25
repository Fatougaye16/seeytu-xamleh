<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { useVoiceConversation } from '@/composables/useVoiceConversation'
import { useChatsStore } from '@/stores/chats'

/** Starts talking as soon as it appears. `chatId` is the chat holding the answers, if there were any. */
const emit = defineEmits<{ close: [chatId: string | null] }>()

const chats = useChatsStore()
const chatId = ref<string | null>(null)

const { phase, turns, error, canSpeak, active, start, stop } = useVoiceConversation((question, reply) => {
  chatId.value = chats.addAnswered(chatId.value, question, reply.answer ?? reply.say, reply.sources ?? [])
})

const LABELS = {
  idle: 'Getting ready…',
  starting: 'Waiting for your microphone…',
  listening: 'Listening…',
  thinking: 'Thinking…',
  speaking: 'Speaking…',
  ended: 'Conversation ended',
} as const
const label = computed(() => LABELS[phase.value])

onMounted(start)

// When it ends normally, go to the answers without needing a click. After an error, stay and show it.
watch(phase, (p) => {
  if (p === 'ended' && chatId.value && !error.value) emit('close', chatId.value)
})

const log = ref<HTMLElement | null>(null)
watch(
  () => turns.value.length,
  () => nextTick(() => log.value?.scrollTo({ top: log.value.scrollHeight })),
)
</script>

<template>
  <section class="talk" aria-label="Voice conversation">
    <div class="talk-status" :class="`is-${phase}`">
      <span class="talk-orb" aria-hidden="true"><AppIcon name="mic" :size="26" :stroke-width="2.2" /></span>
      <span class="talk-label" role="status">{{ label }}</span>
    </div>

    <ol v-if="turns.length" ref="log" class="talk-log" tabindex="0" aria-label="What was said">
      <li v-for="(t, i) in turns" :key="i" :class="`from-${t.who}`">
        <span class="visually-hidden">{{ t.who === 'user' ? 'You:' : 'Seeytu-Xamleh:' }}</span>
        {{ t.text }}
      </li>
    </ol>

    <p v-if="error" class="alert alert-error" role="alert">{{ error }}</p>
    <p v-else-if="!canSpeak && active" class="alert alert-info">
      This browser has no English voice, so replies are shown here instead of read aloud.
    </p>

    <div class="talk-actions">
      <button v-if="active" type="button" class="btn btn-ghost" @click="stop">
        <AppIcon name="stop" :size="16" /> Stop
      </button>
      <template v-else>
        <button type="button" class="btn btn-ghost" @click="emit('close', chatId)">
          {{ chatId ? 'See the answers' : 'Close' }}
        </button>
        <button type="button" class="btn btn-primary" @click="start">Start again</button>
      </template>
    </div>
  </section>
</template>

<style scoped>
.talk {
  display: flex; flex-direction: column; align-items: center; gap: 20px; padding: 28px 20px;
  background: var(--surface); border: 1px solid var(--input-border); border-radius: 16px; box-shadow: var(--shadow-2);
}
.talk-status { display: flex; flex-direction: column; align-items: center; gap: 14px; }
.talk-orb {
  width: 72px; height: 72px; border-radius: var(--pill);
  display: flex; align-items: center; justify-content: center;
  background: var(--tint-strong); color: var(--accent-text); transition: background var(--t), color var(--t);
}
.is-listening .talk-orb { background: var(--accent); color: var(--on-accent); animation: talk-ring 1.6s ease-out infinite; }
.is-thinking .talk-orb, .is-starting .talk-orb { animation: sx-pulse 1.4s ease-in-out infinite; }
.is-ended .talk-orb { background: var(--tint); color: var(--dim); }
@keyframes talk-ring {
  0% { box-shadow: 0 0 0 0 var(--accent-soft-strong); }
  70%, 100% { box-shadow: 0 0 0 18px rgba(31, 122, 77, 0); }
}
.talk-label { font-size: 17px; font-weight: 700; color: var(--text); }

.talk-log {
  width: 100%; max-height: 40vh; overflow-y: auto; list-style: none; margin: 0; padding: 0;
  display: flex; flex-direction: column; gap: 10px;
}
.talk-log li { max-width: 85%; padding: 10px 14px; border-radius: var(--r-lg); font-size: 16px; overflow-wrap: anywhere; white-space: pre-line; }
.talk-log .from-user { align-self: flex-end; background: var(--tint-strong); color: var(--text); }
.talk-log .from-app { align-self: flex-start; background: var(--note); }
.talk-actions { display: flex; gap: 8px; }
</style>
