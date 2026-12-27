import React,{useState} from 'react'
import {ArrowRightLeft} from 'lucide-react'
import {useText} from './locale'
import type {Api} from './journal'
import './drop.css'

type Run={role:string;skill:string;set:number;part?:string;dps:number;before:number;delta:Record<string,number>;
  defence:Record<string,[number,number]>;worsened:string[];prior:string[];shortfalls:Record<string,number>;
  check_mods:string[];removed_supports:string[]}
type Option={slot:string;replaces?:string;removed:string[];added:string[];runs:Run[];status:string}
type Report={name:string;options:Option[];warnings:string[];skipped:{role:string;skill:string;set:number;reason:string}[]}

function Results({report}:{report:Report}){
  const {t,fmt}=useText()
  const [index,pick]=useState(0)
  const o=report.options[index]
  const status=(s:string)=>s==='blocked'?t('Blocked','Не подходит'):s==='review'?t('Review','Проверить'):t('Checked','Проверено')
  const role=(r:string)=>r==='clear'?t('Clear','Зачистка'):t('Boss','Босс')
  const losses=[...new Set(o.runs.flatMap(r=>r.worsened))]
  const prior=[...new Set(o.runs.flatMap(r=>r.prior))]
  const mods=[...new Set(o.runs.flatMap(r=>r.check_mods))]
  return <div className="swapView" aria-live="polite">
    <div className="swapSlots">{report.options.map((x,i)=>
      <button key={x.slot} aria-pressed={i===index} onClick={()=>pick(i)}>
        <span>{x.slot} · {x.replaces||t('Empty','Пусто')}</span>
        <b data-tone={x.status}>{status(x.status)}</b>
      </button>)}</div>
    {losses.length>0&&<strong className="swapLoss">{t('New or worse requirements','Новый или выросший дефицит')} · {losses.join(', ')}</strong>}
    {o.runs.map(r=>{
      const pct=r.delta.dps_pct
      return <div key={r.role+r.set} className="swapRun">
        <div><small>{role(r.role)} · {r.set===1?'I':'II'} {r.part&&' · '+r.part}</small><b>{r.skill}</b></div>
        <div>{fmt(r.before,0)} → {fmt(r.dps,0)} DPS</div>
        <strong className={pct<0?'swapLoss':''}>{pct==null?'—':(pct>0?'+':'')+fmt(pct,2)+'%'}</strong>
        {Object.keys(r.defence).length>0&&<small className="swapLoss">{Object.entries(r.defence).map(([k,[a,b]])=>k+' '+fmt(a,0)+' → '+fmt(b,0)).join(' · ')}</small>}
        {Object.keys(r.shortfalls).length>0&&<small className="swapLoss">{t('Short by','Не хватает')} {Object.entries(r.shortfalls).map(([k,v])=>v+' '+k).join(' · ')}</small>}
        {!!r.removed_supports.length&&<small className="swapLoss">{t('Lost supports','Потеря поддержки')} · {r.removed_supports.join(', ')}</small>}
      </div>})}
    {!!prior.length&&<p>{t('Already flagged before the swap','Было до замены')} · {prior.join(', ')}</p>}
    {!!o.removed.length&&<p className="swapLoss">{t('Removed from this slot','Уйдёт из слота')} · {o.removed.join(' / ')}</p>}
    {!!o.added.length&&<p>{t('Check interactions','Проверь сочетание эффектов')} · {o.added.join(' / ')}</p>}
    {!!mods.length&&<p className="swapLoss">{t('Unparsed by PoB','PoB не распознал')} · {mods.join(' / ')}</p>}
    {report.skipped.map(r=><small key={r.role+r.set}>{role(r.role)} · {r.set===1?'I':'II'} · {r.reason==='disabled'?t('Skill disabled','Умение выключено'):t('No weapon in save','Нет оружия в XML')}</small>)}
    {report.warnings.map(x=><small key={x}>{x}</small>)}
    <small>{t('Only the selected hits are compared. Verify conditional effects in game.','Сравнение только выбранных умений. Условные эффекты проверь в игре.')}</small>
  </div>
}

export function Drop({item,skills,snapshot,api}:{item:string;skills:string[];snapshot:string;api:Api}){
  const {t}=useText()
  const [clear,pick]=useState(skills.includes('Blade of Night')?'Blade of Night':skills[0])
  const [boss,choose]=useState(skills.includes('Shadow Assault')?'Shadow Assault':skills[1]||skills[0])
  const [data,show]=useState<Report>(),[busy,wait]=useState(false),[error,fail]=useState('')
  async function check(){
    wait(true);fail('');show(undefined)
    try{show(await api('compare_drop',{item,snapshot,clear_skill:clear,boss_skill:boss}) as Report)}
    catch(e){fail(String(e))}finally{wait(false)}
  }
  return <div className="swapPanel">
    <div className="swapForm">
      {[t('Clear','Зачистка'),t('Boss','Босс')].map((x,i)=><label key={i}>{x}
        <select disabled={busy} value={i?boss:clear} onChange={e=>{show(undefined);fail('');(i?choose:pick)(e.target.value)}}>
          {skills.map(s=><option key={s}>{s}</option>)}</select></label>)}
      <button disabled={busy} onClick={check}><ArrowRightLeft size={16}/>{busy?t('Running PoB…','Считаю в PoB…'):t('Compare on my build','Сравнить на моём билде')}</button>
    </div>
    {error&&<p role="alert">{t('Check the save and damage skills. Run Loot again if the save changed.','Проверь сохранение и умения урона. Если XML изменился, запусти разбор лута заново.')} {error}</p>}
    {data&&<Results report={data}/>}
  </div>
}

// Fixed illustrative inputs for the disconnected reader. No native engine runs in a browser.
export function DropExample(){
  const {t}=useText()
  const run=(boss:boolean):Run=>({role:boss?'boss':'clear',skill:boss?'Ethereal Knives':'Blade of Night',
    set:boss?2:1,dps:boss?4400:9450,before:boss?4000:9000,delta:{dps_pct:boss?10:5},
    defence:{},worsened:[],prior:[],shortfalls:{},check_mods:[],removed_supports:[]})
  const runs=[run(false),run(true)]
  return <details className="swapPanel swapSample">
    <summary>{t('Try a ring swap','Пример замены кольца')} · Gale Loop</summary>
    <p>{t('Illustrative values. Compare both slots before trading away a shatter effect or life.',
    'Учебные значения. Сравни оба слота, чтобы не потерять раскол или здоровье.')}</p>
    <Results report={{name:'Gale Loop',warnings:[],skipped:[],options:[
      {slot:'Ring 1',replaces:'Polcirkeln',status:'review',removed:['Enemies Chilled by your Hits can be Shattered as though Frozen'],added:[],runs},
      {slot:'Ring 2',replaces:'Moon Band',status:'review',removed:[],added:[],runs:runs.map(r=>({...r,defence:{Life:[1340,1285]}}))}
    ]}}/>
  </details>
}
