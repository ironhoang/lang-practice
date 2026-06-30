import { useCallback, useEffect, useRef, useState } from 'react'
import {
  getSubmission,
  submitAudio,
  type AudioSubmissionResult,
} from '../api/audio'
import { type Exercise } from '../lib/lession'

export type UploadStatus = 'idle' | 'uploading' | 'polling' | 'completed' | 'failed'

export interface UseAudioSubmission {
  status: UploadStatus
  result: AudioSubmissionResult | null
  error: string | null
  submit: (blob: Blob, exercise: Exercise, unitId: string) => void
  reset: () => void
}

const POLL_MS = 2000

export function useAudioSubmission(): UseAudioSubmission {
  const [status, setStatus] = useState<UploadStatus>('idle')
  const [result, setResult] = useState<AudioSubmissionResult | null>(null)
  const [error, setError]   = useState<string | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Cleanup on unmount
  useEffect(() => () => { clearPoll() }, [])

  function clearPoll() {
    if (intervalRef.current) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
  }

  const startPolling = useCallback((submissionId: string) => {
    setStatus('polling')

    async function poll() {
      try {
        const { data } = await getSubmission(submissionId)
        if (data.status === 'completed') {
          clearPoll()
          setResult(data)
          setStatus('completed')
        } else if (data.status === 'failed') {
          clearPoll()
          setResult(data)
          setStatus('failed')
          setError(data.failure_reason ?? 'Xử lý thất bại')
        }
        // pending | processing → tiếp tục poll
      } catch {
        clearPoll()
        setStatus('failed')
        setError('Không thể kết nối server')
      }
    }

    poll() // kiểm tra ngay lần đầu
    intervalRef.current = setInterval(poll, POLL_MS)
  }, [])

  const submit = useCallback(async (blob: Blob, exercise: Exercise, unitId: string) => {
    if (status === 'uploading' || status === 'polling') return
    clearPoll()
    setStatus('uploading')
    setError(null)
    setResult(null)

    try {
      const { data } = await submitAudio({
        file: blob,
        exerciseType: exercise.sourceType ?? 'phrase',
        targetId: exercise.targetId ?? '00000000-0000-0000-0000-000000000000',
        targetText: exercise.sourceText,
        referenceUrl: exercise.audioUrl,
        unitId,
      })
      startPolling(data.submission_id)
    } catch {
      setStatus('failed')
      setError('Upload thất bại, hãy thử lại')
    }
  }, [status, startPolling])

  const reset = useCallback(() => {
    clearPoll()
    setStatus('idle')
    setResult(null)
    setError(null)
  }, [])

  return { status, result, error, submit, reset }
}
