import { useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getMe } from '../api/users'
import { getLevels } from '../api/catalog'
import { useAuthStore } from '../store/auth'

export default function ProfilePage() {
  const navigate  = useNavigate()
  const qc        = useQueryClient()
  const logout    = useAuthStore((s) => s.logout)

  const { data: profile } = useQuery({
    queryKey: ['me'],
    queryFn: () => getMe().then((r) => r.data),
  })

  const { data: levels } = useQuery({
    queryKey: ['levels'],
    queryFn: () => getLevels().then((r) => r.data),
  })

  const currentLevel = levels?.find((l) => l.id === profile?.current_level_id)

  const handleLogout = () => {
    logout()
    qc.clear()
    navigate('/login')
  }

  return (
    <div className="page">
      <h1 className="page-title">Hồ sơ</h1>

      <div className="profile-card">
        <div className="profile-avatar">
          {(profile?.display_name || profile?.username || '?')[0].toUpperCase()}
        </div>
        <div className="profile-info">
          <p className="profile-name">{profile?.display_name || profile?.username}</p>
          <p className="profile-username">@{profile?.username}</p>
        </div>
      </div>

      <div className="profile-section">
        <div className="profile-row">
          <span className="profile-row-label">Trình độ hiện tại</span>
          <span className="profile-row-value">
            {currentLevel ? `${currentLevel.code} — ${currentLevel.name}` : '—'}
          </span>
        </div>
      </div>

      <div className="profile-actions">
        <button className="action-btn" onClick={() => navigate('/change-level')}>
          <span>🎯</span>
          <span>Đổi trình độ</span>
          <span className="action-arrow">›</span>
        </button>
        <button className="action-btn" onClick={() => navigate('/onboarding/category')}>
          <span>📂</span>
          <span>Đổi chủ đề học</span>
          <span className="action-arrow">›</span>
        </button>
      </div>

      <button className="logout-btn" onClick={handleLogout}>
        Đăng xuất
      </button>
    </div>
  )
}
