import React,{useState,useRef} from 'react'
import {Minus,Plus,Scan,Search} from 'lucide-react'
import type {Character} from './character'
import {useText} from './locale'

export type TreeNode={id:number;name:string;x:number;y:number;set:string;kind:string;stats:string[];icon?:string}
type View={x:number;y:number;w:number}
const hue:Record<string,string>={common:'#eace91','1':'#73cdfa','2':'#a6df9e',nearby:'#596f81'}
function fit(nodes:TreeNode[]):View{
  const xs=nodes.map(n=>n.x),ys=nodes.map(n=>n.y)
  const l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys)
  return {x:(l+r)/2,y:(t+b)/2,w:Math.max(300,(r-l)*1.17,(b-t)*1.55)}
}

export function PassiveMap({data,initial}:{data:Character;initial:number}){
  const {t}=useText()
  const nodes=data.nodes
  const byId=new Map(nodes.map(n=>[n.id,n]))
  const first=byId.get(initial)||nodes.find(n=>n.kind==='notable'&&n.set!=='nearby')||nodes[0]
  const [picked,pick]=useState(first?.id)
  const [filter,show]=useState('')
  const [q,query]=useState('')
  const drag=useRef<{x:number;y:number;v:View;scale:number;moved:boolean}|null>(null)
  const base=fit(nodes)
  const [view,setView]=useState<View>(first&&(initial||!data.demo)?{x:first.x,y:first.y,w:Math.min(initial?1300:2200,base.w)}:base)
  const surface=useRef<SVGSVGElement>(null)
  React.useEffect(()=>{
    const svg=surface.current
    if(!svg)return
    function wheel(e:WheelEvent){
      if(e.ctrlKey||e.metaKey||document.activeElement!==svg)return
      e.preventDefault()
      zoom(e.deltaY<0?.85:1.16)
    }
    svg.addEventListener('wheel',wheel,{passive:false})
    return ()=>svg.removeEventListener('wheel',wheel)
  },[base.w])
  if(!nodes.length)return <p>{t('Install the matching PoB tree locally. Saved version','Нужно соответствующее дерево PoB. Версия сохранения')} · {data.version||'?'}</p>
  const labels:Record<string,string>={common:t('Shared','Общие'),'1':t('Set I','Набор I'),'2':t('Set II','Набор II'),nearby:t('Adjacent','Соседние')}
  const valid=(n:TreeNode)=>!filter||n.set===filter
  const matches=(n:TreeNode)=>valid(n)&&[n.name,n.id,...n.stats].join(' ').toLowerCase().includes(q.trim().toLowerCase())
  const results=nodes.filter(matches)
  const selected=byId.get(picked)!
  function zoom(factor:number){
    setView(v=>({...v,w:Math.max(175,Math.min(base.w*2,v.w*factor))}))
  }
  function focus(n:TreeNode){
    pick(n.id)
    setView(v=>({x:n.x,y:n.y,w:Math.min(v.w,1250)}))
  }
  function keys(e:React.KeyboardEvent){
    const step:Record<string,number[]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}
    if(step[e.key]){
      e.preventDefault()
      const [x,y]=step[e.key]
      setView(v=>({...v,x:v.x+x*v.w*.12,y:v.y+y*v.w*.12}))
    }else if(e.key==='Home')setView(base)
    else if(e.key==='+'||e.key==='=')zoom(.65)
    else if(e.key==='-')zoom(1.5)
  }
  const scale=view.w/700
  return <>
    <div className="mapTools">
      <label className="find"><Search size={16}/><input type="search" aria-label={t('Find passive','Найти узел')}
        placeholder={t('Find name, stat or ID','Название, свойство или ID')} value={q}
        onChange={e=>query(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&results.length)focus(results[0])}}/></label>
      <div className="switch">{['','common','1','2','nearby'].map(k=><button key={k} aria-pressed={filter===k}
        onClick={()=>{show(k);const rows=nodes.filter(n=>!k||n.set===k)
          if(rows.length){setView(fit(rows));pick(rows[0].id)}}}>
        {k&&<i style={{background:hue[k]}}/>}{labels[k]||t('All','Все')}</button>)}</div>
    </div>
    <div className="mapGrid">
      <div className="constellation">
        <svg tabIndex={0} role="group" aria-label={t('Passive tree','Дерево пассивок')}
          viewBox={[view.x-view.w/2,view.y-view.w*.375,view.w,view.w*.75].join(' ')}
          onKeyDown={keys}
          onPointerDown={e=>{
            const svg=e.currentTarget
            drag.current={x:e.clientX,y:e.clientY,v:view,scale:1/(svg.getScreenCTM()?.a||1),moved:false}
          }}
          onPointerMove={e=>{
            const d=drag.current
            if(!d)return
            const dx=e.clientX-d.x,dy=e.clientY-d.y
            if(!d.moved&&Math.hypot(dx,dy)<4)return
            d.moved=true
            e.currentTarget.setPointerCapture(e.pointerId)
            setView({...d.v,x:d.v.x-dx*d.scale,y:d.v.y-dy*d.scale})
          }}
          onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}}
          onPointerLeave={e=>{if(!e.currentTarget.hasPointerCapture(e.pointerId))drag.current=null}}
          ref={surface}>
          {data.edges.map(([a,b])=>{
            const from=byId.get(a)!,to=byId.get(b)!
            const muted=[from,to].some(n=>n.set==='nearby')
            return <line key={a+'-'+b} x1={from.x} x2={to.x} y1={from.y} y2={to.y}
              stroke={muted?hue.nearby:hue[from.set==='common'?to.set:from.set]} strokeWidth={scale*(muted?1.2:2.4)}
              opacity={valid(from)||valid(to)?.85:.2}/>
          })}
          {nodes.map(n=>{
            const radius=Math.max(3*scale,Math.min(data.demo?38:45,scale*(data.demo?23:n.kind==='passive'?11:16)))
            const chosen=n.id===picked
            const uri=n.icon&&data.art[n.icon]
            return <g transform={'translate('+n.x+' '+n.y+')'} key={n.id}
              onClick={()=>pick(n.id)} onDoubleClick={()=>focus(n)} style={{cursor:'pointer'}}
              opacity={chosen||matches(n)?1:.23}>
              <title>{n.name+' · '+labels[n.set]+' · #'+n.id+' '+n.stats.join(' ')}</title>
              <circle r={radius} fill="#122536" stroke={hue[n.set]} strokeWidth={Math.min(scale*2,radius/4)}/>
              {uri?<image href={uri} x={-radius*.88} y={-radius*.88} width={radius*1.76} height={radius*1.76} style={{clipPath:'circle(50%)'}}/>:
                <path d="M0 -7L5 0 0 7 -5 0Z" fill={hue[n.set]} transform={'scale('+radius/11+')'}/>}
              {chosen&&<circle r={radius+5*scale} fill="none" stroke="#fff1bc" strokeWidth={scale*2}/>}
              {(data.demo&&n.kind==='notable'||chosen)&&<text y={radius+scale*24} textAnchor="middle" fill="#fff1ce"
                stroke="#071018" strokeWidth={scale*5} paintOrder="stroke" fontSize={scale*16}>{n.name}</text>}
            </g>
          })}
        </svg>
        <div className="mapZoom">
          <button title={t('Zoom in','Приблизить')} onClick={()=>zoom(.65)}><Plus/></button>
          <button title={t('Zoom out','Отдалить')} onClick={()=>zoom(1.5)}><Minus/></button>
          <button title={t('Fit tree','Показать всё')} onClick={()=>setView(base)}><Scan/></button>
        </div>
      </div>
      <div className="passiveDetails">
        <div aria-live="polite">
          <small style={{color:hue[selected.set]}}>{labels[selected.set]} · #{selected.id}</small>
          <h2>{selected.name}</h2>
          {selected.stats.map((s,i)=><div key={i}>{s}</div>)}
        </div>
        <small>{t('Matches','Найдено')} · {results.length}</small>
        <div className="nodeList">
          {results.map(n=><button key={n.id} aria-pressed={picked===n.id} onClick={()=>focus(n)}>
            <i style={{background:hue[n.set]}}/>{n.name}<small>#{n.id}</small>
          </button>)}
        </div>
      </div>
    </div>
    <p className="caption">{data.version} · {data.allocated} {t('saved nodes and rewards plus adjacent nodes. Drag or use arrows, +, − and Home. Select a search result to center.',
      'узлов и наград в XML. Показаны также соседи. Перетаскивай карту или используй стрелки, +, − и Home. Выбери узел в списке для перехода.')}</p>
  </>
}
