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
