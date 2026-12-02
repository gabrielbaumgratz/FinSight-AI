// Grava o passo a passo da demonstração contra o app em execução (Chrome instalado, 1440x900).
// Saída: docs/demo/build/walkthrough.webm + scenes.json (início de cada cena em segundos).
import { mkdirSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright-core'

const BASE = process.argv[2] ?? 'http://localhost:5173'
const BUILD = path.resolve(import.meta.dirname, '../../docs/demo/build')
const EMAIL = 'demo@example.com'
const PASSWORD = 'Demo-research-2026' // credencial local criada pelo seed de demonstração
rmSync(BUILD, { recursive: true, force: true })
mkdirSync(BUILD, { recursive: true })

const MEMO = `MERIDIAN FOODS CORP. - TREASURY NOTE (FICTIONAL TEST DOCUMENT)

FUNDING PLAN

The treasury team plans to refinance the revolving credit facility in the first half of 2025 and keep total debt below USD 220,000 thousand.
`

let DEMO_ORG = ''
// Arquiva conversas antigas e remove o memorando de gravações anteriores, para a tela começar limpa.
async function api(pathname, init = {}, token, org) {
  const headers = { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(org ? { 'X-Organization-ID': org } : {}) }
  return fetch(`${BASE}/api/v1${pathname}`, { ...init, headers })
}
{
  const { access_token: t } = await (await api('/auth/login', { method: 'POST', body: JSON.stringify({ email: EMAIL, password: PASSWORD }) })).json()
  const me = await (await api('/auth/me', {}, t)).json()
  const org = me.memberships.find((m) => m.organization.name === 'Equity Research Desk').organization.id
  DEMO_ORG = org
  for (const c of await (await api('/conversations', {}, t, org)).json()) await api(`/conversations/${c.id}`, { method: 'DELETE' }, t, org)
  // Aquece os modelos locais (embedding + cross-encoder) no processo da API antes de gravar.
  await (await api('/retrieval/search', { method: 'POST', body: JSON.stringify({ query: 'revenue decline reasons' }) }, t, org)).text()
  const docs = await (await api('/documents?q=treasury', {}, t, org)).json()
  for (const d of docs.items) await api(`/documents/${d.id}`, { method: 'DELETE' }, t, org)
}

const browser = await chromium.launch({ channel: 'chrome', headless: true })
const ctx = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  colorScheme: 'light',
  locale: 'en-US',
  recordVideo: { dir: BUILD, size: { width: 1440, height: 900 } },
})
await ctx.addInitScript((org) => {
  localStorage.setItem('finsight.theme', 'light')
  localStorage.setItem('finsight.org', org)
  localStorage.setItem('finsight.tour.v1', 'done')
}, DEMO_ORG)
const page = await ctx.newPage()
const t0 = Date.now()
const scenes = []
const scene = (id) => scenes.push({ id, start: (Date.now() - t0) / 1000 })
const pause = (s) => page.waitForTimeout(s * 1000)
const go = (p) => page.evaluate((x) => { history.pushState({}, '', x); dispatchEvent(new PopStateEvent('popstate')) }, p)
const slowType = async (locator, text) => {
  await locator.click()
  await locator.pressSequentially(text, { delay: 35 })
}

// Login fora do vídeo final (cortado na montagem): começa a contar depois.
await page.goto(BASE)
await page.getByLabel('Email').fill(EMAIL)
await page.getByLabel('Password').fill(PASSWORD)
await page.getByRole('button', { name: 'Sign in' }).click()
await page.getByRole('heading', { name: 'Overview' }).waitFor()
await pause(1)
const trimStart = (Date.now() - t0) / 1000

scene('overview')
await pause(10)
await page.getByRole('link', { name: 'Documents' }).first().click()
await page.locator('tbody tr').first().waitFor()
await pause(16)

scene('upload')
await page.getByRole('button', { name: 'Upload report' }).first().click()
const dialog = page.getByRole('dialog')
await page.locator('input[type=file]').setInputFiles({ name: 'meridian_treasury_note.txt', mimeType: 'text/plain', buffer: Buffer.from(MEMO) })
await slowType(dialog.getByLabel('Title'), 'Meridian Foods treasury note')
await slowType(dialog.getByLabel('Company'), 'Meridian Foods Corp.')
await pause(2)
await dialog.getByRole('button', { name: 'Upload and index' }).click()
await page.getByRole('link', { name: 'Meridian Foods treasury note' }).waitFor()
await pause(3)
await page.locator('tbody').getByText(/^(Processing|Queued)$/).first().waitFor({ state: 'detached', timeout: 120000 })
await pause(8)

scene('research')
await page.getByRole('link', { name: 'Research' }).first().click()
await page.getByRole('heading', { name: 'Ask your reports' }).waitFor()
await pause(3)
await slowType(page.getByRole('textbox', { name: 'Question' }), "What were the main reasons for Northwind's revenue decline in 2024?")
await page.getByRole('textbox', { name: 'Question' }).press('Enter')
await page.getByRole('button', { name: 'Show source S1' }).first().waitFor({ timeout: 120000 })
await pause(22)

scene('evidence')
await page.getByRole('button', { name: 'Show source S1' }).first().click()
await pause(24)

scene('pdf')
await page.getByRole('link', { name: 'Open page' }).first().click()
await page.locator('.react-pdf__Page__textContent mark').first().waitFor({ timeout: 30000 })
await pause(18)

scene('trace')
await page.goBack()
await page.getByRole('button', { name: 'Show retrieval trace' }).waitFor()
await page.getByRole('button', { name: 'Show source S1' }).first().click()
await page.getByRole('button', { name: 'Show retrieval trace' }).click()
await pause(18)

scene('unanswerable')
await slowType(page.getByRole('textbox', { name: 'Question' }), 'What was the revenue of Northwind in 2019?')
await page.getByRole('textbox', { name: 'Question' }).press('Enter')
await page.getByText('Not in documents').last().waitFor({ timeout: 120000 })
await pause(18)

scene('compare')
await go('/compare')
await page.getByRole('heading', { name: 'Compare reports' }).waitFor()
await pause(2)
for (const t of ['Northwind Analytics Inc. Annual Report 2023', 'Northwind Analytics Inc. Annual Report 2024']) {
  await page.getByLabel(t).check()
  await pause(1)
}
await page.getByRole('button', { name: 'Compare', exact: true }).click()
await page.getByRole('heading', { name: 'Extracted figures' }).waitFor()
await pause(24)

scene('evaluation')
await go('/evaluation')
await page.getByRole('heading', { name: 'Retrieval metrics' }).waitFor()
await pause(10)
await page.mouse.wheel(0, 500)
await pause(14)
scene('end')

await ctx.close()
await browser.close()
const video = readdirSync(BUILD).find((f) => f.endsWith('.webm'))
renameSync(path.join(BUILD, video), path.join(BUILD, 'walkthrough.webm'))
writeFileSync(path.join(BUILD, 'scenes.json'), JSON.stringify({ trimStart, scenes }, null, 2))
console.log('recorded', scenes.map((s) => `${s.id}@${(s.start - trimStart).toFixed(1)}s`).join(' '))
