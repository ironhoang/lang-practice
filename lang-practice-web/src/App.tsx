import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ProtectedRoute } from './components/ProtectedRoute'
import { OnboardingRoute } from './components/OnboardingRoute'
import Layout from './components/Layout'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ChooseLevelPage from './pages/onboarding/ChooseLevelPage'
import ChooseCategoryPage from './pages/onboarding/ChooseCategoryPage'
import HomePage from './pages/HomePage'
import UnitsPage from './pages/UnitsPage'
import UnitDetailPage from './pages/UnitDetailPage'
import ProfilePage from './pages/ProfilePage'
import ChangeLevelPage from './pages/ChangeLevelPage'
import LessionPage from './pages/LessionPage'
import LessionDonePage from './pages/LessionDonePage'
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 1000 * 60 * 5 },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          {/* Public */}
          <Route path="/login"    element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Cần đăng nhập */}
          <Route element={<ProtectedRoute />}>
            {/* Onboarding — không có bottom nav */}
            <Route path="/onboarding/level"    element={<ChooseLevelPage />} />
            <Route path="/onboarding/category" element={<ChooseCategoryPage />} />

            {/* Cần onboarding xong — có bottom nav */}
            <Route element={<OnboardingRoute />}>
              <Route path="/" element={<Navigate to="/home" replace />} />
              <Route path="/home"                    element={<Layout><HomePage /></Layout>} />
              <Route path="/units"                   element={<Layout><UnitsPage /></Layout>} />
              <Route path="/units/:id"               element={<Layout><UnitDetailPage /></Layout>} />
              <Route path="/profile"                 element={<Layout><ProfilePage /></Layout>} />
              <Route path="/change-level"            element={<Layout><ChangeLevelPage /></Layout>} />
              {/* Lession — full screen, không có bottom nav */}
              <Route path="/lession/:unitId"         element={<LessionPage />} />
              <Route path="/lession/:unitId/done"    element={<LessionDonePage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
