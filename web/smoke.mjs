// Start an isolated demo process on an ephemeral port. Never connect to a personal session.
import {chromium} from 'playwright'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {fileURLToPath} from 'node:url'
import {mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'

const root = fileURLToPath(new URL('../', import.meta.url))
const output = root + 'build/browser'
const record = process.argv.includes('--record')
const args = ['-X','utf8','-B','-m','poe2_atlas','lab','--port','0']
if (process.env.ATLAS_REPORT) args.push('--report',process.env.ATLAS_REPORT)
const server = spawn(process.env.PYTHON || 'python', args, {cwd:root,windowsHide:true})
const exited = once(server, 'exit')
let browser
try {
  const url = await new Promise((resolve,reject) => {
    let log = ''
    const timeout = setTimeout(()=>reject(Error('Lab startup timeout')),15000)
    timeout.unref()
    server.on('error',reject)
    server.once('exit',()=>reject(Error(log)))
    server.stderr.on('data',chunk=>{
      log += chunk
      const match = log.match(/http:\/\/127\.0\.0\.1:\d+/)
      if (match) { clearTimeout(timeout); resolve(match[0]) }
    })
  })
  browser = await chromium.launch()
  await mkdir(output,{recursive:true})
  const errors = []
  for (const width of [1280,390]) {
    const viewport = {width,height:900}
    const capture = record && width===1280
    const context = await browser.newContext({viewport,
      recordVideo:capture ? {dir:output,size:viewport} : undefined})
    const page = await context.newPage()
    page.setDefaultTimeout(5000)
    page.on('pageerror',err=>errors.push(err.message))
    const button = name=>page.getByRole('button',{name,exact:true})
    const pause = async ms=>{ if (capture) await page.waitForTimeout(ms) }
    await page.goto(url)
    await page.getByText('Ranking quality').waitFor()
    assert.equal(await page.locator('strong').count(),4)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
    await page.screenshot({path:output+'/'+width+'.png'})
    await pause(3200)
    await page.getByRole('button',{name:/^dev$/i}).click()
    await page.getByRole('searchbox').fill('Whisper_of_the_Brotherhood')
    await page.locator('summary').first().click()
    await page.locator('details[open] .hit').first().waitFor()
    await page.locator('details[open]').evaluate(el=>el.scrollIntoView({block:'center'}))
    await pause(4000)
    await button('Advisor').click()
    await button('Check question').click()
    await page.getByText('rag · routing_only').waitFor()
    await pause(2000)
    await page.getByLabel('Question').fill('Price check for a dagger')
    await button('Check question').click()
    await page.getByText('external · routing_only').waitFor()
    await pause(2100)
    await button('Interactions').click()
    await button('Trace path').click()
    await page.locator('.path').first().waitFor()
    assert.deepEqual(await page.locator('.path b').allTextContents(),
      ["Winter's Bite → Freeze","Freeze → Shatter","Shatter → Herald of Ice"])
    await pause(4500)
    await page.getByLabel('From',{exact:true}).fill('Polcirkeln')
    await page.getByLabel('To',{exact:true}).fill('Impale')
    await button('Trace path').click()
    await page.getByRole('heading',{name:'unknown'}).waitFor()
    await pause(2300)
    await button('Optimizer').click()
    assert.ok(await button('Compare scenarios').isDisabled())
    await button('Changes').click()
    await page.getByText('Reference changes').waitFor()
    await button('Traces').click()
    await page.getByText(/connections · ok/).first().waitFor()
    assert.doesNotMatch(await page.locator('main').innerText(),/Price check/)
    await pause(2000)
    const video = page.video()
    await context.close()
    if (video) {
      await video.saveAs(output+'/walkthrough.webm')
      await video.delete()
    }
    console.log('Passed at '+width+'px')
  }
  assert.deepEqual(errors,[])
} finally {
  if (browser) await browser.close()
  server.kill()
  await exited
}
