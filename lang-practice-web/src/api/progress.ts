import client from './client'

export type UnitStatus = 'not_started' | 'in_progress' | 'completed'

export interface UnitProgress {
  status: UnitStatus
  started_at: string | null
  completed_at: string | null
}

export const chooseCategories = (categoryIds: string[]) =>
  client.post('/progress/categories', { category_ids: categoryIds })

export const getUnitProgress = (unitId: string) =>
  client.get<UnitProgress>(`/progress/units/${unitId}/progress`)

export const updateUnitProgress = (unitId: string, status: UnitStatus) =>
  client.post<UnitProgress>(`/progress/units/${unitId}/progress`, { status })
