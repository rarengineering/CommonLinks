import type { User } from '@/types'
import { apiFetch } from './client'

export function login(username: string, password: string): Promise<User> {
  return apiFetch<User>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function logout(): Promise<void> {
  return apiFetch<void>('/auth/logout', { method: 'POST' })
}

export function fetchCurrentUser(): Promise<User> {
  return apiFetch<User>('/auth/me')
}
