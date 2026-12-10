<script setup lang="ts">
import { computed, reactive, ref, useTemplateRef, watch } from 'vue'
import { logoUrl } from '@/api/links'
import { LogoSaveError, useLinksStore } from '@/stores/links'
import type { Link } from '@/types'

const MAX_LOGO_BYTES = 512 * 1024

/** The link to edit, or null to create a new one. */
const props = defineProps<{ link: Link | null; open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const linksStore = useLinksStore()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')

// After a partial failure (link saved, logo not) we keep editing the saved link.
const editing = ref<Link | null>(null)
const form = reactive({ title: '', url: '', description: '', category: '' })
const logoFile = ref<File | null>(null)
const removeLogo = ref(false)
const saving = ref(false)
const errorMessage = ref<string | null>(null)

const heading = computed(() => (editing.value ? 'Link bearbeiten' : 'Neuer Link'))
const currentLogo = computed(() => (editing.value ? logoUrl(editing.value) : null))

watch(
  () => props.open,
  (open) => {
    if (open) {
      resetForm(props.link)
      dialog.value?.showModal()
    } else {
      dialog.value?.close()
    }
  },
)

function resetForm(link: Link | null): void {
  editing.value = link
  form.title = link?.title ?? ''
  form.url = link?.url ?? ''
  form.description = link?.description ?? ''
  form.category = link?.category ?? ''
  logoFile.value = null
  removeLogo.value = false
  errorMessage.value = null
}

function onLogoSelected(event: Event): void {
  const file = (event.target as HTMLInputElement).files?.[0] ?? null
  errorMessage.value = null
  if (file && file.size > MAX_LOGO_BYTES) {
    errorMessage.value = 'Logo darf höchstens 512 KB gross sein'
    logoFile.value = null
    return
  }
  logoFile.value = file
}

async function submit(): Promise<void> {
  saving.value = true
  errorMessage.value = null
  try {
    await linksStore.save(
      editing.value,
      {
        title: form.title,
        url: form.url,
        description: form.description || null,
        category: form.category || null,
      },
      { file: logoFile.value, remove: removeLogo.value },
    )
    emit('close')
  } catch (error) {
    if (error instanceof LogoSaveError) editing.value = error.link
    errorMessage.value = error instanceof Error ? error.message : 'Speichern fehlgeschlagen'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <dialog ref="dialog" class="dialog" aria-labelledby="link-form-heading" @close="emit('close')">
    <form class="form" @submit.prevent="submit">
      <h2 id="link-form-heading">{{ heading }}</h2>

      <label class="field">
        <span>Titel *</span>
        <input v-model="form.title" name="title" required maxlength="100" autocomplete="off" />
      </label>

      <label class="field">
        <span>URL *</span>
        <input
          v-model="form.url"
          name="url"
          type="url"
          required
          maxlength="2048"
          placeholder="https://"
          pattern="https?://.+"
          title="URL muss mit http:// oder https:// beginnen"
        />
      </label>

      <label class="field">
        <span>Beschreibung</span>
        <input v-model="form.description" name="description" maxlength="300" />
      </label>

      <label class="field">
        <span>Kategorie</span>
        <input v-model="form.category" name="category" maxlength="50" />
      </label>

      <div class="field">
        <span>Logo (PNG oder SVG, max. 512 KB)</span>
        <div class="logo-row">
          <img v-if="currentLogo && !removeLogo" :src="currentLogo" alt="Aktuelles Logo" />
          <input
            name="logo"
            type="file"
            accept="image/png,image/svg+xml"
            @change="onLogoSelected"
          />
        </div>
        <label v-if="currentLogo" class="checkbox">
          <input v-model="removeLogo" type="checkbox" :disabled="logoFile !== null" />
          Logo entfernen
        </label>
      </div>

      <p v-if="errorMessage" class="error" role="alert">{{ errorMessage }}</p>

      <div class="form__actions">
        <button type="button" class="button" @click="emit('close')">Abbrechen</button>
        <button type="submit" class="button button--primary" :disabled="saving">
          {{ saving ? 'Speichere…' : 'Speichern' }}
        </button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
.dialog {
  width: min(32rem, calc(100vw - 2rem));
  padding: 0;
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--color-surface);
  color: var(--color-text);
  box-shadow: var(--shadow);
}

.dialog::backdrop {
  background: rgb(0 0 0 / 0.4);
}

.form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.5rem;
}

.form h2 {
  margin: 0;
  font-size: 1.2rem;
}

.logo-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.logo-row img {
  width: 2.5rem;
  height: 2.5rem;
  object-fit: contain;
}

.checkbox {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.875rem;
}

.form__actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
}
</style>
