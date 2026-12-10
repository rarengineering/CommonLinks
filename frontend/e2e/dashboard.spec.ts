import { expect, test, type Page } from '@playwright/test'
import { E2E_ADMIN } from './fixtures'

async function login(page: Page): Promise<void> {
  await page.goto('/login')
  await page.getByLabel('Benutzername').fill(E2E_ADMIN.username)
  await page.getByLabel('Passwort').fill(E2E_ADMIN.password)
  await page.getByRole('button', { name: 'Anmelden' }).click()
  await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible()
}

test('visitors see the dashboard without admin controls', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('link', { name: 'Admin-Login' })).toBeVisible()
  await expect(page.getByRole('button', { name: '+ Neuer Link' })).toHaveCount(0)
})

test('login with a wrong password shows an error', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Benutzername').fill(E2E_ADMIN.username)
  await page.getByLabel('Passwort').fill('wrong-password')
  await page.getByRole('button', { name: 'Anmelden' }).click()

  await expect(page.getByRole('alert')).toHaveText('Benutzername oder Passwort falsch')
})

test('admin creates, edits and deletes a link', async ({ page }, testInfo) => {
  // Each project (desktop, mobile) shares the backend, so use unique data.
  const title = `E2E Wiki ${testInfo.project.name}`
  const host = `wiki-${testInfo.project.name}.intern.example`

  // The status check requests the link from the browser: answer it locally.
  await page.route(`https://${host}/**`, (route) => route.fulfill({ status: 200 }))

  await login(page)

  // Create
  await page.getByRole('button', { name: '+ Neuer Link' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Titel').fill(title)
  await dialog.getByLabel('URL').fill(`https://${host}/start`)
  await dialog.getByLabel('Kategorie').fill('Tools')
  await dialog.getByRole('button', { name: 'Speichern' }).click()

  const card = page.locator('article', { hasText: title })
  await expect(card).toBeVisible()
  await expect(card.getByRole('status')).toHaveText('Online')
  await expect(card.getByRole('link')).toHaveAttribute('href', `https://${host}/start`)

  // Layout switch is remembered
  await page.getByRole('button', { name: 'Liste' }).click()
  await expect(card).toHaveClass(/card--list/)
  await page.reload()
  await expect(page.locator('article', { hasText: title })).toHaveClass(/card--list/)

  // Edit
  await card.getByRole('button', { name: 'Bearbeiten' }).click()
  await dialog.getByLabel('Titel').fill(`${title} (neu)`)
  await dialog.getByRole('button', { name: 'Speichern' }).click()
  await expect(page.locator('article', { hasText: `${title} (neu)` })).toBeVisible()

  // Delete
  page.once('dialog', (confirmDialog) => confirmDialog.accept())
  await page
    .locator('article', { hasText: `${title} (neu)` })
    .getByRole('button', { name: 'Löschen' })
    .click()
  await expect(page.locator('article', { hasText: title })).toHaveCount(0)
})

test('logout hides admin controls again', async ({ page }) => {
  await login(page)

  await page.getByRole('button', { name: 'Abmelden' }).click()

  await expect(page.getByRole('link', { name: 'Admin-Login' })).toBeVisible()
  await expect(page.getByRole('button', { name: '+ Neuer Link' })).toHaveCount(0)
})
