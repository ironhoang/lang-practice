import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getLevels } from '../../api/catalog'
import { updateLevel } from '../../api/users'

export default function ChooseLevelPage() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)

  const { data: levels } = useQuery({
    queryKey: ['levels'],
    queryFn: () => getLevels().then((r) => r.data),
  })

  const handleSelect = async (levelId: string) => {
    setLoading(true)
    try {
      await updateLevel(levelId)
      navigate('/onboarding/category')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="onboarding-page">
      <div className="onboarding-card">
        <h1>Bạn đang ở trình độ nào?</h1>
        <p className="subtitle">Chọn trình độ phù hợp để chúng tôi gợi ý bài học đúng cấp độ</p>
        <div className="level-grid">
          {levels?.map((level) => {
            const hasUnits = level.unit_count > 0
            return (
              <button
                key={level.id}
                className={`level-btn ${!hasUnits ? 'empty' : ''}`}
                onClick={() => hasUnits && handleSelect(level.id)}
                disabled={loading || !hasUnits}
                title={!hasUnits ? 'Chưa có bài học' : undefined}
              >
                <span className="level-code">{level.code}</span>
                <span className="level-name">{level.name}</span>
                <span className="level-count">
                  {hasUnits ? `${level.unit_count} bài` : 'Sắp có'}
                </span>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
