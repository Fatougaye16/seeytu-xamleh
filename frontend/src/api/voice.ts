import { request } from './client'
import type { Source } from './rag'

export interface Transcription {
  text: string
}

/** File extension for the recorder's MIME type, so the server sees a sensible filename. */
function extensionFor(mimeType: string): string {
  if (mimeType.includes('webm')) return 'webm'
  if (mimeType.includes('ogg')) return 'ogg'
  if (mimeType.includes('mp4')) return 'm4a'
  if (mimeType.includes('wav')) return 'wav'
  return 'bin'
}

/**
 * Send a recorded question to the backend and get its text back.
 * Contract: POST /api/voice/transcribe, multipart field `audio`, responds `{ "text": "..." }`.
 */
export function transcribe(audio: Blob, token: string | null, signal?: AbortSignal): Promise<Transcription> {
  const form = new FormData()
  form.append('audio', audio, `question.${extensionFor(audio.type)}`)
  return request<Transcription>('/api/voice/transcribe', { method: 'POST', form, token, signal })
}

export interface VoiceReply {
  /** confirm: is `question` right? · offer_search: look for new papers about `question`? ·
   *  repeat: ask again · answer: `say` answers `question` · end: goodbye */
  action: 'confirm' | 'offer_search' | 'repeat' | 'answer' | 'end'
  question: string | null
  /** What to read aloud. */
  say: string
  /** The answer as written, with its [n] citations. */
  answer?: string | null
  sources?: Source[]
  /** The chat this answer was saved in. */
  chat_id?: string | null
}

/**
 * Send one spoken turn. `pending` is the reply still waiting for the user's yes or no, if any.
 * Contract: POST /api/voice/converse, JSON `{ text, pending_question, offered_search, chat_id }`, responds with a VoiceReply.
 * Null while the endpoint is still a stub that returns nothing.
 */
export function converse(
  text: string,
  pending: VoiceReply | null,
  chatId: string | null,
  token: string | null,
  signal?: AbortSignal,
): Promise<VoiceReply | null> {
  return request<VoiceReply | null>('/api/voice/converse', {
    method: 'POST',
    body: {
      text,
      pending_question: pending?.question ?? null,
      offered_search: pending?.action === 'offer_search',
      chat_id: chatId,
    },
    token,
    signal,
  })
}
