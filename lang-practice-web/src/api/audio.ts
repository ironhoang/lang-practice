import client from './client'

export type SubmissionStatus = 'pending' | 'processing' | 'completed' | 'failed'

export interface AudioSubmissionResult {
  submission_id: string
  status: SubmissionStatus
  failure_reason?: string | null
  transcript?: string | null
  pronunciation_score?: number | null
  mispronounced?: Array<{ word: string; hint: string }> | null
  feedback_text?: string | null
  word_alignments?: Array<{ word: string; start: number; end: number; score: number }> | null
}

export interface SubmitAudioParams {
  file: Blob
  exerciseType: 'phrase' | 'example'
  targetId: string
  targetText: string
  referenceUrl?: string | null
  unitId?: string
}

export const submitAudio = (params: SubmitAudioParams) => {
  const form = new FormData()
  form.append('file', params.file, 'recording.webm')
  form.append('exercise_type', params.exerciseType)
  form.append('target_id', params.targetId)
  form.append('target_text', params.targetText)
  if (params.referenceUrl) form.append('reference_url', params.referenceUrl)
  if (params.unitId) form.append('unit_id', params.unitId)
  return client.post<{ submission_id: string; status: SubmissionStatus; poll_url: string }>(
    '/audio/submissions',
    form,
  )
}

export const getSubmission = (submissionId: string) =>
  client.get<AudioSubmissionResult>(`/audio/submissions/${submissionId}`)
