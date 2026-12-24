import React, { useState } from 'react'
import { useText } from './locale'

type Point = {
  changes:number[]; dps:number; life:number; es:number; evasion:number; mana:number
  points:number; path:number[]; chaos:number; gold:number
}
export type SearchResult = {
  demo?:boolean; labels:string[]; scenarios:Point[]; frontier:Point[]
  combinations:number; checked:number; feasible:number; scanned:number; base_dps:number
  auto:{id:number; name:string; path:number[]; stats:string[]}[]
  saved?:string; warnings?:string[]; status?:string
  rejected?:{changes:number[]; reason:string; failed?:string[]}[]
}
type Axis = 'life'|'es'|'evasion'|'chaos'
const id=(p:Point)=>p.changes.join('+') || 'base'

export function Frontier({data}:{data:SearchResult}) {
  const {t,fmt}=useText()
  const [axis,setAxis]=useState<Axis>('life')
  const [selected,select]=useState('')
  const [limit,filter]=useState(false)
  const axes:Record<Axis,string>={life:t('Life','Здоровье'),es:t('Energy shield','Энергощит'),
    evasion:t('Evasion','Уклонение'),chaos:t('Chaos cost','Цена в хаосах')}
  const demoNames=[t('Ring','Кольцо'),t('Support','Поддержка'),t('Damage path','Урон'),t('Life path','Здоровье')]
  const name=(p:Point)=>p.changes.map(i=>(data.demo?demoNames:data.labels)[i-1]).join(' + ') || t('Current','Сейчас')
  const all=data.scenarios
  const rows=(limit ? data.frontier : all).slice().sort((a,b)=>b.dps-a.dps)
  const chosen=rows.find(p=>id(p)===selected)
  const excluded=data.rejected?.find(r=>(r.changes.join('+')||'base')===selected)
  const current=chosen || rows[0]
  const best=new Set(data.frontier.map(id))
  const numbers=all.map(p=>p[axis]), damage=all.map(p=>p.dps)
  const scale=(list:number[])=>{
    const a=Math.min(...list), b=Math.max(...list)
    return (v:number)=>a===b ? 50 : 5+90*(v-a)/(b-a)
  }
  const x=scale(numbers),y=scale(damage)
  const reason: Record<string,string>={
    point_budget:t('Point limit','Не хватает очков'),duplicate_route:t('Same allocation','Повтор набора узлов'),
    same_slot:t('Conflicting slot','Один слот'),budget:t('Cost limit','Не хватает валюты')}
  return <>
    <div className="ledger" aria-live="polite">
      {[[t('Combinations','Комбинаций'),data.combinations],[t('Checked','Проверено'),data.checked],
        [t('Feasible','Допустимо'),data.feasible],[t('Pareto optimal','На границе Парето'),best.size]].map(([k,v])=>
        <div key={k}><small>{k}</small><strong>{v}</strong></div>)}
    </div>
    {!!data.scanned && <p>{t('Paths screened','Просмотрено путей')} · {fmt(data.scanned)} · {data.saved}</p>}
    {!!data.auto.length && <details><summary>{t('Selected passive paths','Выбранные пути')} · {data.auto.length}</summary>
      {data.auto.map(p=><div key={p.id} className="linkFact"><b>#{p.id} {p.name}</b> {p.path.join(' → ')}
        <div>{p.stats.join(' · ')}</div></div>)}</details>}
    {(data.warnings?.length || data.status==='review_warnings') ?
      <details className="notice" open><summary>{t('Verify build and model limitations','Проверь билд и ограничения модели')}</summary>
      {data.warnings?.map(w=><p key={w}>{w}</p>)}
      <small>{t('Inspect the raw output for unparsed modifiers and support categories.', 'Нераспознанные моды и категории камней есть в подробностях расчёта.')}</small></details> : null}
    {excluded && <p role="status">{t('Previous choice excluded','Прошлый выбор исключён')} · {excluded.failed?.join(', ')}</p>}
    {!current ? <h2>{t('No combination meets the limits','Нет подходящих комбинаций')}</h2> :
    <>
      <div className="bar branch"><h2>{t('Damage trade-offs','Сравнение урона')}</h2>
        <div className="switch">{(Object.keys(axes) as Axis[]).map(k=><button key={k} aria-pressed={axis===k}
          onClick={()=>setAxis(k)}>{axes[k]}</button>)}</div>
      </div>
      <div className="viz">
        <div className="chart">
          <small>DPS ↑</small>
          <div className="plot">
            {[0,1,2].map(n=><span className="tick" key={n} style={{bottom:(5+45*n)+'%'}}>
              {Math.max(...damage)===Math.min(...damage)&&n!==1 ? '' :
              fmt(Math.min(...damage)+(Math.max(...damage)-Math.min(...damage))*n/2)}</span>)}
            {rows.map(p=><button type="button" className={'dot '+(best.has(id(p))?'optimal':'')}
              key={id(p)} style={{left:x(p[axis])+'%',bottom:y(p.dps)+'%'}}
              aria-label={name(p)+' · '+fmt(p.dps)+' DPS'} title={name(p)} aria-pressed={id(current)===id(p)}
              onClick={()=>select(id(p))}/>)}
          </div>
          <div className="xaxis"><span>{fmt(Math.min(...numbers))}</span>{axes[axis]} →<span>{fmt(Math.max(...numbers))}</span></div>
        </div>
        <div className="readout" aria-live="polite">
          <small>{best.has(id(current))?t('Pareto optimal','На границе Парето'):t('Dominated','Есть лучше')}</small>
          <h3>{name(current)}</h3>
          <strong>{fmt(current.dps,1)} DPS</strong>
          <div>{data.base_dps>0 && fmt(100*(current.dps/data.base_dps-1),1)+'% '+t('vs current','к текущему')}</div>
          <p>{fmt(current.life)} {axes.life} · {fmt(current.es)} ES<br/>
          {fmt(current.evasion)} {axes.evasion} · {fmt(current.mana,1)} {t('mana','маны')}<br/>
          {current.chaos} {t('chaos','хаоса')} · {fmt(current.gold)} {t('gold','золота')}<br/>
          {current.points} {t('points','очк.')} {current.path.join(' → ')}</p>
        </div>
      </div>
      <p className="caption">{t('Gold dots mark trade-offs across all objectives. Select a row to inspect overlapping points.',
        'Золотые точки учитывают все критерии. Если точки совпали, выбери вариант в таблице.')}</p>
      <button aria-pressed={limit} onClick={()=>filter(!limit)}>{t('Frontier only','Только граница Парето')}</button>
      <div className="scroll"><table><thead><tr><th>{t('Changes','Замены')}</th><th>DPS</th><th>{axes.life}</th>
      <th>ES</th><th>{axes.chaos}</th><th>{t('Points','Очки')}</th></tr></thead><tbody>
      {rows.map(p=><tr key={id(p)} className={id(p)===id(current)?'current':''}>
        <td><button className="scenario" aria-pressed={id(p)===id(current)} onClick={()=>select(id(p))}>{best.has(id(p))?'◆ ':''}{name(p)}</button></td>
        <td data-label="DPS">{fmt(p.dps,1)}</td><td data-label={axes.life}>{fmt(p.life)}</td><td data-label="ES">{fmt(p.es)}</td><td data-label={axes.chaos}>{p.chaos}</td><td data-label={t('Points','Очки')}>{p.points}</td></tr>)}
      </tbody></table></div>
    </>}
    {!!data.rejected?.length && <details open={!current}><summary>{t('Excluded','Исключено')} · {data.rejected.length}</summary>
      {data.rejected.map(r=><p key={r.changes.join()}>{r.changes.map(i=>(data.demo?demoNames:data.labels)[i-1]||i).join(' + ')||t('Current','Сейчас')} · {r.failed?.join(', ')||reason[r.reason]||r.reason}</p>)}
    </details>}
    {!data.demo && <details><summary>{t('Inspect calculation','Подробности расчёта')}</summary><pre>{JSON.stringify(data,null,2)}</pre></details>}
  </>
}

function SamplePlan({data}:{data:SearchResult}){
  const {t}=useText()
  const defaults={chaos:2,life:1200,points:3,gold:200}
  const [limits,set]=useState(defaults)
  const fields=[
    ['chaos',t('Chaos budget','Бюджет в хаосах'),[0,1,2]],
    ['gold',t('Gold budget','Бюджет золота'),[0,100,200]],
    ['points',t('Passive points','Очки дерева'),[0,1,2,3]],
    ['life',t('Minimum life','Мин. здоровье'),[1200,1300,1400,1500,1600]],
  ] as const
  const rejected:NonNullable<SearchResult['rejected']>=[]
  // Masks 12–15 spend six points, above even the largest selectable budget.
  for(const changes of [[3,4],[1,3,4],[2,3,4],[1,2,3,4]])
    rejected.push({changes,reason:'point_budget',failed:[t('Needs 6 points','Нужно 6 очков')+' > '+limits.points]})
  const scenarios=data.scenarios.filter(p=>{
    const failed=fields.flatMap(([k,label])=>{
      const min=k==='life'
      return (min ? p[k]<limits[k] : p[k]>limits[k]) ?
        [label+' · '+p[k]+(min?' < ':' > ')+limits[k]]:[]
    })
    if(failed.length)rejected.push({changes:p.changes,failed,reason:'budget'})
    return !failed.length
  })
  // Each constraint follows its Pareto objective. A dominator of a feasible
  // row always remains feasible, so filtering the original frontier is exact.
  const frontier=data.frontier.filter(f=>scenarios.some(p=>id(p)===id(f)))
  return <>
    <p>{t('Synthetic comparison of a ring, a support and two passive paths. Change a limit to test the trade-offs.',
      'Учебное сравнение кольца, камня поддержки и двух путей в дереве. Измени ограничения для пересчёта.')}</p>
    <div className="limits">
      {fields.map(([k,label,options])=><label key={k}>{label}
        <select value={limits[k]} onChange={e=>set({...limits,[k]:Number(e.target.value)})}>
          {options.map(n=><option key={n}>{n}</option>)}
        </select></label>)}
      <button onClick={()=>set(scenarios.length ? {chaos:0,points:0,gold:0,life:1600} : defaults)}>
        {scenarios.length?t('Try strict limits','Жёсткие лимиты'):t('Reset limits','Сбросить лимиты')}</button>
    </div>
    {!scenarios.length && <p role="status">{t('Maximum sample life is 1,510. Reset limits or lower the minimum.',
      'Максимум в примере — 1 510 здоровья. Сбрось ограничения или уменьши минимум.')}</p>}
    <Frontier data={{...data,scenarios,frontier,rejected,feasible:scenarios.length}}/>
  </>
}

type Change={kind:'item'|'gem'|'node';slot:string;item:string;old:string;gem:string;node:number;chaos:number;gold:number}
const blank:Change={kind:'item',slot:'Ring 1',item:'',old:'',gem:'',node:1,chaos:0,gold:0}
const slots=['Weapon 1','Weapon 2','Helmet','Body Armour','Gloves','Boots','Amulet','Ring 1','Ring 2','Belt']

export function Planner({sample,run}:{sample?:SearchResult;run:(q:unknown)=>Promise<SearchResult>}) {
  const {t}=useText()
  const [changes,edit]=useState<Change[]>([])
  const [count,paths]=useState(2)
  const [result,save]=useState<SearchResult>()
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  const [raw,advanced]=useState(false)
  const [json,update]=useState('')
  const submit=async(e:React.FormEvent<HTMLFormElement>)=>{
    e.preventDefault()
    if(sample||busy)return
    const f=new FormData(e.currentTarget)
    const num=(key:string)=>Number(f.get(key))
    const payload={skill:f.get('skill'),weapon_set:num('set'),ambush:f.has('ambush'),auto_paths:count,
      focus:f.get('focus'),points:num('points'),budget:num('budget'),gold:num('gold'),min_life:num('life'),
      min_resist:num('resist'),min_spirit:num('spirit'),changes:changes.map(c=>({chaos:c.chaos,gold:c.gold,
        ...(c.kind==='item'?{slot:c.slot,item:c.item}:c.kind==='gem'?{replace_support:c.old,with_support:c.gem}:{passive_node:c.node})}))}
    fail('');save(undefined);wait(true)
    try {save(await run(raw?JSON.parse(json):payload))}catch(err){fail(String(err))}finally{wait(false)}
  }
  if(sample)return <div className="planner"><SamplePlan data={sample}/></div>
  return <div className="planner">
    <form onSubmit={submit} onChange={()=>{save(undefined);fail('')}}>
      <p>{t('Choose paths from the saved tree, then test every subset of up to six candidates. Prices come from your inputs.',
        'Подбери пути по сохранённому дереву и проверь все сочетания до шести вариантов. Цены указываешь ты.')}</p>
      <fieldset disabled={busy}>
        <label className="inline"><input type="checkbox" checked={raw} onChange={e=>advanced(e.target.checked)}/>JSON</label>
        {raw ? <textarea required rows={12} value={json} onChange={e=>update(e.target.value)}
          aria-label={t('Optimization inputs','Параметры оптимизации')}/> :
        <>
        <div className="grid">
          <label>{t('Skill','Умение')}<input name="skill" required defaultValue="Blade of Night"/></label>
          <label>{t('Weapon set','Комплект')}<select name="set"><option>1</option><option>2</option></select></label>
          <label>{t('Point limit','Очки')}<input type="number" required name="points" defaultValue="3" min={count?1:0} max="10"/></label>
          <label>{t('Auto paths','Автоподбор путей')}<input type="number" required min="0" max={Math.min(4,6-changes.length)}
            value={count} onChange={e=>paths(Number(e.target.value))}/></label>
          <label>{t('Focus','Приоритет')}<select name="focus"><option value="balanced">{t('Balanced','Баланс')}</option>
            <option value="dps">DPS</option><option value="life">{t('Life','Здоровье')}</option>
            <option value="es">ES</option><option value="evasion">{t('Evasion','Уклонение')}</option></select></label>
          <label>{t('Chaos budget','Бюджет в хаосах')}<input type="number" required step="any" name="budget" defaultValue="0" min="0"/></label>
          <label>{t('Gold budget','Бюджет золота')}<input type="number" name="gold" required defaultValue="0" min="0"/></label>
          <label>{t('Minimum life','Мин. здоровье')}<input type="number" name="life" required defaultValue="1" min="1"/></label>
          <label>{t('Min. elemental res. %','Мин. сопротивления %')}<input type="number" name="resist" required defaultValue="0" min="-200" max="100"/></label>
          <label>{t('Min. free Spirit','Мин. остаток духа')}<input type="number" name="spirit" required defaultValue="0" min="0"/></label>
        </div>
        <label className="inline"><input type="checkbox" name="ambush"/>Blade of Night · Ambushing</label>
        {changes.map((c,i)=>{
          const set=(v:Partial<Change>)=>edit(changes.map((a,j)=>i===j?{...a,...v}:a))
          return <div key={i} className="offer">
            <div className="grid">
              <label>#{i+1}<select value={c.kind} onChange={e=>set({kind:e.target.value as Change['kind']})}>
                <option value="item">{t('Item','Предмет')}</option><option value="gem">{t('Support','Поддержка')}</option>
                <option value="node">{t('Passive','Пассивка')}</option></select></label>
              <label>{t('Chaos','Хаос')}<input type="number" step="any" min="0" value={c.chaos} onChange={e=>set({chaos:Number(e.target.value)})}/></label>
              <label>{t('Gold','Золото')}<input type="number" min="0" value={c.gold} onChange={e=>set({gold:Number(e.target.value)})}/></label>
              {c.kind==='item'?<label>{t('Slot','Слот')}<select value={c.slot} onChange={e=>set({slot:e.target.value})}>
                {slots.map(s=><option key={s}>{s}</option>)}</select></label>:c.kind==='node'?
                <label>ID<input type="number" min="1" required value={c.node} onChange={e=>set({node:Number(e.target.value)})}/></label>:
                <><label>{t('Replace','Заменить')}<input required value={c.old} onChange={e=>set({old:e.target.value})}/></label>
                <label>{t('With','На')}<input required value={c.gem} onChange={e=>set({gem:e.target.value})}/></label></>}
            </div>
            {c.kind==='item'&&<textarea required rows={4} maxLength={5000} value={c.item}
              placeholder={t('Paste English item text','Вставь описание предмета на английском')} onChange={e=>set({item:e.target.value})}/>}
            <button type="button" onClick={()=>{edit(changes.filter((_,j)=>i!==j));save(undefined)}}>{t('Remove','Убрать')}</button>
          </div>
        })}
        <button type="button" disabled={changes.length>=4||changes.length+count>=6} onClick={()=>{edit([...changes,blank]);save(undefined)}}>
          {t('Add item, support or passive','Добавить предмет, камень или пассивку')}</button>
        </>}
      </fieldset>
      {error&&<p role="alert">{error}</p>}
      <button className="primary" disabled={busy||(!raw&&!changes.length&&!count)}>
        {busy?t('Calculating in PoB…','Расчёт в PoB…'):t('Compare scenarios','Сравнить варианты')}</button>
    </form>
    {result&&<Frontier data={result}/>}
  </div>
}
