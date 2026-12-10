<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import LinkCard from '@/components/LinkCard.vue'
import LinkFormDialog from '@/components/LinkFormDialog.vue'
import { useLinkStatus } from '@/composables/useLinkStatus'
import { useAuthStore } from '@/stores/auth'
import { useLinksStore } from '@/stores/links'
import type { Layout, Link } from '@/types'

const LAYOUT_STORAGE_KEY = 'commonlinks.layout'

const auth = useAuthStore()
const linksStore = useLinksStore()
const { checkAll, statusOf } = useLinkStatus()

const layout = ref<Layout>(localStorage.getItem(LAYOUT_STORAGE_KEY) === 'list' ? 'list' : 'board')
const search = ref('')
const formOpen = ref(false)
const formLink = ref<Link | null>(null)
const actionError = ref<string | null>(null)

const visibleLinks = computed(() => {
  const term = search.value.trim().toLowerCase()
  if (!term) return linksStore.links
  return linksStore.links.filter((link) =>
    [link.title, link.url, link.description, link.category]
      .filter((value): value is string => Boolean(value))
      .some((value) => value.toLowerCase().includes(term)),
  )
})

watch(layout, (value) => localStorage.setItem(LAYOUT_STORAGE_KEY, value))

// Check new or changed URLs whenever the list changes (cached ones return immediately).
watch(
  () => linksStore.links.map((link) => link.url),
  (urls) => void checkAll(urls),
  { immediate: true },
)

onMounted(() => linksStore.load())

function openForm(link: Link | null): void {
  formLink.value = link
  formOpen.value = true
}

async function confirmDelete(link: Link): Promise<void> {
  if (!window.confirm(`Link «${link.title}» wirklich löschen?`)) return
  actionError.value = null
  try {
    await linksStore.remove(link)
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : 'Löschen fehlgeschlagen'
  }
}

function recheck(): void {
  void checkAll(
    linksStore.links.map((link) => link.url),
    { force: true },
  )
}
</script>

<template>
  <main class="dashboard">
    <div class="toolbar">
      <input
        v-model="search"
        class="toolbar__search"
        type="search"
        placeholder="Suchen…"
        aria-label="Links durchsuchen"
      />

      <div class="toolbar__group" role="group" aria-label="Ansicht">
        <button
          type="button"
          class="button"
          :class="{ 'button--active': layout === 'board' }"
          :aria-pressed="layout === 'board'"
          @click="layout = 'board'"
        >
          Board
        </button>
        <button
          type="button"
          class="button"
          :class="{ 'button--active': layout === 'list' }"
          :aria-pressed="layout === 'list'"
          @click="layout = 'list'"
        >
          Liste
        </button>
      </div>

      <button type="button" class="button" title="Status aller Links neu prüfen" @click="recheck">
        Status prüfen
      </button>

      <button
        v-if="auth.isAdmin"
        type="button"
        class="button button--primary"
        @click="openForm(null)"
      >
        + Neuer Link
      </button>
    </div>

    <p v-if="actionError" class="error" role="alert">{{ actionError }}</p>
    <p v-if="linksStore.loadError" class="error" role="alert">{{ linksStore.loadError }}</p>
    <p v-else-if="linksStore.loading" class="hint">Lade Links…</p>
    <p v-else-if="linksStore.links.length === 0" class="hint">Noch keine Links vorhanden.</p>
    <p v-else-if="visibleLinks.length === 0" class="hint">Keine Treffer für «{{ search }}».</p>

    <section class="links" :class="`links--${layout}`" aria-label="Links">
      <LinkCard
        v-for="link in visibleLinks"
        :key="link.id"
        :link="link"
        :status="statusOf(link.url)"
        :layout="layout"
        :editable="auth.isAdmin"
        @edit="openForm"
        @delete="confirmDelete"
      />
    </section>

    <LinkFormDialog :open="formOpen" :link="formLink" @close="formOpen = false" />
  </main>
</template>

<style scoped>
.dashboard {
  max-width: 90rem;
  margin: 0 auto;
  padding: 1.5rem 2rem;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

.toolbar__search {
  flex: 1 1 16rem;
  max-width: 28rem;
}

.toolbar__group {
  display: flex;
}

.toolbar__group .button:first-child {
  border-radius: var(--radius) 0 0 var(--radius);
}

.toolbar__group .button:last-child {
  border-radius: 0 var(--radius) var(--radius) 0;
  margin-left: -1px;
}

.links--board {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(17rem, 1fr));
  gap: 1rem;
}

.links--list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

@media (max-width: 640px) {
  .dashboard {
    padding: 1rem;
  }
}
</style>
