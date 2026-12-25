import { computed, onBeforeUnmount, ref } from 'vue'
import { converse, transcribe, type VoiceReply } from '@/api/voice'
import { SpeechDetector } from '@/lib/speechDetector'
import { speak } from '@/lib/speak'
import { useAuthStore } from '@/stores/auth'
import { micErrorMessage, pickMimeType, voiceErrorMessage } from './useVoiceInput'

export type ConversationPhase = 'idle' | 'starting' | 'listening' | 'thinking' | 'speaking' | 'ended'

export interface Turn {
  who: 'user' | 'app'
  text: string
}

const GREETING = 'What would you like to know?'
/** Said when a reply is slow, so the wait isn't silent. */
const SLOW_REPLY_MS = 2500
const WAITING = {
  confirm: 'Let me look that up.',
  offer_search: 'Okay, I’m searching for new papers. This can take a minute.',
}
/** After this many turns in a row without speech, stop and turn the microphone off. */
const MAX_SILENT_TURNS = 2
/** Lets the end of our own voice fade before listening. */
const AFTER_SPEECH_MS = 300

const wait = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms))

/**
 * A hands-free conversation: listen until the user stops talking, send it to the backend, say the reply,
 * listen again. It never listens while it is speaking, so it doesn't hear itself.
 */
export function useVoiceConversation(onAnswer: (chatId: string) => void) {
  const auth = useAuthStore()

  const phase = ref<ConversationPhase>('idle')
  const turns = ref<Turn[]>([])
  const error = ref('')
  /** False once we find that this browser can't read text aloud. */
  const canSpeak = ref(true)
  const active = computed(() => phase.value !== 'idle' && phase.value !== 'ended')

  let session: AbortController | null = null

  /** Records one spoken turn. Null when nobody said anything. */
  function listen(stream: MediaStream, analyser: AnalyserNode, signal: AbortSignal): Promise<Blob | null> {
    return new Promise((resolve, reject) => {
      const mimeType = pickMimeType()
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      const chunks: Blob[] = []
      const samples = new Float32Array(analyser.fftSize)
      const detector = new SpeechDetector()
      let heard = false

      const stop = () => {
        window.clearInterval(ticker)
        signal.removeEventListener('abort', stop)
        if (recorder.state !== 'inactive') recorder.stop()
      }
      const ticker = window.setInterval(() => {
        analyser.getFloatTimeDomainData(samples)
        const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
        const status = detector.push(rms, performance.now())
        if (status === 'finished') heard = true
        if (status === 'finished' || status === 'no-speech') stop()
      }, 50)

      signal.addEventListener('abort', stop)
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data)
      }
      recorder.onerror = () => {
        stop()
        reject(new Error('Recording failed'))
      }
      recorder.onstop = () => {
        stop() // also covers the microphone being unplugged
        resolve(heard ? new Blob(chunks, { type: recorder.mimeType || 'audio/webm' }) : null)
      }
      recorder.start()
    })
  }

  async function say(text: string, signal: AbortSignal) {
    if (signal.aborted) return
    phase.value = 'speaking'
    turns.value.push({ who: 'app', text })
    const spoken = await speak(text, signal)
    if (signal.aborted) return
    canSpeak.value = spoken
    await wait(AFTER_SPEECH_MS)
  }

  async function run(stream: MediaStream, analyser: AnalyserNode, signal: AbortSignal) {
    /** The reply still waiting for a yes or no. */
    let pending: (VoiceReply & { action: keyof typeof WAITING }) | null = null
    let chatId: string | null = null
    let silentTurns = 0
    await say(GREETING, signal)

    while (!signal.aborted) {
      phase.value = 'listening'
      const audio = await listen(stream, analyser, signal)
      if (signal.aborted) return
      if (stream.getAudioTracks().every((t) => t.readyState === 'ended')) {
        error.value = 'The microphone was disconnected.'
        return
      }

      phase.value = 'thinking'
      // Silence never reaches the server: Whisper tends to invent words for it.
      const text = audio ? (await transcribe(audio, auth.token, signal)).text.trim() : ''
      if (!text) {
        silentTurns += 1
        if (silentTurns >= MAX_SILENT_TURNS) return await say('I’ll stop listening now.', signal)
        await say(`I didn’t hear you. ${pending?.say ?? GREETING}`, signal)
        continue
      }
      silentTurns = 0
      turns.value.push({ who: 'user', text })

      const replying = converse(text, pending, chatId, auth.token, signal)
      if (pending) {
        const slow = await Promise.race([replying.then(() => false), wait(SLOW_REPLY_MS).then(() => true)])
        if (slow) await say(WAITING[pending.action], signal)
        if (signal.aborted) return
        phase.value = 'thinking'
      }
      const reply = await replying
      if (!reply?.action || !reply.say) {
        error.value = 'The server heard you, but it can’t reply yet.'
        return
      }
      pending = reply.action === 'confirm' || reply.action === 'offer_search' ? { ...reply, action: reply.action } : null
      if (reply.chat_id) {
        chatId = reply.chat_id
        onAnswer(chatId)
      }
      await say(reply.say, signal)
      if (reply.action === 'end') return
    }
  }

  async function start() {
    if (active.value) return
    const controller = new AbortController()
    session = controller
    phase.value = 'starting'
    turns.value = []
    error.value = ''
    canSpeak.value = true

    let stream: MediaStream | null = null
    let context: AudioContext | null = null
    try {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      } catch (err) {
        if (!controller.signal.aborted) error.value = micErrorMessage(err)
        return
      }
      if (controller.signal.aborted) return // stopped while the browser was asking for permission
      context = new AudioContext()
      await context.resume()
      const analyser = context.createAnalyser()
      context.createMediaStreamSource(stream).connect(analyser)
      await run(stream, analyser, controller.signal)
    } catch (err) {
      if (!controller.signal.aborted) error.value = voiceErrorMessage(err)
    } finally {
      stream?.getTracks().forEach((t) => t.stop())
      void context?.close()
      if (session === controller) {
        session = null
        phase.value = 'ended'
      }
    }
  }

  function stop() {
    session?.abort()
    session = null
    if (active.value) phase.value = 'ended'
  }

  // Leaving the page must never leave the mic on.
  onBeforeUnmount(stop)

  return { phase, turns, error, canSpeak, active, start, stop }
}
