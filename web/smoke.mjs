// Start an isolated demo process on an ephemeral port. Never connect to a personal session.
import { chromium } from 'playwright'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'
import { mkdir } from 'node:fs/promises'
import assert from 'node:assert/strict'

const root = fileURLToPath(new URL('../', import.meta.url))
const output = root + 'build/browser'
const record = process.argv.includes('--record')
const args = ['-X', 'utf8', '-B', '-m', 'poe2_atlas', 'lab', '--port', '0']
if (process.env.ATLAS_REPORT) args.push('--report', process.env.ATLAS_REPORT)
const server = spawn(process.env.PYTHON || 'python', args, { cwd: root, windowsHide: true })
const exited = once(server, 'exit')
let browser
try {
  const url = await new Promise((resolve, reject) => {
    let log = ''
    const timeout = setTimeout(() => reject(Error('Lab startup timeout')), 15000)
    timeout.unref()
    server.on('error', reject)
    server.once('exit', () => reject(Error(log)))
    server.stderr.on('data', (chunk) => {
      log += chunk
      const match = log.match(/http:\/\/127\.0\.0\.1:\d+/)
      if (match) {
        clearTimeout(timeout)
        resolve(match[0])
      }
    })
  })
  browser = await chromium.launch()
  await mkdir(output, { recursive: true })
  const errors = []
  for (const width of [1280, 390]) {
    const viewport = { width, height: 900 }
    const capture = record && width === 1280
    const context = await browser.newContext({
      viewport,
      recordVideo: capture ? { dir: output, size: viewport } : undefined,
    })
    const page = await context.newPage()
    page.setDefaultTimeout(5000)
    page.on('pageerror', (err) => errors.push(err.message))
    const button = (name) => page.getByRole('button', { name, exact: true })
    const pause = async (ms) => {
      if (capture) await page.waitForTimeout(ms)
    }
    const fit = async () =>
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width)
    const navigate = async (name) => {
      if (width <= 760) await button('Menu').click()
      await button(name).click()
      await fit()
    }
    const heading = (name) => page.getByRole('heading', { name, exact: true }).waitFor()
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text())
    })
    await page.goto(url)
    await heading('Skill interactions')
    await page.locator('.node').first().waitFor()
    assert.deepEqual(await page.locator('.node').allTextContents(), [
      "Winter's Bite",
      'Freeze',
      'Shatter',
      'Herald of Ice',
    ])
    assert.deepEqual(await page.locator('.stepHead b').allTextContents(), [
      "Winter's Bite → Freeze",
      'Freeze → Shatter',
      'Shatter → Herald of Ice',
    ])
    const fonts = async () =>
      assert.ok(
        await page.evaluate(async () => {
          await document.fonts.ready
          return ['Literata', 'Golos'].every(
            (name) =>
              Array.from(document.fonts).some((f) => f.family === name && f.status === 'loaded') &&
              document.fonts.check('16px ' + name, document.querySelector('h1').textContent),
          )
        }),
      )
    await fonts()
    await fit()
    await page.screenshot({ path: output + '/' + width + '.png' })
    await pause(3200)
    await button('Freeze').click()
    await page.locator('#step0 blockquote').waitFor()
    await page.locator('#step0').evaluate((el) => el.scrollIntoView({ block: 'nearest' }))
    await pause(2600)
    await page.locator('.stepHead').first().click()
    await page.evaluate(() => window.scrollTo(0, 0))
    await button('RU').click()
    await heading('Связки умений')
    await fonts()
    await fit()
    await pause(2300)
    await page.reload()
    await heading('Связки умений')
    assert.equal(await page.locator('html').getAttribute('lang'), 'ru')
    await button('EN').click()
    await button("Discover from Winter's Bite").click()
    await page.getByText('Possible conflicts', {exact:false}).waitFor()
    await page.locator('.node').filter({hasText:'Area Damage'}).waitFor()
    await page.evaluate(()=>window.scrollTo(0,0))
    await page.mouse.move(0,0)
    await page.screenshot({path:output+'/'+width+'-discovery.png'})
    await fit()
    await page.getByLabel('From', { exact: true }).fill('Polcirkeln')
    await page.getByLabel('To', { exact: true }).fill('Impale')
    await button('Trace path').click()
    await heading('No known path')
    await pause(1800)
    await navigate('Evaluation')
    const field = (await button('Chat').count()) > 0
    if (field) {
      if (await button('RU / EN 1.5').count()) {
        await button('RU / EN 1.5').click()
        assert.equal(await page.locator('summary').count(), 24)
        await fit()
      }
      if (await button('Reddit 1.4').count()) {
        await button('Reddit 1.4').click()
        assert.equal(await page.locator('summary').count(), 40)
        if (await page.getByText('Enough evidence in five excerpts', { exact: false }).count()) {
          await button('Misses only').click()
          assert.ok(await page.locator('summary').count() >= 2)
          await page.locator('summary').filter({ hasText: 'N031' }).click()
          await page.locator('details[open]').getByText('Evidence gap', { exact: true }).waitFor()
          await button('RU').click()
          await page.locator('details[open]').getByText('Не хватает данных', { exact: true }).waitFor()
          await fit()
          await button('EN').click()
          await button('Misses only').click()
        }
        await fit()
      }
      if (await button('Reddit 1.3').count()) {
        await button('Reddit 1.3').click()
        assert.equal(await page.locator('summary').count(), 36)
      }
      await button('Holdout').click()
      assert.equal(await page.locator('summary').count(), 20)
      await page.locator('summary').first().click()
      assert.match(
        await page.locator('details[open] a').getAttribute('href'),
        /^https:\/\/www\.reddit\.com\//,
      )
      await button('RU').click()
      await fit()
      await button('EN').click()
    }
    await button(field ? 'Chat' : 'Dev').click()
    await pause(2000)
    await page.getByRole('searchbox').fill(field ? 'C030' : 'Whisper_of_the_Brotherhood')
    await page.locator('summary').first().click()
    await page.locator('details[open] .hit').first().waitFor()
    assert.doesNotMatch(await page.locator('details[open] summary').innerText(), /[а-яё]/i)
    await page.locator('details[open]').evaluate((el) => el.scrollIntoView({ block: 'center' }))
    await fit()
    await pause(3300)
    const original = await page.locator('details[open] [lang=ru]').innerText()
    await page.getByRole('searchbox').fill(original)
    await page.locator('details[open] .hit').first().waitFor()
    await button('RU').click()
    await heading('Качество поиска')
    assert.ok((await page.locator('details[open] summary').innerText()).includes(original))
    await fit()
    await button('EN').click()
    await navigate('Advisor')
    await button('Check question').click()
    await heading('Search references')
    await pause(1800)
    await page.getByLabel('Question').fill('Price check for a dagger')
    await button('Check question').click()
    await heading('Check a live source')
    await pause(2100)
    await navigate('Optimizer')
    await heading('Damage trade-offs')
    assert.equal(await page.locator('.plot .dot').count(),12)
    await page.evaluate(()=>window.scrollTo(0,0))
    await page.mouse.move(0,0)
    await page.screenshot({path:output+'/'+width+'-frontier.png'})
    await button('Frontier only').click()
    assert.ok(await page.locator('.plot .dot').count() < 12)
    await button('Evasion').click()
    await page.locator('.scenario').last().click()
    await fit()
    await button('RU').click()
    await heading('Сравнение урона')
    await fit()
    await button('EN').click()
    await navigate('Loot')
    await button('Example').click()
    await button('Appraise').click()
    await button('Essence bases · 1').click()
    await page.locator('.ltRow summary').click()
    await page.getByText('Projected · Mapping boots · Core covered').waitFor()
    await page.getByPlaceholder('5 6 7').fill('4 5 6')
    await page.locator('.ltMoney input').last().fill('5')
    await page.getByText('Skip craft',{exact:false}).waitFor()
    const paste = (selector, text)=>selector.evaluate((element, value)=>{
      const data = new DataTransfer()
      data.setData('text/plain', value)
      element.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,bubbles:true,cancelable:true}))
    },text)
    const prices=page.getByPlaceholder('5 6 7')
    await paste(prices,'+20% to Chaos Resistance\n~b/o 3 chaos\n3x Chaos Orb\n~price 4 chaos\n~b/o 3 chaos')
    assert.equal(await prices.inputValue(),'3 3 4')
    await paste(prices,'~b/o 3 chaos\n4 days ago\n~b/o 3 chaos\n4 days ago\n~b/o 4 chaos\n6 days ago\n~b/o 5 chaos\n2 days ago\n~b/o 25 chaos')
    await page.getByText('Slow listings at the floor').waitFor()
    await page.locator('.ltVerdict').getByText('Test price · 3 c').waitFor()
    await page.getByPlaceholder('Only actual sales').fill('2 2 3')
    await page.locator('.ltVerdict').getByText('Test price · 2 c').waitFor()
    await page.getByPlaceholder('Only actual sales').fill('')
    await fit()
    await paste(prices,'~b/o 3 chaos\n~b/o 1 divine\n~b/o 5 chaos')
    assert.equal(await prices.inputValue(),'')
    await paste(prices,'3× Chaos Orb\n4x Chaos Orb\n5 Chaos Orb')
    assert.equal(await prices.inputValue(),'3 4 5')
    await button('Appraise').click()
    await button('Essence bases · 1').click()
    assert.equal(await prices.inputValue(),'3 4 5')
    await fit()
    await button('Clear').click()
    await page.getByLabel('Item text').fill(`Item Class: Body Armours
Rarity: Rare
Brood Shell
Heroic Armour
--------
Armour: 766 (augmented)
Evasion Rating: 684 (augmented)
--------
Requires: Level 61, 58 Str, 58 Dex
--------
Sockets: S S
--------
Item Level: 74
--------
{ Implicit Modifier }
Banner Skills have 18(12-20)% increased Aura Magnitudes
{ Prefix Modifier "Fecund" (Tier: 4) — Life }
+178(160-179) to maximum Life
{ Prefix Modifier "Adaptable" (Tier: 2) — Armour, Evasion }
+142(128-149) to Armour
+122(120-141) to Evasion Rating
{ Prefix Modifier "Legend's" (Tier: 2) — Armour, Evasion }
92(92-100)% increased Armour and Evasion
{ Suffix Modifier "of the Ice" (Tier: 2) — Elemental, Cold, Resistance }
+37(36-40)% to Cold Resistance
{ Suffix Modifier "of the Lizard" (Tier: 10) — Life }
2.3(2.1-3) Life Regeneration per second
{ Suffix Modifier "of Quelling" (Tier: 3) — Elemental, Fire, Ailment }
48(46-50)% reduced Ignite Duration on you`)
    await button('Appraise').click()
    await button('Recraft · 1').click()
    await page.locator('.ltRow summary').click()
    await page.getByText('Scarlet Hide · only up to ilvl 64').waitFor()
    await page.getByText('2 × Incurable Hide', {exact:false}).first().waitFor()
    const fields = page.locator('.ltFields input')
    for (const [i,v] of ['3','15','30','0','50'].entries()) await fields.nth(i).fill(v)
    await page.getByText('Break-even chance · 60.00%').waitFor()
    await page.getByText('On failure vs selling now · -18 c').waitFor()
    await page.getByText('Break-even spend · 12 c').waitFor()
    await page.getByText('Chance of losing value · 50.00%').waitFor()
    await page.getByText('Expected gain vs selling now · -3 c').waitFor()
    await page.locator('.ltForecast strong').getByText('Skip craft').waitFor()
    await fit()
    await page.locator('.ltPlans button').filter({hasText:'Preserved Rib'}).click()
    await page.getByText('All slots full.',{exact:false}).waitFor()
    assert.equal(await fields.first().inputValue(),'')
    for (const [i,v] of ['3','7','30','0','50'].entries()) await fields.nth(i).fill(v)
    await page.locator('.ltCompare b.plus',{hasText:'+5.00 c'}).waitFor()
    await fit()
    await fields.first().fill('4')
    await page.getByText('Use the same sell-as-is price to compare routes.').waitFor()
    assert.equal(await page.locator('.ltCompare').count(),0)
    await button('Clear').click()
    await navigate('Changes')
    await heading('Reference changes')
    await navigate('Traces')
    await page.getByText('connections', { exact: true }).first().waitFor()
    assert.doesNotMatch(await page.locator('main').innerText(), /Price check/)
    await pause(1700)
    await navigate('Interactions')
    await heading('No known path')
    await button("Winter's Bite → Herald of Ice").click()
    await page.locator('.node').first().waitFor()
    await pause(1500)
    await navigate('Character')
    await button('Guides').click()
    await page.locator('.routeBody .stepMark').first().waitFor()
    await page.locator('.routeInput select').selectOption('assassin')
    await page.getByText('Different ascendancy.',{exact:false}).waitFor()
    await button('Missing only').click()
    await fit()
    await button('Evidence').click()
    await button('Find evidence').click()
    await page.locator('.routeBody .chain').waitFor()
    await button('RU').click()
    await page.getByText('Фрагменты источников').waitFor()
    await button('Улучшения').click()
    await page.locator('.upgrade article').nth(1).waitFor()
    await button('Защита').click()
    await page.locator('.upgrade .caps button').first().click()
    await page.locator('.upgrade article summary').first().click()
    await fit()
    // Exercise personal form controls without a private save or native PoB.
    await button('EN').click()
    await navigate('Interactions')
    let sample, body
    await page.route('**/api/v1/run/character',async route=>{
      const response=await route.fetch()
      sample=await response.json()
      await route.fulfill({json:{...sample,demo:false,upgrades:undefined}})
    })
    await page.route('**/api/v1/run/upgrade_plan',async route=>{
      body=route.request().postDataJSON()
      await route.fulfill({json:sample.upgrades})
    })
    await navigate('Character')
    await page.getByLabel('Build question').fill('How much Spirit is free?')
    await button('Ask').click()
    await page.getByText('readings.SpiritUnreserved',{exact:true}).waitFor()
    await page.getByLabel('Build question').fill('сколько стоят боты')
    await button('Ask').click()
    await page.locator('.nextMove').getByText(/Insufficient evidence/).waitFor()
    assert.equal(await page.locator('.proofRows').count(),0)
    await button('Upgrades').click()
    await page.getByLabel('Change 1').selectOption('clear')
    await page.getByLabel('Replace',{exact:true}).selectOption('Rapid Attacks I')
    await page.getByLabel('New support').fill('Rapid Attacks II')
    await button('Build plan').click()
    await page.locator('.upgrade article').nth(1).waitFor()
    assert.equal(body.changes[0].skill,'Blade of Night')
    assert.equal(body.clear_set,1)
    await fit()
    await page.getByLabel('Budget · chaos').fill('1')
    assert.equal(await page.locator('.upgrade article').count(),0)
    const video = page.video()
    await context.close()
    if (video) {
      await video.saveAs(output + '/walkthrough.webm')
      await video.delete()
    }
    console.log('Passed at ' + width + 'px')
  }
  assert.deepEqual(errors, [])
} finally {
  if (browser) await browser.close()
  server.kill()
  await exited
}
