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
  test('filtres du dashboard (période, équipe, agent, priorité)', async ({ page }) => {
    await login(page, 'manager@helpdesk.local')
    await expect(page.getByText('Respect des SLA', { exact: true })).toBeVisible()
    const agentSelect = page.locator('select:has(option:text("Tous les agents"))')
    await expect(agentSelect).toBeVisible()
    const reqPromise = page.waitForRequest((r) => r.url().includes('/reports/dashboard/') && r.url().includes('agent='))
    await agentSelect.selectOption({ index: 1 })
    const req = await reqPromise
    expect(req.url()).toContain('agent=')
    const periodReq = page.waitForRequest((r) => r.url().includes('/reports/dashboard/') && r.url().includes('period=7d'))
    await page.getByRole('button', { name: '7 jours' }).click()
    await periodReq
    await expect(page.getByText('Tickets par catégorie', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Réinitialiser' }).click()
    await expect(page.getByText('Respect des SLA', { exact: true })).toBeVisible()
  })

  test('administration : utilisateurs, SLA et audit accessibles aux profils autorisés', async ({ page }) => {
    await login(page, 'admin@helpdesk.local')
    await page.goto('/utilisateurs')
    await expect(page.getByRole('heading', { name: 'Gestion des utilisateurs' })).toBeVisible()
    await expect(page.getByText('admin@helpdesk.local').first()).toBeVisible()
    await page.goto('/sla')
    await expect(page.getByRole('button', { name: 'Politiques SLA' })).toBeVisible()
    await page.goto('/administration')
    await expect(page.getByRole('heading', { name: 'Administration & audit' })).toBeVisible()
    await page.goto('/equipes')
    await expect(page.getByRole('heading', { name: 'Équipes de support' })).toBeVisible()
  })

  test('auditeur en lecture seule : pas de création ni de prise en charge', async ({ page }) => {
    await login(page, 'auditeur@helpdesk.local')
    await expect(page).toHaveURL(/\/$/)
    await page.goto('/tickets')
    await expect(page.getByRole('heading', { name: 'Tous les tickets' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Nouveau ticket' })).toHaveCount(0)
    const firstRow = page.locator('tbody tr').first()
    if (await firstRow.count()) {
      await firstRow.click()
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.getByRole('button', { name: 'Affecter' })).toHaveCount(0)
    }
  })

  test('responsive mobile : navigation et absence de débordement horizontal', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await login(page, 'n1@helpdesk.local')
    await expect(page.getByText('Respect des SLA', { exact: true })).toBeVisible()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow).toBeLessThanOrEqual(2)
    await page.getByRole('button', { name: 'Ouvrir le menu' }).click()
    await page.getByRole('link', { name: 'Tous les tickets' }).click()
    await expect(page).toHaveURL(/\/tickets/)
    await expect(page.getByRole('heading', { name: 'Tous les tickets' })).toBeVisible()
  })
  test('catalogue de services : création et demande depuis le portail', async ({ page }) => {
    const stamp = Date.now()
    const catName = `Catégorie E2E ${stamp}`
    const svcName = `Service E2E ${stamp}`
    await login(page, 'manager@helpdesk.local')
    await page.goto('/catalogue')
    await expect(page.getByRole('heading', { name: 'Catalogue de services' })).toBeVisible()
    await page.getByRole('button', { name: 'Nouvelle catégorie' }).first().click()
    await page.getByPlaceholder('Ex. : Accès & comptes').fill(catName)
    await page.getByRole('button', { name: 'Enregistrer', exact: true }).click()
    await expect(page.getByText(catName)).toBeVisible()
    await page.getByRole('button', { name: 'Nouveau service' }).click()
    await page.getByPlaceholder("Ex. : Demande d'accès VPN").fill(svcName)
    await page.getByPlaceholder('Ce que couvre le service, à qui il s\'adresse…').fill('Service créé par le test E2E')
    await page.getByRole('button', { name: 'Ajouter un champ' }).click()
    await page.getByPlaceholder('Ex. : Nom du logiciel').fill('Logiciel')
    await page.getByRole('button', { name: 'Enregistrer le service' }).click()
    await expect(page.getByText(svcName).first()).toBeVisible()

    await page.evaluate(() => localStorage.clear())
    await page.goto('/login')
    await login(page, 'alice@helpdesk.local')
    await expect(page.getByRole('heading', { name: 'Catalogue de services' })).toBeVisible()
    await page.getByRole('button', { name: new RegExp(svcName) }).click()
    await page.getByPlaceholder('Décrivez votre besoin précis…').fill('Demande E2E via catalogue')
    await page.getByLabel('Logiciel').fill('VPN')
    await page.getByRole('button', { name: 'Envoyer la demande' }).click()
    await expect(page.getByText('Demande E2E via catalogue')).toBeVisible()
  })
  test('parc informatique : CMDB, dépendance, impact et cycle de vie', async ({ page }) => {
    const stamp = Date.now()
    const serverName = `Serveur E2E ${stamp}`
    const appName = `Application E2E ${stamp}`
    await login(page, 'manager@helpdesk.local')
    await page.goto('/actifs')
    await expect(page.getByRole('heading', { name: 'Parc informatique' })).toBeVisible()

    await page.getByRole('button', { name: 'Nouvel actif' }).click()
    await page.getByPlaceholder('Ex. : PC portable Dell Latitude').fill(serverName)
    await page.getByLabel('Type').selectOption('server')
    await page.getByLabel('N° de série').fill(`SRV-${stamp}`)
    await page.getByLabel('Criticité').selectOption('critical')
    await page.getByRole('button', { name: 'Enregistrer' }).click()
    await expect(page.getByText(serverName).first()).toBeVisible()

    await page.getByRole('button', { name: 'Nouvel actif' }).click()
    await page.getByPlaceholder('Ex. : PC portable Dell Latitude').fill(appName)
    await page.getByLabel('Type').selectOption('software')
    await page.getByLabel('N° de série').fill(`APP-${stamp}`)
    await page.getByRole('button', { name: 'Enregistrer' }).click()
    await expect(page.getByText(appName).first()).toBeVisible()

    await page.getByText(appName).first().click()
    await expect(page.getByRole('heading', { name: new RegExp(appName) })).toBeVisible()
    const target = page.getByLabel('Actif cible')
    const option = target.locator('option', { hasText: serverName })
    await expect(option).toHaveCount(1)
    await target.selectOption(await option.getAttribute('value') || '')
    await page.getByRole('button', { name: 'Relier' }).click()
    await expect(page.getByText(new RegExp(`dépend de.*${serverName}`))).toBeVisible()

    await page.getByRole('button', { name: "Analyser l'impact" }).click()
    await expect(page.getByText(/Impact si AST-/)).toBeVisible()

    await page.getByRole('button', { name: 'Mettre en maintenance' }).click()
    await page.getByPlaceholder("Motif du changement d'état…").fill('Maintenance préventive E2E')
    await page.getByRole('button', { name: 'Confirmer' }).click()
    await expect(page.getByText(/Maintenance préventive E2E/)).toBeVisible()
    await expect(page.getByText(/État : En stock → En maintenance/)).toBeVisible()
    await page.keyboard.press('Escape')
    await page.keyboard.press('Escape')
  })

  test('email entrant : création de ticket et journal dans les paramètres', async ({ page, request }) => {
    const stamp = Date.now()
    const subject = `Incident E2E email ${stamp}`
    const loginRes = await request.post('/api/v1/auth/login/', {
      data: { email: 'manager@helpdesk.local', password: PASSWORD },
    })
    expect(loginRes.ok()).toBeTruthy()
    const { access } = await loginRes.json()
    const cfgRes = await request.get('/api/v1/inbound/config/', { headers: { Authorization: `Bearer ${access}` } })
    expect(cfgRes.ok()).toBeTruthy()
    const cfg = await cfgRes.json()
    const hook = await request.post('/api/v1/inbound/email/', {
      headers: { 'X-Inbound-Token': cfg.webhook_token },
      data: {
        from_email: 'alice@helpdesk.local',
        from_name: 'Alice Martin',
        subject,
        body: 'Le VPN ne fonctionne plus depuis la mise à jour de ce matin.',
        message_id: `<e2e-${stamp}@helpdesk.local>`,
      },
    })
    expect(hook.status()).toBe(201)
    const hookData = await hook.json()
    expect(hookData.action).toBe('ticket_created')
    const ticketNumber = hookData.ticket_number

    await login(page, 'manager@helpdesk.local')
    await page.goto('/parametres')
    await page.getByRole('button', { name: 'Email entrant' }).click()
    await expect(page.getByText('Réception des emails')).toBeVisible()
    await expect(page.getByText(cfg.address).first()).toBeVisible()
    await expect(page.getByText(subject).first()).toBeVisible()
    const ticketLink = page.getByRole('link', { name: ticketNumber })
    await expect(ticketLink).toBeVisible()
    await ticketLink.click()
    await expect(page.getByRole('heading', { name: subject })).toBeVisible()
    await expect(page.getByText('Le VPN ne fonctionne plus depuis la mise à jour de ce matin.').first()).toBeVisible()
  })
})

