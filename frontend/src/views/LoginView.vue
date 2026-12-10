<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const username = ref('')
const password = ref('')
const submitting = ref(false)
const errorMessage = ref<string | null>(null)

async function submit(): Promise<void> {
  submitting.value = true
  errorMessage.value = null
  try {
    await auth.login(username.value, password.value)
    await router.push({ name: 'dashboard' })
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : 'Anmeldung fehlgeschlagen'
  } finally {
    password.value = ''
    submitting.value = false
  }
}
</script>

<template>
  <main class="login">
    <form class="login__form" @submit.prevent="submit">
      <h1>Admin-Login</h1>

      <label class="field">
        <span>Benutzername</span>
        <input v-model="username" name="username" autocomplete="username" required autofocus />
      </label>

      <label class="field">
        <span>Passwort</span>
        <input
          v-model="password"
          name="password"
          type="password"
          autocomplete="current-password"
          required
        />
      </label>

      <p v-if="errorMessage" class="error" role="alert">{{ errorMessage }}</p>

      <button type="submit" class="button button--primary" :disabled="submitting">
        {{ submitting ? 'Anmelden…' : 'Anmelden' }}
      </button>
    </form>
  </main>
</template>

<style scoped>
.login {
  display: grid;
  place-items: start center;
  padding: 4rem 1rem;
}

.login__form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  width: min(22rem, 100%);
  padding: 2rem;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.login__form h1 {
  margin: 0;
  font-size: 1.3rem;
}
</style>
