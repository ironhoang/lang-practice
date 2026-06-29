import { Navigate, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getMe } from '../api/users'

export function OnboardingRoute() {
  const { data, isLoading } = useQuery({
    queryKey: ['me'],
    queryFn: () => getMe().then((r) => r.data),
  })

  if (isLoading) return null
  if (!data?.onboarding_completed) return <Navigate to="/onboarding/level" replace />
  return <Outlet />
}
