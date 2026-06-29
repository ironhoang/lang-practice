import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getLevels, getCategories } from '../api/catalog'
import { getMe } from '../api/users'

export default function HomePage() {
  const navigate = useNavigate()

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

  const currentLevel = levels?.find((l) => l.id === profile?.current_level_id)

  return (
    <div className="page">
      <div className="home-header">
        <div>
          <p className="home-greeting">Xin chào,</p>
          <h1 className="home-username">{profile?.display_name || profile?.username}</h1>
        </div>
        {currentLevel && (
          <div className="home-level-badge">
            <span className="home-level-code">{currentLevel.code}</span>
            <span className="home-level-name">{currentLevel.name}</span>
          </div>
        )}
      </div>

      <section className="home-section">
        <h2 className="section-title">Trình độ</h2>
        <div className="level-row">
          {levels?.map((level) => {
            const isCurrent = level.id === profile?.current_level_id
            const hasUnits  = level.unit_count > 0
            return (
              <div
                key={level.id}
                className={`level-card ${isCurrent ? 'current' : ''} ${!hasUnits ? 'empty' : ''}`}
                onClick={() => hasUnits && navigate(`/units?level_id=${level.id}`)}
              >
                <span className="lc-code">{level.code}</span>
                <span className="lc-count">{hasUnits ? `${level.unit_count} bài` : 'Sắp có'}</span>
                {isCurrent && <span className="lc-current-dot" />}
              </div>
            )
          })}
        </div>
      </section>

      <section className="home-section">
        <h2 className="section-title">Chủ đề</h2>
        <div className="category-row">
          {categories?.map((cat) => (
            <div
              key={cat.id}
              className="cat-card"
              onClick={() => navigate(`/units?category_id=${cat.id}`)}
            >
              <span className="cat-icon">{cat.icon}</span>
              <span className="cat-name">{cat.name}</span>
              <span className="cat-count">{cat.unit_count} bài</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
