import { useCallback, useEffect, useRef, useState } from 'react'

export type VoiceLang = 'en-IN' | 'hi-IN'

type SpeechRecognitionInstance = {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

function getSpeechRecognitionConstructor(): (new () => SpeechRecognitionInstance) | null {
  if (typeof window === 'undefined') return null
  const win = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionInstance
    webkitSpeechRecognition?: new () => SpeechRecognitionInstance
  }
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null
}

export function useVoice(onTranscript: (text: string) => void) {
  const [supported] = useState(() => getSpeechRecognitionConstructor() !== null)
  const [listening, setListening] = useState(false)
  const [lang, setLang] = useState<VoiceLang>('en-IN')
  const [voiceError, setVoiceError] = useState<string | null>(null)
  const [ttsEnabled, setTtsEnabled] = useState(false)
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null)

  const stopListening = useCallback(() => {
    recognitionRef.current?.stop()
    setListening(false)
  }, [])

  const startListening = useCallback(() => {
    setVoiceError(null)
    const Ctor = getSpeechRecognitionConstructor()
    if (!Ctor) {
      setVoiceError('Voice input is not supported in this browser.')
      return
    }
    try {
      const rec = new Ctor()
      rec.lang = lang
      rec.interimResults = false
      rec.continuous = false
      rec.onresult = (event) => {
        const transcript = event.results?.[0]?.[0]?.transcript?.trim()
        if (transcript) {
          onTranscript(transcript)
        }
      }
      rec.onerror = (event) => {
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setVoiceError('Microphone permission denied. Please allow mic access in browser settings.')
        } else if (event.error !== 'aborted') {
          setVoiceError(`Voice input error: ${event.error}`)
        }
        setListening(false)
      }
      rec.onend = () => {
        setListening(false)
      }
      recognitionRef.current = rec
      rec.start()
      setListening(true)
    } catch {
      setVoiceError('Could not start microphone.')
      setListening(false)
    }
  }, [lang, onTranscript])

  const speak = useCallback(
    (text: string) => {
      if (!ttsEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) {
        return
      }
      window.speechSynthesis.cancel()
      const clean = text.replace(/[*_`#]/g, '').slice(0, 400)
      const utter = new SpeechSynthesisUtterance(clean)
      utter.lang = lang
      utter.rate = 1.02
      window.speechSynthesis.speak(utter)
    },
    [lang, ttsEnabled],
  )

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop()
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel()
      }
    }
  }, [])

  return {
    supported,
    listening,
    lang,
    setLang,
    voiceError,
    ttsEnabled,
    setTtsEnabled,
    startListening,
    stopListening,
    speak,
  }
}
