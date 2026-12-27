// Isolate all storage and run in personal mode against a temporary copy of the demo build.
import {chromium} from 'playwright'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {fileURLToPath} from 'node:url'
import {copyFile,mkdtemp,rm} from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import assert from 'node:assert/strict'

const root=fileURLToPath(new URL('../',import.meta.url))
const home=await mkdtemp(path.join(os.tmpdir(),'atlas-journal-'))
const build=path.join(home,'build.xml')
await copyFile(path.join(root,'poe2_atlas','demo.xml'),build)
const server=spawn(process.env.PYTHON||'python',['-B','-X','utf8','-m','poe2_atlas','lab','--personal','--port','0'],
  {cwd:root,windowsHide:true,env:{...process.env,ATLAS_HOME:home,ATLAS_BUILD:build}})
const exited=once(server,'exit')
let browser
try {
  const url=await new Promise((resolve,reject)=>{
    server.once('error',reject)
    let log=''
    server.stderr.on('data',data=>{
      log+=data
      const match=log.match(/http:\/\/127\.0\.0\.1:\d+/)
      if(match)resolve(match[0])
    })
    exited.then(()=>reject(Error(log)))
    setTimeout(()=>reject(Error(log)),15000).unref()
  })
  browser=await chromium.launch()
  if(process.argv.includes('--screens')){
    const {execFileSync}=await import('node:child_process')
    const {mkdir}=await import('node:fs/promises')
    const out=path.join(root,'build','screens')
    await mkdir(out,{recursive:true})
    const items=JSON.parse(execFileSync(process.env.PYTHON||'python',['-B','-X','utf8','-c',[
      'from tests import test_loot_batch as loot, test_appraisal as gear, test_recrafting as craft',
      'import json',
      'print(json.dumps([craft.COAT,loot.BOOTS.replace("Fast Sample Boots","Fleet Leather Boots of Warmth"),gear.DAGGER.replace("Example","Storm Fang"),gear.WAND.replace("Example","Rune Branch"),loot.KNIFE.replace("Fast Knife","Swift Cinquedea of Haste")]))'
    ].join('\n')],{cwd:root,encoding:'utf8'}))
    for(const lang of ['en','ru']){
      const page=await browser.newPage({viewport:{width:1360,height:960},locale:lang==='en'?'en-US':'ru-RU',reducedMotion:'reduce'})
      const btn=name=>page.getByRole('button',{name,exact:true})
      const snap=async(name,selector)=>{
        await page.evaluate(()=>document.fonts.ready)
        await page.locator(selector).screenshot({path:path.join(out,name+(lang==='ru'?'-ru':'')+'.png'),animations:'disabled'})
      }
      const league=lang==='en'?'Atlas Demo':'Atlas Demo RU'
      await page.goto(url+'/#loot')
      await page.locator('.ltSettings input').first().fill(league)
      await page.locator('.ltSettings input[type=checkbox]').last().uncheck()
      await page.locator('.loot textarea').fill(items.join('\n'))
      await page.locator('.ltPrimary').click()
      await page.locator('.ltRow').nth(4).waitFor()
      if(lang==='ru')await btn('RU').click()
      await page.evaluate(()=>document.fonts.ready)
      const bar=await page.locator('.ltBar').boundingBox()
      const last=await page.locator('.ltRow').last().boundingBox()
      await page.screenshot({path:path.join(out,'loot'+(lang==='ru'?'-ru':'')+'.png'),animations:'disabled',
        clip:{x:bar.x-14,y:bar.y-10,width:bar.width+28,height:last.y+last.height-bar.y+24},fullPage:true})
      const row=page.locator('.ltRow').filter({hasText:'Brood Shell'})
      await row.locator('summary').click()
      const fields=row.locator('.ltFields input')
      for(const [i,v] of ['3','15','30','0','50'].entries())await fields.nth(i).fill(v)
      await row.locator('.ltForecast strong').waitFor()
      await row.locator('.ltPlans button').filter({hasText:'Preserved Rib'}).click()
      for(const [i,v] of ['3','7','30','0','50'].entries())await fields.nth(i).fill(v)
      await row.locator('.ltCompare b.plus').waitFor()
      await snap('recraft','.ltRow[open] .ltPlans')
      await row.locator('summary').click()
      const cards=(await (await page.request.post(url+'/api/v1/run/loot_history',{headers:{'X-Atlas-Lab':'1'},data:{league}})).json()).rows
      for(const [i,name] of ['Brood Shell','Storm Fang','Rune Branch','Swift Cinquedea of Haste','Fleet Leather Boots of Warmth'].entries()){
        const item=cards.find(x=>x.name===name)
        const event=[{kind:'sale',amount:3,currency:'chaos'},{kind:'sale',amount:1,currency:'divine'},
          {kind:'market',listings:[{chaos:4},{chaos:5},{chaos:6}]},
          {kind:'sale',amount:8,currency:'chaos'},{kind:'estimate',amount:12,currency:'exalted'}][i]
        const res=await page.request.post(url+'/api/v1/run/loot_record',{headers:{'X-Atlas-Lab':'1'},
          data:{league,item_id:item.id,token:'example-'+i,...event}})
        assert.ok(res.ok())
      }
      await page.locator('.jhToggle').click()
      await page.locator('.jhTotals').waitFor()
      await snap('journal','.jhPanel')
      await page.close()
    }
  }
  for(const width of [1280,390]){
    const page=await browser.newPage({viewport:{width,height:900}})
    const errors=[]
    page.on('pageerror',err=>errors.push(err.message))
    page.setDefaultTimeout(6000)
    const button=name=>page.getByRole('button',{name,exact:true})
    await page.goto(url)
    await page.getByLabel('Build question').fill('Why is my Spirit low?')
    await page.getByLabel('Build question').press('Enter')
    await page.locator('.topics button[aria-pressed=true]').filter({hasText:'Spirit'}).waitFor()
    await page.getByLabel('Build question').fill('Как улучшить урон по боссу?')
    await page.getByLabel('Build question').press('Enter')
    await page.getByRole('heading',{name:'Plan boss damage'}).waitFor()
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
    const league='Journal '+width
    async function enter(){
      await page.goto(url)
      if(width<760)await button('Menu').click()
      await button('Loot').click()
      await page.getByLabel('Trade league').fill(league)
      await page.getByLabel(/Materials and rates/).uncheck()
    }
    const fit=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
    await enter()
    await page.getByLabel('Item text').fill('Item Class: Jewels\nRarity: Rare\nSample Sale\nDiamond\n--------\n12% increased Melee Damage\n3% increased Attack Speed')
    await button('Appraise').click()
    await page.locator('.ltRow summary').click()
    await page.getByPlaceholder('5 6 7').fill('3 4 5')
    await page.getByText('Comparison saved locally').waitFor()
    await page.getByLabel('Amount',{exact:true}).fill('5')
    await page.getByLabel('Currency',{exact:true}).selectOption('divine')
    await button('Record sale').click()
    await page.getByText('Saved locally').waitFor()
    await fit()
    await enter()
    await page.locator('.jhToggle').click()
    await button('Sold only').click()
    await page.locator('.jhItem').click()
    await page.getByText('Sold 5 divine').waitFor()
    await page.getByText('Market estimate 4 c').waitFor()
    await page.getByLabel('Amount',{exact:true}).fill('5')
    await page.getByLabel('Currency',{exact:true}).selectOption('divine')
    await button('Record sale').click()
    await page.getByText('Possible duplicate. Nothing saved.').waitFor()
    await fit()
    await button('Record a separate sale').click()
    await page.locator('.jhTotals').getByText('10',{exact:true}).waitFor()
    assert.equal(await page.getByText('Sold 5 divine').count(),2)
    await button('Back to journal').click()
    await page.getByLabel('Search items').fill('Diamond Sample')
    await page.locator('.jhItem').waitFor()
    await page.locator('.jhTotals').getByText('10',{exact:true}).waitFor()
    await fit()
    assert.deepEqual(errors,[])
    await page.close()
    console.log('Journal passed at '+width+'px')
  }
} finally {
  if(browser)await browser.close()
  server.kill()
  await exited
  await rm(home,{recursive:true,force:true})
}
