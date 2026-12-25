/** Reads text aloud with the browser's built-in voices. */

const synth = typeof window !== 'undefined' && 'speechSynthesis' in window ? window.speechSynthesis : null

/** Browsers load their voices in the background, so the first call may have to wait a moment. */
function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  const voices = synth!.getVoices()
  if (voices.length) return Promise.resolve(voices)
  return new Promise((resolve) => {
    const done = () => {
      window.clearTimeout(timer)
      synth!.removeEventListener('voiceschanged', done)
      resolve(synth!.getVoices())
    }
    const timer = window.setTimeout(done, 1500)
    synth!.addEventListener('voiceschanged', done)
  })
}

/** One sentence at a time: some browsers cut long speech off after about 15 seconds. */
function sentences(text: string): string[] {
  return (text.match(/[^.!?\n]+[.!?]*/g) ?? []).map((s) => s.trim()).filter(Boolean)
}

function speakOne(text: string, voice: SpeechSynthesisVoice, signal: AbortSignal): Promise<boolean> {
  return new Promise((resolve) => {
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.voice = voice
    utterance.lang = voice.lang
    const finish = (spoken: boolean) => {
      window.clearTimeout(timer)
      signal.removeEventListener('abort', onAbort)
      resolve(spoken)
    }
    const giveUp = () => {
      synth!.cancel()
      finish(false)
    }
    const onAbort = giveUp
    // A broken voice may never report back; don't leave the conversation hanging.
    const timer = window.setTimeout(giveUp, 6000 + text.length * 150)
    signal.addEventListener('abort', onAbort)
    utterance.onend = () => finish(true)
    utterance.onerror = () => finish(false)
    synth!.speak(utterance)
  })
}

/** Resolves when the text has been read out: true if it was, false if this browser couldn't (or was stopped). */
export async function speak(text: string, signal: AbortSignal): Promise<boolean> {
  if (!synth || signal.aborted) return false
  const voices = await loadVoices()
  const english = voices.filter((v) => v.lang.toLowerCase().startsWith('en'))
  const voice = english.find((v) => v.default) ?? english[0]
  if (!voice) return false
  for (const sentence of sentences(text)) {
    if (signal.aborted || !(await speakOne(sentence, voice, signal))) return false
  }
  return true
}
