/**
 * Decides from microphone loudness when someone starts and stops talking.
 *
 * "Loud" is relative to the quietest moment of the last two seconds: speech always has short gaps, so that
 * minimum follows the room's background noise, and a steady fan or hum isn't mistaken for a voice.
 */
export type ListenStatus =
  | 'waiting' // nobody has spoken yet
  | 'speaking'
  | 'finished' // spoke, then went quiet
  | 'no-speech' // never spoke

const NOISE_WINDOW_MS = 2000
const NOISE_FACTOR = 2.5
/** Loudness (RMS, 0 to 1) that never counts as speech, however quiet the room is. */
const MIN_LOUDNESS = 0.012
/** This much sound counts as speech; less is a click or a cough. */
const MIN_SPEECH_MS = 200
/** A pause this long means they're done. */
export const END_SILENCE_MS = 1500
/** How long to wait for someone to start talking. */
const START_TIMEOUT_MS = 8000
const MAX_TURN_MS = 60_000

export class SpeechDetector {
  private startedAt: number | null = null
  private previousAt = 0
  private lastLoudAt = 0
  private loudMs = 0
  private speaking = false
  private recent: { at: number; rms: number }[] = []

  /** Feed one loudness reading; `now` is in milliseconds. */
  push(rms: number, now: number): ListenStatus {
    if (this.startedAt === null) {
      this.startedAt = now
      this.previousAt = now
    }
    const step = now - this.previousAt
    this.previousAt = now

    this.recent.push({ at: now, rms })
    this.recent = this.recent.filter((r) => now - r.at <= NOISE_WINDOW_MS)
    const noise = Math.min(...this.recent.map((r) => r.rms))

    if (rms > Math.max(MIN_LOUDNESS, noise * NOISE_FACTOR)) {
      this.loudMs += step
      this.lastLoudAt = now
      if (this.loudMs >= MIN_SPEECH_MS) this.speaking = true
    } else if (!this.speaking && now - this.lastLoudAt > 500) {
      this.loudMs = 0 // separate clicks don't add up to speech
    }

    const elapsed = now - this.startedAt
    if (this.speaking) {
      return now - this.lastLoudAt >= END_SILENCE_MS || elapsed >= MAX_TURN_MS ? 'finished' : 'speaking'
    }
    return elapsed >= START_TIMEOUT_MS ? 'no-speech' : 'waiting'
  }
}
