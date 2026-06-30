import { NavLink } from 'react-router-dom'

const NAV = [
  { to: '/home',    icon: '🏠', label: 'Trang chủ' },
  { to: '/units',   icon: '📚', label: 'Bài học' },
  { to: '/profile', icon: '👤', label: 'Hồ sơ' },
]

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="layout">
      <nav className="top-nav">
        <span className="nav-brand">Lang<em>Practice</em></span>
        <div className="nav-links">
          {NAV.map(({ to, icon, label }) => (
            <NavLink key={to} to={to} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
              <span className="nav-icon">{icon}</span>
              <span className="nav-label">{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
      <main className="layout-main">{children}</main>
    </div>
  )
}
