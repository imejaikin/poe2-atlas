// Component-level check of the bundled launcher. Only synthetic paths are displayed.
import {chromium} from 'playwright'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
const app = new URL('../native/desktop/ui/index.html',import.meta.url)
const out = new URL('../build/browser/',import.meta.url)
await mkdir(out,{recursive:true})
const browser=await chromium.launch()
try {
  for(const [width,height] of [[900,686],[640,530]]){
    const p=await browser.newPage({viewport:{width,height},offline:true})
    p.setDefaultTimeout(5000)
    await p.addInitScript(()=>{
      let chosen=false
      window.__TAURI__={core:{invoke:async(key,args)=>{
        if(key==='choose') chosen=true
        if(key==='launch') throw 'save'
        return {settings:{home:'Demo',build:chosen?'Builds / Frost Needle.xml':'build.xml',graphics:'_SimpleGraphic.def.lua',pob:'PoB2',ru:false},
          runtime:true,build:chosen,graphics:false,pob:true,index:false,smoke:null}
      }}}
    })
    await p.goto(app.href)
    const b=name=>p.getByRole('button',{name,exact:true})
    await b('Try the demo').waitFor()
    assert.ok(await b('Check my build').isDisabled())
    await p.locator('#build button').click()
    await p.getByText('Frost Needle.xml',{exact:false}).first().waitFor()
    if(width===900)await p.screenshot({path:fileURLToPath(new URL('desktop.png',out))})
    await b('Check my build').click()
    await p.getByText(/up to 8 MB/).waitFor()
    await b('RU').click()
    await p.locator('summary').click()
    await b('Открыть демо').waitFor()
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)
    await p.close()
  }
}finally{await browser.close()}
