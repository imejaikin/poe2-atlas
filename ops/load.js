import http from 'k6/http'
import { check } from 'k6'
import { Trend, Counter } from 'k6/metrics'

const validIndex=x=>__ENV.ATLAS_LOAD_INDEX==='1' ? x.version!=='synthetic' : x.version==='synthetic'
const graph = new Trend('graph_ms', true)
const search = new Trend('search_ms', true)
const graphCold = new Trend('first_graph_ms', true)
const searchCold = new Trend('first_search_ms', true)
const failures = new Counter('invalid_responses')
const arrival = {executor:'constant-arrival-rate', rate:10, timeUnit:'1s',
  duration:'30s', preAllocatedVUs:3, maxVUs:8}
export const options = {
  scenarios: { graph:{...arrival,exec:'trace'}, search:{...arrival,exec:'find'} },
  summaryTrendStats:['med','p(95)','p(99)','max'],
  thresholds: {graph_ms:['p(95)<100'], dropped_iterations:['count==0'],
    invalid_responses:['count==0'], http_req_failed:['rate==0'], iterations:['count>=600']},
}

function run(tool, body, timings, valid) {
  const r = http.post('http://127.0.0.1:8765/api/v1/run/'+tool, JSON.stringify(body),
    {headers:{'Content-Type':'application/json','X-Atlas-Lab':'1'},timeout:'5s'})
  timings.add(r.timings.duration)
  const ok = check(r,{[tool]:res=>res.status===200 && valid(res.json())})
  failures.add(ok?0:1)
}
function connections(t) {
  run('connections',{topic:"Winter's Bite",discover:true},t,
    x=>validIndex(x) && x.paths.some(p=>p.some(e=>e.to==='Herald of Ice')))
}
function query(t) {
  run('rag',{query:'Freeze',mode:'lexical_guided'},t,
    x=>validIndex(x) && x.hits.some(h=>h.name==='Freeze'))
}
export function setup() { connections(graphCold); query(searchCold) }
export function trace() { connections(graph) }
export function find() { query(search) }

export function handleSummary(data) {
  const stats={}
  for (const key of ['first_graph_ms','first_search_ms','graph_ms','search_ms','iterations',
                      'http_reqs','invalid_responses','dropped_iterations','http_req_failed'])
    stats[key]=data.metrics[key]?.values
  const report=JSON.stringify(stats,null,2)+'\n'
  return {stdout:report, 'build/load.json':report}
}
