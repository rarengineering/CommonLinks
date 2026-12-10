import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import * as authApi from '@/api/auth'
import { ApiError } from '@/api/client'
import type { User } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const isAdmin = computed(() => user.value !== null)

  /** Ask the server whether the auth cookie is still valid (called once on app start). */
  async function restoreSession(): Promise<void> {
    try {
      user.value = await authApi.fetchCurrentUser()
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) throw error
      user.value = null
    }
  }

  async function login(username: string, password: string): Promise<void> {
    user.value = await authApi.login(username, password)
  }

  async function logout(): Promise<void> {
    await authApi.logout()
    user.value = null
  }

  /** Called when the API answers 401, e.g. after the token expired. */
  function sessionExpired(): void {
    user.value = null
  }

  return { user, isAdmin, restoreSession, login, logout, sessionExpired }
})
