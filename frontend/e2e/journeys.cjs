/**
 * End-to-end user journeys against a running Lexis (frontend + backend).
 *   BASE_URL=http://localhost:5173 node e2e/journeys.cjs [--network] [--screenshots DIR]
 * --network also runs "Find sources" and the originality check, which call OpenAlex,
 * Crossref and Wikipedia. --apis-down instead checks that, with those services unreachable,
 * both show a clear error and never a result. Uses the Playwright installed on the machine.
 */
const assert = require('node:assert/strict')
const path = require('node:path')
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const NETWORK = process.argv.includes('--network')
const APIS_DOWN = process.argv.includes('--apis-down')
const shotsAt = process.argv.indexOf('--screenshots')
const SHOTS = shotsAt > 0 ? process.argv[shotsAt + 1] : null

const DOC_A = `Sleep and asthma

Asthma affects more than 300 million people worldwide and its prevalence is rising each year. Previous studies have shown that poor sleep quality is common in patients with nocturnal asthma. In this study we asked forty children how often they woke at night.

The childrens parents was asked to keep a diary. We found that most children slept better after treatment started.`
const DOC_B = 'Second document\n\nThis is a short second document. It is used to switch between open documents in the workspace tabs.'

const results = []
const log = []
async function step(name, fn) {
  const t = Date.now()
  try {
    await fn()
    results.push({ name, ok: true, ms: Date.now() - t })
    console.log(`  ✓ ${name} (${Date.now() - t} ms)`)
  } catch (e) {
    results.push({ name, ok: false, error: e.message })
    console.log(`  ✗ ${name}\n      ${e.message.split('\n')[0]}`)
    if (log.length) console.log(`      seen: ${log.splice(0).slice(-4).join(' | ')}`)
  }
}

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => { if (m.type() === 'error') log.push(`console: ${m.text()}`) })
  page.on('response', (r) => { if (r.url().includes('/api/') && r.status() >= 400) log.push(`${r.status()} ${r.request().method()} ${r.url()}`) })
  const shot = async (name) => SHOTS && page.screenshot({ path: path.join(SHOTS, `${name}.png`) })

  const email = `e2e-${Date.now()}@example.com`
  let token
  await step('register and sign in', async () => {
    const r = await page.request.post(`${BASE}/api/auth/register`, { data: { full_name: 'Asha Verma', email, password: 'password123' } })
    assert.equal(r.status(), 201)
    token = (await r.json()).access_token
    await page.goto(`${BASE}/login`)
    await page.evaluate((t) => localStorage.setItem('lexis.token', t), token)
  })

  await step('1. dashboard opens, sidebar has the new navigation', async () => {
    await page.goto(`${BASE}/app`)
    const nav = page.getByRole('complementary', { name: 'Main navigation' })
    for (const label of ['Dashboard', 'Upload', 'Documents', 'Grammar', 'Sources', 'Settings']) {
      await nav.getByRole('link', { name: label, exact: true }).waitFor()
    }
    assert.equal(await nav.getByRole('link', { name: 'Methodology' }).count(), 0)
    await nav.getByText('Asha Verma').waitFor()
    await shot('01-dashboard')
  })

  await step('10. sidebar collapses to the Lexis button and expands again, keeping the page', async () => {
    await page.getByRole('button', { name: 'Collapse sidebar' }).click()
    await page.getByRole('button', { name: 'Expand sidebar' }).waitFor()
    assert.equal(await page.getByRole('link', { name: 'Upload', exact: true }).count(), 0)
    await page.reload()
    await page.getByRole('button', { name: 'Expand sidebar' }).waitFor() // remembered
    await page.getByRole('button', { name: 'Expand sidebar' }).click()
    const current = page.getByRole('complementary', { name: 'Main navigation' }).locator('[aria-current="page"]')
    assert.equal((await current.textContent()).trim().endsWith('Dashboard'), true)
  })

  let idB
  await step('2. upload a document through the page', async () => {
    await page.getByRole('link', { name: 'Upload', exact: true }).click()
    await page.waitForURL(/\/app\/upload$/).catch(() => { throw new Error('not on upload page: ' + page.url()) })
    // The dashboard has its own upload box: wait until the upload page has replaced it.
    await page.getByRole('heading', { name: /Upload a document/ }).waitFor()
    const posted = page.waitForResponse((r) => r.url().endsWith('/api/documents') && r.request().method() === 'POST', { timeout: 20000 })
    await page.locator('input[type=file]').setInputFiles({ name: 'sleep-and-asthma.txt', mimeType: 'text/plain', buffer: Buffer.from(DOC_A) })
    assert.equal((await posted).status(), 201)
    await page.waitForURL(/\/app\/documents\/\d+/, { timeout: 20000 }).catch(() => { throw new Error('uploaded but not opened: ' + page.url()) })
    const r = await page.request.post(`${BASE}/api/documents`, {
      headers: { Authorization: `Bearer ${token}` },
      multipart: { file: { name: 'second.txt', mimeType: 'text/plain', buffer: Buffer.from(DOC_B) }, ai_proofreading: 'false' },
    })
    idB = (await r.json()).id
  })

  await step('3+4. document opens and grammar proofreading shows suggestions', async () => {
    await page.getByText('Grammar errors').waitFor({ timeout: 60000 })
    const writing = page.getByRole('button', { name: /^Writing \(\d+\)$/ })
    const n = Number((await writing.textContent()).match(/\d+/)[0])
    assert.ok(n >= 1, `expected grammar suggestions, got ${n}`)
    await page.locator('[data-issue-highlight]').first().click()
    await page.getByRole('button', { name: 'Accept', exact: true }).first().waitFor()
    await shot('03-grammar')
  })

  await step('5. Sources tab lists claims (sidebar link lands on it)', async () => {
    await page.getByRole('link', { name: 'Sources', exact: true }).click()
    await page.waitForURL(/tab=sources/)
    await page.getByText('Claims that may need a source').waitFor()
    assert.ok(await page.getByRole('button', { name: 'Find sources' }).count() >= 1)
  })

  if (NETWORK) {
    await step('6. find research papers for a claim', async () => {
      await page.getByRole('button', { name: 'Find sources' }).first().click()
      await page.getByRole('button', { name: 'Copy reference' }).first().or(page.getByText('No close match found')).first().waitFor({ timeout: 45000 })
      const labels = await page.getByText(/Related · not checked|Supports \(abstract\)|Related only|Contradicts/).count()
      assert.ok(labels >= 1 || await page.getByText('No close match found').count() === 1)
      await shot('06-sources')
    })
    await step('7. originality check finishes with a score or a clear failure', async () => {
      await page.getByRole('button', { name: 'Check originality' }).click()
      await page.getByText(/of the checked text matches|could not be reached|could not be completed/).first().waitFor({ timeout: 180000 })
      await shot('07-originality')
    })
  }

  if (APIS_DOWN) {
    await step('6. find sources with the services unreachable shows an error, not results', async () => {
      await page.getByRole('button', { name: 'Find sources' }).first().click()
      await page.getByText('The scholarly search services could not be reached. Please try again.').waitFor({ timeout: 45000 })
      assert.equal(await page.getByRole('button', { name: 'Copy reference' }).count(), 0)
    })
    await step('7. originality with the services unreachable fails clearly, with no score', async () => {
      await page.getByRole('button', { name: 'Check originality' }).click()
      await page.getByText(/could not be reached, so nothing was compared/).waitFor({ timeout: 120000 })
      assert.equal(await page.getByText('of the checked text matches').count(), 0)
      await page.getByRole('button', { name: 'Check originality' }).waitFor() // can be retried
    })
  }

  await step('8. switch between documents with the tabs', async () => {
    await page.goto(`${BASE}/app/documents/${idB}`)
    await page.getByRole('heading', { name: 'second.txt' }).waitFor({ timeout: 30000 })
    const tabs = page.getByRole('tablist', { name: 'Open documents' })
    await tabs.getByRole('tab', { name: 'sleep-and-asthma.txt' }).click()
    await page.getByRole('heading', { name: 'sleep-and-asthma.txt' }).waitFor()
    await tabs.getByRole('tab', { name: 'second.txt' }).click()
    await page.getByRole('heading', { name: 'second.txt' }).waitFor()
    await page.getByRole('button', { name: 'Close second.txt' }).click()
    await page.getByRole('heading', { name: 'sleep-and-asthma.txt' }).waitFor()
    assert.equal(await tabs.getByRole('tab').count(), 1)
  })

  await step('9. resize the side panel, zoom text, hide and restore panels', async () => {
    const aside = page.getByRole('complementary', { name: 'Side panel' })
    const before = (await aside.boundingBox()).width
    const handle = page.getByRole('separator', { name: 'Resize side panel' })
    const box = await handle.boundingBox()
    await page.mouse.move(box.x + box.width / 2, box.y + 40)
    await page.mouse.down()
    await page.mouse.move(box.x - 150, box.y + 40, { steps: 8 })
    await page.mouse.up()
    const after = (await aside.boundingBox()).width
    assert.ok(after > before + 100, `panel ${before} -> ${after}`)
    await handle.focus(); await page.keyboard.press('ArrowRight')
    assert.ok((await aside.boundingBox()).width < after)

    const article = page.getByRole('article', { name: 'Document text' })
    const size = async () => parseFloat(await article.evaluate((el) => getComputedStyle(el.querySelector('[data-paragraph-index]')).fontSize))
    const s0 = await size()
    await page.getByRole('button', { name: 'Zoom in' }).click()
    await page.getByRole('button', { name: 'Zoom in' }).click()
    assert.ok(await size() > s0)

    await page.getByRole('button', { name: 'Hide side panel' }).click()
    assert.equal(await aside.count(), 0)
    const wide = (await article.boundingBox()).width
    await page.reload()
    await page.getByRole('button', { name: 'Show side panel' }).first().waitFor() // remembered
    await page.getByRole('button', { name: 'Reset layout' }).click()
    await aside.waitFor()
    assert.ok((await article.boundingBox()).width < wide)
    assert.equal(Math.round(await size()), Math.round(s0))
    await shot('09-layout')
  })

  await step('11. expand workspace and full screen, then restore', async () => {
    await page.getByRole('button', { name: 'Expand workspace' }).click()
    assert.equal(await page.getByRole('complementary', { name: 'Main navigation' }).count(), 0)
    await shot('11-focus')
    await page.keyboard.press('Escape')
    await page.getByRole('complementary', { name: 'Main navigation' }).waitFor()
    await page.getByRole('button', { name: 'Full screen' }).click()
    await page.getByRole('button', { name: 'Exit full screen' }).or(page.getByRole('button', { name: /Restore layout/ })).first().waitFor()
    assert.equal(await page.getByRole('complementary', { name: 'Main navigation' }).count(), 0)
    const exit = page.getByRole('button', { name: 'Exit full screen' })
    if (await exit.count()) await exit.click(); else await page.getByRole('button', { name: /Restore layout/ }).click()
    await page.getByRole('complementary', { name: 'Main navigation' }).waitFor({ timeout: 5000 }).catch(async () => {
      await page.getByRole('button', { name: /Restore layout/ }).click()
      await page.getByRole('complementary', { name: 'Main navigation' }).waitFor()
    })
  })

  await step('old methodology URL redirects to the explainer, not the nav', async () => {
    await page.goto(`${BASE}/app/methodology`)
    await page.waitForURL(/how-it-works/)
    await page.getByRole('heading', { name: /How Lexis/ }).waitFor()
  })

  await step('no uncaught page errors', async () => { assert.deepEqual(errors, []) })

  await browser.close()
  const failed = results.filter((r) => !r.ok)
  console.log(`\n${results.length - failed.length}/${results.length} journeys passed`)
  process.exit(failed.length ? 1 : 0)
})()
