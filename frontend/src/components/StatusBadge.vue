<script setup lang="ts">
import { computed } from 'vue'
import type { LinkStatus } from '@/types'

const props = defineProps<{ status: LinkStatus }>()

const LABELS: Record<LinkStatus, { text: string; hint: string }> = {
  checking: { text: 'Prüfe…', hint: 'Erreichbarkeit wird geprüft' },
  online: { text: 'Online', hint: 'Server antwortet' },
  offline: { text: 'Offline', hint: 'Keine Antwort innerhalb von 5 Sekunden' },
  unknown: { text: 'Unbekannt', hint: 'Nicht prüfbar (z. B. http-Link auf https-Seite)' },
}

const label = computed(() => LABELS[props.status])
</script>

<template>
  <span class="status" :class="`status--${status}`" :title="label.hint" role="status">
    <span class="status__dot" aria-hidden="true" />
    {{ label.text }}
  </span>
</template>

<style scoped>
.status {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  color: var(--color-text-muted);
  white-space: nowrap;
}

.status__dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: var(--color-status-unknown);
}

.status--online .status__dot {
  background: var(--color-status-online);
}

.status--offline .status__dot {
  background: var(--color-status-offline);
}

.status--checking .status__dot {
  background: var(--color-status-checking);
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  50% {
    opacity: 0.3;
  }
}
</style>
