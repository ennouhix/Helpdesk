import { expect, test } from '@playwright/test'

const PASSWORD = 'Demo@2026!'

async function login(page: any, email: string) {
  await page.goto('/login')
  await page.getByPlaceholder('prenom.nom@entreprise.fr').fill(email)
  await page.getByPlaceholder('••••••••').fill(PASSWORD)
  await page.getByRole('button', { name: 'Se connecter' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}

test.describe('Helpdesk ITSM — parcours critiques', () => {
  test('connexion d\'un agent et tableau de bord', async ({ page }) => {
    await login(page, 'n1@helpdesk.local')
    await expect(page).toHaveURL(/\/$/)
    await expect(page.getByText('Respect des SLA', { exact: true })).toBeVisible()
    await expect(page.getByText('Tickets par catégorie', { exact: true })).toBeVisible()
  })

  test('création d\'un ticket puis prise en charge', async ({ page }) => {
    const title = `Test E2E ${Date.now()}`
    await login(page, 'n1@helpdesk.local')
    await page.goto('/tickets/nouveau')
    await page.getByPlaceholder('Ex. : Impossible de se connecter au VPN').fill(title)
    await page.locator('textarea').first().fill('Le VPN affiche une erreur d authentification depuis ce matin, bloquant.')
    await page.getByRole('button', { name: 'Créer le ticket' }).click()
    await expect(page).toHaveURL(/\/tickets\/\d+$/)
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    await expect(page.getByText('Politique SLA', { exact: true })).toBeVisible()
    const take = page.getByRole('button', { name: 'Prendre en charge' })
    if (await take.count()) {
      await take.click()
      await expect(page.getByText('En cours').first()).toBeVisible()
    }
  })

  test('portail demandeur : accès limité et assistant IA', async ({ page }) => {
    await login(page, 'alice@helpdesk.local')
    await expect(page).toHaveURL(/\/portail/)
    await expect(page.getByText('Assistant Helpdesk', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Comment déclarer un incident ?' }).click()
    await expect(page.getByText('Pour déclarer un incident')).toBeVisible()
    // le demandeur n'a pas accès aux pages d'administration : il est redirigé vers son portail
    await page.goto('/utilisateurs')
    await expect(page).toHaveURL(/\/portail/)
    await page.goto('/rapports')
    await expect(page).toHaveURL(/\/portail/)
  })
})
