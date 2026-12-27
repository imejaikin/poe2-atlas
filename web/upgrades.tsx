import React,{useState} from 'react'
import {ArrowRight, Plus, Trash2, Crosshair, Shield, Wind, ChevronRight} from 'lucide-react'
import type {Character} from './character'
import type {Run} from './plans'
import {useText} from './locale'
import './upgrades.css'

type Lane='clear'|'boss'
type Goal=Lane|'defence'
type Reading={call_id:string;skill:string;set:number;part:string;version:string;enemy:string;values:Record<string,number>;unparsed?:Record<string,string[]>}
type Step={clear:Reading;boss:Reading;cost:number;gold:number;blocked:string[];review:string[]}
type Route={path:number[];goal:Goal;tier:string;budget:number;gold:number;metric:string}
type Answer={status:'review'|'keep'|'candidate';issues:string[];steps:number[];claims:unknown[];remaining_chaos:number;remaining_gold:number}
export type Report={answers?:Record<Goal,Answer>;route_check?:string;snapshot:string;saved:string;warnings:string[];conditions:string[];status:string;demo?:boolean;changes:{label:string;cost:number;gold:number}[];states:Record<string,Step>;routes:Route[];paths_checked:number;calls:number;rejected:{mask:number;reason:string}[]}
type Check={matched:number;total:number;passed:boolean;mismatches:string[];snapshot:string}
const slots=['Gloves','Boots','Helmet','Body Armour','Belt','Amulet','Ring 1','Ring 2','Weapon 1','Weapon 2']
const fmt=(n:number)=>n.toLocaleString('en-US',{maximumFractionDigits:2})
const blank=()=>({type:'item',slot:slots[0],item:'',old:'',gem:'',chaos:'0',gold:'0'})
const delta=(a:number,b:number)=><em className={b<a?'loss':b>a?'gain':''}>{b>a?'+':''}{fmt(b-a)}</em>
function value(s:Step,r:Route){
  return r.goal==='defence'?Math.min(s.clear.values[r.metric],s.boss.values[r.metric]):s[r.goal].values[r.metric]
}

function Timeline({p,initial,replay}:{p:Report;initial:Goal;replay:(claims:unknown[])=>Promise<boolean>}){
  const {t}=useText()
  const [goal,choose]=useState<Goal>(initial),[tier,select]=useState('current')
  const [verification,setVerification]=useState<Partial<Record<Goal,string>>>({})
  const answer=tier==='current'?p.answers?.[goal]:undefined
  async function check(){
    if(!answer)return
    const update=(v:string)=>setVerification(prev=>({...prev,[goal]:v}))
    update('pending')
    try{update(await replay(answer.claims)?'passed':'failed')}catch{update('failed')}
  }
  const routes=p.routes.filter(r=>r.goal===goal)
  const r=routes.find(a=>a.tier===tier)!
  const base=p.states[0],end=p.states[r.path[r.path.length-1]]
  const goals:[Goal,string,typeof Wind][]=[['clear',t('Clear','Зачистка'),Wind],['boss',t('Boss','Босс'),Crosshair],['defence',t('Defence','Защита'),Shield]]
  const issues=[...new Set(r.path.flatMap(i=>p.states[i].review))]
  const blocked=Object.entries(p.states).filter(([_,s])=>s.blocked.length)
  return <div className="pathResult">
    <div className="goal">{goals.map(([key,title,Icon])=><button key={key} aria-pressed={goal===key} onClick={()=>choose(key)}><Icon size={17}/>{title}</button>)}</div>
    <div className="caps">{routes.map((a,i)=><button key={a.tier} aria-pressed={tier===a.tier} onClick={()=>select(a.tier)}>
      <small>{[t('Half','Половина'),t('Budget','Бюджет'),t('Double','Вдвое')][i]}</small>
      <b>{fmt(a.budget)} c</b>{fmt(value(p.states[a.path[a.path.length-1]],a))}
    </button>)}</div>
    <div className="outcome" aria-live="polite">
      <small>{r.metric} · {goal==='defence'?t('lower of both','минимум из двух'):base[goal].skill+' / '+base[goal].part}</small>
      <strong>{fmt(value(base,r))} <ArrowRight size={20}/> {fmt(value(end,r))} {delta(value(base,r),value(end,r))}</strong>
      <span>{t('Spend','Затраты')} {fmt(end.cost/100)} c · {fmt(end.gold)} / {fmt(r.gold)} {t('gold','золота')}</span>
    </div>
    {answer&&<section className="decision" aria-live="polite">
      <h3>{answer.status==='review'?t('Check before spending','Проверь перед покупкой'):
        answer.status==='keep'?t('Keep your setup','Оставь текущую сборку'):t('First change','Первая замена')}</h3>
      {answer.steps.length>0&&<b>{p.changes[answer.steps[0]].label}</b>}
      <p>{t('Left after all steps','После всех замен останется')} {fmt(answer.remaining_chaos)} c · {fmt(answer.remaining_gold)} {t('gold','золота')}</p>
      {p.route_check==='matched'&&<small>{t('Rust confirmed the order and cost of all nine routes.','Rust подтвердил порядок и стоимость всех девяти маршрутов.')}</small>}
      {answer.claims.length>0&&<div>
        <button disabled={Object.values(verification).includes('pending')} onClick={check}>
          {verification[goal]==='pending'?t('Replaying…','Пересчёт…'):t('Recheck steps in PoB','Перепроверить шаги в PoB')}</button>
        {verification[goal]==='passed'&&<p className="gain">{t('Step deltas match the replay. Import warnings still apply.','Изменения совпали при пересчёте. Предупреждения об импорте остаются в силе.')}</p>}
        {verification[goal]==='failed'&&<p role="alert">{t('Unconfirmed. Refresh the character and rebuild the plan.','Не подтверждено. Обнови персонажа и пересчитай план.')}</p>}
      </div>}
    </section>}
    {p.status==='review'&&<div className="caution">{t('Projection only. Check import and modifiers.','Только прогноз. Проверь импорт и модификаторы.')}<br/>{[...p.warnings,...issues].join(' · ')}</div>}
    {r.path.length===1&&answer?.status!=='review'&&<p>{t('Keep your setup. No eligible path improves this metric within budget.','Оставь текущую сборку. В бюджете нет допустимого улучшения этой метрики.')}</p>}
    {r.path.slice(1).map((id,i)=>{
      const old=p.states[r.path[i]],s=p.states[id],item=p.changes[Math.log2(id^r.path[i])]
      const metrics:[Lane,string][]=[['clear','TotalDPS'],['boss','TotalDPS'],['boss','TotalPoisonDPS'],['clear','Life'],['clear','EnergyShield'],['clear','Evasion'],['clear','Armour'],['clear','FireResist'],['clear','ColdResist'],['clear','LightningResist'],['clear','ChaosResist'],['clear','SpiritUnreserved']]
      return <article key={id}><b>{i+1}</b><h3>{item.label}</h3>
        <small>{fmt(item.cost/100)} c · {fmt(item.gold)} {t('gold','золота')}</small>
        {metrics.map(([l,k])=>{
          if(goal==='defence'&&k===r.metric&&s.boss.values[k]<s.clear.values[k])l='boss'
          const a=old[l].values[k],b=s[l].values[k]
          return a!==undefined&&b!==undefined&&a!==b&&<div className="measure" key={l+k}><span>{k==='TotalDPS'?(l==='clear'?t('Clear','Зачистка'):t('Boss','Босс'))+' · ':''}{k}</span>{fmt(b)}{delta(a,b)}</div>
        })}
        <details><summary>{p.demo?t('Example data','Учебные данные'):t('PoB evidence','Расчёт PoB')}</summary>
          {(['clear','boss'] as Lane[]).map(l=><div key={l}>{s[l].skill} · {s[l].part} · {s[l].set===1?'I':'II'} · {s[l].enemy} · {s[l].version}
            <code>{old[l].call_id} → {s[l].call_id}</code>
            {Object.entries(s[l].values).map(([k,b])=><div className="measure" key={k}><span>{k}</span>{old[l].values[k]===undefined?'—':fmt(old[l].values[k])} → {fmt(b)}</div>)}
            {Object.values(s[l].unparsed||{}).flat().join(' · ')}
          </div>)}
        </details>
      </article>
    })}
    <small>{t('Clear is per-skill DPS. Check coverage in game.','DPS зачистки относится к одному умению. Проверь охват в игре.')}</small><br/>
    <small>{p.paths_checked} {t('eligible paths incl. baseline','путей с исходным')} · {p.demo?t('Synthetic values','Учебные числа'):p.calls+' '+t('PoB runs','расчётов PoB')}</small>
    {(blocked.length+p.rejected.length)>0&&<details><summary>{t('Excluded combinations','Исключённые сочетания')} · {blocked.length+p.rejected.length}</summary>
      {[...blocked.map(([id,s])=>({mask:Number(id),reason:s.blocked.join(', ')})),...p.rejected].map(({mask,reason})=><p key={mask}>{p.changes.filter((_,i)=>mask&(1<<i)).map(c=>c.label).join(' + ')} — {reason}</p>)}
    </details>}
    {!p.demo&&<details><summary>{t('Snapshot and conditions','Снимок и условия')}</summary>{p.saved}<code>{p.snapshot}</code>{p.conditions.join(' · ')}</details>}
  </div>
}

export function Upgrades({data,run,goal}:{data:Character;run:Run;goal:Goal}){
  const {t}=useText()
  const skills=data.skills.filter(s=>s.sets.length)
  const first=(name:string)=>skills.find(s=>s.name===name)??skills[0]
  const [clear,setClear]=useState(first('Whirling Blades')),[boss,setBoss]=useState(first('Viper Strike'))
  const [rows,edit]=useState([blank()])
  const [request,remember]=useState<Record<string,unknown>>({})
  const [report,show]=useState(data.upgrades),[check,save]=useState<Check>()
  const [error,fail]=useState(''),[busy,wait]=useState(false)
  const patch=(i:number,x:Partial<ReturnType<typeof blank>>)=>edit(rows.map((a,j)=>j===i?{...a,...x}:a))
  async function submit(form?:FormData){
    wait(true);fail('');show(undefined)
    try{
      if(!form){save(undefined);save(await run('check_snapshot',{}) as Check);return}
      const item=(k:string)=>String(form.get(k))
      const changes=rows.map(c=>({chaos:Number(c.chaos),gold:Number(c.gold),...(c.type==='item'?{slot:c.slot,item:c.item}:
        {skill:(c.type==='clear'?clear:boss).name,replace_support:c.old,with_support:c.gem.trim()})}))
      const request={snapshot:data.signature,changes,clear_skill:clear.name,boss_skill:boss.name,
        clear_set:Number(item('clear')),boss_set:Number(item('boss')),budget:Number(item('c')),gold:Number(item('g')),
        boss_metric:item('metric'),defence_metric:item('defence'),strict:form.has('strict'),disable_blind:form.has('blind')}
      const p=await run('upgrade_plan',request) as Report
      remember(request)
      if(check&&p.snapshot!==check.snapshot)save(undefined)
      show(p)
    }catch(e){fail(String(e))}finally{wait(false)}
  }
  function skillField(label:string,lane:Lane){
    const s=lane==='clear'?clear:boss
    return <div className="duo"><label>{label}<select value={s.name} onChange={e=>{
      const skill=first(e.target.value)
      if(lane==='clear')setClear(skill);else setBoss(skill)
      edit(rows.map(c=>c.type===lane?{...c,old:''}:c))
    }}>{skills.map((a,i)=><option key={i}>{a.name}</option>)}</select></label>
    <label>{t('Set','Сет')}<select name={lane} key={s.name}>{s.sets.map(n=><option key={n} value={n}>{n==='1'?'I':'II'}</option>)}</select></label></div>
  }
  const note=<p>{t('Clear uses single-skill DPS. Coverage and uptime can change. Hit and poison are shown separately.','Зачистка оценена по DPS умения. Охват и время действия могут измениться. Удар и яд показаны отдельно.')}</p>
  return <div className="upgrade">
    {data.demo&&report?<div className="planIntro"><small>{t('Worked example','Учебный пример')}</small><h2>{t('Three swaps, one constraint','Три замены и одно условие')}</h2>
      <p>{t('The gloves need Dexterity from the boots. Follow the order or switch goals to compare.','Для перчаток нужна ловкость с ботинок. Сравни порядок замен для разных целей.')}</p>
      {report.changes.map(c=><div className="offer" key={c.label}><ChevronRight size={16}/>{c.label}<b>{c.cost/100} c</b></div>)}
      {note}</div>:<form onChange={()=>{show(undefined);fail('')}} onSubmit={e=>{e.preventDefault();submit(new FormData(e.currentTarget))}}>
      <fieldset disabled={busy}>
        <button type="button" onClick={()=>submit()}>{t('Check saved values','Сверить значения XML')}</button>
        {check&&<p role="status">{check.matched} / {check.total} · {check.passed?t('Match','Совпадают'):check.mismatches.join(', ')}<code>{check.snapshot.slice(0,12)}</code></p>}
        {clear&&boss&&<>{skillField(t('Clear skill','Зачистка'),'clear')}{skillField(t('Boss skill','Босс'),'boss')}
        <div className="duo"><label>{t('Boss metric','Урон по боссу')}<select name="metric"><option>TotalDPS</option><option>TotalPoisonDPS</option></select></label>
        <label>{t('Defence','Защита')}<select name="defence">{['Life','EnergyShield','Armour','Evasion'].map(k=><option key={k}>{k}</option>)}</select></label></div>
        <div className="duo"><label>{t('Budget · chaos','Бюджет · хаосы')}<input type="number" min="0" step=".01" name="c" defaultValue="4" required/></label>
        <label>{t('Gold available','Золото')}<input type="number" min="0" name="g" defaultValue="0" required/></label></div>
        {rows.map((c,i)=><div className="inputRow" key={i}><div className="duo">
          <select aria-label={t('Change','Замена')+' '+(i+1)} value={c.type} onChange={e=>patch(i,{type:e.target.value,old:''})}>
            <option value="item">{t('Gear','Экипировка')}</option><option value="clear">{t('Clear support','Камень зачистки')}</option><option value="boss">{t('Boss support','Камень босса')}</option>
          </select>
          {rows.length>1&&<button type="button" aria-label={t('Remove','Убрать')+' '+(i+1)} onClick={()=>{edit(rows.filter((_,j)=>i!==j));show(undefined)}}><Trash2 size={16}/></button>}</div>
          {c.type==='item'?<><select aria-label={t('Slot','Слот')} value={c.slot} onChange={e=>patch(i,{slot:e.target.value})}>{slots.map(k=><option key={k}>{k}</option>)}</select>
          <textarea aria-label={t('Item text','Текст предмета')} required placeholder="Item Class: Gloves…" value={c.item} onChange={e=>patch(i,{item:e.target.value})}/></>:
          <><select aria-label={t('Replace','Заменить')} required value={c.old} onChange={e=>patch(i,{old:e.target.value})}><option value="">{t('Choose support','Выбери поддержку')}</option>
          {(c.type==='clear'?clear:boss).supports.map((g,j)=><option key={j}>{g}</option>)}</select><input required aria-label={t('New support','Новая поддержка')} placeholder="Rapid Attacks II" value={c.gem} onChange={e=>patch(i,{gem:e.target.value})}/></>}
          <div className="duo"><label>{t('Price · chaos','Цена · хаосы')}<input required type="number" step=".01" min="0" value={c.chaos} onChange={e=>patch(i,{chaos:e.target.value})}/></label>
          <label>{t('Fee · gold','Комиссия')}<input required type="number" min="0" value={c.gold} onChange={e=>patch(i,{gold:e.target.value})}/></label></div></div>)}
        {rows.length<4&&<button type="button" onClick={()=>{edit([...rows,blank()]);show(undefined)}}><Plus size={14}/>{t('Add change','Добавить замену')}</button>}
        <label><input type="checkbox" name="blind"/>{t('Disable enemy blind','Снять ослепление противника')}</label>
        <label><input type="checkbox" name="strict"/>{t('Exclude projections','Исключить прогнозы')}</label>
        <button className="solve">{t('Build plan','Составить план')}</button></>}
      </fieldset>
    </form>}
    {report?<Timeline p={report} initial={goal} replay={async claims=>{
      const result=await run('verify_claims',{...request,snapshot:report.snapshot,claims}) as {snapshot:string;passed:boolean}
      return result.passed&&result.snapshot===report.snapshot
    }}/>: <div className="planIntro" aria-live="polite"><h2>{busy?t('Replaying in PoB…','Считаю в PoB…'):goal==='boss'?t('Plan boss damage','План урона по боссу'):goal==='defence'?t('Plan survival','План защиты'):t('Plan clear speed','План зачистки')}</h2>
      {error&&<p role="alert">{error}</p>}
      <p>{t('Enter up to four changes with their prices. Atlas checks every intermediate setup at half, full and double budget. Gold stays fixed.','Добавь до четырёх замен с ценами. Atlas проверит каждый шаг на половину бюджета, весь бюджет и двойную сумму. Золото фиксировано.')}</p>{note}</div>}
  </div>
}
