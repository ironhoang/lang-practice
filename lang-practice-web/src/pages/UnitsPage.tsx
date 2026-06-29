import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getUnits, getCategories, getLevels } from '../api/catalog'
import { getMe } from '../api/users'

export default function UnitsPage() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()

  const { data: profile } = useQuery({
    queryKey: ['me'],
    queryFn: () => getMe().then((r) => r.data),
  })

  const { data: levels } = useQuery({
    queryKey: ['levels'],
    queryFn: () => getLevels().then((r) => r.data),
  })

  const { data: categories } = useQuery({
    queryKey: ['categories'],
    queryFn: () => getCategories().then((r) => r.data),
  })

  // level_id: từ query param (deeplink từ HomePage) hoặc current_level_id của profile
  const levelId    = params.get('level_id') ?? profile?.current_level_id ?? ''
  const categoryId = params.get('category_id') ?? categories?.[0]?.id ?? ''

  const currentLevel = levels?.find((l) => l.id === levelId)

  const { data: units, isLoading } = useQuery({
    queryKey: ['units', levelId, categoryId],
    queryFn: () => getUnits(levelId, categoryId).then((r) => r.data),
    enabled: !!(levelId && categoryId),
  })

  return (
    <div className="page">
      <header className="page-header">
        <h1>Bài học</h1>
        {currentLevel && (
          <span className="level-badge">{currentLevel.code}</span>
        )}
      </header>

      <div className="category-tabs">
        {categories?.map((cat) => (
          <button
            key={cat.id}
            className={`tab-btn ${categoryId === cat.id ? 'active' : ''}`}
            onClick={() => {
              const next: Record<string, string> = { category_id: cat.id }
              if (params.get('level_id')) next.level_id = params.get('level_id')!
              setParams(next)
            }}
          >
            {cat.icon} {cat.name}
          </button>
        ))}
      </div>

      <div className="unit-list">
        {isLoading && <p>Đang tải...</p>}
        {units?.map((unit, index) => (
          <div
            key={unit.id}
            className="unit-card"
            onClick={() => navigate(`/units/${unit.id}`)}
          >
            <span className="unit-number">{index + 1}</span>
            <span className="unit-title">{unit.title}</span>
            <span className="unit-arrow">→</span>
          </div>
        ))}
        {!isLoading && units?.length === 0 && (
          <p className="empty">Chưa có bài học nào cho chủ đề này ở trình độ {currentLevel?.code}</p>
        )}
      </div>
    </div>
  )
}
