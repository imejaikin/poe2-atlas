import React from 'react'
import {useText} from './locale'

type Field='as_is'|'cost'|'success'|'failure'|'chance_pct'
type Result={as_is:number|null,cost:number|null,failure_delta:number|null,max_spend:number|null,loss_chance_pct:number|null,break_even:number|null,upside:number|null,threshold_pct:number|null,expected_delta:number|null,decision:string}
export type Route={
  kind:'forgemark'|'well'|'well_echo'|'well_suffix'|'well_risk'|'battle',id:string,
  materials:Record<string,number>, unit_chaos:Record<string,number|null>,
  replace?:{name:string,text:string}[],min_mod_level?:number,excluded_basic?:string,removal?:string,
  economics:Result&{cost:number|null}
}
export type Trial={fields:Partial<Record<Field,string>>,at:number,result?:Result,signature?:string}
type Props={route:Route, current?:number|null, trial?:Trial, update:(trial:Trial)=>void,
            evaluate:(a:unknown)=>Promise<unknown>}

export function Comparison({routes,get,pick}:{routes:Route[];get:(r:Route)=>Trial|undefined;pick:(id:string)=>void}){
  const {t,fmt}=useText()
  const rows=routes.flatMap(route=>{
    const v=get(route)?.result
    if(v?.expected_delta==null||v.as_is==null||v.cost==null||v.loss_chance_pct==null)return []
    return [{route,base:v.as_is,cost:v.cost,delta:v.expected_delta,risk:v.loss_chance_pct}]
  })
  if(rows.length<2)return null
  if(rows.some(x=>x.base!==rows[0].base))return <p role="status">{t(
    'Use the same sell-as-is price to compare routes.','Для сравнения укажи одинаковую цену продажи без крафта.')}</p>
  rows.sort((a,b)=>b.delta-a.delta||a.risk-b.risk||a.cost-b.cost)
  return <div className="ltCompare">
    <strong>{t('Completed scenarios','Рассчитанные варианты')} · {rows.length}/{routes.length}</strong>
    <small>{t('Expected gain compared with selling now, using your probabilities.','Ожидаемая разница к продаже сейчас при заданных шансах.')}</small>
    {rows.map(x=><button type="button" key={x.route.id} onClick={()=>pick(x.route.id)}>
      <span>{Object.entries(x.route.materials).map(([m,n])=>n+' × '+m).join(' + ')}</span>
      <span>{t('Spend','Расходы')} {fmt(x.cost,2)} c</span>
      <span>{t('Loss risk','Риск убытка')} {fmt(x.risk,1)}%</span>
      <b className={x.delta>0?'plus':''}>{x.delta>0?'+':''}{fmt(x.delta,2)} c</b>
    </button>)}
    {rows[0].delta<=0&&<strong>{t('None beats selling now.','Ни один вариант не выгоднее продажи сейчас.')}</strong>}
  </div>
}

export function Forecast({route,current,trial,update,evaluate}:Props){
  const {t,fmt}=useText()
  const [failed,fail]=React.useState(false)
  const money=(n:number)=>fmt(n,4).replace(/([.,]\d*?)0+$/,'$1').replace(/[.,]$/,'')+' c'
  const fields=trial?.fields??{}
  const defaults:Partial<Record<Field,number|null>>={cost:route.economics.cost,as_is:current}
  const labels={
    as_is:t('Sell as is','Продать сейчас'),cost:t('Total spend','Все расходы'),
    success:t('Sale on success','Цена при успехе'),failure:t('Sale on failure','Цена при неудаче'),
    chance_pct:t('Overall chance, %','Общий шанс, %')
  }
  const args:Partial<Record<Field,number>>={}
  let invalid=false
  const keys=Object.keys(labels) as Field[]
  for(const name of keys){
    const raw=fields[name]?.trim()
    const value=raw?Number(raw.replace(',','.')):defaults[name]
    if(value==null)continue
    if((raw&&!/^\d+([.,]\d+)?$/.test(raw))||value>(name==='chance_pct'?100:1e9))invalid=true
    args[name]=value
  }
  if(args.failure!=null&&args.success!=null&&args.failure>args.success)invalid=true
  const ready=!invalid&&args.as_is!=null&&(args.cost!=null||(args.success!=null&&args.failure!=null&&args.chance_pct!=null))
  const signature=JSON.stringify(args)
  const result=trial?.signature===signature?trial.result:undefined
  React.useEffect(()=>{
    fail(false)
    if(!ready||result||!trial)return
    let cancelled=false
    const id=setTimeout(async()=>{
      try{
        const result=await evaluate(args) as Result
        if(!cancelled)update({...trial,result,signature})
      }catch{if(!cancelled)fail(true)}
    },220)
    return ()=>{cancelled=true;clearTimeout(id)}
  },[signature,ready,trial])
  const notes={
    forgemark:t('Mark every selected mod before reforging once. The new random mods are fractured. You cannot mark the item again.',
      'Поставь все метки до одной перековки. Случайные свойства закрепятся навсегда. Повторно поставить метки уже не получится.'),
    well:t('Use the bone in an open slot, then reveal at the Well of Souls.','Используй кость при свободном месте, затем открой мод в Колодце душ.'),
    well_suffix:t('Activate the omen before using the bone. Reveal a suffix at the Well of Souls.','Активируй омен до кости. В Колодце душ откроется суффикс.'),
    well_echo:t('Use the bone. Activate Echoes before revealing for one optional reroll. Budget includes the reroll.','Примени кость. Перед раскрытием активируй Echoes для одного переброса. Расчёт включает переброс.'),
    well_risk:t('All slots full. The bone removes a random modifier, including valuable ones. Reveal at the Well of Souls.','Мест нет. Кость удалит случайное свойство, в том числе ценное. Раскрытие в Колодце душ.'),
    battle:t('Activate the omen first. The essence trades a random suffix, possibly attack speed, for +2 to attack skills.','Сначала активируй омен. Эссенция заменит случайный суффикс на +2 к атакам. Можно потерять скорость атаки.')
  }
  return <section className="ltForecast">
    {route.replace&&<>
      <b>{t('Candidates for replacement','Под замену')}</b>
      {route.replace.map(mod=><p key={mod.name}>{mod.name} · {mod.text}</p>)}
      {route.excluded_basic&&<p>{route.excluded_basic} · {t('only up to ilvl 64','только до ilvl 64 включительно')}</p>}
      {(route.min_mod_level??0)>1&&<p>{t('Minimum new mod level','Мин. уровень нового мода')} · {route.min_mod_level}</p>}
    </>}
    <p>{notes[route.kind]}</p>
    <p>{Object.entries(route.materials).map(([name,n])=><span key={name}>{n} × <a target="_blank" rel="noreferrer" href={'https://poe2db.tw/us/'+name.replaceAll(' ','_')}>{name}</a> ({route.unit_chaos[name]==null?'?':money(route.unit_chaos[name]!)})　</span>)}</p>
    <small>{t('Net proceeds in Chaos. Blank fields use the suggested prices. Estimate the chance of the entire result yourself.',
      'Цены после комиссий в хаосах. Пустые поля берут подсказанную цену. Шанс всего результата задай сам.')}</small>
    <div className="ltFields">{keys.map(k=><label key={k}>{labels[k]}
      <input inputMode="decimal" placeholder={defaults[k]!=null?String(defaults[k]):'—'} value={fields[k]??''}
        onChange={e=>update({fields:{...fields,[k]:e.target.value},at:Date.now()})}/>
    </label>)}</div>
    <div aria-live="polite">
      {invalid||failed?<strong>{t('Check prices and chance (0–100%).','Проверь цены и шанс от 0 до 100%.')}</strong>:
      args.cost==null&&result?.max_spend!=null?<p>{result.max_spend<0?t('Even free materials lose value on average.','Даже с бесплатными материалами в среднем будет убыток.'):
        t('Break-even spend','Предельные расходы для окупаемости')+' · '+money(result.max_spend)}</p>:
      !ready||args.cost==null?<p>{t('Enter current value and total spend to compare.','Укажи текущую цену и все расходы для сравнения.')}</p>:
      <><b>{t('Break-even sale','Продажа в ноль')} · {money(args.as_is!+args.cost!)}</b>
      {result?.upside!=null&&<p>{t('Gain on success vs selling now','Разница при успехе к продаже сейчас')} · {money(result.upside)}</p>}
      {result?.failure_delta!=null&&<p>{t('On failure vs selling now','При неудаче к продаже сейчас')} · {money(result.failure_delta)}</p>}
      {result?.max_spend!=null&&<p>{result.max_spend<0?t('Even free materials lose value on average.','Даже с бесплатными материалами в среднем будет убыток.'):
        t('Break-even spend','Предельные расходы для окупаемости')+' · '+money(result.max_spend)}</p>}
      {result?.loss_chance_pct!=null&&<p>{t('Chance of losing value','Вероятность убытка')} · {fmt(result.loss_chance_pct,2)}%</p>}
      {result?.threshold_pct!=null&&<p>{t('Break-even chance','Шанс для окупаемости')} · {fmt(result.threshold_pct,2)}%</p>}
      {result?.expected_delta!=null?<p>{t('Expected gain vs selling now','Ожидаемая разница к продаже сейчас')} · {money(result.expected_delta)}</p>:
        <p>{t('Expected profit needs both prices and a probability.','Для прогноза нужны обе цены исходов и шанс.')}</p>}
      {result?.decision==='skip'&&<strong>{t('Skip craft','Не крафтить')}</strong>}
      {result?.decision==='positive_scenario'&&<b>{t('Positive under your assumptions','В плюсе при твоих допущениях')}</b>}
      </>}
    </div>
    {trial&&<button onClick={()=>update({fields:{},at:Date.now()})}>{t('Reset scenario','Сбросить сценарий')}</button>}
  </section>
}
