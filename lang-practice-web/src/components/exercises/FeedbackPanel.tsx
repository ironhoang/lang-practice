import { type AudioSubmissionResult } from '../../api/audio'

const PASS_THRESHOLD = 0.5

interface Props {
  result: AudioSubmissionResult
  onContinue: () => void
  onRetry: () => void
}

export default function FeedbackPanel({ result, onContinue, onRetry }: Props) {
  const score    = result.pronunciation_score ?? null
  const scorePct = score !== null ? Math.round(score * 100) : null
  const passed   = score === null || score >= PASS_THRESHOLD

  const barColor = score === null
    ? 'var(--accent)'
    : score >= PASS_THRESHOLD ? 'var(--green)' : score >= 0.3 ? '#e3a008' : 'var(--red)'

  return (
    <div className="feedback-panel">
      {/* Score */}
      {scorePct !== null && (
        <div className="feedback-score">
          <div className="feedback-score-header">
            <span className="feedback-score-label">Điểm phát âm</span>
            <span className="feedback-score-value" style={{ color: barColor }}>
              {scorePct}%
            </span>
          </div>
          <div className="feedback-bar-track">
            <div
              className="feedback-bar-fill"
              style={{ width: `${scorePct}%`, background: barColor }}
            />
          </div>
        </div>
      )}

      {/* Mispronounced words */}
      {result.mispronounced && result.mispronounced.length > 0 && (
        <div className="feedback-mispronounced">
          <p className="feedback-section-title">Cần chú ý:</p>
          <ul>
            {result.mispronounced.map((w, i) => (
              <li key={i}>
                <span className="mispronounced-word">{w.word}</span>
                <span className="mispronounced-hint"> — {w.hint}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* AI feedback text */}
      {result.feedback_text && (
        <p className="feedback-text">{result.feedback_text}</p>
      )}

      {/* Actions — luôn có cả Tiếp tục và Thử lại, chỉ khác thứ tự */}
      <div className="feedback-actions">
        {passed ? (
          <>
            <button className="record-btn" onClick={onContinue}>
              Tiếp tục →
            </button>
            <button className="feedback-btn-secondary" onClick={onRetry}>
              Thử lại
            </button>
          </>
        ) : (
          <>
            <button className="record-btn" onClick={onRetry}>
              🎙 Thử lại
            </button>
            <button className="record-btn feedback-btn-next" onClick={onContinue}>
              Tiếp tục →
            </button>
          </>
        )}
      </div>
    </div>
  )
}
