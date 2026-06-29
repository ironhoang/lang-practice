# Frontend Setup & API Integration

Spec này mô tả cách dựng React app và tích hợp API theo luồng:
**Đăng nhập → Chọn level → Chọn category → Chọn unit → Bắt đầu học**

---

## Tech stack

| Thư viện | Vai trò |
|----------|---------|
| React 18 + Vite | UI framework + build tool |
| React Router v6 | Routing, protected routes |
| TanStack Query (React Query) | Server state, caching, refetch |
| Axios | HTTP client (interceptors cho JWT) |
| Zustand | Client state (auth tokens, onboarding state) |
| TypeScript | Type safety |

---

## Cấu trúc thư mục

```
src/
├── api/
│   ├── client.ts          # Axios instance + interceptors
│   ├── auth.ts            # register, login, refresh
│   ├── catalog.ts         # levels, categories, units
│   ├── users.ts           # profile, level update, onboarding
│   └── progress.ts        # category selection, unit progress
├── store/
│   └── auth.ts            # Zustand: tokens, user info
├── hooks/
│   ├── useAuth.ts
│   ├── useCatalog.ts
│   └── useProgress.ts
├── pages/
│   ├── LoginPage.tsx
│   ├── RegisterPage.tsx
│   ├── onboarding/
│   │   ├── ChooseLevelPage.tsx
│   │   └── ChooseCategoryPage.tsx
│   ├── UnitsPage.tsx
│   └── UnitDetailPage.tsx
├── components/
│   ├── ProtectedRoute.tsx
│   └── OnboardingRoute.tsx
└── App.tsx
```

---

## 1. Khởi tạo project

```bash
npm create vite@latest lang-practice-web -- --template react-ts
cd lang-practice-web
npm install axios @tanstack/react-query zustand react-router-dom
```

---

## 2. API Client (Axios + JWT interceptor)

```ts
// src/api/client.ts
import axios from 'axios'
import { useAuthStore } from '../store/auth'

const client = axios.create({
  baseURL: 'http://localhost:8000',
})

// Gắn access_token vào mọi request
client.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Tự động refresh khi nhận 401
client.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      try {
        const refreshToken = useAuthStore.getState().refreshToken
        const { data } = await axios.post('http://localhost:8000/auth/refresh', {
          refresh_token: refreshToken,
        })
        useAuthStore.getState().setTokens(data.access_token, data.refresh_token)
        original.headers.Authorization = `Bearer ${data.access_token}`
        return client(original)
      } catch {
        useAuthStore.getState().logout()
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

export default client
```

---

## 3. Auth Store (Zustand)

```ts
// src/store/auth.ts
import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  setTokens: (access: string, refresh: string) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      setTokens: (access, refresh) =>
        set({ accessToken: access, refreshToken: refresh, isAuthenticated: true }),
      logout: () =>
        set({ accessToken: null, refreshToken: null, isAuthenticated: false }),
    }),
    { name: 'auth' } // lưu vào localStorage
  )
)
```

---

## 4. API modules

```ts
// src/api/auth.ts
import client from './client'

export const login = (email: string, password: string) =>
  client.post<{ access_token: string; refresh_token: string }>('/auth/login', { email, password })

export const register = (email: string, username: string, password: string) =>
  client.post('/auth/register', { email, username, password })
```

```ts
// src/api/catalog.ts
import client from './client'

export interface Level    { id: string; code: string; name: string }
export interface Category { id: string; slug: string; name: string; icon: string }
export interface Unit     { id: string; title: string; display_order: number }
export interface Phrase   { id: string; text: string; translation: string; examples: { id: string; text: string }[] }
export interface UnitDetail extends Unit { phrases: Phrase[] }

export const getLevels     = () => client.get<Level[]>('/catalog/levels')
export const getCategories = () => client.get<Category[]>('/catalog/categories')
export const getUnits      = (levelId: string, categoryId: string) =>
  client.get<Unit[]>(`/catalog/units?level_id=${levelId}&category_id=${categoryId}`)
export const getUnit       = (id: string) => client.get<UnitDetail>(`/catalog/units/${id}`)
```

```ts
// src/api/users.ts
import client from './client'

export interface Profile {
  user_id: string; username: string; display_name: string
  current_level_id: string | null; onboarding_completed: boolean
}

export const getMe              = () => client.get<Profile>('/users/me')
export const updateLevel        = (levelId: string) =>
  client.patch('/users/me/level', { level_id: levelId })
export const completeOnboarding = () => client.patch('/users/me/onboarding-complete')
```

```ts
// src/api/progress.ts
import client from './client'

export type UnitStatus = 'not_started' | 'in_progress' | 'completed'

export const chooseCategories = (categoryIds: string[]) =>
  client.post('/progress/categories', { category_ids: categoryIds })

export const getUnitProgress = (unitId: string) =>
  client.get<{ status: UnitStatus; started_at: string | null; completed_at: string | null }>(
    `/progress/units/${unitId}/progress`
  )

export const updateUnitProgress = (unitId: string, status: UnitStatus) =>
  client.post(`/progress/units/${unitId}/progress`, { status })
```

---

## 5. Routing & Protected Routes

```tsx
// src/components/ProtectedRoute.tsx
import { Navigate, Outlet } from 'react-router-dom'
import { useAuthStore } from '../store/auth'

export function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />
}
```

```tsx
// src/components/OnboardingRoute.tsx — redirect nếu chưa onboarding
import { Navigate, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getMe } from '../api/users'

export function OnboardingRoute() {
  const { data } = useQuery({ queryKey: ['me'], queryFn: () => getMe().then(r => r.data) })
  if (!data) return null
  if (!data.onboarding_completed) return <Navigate to="/onboarding/level" replace />
  return <Outlet />
}
```

```tsx
// src/App.tsx
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ProtectedRoute } from './components/ProtectedRoute'
import { OnboardingRoute } from './components/OnboardingRoute'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ChooseLevelPage from './pages/onboarding/ChooseLevelPage'
import ChooseCategoryPage from './pages/onboarding/ChooseCategoryPage'
import UnitsPage from './pages/UnitsPage'
import UnitDetailPage from './pages/UnitDetailPage'

const queryClient = new QueryClient()

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login"    element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Routes cần đăng nhập */}
          <Route element={<ProtectedRoute />}>
            <Route path="/onboarding/level"    element={<ChooseLevelPage />} />
            <Route path="/onboarding/category" element={<ChooseCategoryPage />} />

            {/* Routes cần onboarding xong */}
            <Route element={<OnboardingRoute />}>
              <Route path="/units"      element={<UnitsPage />} />
              <Route path="/units/:id"  element={<UnitDetailPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
```

---

## 6. Trang Login

```tsx
// src/pages/LoginPage.tsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore } from '../store/auth'
import { login } from '../api/auth'
import { getMe } from '../api/users'

export default function LoginPage() {
  const [email, setEmail]       = useState('')
  const [password, setPassword] = useState('')
  const [error, setError]       = useState('')
  const setTokens  = useAuthStore((s) => s.setTokens)
  const navigate   = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      const { data } = await login(email, password)
      setTokens(data.access_token, data.refresh_token)

      // Kiểm tra onboarding để redirect đúng chỗ
      const profile = await getMe().then(r => r.data)
      if (!profile.onboarding_completed) {
        navigate(profile.current_level_id ? '/onboarding/category' : '/onboarding/level')
      } else {
        navigate('/units')
      }
    } catch {
      setError('Email hoặc mật khẩu không đúng')
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h1>Đăng nhập</h1>
      {error && <p style={{ color: 'red' }}>{error}</p>}
      <input type="email"    value={email}    onChange={e => setEmail(e.target.value)}    placeholder="Email" />
      <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Mật khẩu" />
      <button type="submit">Đăng nhập</button>
      <a href="/register">Chưa có tài khoản? Đăng ký</a>
    </form>
  )
}
```

---

## 7. Onboarding — Chọn Level

```tsx
// src/pages/onboarding/ChooseLevelPage.tsx
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getLevels } from '../../api/catalog'
import { updateLevel } from '../../api/users'

export default function ChooseLevelPage() {
  const navigate = useNavigate()
  const { data: levels } = useQuery({
    queryKey: ['levels'],
    queryFn: () => getLevels().then(r => r.data),
  })

  const handleSelect = async (levelId: string) => {
    await updateLevel(levelId)
    navigate('/onboarding/category')
  }

  return (
    <div>
      <h1>Bạn đang ở trình độ nào?</h1>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        {levels?.map(level => (
          <button key={level.id} onClick={() => handleSelect(level.id)}>
            <strong>{level.code}</strong>
            <span>{level.name}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
```

---

## 8. Onboarding — Chọn Category

```tsx
// src/pages/onboarding/ChooseCategoryPage.tsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getCategories } from '../../api/catalog'
import { chooseCategories } from '../../api/progress'
import { completeOnboarding } from '../../api/users'

export default function ChooseCategoryPage() {
  const navigate  = useNavigate()
  const [selected, setSelected] = useState<string[]>([])

  const { data: categories } = useQuery({
    queryKey: ['categories'],
    queryFn: () => getCategories().then(r => r.data),
  })

  const toggle = (id: string) =>
    setSelected(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id])

  const handleConfirm = async () => {
    if (selected.length === 0) return
    await chooseCategories(selected)
    await completeOnboarding()
    navigate('/units')
  }

  return (
    <div>
      <h1>Chọn chủ đề bạn muốn học</h1>
      <p>Có thể chọn nhiều</p>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        {categories?.map(cat => (
          <button
            key={cat.id}
            onClick={() => toggle(cat.id)}
            style={{ outline: selected.includes(cat.id) ? '2px solid blue' : 'none' }}
          >
            {cat.icon} {cat.name}
          </button>
        ))}
      </div>
      <button onClick={handleConfirm} disabled={selected.length === 0}>
        Bắt đầu học →
      </button>
    </div>
  )
}
```

---

## 9. Danh sách Units

```tsx
// src/pages/UnitsPage.tsx
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getUnits } from '../api/catalog'
import { getMe } from '../api/users'

export default function UnitsPage() {
  const navigate = useNavigate()
  const [params] = useSearchParams()

  // Lấy profile để biết current level
  const { data: profile } = useQuery({
    queryKey: ['me'],
    queryFn: () => getMe().then(r => r.data),
  })

  const categoryId = params.get('category_id') ?? ''
  const levelId    = profile?.current_level_id ?? ''

  const { data: units } = useQuery({
    queryKey: ['units', levelId, categoryId],
    queryFn:  () => getUnits(levelId, categoryId).then(r => r.data),
    enabled: !!(levelId && categoryId),
  })

  return (
    <div>
      <h1>Bài học</h1>
      {units?.map(unit => (
        <div key={unit.id} onClick={() => navigate(`/units/${unit.id}`)}
             style={{ cursor: 'pointer', padding: '1rem', border: '1px solid #ccc', marginBottom: '.5rem' }}>
          <strong>{unit.title}</strong>
        </div>
      ))}
    </div>
  )
}
```

---

## 10. Chi tiết Unit + Bắt đầu học

```tsx
// src/pages/UnitDetailPage.tsx
import { useParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { getUnit } from '../api/catalog'
import { getUnitProgress, updateUnitProgress } from '../api/progress'

export default function UnitDetailPage() {
  const { id }     = useParams<{ id: string }>()
  const qc         = useQueryClient()

  const { data: unit } = useQuery({
    queryKey: ['unit', id],
    queryFn:  () => getUnit(id!).then(r => r.data),
  })

  const { data: progress } = useQuery({
    queryKey: ['progress', id],
    queryFn:  () => getUnitProgress(id!).then(r => r.data),
  })

  const updateProgress = useMutation({
    mutationFn: (status: 'in_progress' | 'completed') => updateUnitProgress(id!, status),
    onSuccess:  () => qc.invalidateQueries({ queryKey: ['progress', id] }),
  })

  if (!unit) return <p>Đang tải...</p>

  return (
    <div>
      <h1>{unit.title}</h1>

      {/* Nút bắt đầu / hoàn thành */}
      {!progress || progress.status === 'not_started' ? (
        <button onClick={() => updateProgress.mutate('in_progress')}>
          Bắt đầu học
        </button>
      ) : progress.status === 'in_progress' ? (
        <button onClick={() => updateProgress.mutate('completed')}>
          Đánh dấu hoàn thành ✓
        </button>
      ) : (
        <p>✅ Đã hoàn thành</p>
      )}

      {/* Nội dung bài học */}
      {unit.phrases.map((phrase, i) => (
        <div key={phrase.id} style={{ marginTop: '2rem' }}>
          <h3>{i + 1}. {phrase.text}</h3>
          {phrase.translation && <p><em>{phrase.translation}</em></p>}
          <ul>
            {phrase.examples.map(ex => (
              <li key={ex.id}>{ex.text}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}
```

---

## Luồng dữ liệu tổng hợp

```
LoginPage
  → POST /auth/login
  → GET  /users/me (kiểm tra onboarding_completed)
    ├─ onboarding_completed = false, current_level_id = null → /onboarding/level
    ├─ onboarding_completed = false, current_level_id ≠ null → /onboarding/category
    └─ onboarding_completed = true                           → /units

ChooseLevelPage
  → GET  /catalog/levels
  → PATCH /users/me/level { level_id }
  → navigate /onboarding/category

ChooseCategoryPage
  → GET  /catalog/categories
  → POST /progress/categories { category_ids }
  → PATCH /users/me/onboarding-complete
  → navigate /units

UnitsPage
  → GET /users/me          (lấy current_level_id)
  → GET /catalog/units?level_id=&category_id=

UnitDetailPage
  → GET /catalog/units/:id
  → GET /progress/units/:id/progress
  → POST /progress/units/:id/progress { status: "in_progress" }
  → POST /progress/units/:id/progress { status: "completed" }
```

---

## Lưu ý

- **Token storage**: Zustand với `persist` lưu vào `localStorage`. Không dùng cookie vì API Gateway là REST, không cần same-site.
- **Token refresh**: Interceptor trong `client.ts` tự retry 1 lần khi nhận 401. Nếu refresh cũng fail → logout.
- **React Query cache**: `queryKey: ['me']` được cache và dùng lại ở nhiều component. Sau khi login/onboarding xong nên gọi `qc.invalidateQueries(['me'])` để force refetch.
- **OnboardingRoute**: Component này kiểm tra `onboarding_completed` từ API. Nếu user cố vào `/units` khi chưa onboarding → tự redirect về `/onboarding/level`.
