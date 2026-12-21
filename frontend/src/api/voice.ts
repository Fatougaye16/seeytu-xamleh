import { request } from './client'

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
