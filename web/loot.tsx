import React, { useState } from 'react'
import { Copy, Download, FileUp, Hammer, Search } from 'lucide-react'
import { useText } from './locale'
import { blank, evidence, median, readAsks, type Quote, type Signal } from './prices'
import {Comparison, Forecast, type Route, type Trial} from './recraft'
import './loot.css'
import {Drop} from './drop'
import {Journal,Prior,RecordPrice,type Api,type History} from './journal'

type Values = Record<string, number>
type Row = {
  candidate?:string,history?:History,
  routes?:Route[],
  profile?:{role:string,fit:string,core:string[],extra:string[],secondary:string[],missing:Values[]},
  iron?:{status:string,replace?:string},
  index:number, name:string, base?:string, action:string, reason:string, stats?:Values,
  craft?:{essence:string, roll:string, projected:Values, essence_chaos?:number}, trade?:string, same_as?:number,
  item_key?:string, base_trade?:string, broad_trade?:string,
  space?:{prefix:number,suffix:number}, ilvl?:number, unknown?:number, tab:string, date:string,
  equipped?:Record<string,{name:string,stats:Values,unmet:string[]}>
}
type Report = {snapshot?:string,skills?:string[],saved:string,demo:boolean,league:string,total:number,counts:Values,rows:Row[],iron_search?:string,history_unavailable?:boolean,
  exchange?:{partial?:boolean,status:string,checked?:string,chaos_per_unit?:Values}}
type Pair = [string,string]
const labels:Record<string,Pair> = {
  recraft:['Recraft','Докрафт'],all:['All','Все'],craft:['Essence bases','Под эссенции'], compare:['Compare','Сравнить'],
  caster:['Spell wand','Жезл для чар'],more_spell:['More spell %','Больше урона чар %'],
  physical_dagger:['Physical dagger','Физический кинжал'],minions:['Minion support','Поддержка приспешников'],
  mapping_boots:['Mapping boots','Ботинки для карт'],melee_build:['Melee attacks','Ближний бой'],
  attack_ring:['Attack ring','Кольцо для атак'],spirit_gear:['Spirit gear','Экипировка с духом'],
  ignite_build:['Ignite','Поджог'],elemental_build:['Elemental hits','Стихийные удары'],
  strong:['Strong synergy','Сильная связка'],solid:['Core covered','База собрана'],
  mixed:['Partial synergy','Частичная связка'],weak_fit:['Weak synergy','Слабая связка'],synergy:['Matching mods','Совместимые моды'],
  mana_flat:['Mana','Мана'],mana_kill:['Mana on kill','Мана за убийство'],life_kill:['Life on kill','Жизнь за убийство'],
  life_hit:['Life on hit','Жизнь за удар'],decay:['Decay %','Decay %'],spell_crit:['Spell crit %','Крит чар %'],
  crit:['Crit %','Крит %'],crit_bonus:['Critical bonus %','Крит. урон %'],charm_slots:['Charm slots','Слоты оберегов'],
  all_spells:['All spell levels','Ур. всех чар'],spell_damage_inc:['Increased spell %','Увел. урон чар %'],
  lightning_spells:['Lightning spells','Ур. чар молнии'],cold_spells:['Cold spells','Ур. чар холода'],
  fire_spells:['Fire spells','Ур. чар огня'],chaos_spells:['Chaos spells','Ур. чар хаоса'],
  minion_levels:['Minion levels','Ур. приспешников'],ally_damage:['Ally damage %','Урон союзников %'],
  ally_crit:['Ally crit bonus %','Крит. урон союзников %'],ally_res:['Ally res %','Резисты союзников %'],
  ignite:['Ignite %','Поджог %'],flammability:['Flammability %','Горючесть %'],herald:['Herald %','Герольды %'],
  impale_limit:['Max impales','Макс. проколов'],melee_damage:['Melee damage %','Урон в ближнем бою %'],
  elemental:['Elemental damage %','Урон стихиями %'],fire_damage:['Fire damage %','Урон огнём %'],
  cold_damage:['Cold damage %','Урон холодом %'],lightning_damage:['Lightning damage %','Урон молнией %'],
  chaos_damage:['Chaos damage %','Урон хаосом %'],
  cast_speed_inc:['Cast speed %','Скорость каста %'],physical_spells:['Physical spells','Ур. физических чар'],
  sell:['Check price','На продажу'],review:['Review','Проверить'],skip:['Pass','Пропустить'],
  vendor:['NPC candidates','К NPC?'],invalid:['Unreadable','Ошибки'],
  unidentified:['Identify first','Сначала опознай'],unique:['Check rolls on trade','Проверь роллы на трейде'],
  special:['Outside gear rules','Нет подходящего правила'],dagger:['Physical DPS / skill levels','Физ. DPS и уровни'],
  multiple:['Several strong stats. Simulate first.','Несколько сильных модов. Проверь в PoB.'],
  requirements:['Check slot and requirements','Проверь слот и требования'],unknown:['Check unscored modifiers','Проверь неучтённые моды'],
  weapon:['Check the weapon manually','Проверь оружие вручную'],filler:['Low defences, no life or Spirit','Слабая защита, нет жизни и духа'],
  pair:['No supported pair','Нет подходящей пары модов'],weak:['Few useful stats','Мало полезных статов'],
  no_speed:['No run speed, prefixes full','Нет скорости бега, префиксы заняты'],
  defence:['High life or Spirit and useful stats','Жизнь или дух и полезные статы'],
  format:['Check item text','Проверь текст вещи'], physical:['Physical damage','Физ. урон'],
  life:['Life','Жизнь'],life_flat:['Life','Жизнь'],move_speed:['Move %','Бег %'],energy_shield:['ES','ЭЩ'],
  spirit:['Spirit','Дух'],chaos_res:['Chaos %','Хаос %'],cold_res:['Cold %','Холод %'],fire_res:['Fire %','Огонь %'],
  lightning_res:['Lightning %','Молния %'],attack_speed_inc:['Attack speed %','Атаки %'],phys_inc:['Physical %','Физ. %'],
  melee_levels:['Melee levels','Ур. ближнего боя'],attack_levels:['Attack levels','Ур. атак'],
  phys_avg:['Avg. phys','Сред. физ.'],rarity:['Rarity %','Редкость %'], pdps:['pDPS','pDPS'],
  str_flat:['Str','Сила'],dex_flat:['Dex','Ловкость'],int_flat:['Int','Интеллект'],evasion:['EV','Уклонение'],armour:['Armour','Броня']
}
const example = `Item Class: Boots
Rarity: Magic
Cheetah's Sample Boots of the Volcano
--------
Item Level: 80
--------
{ Prefix Modifier "Cheetah's" (Tier: 2) }
30% increased Movement Speed
{ Suffix Modifier "of the Volcano" (Tier: 3) }
+35(31-35)% to Fire Resistance
Item Class: Body Armours
Rarity: Rare
Sample Coat
Example Jacket
--------
Evasion Rating: 310
Item Level: 76
--------
+36% to Fire Resistance
+39% to Lightning Resistance`
const patterns = ['"30% increased movement speed|35% increased movement speed"', '"to spirit|to chaos resistance"', '"1[0-9][0-9]% increased physical damage|level of all melee skills"']
async function content(file: File) {
  const raw = await file.text()
  if (!file.name.toLowerCase().endsWith('.json')) return raw.trim()
  const data = JSON.parse(raw)
  const entries = Array.isArray(data) ? data : data?.saved_items ?? data?.items
  if (!Array.isArray(entries)) throw Error()
  return entries.filter(x=>!x?.demo).map(x=>{
    const value = typeof x==='string'?x:x?.raw
    if(typeof value!=='string' || !value.trim()) throw Error()
    return value.trim()
  }).join('\n')
}

type Run=(a:unknown)=>Promise<unknown>
function Margin({row,quote,rates,update,evaluate,remember}:{row:Row,quote:Quote,rates?:Values,update:(value:Quote)=>void,evaluate:Run,remember?:(args:unknown)=>Promise<History>}) {
  const {t,fmt}=useText()
  const [warning,warn]=useState('')
  const essence=row.craft?.essence_chaos
  const result=quote.signal
  const args=evidence(quote,!!row.craft,essence)
  const money=(n:number)=>fmt(n,3).replace(/([.,]\d*?)0+$/,'$1').replace(/[.,]$/,'')+' c'
  React.useEffect(()=>{
    if(!args||result)return
    let cancelled=false
    const id=setTimeout(async()=>{
      try{
        const signal=remember?(await remember(args)).exact.find(e=>e.kind==='market')!.signal!:await evaluate(args) as Signal
        if(!cancelled)update({...quote,signal})
      }catch{if(!cancelled)warn(t('Price check failed. Check inputs.','Проверь данные для оценки.'))}
    },remember?500:180)
    return ()=>{cancelled=true;clearTimeout(id)}
  },[quote])
  function change(field:'values'|'cost'|'sales',value:string,ages?:Quote['ages']){
    warn('')
    update({...quote,[field]:value,at:Date.now(),signal:undefined,ages:field==='values'?ages:quote.ages})
  }
  function paste(e:React.ClipboardEvent,field:'values'|'cost'){
    e.preventDefault()
    const ages:Quote['ages']=[]
    const asks=readAsks(e.clipboardData.getData('text/plain'),rates,ages)
    if(field==='cost'&&!essence&&asks.length>1){
      change(field,'')
      warn(t('Enter one total including essence.','Укажи одну сумму с учётом эссенции.'))
      return
    }
    if(!asks.length||(field==='cost'&&asks.length===2)||(asks[0]===0&&(field!=='cost'||asks.length!==1))){
      change(field,'')
      warn(t('Check prices and rates. Paste Chaos numbers or at least three comparable asks.','Проверь цены и курсы. Вставь числа в хаосах или хотя бы три сопоставимых лота.'))
      return
    }
    change(field,field==='cost'?String(Number(median(asks).toFixed(8))):asks.join(' '),ages)
  }
  return <div className="ltMoney">
    <div className="ltInputs">
      <label>{row.routes?.length?t('Current gear · comparable asks in Chaos','Как есть · цены похожих вещей в хаосах'):
        t('Finished gear · paste results or Chaos prices','Готовая вещь · вставь выдачу или цены в хаосах')}
        <input placeholder="5 6 7" value={quote.values} onPaste={e=>paste(e,'values')} onChange={e=>change('values',e.target.value)}/></label>
      <label>{t('Recent completed sales · optional, Chaos','Недавние сделки · если известны, в хаосах')}
        <input placeholder={t('Only actual sales','Только проданные вещи')} value={quote.sales} onChange={e=>change('sales',e.target.value)}/></label>
      {row.craft&&<label>{essence?t('Base + extras · Chaos, exclude essence','База + прочее · хаосы без эссенции'):t('All costs incl. essence · Chaos','Все затраты с эссенцией · хаосы')}
        <input inputMode="decimal" placeholder="3" value={quote.cost} onPaste={e=>paste(e,'cost')} onChange={e=>change('cost',e.target.value)}/>
        <small>{essence?t('Paste 3+ base prices for their median, or enter cost.','Вставь 3+ цены базы для медианы или укажи затраты.'):t('Enter one total manually.','Введи полную сумму вручную.')}</small></label>}
    </div>
    <div aria-live="polite" className="ltVerdict">{warning?<strong>{warning}</strong>:!result?
      (args?'…':t('Demand unknown. Enter 3+ comparable prices.','Спрос неизвестен. Вставь от трёх сопоставимых цен.')):
      <>{result.target!==null?<b>{t('Test price','Пробная цена')} · {money(result.target)}</b>:
        <strong>{t('Too few comparable prices','Мало сопоставимых цен')}</strong>}
      {remember&&<small>{t('Comparison saved locally','Сравнение в журнале')}</small>}
      {result.median!==null&&<p>{t('Asks','Лотов')} {result.samples} · {t('Median','Медиана')} {money(result.median)}</p>}
      {result.gap&&<p>{t('Price jump after','Скачок цены после лотов')} · {result.cheap_count}</p>}
      {!!result.dated&&<p>{t('Cheapest asks aged 48h+','Из дешёвых висят 48 ч и дольше')} · {result.stale}/{result.dated}</p>}
      {result.stale>=2&&<strong>{t('Slow listings at the floor','Залежавшиеся лоты даже по низу рынка')}</strong>}
      {result.sold_median!==null&&<p>{t('Sales','Сделок')} {result.sales} · {t('Median','Медиана')} {money(result.sold_median)}</p>}
      <p>{result.sales>=3?t('Sales observed. Turnover unknown.','Есть сделки. Скорость продаж неизвестна.'):
        result.sales?t('Limited sales data','Мало сделок для оценки спроса'):t('Demand unconfirmed · asks only','Спрос не подтверждён · только объявления')}</p>
      {result.margin!==null&&<><p>{t('Pricing basis','Для расчёта')} {money(result.basis!)} · {t('Break-even','Окупаемость')} {money(args!.cost!)}</p>
        <b>{t('Potential margin','Возможная маржа')} {money(result.margin)}</b>
        {result.decision==='skip'?<strong> · {t('Skip craft','Не крафтить')}</strong>:result.decision==='review'&&
          <strong> · {t('Check demand before spending','Проверь спрос до крафта')}</strong>}</>}
      </>}
      {!!quote.at&&<small>{new Date(quote.at).toLocaleTimeString()} · <button onClick={()=>{warn('');update(blank)}}>{t('Reset prices','Сбросить цены')}</button></small>}
    </div>
  </div>
}

export function Loot({run,personal,evaluate,api}:{run:Run,personal:boolean,evaluate:Run,api:Api}){
  const {t,fmt}=useText()
  const [text,edit]=useState(''), [league,setLeague]=useState('Conquerors of Wraeclast')
  const [report,set]=useState<Report>(), [error,fail]=useState(''), [busy,wait]=useState(false)
  const [filter,choose]=useState('all'), [search,find]=useState(''), [copied,mark]=useState('')
  const [sample,flag]=useState(false)
  const [quotes,price]=useState<Record<string,Quote>>({})
  const [trials,saveTrial]=useState<Record<string,Trial>>({})
  const [selected,selectRoute]=useState<Record<number,string>>({})
  const [online,toggle]=useState(true)
  const [logging,enable]=useState(true),[version,refresh]=useState(0)
  function changed(h:History){
    refresh(n=>n+1)
    set(prev=>prev&&({...prev,rows:prev.rows.map(r=>r.history?.id===h.id?{...r,history:h}:r)}))
  }
  const [now,tick]=useState(Date.now)
  React.useEffect(()=>{
    const id=setInterval(()=>tick(Date.now()),30000)
    return ()=>clearInterval(id)
  },[])
  const market=report?.exchange
  const stale=!!market?.checked && now-Date.parse(market.checked)>=3600000
  const rates=stale?undefined:market?.chaos_per_unit
  const key=(r:Row)=>[personal,sample,logging,r.index,r.item_key,r.craft?.essence_chaos??'total'].join('/')
  function quote(r:Row){
    const q=quotes[key(r)]
    return q&&now-q.at<1800000&&!stale?q:blank
  }
  const calc=(r:Row)=>quote(r).signal
  function trial(r:Row,route:Route){
    const value=trials[r.index+'/'+route.id]
    if(!value||now-value.at>=1800000||stale)return undefined
    if(value.signature&&!value.fields.as_is?.trim()&&JSON.parse(value.signature).as_is!==calc(r)?.target)
      return {...value,signature:undefined,result:undefined}
    return value
  }
  const label=(k:string)=>labels[k]?t(...labels[k]):k
  const role=(k:string)=>k==='defence'?t('Defences','Защита'):label(k)
  const fit=(k:string)=>label(k==='weak'?'weak_fit':k)
  const rank=(r:Row)=>['strong','solid','mixed','weak',''].indexOf(r.profile?.fit||'')
  const print=(s?:Values)=>Object.entries(s||{}).map(([k,v])=>label(k)+' '+fmt(v,1).replace(/[.,]0$/,'')).join('  ·  ')
  const reset=()=>{saveTrial({});selectRoute({});set(undefined);fail('');choose('all');find('');flag(false)}
  async function submit(saved=false){
    reset();wait(true)
    try{
      const data=await run({...(saved?{saved:true}:{text}),...(league.trim()?{league:league.trim()}:{}),
        history:personal&&logging&&(saved||!text.includes(example)),
        ...(personal&&online&&league.trim()?{exchange:true}:{})}) as Report
      tick(Date.now())
      price(old=>Object.fromEntries(Object.entries(old).filter(([,q])=>Date.now()-q.at<1800000)))
      flag(!saved&&text.includes(example))
      set(data)
      refresh(n=>n+1)
    }catch{fail(t('Check the batch, league, and PoB save. Up to 576 items.','Проверь текст, лигу и сохранение PoB. Максимум 576 вещей.'))}
    finally{wait(false)}
  }
  async function add(files:File[]){
    if(!files.length||busy)return
    wait(true)
    try{
      if(files.length>576||files.reduce((n,f)=>n+f.size,0)>4000000)throw Error()
      const next=[text,...await Promise.all(files.map(content))].filter(Boolean).join('\n')
      if(next.length>1000000||!next.trim())throw Error()
      reset();edit(next)
    }catch{fail(t('Use UTF-8 TXT or JSON with item text. Nothing added.','Нужны TXT в UTF-8 или JSON с текстами предметов. Файлы не добавлены.'))}
    finally{wait(false)}
  }
  const candidates=(report?.rows||[]).filter(r=>r.iron?.status==='review')
  const upgrades=(report?.rows||[]).filter(r=>r.routes?.length)
  const known=(report?.rows||[]).filter(r=>r.history&&(r.history.exact.length||r.history.similar.length))
  const rows=(filter==='known'?known:filter==='iron'?candidates:filter==='routes'?upgrades:report?.rows||[]).filter(r=>(['all','known','iron','routes'].includes(filter)||r.action===filter)&&
    [r.name,r.base,r.tab,r.routes?.flatMap(x=>Object.keys(x.materials)).join(" "),r.craft?.essence,r.profile&&role(r.profile.role),r.profile&&fit(r.profile.fit),print(r.stats)].join(' ').toLowerCase().includes(search.trim().toLowerCase()))
    .sort((a,b)=>Object.keys(report!.counts).indexOf(a.action)-Object.keys(report!.counts).indexOf(b.action)||rank(a)-rank(b))
  function download(){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([JSON.stringify({...report,snapshot:undefined,skills:undefined,rows:rows.map(r=>({...r,candidate:undefined,routes:r.routes?.map(x=>({...x,simulation:trial(r,x)})),estimate_chaos:calc(r),cost_chaos:evidence(quote(r),!!r.craft,r.craft?.essence_chaos)?.cost,priced_at:quote(r).at||null})),total:rows.length,
      counts:Object.fromEntries(Object.keys(report!.counts).map(k=>[k,rows.filter(r=>r.action===k).length])),sample},null,2)],{type:'application/json'}))
    a.download='atlas-loot-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  return <div className="loot">
    <div className="ltForm" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void add(Array.from(e.dataTransfer.files))}}>
      <div>
        <h2>{t('Find crafting bases','Поиск баз под крафт')}</h2>
        <p>{t('Paste several items with advanced modifiers or drop TXT / JSON files. No live stash access.','Вставь сразу несколько вещей с подробными модами или перетащи TXT / JSON. Прямого доступа к сундуку нет.')}</p>
        <textarea disabled={busy} maxLength={1000000} aria-label={t('Item text','Текст вещей')} value={text}
          placeholder={'Item Class: Boots\nRarity: Magic\n…'} onChange={e=>{reset();edit(e.target.value)}}/>
        <div className="ltButtons">
          <button className="ltPrimary" disabled={busy||!text.trim()} onClick={()=>submit()}><Hammer size={16}/>{busy?'…':t('Appraise','Оценить')}</button>
          <label className="ltUpload"><FileUp size={16}/>{t('Add files','Файлы')}<input disabled={busy} type="file" multiple accept=".txt,.json"
            onChange={e=>{void add(Array.from(e.target.files||[]));e.target.value=''}}/></label>
          {personal&&<button disabled={busy} onClick={()=>submit(true)}>{t('Saved list','Сохранённые')}</button>}
          {!text?<button disabled={busy} onClick={()=>{reset();edit(example)}}>{t('Example','Пример')}</button>:
            <button disabled={busy} onClick={()=>{reset();edit('')}}>{t('Clear','Очистить')}</button>}
        </div>
      </div>
      <div className="ltSettings">
        <label>{t('Trade league','Лига для трейда')}<input maxLength={70} disabled={busy} value={league} onChange={e=>{reset();setLeague(e.target.value)}}/></label>
        {personal&&<label className="ltLive"><input type="checkbox" checked={logging} disabled={busy||!league.trim()}
          onChange={e=>{reset();enable(e.target.checked)}}/>{t('Local journal · remember items and prices for this league','Локальный журнал · запоминать вещи и цены в этой лиге')}</label>}
        {personal&&<label className="ltLive"><input type="checkbox" checked={online} disabled={busy}
          onChange={e=>{reset();toggle(e.target.checked)}}/>{t('Materials and rates via poe.ninja · league and categories only','Цены расходников с poe.ninja · отправляются лига и категории')}</label>}
        <b>{t('Highlight in stash · English client','Поиск в сундуке · английский клиент')}</b>
        {patterns.map((p,i)=><button key={p} title={p} onClick={async()=>{try{await navigator.clipboard.writeText(p);mark(p)}catch{fail(p)}}}>
          {copied===p?t('Copied','Скопировано'):[t('Fast boots','Скорость бега'),t('Spirit or chaos res','Дух или хаос'),t('Physical or melee','Физ. урон или мили')][i]}<Copy size={14}/></button>)}
      </div>
    </div>
    {personal&&league.trim()&&<Journal key={league} {...{api,version,changed,label}} league={league.trim()}/>}
    {error&&<p role="alert">{error}</p>}
    {report?.history_unavailable&&<p role="alert">{t('Journal unavailable. This batch was not saved.','Журнал недоступен. Партия не сохранена.')}</p>}
    {!report&&<p className="ltNote">{t('Magic bases first · item level 65+ · one prefix and one suffix. Recheck the finished item before spending more.','В приоритете синие базы от ilvl 65 с префиксом и суффиксом. После эссенции оцени вещь заново до следующей траты.')}</p>}
    {report&&<>
      <div className="ltBar">
        <h2>{t('Items','Предметы')} · {report.total}</h2>
        <small>{sample&&t('Example items · ','Пример вещей · ')}{report.demo?'Demo PoB':'PoB'} · {new Date(report.saved).toLocaleString()}</small>
        <button disabled={!rows.length} onClick={download}><Download size={15}/> JSON</button>
      </div>
      <div className="ltButtons">{Object.entries({all:report.total,...report.counts}).map(([k,n])=>n>0&&<button key={k} aria-pressed={filter===k} onClick={()=>choose(k)}>{label(k)} · {n}</button>)}
        {!!known.length&&<button aria-pressed={filter==='known'} onClick={()=>choose('known')}>{t('Journal matches','Есть история')} · {known.length}</button>}
        {!!upgrades.length&&<button aria-pressed={filter==='routes'} onClick={()=>choose('routes')}>{label('recraft')} · {upgrades.length}</button>}
        {!!candidates.length&&<button aria-pressed={filter==='iron'} onClick={()=>choose('iron')}>Sanguine Iron · {candidates.length}</button>}
        <label className="ltSearch"><Search size={16}/><input aria-label={t('Filter','Фильтр')} placeholder={t('Name or stat','Название или стат')} value={search} onChange={e=>find(e.target.value)}/></label>
      </div>
      {market&&<p className="ltRates">poe.ninja · {report.league} · {stale?t('Refresh appraisal','Повтори оценку для обновления цен'):rates?
        <>{new Date(market.checked!).toLocaleTimeString()} {['divine','exalted'].map(k=>rates[k]&&<span key={k}> · 1 {k} ≈ {fmt(rates[k],4)} c</span>)}</>:
        t('Unavailable. Enter all costs manually.','Нет котировок. Укажи расходы вручную.')}</p>}
      <p className="ltNote">{report.rows.some(r=>r.history)?
        t('History is shown separately. Comparable quotes are saved automatically. Record your own sales explicitly.','История показана отдельно. Цены аналогов сохраняются автоматически. Свои сделки отмечай кнопкой «Записать продажу».'):
        t('Paste comparable asks. Prices stay in this tab for 30 minutes.','Вставь цены похожих лотов. Расчёт хранится во вкладке 30 минут.')}</p>
      {market?.partial&&<p>{t('Some material prices are unavailable.','Часть цен расходников недоступна.')}</p>}
      {report.iron_search&&<p className="ltNote">{t('Dagger search','Поиск кинжалов')} · <a target="_blank" rel="noreferrer" href={report.iron_search}>Midnight Dirk · 250+ pDPS · +2 {t('attack levels','к атакам')} ↗</a> · {t('Check for fractures before buying.','Перед покупкой проверь, нет ли расколотого мода.')}</p>}
      {!rows.length&&<p>{t('No matching items.','Подходящих вещей нет.')}</p>}
      {rows.map(r=><details key={r.index} className={'ltRow '+r.action}>
        <summary><span className="ltType">{label(r.action)}</span>
          <span><b>#{r.index} · {r.name}</b><small>{[r.base!==r.name&&r.base,r.ilvl&&'ilvl '+r.ilvl,r.tab,r.date].filter(Boolean).join(' · ')}</small>
          {r.profile&&<small className={'ltFit '+r.profile.fit}>{r.craft&&t('Projected · ','После крафта · ')}{role(r.profile.role)} · {fit(r.profile.fit)}</small>}
          {!!r.routes?.length&&<small>{label('recraft')} · {r.routes.length} {r.routes[0].kind==='forgemark'&&' · Forgemark'}</small>}
          {r.history&&<Prior history={r.history} brief/>}
          {calc(r)?.target!=null&&<small>{t('Test price','Пробная цена')} · {fmt(calc(r)!.target!,2)} c</small>}
          {(calc(r)?.stale??0)>=2&&<small><strong>{t('Slow listings','Долго висят')}</strong></small>}</span>
          <span>{r.craft?<b>{r.craft.essence}{!stale&&r.craft.essence_chaos?' ≈ '+fmt(r.craft.essence_chaos,4)+' c':''}</b>:label(r.reason)}<small>{print(r.stats)}</small>
          {calc(r)?.margin!=null&&<small>{t('Potential margin','Возможная маржа')} · {fmt(calc(r)!.margin!,3)} c</small>}
          {r.same_as&&<small>{t('Same text as','Совпадает с')} #{r.same_as}</small>}</span><span>＋</span>
        </summary>
        <div className="ltDetail">
          {personal&&report.snapshot&&!!report.skills?.length&&r.candidate&&
            <Drop key={report.snapshot+r.item_key} item={r.candidate} skills={report.skills} snapshot={report.snapshot} api={api}/>}
          {r.history&&<><Prior history={r.history}/><RecordPrice {...{api,changed}} id={r.history.id} league={report.league}/></>}
          {!!r.routes?.length&&!stale&&<div className="ltPlans">
            <b>{t('Compare with selling now','Сравнение с продажей сейчас')}</b>
            <div className="ltButtons">{r.routes.map(x=>
              <button key={x.id} aria-pressed={(selected[r.index]??r.routes![0].id)===x.id}
                onClick={()=>selectRoute(old=>({...old,[r.index]:x.id}))}>
                {x.removal?.startsWith('random')&&t('Risk · ','Риск · ')}
                {Object.entries(x.materials).map(([m,n])=>n+' × '+m).join(' + ')} · {x.economics.cost==null?'?':fmt(x.economics.cost,3)+' c'}
              </button>)}</div>
            <Comparison routes={r.routes} get={x=>trial(r,x)} pick={id=>selectRoute(old=>({...old,[r.index]:id}))}/>
            {r.routes.filter(x=>x.id===(selected[r.index]??r.routes![0].id)).map(x=>
              <Forecast key={x.id} route={x} current={calc(r)?.target} trial={trial(r,x)} evaluate={evaluate}
                update={v=>saveTrial(old=>({...old,[r.index+'/'+x.id]:v}))}/>)}
          </div>}
          {r.profile&&<div className="ltProfile">
            {!!r.profile.core.length&&<p><b>{t('Core','Основа')}</b> · {r.profile.core.map(label).join(' + ')}</p>}
            {!!r.profile.extra.length&&<p>{t('Also useful','Усиливают связку')} · {r.profile.extra.map(label).join(' + ')}</p>}
            {!!r.profile.secondary.length&&<p>{t('Secondary for this buyer','Второстепенно для этой сборки')} · {r.profile.secondary.map(label).join(', ')}</p>}
            {r.profile.missing.map((group,i)=><p key={i}>{t('Below target','Не хватает до ориентира')} · {Object.entries(group).map(([k,v])=>label(k)+' ≥ '+v).join(t(' or ',' или '))}</p>)}
            {r.iron&&!r.routes?.some(x=>x.kind==='forgemark')&&<p><b>Sanguine Iron</b> · {r.iron.replace?
              t('Review the suffix before spending. The replacement is random.','Проверь суффикс до траты. Новый мод случайный.')+' '+label(r.iron.replace):
              r.iron.status==='blocked'?t('Restricted or modified item. Hold.','Есть ограничения. Отложи железо.'):
              r.iron.status==='open_suffix'?t('Open suffix. Keep the iron.','Открыт суффикс. Береги железо.'):
              t('Keep for a stronger candidate.','Сохрани для более подходящей базы.')}</p>}
          </div>}
          {r.craft&&<p><b>{r.craft.essence} → {label(r.reason)} {r.craft.roll}</b> {r.craft.projected.pdps&&'≈ '+r.craft.projected.pdps+' pDPS'} · <a target="_blank" rel="noreferrer" href={'https://poe2db.tw/us/'+r.craft.essence.replaceAll(' ','_')}>PoE2DB</a><br/>
          {t('Check comparable finished items before using one essence. Stop and reassess after the upgrade.','До крафта сравни цены готовых вещей. Одна эссенция, затем повторная оценка без слепых экзальтов.')}</p>}
          {r.space&&<p>{t('Free after upgrade to standard rare','Свободно при лимите обычной редкой вещи')} · {t('prefixes','префиксы')} {r.space.prefix} · {t('suffixes','суффиксы')} {r.space.suffix}</p>}
          {!!r.unknown&&<p>{t('Unscored lines','Неучтённые строки')} · {r.unknown}</p>}
          {Object.entries(r.equipped||{}).map(([slot,old])=><p key={slot}>{slot} · <b>{old.name}</b> · {print(old.stats)}
            {old.unmet.length>0&&<strong> · {t('Check','Проверь')} {old.unmet.join(', ')}</strong>}</p>)}
          {r.trade&&<a href={r.trade} target="_blank" rel="noreferrer">{r.craft?t('Search projected stats','Поиск по ожидаемым статам'):t('Search similar gear','Поиск аналогов')} ↗</a>}
          {r.broad_trade&&<> · <a href={r.broad_trade} target="_blank" rel="noreferrer">{t('Relax damage filter','Без порога урона')} ↗</a></>}
          {r.base_trade&&<> · <a href={r.base_trade} target="_blank" rel="noreferrer">{t('Search magic bases','Искать синие базы')} ↗</a></>}
          {r.item_key&&!stale&&<Margin row={r} rates={rates} quote={quote(r)} evaluate={evaluate}
            remember={r.history?async args=>{
              const h=await api('loot_record',{league:report.league,item_id:r.history!.id,kind:'market',
                projection:r.craft?.essence,...args as object}) as History
              changed(h);return h
            }:undefined}
            update={v=>price(old=>({...old,[key(r)]:v}))}/>}
        </div>
      </details>)}
    </>}
  </div>
}
