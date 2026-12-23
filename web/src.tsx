import React, {useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import './theme.css'

type Run = {hit1:number,recall5:number,mrr10:number,top:string[],p50_ms:number}
type Case = {id:string,question:string,split:string,predicted:string,route:string,targets:string[],runs:Record<string,Run>}
type Snapshot={site:string,indexed:string}
type Diff={before:Snapshot,after:Snapshot,counts:Record<string,number>,changes:{name:string,kind:string,status:string,source:string,lines:string[],truncated:boolean}[],scope:string,truncated:boolean}
type Stats = {changes?:Diff,personal:boolean,recent:{tool:string,status:string,ms:number}[],report:{
  profile:string,index:{chunks:number,site_version:string},cases:Case[],
  summary:Record<string,{questions:number,ranked:number,route_accuracy:number,methods:Record<string,Run>}>}}
const tabs=['Evaluation','Advisor','Interactions','Optimizer','Changes','Traces']
function Changes({diff:d}:{diff?:Diff}){
 if(!d)return <><h1>Reference changes</h1><p>Start the lab with two local snapshots to compare their indexed text.</p>
 <section><pre>{'python -m poe2_atlas lab --snapshots before.gz after.gz'}</pre></section></>
 return <><h1>Reference changes</h1><p>{d.before.site} ({d.before.indexed}) → {d.after.site} ({d.after.indexed})</p>
 <div className="cards">{Object.entries(d.counts).map(([label,n])=><article key={label}><small>{label}</small><strong>{n}</strong></article>)}</div>
 <p>{d.scope} {d.truncated?'Showing the first 100 entries. Use changes --query to narrow the results.':''}</p>
 {d.changes.map((c,i)=><details key={i}><summary>{c.name} · {c.kind} · {c.status}</summary>
 {c.lines.map((l,j)=><p key={j} className={l.startsWith('+')?'hit':''}>{l}</p>)}
 <small>{c.truncated?'Partial diff · ':''}{c.source}</small></details>)}</>
}
const names:Record<string,string>={bm25:'BM25',dense:'Dense E5',hybrid:'Hybrid baseline',lexical_guided:'Lexical + rules',guided:'Hybrid + rules',cross_encoder:'Cross-encoder'}
const pct=(v:number)=>(v*100).toFixed(1)+'%'
function Evaluation({report:r}: {report:Stats['report']}) {
 const [split,pick]=useState(r.summary.test?'test':Object.keys(r.summary)[0])
 const [query,filter]=useState('')
 const [misses,toggle]=useState(false)
 const s=r.summary[split]
 const key=s.methods.guided?'guided':'lexical_guided'
 const visible=r.cases.filter(c=>c.split===split&&(!misses||c.predicted!==c.route||c.runs[key]?.recall5<1)
  &&[c.question,c.route,...c.targets].join(' ').toLowerCase().includes(query.toLowerCase()))
 return <>
  <div className="head"><div><p className="over">RETRIEVAL / {r.profile.toUpperCase()}</p>
   <h1>Ranking quality</h1></div>
   <div className="segments">{Object.keys(r.summary).map(v=><button key={v} aria-pressed={split===v} onClick={()=>pick(v)}>{v}</button>)}</div></div>
  <div className="cards">{[['First hit',pct(s.methods[key].hit1)],['Recall @ 5',pct(s.methods[key].recall5)],['Reciprocal rank',s.methods[key].mrr10.toFixed(3)],['First action',pct(s.route_accuracy)]].map(([label,v])=><article key={label}><small>{label}</small><strong>{v}</strong></article>)}</div>
  <section><h2>Method comparison</h2><p>{s.ranked} ranked questions · {s.questions} first actions · {names[key]} in summary</p>
  <div className="scroll"><table><thead><tr><th>Method</th><th>Hit @ 1</th><th>Recall @ 5</th><th>MRR @ 10</th><th>Median</th></tr></thead><tbody>
  {Object.entries(s.methods).map(([m,v])=><tr key={m}><td>{names[m]||m}</td><td>{pct(v.hit1)}</td><td><span className="meter"><i style={{width:pct(v.recall5)}}/></span>{pct(v.recall5)}</td><td>{v.mrr10.toFixed(3)}</td><td>{v.p50_ms.toFixed(1)} ms</td></tr>)}
  </tbody></table></div></section>
  <div className="head"><h2>Cases · {visible.length}</h2><div className="row"><input type="search" aria-label="Filter cases" placeholder="Find a reference or question" value={query} onChange={e=>filter(e.target.value)}/>
  <button aria-pressed={misses} onClick={()=>toggle(!misses)}>Misses only</button></div></div>
  {visible.map(c=><details key={c.id}><summary><em>{c.id}</em> {c.question}</summary><p>First action · {c.predicted} / expected {c.route}</p>
  {c.targets.length>0&&<b>{c.targets.join(' + ')}</b>}
  {Object.entries(c.runs).map(([name,v])=><p key={name}>{names[name]} · {v.top.slice(0,5).map((slug,i)=><span className={c.targets.includes(slug)?'hit':''} key={slug}>{i?' → ':''}{slug}</span>)}</p>)}</details>)}
  {!visible.length&&<p>No cases match the current filters.</p>}
 </>
}

async function call(tool:string,args:unknown){
 const req=await fetch('/api/run/'+tool,{method:'POST',headers:{'Content-Type':'application/json','X-Atlas-Lab':'1'},body:JSON.stringify(args)})
 const result=await req.json()
 if(!req.ok)throw Error(typeof result.detail==='string'?result.detail:'Check the input format.')
 return result
}
const example={skill:'Blade of Night',weapon_set:1,ambush:true,budget:3,gold:0,min_life:1000,min_resist:50,
 changes:[{replace_support:'Momentum',with_support:'Elemental Armament II',chaos:0,gold:0}]}
type Edge={from:string,to:string,relation:string,condition:string,evidence:string,source:string}
type Result={status?:string,action?:string,paths?:Edge[][],scope?:string,frontier?:{changes:number[],dps:number,life:number,chaos:number}[],trace?:{tool:string,ms:number}[],rejected?:{changes:number[],reason:string,failed?:string[]}[],requires?:string[],warnings?:unknown[]}
function Workbench({tab,personal,refresh}:{tab:string,personal:boolean,refresh:()=>void}){
 const graph=tab==='Interactions', optimization=tab==='Optimizer'
 const [source,start]=useState("Winter's Bite"),[goal,end]=useState("Herald of Ice")
 const [question,ask]=useState("Какое кольцо переводит холод в молнию?"),[scenario,setScenario]=useState(JSON.stringify(example,null,2))
 const [skill,setSkill]=useState(''),[setNo,setNumber]=useState('1'),[result,save]=useState<Result>(),[error,fail]=useState(''),[busy,wait]=useState(false)
 const [support,setSupport]=useState(''),[original,setOriginal]=useState(''),[since,setSince]=useState('')
 async function run(){
  wait(true);fail('');save(undefined)
  try {
   const payload=graph?{topic:source,goal}:optimization?JSON.parse(scenario):{
    question, ...(since?{since:new Date(since).toISOString()}:skill?{
     skill,weapon_set:Number(setNo),support:support||undefined,replace_support:original||undefined}:{}),
   }
   save(await call(graph?'connections':optimization?'optimize':'advise',payload))
  } catch(e){fail(String(e))}finally{wait(false);refresh()}
 }
 return <><p className="over">{personal?'SAVED XML':'DEMO MODE'}</p><h1>{tab}</h1>
 <section>
 {graph?<><p>{personal?'Explore a conditional path in your local reference index.':'Try a synthetic path from Winter’s Bite or Polcirkeln to Herald of Ice.'}</p><div className="row">
 <label>From<input value={source} onChange={e=>start(e.target.value)}/></label>
 <label>To<input value={goal} onChange={e=>end(e.target.value)}/></label></div></>:
 optimization?<><p>Compare up to four priced changes in one native PoB batch. Requires personal mode and PoB.</p>
 <textarea aria-label="Optimization inputs" rows={16} value={scenario} onChange={e=>setScenario(e.target.value)}/></>:
 <><p>{personal?'Check references or enter a skill to inspect a build scenario.':'Preview the first action. Your own save stays disconnected.'}</p>
 <label>Question<input value={question} onChange={e=>ask(e.target.value)}/></label>
 {personal&&<><label>Only check references from this date (UTC)<input type="date" value={since} onChange={e=>setSince(e.target.value)}/></label>
 {!since&&<><div className="row"><label>Skill<input value={skill} onChange={e=>setSkill(e.target.value)}/></label>
 <label>Weapon set<select value={setNo} onChange={e=>setNumber(e.target.value)}><option>1</option><option>2</option></select></label></div>
 {skill&&<div className="row"><label>Candidate support<input value={support} onChange={e=>setSupport(e.target.value)}/></label>
 <label>Replace support (optional)<input value={original} onChange={e=>setOriginal(e.target.value)}/></label></div>}</>}</>}</>}
 <button className="primary" disabled={busy||optimization&&!personal} onClick={run}>{busy?'Checking…':graph?'Trace path':optimization?'Compare scenarios':'Check question'}</button>
 {error&&<p role="alert">{error}</p>}</section>
 {result&&<section><h2>{[result.action,result.status].filter(Boolean).join(' · ')||'Result'}</h2><p>{result.scope}</p>
 {result.requires&&<p>Required · {result.requires.join(', ')}</p>}
 {!!result.warnings?.length&&<p role="alert">Inspect the {result.warnings.length} build warnings before using these results.</p>}
 {result.rejected?.map(x=><p key={x.changes.join()}>{x.changes.join(' + ')||'Current'} · excluded · {x.failed?.join(', ')||x.reason}</p>)}
 {result.paths?.map((path,i)=><div className="path" key={i}>{path.map((e,j)=><article key={j}><b>{e.from} → {e.to}</b><p>{e.condition}</p>
 <small>{e.evidence}</small><p>{e.source}</p></article>)}</div>)}
 {result.frontier?.map(x=><p key={x.changes.join()}>{x.changes.join(' + ')||'Current'} · {x.dps.toFixed(1)} DPS · {x.life} life · {x.chaos} chaos</p>)}
 {result.trace?.map(t=><p key={t.tool}>{t.tool} · {t.ms} ms</p>)}
 <details><summary>Inspect evidence</summary><pre>{JSON.stringify(result,null,2)}</pre></details></section>}</>
}
function App(){
 const [tab,go]=useState(tabs[0]),[data,set]=useState<Stats>(),[error,fail]=useState('')
 function refresh(){fetch('/api/stats').then(r=>r.json()).then(set).catch(()=>fail('Cannot reach local Atlas.'))}
 useEffect(refresh,[])
 if(!data)return <main>{error||'Opening the local lab…'}</main>
 return <><header><div className="brand"><svg viewBox="0 0 42 42" width="38" aria-hidden="true"><circle cx="21" cy="21" r="15" fill="none" stroke="currentColor"/><path d="M21 0 25 17 42 21 25 25 21 42 17 25 0 21 17 17Z" fill="currentColor"/><circle cx="21" cy="21" r="3.3" fill="#121a20"/></svg>ATLAS <small>BUILD LAB</small></div><div className="status">● {data.personal?'Personal save':'Synthetic build'}</div></header>
 <nav>{tabs.map(t=><button key={t} aria-pressed={t===tab} onClick={()=>{go(t);refresh()}}>{t}</button>)}</nav>
 <main>{tab==='Evaluation'?<Evaluation report={data.report}/>:tab==='Changes'?<Changes diff={data.changes}/>:tab==='Traces'?<><h1>Recent calls</h1><p>Last 50 requests. Input text is excluded.</p>{!data.recent.length&&<p>Run a check to see its timing.</p>}{data.recent.map((r,i)=><article key={i}>{r.tool} · {r.status} · {r.ms} ms</article>)}</>:<Workbench key={tab} tab={tab} personal={data.personal} refresh={refresh}/>}
 <footer>ATLAS · {data.report.index.site_version} · {data.report.index.chunks.toLocaleString('en')} indexed passages · {data.report.cases.length} cases</footer></main></>
}
createRoot(document.getElementById('app')!).render(<App/>)
