import {chromium} from 'playwright'
import {mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'

const root=new URL('../build/site/index.html#diagnose',import.meta.url)
const out=new URL('../build/browser/',import.meta.url)
await mkdir(out,{recursive:true})
const browser=await chromium.launch()
try {
  for(const width of [1280,390,320]){
    const page=await browser.newPage({viewport:{width,height:900},offline:true,reducedMotion:'reduce'})
    page.setDefaultTimeout(7500)
    const button=name=>page.getByRole('button',{name,exact:true})
    const fit=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
    await page.goto(root.href)
    const panel=page.locator('.nextMove')
    await panel.waitFor()
    await panel.getByText('Rapid Attacks I + Rapid Attacks II').waitFor()
    await page.evaluate(()=>document.fonts.ready)
    await fit()
    if(width===1280){
      const {fileURLToPath}=await import('node:url')
      await page.locator('.profile').screenshot({path:fileURLToPath(new URL('diagnosis.png',out))})
    }
    const trial=panel.locator('.trial')
    await trial.locator('summary').click()
    await trial.getByText('readings.LightningResist').waitFor()
    assert.equal(await page.evaluate(()=>localStorage.getItem('atlas.beta.35')),null)
    await fit()
    if(width===1280){
      const {fileURLToPath}=await import('node:url')
      await trial.screenshot({path:fileURLToPath(new URL('checks.png',out))})
    }
    await button('What are my boots worth?').click()
    await trial.getByText('Price unavailable').waitFor()
    await button('Join beta').click()
    await button('No').click()
    await button('Yes').click()
    const file=page.waitForEvent('download')
    await button('Export votes (1)').click()
    const {readFile}=await import('node:fs/promises')
    const data=JSON.parse(await readFile(await (await file).path(),'utf8'))
    assert.deepEqual(Object.keys(data).sort(),['days','participant','returned','version','votes'])
    assert.equal(data.votes.length,1)
    assert.equal(data.votes[0].task,'market')
    assert.equal(data.votes[0].useful,true)
    await fit()
    await button('Erase and leave').click()
    assert.equal(await page.evaluate(()=>localStorage.getItem('atlas.beta.35')),null)
    await trial.locator('summary').click()
    await button('Spirit').press('Enter')
    await panel.getByText(/Insufficient evidence/).waitFor()
    await button('Supports').press('Enter')
    await panel.locator('.inspectLinks button').first().press('Enter')
    await page.locator('.groupList').waitFor()
    await button('Gear').click()
    await button('Boss damage').press('Enter')
    await page.locator('.pathResult').waitFor()
    assert.equal(await button('Boss').getAttribute('aria-pressed'),'true')
    await fit()
    await page.close()
    console.log('Diagnosis passed at '+width+'px')
  }
}finally{await browser.close()}
