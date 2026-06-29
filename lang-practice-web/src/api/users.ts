import client from './client'

export interface Profile {
  user_id: string
  username: string
  display_name: string
  current_level_id: string | null
  onboarding_completed: boolean
}

export const getMe = () =>
  client.get<Profile>('/users/me')

export const updateLevel = (levelId: string) =>
  client.patch('/users/me/level', { level_id: levelId })

export const completeOnboarding = () =>
  client.patch('/users/me/onboarding-complete')
