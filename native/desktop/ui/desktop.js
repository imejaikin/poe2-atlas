'use strict'
const {invoke} = window.__TAURI__.core
const el = id => document.getElementById(id)
let info, ru = false, waiting = false
const t = (en, russian) => ru ? russian : en
const message = code => ({
  save: t('Choose a saved PoB2 XML with a character level, up to 8 MB.', 'Выбери сохранение PoB2 с уровнем персонажа, в формате XML до 8 МБ.'),
  runtime: t('The bundled runtime is incomplete. Reinstall Atlas.', 'Не хватает файлов приложения. Переустанови Atlas.'),
  job: t('Windows could not isolate the Lab process.', 'Windows не удалось изолировать процесс Lab.'),
  config: t('Could not save your settings. Check the app data folder.', 'Не удалось сохранить настройки. Проверь доступ к папке приложения.'),
  timeout: t('Lab took too long to start. Try again.', 'Запуск Lab занял слишком много времени. Повтори попытку.'),
  stopped: t('Lab stopped unexpectedly. Your save remains on disk.', 'Lab неожиданно остановился. Сохранение осталось на диске.'),
  busy: t('Lab is already running.', 'Lab уже запущен.')
})[code] || t('Could not start Lab. Check the files below and try again.', 'Не удалось запустить Lab. Проверь файлы ниже и повтори запуск.')
function feedback(text, error=false) {
  el('feedback').textContent = text
  el('feedback').classList.toggle('error',error)
}
function lock(on) {
  waiting=on
  for (const b of document.querySelectorAll('button')) b.disabled=on
  if(!on && info){
    el('go').disabled=!info.runtime || !info.build
    el('demo').disabled=!info.runtime
  }
}
function row(name,title,ready,path,field) {
  const box=document.createElement('div')
  box.className='row'
  const dot=document.createElement('i')
  dot.className=ready?'ok':'missing'
  dot.textContent=ready?'✓':'–'
  const text=document.createElement('div')
  const label=document.createElement('b')
  label.textContent=name
  const sub=document.createElement('small')
  sub.textContent=title
  text.append(label,sub)
  if (path) {
    const file=document.createElement('small')
    file.className='path'
    file.title=path
    file.textContent=path
    text.append(file)
  }
  box.append(dot,text)
  if(field) {
    const b=document.createElement('button')
    b.textContent=t('Browse…','Выбрать…')
    b.setAttribute('aria-label',name+' · '+b.textContent)
    b.onclick=async()=>{
      lock(true)
      try {
        await invoke('choose',{field})
        info=await invoke('status')
        render()
      } catch(e){feedback(message(e),true)} finally {lock(false)}
    }
    box.append(b)
  }
  return box
}
function render(){
  document.documentElement.lang=ru?'ru':'en'
  el('lang').textContent=ru?'EN':'RU'
  el('title').textContent=t('Open a build','Открыть билд')
  el('lead').textContent=t('Choose an XML saved in Path of Building 2, or explore a sample character.', 'Выбери XML из Path of Building 2 или посмотри учебного персонажа.')
  const s=info.settings
  el('build').replaceChildren(row(info.build?s.build.split(/[\\/]/).pop():t('PoB2 save','Сохранение PoB2'),
    info.build?t('Found on this PC','Файл найден'):t('Choose an XML file','Выбери XML-файл'),info.build,s.build,'build'))
  el('go').textContent=t('Check my build','Проверить билд')
  el('demo').textContent=t('Try the demo','Открыть демо')
  el('health').textContent=t('Local files and diagnostics','Локальные файлы и диагностика')
  el('rows').replaceChildren(
    row('Python 3.13 · Lab',info.runtime?t('Included with Atlas','Входит в Atlas'):message('runtime'),info.runtime),
    row(t('Data folder','Папка данных'),info.index?t('Local index found','Индекс найден'):t('Journal and optional local index','Журнал и необязательный индекс'),info.index,s.home,'home'),
    row('Path of Building 2',info.pob?t('Engine files found','Файлы движка найдены'):t('Optional for native simulations','Для расчётов в PoB'),info.pob,s.pob,'pob'),
    row('_SimpleGraphic.def.lua',info.graphics?t('Graphics stub found','Файл найден'):t('Required for native simulations','Нужен для расчётов в PoB'),info.graphics,s.graphics,'graphics'))
  el('security').textContent=t('Use trusted PoB files only. Native simulations run their DLL and Lua code. Paths are saved after launch.', 'Выбирай только доверенные файлы PoB. При расчёте выполняются их DLL и Lua. Пути сохраняются после запуска.')
  el('local').textContent=t('Your XML stays on this PC','XML остаётся на этом компьютере')
  feedback(info.runtime?t('Close Lab to return here.','Закрой Lab, чтобы вернуться сюда.'):message('runtime'),!info.runtime)
  lock(false)
}
async function start(personal){
  if(waiting)return
  lock(true)
  feedback(t('Starting the local engine…','Запускаю локальный движок…'))
  try{await invoke('launch',{personal,ru});feedback(t('Lab closed.','Lab закрыт.'))}
  catch(e){feedback(message(e),true)}
  finally{lock(false)}
}
window.backendStopped=()=>{lock(false);feedback(message('stopped'),true)}
el('lang').onclick=()=>{ru=!ru;render()}
el('demo').onclick=()=>start(false)
el('go').onclick=()=>start(true)
invoke('status').then(data=>{
  info=data
  ru=info.settings.ru
  render()
  if(info.smoke!==null)start(info.smoke)
}).catch(e=>feedback(message(e),true))
