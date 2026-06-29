import client from './client'

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export const login = (email: string, password: string) =>
  client.post<LoginResponse>('/auth/login', { email, password })

export const register = (email: string, username: string, password: string) =>
  client.post('/auth/register', { email, username, password })
