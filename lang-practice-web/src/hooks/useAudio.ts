import { useRef, useState } from 'react'

export function useAudio() {
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState<string | null>(null)

  function play(url: string) {
    if (!url) return
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.src = ''
    }
    const audio = new Audio(url)
    audioRef.current = audio
    setPlaying(url)
    audio.play().catch(() => {})
    audio.onended = () => setPlaying(null)
    audio.onerror = () => setPlaying(null)
  }

  function stop() {
    audioRef.current?.pause()
    setPlaying(null)
  }

  return { play, stop, playing }
}
