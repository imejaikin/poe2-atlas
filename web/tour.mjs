// Double-clickable release artifact. No lab, network, login or browser profile.
import {chromium} from 'playwright'
import {mkdir} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'

const recording=process.argv.includes('--record')
const home=new URL('../build/site/index.html',import.meta.url).href
const out=fileURLToPath(new URL('../build/browser/',import.meta.url))
await mkdir(out,{recursive:true})
const browser=await chromium.launch()
try {
  for(const width of recording?[1440]:[1440,1024,768,390,320]){
    const viewport={width,height:900}
    const context=await browser.newContext({viewport,offline:true,
      reducedMotion:recording?'no-preference':'reduce',
      recordVideo:recording?{dir:out,size:viewport}:undefined})
    const page=await context.newPage()
    page.setDefaultTimeout(4500)
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('request',req=>{if(/^https?:/.test(req.url()))errors.push(req.url())})
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
    const fit=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
    const button=name=>page.getByRole('button',{name,exact:true})
    const pause=async ms=>{if(recording)await page.waitForTimeout(ms)}
    async function point(loc){
      if(!recording)return
      const {x,y,width,height}=await loc.boundingBox()
      await page.evaluate(([x,y])=>document.getElementById('pointer').style.transform='translate('+x+'px,'+y+'px)',[x+width/2,y+height/2])
      await pause(500)
    }
    const click=async name=>{await point(button(name));await button(name).click()}
    await page.goto(home)
    await button('Freeze').waitFor()
    await page.evaluate(()=>document.fonts.ready)
    await fit()
    if(recording)await page.evaluate(()=>{
      const el=document.body.appendChild(document.createElement('div'))
      el.id='pointer'
      el.style.cssText='position:fixed;top:-9px;left:-9px;z-index:99;width:18px;height:18px;pointer-events:none;background:#fff0c644;border:2px solid #ffdb95;box-shadow:0 0 15px #fdba5455;border-radius:50%;transition:transform .42s ease-in-out;transform:translate(-50px,-50px)'
    })
    else {
      await page.screenshot({path:out+'static-'+width+'.png'})
      await page.keyboard.press('?')
      await page.getByRole('dialog').waitFor()
      await page.keyboard.press('Escape')
      await button("Winter's Bite").focus()
      await page.keyboard.press('ArrowRight')
      assert.equal(await button('Freeze').getAttribute('aria-pressed'),'true')
      await page.keyboard.press('End')
      assert.equal(await button('Herald of Ice').getAttribute('aria-pressed'),'true')
      await page.keyboard.press('Home')
      const file=page.locator('input[type=file]')
      await file.setInputFiles({name:'symbol.png',mimeType:'image/png',buffer:await page.locator('.brand>svg').screenshot()})
      await page.locator('.node image').waitFor()
      await page.reload()
      await page.locator('.node image').waitFor()
      await page.getByTitle('Restore symbol').click()
      await page.locator('.node image').waitFor({state:'detached'})
    }
    await pause(2400)
    await click('Freeze')
    await page.locator('#step0 blockquote').waitFor()
    await pause(2100)
    await click('Shatter')
    await pause(2000)
    await click('Herald of Ice')
    await pause(2400)
    await click('Compare upgrades')
    const dots=page.locator('.plot .dot')
    await dots.first().waitFor()
    assert.equal(await dots.count(),12)
    await fit()
    await pause(2700)
    const dot=page.locator('.plot button[aria-label^="Ring + Life path"]')
    await point(dot)
    await dot.click()
    await pause(1700)
    const budget=page.getByLabel('Chaos budget')
    await point(budget)
    await budget.selectOption('0')
    assert.equal(await dots.count(),6)
    await page.getByText('Previous choice excluded',{exact:false}).waitFor()
    await pause(2700)
    await click('Try strict limits')
    await page.getByText('No combination meets the limits').waitFor()
    assert.equal(await dots.count(),0)
    assert.equal(await page.locator('.planner details p').count(),16)
    await fit()
    await pause(2400)
    await click('Reset limits')
    assert.equal(await dots.count(),12)
    await click('RU')
    await fit()
    await pause(1600)
    await click('EN')
    await click('← Herald of Ice')
    assert.equal(await button('Herald of Ice').getAttribute('aria-pressed'),'true')
    if(!recording){
      await click('Discover from Winter\'s Bite')
      await page.getByText('Possible conflicts',{exact:false}).waitFor()
      await fit()
      await page.getByLabel('From',{exact:true}).fill('Polcirkeln')
      await click('Trace path')
      assert.equal(await page.locator('.node').count(),3)
      await page.getByLabel('To',{exact:true}).fill('Impale')
      await click('Trace path')
      await page.getByText('No known path').waitFor()
      if(width<=760)await click('Menu')
      await click('Evaluation')
      await page.getByText('Ranking quality').waitFor()
      await fit()
    }
    if(width<=760)await click('Menu')
    await click('Character')
    await page.locator('.gearStage').waitFor()
    await fit()
    await pause(1800)
    await click('Set II')
    await page.getByText('Dusk Fang',{exact:true}).first().waitFor()
    await pause(1300)
    await click('Passives')
    await page.getByLabel('Find passive').fill('poison')
    await page.getByLabel('Find passive').press('Enter')
    assert.equal(await page.locator('.nodeList button').count(),2)
    await page.getByTitle('Zoom in',{exact:true}).click()
    await fit()
    await pause(1800)
    await click('Audit')
    assert.equal(await page.locator('.finding').count(),5)
    await fit()
    await pause(2100)
    await click('Inspect Blade of Night · Support family')
    await page.getByText('Rapid Attacks II',{exact:true}).first().waitFor()
    await fit()
    if(!recording){
      await click('RU')
      await fit()
      await page.locator('.profileTabs button').last().click()
      await page.getByText('Возможные расхождения').waitFor()
      await fit()
    }
    await pause(1700)
    const video=page.video()
    await context.close()
    if(video){await video.saveAs(out+'atlas-tour.webm');await video.delete()}
    assert.deepEqual(errors,[])
    console.log('Offline OK',width)
  }
}finally{await browser.close()}
