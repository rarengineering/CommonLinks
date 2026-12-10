<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function logout(): Promise<void> {
  await auth.logout()
  await router.push({ name: 'dashboard' })
}
</script>

<template>
  <header class="header">
    <RouterLink :to="{ name: 'dashboard' }" class="header__brand">CommonLinks</RouterLink>

    <nav class="header__nav">
      <template v-if="auth.user">
        <span class="header__user">Angemeldet als {{ auth.user.username }}</span>
        <button type="button" class="button" @click="logout">Abmelden</button>
      </template>
      <RouterLink v-else :to="{ name: 'login' }" class="button">Admin-Login</RouterLink>
    </nav>
  </header>
</template>

<style scoped>
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 2rem;
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.header__brand {
  font-weight: 700;
  font-size: 1.15rem;
  color: var(--color-text);
  text-decoration: none;
}

.header__nav {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.header__user {
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

@media (max-width: 640px) {
  .header {
    padding: 0.75rem 1rem;
  }

  .header__user {
    display: none;
  }
}
</style>
