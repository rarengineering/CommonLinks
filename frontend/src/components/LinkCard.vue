<script setup lang="ts">
import { computed } from 'vue'
import { logoUrl } from '@/api/links'
import StatusBadge from '@/components/StatusBadge.vue'
import type { Layout, Link, LinkStatus } from '@/types'

const props = defineProps<{
  link: Link
  status: LinkStatus
  layout: Layout
  editable: boolean
}>()

const emit = defineEmits<{ edit: [link: Link]; delete: [link: Link] }>()

const logo = computed(() => logoUrl(props.link))
const initial = computed(() => props.link.title.charAt(0).toUpperCase())

// The backend only accepts http(s), but never render anything else as a link.
const safeHref = computed(() => (/^https?:\/\//i.test(props.link.url) ? props.link.url : undefined))
</script>

<template>
  <article class="card" :class="`card--${layout}`" :data-testid="`link-card-${link.id}`">
    <a class="card__link" :href="safeHref" target="_blank" rel="noopener noreferrer">
      <img v-if="logo" class="card__logo" :src="logo" alt="" loading="lazy" />
      <span v-else class="card__logo card__logo--placeholder" aria-hidden="true">{{
        initial
      }}</span>

      <span class="card__text">
        <span class="card__title">{{ link.title }}</span>
        <span v-if="link.description" class="card__description">{{ link.description }}</span>
        <span class="card__url">{{ link.url }}</span>
      </span>
    </a>

    <footer class="card__footer">
      <StatusBadge :status="status" />
      <span v-if="link.category" class="card__category">{{ link.category }}</span>
      <span v-if="editable" class="card__actions">
        <button type="button" class="button button--small" @click="emit('edit', link)">
          Bearbeiten
        </button>
        <button
          type="button"
          class="button button--small button--danger"
          @click="emit('delete', link)"
        >
          Löschen
        </button>
      </span>
    </footer>
  </article>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  transition:
    border-color 0.15s,
    box-shadow 0.15s;
}

.card:hover {
  border-color: var(--color-accent);
  box-shadow: var(--shadow);
}

.card__link {
  display: flex;
  gap: 0.9rem;
  padding: 1rem;
  color: inherit;
  text-decoration: none;
  flex: 1;
  min-width: 0;
}

.card__logo {
  flex: none;
  width: 3rem;
  height: 3rem;
  object-fit: contain;
  border-radius: calc(var(--radius) / 2);
}

.card__logo--placeholder {
  display: grid;
  place-items: center;
  background: var(--color-accent-soft);
  color: var(--color-accent);
  font-weight: 700;
  font-size: 1.25rem;
}

.card__text {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.card__title {
  font-weight: 600;
}

.card__description {
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

.card__url {
  font-size: 0.75rem;
  color: var(--color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card__footer {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 1rem;
  border-top: 1px solid var(--color-border);
}

.card__category {
  font-size: 0.75rem;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  background: var(--color-accent-soft);
  color: var(--color-accent);
}

.card__actions {
  display: flex;
  gap: 0.4rem;
  margin-left: auto;
}

/* List layout: one row per link */
.card--list {
  flex-direction: row;
  align-items: center;
}

.card--list .card__link {
  padding: 0.6rem 1rem;
  align-items: center;
}

.card--list .card__logo {
  width: 2rem;
  height: 2rem;
}

.card--list .card__footer {
  border-top: none;
  flex: none;
}

@media (max-width: 640px) {
  .card--list {
    flex-direction: column;
    align-items: stretch;
  }

  .card--list .card__footer {
    border-top: 1px solid var(--color-border);
  }
}
</style>
