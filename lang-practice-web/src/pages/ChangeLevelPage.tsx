import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getLevels } from '../api/catalog'
import { updateLevel } from '../api/users'

export default function ChangeLevelPage() {
  const navigate = useNavigate()
  const qc       = useQueryClient()
  const [loading, setLoading] = useState(false)

  const { data: levels } = useQuery({
    queryKey: ['levels'],
    queryFn: () => getLevels().then((r) => r.data),
  })

  const handleSelect = async (levelId: string) => {
    setLoading(true)
    try {
      await updateLevel(levelId)
      await qc.invalidateQueries({ queryKey: ['me'] })
      navigate('/home')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page">
      <button className="back-btn" onClick={() => navigate(-1)}>← Quay lại</button>
      <h1 className="page-title">Đổi trình độ</h1>
      <p className="page-subtitle">Chọn trình độ phù hợp với bạn</p>
      <div className="level-grid" style={{ marginTop: '1.5rem' }}>
        {levels?.map((level) => {
          const hasUnits = level.unit_count > 0
          return (
            <button
              key={level.id}
              className={`level-btn ${!hasUnits ? 'empty' : ''}`}
              onClick={() => hasUnits && handleSelect(level.id)}
              disabled={loading || !hasUnits}
            >
              <span className="level-code">{level.code}</span>
              <span className="level-name">{level.name}</span>
              <span className="level-count">{hasUnits ? `${level.unit_count} bài` : 'Sắp có'}</span>
            </button>
          )
        })}
      </div>
    </div>
  )
}
