import { onBeforeUnmount, ref } from 'vue'
import { ApiError } from '@/api/client'
import { transcribe } from '@/api/voice'
import type { VoiceState } from '@/components/ChatComposer.vue'
import { useAuthStore } from '@/stores/auth'

/** Long enough for any spoken question; stops a forgotten recording from running on. */
const MAX_SECONDS = 60
/** Shorter than this is almost always an accidental tap. */
const MIN_SECONDS = 0.6

/** Formats the browser can record, best first. Safari only does mp4. */
const PREFERRED_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']

export const voiceSupported =
  typeof window !== 'undefined' &&
  !!navigator.mediaDevices?.getUserMedia &&
  typeof window.MediaRecorder !== 'undefined'

export function pickMimeType(): string | undefined {
  return PREFERRED_TYPES.find((t) => MediaRecorder.isTypeSupported(t))
}

export function micErrorMessage(err: unknown): string {
  const name = err instanceof DOMException ? err.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return 'Microphone access is blocked. Allow it in your browser’s site settings to ask by voice.'
  }
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No microphone found.'
  if (name === 'NotReadableError') return 'Your microphone is being used by another app.'
  return 'Couldn’t start the microphone.'
}

export function voiceErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 404 || err.status === 405) return 'Voice questions aren’t available on the server yet.'
    return err.message
  }
  return 'Couldn’t transcribe your question. Try again.'
}

/**
 * Records a spoken question, sends it to the backend and hands back the text.
 * Drives ChatComposer's `voiceState` / `voiceElapsed` / `voiceError` props.
 */
export function useVoiceInput(onTranscript: (text: string) => void) {
  const auth = useAuthStore()

  const state = ref<VoiceState>('idle')
  const elapsed = ref(0)
  const error = ref('')

  /** The recording in progress. Each one keeps its own chunks, so a late `onstop` can't touch the next. */
  let current: { recorder: MediaRecorder; chunks: Blob[]; discard: boolean } | null = null
  let stream: MediaStream | null = null
  let startedAt = 0
  let ticker: number | undefined
  let upload: AbortController | null = null
  /** Set while the browser asks for the microphone; replaced or cleared if that request is cancelled. */
  let asking: symbol | null = null

  function releaseMic() {
    window.clearInterval(ticker)
    ticker = undefined
    stream?.getTracks().forEach((t) => t.stop())
    stream = null
  }

  async function start() {
    if (state.value !== 'idle' || asking) return
    error.value = ''
    if (!voiceSupported) {
      error.value = 'Your browser can’t record audio. Try a recent Chrome, Edge, Firefox or Safari.'
      return
    }

    const request = Symbol()
    asking = request
    let granted: MediaStream
    try {
      granted = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
    } catch (err) {
      if (asking !== request) return
      asking = null
      error.value = micErrorMessage(err)
      return
    }
    if (asking !== request) {
      granted.getTracks().forEach((t) => t.stop()) // cancelled, or the page was left, before permission came
      return
    }
    asking = null
    stream = granted

    const mimeType = pickMimeType()
    const recording = { recorder: new MediaRecorder(stream, mimeType ? { mimeType } : undefined), chunks: [] as Blob[], discard: false }
    current = recording
    recording.recorder.ondataavailable = (e) => {
      if (e.data.size > 0) recording.chunks.push(e.data)
    }
    recording.recorder.onstop = () => void finish(recording)
    recording.recorder.start()

    startedAt = performance.now()
    elapsed.value = 0
    state.value = 'recording'
    ticker = window.setInterval(() => {
      elapsed.value = (performance.now() - startedAt) / 1000
      if (elapsed.value >= MAX_SECONDS) stop()
    }, 250)
  }

  /** Done: stop recording and transcribe. */
  function stop() {
    if (state.value !== 'recording' || !current) return
    elapsed.value = (performance.now() - startedAt) / 1000
    releaseMic()
    current.recorder.stop() // `onstop` fires once the last chunk is in
    current = null
  }

  /** Cancel: throw the recording (or the pending transcription) away. */
  function cancel() {
    asking = null
    if (current) {
      current.discard = true
      releaseMic()
      if (current.recorder.state !== 'inactive') current.recorder.stop()
      current = null
    }
    upload?.abort()
    upload = null
    state.value = 'idle'
    error.value = ''
  }

  async function finish(recording: { recorder: MediaRecorder; chunks: Blob[]; discard: boolean }) {
    if (recording.discard) return

    if (elapsed.value < MIN_SECONDS) {
      state.value = 'idle'
      error.value = 'That was too short. Hold on a moment longer while you speak.'
      return
    }

    const audio = new Blob(recording.chunks, { type: recording.recorder.mimeType || 'audio/webm' })
    state.value = 'processing'
    upload = new AbortController()
    try {
      const { text } = await transcribe(audio, auth.token, upload.signal)
      const cleaned = text?.trim() ?? ''
      if (cleaned) onTranscript(cleaned)
      else error.value = 'Didn’t catch that. Try again, a little closer to the mic.'
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return // cancelled
      error.value = voiceErrorMessage(err)
    } finally {
      upload = null
      if (state.value === 'processing') state.value = 'idle'
    }
  }

  // Leaving the page must never leave the mic on.
  onBeforeUnmount(cancel)

  return { state, elapsed, error, supported: voiceSupported, start, stop, cancel }
}
