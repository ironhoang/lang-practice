import { useState, useRef, useEffect } from 'react'
import { type Exercise } from '../../lib/lession'
import { useAudio } from '../../hooks/useAudio'
import AudioBtn from '../AudioBtn'

type RecordState = 'idle' | 'requesting' | 'recording' | 'done' | 'too_short'

interface Props {
  exercise: Exercise
  onComplete: () => void
}

export default function PronunciationExercise({ exercise, onComplete }: Props) {
  const { play, playing } = useAudio()
  const [state, setState]       = useState<RecordState>('idle')
  const [elapsed, setElapsed]   = useState(0)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const startRef    = useRef<number>(0)
  const timerRef    = useRef<ReturnType<typeof setInterval> | null>(null)

  // Reset when exercise changes
  useEffect(() => {
    stopAll()
    setState('idle')
    setElapsed(0)
  }, [exercise.uid])

  useEffect(() => () => stopAll(), [])

  function stopAll() {
    if (timerRef.current) clearInterval(timerRef.current)
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }

  async function startRecording() {
    setState('requesting')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      recorderRef.current = recorder
      startRef.current = Date.now()
      setElapsed(0)

      recorder.start()
      setState('recording')

      timerRef.current = setInterval(() => {
        setElapsed(Math.floor((Date.now() - startRef.current) / 100) / 10)
      }, 100)
    } catch {
      setState('idle')
    }
  }

  function stopRecording() {
    if (timerRef.current) clearInterval(timerRef.current)
    const duration = Date.now() - startRef.current
    stopAll()

    // Stop all microphone tracks
    recorderRef.current?.stream?.getTracks().forEach(t => t.stop())

    if (duration >= 2000) {
      setState('done')
      setTimeout(() => onComplete(), 600)
    } else {
      setElapsed(0)
      setState('too_short')
    }
  }

  return (
    <div className="exercise">
      <p className="exercise-label">Phát âm</p>

      <div className="pronunciation-text">
        <div className="pron-source-row">
          <p className="pron-source">{exercise.sourceText}</p>
          <AudioBtn url={exercise.audioUrl} playing={playing} onPlay={play} />
        </div>
        {exercise.translation && (
          <p className="pron-translation">{exercise.translation}</p>
        )}
      </div>

      <div className="pron-controls">
        {state === 'idle' && (
          <button className="record-btn" onClick={startRecording}>
            🎙 Bắt đầu ghi âm
          </button>
        )}

        {state === 'requesting' && (
          <button className="record-btn" disabled>
            Đang mở mic...
          </button>
        )}

        {state === 'recording' && (
          <>
            <div className="record-pulse" />
            <button className="record-btn recording" onClick={stopRecording}>
              ⏹ Dừng ({elapsed.toFixed(1)}s)
            </button>
          </>
        )}

        {state === 'done' && (
          <div className="pron-result success">✅ Tốt lắm!</div>
        )}

        {state === 'too_short' && (
          <>
            <div className="pron-result error">Hãy đọc ít nhất 2 giây</div>
            <button className="record-btn" onClick={startRecording}>
              🎙 Thử lại
            </button>
          </>
        )}
      </div>
    </div>
  )
}
