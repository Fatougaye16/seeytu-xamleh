<script lang="ts">
export type VoiceState = 'idle' | 'recording' | 'processing'
</script>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'

const props = withDefaults(
  defineProps<{
    label: string
    placeholder?: string
    size?: 'large' | 'compact'
    disabled?: boolean
    disabledHint?: string
    autofocus?: boolean
    /** Show the mic button. */
    voice?: boolean
    /** Voice input is display-only here: the parent owns recording and sets this. */
    voiceState?: VoiceState
    /** Seconds recorded so far, shown while recording. Leave out to hide the timer. */
    voiceElapsed?: number
    /** Why the last voice attempt failed, shown under the composer. */
    voiceError?: string
  }>(),
  {
    placeholder: '',
    size: 'compact',
    disabled: false,
    disabledHint: '',
    autofocus: false,
    voice: true,
    voiceState: 'idle',
    voiceElapsed: undefined,
    voiceError: '',
  },
)
const emit = defineEmits<{
  submit: [text: string]
  /** Mic pressed while idle: start recording. */
  'voice-start': []
  /** Done pressed while recording: stop and use what was said. */
  'voice-stop': []
  /** Cancel pressed while recording or transcribing: throw it away. */
  'voice-cancel': []
}>()

const recording = computed(() => props.voiceState === 'recording')
const transcribing = computed(() => props.voiceState === 'processing')
const voiceActive = computed(() => recording.value || transcribing.value)

const elapsedLabel = computed(() => {
  if (props.voiceElapsed == null) return ''
  const total = Math.max(0, Math.floor(props.voiceElapsed))
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
})

const text = ref('')
const textarea = ref<HTMLTextAreaElement | null>(null)
const inputId = `composer-${Math.random().toString(36).slice(2, 8)}`

function autosize() {
  const el = textarea.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 240)}px`
}
watch(text, () => nextTick(autosize))

function submit() {
  const value = text.value.trim()
  if (!value || props.disabled || voiceActive.value) return
  emit('submit', value)
  text.value = ''
}

// Enter sends, Shift+Enter adds a line; ignore Enter while an IME is composing.
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    submit()
  }
}

defineExpose({ focus: () => textarea.value?.focus(), setText: (v: string) => (text.value = v) })
</script>

<template>
  <div class="composer-wrap">
  <form class="composer" :class="`is-${size}`" @submit.prevent="submit">
    <label :for="inputId" class="visually-hidden">{{ label }}</label>
    <textarea
      v-show="!voiceActive"
      :id="inputId"
      ref="textarea"
      v-model="text"
      :rows="size === 'large' ? 3 : 1"
      :placeholder="placeholder"
      :autofocus="autofocus"
      :aria-describedby="disabled && disabledHint ? `${inputId}-hint` : undefined"
      @keydown="onKeydown"
    ></textarea>

    <div v-if="voiceActive" class="voice-panel" :class="{ 'is-transcribing': transcribing }">
      <span v-if="recording" class="voice-dot" aria-hidden="true"></span>
      <span v-else class="voice-spinner" aria-hidden="true"></span>
      <span class="voice-label">{{ recording ? 'Listening…' : 'Transcribing…' }}</span>
      <span v-if="recording" class="voice-bars" aria-hidden="true">
        <i v-for="n in 5" :key="n" :style="{ animationDelay: `${n * 110}ms` }"></i>
      </span>
      <span v-if="recording && elapsedLabel" class="voice-time">{{ elapsedLabel }}</span>
    </div>

    <!-- Screen readers hear the change of state, not the animation. -->
    <span class="visually-hidden" role="status" aria-live="polite">
      {{ recording ? 'Recording your question' : transcribing ? 'Transcribing your question' : '' }}
    </span>

    <div class="composer-actions">
      <span v-if="voiceActive && size === 'large'" class="composer-hint">
        {{ recording ? 'Speak your question, then press Done' : 'Turning your voice into text' }}
      </span>
      <span v-else-if="disabled && disabledHint" :id="`${inputId}-hint`" class="composer-hint">{{ disabledHint }}</span>
      <span v-else-if="size === 'large'" class="composer-hint">
        <strong>Type or speak</strong> your question, and we’ll explain it.
      </span>
      <div class="composer-buttons">
      <template v-if="voiceActive">
        <button
          class="btn btn-ghost btn-icon"
          type="button"
          aria-label="Cancel voice input"
          @click="emit('voice-cancel')"
        >
          <AppIcon name="close" />
        </button>
        <button
          class="btn btn-primary"
          :class="{ 'btn-icon': size === 'compact' }"
          type="button"
          :aria-label="size === 'compact' ? 'Done speaking' : undefined"
          :disabled="transcribing"
          @click="emit('voice-stop')"
        >
          <template v-if="size === 'large'">Done</template>
          <AppIcon name="check" :size="size === 'large' ? 16 : 18" :stroke-width="2.4" />
        </button>
      </template>
      <template v-else>
      <button
        v-if="voice"
        class="mic-btn"
        :class="`is-${size}`"
        type="button"
        :aria-label="size === 'compact' ? 'Ask by voice' : undefined"
        title="Speak your question and get it explained"
        :disabled="disabled"
        @click="emit('voice-start')"
      >
        <span class="mic-badge" aria-hidden="true"><AppIcon name="mic" :size="18" :stroke-width="2.2" /></span>
        <span v-if="size === 'large'" class="mic-text">Ask by voice</span>
      </button>
      <button
        v-if="size === 'large'"
        class="btn btn-primary"
        type="submit"
        :disabled="disabled || !text.trim()"
      >
        Ask
        <AppIcon name="arrowRight" :size="16" :stroke-width="2.4" />
      </button>
      <button
        v-else
        class="btn btn-primary btn-icon"
        type="submit"
        aria-label="Send"
        :disabled="disabled || !text.trim()"
      >
        <AppIcon name="send" :stroke-width="2.4" />
      </button>
      </template>
      </div>
    </div>
  </form>
  <p v-if="voiceError && !voiceActive" class="voice-error" role="alert">
    <AppIcon name="alert" :size="15" /> {{ voiceError }}
  </p>
  </div>
</template>

<style scoped>
.composer {
  display: flex;
  background: var(--surface);
  border: 1px solid var(--input-border);
  border-radius: var(--r-lg);
  transition: border-color var(--t), box-shadow var(--t);
}
.composer:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }

.composer.is-large { flex-direction: column; gap: 12px; padding: 16px; box-shadow: var(--shadow-2); border-radius: 16px; }
.composer.is-compact { align-items: flex-end; gap: 12px; padding: 8px 8px 8px 16px; }

textarea {
  flex: 1;
  resize: none;
  background: transparent;
  border: 0;
  outline: none;
  color: var(--text);
  font: inherit;
  line-height: 1.55;
}
.is-large textarea { font-size: 17px; padding: 4px 4px 0; min-height: 84px; }
.is-compact textarea { font-size: 16px; padding: 10px 0; }
textarea::placeholder { color: var(--dim); opacity: 0.85; }

.composer-actions { display: flex; align-items: center; justify-content: flex-end; gap: 12px; }
.is-large .composer-actions { justify-content: space-between; flex-wrap: wrap; }
.composer-hint { font-size: 13px; color: var(--dim); }
.is-compact .composer-hint { display: none; }
.voice-error {
  display: flex; align-items: center; gap: 8px;
  margin: 8px 4px 0; font-size: 14px; color: var(--danger);
}
.composer-buttons { display: flex; align-items: center; gap: 8px; margin-left: auto; }

/* The voice button is a headline feature, so it gets accent colour and, on the big composer, a label. */
.mic-btn {
  display: inline-flex; align-items: center; gap: 10px;
  min-height: 44px; border: 1px solid var(--accent); border-radius: var(--pill);
  background: var(--tint-strong); color: var(--accent-text);
  font: inherit; font-size: 15px; font-weight: 900; cursor: pointer;
  transition: background var(--t), box-shadow var(--t);
}
.mic-btn.is-large { padding: 0 18px 0 5px; }
.mic-btn.is-compact { width: 44px; justify-content: center; padding: 0; }
.mic-btn:hover:not(:disabled) { background: var(--accent-soft-strong); }
.mic-btn:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--accent-soft-strong); }
.mic-btn:disabled { cursor: not-allowed; opacity: 0.6; }

.mic-badge {
  width: 34px; height: 34px; flex: none; border-radius: var(--pill);
  display: flex; align-items: center; justify-content: center;
  background: var(--accent); color: var(--on-accent);
}
.mic-btn.is-compact .mic-badge { background: transparent; color: var(--accent-text); }

/* A few soft rings when the composer appears, to draw the eye once, then it stays still. */
.mic-btn:not(:disabled) .mic-badge { animation: mic-invite 1.8s ease-out 0.6s 3; }
@keyframes mic-invite {
  0% { box-shadow: 0 0 0 0 var(--accent-soft-strong); }
  70%, 100% { box-shadow: 0 0 0 10px rgba(31, 122, 77, 0); }
}

.composer-hint strong { color: var(--accent-text); font-weight: 900; }

/* Takes the textarea's place while voice input is active. */
.voice-panel {
  flex: 1; min-width: 0;
  display: flex; align-items: center; gap: 12px;
  color: var(--text); font-weight: 700;
}
.is-large .voice-panel {
  min-height: 84px; padding: 0 16px;
  background: var(--tint); border-radius: var(--r-md);
  font-size: 17px;
}
.is-compact .voice-panel { min-height: 44px; font-size: 16px; }

.voice-dot {
  width: 10px; height: 10px; flex: none; border-radius: var(--pill);
  background: var(--danger);
  box-shadow: 0 0 0 0 rgba(166, 58, 43, 0.45);
  animation: voice-ring 1.6s ease-out infinite;
}
@keyframes voice-ring {
  0% { box-shadow: 0 0 0 0 rgba(166, 58, 43, 0.45); }
  70%, 100% { box-shadow: 0 0 0 10px rgba(166, 58, 43, 0); }
}

.voice-spinner {
  width: 16px; height: 16px; flex: none; border-radius: var(--pill);
  border: 2px solid var(--accent-soft-strong); border-top-color: var(--accent);
  animation: voice-spin 0.8s linear infinite;
}
@keyframes voice-spin { to { transform: rotate(360deg); } }
.is-transcribing .voice-label { color: var(--secondary); font-weight: 400; }

.voice-bars { display: inline-flex; align-items: center; gap: 3px; height: 20px; }
.voice-bars i {
  width: 3px; height: 100%; border-radius: var(--pill); background: var(--accent);
  transform-origin: center; animation: voice-level 0.9s ease-in-out infinite;
}
@keyframes voice-level { 0%, 100% { transform: scaleY(0.3); } 50% { transform: scaleY(1); } }

.voice-time { margin-left: auto; font-family: var(--mono); font-size: 14px; font-weight: 400; color: var(--dim); }
</style>
