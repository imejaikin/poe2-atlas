import React,{useState} from 'react'
import {BookOpenCheck,Download,ChevronRight} from 'lucide-react'
import {useText} from './locale'
import './checks.css'

type Pair=[string,string]
type Claim={target:string;quote:string;ref:string;action?:Pair}
export type Answer={topic:string;claims:Claim[]|null;status:string;saved?:string;signature?:string}
export type Cases=Record<string,Answer & {questions:Pair;receipt:string}>
type Vote={task:string;receipt:string;useful:boolean;ms:number;day:number}
type Session={id:string;start:number;returned:boolean;votes:Vote[]}
const storage='atlas.beta.35'
function previous():Session|null{
  try {
    const s=JSON.parse(localStorage.getItem(storage)||'null')
    if(s&&/^[a-f0-9]{32}$/.test(s.id)&&Array.isArray(s.votes)&&Number.isFinite(s.start))return s
  }catch{}
  return null
}

export function Sources({answer}:{answer:Answer}){
  const {t}=useText()
  const labels:Record<string,string>={SpiritUnreserved:t('Free Spirit','Свободный дух'),Spirit:t('Total Spirit','Всего духа'),
    ColdResist:t('Cold','Холод'),FireResist:t('Fire','Огонь'),LightningResist:t('Lightning','Молния'),ChaosResist:t('Chaos','Хаос')}
  if(!answer.claims?.length)return <p>{t('No matching evidence in this save. Try a build question or supply comparable listings for prices.','В сохранении нет подходящих данных. Уточни вопрос о билде или добавь аналоги для оценки цены.')}</p>
  return <div className="proofRows">
    {answer.claims.map(c=><div key={c.ref}>
      <span>{c.ref.startsWith('readings.')?labels[c.target]||c.target:c.target}</span>
      <strong>{c.quote}</strong><code>{c.ref}</code>
    </div>)}
    <small>{t('Checked against the snapshot. Confirm effects in game.','Сверено со снимком. Проверь эффекты в игре.')}</small>
  </div>
}

export function Trial({cases}:{cases:Cases}){
  const {t}=useText()
  const [task,select]=useState('resistance'), [start,begin]=useState(0)
  const [session,set]=useState(previous),[warning,warn]=useState(false)
  const current=cases[task]
  const voted=session?.votes.find(v=>v.task===task)
  function save(next:Session|null){
    set(next)
    try{
      if(next)localStorage.setItem(storage,JSON.stringify(next))
      else localStorage.removeItem(storage)
      warn(false)
    }catch{warn(true)}
  }
  function vote(useful:boolean){
    if(!session)return
    const day=Math.max(0,Math.floor((Date.now()-session.start)/86400000))
    const row={task,receipt:current.receipt,useful,ms:Math.round(performance.now()-start),day}
    save({...session,returned:session.returned||day===7,votes:[...session.votes.filter(v=>v.task!==task),row]})
  }
  function download(){
    if(!session)return
    // Reconstruct from the public allowlist. No URLs, questions, timestamps or save fields.
    const votes=session.votes.filter(v=>cases[v.task]?.receipt===v.receipt).map(v=>({
      task:v.task,receipt:cases[v.task].receipt,useful:v.useful===true,ms:Number(v.ms),day:Number(v.day)}))
    const data={version:1,participant:session.id,returned:session.returned===true,days:Math.floor((Date.now()-session.start)/86400000),votes}
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
    link.download='atlas-beta.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
  const action=current.claims?.[0]?.action
  return <details className="trial" onToggle={e=>{if(e.currentTarget.open)begin(performance.now())}}>
    <summary><BookOpenCheck size={18}/>{t('Check an answer','Проверить ответ')}<span>{t('5 demo questions','5 примеров')}</span><ChevronRight size={16}/></summary>
    <div className="trialBody">
      <nav aria-label={t('Example questions','Примеры вопросов')}>
        {Object.entries(cases).map(([id,row])=><button key={id} aria-pressed={task===id} onClick={()=>{
          if(id!==task){select(id);begin(performance.now())}
        }}>{t(...row.questions)}</button>)}
      </nav>
      <div aria-live="polite">
        <h3>{task==='market'?t('Price unavailable','Цена неизвестна'):t('Evidence from the sample build','Данные учебного билда')}</h3>
        <Sources answer={current}/>
        {action&&<p>{t(...action)}</p>}
        {task==='resistance'&&<p>{t('Compare lightning and chaos against the 75% reference. Check your actual caps in game.','Сравни молнию и хаос с ориентиром 75%. Фактические пределы проверь в игре.')}</p>}
      </div>
    </div>
    <div className="participate">
      {!session?<><p>{t('Optional beta. Store a random ID, example IDs, votes, response times and days since joining on this device. Share only by sending the file yourself.','Бета по желанию. На устройстве сохраняются случайный ID, номера примеров, оценки, время ответа и дни с начала участия. Файл отправляешь только ты.')}</p>
      <button onClick={()=>{begin(performance.now());save({id:crypto.randomUUID().replaceAll('-',''),start:Date.now(),returned:false,votes:[]})}}>{t('Join beta','Участвовать')}</button></>:
      <><span>{t('Useful for your decision?','Помогло принять решение?')}</span>
      <button aria-pressed={voted?.useful===true} onClick={()=>vote(true)}>{t('Yes','Да')}</button>
      <button aria-pressed={voted?.useful===false} onClick={()=>vote(false)}>{t('No','Нет')}</button>
      <button disabled={!session.votes.length} onClick={download}><Download size={15}/>{t('Export votes','Скачать оценки')} ({session.votes.length})</button>
      <button onClick={()=>save(null)}>{t('Erase and leave','Удалить и выйти')}</button></>}
      {warning&&<p>{t('Local storage unavailable. Check your browser settings.','Хранилище недоступно. Проверь настройки браузера.')}</p>}
    </div>
  </details>
}
