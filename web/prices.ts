export type Rates=Record<string,number>
export type Signal={samples:number,median:number|null,low:number|null,gap:boolean,cheap_count:number,
  sales:number,sold_median:number|null,stale:number,dated:number,demand:string,target:number|null,
  margin:number|null,basis:number|null,decision:string}
export type Quote={values:string,cost:string,sales:string,at:number,ages?:(number|undefined)[],signal?:Signal}
export const blank:Quote={values:'',cost:'',sales:'',at:0}
const aliases:Record<string,string>={
  chaos:'chaos',c:'chaos','сфера хаоса':'chaos','сферы хаоса':'chaos','сфер хаоса':'chaos',
  divine:'divine',div:'divine','божественная сфера':'divine','божественные сферы':'divine','божественных сфер':'divine',
  exalted:'exalted',ex:'exalted','сфера возвышения':'exalted','сферы возвышения':'exalted','сфер возвышения':'exalted'
}
const amount=/^(\d+(?:[.,]\d+)?)\s*[x×]?\s*([a-zа-яё ]+)$/i
const marker=/~(?:b\/o|price)\s+/i
const numeric=/^\d+(?:[.,]\d+)?$/
export function numbers(text:string){
  const tokens=text.trim().split(/\s+/)
  if(tokens.length>1000||tokens.some(x=>!numeric.test(x)))return []
  const data=tokens.map(x=>Number(x.replace(',','.')))
  return data.every(x=>x<=1e9)?data.sort((a,b)=>a-b):[]
}
export function median(a:number[]){
  return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2
}
// Trade shows the same ask in the item footer and its price panel. Use one representation only.
export function readAsks(text:string,rates:Rates={},ages:(number|undefined)[]=[]):number[]{
  if(text.length>1000000)return []
  const manual=numbers(text)
  if(manual.length)return manual
  const lines=text.replace(/\r/g,'').replace(/[ \t\u00a0]+/g,' ').split('\n').map(s=>s.trim())
  const marked=lines.filter(x=>marker.test(x))
  const asks:{chaos:number,hours?:number}[]=[]
  let readingAge=false
  for(const s of lines){
    if(readingAge){
      const age=s.match(/(?:^|\s)(\d+)\s+(minute|hour|day|week|минут[ыау]?|мин\.|час(?:а|ов)?|ч\.|день|дня|дней|недел[июья])s?\s+(?:ago|назад)/i)
      if(age){
        const unit=age[2].toLowerCase()
        const hours=Number(age[1])*(/^(week|нед)/.test(unit)?168:/^(day|д)/.test(unit)?24:/^(min|мин)/.test(unit)?1/60:1)
        if(hours<=1e6)asks[asks.length-1].hours=hours
        readingAge=false
      }
    }
    if(marked.length&&!marker.test(s))continue
    const value=s.replace(/^.*?~(?:b\/o|price)\s+/i,'').replace(/^(?:(?:negotiable|asking|exact) )?price:\s*/i,'')
      .replace(/ orbs?$/i,'').trim().toLowerCase()
    const m=value.match(amount)
    const unit=m&&aliases[m[2]]
    if(!m||!unit){
      if(marked.length||/^\d+(?:[.,]\d+)?\s*[x×]\s*\S/i.test(value)||/^\d+\s+(regal|alchemy|vaal|mirror)$/i.test(value))return []
      continue
    }
    const rate=unit==='chaos'?1:rates[unit]
    const n=Number(m[1].replace(',','.'))*rate
    if(!Number.isFinite(n)||n<.000001||n>1e9||asks.length>=1000)return []
    asks.push({chaos:Number(n.toFixed(8))})
    readingAge=true
  }
  asks.sort((a,b)=>a.chaos-b.chaos)
  ages.push(...asks.map(x=>x.hours))
  return asks.map(x=>x.chaos)
}

export function evidence({values,cost,sales,ages}:Quote,craft:boolean,essence=0){
  const prices=numbers(values)
  const sold=numbers(sales)
  if(!(prices.length||sold.length)||prices[0]===0||sold[0]===0||
    (values.trim()&&!prices.length)||(sales.trim()&&!sold.length))return null
  const paid=numbers(cost)
  const total=craft&&paid.length===1?paid[0]+essence:undefined
  return {listings:prices.length?prices.map((chaos,i)=>({chaos,hours:ages?.[i]})):undefined,
    sales:sold.length?sold.map(chaos=>({chaos})):undefined,cost:total}
}
