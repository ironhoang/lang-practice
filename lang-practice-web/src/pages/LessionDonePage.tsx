import { useEffect } from 'react'
import { useParams, useNavigate, useLocation } from 'react-router-dom'
import { updateUnitProgress } from '../api/progress'

interface LocationState {
  unitTitle: string
  total: number
  results: { uid: string; correct: boolean }[]
}

export default function LessionDonePage() {
  const { unitId } = useParams<{ unitId: string }>()
  const navigate   = useNavigate()
  const location   = useLocation()
  const state      = location.state as LocationState | null

  useEffect(() => {
    if (unitId) {
      updateUnitProgress(unitId, 'completed').catch(() => {})
    }
  }, [unitId])

  if (!state) {
    navigate(`/units`, { replace: true })
    return null
  }

  const { unitTitle, total, results } = state
  const orderResults = results.filter((_, i) => i % 2 === 0) // rough proxy
  const firstTryCorrect = results.filter(r => r.correct).length
  const pct = Math.round((firstTryCorrect / total) * 100)

  return (
    <div className="lession-done-page">
      <div className="done-card">
        <div className="done-icon">🎉</div>
        <h1>Hoàn thành!</h1>
        <p className="done-subtitle">{unitTitle}</p>

        <div className="done-stats">
          <div className="stat-item">
            <span className="stat-value">{total}</span>
            <span className="stat-label">Bài tập</span>
          </div>
          <div className="stat-item">
            <span className="stat-value">{firstTryCorrect}</span>
            <span className="stat-label">Đúng lần đầu</span>
          </div>
          <div className="stat-item">
            <span className="stat-value">{pct}%</span>
            <span className="stat-label">Chính xác</span>
          </div>
        </div>

        <div className="done-actions">
          <button
            className="btn-outline"
            onClick={() => navigate(`/lession/${unitId}`, { replace: true })}
          >
            Làm lại
          </button>
          <button
            className="btn-primary"
            onClick={() => navigate('/units')}
          >
            Về bài học
          </button>
        </div>
      </div>
    </div>
  )
}
