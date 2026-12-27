import React,{useEffect,useState} from 'react'
import {ArrowUpRight,Check,ChevronRight,Diamond,Search,TriangleAlert} from 'lucide-react'
import type {Run} from './plans'
import {reader} from './reader'
import {useText} from './locale'
import './routes.css'

type Step={choice:string;price?:number;state:string;needs:string[];deficits:Record<string,{have:number|null;need:number}>}
type Transition={activation:string[];status:string;first:Step|null;review:Step|null;remaining:number;known:number;unpriced:number;gates:string[]}
type Rule={next?:Step;action?:string;name:string;kind:string;sets?:string;count?:number;slot?:string;role:string;matched:boolean;
  supports?:string[];missing:Record<string,string[]>;alternative?:Rule;price?:number;cheaper?:boolean}
type Report={template?:unknown;transition:Transition;guide:string;patch:string;source?:string;patch_match:boolean|null;ascendancy:string;same_class:boolean;
  steps:Rule[];missing:number;warnings:string[];known_chaos:number;unpriced:number;alternative_chaos:number;
  alternative_unpriced:number;within_budget:boolean|null;nodes:Record<string,{add:number[],remove:number[]}>;nodes_skipped:boolean}
type Edge={from:string;to:string;relation:string;condition:string;reference:string}
type Result={status:string;reason:string;elapsed_ms?:number;version:string;paths:Edge[][];
  hits:{name:string;ru?:string;source:string;evidence:string;kind:string;sets:string[];slots:string[]}[]}
const roman=(s:string)=>s==='12'?'I + II':s==='2'?'II':'I'
const example=JSON.stringify({name:"Dagger route",patch:"1.0",ascendancy:"Infiltrator",required:[
  {kind:"skill",name:"Whirling Blades",supports:["Ricochet II"],sets:"1",price:0,after:["weapon"]},
  {id:"weapon",kind:"base",name:"Storm Dagger",minimum:{dex:70},price:5,alternative:{kind:"base",name:"Charged Dirk",price:1}}]},null,2)

function explain(step:Step,t:(a:string,b:string)=>string){
  const conditions=Object.entries(step.deficits).map(([k,v])=>k+' '+(v.have??'?')+' / '+v.need)
  const labels:Record<string,string>={
    waiting:t('Requires','Сначала')+' '+step.needs.join(' + '),
    requirements:t('Check requirements','Проверь требования')+' · '+conditions.join(', '),
    price:t('Check the price','Уточни цену'),budget:t('Set a limit','Укажи лимит'),
    over_budget:t('Over budget','Не хватает валюты'),ready:t('Within budget','В пределах бюджета'),
    present:t('Already present','Уже есть')}
  return labels[step.state]
}

function TransitionView({value:v}:{value:Transition}){
  const {t}=useText()
  const labels:Record<string,string>={patch:t('confirm patch','подтверди патч'),patch_mismatch:t('patch mismatch','другой патч'),
    ascendancy:t('different ascendancy','другое восхождение'),tree:t('verify tree revision','сверь версию дерева'),
    passives:t('missing passives','не хватает пассивок'),spirit:t('negative free Spirit','дух в минусе'),
    weapons:t('check missing weapon set','проверь пустой комплект оружия'),
    import:t('audit save','проверь импорт'),core:t('core steps left','не собрана основа'),cost:t('total over budget','вся цель дороже лимита')}
  const next=v.first||v.review
  return <div className="journey" aria-live="polite">
    <strong>{v.gates.includes('ascendancy')?t('Check ascendancy first','Сначала проверь восхождение'):
      v.gates.includes('patch_mismatch')?t('Check the guide version','Сверь версию гайда'):
      next?(v.first?t('First affordable step','Первый доступный шаг'):explain(next,t))+' · '+next.choice+
        (next.price!=null?' · '+next.price+' chaos':''):
      v.gates.length?t('Verify activation','Проверь условия запуска'):t('Core checklist complete','Основа собрана')}</strong>
    <p>{t('Core steps left','Осталось для основы')} · {v.remaining} {' / '}{t('Known cost','Известная стоимость')} · {v.known} chaos
      {!!v.unpriced&&' + '+v.unpriced+' '+t('unpriced','без цены')}</p>
    {!!v.gates.length&&<p className="missing">{t('Before switching','До перехода')} · {v.gates.map(k=>labels[k]).join(' · ')}</p>}
    {v.activation.length>0&&<p>{t('Test in game','Проверь в игре')} · {v.activation.join(' / ')}</p>}
    <small>{t('Recheck after each change. Matching the list cannot confirm uptime.','После каждого шага обнови снимок. Совпадение списка не гарантирует постоянную работу механики.')}</small>
  </div>
}

export function Guides({run}:{run:Run}){
  const {t}=useText()
  const [key,set]=useState('kingpin'),[json,input]=useState(example),[patch,change]=useState(''),[budget,limit]=useState('')
  const [data,show]=useState<Report>(),[error,fail]=useState(false),[gaps,filter]=useState(false)
  const [submitted,submit]=useState('')
  const verbs:Record<string,string>={link:t('Link','Связать'),equip:t('Equip','Надеть'),acquire:t('Add skill','Добавить'),assign:t('Assign to set','Назначить')}
  const guide=key==='custom'?submitted:key==='sample'?'sample'+budget:key
  useEffect(()=>{
    let current=true
    show(undefined);fail(false)
    if(guide)run('compare_build',{guide,...patch&&{patch},...budget&&{budget:Number(budget)}})
      .then(v=>{if(current)show(v as Report)}).catch(()=>{if(current)fail(true)})
    return ()=>{current=false}
  },[guide,patch,budget,run])
  return <div className="routeDesk">
    <div className="routeInput">
      <h3>{t('Target build','Целевой билд')}</h3>
      <label>{t('Guide','Гайд')}<select value={key} onChange={e=>{set(e.target.value);filter(false);limit(e.target.value==='sample'?'0':'')}}>
        <option value="kingpin">KingPinUwU · Infinite Eclipse</option>
        <option value="waggle">Waggle · Whirling Blades</option>
        <option value="assassin">Perma Eclipse · Assassin</option>
        {reader&&<option value="sample">{t('Budget example · Eclipse','Пример бюджета · Eclipse')}</option>}
        {!reader&&<option value="custom">{t('Import JSON','Импорт JSON')}</option>}
      </select></label>
      {key==='sample'&&<label>{t('Sample cost of Eclipse is 1 chaos. Set a limit','Учебная цена Eclipse — 1 хаос. Выбери лимит')}
        <select value={budget} onChange={e=>limit(e.target.value)}><option value="0">0 chaos</option><option value="1">1 chaos</option></select></label>}
      {!reader&&key!=='custom'&&!!data?.template&&<button onClick={()=>{
        const text=JSON.stringify(data.template,null,2);input(text);submit(text);set('custom')
      }}>{t('Edit prices and requirements','Изменить цены и требования')}</button>}
      {key==='custom'&&<>
        <small>{t('Add "price" to a step in chaos. Use 0 for an item you own. Omit unknown prices.',
          'Укажи «price» в хаосах для шага. Для уже купленного впиши 0. Неизвестную цену пропусти.')}</small>
        <label>{t('Load a target file','Загрузить файл цели')}<input type="file" accept=".json" onChange={async e=>{
          const f=e.target.files?.[0];if(!f)return
          submit('');input('');fail(false)
          if(f.size>96000){fail(true);return}
          try{input(await f.text())}catch{fail(true)}
        }}/></label>
        <label>{t('Target JSON','JSON цели')}<textarea rows={9} value={json} onChange={e=>{input(e.target.value);submit('')}}/></label>
        <button onClick={()=>submit(json)}>{t('Compare target','Сравнить с целью')}</button>
      </>}
      {!reader&&<div className="routeFields">
        <label>{t('Game patch','Патч игры')}<input placeholder="1.0.1" value={patch} maxLength={14} onChange={e=>change(e.target.value)}/></label>
        <label>{t('Chaos limit','Лимит хаосов')}<input type="number" min="0" value={budget} onChange={e=>limit(e.target.value)}/></label>
      </div>}
      <p>{t('Atlas groups the steps for one version of each guide. Check your active skills and Spirit before changing gear.',
        'Atlas выделяет этапы для одной версии каждого гайда. Перед заменой вещей проверь активные умения и дух.')}</p>
      {data?.source&&<a href={data.source} target="_blank" rel="noreferrer">{t('Read original guide','Открыть гайд')} <ArrowUpRight size={14}/></a>}
    </div>
    {error?<p role="alert">{t('Check the patch, JSON format and price limit.','Проверь патч, формат JSON и лимит цены.')}</p>:
    data?<div className="routeBody">
      <div className="routeLine"><h3>{data.ascendancy} · {data.patch}</h3>
      <button aria-pressed={gaps} onClick={()=>filter(!gaps)}>{gaps?t('Show all','Показать всё'):t('Missing only','Только отличия')}</button></div>
      <TransitionView value={data.transition}/>
      {!data.same_class&&<p className="routeAlert"><TriangleAlert size={16}/> {t('Different ascendancy. Confirm the switch first.','Другое восхождение. Сначала проверь возможность перехода.')}</p>}
      {data.patch_match!==true&&<small>{data.patch_match===false?t('Patch mismatch. Recheck the guide.','Патчи различаются. Сверь гайд.'):t('Game patch unconfirmed','Патч игры не подтверждён')}</small>}
      {data.warnings.length>0&&<p className="routeAlert">{t('Check existing warnings in Audit.','Проверь текущие предупреждения в «Аудите».')}</p>}
      {(['required','optional'] as const).map(role=>{
        const rows=data.steps.filter(r=>r.role===role)
        if(!rows.length)return null
        return <section key={role}><h4>{role==='required'?t('Core setup','Основа'):t('Optional upgrades','Дополнительно')}
          <span>{rows.filter(r=>r.matched).length} / {rows.length}</span></h4>
          <ol>{rows.filter(r=>!gaps||!r.matched).map((r,i)=><li key={i} className={r.matched?'present':'absent'}>
            <div className="stepMark">{r.matched?<Check size={15}/>:<Diamond size={11}/>}</div>
            <div><div className="routeLine"><strong>{r.name}{r.count===2?' × 2':''}</strong>
              <small>{r.slot||({item:t('Item','Предмет'),base:t('Base','База'),skill:t('Skill','Умение')} as Record<string,string>)[r.kind]} · {roman(r.sets||'1')}</small></div>
              {!!r.supports?.length&&<div className="linked">{r.supports.join('  ·  ')}</div>}
              {Object.entries(r.missing).map(([n,names])=><small className="missing" key={n}>{verbs[r.action||'']||t('Missing','Нет')} · {roman(n)} · {names.join(' + ')} {r.price!=null&&' · '+r.price+' chaos'}</small>)}
              {r.next&&r.next.state!=='present'&&<small className="linked">{explain(r.next,t)}</small>}
              {r.alternative&&!r.matched&&<div className="substitute">{t('Alternative','Альтернатива')} · {r.alternative.name}
              {r.alternative.supports?.length?' + '+r.alternative.supports.join(' + '):''}{r.alternative.count===2?' × 2':''} {r.alternative.matched?t('· equipped','· есть'):r.alternative.price!=null?' · '+r.alternative.price+' chaos':t('· check price','· проверь цену')}
              {r.alternative.cheaper&&t(' · lower cost',' · дешевле')}</div>}
            </div></li>)}</ol>
        </section>})}
      {data.missing>0&&data.steps.some(r=>r.alternative)&&<p>{data.unpriced===data.missing&&data.alternative_unpriced===data.missing?t('Core costs unknown. Compare listings in Trade.','Цены основы неизвестны. Сравни предложения в «Трейде».'):
        <>{t('Priced steps','Шаги с ценой')} · {data.known_chaos} chaos · {t('Unpriced','Без цены')} {data.unpriced}
        <br/>{t('With alternatives','С заменами')} · {data.alternative_chaos} chaos · {t('Unpriced','Без цены')} {data.alternative_unpriced}
        {data.within_budget===false&&<span className="missing">{t('Original exceeds limit','Исходный вариант дороже лимита')}</span>}</>}</p>}
      {data.nodes_skipped&&<p>{t('Passive comparison requires a matching tree and patch.','Для сравнения пассивок нужны совпадающие дерево и патч.')}</p>}
      {Object.entries(data.nodes).map(([pool,v])=><details key={pool}><summary>{pool==='common'?t('Shared','Общие'):roman(pool)} · +{v.add.length} / −{v.remove.length}</summary>+ {v.add.join(', ')}<br/>− {v.remove.join(', ')}</details>)}
    </div>:<p role="status">{guide?t('Checking…','Проверяю…'):t('Paste an edited target and compare.','Вставь цель и нажми сравнение.')}</p>}
  </div>
}

export function Evidence({run,demo}:{run:Run;demo:boolean}){
  const {t,language}=useText()
  const samples=Object.keys(reader?.questions||{"How does Winter's Bite enable Herald of Ice?":1,"Polcirkeln and Herald of Ice":1})
  const [q,input]=useState(samples[0]),[mode,choose]=useState('graph')
  const [data,show]=useState<Result>(),[busy,wait]=useState(false),[err,fail]=useState(false)
  async function search(){
    wait(true);fail(false);show(undefined)
    try{show(await run('graph_rag',{question:q,mode}) as Result)}catch{fail(true)}finally{wait(false)}
  }
  const route=data?.paths[0]
  const paths=data?.paths.filter((p,i,all)=>!all.slice(0,i).some(other=>p.every((e,j)=>JSON.stringify(e)===JSON.stringify(other[j]))))||[]
  return <div className="routeDesk">
    <form className="routeInput" onSubmit={e=>{e.preventDefault();search()}}>
      <h3>{t('Check a mechanic','Проверка механики')}</h3>
      <label>{t('Question','Вопрос')}{reader?<select disabled={busy} value={q} onChange={e=>{input(e.target.value);show(undefined)}}>{samples.map(v=><option key={v}>{v}</option>)}</select>:
        <textarea disabled={busy} value={q} rows={4} maxLength={360} onChange={e=>{input(e.target.value);show(undefined)}}/>}</label>
      {!demo&&<label>{t('Retrieval','Поиск')}<select disabled={busy} value={mode} onChange={e=>{choose(e.target.value);show(undefined)}}>
        <option value="graph">GraphRAG</option><option value="guided">{t('Guided','С правилами')}</option><option value="hybrid">{t('Hybrid','Гибридный')}</option></select></label>}
      <button disabled={busy||!q.trim()}><Search size={16}/>{busy?t('Searching…','Поиск…'):t('Find evidence','Найти источники')}</button>
      <p>{demo?t('Synthetic example with lexical search.','Учебный пример с лексическим поиском.'):t('Uses the local index. Set labels come from your save.','Поиск по локальному индексу. Наборы взяты из сохранения.')}</p>
    </form>
    <div className="routeBody" aria-live="polite">
      {err?<p role="alert">{t('Check that your index and the rag extra are installed.','Проверь локальный индекс и пакет rag.')}</p>:
      !data?<h3>{t('Follow a skill from trigger to effect','Проследи путь от условия до эффекта')}</h3>:
      data.status==='abstain'?<p>{t('Insufficient local evidence. Specify a mechanic or check a live source.','Не хватает данных. Уточни механику или проверь внешний источник.')}</p>:<>
        <div className="routeLine"><h3>{t('Source passages','Фрагменты источников')}</h3><small>{demo?t('Example','Пример'):data.version} {data.elapsed_ms!=null&&' · '+data.elapsed_ms+' ms'}</small></div>
        {!!route&&<div className="chain">{route[0].from}{route.map((e,i)=><React.Fragment key={i}><ChevronRight size={15}/>{e.to}</React.Fragment>)}</div>}
        {paths.length>0&&<details><summary>{t('Conditional paths','Пути с условиями')} · {paths.length}</summary>
          {paths.map((path,i)=><div className="routePath" key={i}>{path.map((e,j)=><p key={j}><b>{e.from} → {e.to}</b> · {e.reference}<br/>{e.condition}</p>)}</div>)}</details>}
        {data.hits.map((h,i)=><section key={i}><h4>{language==='ru'&&h.ru||h.name}
          <span>{[h.slots.join(', '),h.sets.map(roman).join(' + ')].filter(Boolean).join(' · ')}</span></h4>
          <p>{h.evidence}</p>
          {!demo&&h.source.startsWith('https://poe2db.tw/us/')&&<a target="_blank" rel="noreferrer" href={h.source}>PoE2DB · {h.name} <ArrowUpRight size={13}/></a>}</section>)}
      </>}
    </div>
  </div>
}
