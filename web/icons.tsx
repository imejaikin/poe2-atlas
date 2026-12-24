import React from 'react'
import {ImagePlus, Undo2} from 'lucide-react'
import {useText} from './locale'

export const Icons=React.createContext<Record<string,string>>({})
const key='atlas.icons.v1'
export function restoreIcons():Record<string,string>{
  try {
    const data=JSON.parse(localStorage.getItem(key)||'{}')
    return Object.fromEntries(Object.entries(data).filter(([,v])=>typeof v==='string' && /^data:image\/(png|webp);base64,/.test(v))) as Record<string,string>
  } catch {return {}}
}
export function ArtControl({name,update}:{name:string;update:(v:Record<string,string>)=>void}){
  const {t}=useText()
  const images=React.useContext(Icons)
  const [error,warn]=React.useState('')
  const input=React.useRef<HTMLInputElement>(null)
  function change(url?:string){
    const next={...images}
    if(url)next[name]=url
    else delete next[name]
    try {localStorage.setItem(key,JSON.stringify(next)); warn('')}
    catch {warn(t('Browser storage unavailable. Changes last until reload.','Хранилище недоступно. Изменения действуют до перезагрузки.'))}
    update(next)
  }
  async function load(file:File){
    const invalid=()=>warn(t('Choose a valid PNG or WebP up to 256 KB.','Выбери PNG или WebP до 256 КБ.'))
    if(!['image/png','image/webp'].includes(file.type)||file.size>262144) return invalid()
    const r=new FileReader()
    r.onerror=invalid
    r.onload=async()=>{
      const img=new Image()
      img.src=String(r.result)
      try {await img.decode();change(img.src)}catch{invalid()}
    }
    r.readAsDataURL(file)
  }
  return <div className="artControl">
    <input ref={input} type="file" hidden accept="image/png,image/webp" onChange={e=>{
      const file=e.target.files?.[0]
      if(file)void load(file)
      e.target.value=''
    }}/>
    <button className="icon" title={t('Choose a local icon · PNG or WebP · stored only in this browser','Своя иконка · PNG или WebP · хранится только в браузере')} onClick={()=>input.current?.click()}><ImagePlus/></button>
    {images[name]&&<button className="icon" title={t('Restore symbol','Вернуть символ')} onClick={()=>change()}><Undo2/></button>}
    {error&&<small role="alert">{error}</small>}
  </div>
}
