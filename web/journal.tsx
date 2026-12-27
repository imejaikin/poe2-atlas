import React, {useEffect, useState} from 'react'
import {BookOpen, ChevronDown, ChevronLeft, ChevronRight, Check} from 'lucide-react'
import {useText} from './locale'
import type {Signal} from './prices'

type Entry={kind:'sale'|'estimate'|'market',amount?:number,currency?:string,at:string,
  stale:boolean,note:string,hours?:number,signal?:Signal,projection?:string}
export type History={id:string,exact:Entry[],similar:{name:string,delta:number,events:Entry[]}[]}
export type Api=(tool:string,body:unknown)=>Promise<unknown>
type Item={id:string,name:string,base:string,action?:string,raw?:string,seen:string,events:Entry[]}
type Page={rows:Item[],total:number,summary:{sales:number,currencies:Record<string,{count:number,amount:number}>}}
type Match={id:string;base:string;same_version:boolean;recorded_at:string}
type Saved=History&{status:'saved'|'existing'|'possible_duplicate';match?:Match}

function SalesSummary({summary}:{summary:Page['summary']}){
  const {t}=useText()
  if(!summary.sales)return null
  return <div className="jhTotals" aria-live="polite">
    <span>{t('Confirmed sales','Подтверждённые продажи')} <b>{summary.sales}</b></span>
    {Object.entries(summary.currencies).map(([unit,total])=>
      <span key={unit}><b>{total.amount.toLocaleString(undefined,{maximumFractionDigits:10})}</b> {unit} · {total.count}×</span>)}
  </div>
}

function EntryLine({entry:e,compact=false}:{entry:Entry,compact?:boolean}){
  const {t}=useText()
  const date=new Date(e.at)
  const old=e.stale||Date.now()-date.getTime()>=48*3600000
  const s=e.signal
  const price=e.amount!=null?e.amount+' '+e.currency:s?.target!=null?s.target+' c':''
  return <span className={'jhLine '+e.kind}>
    <b>{e.kind==='sale'?t('Sold','Продано'):e.kind==='market'?
      (e.projection?t('After craft','После крафта'):t('Market estimate','По аналогам')):t('Estimate','Оценка')} {price}</b>
    {s&&<> · {s.samples} {t('asks','лотов')} · {s.sales} {t('comparable sales','сделок по аналогам')}</>}
    {!!s&&!compact&&s.median!=null&&<> · {t('Ask median','Медиана лотов')} {s.median} c</>}
    {!compact&&s?.target!=null&&s.target<1&&<em> · {t('Below 1 chaos','Ниже 1 хаоса')}</em>}
    {!!s&&!compact&&s.sold_median!=null&&<> · {t('Sale median','Медиана сделок')} {s.sold_median} c</>}
    {e.hours!=null&&<> · {e.hours} {t('h on sale','ч в продаже')}</>}
    {' · '}{e.kind==='sale'&&t('Recorded ','Записано ')}<time title={date.toLocaleString()}>{date.toLocaleDateString()}</time>
    {old&&<em> · {t('48h+ · recheck','48 ч+ · перепроверить')}</em>}
    {e.note&&(!compact||!price)&&<span> · {compact?e.note.slice(0,90):e.note}</span>}
    {!compact&&e.projection&&<span> · {e.projection}</span>}
  </span>
}

export function Prior({history:h,brief=false}:{history:History,brief?:boolean}){
  const {t}=useText()
  if(!h.exact.length&&!h.similar.length)return null
  if(brief)return <small>{h.exact.length?<EntryLine entry={h.exact.find(x=>x.kind==='sale')||h.exact[0]} compact/>:
    t('Similar items in journal','Похожие в журнале')+' · '+h.similar.length}</small>
  return <div className="jhPrior">
    {h.exact.length>0&&<b>{t('Same item details','Совпадают характеристики')}</b>}
    {h.exact.map(e=><EntryLine key={e.kind} entry={e}/>)}
    {h.similar.map((x,i)=><div key={i}>
      <b>{t('Similar','Похожий')} · {x.name}</b> · {t('rolls differ by up to','разница роллов до')} {x.delta}%
      {x.events.map(e=><EntryLine key={e.kind} entry={e}/>)}
    </div>)}
  </div>
}

type Shared={api:Api,league:string,changed:(h:History)=>void}
export function RecordPrice({api,league,changed,id}:{id:string}&Shared){
  const {t}=useText()
  const [kind,pick]=useState('sale'),[amount,price]=useState(''),[currency,unit]=useState('chaos')
  const [hours,duration]=useState(''),[note,edit]=useState(''),[status,set]=useState('')
  const [match,duplicate]=useState<Match>()
  const [token,renew]=useState(()=>crypto.randomUUID())
  const busy=status==='busy'
  const number=(s:string)=>Number(s.trim().replace(',','.'))
  async function save(distinct=false){
    if(busy)return
    set('busy')
    try{
      const data=await api('loot_record',{league,item_id:id,kind,currency,token,
        distinct_sale:distinct||undefined,
        amount:amount.trim()?number(amount):undefined,note:note.trim()||undefined,
        hours:kind==='sale'&&hours.trim()?number(hours):undefined}) as Saved
      if(data.status==='possible_duplicate'){
        duplicate(data.match);set('duplicate');return
      }
      duplicate(undefined);price('');edit('');duration('');renew(crypto.randomUUID());set(data.status);changed(data)
    }catch{set('error')}
  }
  return <div className="jhRecord" onChange={()=>{duplicate(undefined);set('')}}>
    <fieldset disabled={busy}>
      <select aria-label={t('Entry type','Тип записи')} value={kind} onChange={e=>pick(e.target.value)}>
        <option value="sale">{t('Confirmed sale','Продано')}</option>
        <option value="estimate">{t('My estimate','Моя оценка')}</option>
      </select>
      <input inputMode="decimal" aria-label={t('Amount','Сумма')} placeholder={t('Price','Цена')} value={amount} onChange={e=>price(e.target.value)}/>
      <select aria-label={t('Currency','Валюта')} value={currency} onChange={e=>unit(e.target.value)}>
        {['chaos','divine','exalted'].map(x=><option key={x}>{x}</option>)}
      </select>
      {kind==='sale'&&<input inputMode="decimal" aria-label={t('Hours to sell','Часов до продажи')} placeholder={t('Hours · optional','Часы · необяз.')} value={hours} onChange={e=>duration(e.target.value)}/>}
      <input className="jhNote" maxLength={1200} aria-label={t('Note','Комментарий')} placeholder={t('Note','Комментарий')} value={note} onChange={e=>edit(e.target.value)}/>
      <button onClick={()=>save()} disabled={status==='duplicate'||(!amount.trim()?kind==='sale'||!note.trim():!(number(amount)>0))||
         (kind==='sale'&&!!hours.trim()&&!(number(hours)>=0))}>
        {busy?'…':kind==='sale'?t('Record sale','Записать продажу'):t('Save estimate','Сохранить оценку')}</button>
    </fieldset>
    {status==='duplicate'&&match&&<div className="jhDuplicate" role="alert">
      <b>{t('Possible duplicate. Nothing saved.','Возможный дубль. Запись не добавлена.')}</b>
      <p>{match.base} · {amount} {currency} · {t('Recorded','Записано')} {new Date(match.recorded_at).toLocaleString()}</p>
      <p>{match.same_version?t('Same item details.','Характеристики совпадают.'):t('Same name and price, different details.','Совпадают название и цена, характеристики отличаются.')}</p>
      <button onClick={()=>{duplicate(undefined);set('');price('');edit('');duration('')}}>{t('Keep one sale','Оставить одну продажу')}</button>
      <button onClick={()=>save(true)}>{t('Record a separate sale','Записать отдельную продажу')}</button>
    </div>}
    {status==='existing'&&<span role="status">{t('Already recorded','Уже записано')}</span>}
    {status==='saved'&&<span role="status"><Check size={14}/> {t('Saved locally','Записано в журнал')}</span>}
    {status==='error'&&<strong role="alert">{t('Save failed. Check price and hours.','Не удалось записать. Проверь цену и часы.')}</strong>}
  </div>
}

export function Journal({league,api,changed,version,label}:{version:number,label:(s:string)=>string}&Shared){
  const {t}=useText()
  const [open,show]=useState(false),[query,search]=useState(''),[sold,sales]=useState(false)
  const [offset,page]=useState(0),[id,select]=useState(''),[data,load]=useState<Page>(),[error,fail]=useState(false)
  const limit=20
  useEffect(()=>{
    if(!open)return
    let cancelled=false
    fail(false)
    const timer=setTimeout(async()=>{
      try{
        const result=await api('loot_history',id?{league,item_id:id}:{league,query:query.trim()||undefined,sold,offset}) as Page
        if(!cancelled)load(result)
      }catch{if(!cancelled)fail(true)}
    },id?0:170)
    return ()=>{cancelled=true;clearTimeout(timer)}
  },[open,league,query,sold,id,offset,version])
  return <section className="jhPanel">
    <button className="jhToggle" aria-expanded={open} onClick={()=>show(!open)}>
      <BookOpen size={18}/>{t('Appraisals and sales','Оценки и продажи')} · {league}<ChevronDown size={16}/>
    </button>
    {open&&<div className="jhBody">
      {id?<button onClick={()=>{load(undefined);select('')}}><ChevronLeft size={15}/>{t('Back to journal','К журналу')}</button>:
        <div className="ltButtons">
          <input type="search" aria-label={t('Search items','Поиск вещей')} maxLength={160} placeholder={t('Name or base','Название или база')} value={query} onChange={e=>{load(undefined);search(e.target.value);page(0)}}/>
          <button aria-pressed={sold} onClick={()=>{load(undefined);sales(!sold);page(0)}}>{t('Sold only','Только продажи')}</button>
          {data&&<small>{t('Items','Вещей')} · {data.total}</small>}
          {offset>0&&<button aria-label={t('Previous','Назад')} onClick={()=>page(offset-limit)}><ChevronLeft size={16}/></button>}
          {data&&offset+limit<data.total&&<button aria-label={t('Next','Далее')} onClick={()=>page(offset+limit)}><ChevronRight size={16}/></button>}
        </div>}
      {!error&&data&&<SalesSummary summary={data.summary}/>}
      {error?<p role="alert">{t('Could not read the journal','Не удалось прочитать журнал')}</p>:!data?<p>…</p>:
       !data.total?<p>{t('No matching items in this league','В этой лиге подходящих записей нет')}</p>:
        data.rows.map(x=>id?<div key={x.id}>
          <h3>{x.name} {x.base!==x.name&&<small>· {x.base}</small>}</h3>
          <details><summary>{t('Item details','Характеристики')}</summary><pre>{x.raw}</pre></details>
          <RecordPrice {...{id,api,league,changed}}/>
          {x.events.map((e,i)=><EntryLine key={i} entry={e}/>)}
        </div>:<button key={x.id} className="jhItem" onClick={()=>{load(undefined);select(x.id)}}>
          <span>{x.name} {x.base!==x.name&&<small> · {x.base}</small>}</span>
          <span>{x.events.length?x.events.map(e=><EntryLine key={e.kind} entry={e} compact/>):
            <small>{x.action&&label(x.action)} · {new Date(x.seen).toLocaleDateString()}</small>}</span>
          <ChevronRight size={15}/>
        </button>)}
    </div>}
  </section>
}
