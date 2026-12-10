import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from '@/App.vue'
import { router } from '@/router'
import { useAuthStore } from '@/stores/auth'
import '@/assets/main.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)

// Find out whether the auth cookie is still valid before showing admin controls.
// If the API is unreachable, start anyway: the dashboard shows its own error.
useAuthStore()
  .restoreSession()
  .catch(() => undefined)
  .finally(() => app.mount('#app'))
