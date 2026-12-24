import React,{useState} from 'react'
import {ArrowUpRight,ArrowRight,Plus,Scale,Trash2} from 'lucide-react'
import type {Character} from './character'
import {useText} from './locale'
import './plans.css'

export type Run=(tool:string,args:unknown)=>Promise<unknown>
type Node={id:number;name:string;stats:string[]}
type Side={set:number;delta:Record<string,number>;issues:string[];worsened:string[];check_mods?:string[];replaced?:boolean}
type Row={drop?:Node[];add?:Node[];sets:Side[];score?:number;status:string;item?:string;price?:number;index?:number;gold?:number;unknown_requirements?:string[]}
type Report={saved?:string;candidates?:number;verified?:number;exhaustive?:boolean;conditions?:string[]
  assumptions?:string[];observed?:string;reason?:string;results:Row[];base?:{values:Record<string,number>;issues:string[]}[]
  skipped?:{index:number;reason:string}[]}
const slots=['Boots','Gloves','Helmet','Body Armour','Belt','Amulet','Ring 1','Ring 2','Weapon 1','Weapon 2']
const roman=['','I','II']
const blank=()=>({item:'',price:'',gold:''})
const signed=(n:number)=>(n>0?'+':'')+Number(n.toFixed(2))
function sample(trade:boolean,gold:number,price:number):Report{
  const side=(set:number,delta:Record<string,number>)=>({set,delta,issues:[],worsened:[]})
  if(trade)return {results:price>=2&&gold>=900?[{index:1,item:'Frost Trail',price:2,gold:900,status:'sample',
      sets:[1,2].map(n=>side(n,{Life:42,LightningResist:14,dps_pct:0}))}]:[],
    skipped:price<2||gold<900?[{index:1,reason:price<2?'currency':'gold'}]:[]}
  if(gold<500)return {results:[],reason:'budget'}
  return {results:[{drop:[{id:11,name:'Poison Duration',stats:['Poison Duration · +10%']}],
    add:[{id:13,name:'Evasion',stats:['Evasion · +10%']}],
    status:'sample',sets:[side(1,{dps_pct:0}),side(2,{Evasion:82,dps_pct:0})]}]}
}

function Changes({row}:{row:Row}){
  const {t}=useText()
  const keys=[...new Set(row.sets.flatMap(s=>Object.keys(s.delta)))].filter(k=>k!=='TotalDPS')
  const labels:Record<string,string>={dps_pct:'TotalDPS %',TotalPoisonDPS:t('Poison DPS','Урон яда/с'),
    Life:t('Life','Здоровье'),LightningResist:t('Lightning res.','Сопр. молнии'),ChaosResist:t('Chaos res.','Сопр. хаосу')}
  return <div className="pair">
    <strong>{t('Change','Изменение')}</strong><b>{t('Set I','Набор I')}</b><b>{t('Set II','Набор II')}</b>
    {keys.map(k=><React.Fragment key={k}><span>{labels[k]||k}</span>{row.sets.map(s=>{
      const n=s.delta[k]||0, good=k==='ManaCost'||k.startsWith('Req')?-n:n
      return <b key={s.set} className={good>0?'gain':good<0?'loss':''}>{s.replaced===false?'—':signed(n)}</b>
    })}</React.Fragment>)}
  </div>
}

export function Plans({data,mode,run}:{data:Character;mode:'trade'|'respec';run:Run}){
  const {t}=useText()
  const trade=mode==='trade'
  const skills=data.skills.map(s=>s.name).filter((n,_,all)=>all.filter(x=>x===n).length===1)
  const [skill,pick]=useState(skills.find(n=>!n.startsWith('Herald')&&data.skills.some(s=>s.name===n&&s.supports.length>=2))||skills[0]||'')
  const [pool,allocate]=useState('common'),[metric,rank]=useState('dps'),[count,points]=useState(1)
  const [force,enable]=useState(false),[share,mirror]=useState(false),[blind,disable]=useState(false)
  const [refund,cost]=useState(data.demo?'500':''),[gold,wallet]=useState(data.demo?'1500':'')
  const [budget,pay]=useState(data.demo?'2':''),[currency,unit]=useState('chaos')
  const [league,location]=useState('Conquerors of Wraeclast'),[slot,wear]=useState('Boots')
  const [base,exact]=useState(''),[set,target]=useState('1')
  const [filters,adjust]=useState<Record<string,string>>({movement:'30',life:'80',chaos_res:'15',lightning:'',cold:'',fire:'',intelligence:''})
  const [offers,change]=useState([blank()]),[observed,stamp]=useState('')
  const [url,link]=useState(''),[waiting,busy]=useState(false),[error,fail]=useState('')
  const [report,save]=useState<Report>()
  const [tab,view]=useState('search')
  const search=trade&&tab==='search'
  const current=data.demo?sample(trade,+gold,+budget):report
  const filterNames:Record<string,string>={movement:t('Move speed %','Скорость %'),life:t('Life','Здоровье'),
    lightning:t('Lightning res.','Сопр. молнии'),chaos_res:t('Chaos res.','Сопр. хаосу'),
    cold:t('Cold res.','Сопр. холоду'),fire:t('Fire res.','Сопр. огню'),intelligence:t('Intelligence','Интеллект')}
  const labels:Record<string,string>={currency:t('Currency limit','Лимит валюты'),gold:t('Gold limit','Лимит золота'),
    level:t('Level required','Не хватает уровня'),item:t('Item text','Текст предмета'),class:t('Slot mismatch','Не тот слот')}
  const input=(name:string,value:string,set:(v:string)=>void,max=1e12,required=true)=>
    <label key={name}>{name}<input required={required} min="0" max={max} step="1" type="number" placeholder="0" value={value}
      onChange={e=>set(e.target.value)}/></label>
  const flag=(name:string,value:boolean,set:(v:boolean)=>void)=>
    <label className="flag"><input type="checkbox" checked={value} onChange={e=>set(e.target.checked)}/>{name}</label>
  const reset=()=>{save(undefined);fail('');link('')}
  async function submit(e:React.FormEvent){
    e.preventDefault()
    if(waiting||data.demo)return
    busy(true);reset()
    const common={skill,force,share_weapons:share,disable_blind:blind,gold:+gold}
    const query={league,slot,budget:+budget,currency}
    try{
      const payload=search?{...query,...(base?{base}:{}),...Object.fromEntries(Object.entries(filters)
        .filter(([k,v])=>v&&+v&&(k!=='movement'||slot==='Boots')).map(([k,v])=>[k,+v]))}
        :trade?{...common,...query,weapon_slot_set:+set,observed:new Date(observed).toISOString(),
          offers:offers.map(o=>({item:o.item,price:+o.price,gold:+o.gold}))}
        :{...common,mode:pool,count,metric,refund_gold:+refund}
      const res=await run(search?'trade_search':trade?'compare_offers':'respec',payload) as Report&{url?:string}
      if(res.saved!==data.saved)throw Error('changed')
      if(res.url)link(res.url)
      else save(res)
    }catch(err){
      fail(err instanceof Error&&err.message==='changed'?t('Save changed. Refresh Character.','Сохранение изменилось. Обнови персонажа.'):
        t('Check the skill, set assignments, weapons, item text and local PoB installation.','Проверь умение, привязки, оружие, текст вещи и установку PoB.'))
    }finally{busy(false)}
  }
  return <div className="plans">
    <form onSubmit={submit} onChange={reset}><fieldset disabled={waiting}>
      <h2>{trade?t('Find an upgrade','Подобрать вещь'):t('Move passive points','Перенести очки')}</h2>
      {data.demo?<p>{trade?t('Example boots cost 2 chaos and 900 gold. Try a smaller budget.','Пример сапог за 2 хаоса и 900 золота. Попробуй уменьшить бюджет.'):
        t('Illustration of one refund on set II at 500 gold.','Пример сброса одного очка во II наборе за 500 золота.')}</p>:
        trade&&<div className="switch">{['search','compare'].map((v,i)=><button type="button" key={v} aria-pressed={tab===v}
          onClick={()=>{view(v);reset()}}>{i?t('Compare offers','Сравнить'):t('Filters','Фильтры')}</button>)}</div>}
      {trade&&<>
        {!data.demo&&<><label>{t('League','Лига')}<input required value={league} onChange={e=>location(e.target.value)}/></label>
        <div className="two"><label>{t('Slot','Слот')}<select value={slot} onChange={e=>{
          wear(e.target.value);exact('');adjust({movement:'30',life:e.target.value==='Boots'?'80':'',chaos_res:e.target.value==='Boots'?'15':'',lightning:'',cold:'',fire:'',intelligence:''})
        }}>{slots.map(x=><option key={x}>{x}</option>)}</select></label>
        <label>{t('Currency','Валюта')}<select value={currency} onChange={e=>unit(e.target.value)}>
          {['chaos','exalted','divine'].map(x=><option key={x}>{x}</option>)}</select></label></div>
        <small>{t('Equipped','Надето')} · {data.gear[slot]?.name||'—'}</small></>}
        <label>{t('Price limit','Лимит цены')} · {currency}<input required type="number" min={search&&!data.demo?'0.01':'0'} max="1000000000" step=".01" value={budget} onChange={e=>pay(e.target.value)}/></label>
        {search&&!data.demo&&<>
          <label>{t('Exact base (optional)','База (необязательно)')}<input value={base} onChange={e=>exact(e.target.value)}/></label>
          <small>{t('Minimum values','Минимумы')} · {t('level up to','уровень до')} {data.level}</small>
          <div className="two">{Object.keys(filters).filter(k=>k!=='movement'||slot==='Boots').map(k=>
            input(filterNames[k],filters[k],v=>adjust({...filters,[k]:v}),999,false))}</div>
        </>}
      </>}
      {!trade&&!data.demo&&<>
        <div className="two">
          <label>{t('Point pool','Очки')}<select value={pool} onChange={e=>allocate(e.target.value)}>
            <option value="common">{t('Shared','Общие')}</option><option value="1">I</option><option value="2">II</option></select></label>
          <label>{t('Refunds','Сбросить')}<select value={count} onChange={e=>points(+e.target.value)}><option>1</option><option>2</option></select></label>
        </div>
        <label>{t('Rank by','Цель')}<select value={metric} onChange={e=>rank(e.target.value)}>
          {['TotalDPS','CombinedDPS','Poison DPS','Life','Energy shield','Evasion'].map((x,i)=><option key={x} value={['dps','combined','poison','life','es','evasion'][i]}>{x}</option>)}</select></label>
        {input(t('Gold per refund','Золото за очко'),refund,cost)}
      </>}
      {(!search||data.demo)&&input(t('Available gold','Доступно золота'),gold,wallet)}
      {!data.demo&&!search&&<>
        <label>{t('Skill for both sets','Умение для обоих наборов')}<select required value={skill} onChange={e=>pick(e.target.value)}>{skills.map(n=><option key={n}>{n}</option>)}</select></label>
        <small>{t('Enabled in save','Включено в XML')} · {data.skills.find(s=>s.name===skill)?.sets.map(k=>roman[+k]).join(' + ')||'—'}</small>
        {flag(t('Use both set I weapons on II','Перенести оба оружия I во II'),share,mirror)}
        {flag(t('Simulate skill on both sets','Включить умение на обоих'),force,enable)}
        {flag(t('Clear enemy blinded flag','Снять флажок ослепления'),blind,disable)}
        {trade&&<>
          {slot.startsWith('Weapon')&&!share&&<label>{t('Replace on set','Заменить на наборе')}<select value={set} onChange={e=>target(e.target.value)}><option value="1">I</option><option value="2">II</option></select></label>}
          <label>{t('Prices checked (local time)','Цены проверены (местное время)')}<input required type="datetime-local" value={observed} onChange={e=>stamp(e.target.value)}/></label>
          {offers.map((offer,i)=>{
            const patch=(k:string,v:string)=>change(offers.map((x,j)=>j===i?{...x,[k]:v}:x))
            return <div className="offer" key={i}>
              <label>{t('Item text in English','Текст предмета на английском')} #{i+1}<textarea required maxLength={5000} value={offer.item} onChange={e=>patch('item',e.target.value)} placeholder="Item Class: Boots"/></label>
              <div className="two"><label>{currency}<input type="number" required min="0" step=".01" value={offer.price} onChange={e=>patch('price',e.target.value)}/></label>
              {input(t('Gold fee','Комиссия'),offer.gold,v=>patch('gold',v))}</div>
              {offers.length>1&&<button type="button" onClick={()=>{change(offers.filter((_,j)=>i!==j));reset()}}><Trash2 size={14}/>{t('Remove','Убрать')}</button>}
            </div>})}
          {offers.length<6&&<button type="button" onClick={()=>{change([...offers,blank()]);reset()}}><Plus size={16}/>{t('Add offer','Ещё вещь')}</button>}
        </>}
      </>}
      {!data.demo&&<button type="submit" className="calculate"><Scale size={17}/>{waiting?t('Working…','Считаю…'):search?t('Build trade link','Создать ссылку'):t('Run both sets','Рассчитать оба набора')}</button>}
    </fieldset></form>
    <section aria-live="polite">
      <h2>{data.demo?t('Illustrative results','Учебный пример'):search?t('Official trade','Официальный трейд'):t('Paired comparison','Сравнение наборов')}</h2>
      {error&&<p role="alert">{error}</p>}
      {waiting&&<p>{t('Preparing results…','Готовлю результаты…')}</p>}
      {url&&<a href={url} target="_blank" rel="noreferrer">{t('Open filtered search','Открыть поиск')} <ArrowUpRight size={17}/></a>}
      {!current&&!waiting&&!error&&<p>{search?t('Build a search, check the filters on the site, then paste selected listings under Compare offers. Weapon searches use daggers. No orders are placed.',
        'Создай поиск, сверь фильтры на сайте и вставь выбранные вещи в «Сравнить». Для оружия ищем кинжалы. Покупки остаются за тобой.'):
        trade?t('Compare up to six rare or unique items. Use one currency and enter gold separately.','До шести редких или уникальных вещей в одной валюте. Комиссию укажи отдельно.'):
        t('Atlas preserves the point split and checks both trees. Enter the refund quote from the game. Changes are simulated in memory.',
          'Atlas сохраняет число очков каждого набора и проверяет обе ветки. Введи цену сброса из игры. Сохранение не меняется.')}</p>}
      {search&&!data.demo&&data.gear[slot]&&<div className="tradeSlot">
        <div>{data.art[slot]&&<img src={data.art[slot]} alt=""/>}
          <div><small>{t('Equipped in the save','В сохранении')}</small><strong>{data.gear[slot].name}</strong>
          <small>{data.gear[slot].base}</small></div></div>
        {data.gear[slot].mods.map((x,i)=><div key={i}>{x}</div>)}
        <p>{t('Check socketed runes and attribute losses before replacing this slot.','Перед заменой проверь руны и потери характеристик.')}</p>
      </div>}
      {current&&<>
        {current.candidates!==undefined&&<p>{fmtCount(current.candidates)} {t('routes','вариантов')} · {current.verified} {t('replayed','пересчитано')}{!!current.verified&&!current.exhaustive&&t(' (shortlist)',' (отбор)')} · {+refund*count} {t('gold','золота')}</p>}
        {current.reason&&<p>{current.reason==='budget'?t('Not enough gold','Недостаточно золота'):t('No connected exchange','Нет связного варианта')}</p>}
        {current.observed&&<p>{league} · {new Date(current.observed).toLocaleString()}</p>}
        {current.conditions?.map(c=><small key={c}>{c==='conditionEnemyBlinded'?t('Enemy blinded in PoB','В PoB включено ослепление врага'):c}</small>)}
        {current.assumptions?.map(c=><small key={c}>{c.startsWith('Set II')?t(c,'Для II набора взято оружие из I'):c.startsWith('Enemy')?t(c,'Флаг ослепления снят'):t(c,'Умение включено для расчёта на наборе '+c.slice(-2,-1))}</small>)}
        {!!current.base?.length&&<div className="baseline">{current.base.map((b,i)=><div key={i}><strong>{roman[i+1]} · {Number(b.values.TotalDPS.toFixed(2))} DPS</strong>
          <div>{t('Saved issues','До замены')} · {b.issues.join(', ')||'—'}</div></div>)}</div>}
        {current.skipped?.map(x=><p key={x.index}>#{x.index} · {labels[x.reason]||x.reason}</p>)}
        {current.verified===0&&!!current.candidates&&<p>{t('PoB did not confirm these allocations.','PoB не подтвердил распределения.')}</p>}
        {current.results.map((r,i)=><article key={i}>
          <div className="verdict"><strong>{trade?'#'+r.index+' '+r.item:'#'+(i+1)+' · '+(data.demo?'II':metric+' '+signed(r.score||0)+'%')}</strong>
            <small>{r.status==='blocked'?t('Blocked','Недоступно'):r.status==='review'?t('Review','Перепроверить'):r.status==='sample'?t('Example','Пример'):t('Checked','Проверено')}</small></div>
          {trade?<p>{r.price} {currency} · {r.gold} {t('gold','золота')}</p>:
            <div className="routePair">{[r.drop,r.add].map((side,j)=><React.Fragment key={j}>
              {!!j&&<ArrowRight size={16}/>}<div>{side?.map(n=><div key={n.id}><strong>{j?'+':'−'} {n.name} #{n.id}</strong>
                {n.stats.map(s=><small key={s}>{s}</small>)}</div>)}</div></React.Fragment>)}</div>}
          <Changes row={r}/>
          {r.sets.map(s=><React.Fragment key={s.set}>{!!s.worsened.length&&<p className="loss">{roman[s.set]} · {s.worsened.join(', ')}</p>}
            {s.check_mods?.map((m,k)=><small key={k}>{roman[s.set]} · {m}</small>)}</React.Fragment>)}
          {r.unknown_requirements?.map((m,k)=><small key={k}>{m}</small>)}
        </article>)}
        {!data.demo&&<p>{t('One skill only. Check conditions, poison and other skills before spending.','Расчёт одного умения. Проверь условия, яд и другие умения до траты валюты.')}</p>}
      </>}
    </section>
  </div>
}
function fmtCount(n:number){return n.toLocaleString()}
