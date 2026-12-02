// Captura screenshots reais da aplicação em execução (API + frontend locais).
// Uso: node scripts/screenshots.mjs [baseUrl]   (padrão http://localhost:5173)
// Requer o workspace de demonstração criado por backend/scripts/seed_demo.py.
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright-core'

const BASE = process.argv[2] ?? 'http://localhost:5173'
const OUT = path.resolve(import.meta.dirname, '../../docs/assets/screenshots')
const EMAIL = 'demo@example.com'
const PASSWORD = 'Demo-research-2026' // credencial local criada pelo seed de demonstração
mkdirSync(OUT, { recursive: true })
let DEMO_ORG = ''

const MEMO = `MERIDIAN FOODS CORP. - BOARD MEMO ON PRICING (FICTIONAL TEST DOCUMENT)

PRICING REVIEW

Management proposes a further list price increase of 3% on breakfast cereals from March 2025, after the 6% increase applied in fiscal 2024.

VOLUME RISK

Retail partners have warned that another increase could reduce promotional support. Management estimates a volume decline of 1% to 2% if competitors do not follow.
`

// Começa de um histórico limpo: arquiva as conversas de execuções anteriores do usuário demo.
{
  const login = await fetch(`${BASE}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, password: PASSWORD }),
  })
  const { access_token: token } = await login.json()
  const me = await (await fetch(`${BASE}/api/v1/auth/me`, { headers: { Authorization: `Bearer ${token}` } })).json()
  DEMO_ORG = me.memberships.find((m) => m.organization.name === 'Equity Research Desk').organization.id
  const headers = { Authorization: `Bearer ${token}`, 'X-Organization-ID': DEMO_ORG }
  const convs = await (await fetch(`${BASE}/api/v1/conversations`, { headers })).json()
  for (const c of convs) await fetch(`${BASE}/api/v1/conversations/${c.id}`, { method: 'DELETE', headers })
  // Remove o memorando de execuções anteriores para refazer as capturas de upload.
  const docs = await (await fetch(`${BASE}/api/v1/documents?page_size=100`, { headers })).json()
  for (const d of docs.items ?? docs) {
    if (d.title === 'Meridian Foods board memo on pricing') await fetch(`${BASE}/api/v1/documents/${d.id}`, { method: 'DELETE', headers })
  }
}

const browser = await chromium.launch({ channel: 'chrome', headless: true })

async function session(theme, viewport, withTour = false, locale = 'en-US') {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, colorScheme: theme, locale })
  await ctx.addInitScript(([t, org, tour]) => {
    localStorage.setItem('finsight.theme', t)
    localStorage.setItem('finsight.org', org)
    if (tour) localStorage.setItem('finsight.tour.v1', 'done')
  }, [theme, DEMO_ORG, !withTour])
  const page = await ctx.newPage()
  await page.goto(BASE)
  await page.locator('#email').fill(EMAIL)
  await page.locator('#password').fill(PASSWORD)
  await page.locator('button[type=submit]').click()
  await page.locator('h1').first().waitFor()
  return { ctx, page }
}

// Navegação pelo roteador do app (sem recarregar a página nem renovar a sessão).
async function go(page, pathname) {
  await page.evaluate((p) => {
    history.pushState({}, '', p)
    dispatchEvent(new PopStateEvent('popstate'))
  }, pathname)
}

async function shot(page, name) {
  await page.waitForTimeout(500)
  await page.screenshot({ path: path.join(OUT, `${name}.png`) })
  console.log('saved', name)
}

const { ctx, page } = await session('light', { width: 1440, height: 900 })

// Login (nova página sem sessão)
const anon = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: 'en-US' })
await anon.goto(BASE)
await anon.getByLabel('Email').waitFor()
await anon.screenshot({ path: path.join(OUT, '00-sign-in.png') })
await anon.close()


await go(page, '/documents')
await page.getByRole('heading', { name: 'Documents' }).waitFor()
await page.locator('tbody tr').first().waitFor()
await shot(page, '02-document-library')

// Upload real de um arquivo TXT (empresa fictícia) e o estado de processamento.
// Idempotente: se o memorando já foi enviado numa execução anterior, pula esta etapa.
if (!(await page.getByRole('link', { name: 'Meridian Foods board memo on pricing' }).count())) {
  await page.getByRole('button', { name: 'Upload report' }).first().click()
  await page.locator('input[type=file]').setInputFiles({
    name: 'meridian_board_memo_pricing.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from(MEMO),
  })
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Title').fill('Meridian Foods board memo on pricing')
  await dialog.getByLabel('Company').fill('Meridian Foods Corp.')
  await shot(page, '03-document-upload')
  await dialog.getByRole('button', { name: 'Upload and index' }).click()
  await page.getByRole('link', { name: 'Meridian Foods board memo on pricing' }).waitFor()
  await page.screenshot({ path: path.join(OUT, '04-document-processing.png') })
  console.log('saved 04-document-processing')
}
await page.locator('tbody').getByText(/^(Processing|Queued)$/).first().waitFor({ state: 'detached', timeout: 120000 })

// Pesquisa
await go(page, '/research')
await page.getByRole('heading', { name: 'Ask your reports' }).waitFor()
await page.waitForTimeout(800)
await shot(page, '05-research-workspace')

const ask = async (q) => {
  // Espera o selo de ancoragem da NOVA resposta (o número de selos aumenta em um).
  const pills = page.locator('article footer').getByText(/^(Grounded|Partly verified|Not in documents|Unverified)$/)
  const before = await pills.count()
  await page.getByRole('textbox', { name: 'Question' }).fill(q)
  await page.getByRole('textbox', { name: 'Question' }).press('Enter')
  await page.waitForFunction(
    ([n]) =>
      [...document.querySelectorAll('article footer span')].filter((s) =>
        /^(Grounded|Partly verified|Not in documents|Unverified)$/.test(s.textContent ?? ''),
      ).length > n,
    [before],
    { timeout: 120000 },
  )
  await page.waitForTimeout(1500)
}
await ask("What were the main reasons for Northwind's revenue decline in 2024?")
await shot(page, '06-question-and-answer')

await page.getByRole('button', { name: 'Show source S1' }).last().click()
await page.getByRole('button', { name: 'Show retrieval trace' }).click()
await page.locator('aside[aria-label=Evidence] table').waitFor()
await shot(page, '07-citation-and-retrieval-trace')

await ask('What was the revenue of Northwind in 2019?')
await shot(page, '08-unanswerable-question')

// Visualizador com o trecho citado destacado
const openPage = page.getByRole('link', { name: 'Open page' }).first()
await go(page, '/research')
await page.getByRole('link', { name: /main reasons/ }).first().click()
await page.getByRole('button', { name: 'Show source S1' }).first().click()
await openPage.click()
await page.locator('.react-pdf__Page__textContent mark').first().waitFor({ timeout: 30000 })
await shot(page, '09-pdf-viewer-cited-excerpt')

// Comparação
await go(page, '/compare')
await page.getByRole('heading', { name: 'Compare reports' }).waitFor()
for (const t of ['Northwind Analytics Inc. Annual Report 2023', 'Northwind Analytics Inc. Annual Report 2024']) {
  await page.getByLabel(t).check()
}
await page.getByRole('button', { name: 'Compare', exact: true }).click()
await page.getByRole('heading', { name: 'Extracted figures' }).waitFor()
await shot(page, '10-financial-comparison')

await go(page, '/evaluation')
await page.getByRole('heading', { name: 'Retrieval metrics' }).waitFor()
await shot(page, '11-evaluation-dashboard')

await go(page, '/')
await page.getByRole('heading', { name: 'Overview' }).waitFor()
await page.getByRole('link', { name: /main reasons/ }).waitFor()
await shot(page, '01-dashboard')

await go(page, '/settings')
await page.getByRole('heading', { name: 'Language model' }).waitFor()
await shot(page, '12-settings')
await ctx.close()

// Tema escuro
{
  const { ctx: dctx, page: dpage } = await session('dark', { width: 1440, height: 900 })
  await go(dpage, '/research')
  await dpage.getByRole('link', { name: /main reasons/ }).first().click()
  await dpage.getByRole('button', { name: 'Show source S1' }).first().click()
  await dpage.waitForTimeout(800)
  await dpage.screenshot({ path: path.join(OUT, '13-research-dark.png') })
  console.log('saved 13-research-dark')
  await dctx.close()
}

// Celular
{
  const { ctx: mctx, page: mpage } = await session('light', { width: 390, height: 844 })
  await mpage.screenshot({ path: path.join(OUT, '14-mobile-overview.png') })
  await go(mpage, '/research')
  await mpage.getByRole('link', { name: /main reasons/ }).first().waitFor().catch(() => undefined)
  await go(mpage, '/documents')
  await mpage.locator('tbody tr').first().waitFor()
  await mpage.screenshot({ path: path.join(OUT, '15-mobile-documents.png') })
  console.log('saved mobile')
  await mctx.close()
}

// Tour guiado (primeira visita) e menu de organizações
{
  const { ctx: tctx, page: tpage } = await session('light', { width: 1440, height: 900 }, true)
  await tpage.getByRole('dialog').waitFor({ timeout: 10000 })
  await tpage.waitForTimeout(700)
  await tpage.screenshot({ path: path.join(OUT, '16-guided-tour-welcome.png') })
  await tpage.keyboard.press('ArrowRight')
  await tpage.keyboard.press('ArrowRight')
  await tpage.waitForTimeout(700)
  await tpage.screenshot({ path: path.join(OUT, '17-guided-tour-spotlight.png') })
  console.log('saved tour')
  await tpage.keyboard.press('Escape')
  await tpage.getByRole('button', { name: 'Organization' }).click()
  await tpage.waitForTimeout(400)
  await tpage.screenshot({ path: path.join(OUT, '18-organization-menu.png') })
  console.log('saved org menu')
  await tctx.close()
}

// Checklist de início, provedores de IA e interface em português
{
  const { ctx: c2, page: p2 } = await session('light', { width: 1440, height: 900 }, true)
  await p2.getByRole('dialog').waitFor({ timeout: 10000 })
  await p2.keyboard.press('Escape')
  await p2.evaluate(() => localStorage.removeItem('finsight.tour.v1')) // o checklist volta a mostrar "ver como funciona"
  await go(p2, '/documents')
  await p2.locator('tbody tr').first().waitFor()
  await go(p2, '/')
  await p2.getByRole('heading', { name: 'Get started in three steps' }).waitFor()
  await p2.waitForTimeout(500)
  await p2.screenshot({ path: path.join(OUT, '19-getting-started-checklist.png') })
  await go(p2, '/settings')
  await p2.getByRole('heading', { name: 'Language model' }).waitFor()
  await p2.getByRole('radio', { name: /Google Gemini/ }).click()
  await p2.waitForTimeout(500)
  await p2.screenshot({ path: path.join(OUT, '20-settings-providers.png') })
  console.log('saved checklist + providers')
  await c2.close()
  const { ctx: c3, page: p3 } = await session('light', { width: 1440, height: 900 }, false, 'pt-BR')
  await p3.waitForTimeout(800)
  await p3.screenshot({ path: path.join(OUT, '21-overview-portuguese.png') })
  console.log('saved portuguese')
  await c3.close()
}

await browser.close()
