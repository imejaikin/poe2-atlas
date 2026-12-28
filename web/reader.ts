// The static export carries only synthetic fixtures produced by the Python engine.
const node = document.getElementById('atlas-example')
export const reader = node ? JSON.parse(node.textContent!) : null
export const topics:string[] = reader ? Object.keys(reader.traces) :
  ["Winter's Bite",'Polcirkeln','Herald of Ice','Elemental Focus','Whisper of the Brotherhood',
   'Freeze','Shatter','Area Damage','Impale','Cold Damage','Lightning Damage']
const norm=(s:string)=>s.toLowerCase().replace(/[\s_’'-]/g,'')
function resolve(s:string){return topics.find(n=>norm(n)===norm(s))}
export function lookup(tool:string, args:unknown) {
  if(tool==='compare_build')return reader.plans[(args as {guide:string}).guide]
  if(tool==='graph_rag')return reader.questions[(args as {question:string}).question]
  if(tool==='character')return {...reader.character,cases:reader.cases}
  if(tool!=='connections') throw Error('Start the local lab for this tool.')
  const q=args as {topic:string;goal:string;discover?:boolean}
  const a=resolve(q.topic), b=q.discover?'*':resolve(q.goal)
  return (a&&b&&reader.traces[a][b]) || {paths:[],status:'unknown'}
}
