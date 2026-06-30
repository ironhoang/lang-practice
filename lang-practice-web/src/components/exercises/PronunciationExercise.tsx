import { useState, useRef, useEffect } from 'react'
import { type Exercise } from '../../lib/lession'
import { useAudio } from '../../hooks/useAudio'
import { useAudioSubmission } from '../../hooks/useAudioSubmission'
import AudioBtn from '../AudioBtn'
import FeedbackPanel from './FeedbackPanel'

type RecordState = 'idle' | 'requesting' | 'recording' | 'too_short'

interface Props {
  exercise: Exercise
  unitId: string
  onComplete: () => void
}

export default function PronunciationExercise({ exercise, unitId, onComplete }: Props) {
  const { play, playing }     = useAudio()
  const submission            = useAudioSubmission()
  const [recordState, setRecordState] = useState<RecordState>('idle')
  const [elapsed, setElapsed] = useState(0)

  const recorderRef  = useRef<MediaRecorder | null>(null)
  const chunksRef    = useRef<Blob[]>([])
  const startRef     = useRef<number>(0)
  const durationRef  = useRef<number>(0)
  const timerRef     = useRef<ReturnType<typeof setInterval> | null>(null)

  // Reset khi exercise thay đổi
  useEffect(() => {
    stopAll()
    setRecordState('idle')
    setElapsed(0)
    submission.reset()
  }, [exercise.uid])

  useEffect(() => () => stopAll(), [])

  function stopAll() {
    if (timerRef.current) clearInterval(timerRef.current)
    if (recorderRef.current?.state !== 'inactive') recorderRef.current?.stop()
  }

  async function startRecording() {
    setRecordState('requesting')
    try {
      const stream   = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      chunksRef.current  = []
      recorderRef.current = recorder
      startRef.current   = Date.now()
      setElapsed(0)

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      recorder.onstop = () => {
        stream.getTracks().forEach(t => t.stop())
        if (durationRef.current < 2000) {
          setElapsed(0)
          setRecordState('too_short')
          return
        }
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        submission.submit(blob, exercise, unitId)
      }

      recorder.start()
      setRecordState('recording')
      timerRef.current = setInterval(() => {
        setElapsed(Math.floor((Date.now() - startRef.current) / 100) / 10)
      }, 100)
    } catch {
      setRecordState('idle')
    }
  }

  function stopRecording() {
    if (timerRef.current) clearInterval(timerRef.current)
    durationRef.current = Date.now() - startRef.current
    recorderRef.current?.stop()
  }

  function handleRetry() {
    submission.reset()
    setRecordState('idle')
    setElapsed(0)
  }

  const isAnalyzing   = submission.status === 'uploading' || submission.status === 'polling'
  const showFeedback  = submission.status === 'completed'
  const showError     = submission.status === 'failed'

  const ERROR_MESSAGES: Record<string, string> = {
    no_speech:   'Không phát hiện giọng nói. Hãy nói to và rõ hơn.',
    upload_failed: 'Tải lên thất bại, vui lòng thử lại.',
  }
  const errorMsg = ERROR_MESSAGES[submission.error ?? ''] ?? 'Xử lý thất bại, vui lòng thử lại.'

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

      {/* Feedback panel — chỉ khi completed */}
      {showFeedback && submission.result && (
        <FeedbackPanel
          result={submission.result}
          onContinue={onComplete}
          onRetry={handleRetry}
        />
      )}

      {/* Error panel — khi failed */}
      {showError && (
        <div className="pron-controls">
          <div className="pron-error-box">
            <span className="pron-error-icon">⚠️</span>
            <p className="pron-error-msg">{errorMsg}</p>
          </div>
          <button className="record-btn" onClick={handleRetry}>🎙 Thử lại</button>
          <button className="feedback-btn-secondary" onClick={onComplete}>Bỏ qua →</button>
        </div>
      )}

      {/* Analyzing spinner */}
      {isAnalyzing && (
        <div className="pron-controls">
          <div className="analyzing-spinner" />
          <p className="analyzing-text">
            {submission.status === 'uploading' ? 'Đang tải lên...' : 'Đang phân tích...'}
          </p>
        </div>
      )}

      {/* Recording controls */}
      {!showFeedback && !showError && !isAnalyzing && (
        <div className="pron-controls">
          {recordState === 'idle' && (
            <button className="record-btn" onClick={startRecording}>
              🎙 Bắt đầu ghi âm
            </button>
          )}

          {recordState === 'requesting' && (
            <button className="record-btn" disabled>Đang mở mic...</button>
          )}

          {recordState === 'recording' && (
            <>
              <div className="record-pulse" />
              <button className="record-btn recording" onClick={stopRecording}>
                ⏹ Dừng ({elapsed.toFixed(1)}s)
              </button>
            </>
          )}

          {recordState === 'too_short' && (
            <>
              <div className="pron-result error">Hãy đọc ít nhất 2 giây</div>
              <button className="record-btn" onClick={startRecording}>🎙 Thử lại</button>
            </>
          )}

          {(recordState === 'idle' || recordState === 'too_short') && (
            <button className="skip-btn" onClick={onComplete}>Bỏ qua →</button>
          )}
        </div>
      )}
    </div>
  )
}
