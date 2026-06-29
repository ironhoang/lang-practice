import client from './client'

export interface Level {
  id: string
  code: string
  name: string
  description: string
  display_order: number
  unit_count: number
}

export interface Category {
  id: string
  slug: string
  name: string
  icon: string
  description: string
  unit_count: number
}

export interface Unit {
  id: string
  title: string
  display_order: number
}

export interface Example {
  id: string
  text: string
  display_order: number
  audio_url: string | null
}

export interface Phrase {
  id: string
  text: string
  translation: string
  display_order: number
  audio_url: string | null
  examples: Example[]
}

export interface UnitDetail extends Unit {
  phrases: Phrase[]
}

export const getLevels = () =>
  client.get<Level[]>('/catalog/levels')

export const getCategories = () =>
  client.get<Category[]>('/catalog/categories')

export const getUnits = (levelId: string, categoryId: string) =>
  client.get<Unit[]>(`/catalog/units?level_id=${levelId}&category_id=${categoryId}`)

export const getUnit = (id: string) =>
  client.get<UnitDetail>(`/catalog/units/${id}`)
