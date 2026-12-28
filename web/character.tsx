import React, {useEffect, useRef, useState} from 'react'
import {Sword, Crown, Shirt, Footprints, Gem, Hand, CircleDot, Minus, ArrowRight,
  FlaskConical, RefreshCw, TriangleAlert, CircleHelp, Telescope, BookOpen, Check} from 'lucide-react'
import {useText} from './locale'
import {Icons,ArtControl} from './icons'
import {PassiveMap, TreeNode} from './passives'
import './character.css'
import {Plans, type Run} from './plans'

import {Upgrades, type Report} from './upgrades'
import {Guides,Evidence} from './routes'
import {Trial,Sources,type Answer,type Cases} from './checks'

type Goal='clear'|'boss'|'defence'
type Pane='upgrades'|'guides'|'evidence'|'gear'|'skills'|'tree'|'audit'|'respec'|'trade'
type Item={name:string;base:string;rarity:string;mods:string[];ranges?:boolean;requirements?:Record<string,number>}
type Skill={name:string;level:number;source:string;sets:string[];supports:string[];icon?:string}
type Finding={target:string;code:string;severity:string;action:[string,string];detail:string;tab:Pane;key:number|string|null}
export type Character={
  cases?:Cases;signature?:string;upgrades?:Report;saved:string|null;demo:boolean;active:number;ascendancy:string;level:number;version:string
  attrs:Record<string,number>;stats:Record<string,number>;gear:Record<string,Item>
  skills:Skill[];nodes:TreeNode[];edges:[number,number][];art:Record<string,string>
  allocated:number;audit:{topics:Record<string,number[]>;findings:Finding[];unresolved:number;support_known:number;support_total:number;index:string|null}
}
const roman=(k:string)=>k==='1'?'I':'II'
const equipment=['Weapon 1','Helmet','Weapon 2','Amulet','Body Armour','Gloves','Ring 1','Belt','Ring 2','Boots']
const symbols=[Sword,Crown,Sword,Gem,Shirt,Hand,CircleDot,Minus,CircleDot,Footprints]
function slotLabel(k:string,ru:boolean){
  if(!ru)return k
  const base=k.replace(' Swap','')
  return (['Правая рука','Шлем','Левая рука','Амулет','Доспех','Перчатки','Кольцо 1','Пояс','Кольцо 2','Обувь'][equipment.indexOf(base)]
    ||base.replace('Flask','Флакон').replace('Charm','Оберег').replace('Jewel Socket','Гнездо'))+(base!==k?' II':'')
}

function Slots({data,initial,update}:{data:Character;initial:string;update:(v:Record<string,string>)=>void}){
  const {t,language}=useText()
  const [set,swap]=useState(initial==='2'||initial.endsWith(' Swap')?'2':initial==='1'?'1':String(data.active||1))
  const [selected,select]=useState(equipment.includes(initial)?initial:initial.includes(' ')?initial.replace(' Swap',''):'Weapon 1')
  const slot=(key:string)=>key.startsWith('Weapon ') && set==='2' ? key+' Swap':key
  const item=data.gear[slot(selected)]
  const images=React.useContext(Icons)
  const label=(k:string)=>slotLabel(k,language==='ru')
  function icon(k:string){
    const value=data.gear[slot(k)]
    const Symbol=symbols[equipment.indexOf(k)] || (k.startsWith('Flask')?FlaskConical:Gem)
    const src=value&&(images[value.name]||data.art[slot(k)])
    return src?<img alt="" src={src}/>:<Symbol strokeWidth={1.35}/>
  }
  return <div className="buildSplit">
    <div>
      <div className="gearStage">
        <div className="gearHeading"><h2>{t('Equipment','Экипировка')}</h2>
          <div className="switch">{['1','2'].map(k=><button key={k} aria-pressed={k===set}
            onClick={()=>{swap(k);select('Weapon 1')}}>{t('Set','Набор')} {roman(k)}</button>)}</div>
        </div>
        <div className="paperDoll">
          {equipment.map((k,i)=>{
            const value=data.gear[slot(k)]
            return <button key={k} className={'socket socket'+i} onClick={()=>select(k)}
              aria-pressed={selected===k} title={value?.name||t('No entry in XML','Нет в XML')}
              data-rarity={value?.rarity?.toLowerCase()||'empty'}>
              {icon(k)}<span>{label(k)}</span>
            </button>
          })}
        </div>
        <div className="extras">{Object.keys(data.gear).filter(k=>!equipment.includes(k.replace(' Swap',''))).map(k=>
          <button key={k} onClick={()=>select(k)} title={data.gear[k].name} aria-pressed={selected===k}>{icon(k)}{label(k)}</button>)}</div>
      </div>
    </div>
    <div className="record" aria-live="polite">
      <small>{label(slot(selected))}</small>
      {item?<><div className="recordTitle" data-rarity={item.rarity?.toLowerCase()}>
        {icon(selected)}<div><h2>{item.name}</h2><span>{item.base}</span></div>
        <ArtControl name={item.name} key={item.name} update={update}/></div>
        <ul>{item.mods.map((mod,i)=><li key={i}>{mod}</li>)}</ul>
        {item.ranges&&<small>{t('PoB templates can include ranges and alternative variants. Check rolls in game.',
          'В шаблонах PoB бывают диапазоны и альтернативные варианты. Сверь значения в игре.')}</small>}
      </>:<p>{t('This slot is missing from the snapshot. Shared weapons may be omitted.',
        'В снимке нет этого слота. Общие кинжалы могут не попасть в XML.')}</p>}
      <div className="defences">
        <h3>{t('Saved resistances','Сохранённые сопротивления')}</h3>
        {['Fire','Cold','Lightning','Chaos'].map((k,i)=>{
          const v=data.stats[k+'Resist']
          return <div key={k}><span>{t(k,['Огонь','Холод','Молния','Хаос'][i])}</span>
            <div><i style={{width:Math.max(0,Math.min(100,(v||0)/75*100))+'%'}}/></div>
            <b>{v==null?'—':v+'%'}</b></div>
        })}
        <small>{t('Saved set','Сохранённый набор')} {data.active?roman(String(data.active)):'?'} · {t('75% reference','ориентир 75%')}</small>
      </div>
    </div>
  </div>
}

function Groups({data,initial}:{data:Character;initial:number}){
  const {t}=useText()
  const [chosen,pick]=useState(initial)
  const [filter,show]=useState('')
  const visible=data.skills.map((s,i)=>({s,i})).filter(({s})=>!filter||s.sets.includes(filter))
  const active=visible.find(v=>v.i===chosen)||visible[0]
  return <>
    <div className="bar branch"><h2>{t('Enabled groups','Включённые группы')}</h2>
      <div className="switch">{['','1','2'].map(k=><button key={k} onClick={()=>show(k)}
        aria-pressed={k===filter}>{k?t('Set ','Набор ')+roman(k):t('All','Все')}</button>)}</div>
    </div>
    <div className="buildSplit">
      <div className="groupList">{visible.map(({s,i})=>
        <button key={i} onClick={()=>pick(i)} aria-pressed={active.i===i}>
          {s.icon&&data.art[s.icon]?<img src={data.art[s.icon]} alt=""/>:<Gem/>}
          <span>{s.name}<small>{s.source==='gem'?t('Gem','Камень'):s.source} · {s.level}</small></span>
          <span>{s.sets.map(roman).join(' + ')||'—'}</span>
        </button>)}</div>
      {active?<div className="record" aria-live="polite">
        <small>{t('Enabled supports','Активные поддержки')}</small><h2>{active.s.name}</h2>
        <ul>{active.s.supports.map((name,i)=><li key={i}>{name}</li>)}</ul>
        {!active.s.supports.length&&<p>{t('No active supports in the save.','В сохранении нет активных поддержек.')}</p>}
        <small>{t('Set assignments come from the XML. Check shared equipment and triggers in game.',
          'Назначения взяты из XML. Общие предметы и триггеры проверь в игре.')}</small>
      </div>:<p>{t('No enabled groups on this set.','Включённых групп нет.')}</p>}
    </div>
  </>
}

function Findings({data,jump}:{data:Character;jump:(f:Finding)=>void}){
  const {t}=useText()
  const a=data.audit
  const labels:Record<string,string>={
    spirit:t('Negative free Spirit','Дефицит духа'),resistance:t('Resistance gap','Сопротивление ниже ориентира'),
    duplicate:t('Overlapping sources','Пересечение источников'),unassigned:t('No set assigned','Нет назначения'),
    requirement:t('Requirement','Требование'),incompatible:t('Support compatibility','Совместимость'),
    category:t('Support family','Категория поддержки'),weapon:t('Missing weapons','Нет оружия в XML'),
    weapon_type:t('Weapon condition','Условие оружия'),specialization:t('Check specialization','Проверь специализацию'),
    buff_set:t('Only buffs assigned','Назначены только бафы'),
    unused_set:t('Unused allocation','Узлы без умений')}
  const targets:Record<string,string>={FireResist:t('Fire','Огонь'),ColdResist:t('Cold','Холод'),
    LightningResist:t('Lightning','Молния'),ChaosResist:t('Chaos','Хаос'),'1':t('Set I','Набор I'),'2':t('Set II','Набор II')}
  return <div className="checks">
    <div className="coverage"><BookOpen size={19}/><span>{t('Support pairs with known status','Пары с известной совместимостью')} <b>{a.support_known}/{a.support_total}</b>
      {' · '}{a.index||t('No compatibility index','Без базы совместимости')}
      <small>{t('Missing passive definitions','Нет описания узлов')} · {a.unresolved}. {t('Review hints before spending points.','Проверь подсказки перед сбросом очков.')}</small></span></div>
    {['warning','review','hint'].map((severity,i)=>{
      const rows=a.findings.filter(r=>r.severity===severity)
      const Mark=[TriangleAlert,CircleHelp,Telescope][i]
      return rows.length?<div key={severity}><h2>{[t('Warnings','Предупреждения'),t('Check in game','Сверь в игре'),t('Possible mismatches','Возможные расхождения')][i]}</h2>
        {rows.map((r,j)=><div key={j} className={'finding '+severity}><Mark size={19}/>
          <div><b>{labels[r.code]} · {targets[r.target]||r.target}</b>
          <div>{r.detail}</div><small>{t(...r.action)}</small></div>
          <button aria-label={t('Inspect ','Проверить ')+(targets[r.target]||r.target)+' · '+labels[r.code]} onClick={()=>jump(r)}>{r.tab==='tree'?t('Passives','Дерево'):r.tab==='gear'?t('Gear','Вещи'):t('Skills','Умения')}<ArrowRight size={14}/></button>
        </div>)}</div>:null
    })}
    {!a.findings.length&&<p><Check/> {t('No issues found by available checks.','Доступные проверки не нашли проблем.')}</p>}
  </div>
}

function NextMove({data,inspect,plan,run}:{data:Character;inspect:(row:Finding)=>void;plan:(goal:Goal)=>void;run:Run}){
  const {t,language}=useText()
  const [checked,display]=useState<Answer>()
  const [topic,pick]=useState('start'),[busy,wait]=useState(false)
  const topics=[
    ['start',t('What first?','С чего начать?')],['spirit',t('Spirit','Дух')],
    ['supports',t('Supports','Поддержки')],['sets',t('Weapon sets','Комплекты')],
    ['resistance',t('Resistances','Сопротивления')]
  ]
  const findings=(data.audit.topics?.[topic]??[]).map(i=>data.audit.findings[i])
  const primary=findings[0]
  const related=findings.filter(r=>r.code===primary?.code||(primary?.code==='spirit'&&r.code==='duplicate'))
  const targets=related.filter(r=>r.key!==null)
  const resist:Record<string,string>={FireResist:t('Fire','Огонь'),ColdResist:t('Cold','Холод'),LightningResist:t('Lightning','Молния'),ChaosResist:t('Chaos','Хаос')}
  async function ask(question:string){
    wait(true)
    display(undefined)
    try{
      const answer=await run('checked_answer',{question}) as Answer
      if(answer.status==='stale'||(answer.signature&&(answer.saved!==data.saved||answer.signature!==data.signature))){pick('stale');return}
      if(!answer.topic){pick('failed');return}
      const key=answer.topic
      if(answer.claims?.length)display(answer)
      if(key==='boss'||key==='clear'||key==='defence')plan(key)
      else pick(key)
    }catch{pick('failed')}finally{wait(false)}
  }
  return <section className="nextMove" aria-label={t('Build diagnosis','Диагностика билда')}>
    <div>
      <div className="topics">{topics.map(([id,label])=><button key={id} disabled={busy} aria-pressed={id===topic} onClick={()=>{display(undefined);pick(id)}}>{label}</button>)}</div>
      <div role="status">
        {checked&&<Sources answer={checked}/>}
        {primary?<><h3>{resist[primary.target]||primary.target} <span>{primary.detail}</span></h3>
          <p>{t(...primary.action)}</p>
          {primary.code==='resistance'&&related.slice(1).map(r=><p key={r.target}>{resist[r.target]} · {r.detail}</p>)}
          <div className="inspectLinks">{targets.map((r,i)=>
            <button key={i} onClick={()=>inspect(r)}>{r.target} <ArrowRight size={14}/></button>)}
            {targets.length===0&&<button onClick={()=>inspect({...primary,tab:'audit',key:null})}>{t('See all findings','Открыть все замечания')} <ArrowRight size={14}/></button>}
          </div></>:
          !checked&&<p>{topic==='stale'?t('Save changed. Refresh the character.','Сохранение изменилось. Обнови персонажа.'):
            topic==='failed'?t('Cannot read this save. Try refreshing.','Не удалось прочитать сохранение. Обнови персонажа.'):
            t('Insufficient evidence. Choose a topic or add a swap to test in PoB.','Данных недостаточно. Выбери тему или задай замену для проверки в PoB.')}</p>}
      </div>
      {!data.demo&&<form onSubmit={e=>{e.preventDefault();ask(String(new FormData(e.currentTarget).get('question')))}} lang={language}>
        <input aria-label={t('Build question','Вопрос о билде')} name="question" maxLength={300} required disabled={busy}
          placeholder={t('Ask about Spirit, supports, sets or defences','Спроси про дух, камни, сеты или защиту')}/>
        <button disabled={busy}>{busy?'…':t('Ask','Спросить')}</button>
      </form>}
    </div>
    <div className="goalLinks"><h3>{t('What do you want to improve?','Что хочешь улучшить?')}</h3>
      {(['clear','boss','defence'] as Goal[]).map((g,i)=><button key={g} onClick={()=>plan(g)}>
        {t(['Clear speed','Boss damage','Survival'][i],['Зачистку','Урон по боссу','Выживаемость'][i])}<ArrowRight size={16}/></button>)}
    </div>
    {data.demo&&data.cases&&<Trial cases={data.cases}/>}
  </section>
}

import {DropExample} from './drop'

export function Profile({load,update,run}:{run:Run;load:()=>Promise<Character>;update:(v:Record<string,string>)=>void}){
  const {t}=useText()
  const [data,save]=useState<Character>()
  const [goal,chooseGoal]=useState<Goal>('clear')
  const [pane,show]=useState<Pane>('gear')
  const [initial,choose]=useState<number|string|null>(null)
  const [failed,fail]=useState(false)
  const [version,refresh]=useState(0)
  const nav=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    let current=true
    fail(false);save(undefined)
    load().then(v=>{if(current)save(v)}).catch(()=>{if(current)fail(true)})
    return ()=>{current=false}
  },[version])
  if(failed)return <p role="alert">{t('Could not read the XML or PoB data.','Не удалось прочитать XML или данные PoB.')} <button onClick={()=>refresh(version+1)}>{t('Retry','Повторить')}</button></p>
  if(!data)return <p role="status">{t('Reading character…','Читаю персонажа…')}</p>
  const tabs:[Pane,string][]=[['gear',t('Gear','Вещи')],['skills',t('Skills','Умения')],['tree',t('Passives','Дерево')],['respec',t('Respec','Сброс')],['trade',t('Trade','Трейд')],['guides',t('Guides','Гайды')],['evidence',t('Evidence','Источники')],['upgrades',t('Upgrades','Улучшения')],['audit',t('Audit','Аудит')]]
  function jump(tab:Pane,key:number|string|null){
    choose(key);show(tab==='audit'?'skills':tab)
    requestAnimationFrame(()=>{
      nav.current?.querySelector<HTMLButtonElement>('[aria-pressed=true]')?.focus()
      nav.current?.scrollIntoView({block:'nearest'})
    })
  }
  return <div className="profile">
    <div className="profileHead">
      <div><h2>{data.ascendancy} · {t('Level','Уровень')} {data.level}</h2>
        <small>{data.demo?t('Synthetic example · schematic tree','Учебный пример · условное дерево'):data.saved}</small>
      </div>
      {['Life','EnergyShield','SpiritUnreserved'].map((k,i)=><div key={k}>
        <small>{t(['Life','Energy shield','Free Spirit'][i],['Здоровье','Энергощит','Своб. дух'][i])}</small>
        <strong>{data.stats[k]??'—'}</strong></div>)}
      {!data.demo&&<button aria-label={t('Refresh snapshot','Обновить снимок')} title={t('Refresh snapshot','Обновить снимок')} onClick={()=>{choose(null);refresh(version+1)}}><RefreshCw size={17}/></button>}
    </div>
    {pane==='gear'&&initial===null&&<NextMove key={data.signature} data={data} run={run}
      inspect={r=>r.tab==='audit'?show('audit'):jump(r.tab,r.key)} plan={g=>{chooseGoal(g);jump('upgrades',null)}}/>}
    <div className="profileTabs" ref={nav}>{tabs.map(([id,label])=><button key={id}
      aria-pressed={pane===id} aria-label={label} onClick={()=>{show(id);choose(null)}}>{label}
      {id==='audit'&&<span>{data.audit.findings.length}</span>}</button>)}</div>
    {pane==='gear'&&data.demo&&<DropExample/>}
    {pane==='gear'?<Slots key={String(initial)} data={data} initial={String(initial||'')} update={update}/>:
     pane==='skills'?<Groups data={data} initial={Number(initial)}/>:
     pane==='tree'?<PassiveMap data={data} initial={Number(initial)}/>:
     pane==='respec'||pane==='trade'?<Plans key={pane} mode={pane} data={data} run={run}/>:
     pane==='guides'?<Guides run={run}/>:pane==='evidence'?<Evidence run={run} demo={data.demo}/>:
     pane==='upgrades'?<Upgrades data={data} run={run} goal={goal}/>:
     <Findings data={data} jump={r=>jump(r.tab,r.key)}/>}
  </div>
}
