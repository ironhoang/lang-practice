import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getCategories } from '../../api/catalog'
import { chooseCategories } from '../../api/progress'
import { completeOnboarding } from '../../api/users'

export default function ChooseCategoryPage() {
  const navigate  = useNavigate()
  const [selected, setSelected] = useState<string[]>([])
  const [loading, setLoading]   = useState(false)

  const { data: categories } = useQuery({
    queryKey: ['categories'],
    queryFn: () => getCategories().then((r) => r.data),
  })

  const toggle = (id: string) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    )

  const handleConfirm = async () => {
    if (selected.length === 0) return
    setLoading(true)
    try {
      await chooseCategories(selected)
      await completeOnboarding()
      navigate('/units')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="onboarding-page">
      <div className="onboarding-card">
        <h1>Chọn chủ đề bạn muốn học</h1>
        <p className="subtitle">Có thể chọn nhiều chủ đề</p>
        <div className="category-grid">
          {categories?.map((cat) => (
            <button
              key={cat.id}
              className={`category-btn ${selected.includes(cat.id) ? 'selected' : ''}`}
              onClick={() => toggle(cat.id)}
            >
              <span className="category-icon">{cat.icon}</span>
              <span className="category-name">{cat.name}</span>
              <span className="category-desc">{cat.description}</span>
              <span className="category-count">{cat.unit_count} bài học</span>
            </button>
          ))}
        </div>
        <button
          className="confirm-btn"
          onClick={handleConfirm}
          disabled={selected.length === 0 || loading}
        >
          {loading ? 'Đang lưu...' : `Bắt đầu học (${selected.length} chủ đề) →`}
        </button>
      </div>
    </div>
  )
}
