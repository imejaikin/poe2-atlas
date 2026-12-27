import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Loot } from './loot'
import {
  UserRound, Orbit, Route, ArrowRight, ArrowUpRight, CircleHelp, RotateCcw, Telescope,
  BookOpen,
  ChartNoAxesColumn,
  Scale,
  History,
  Activity,
  Database, PackageOpen,

  ChevronDown,
  ArrowLeftRight,
  Search,
  Check,
  X,
  Menu,
  FlaskConical,
  FileText,
} from 'lucide-react'
import { Locale, Language, useText, questionText, conditionRu, fieldText } from './locale'
import { Compass, Seal, panorama } from './art'
import { Planner, SearchResult } from './optimizer'
import './theme.css'
import './edition.css'
import {Profile,Character} from './character'
import {reader,lookup,topics} from './reader'
import {Icons,ArtControl,restoreIcons} from './icons'

type Run = { hit1: number; recall5: number; mrr10: number; top: string[]; p50_ms: number }
type Case = {
  review?: { reviewer: string; coverage: 'full' | 'partial' | 'none'; en: string; ru: string }
  source?: string
  id: string
  question: string
  split: string
  predicted: string
  route: string
  targets: string[]
  runs: Record<string, Run>
}
type Snapshot = { site: string; indexed: string }
type Diff = {
  before: Snapshot
  after: Snapshot
  counts: Record<string, number>
  impact?: {saved:string; total:number; same_index:boolean; hits:{
    changed:string; target:string; slots:string[]; path:Edge[]; source:string; note?:{url:string; patch:string}
  }[]}
  patch_matches: number
  changes: {
    note?: { patch: string; url: string; en: string; ru: string }
    name: string
    kind: string
    status: string
    source: string
    lines: string[]
    truncated: boolean
  }[]
  truncated: boolean
}
type Stats = {
  example?: SearchResult
  personal: boolean
  changes?: Diff
  recent: { tool: string; status: string; ms: number; queue_ms?:number; run_ms?:number }[]
  report: {
    profile: string
    dataset_sha256: string
    comparison?: {
      axis?: 'ranker' | 'corpus'
      groups: Record<string, { recall5?: { delta: number; improved: string[]; regressed: string[] } }>
    }
    index: { chunks: number; site_version: string }
    cases: Case[]
    summary: Record<
      string,
      { questions: number; ranked: number; route_accuracy: number; methods: Record<string, Run>
        reviewed?: number; sufficient?: number }
    >
  }
}
type Edge = { reference?: string; relation?: string; from: string; to: string; condition: string; evidence: string; source: string; cached?: string }
type Result = {
  status?: string
  action?: string
  paths?: Edge[][]
  topic?: string
  counts?: {effect_edges:number; support_pairs:number; effect_nodes:number}
  incoming?: Edge[]
  modifiers?: Edge[]
  conflicts?: Edge[]
  compatible?: {skill:string; support:string; source:string; gem_source:string}[]
  frontier?: { changes: number[]; dps: number; life: number; chaos: number; points: number }[]
  trace?: { tool: string; ms: number }[]
  rejected?: { changes: number[]; reason: string; failed?: string[] }[]
  requires?: string[]
  warnings?: unknown[]
}
type Tab = 'character' | 'graph' | 'advisor' | 'optimizer' | 'evaluation' | 'changes' | 'traces' | 'loot'
const actions: Record<string, [string, string]> = {
  rag: ['Search references', 'Поиск по справочнику'],
  external: ['Check a live source', 'Проверка внешнего источника'],
  clarify: ['Ask for context', 'Уточнение запроса'],
  brief: ['Read build', 'Чтение билда'],
  simulate: ['Simulate in PoB', 'Расчёт в PoB'],
  guides: ['Find a guide', 'Поиск гайда'],
  paths: ['Explore passives', 'Подбор пассивок'],
  support_check: ['Check compatibility', 'Проверка совместимости'],
  craft: ['Check modifiers', 'Проверка модификаторов'],
  synergies: ['Find interactions', 'Поиск связок'],
  compatible_only: ['Compatible with this skill', 'Совместимо с этим умением'],
  unknown_compatibility: ['Compatibility unknown', 'Совместимость неизвестна'],
  incompatible: ['Incompatible', 'Несовместимо'],
  insufficient_evidence: ['Missing evidence', 'Недостаточно данных'],
  needs_context: ['More details needed', 'Нужны подробности'],
  disabled_or_ambiguous: ['Check skill and weapon set', 'Проверь умение и комплект оружия'],
  no_feasible_scenario: ['No combination meets the limits', 'Нет подходящих комбинаций'],
  review_warnings: ['Check the warnings', 'Проверь предупреждения'],
  calculated: ['Comparison complete', 'Сравнение готово'],
  simulated: ['Simulation complete', 'Расчёт готов'],
  unavailable: ['Local data unavailable', 'Нет локальных данных'],
  step_limit: ['Step limit reached', 'Достигнут лимит шагов'],
  snapshot_changed: ['Save changed during calculation', 'Сохранение изменилось во время расчёта'],
  references: ['Sources found', 'Источники найдены'],
  snapshot: ['Build overview', 'Обзор билда'],
  candidates_only: ['Possible interactions', 'Возможные связки'],
  ok: ['OK', 'Готово'],
  failed: ['Failed', 'Ошибка'],
  budget: ['Over budget', 'Выше бюджета'],
  same_slot: ['Conflicting slot', 'Конфликт слотов'],
}
function useLabel() {
  const { t } = useText()
  return (k: string) => (actions[k] ? t(...actions[k]) : k.replaceAll('_', ' '))
}
async function call(tool: string, args: unknown) {
  if(reader)return lookup(tool,args) as Result
  const req = await fetch('/api/v1/run/' + tool, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Atlas-Lab': '1' },
    body: JSON.stringify(args),
  })
  const result = await req.json()
  if (!req.ok) throw Error(typeof result.detail === 'string' ? result.detail : String(req.status))
  return result as Result
}
function ErrorText({ message }: { message: string }) {
  const { t } = useText()
  if (!message) return null
  return (
    <div role="alert">
      {t(
        'Could not complete the check. Verify the inputs and local data.',
        'Не удалось выполнить проверку. Проверь параметры и локальные данные.',
      )}
      <details>
        <summary>{t('Technical details', 'Технические подробности')}</summary>
        <pre>{message}</pre>
      </details>
    </div>
  )
}
function Graph({ personal, refresh, compare, update }: {compare:(name:string)=>void;update:(v:Record<string,string>)=>void; personal: boolean; refresh: () => void }) {
  const { t, fmt } = useText()
  const [source, start] = useState("Winter's Bite"),
    [goal, end] = useState('Herald of Ice')
  const [paths, save] = useState<Edge[][]>(),
    [error, fail] = useState(''),
    [busy, wait] = useState(false)
  const [selected, select] = useState(-1),
    [which, pick] = useState(0)
  const path = paths?.[which]
  const [active,focusNode]=useState(0)
  const names=path?.length ? [path[0].from,...path.map(e=>e.to)] : []
  const edge=path?.[Math.max(active-1,0)]!
  const kind=(name:string)=>({
    "Winter's Bite":t('Unique dagger','Уникальный кинжал'),Freeze:t('Ailment','Состояние'),
    Shatter:t('On death','При смерти'),'Herald of Ice':t('Herald skill','Вестник'),
    Polcirkeln:t('Unique ring','Уникальное кольцо')
  } as Record<string,string>)[name]||t('Mechanic','Механика')
  const [discovery, explore] = useState<Result>()
  async function run(a = source, b = goal, discover = false) {
    explore(undefined)
    save(undefined)
    wait(true)
    fail('')
    select(-1)
    focusNode(0);pick(0)
    try {
      const data = await call('connections', discover ? {topic:a, discover:true} : {topic:a, goal:b})
      if (discover) explore(data)
      save(data.paths)
    } catch (e) {
      save(undefined)
      fail(String(e))
    } finally {
      wait(false)
      refresh()
    }
  }
  useEffect(() => {
    void run()
  }, [])
  function choose(a: string, b: string) {
    start(a)
    end(b)
    void run(a, b)
  }
  return (
    <>
      <p className="intro">
        {personal
          ? t(
              'Follow a mechanic through the local index and check each requirement.',
              'Проверь по локальной базе, как работают механики и при каких условиях.',
            )
          : t(
              'Trace an effect from an item to a skill and inspect each condition.',
              'Проследи путь от предмета до умения и проверь условия каждого шага.',
            )}
      </p>
      <datalist id="topics">{topics.map(n=><option key={n}>{n}</option>)}</datalist>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void run()
        }}
        className="chainForm"
      >
        <label>
          {t('From', 'Откуда')}
          <input
            required
            maxLength={180}
            disabled={busy}
            list="topics" value={source}
            onChange={(e) => start(e.target.value)}
          />
        </label>
        <button
          type="button"
          className="icon"
          aria-label={t('Swap endpoints', 'Поменять местами')}
          disabled={busy}
          onClick={() => choose(goal, source)}
        >
          <ArrowLeftRight />
        </button>
        <label>
          {t('To', 'Куда')}
          <input
            required
            maxLength={180}
            disabled={busy}
            list="topics" value={goal}
            onChange={(e) => end(e.target.value)}
          />
        </label>
        <button className="primary" disabled={busy}>
          <Route size={18}/>{busy ? t('Tracing…', 'Ищем…') : t('Trace path', 'Найти связь')}
        </button>
        <button type="button" className="discover" aria-label={t('Discover from', 'Найти связки от')+' '+source}
          title={t('Find related effects and conflicts','Найти связи и конфликты')} disabled={busy || !source.trim()} onClick={() => run(source, goal, true)}>
          <Telescope size={18}/>{t('Discover','Исследовать')}
        </button>
      </form>
      <ErrorText message={error} />
      {discovery?.counts && <p>{fmt(discovery.counts.effect_edges)} {t('effect links', 'связей эффектов')} · {fmt(discovery.counts.support_pairs)} {t('support pairs', 'сочетаний камней')}</p>}
      {discovery && <div className="findings">
        {([['conflicts',t('Possible conflicts','Возможные конфликты')], ['incoming',t('Prerequisites and sources','Условия и источники')], ['modifiers',t('Modifiers','Модификаторы')]] as const).map(([field,title])=>{
          const edges=discovery[field] || []
          return edges.length ? <details key={field} open={field==='conflicts'}>
            <summary>{title} · {edges.length}</summary>
            {edges.map((edge,i)=><div className="linkFact" key={i}>
              <b>{edge.from} → {edge.to}</b> {t(edge.condition, conditionRu(edge.condition))}
              <div>{edge.evidence} · {personal ? <a href={edge.source} target="_blank" rel="noreferrer">{edge.reference}</a> : edge.reference}</div>
            </div>)}
          </details> : null
        })}
        {!!discovery.compatible?.length && <details><summary>{t('Compatible supports and skills · sample','Совместимые камни и умения · примеры')}</summary>
          {discovery.compatible.map((c,i)=><div key={i}><a href={c.source} target="_blank" rel="noreferrer">{c.skill.replaceAll('_',' ')}</a> + <a href={c.gem_source} target="_blank" rel="noreferrer">{c.support}</a></div>)}
        </details>}
      </div>}
      {!!paths && paths.length > 1 && (
        <div className="switch branch">
          {paths.map((_, i) => (
            <button
              key={i}
              aria-pressed={i === which}
              onClick={() => {
                focusNode(0);pick(i)
                select(-1)
              }}
            >
              {discovery ? paths[i].at(-1)?.to : t('Path', 'Путь')+' '+(i+1)}
            </button>
          ))}
        </div>
      )}
      {path?.length ? (
        <>
<div className="map">
            {panorama}
            <div className="sky" aria-hidden="true">
              <svg viewBox="-500 -150 1000 300" preserveAspectRatio="xMidYMid slice">
                {Array.from({length:6},(_,i)=><circle key={i} r={[124,130,235,253,365,376][i]} strokeDasharray={i%2?'1 4':'none'}/>)}
                {Array.from({length:8},(_,i)=><path key={i} transform={'rotate('+(i*45+22.5)+')'} d="M124 0h250m-235 -5 5 5 -5 5 -5 -5Z"/>)}
              </svg>
            </div>
            <div className="mapTitle">
              <span><Route size={16}/> {t('Effect path','Цепочка эффектов')} · {path.length} {t('steps','шаг.')}</span>
              <button onClick={()=>choose("Winter's Bite",'Herald of Ice')} title={t('Reset path','Сбросить путь')}><RotateCcw size={15}/></button>
            </div>
            <div className="nodes" role="group" aria-label={t('Select a node with the arrow keys','Выбор узла стрелками')}>
              {names.map((name, i) => {
                const j = Math.max(i - 1, 0)
                return <button className="node" aria-label={name} key={i} aria-pressed={i===active}
                  onClick={()=>{focusNode(i);select(i===active && selected===j ? -1 : j)}}
                  onKeyDown={e=>{
                    const next=({ArrowRight:i+1,ArrowLeft:i-1,Home:0,End:path.length} as Record<string,number>)[e.key]
                    if(next===undefined)return
                    e.preventDefault()
                    const k=(next+names.length)%names.length
                    focusNode(k);select(Math.max(k-1,0))
                    e.currentTarget.parentElement!.querySelectorAll('button')[k].focus()
                  }}
                  aria-controls={'step' + j} title={t(path[j].condition,conditionRu(path[j].condition))}>
                    <Seal name={name} />
                    <span data-kind={kind(name)}>{name}</span>
                    {i < path.length && <i aria-hidden="true" />}
                  </button>
              })}
            </div>
          </div>
          <div className="analysis">
          <div>
          <div className="bar">
            <h2>{t('Activation conditions', 'Условия срабатывания')}</h2>
            <small>{t('Select a step for evidence', 'Выбери шаг для проверки')}</small>
          </div>
          <div className="steps">
            {path.map((e, i) => (
              <div className="step" key={i}>
                <button className="stepHead" aria-expanded={selected === i} aria-controls={'step' + i}
                  onClick={() => {focusNode(i+1);select(selected === i ? -1 : i)}}>
                  <span className="number">{i + 1}</span>
                  <b>{e.from} → {e.to}</b>
                  <span>{t(e.condition, conditionRu(e.condition))}</span>
                  <ChevronDown size={17} />
                </button>
                <div className="proof" id={'step' + i} hidden={selected !== i}>
                  <blockquote lang="en">{e.evidence}</blockquote>
                  {personal ? <small>
                      <a href={e.source} target="_blank" rel="noreferrer">{e.reference || e.source}</a> · {e.cached}
                    </small> : <small>{t('Synthetic example','Учебный пример')} · {e.reference}</small>}
                </div>
              </div>
            ))}
          </div>
          </div>
          <div className="inspect">
            <div className="inspectName">
              <Seal name={names[active]}/>
              <div aria-live="polite">
                <small>{kind(names[active])}</small>
                <h2>{names[active]}</h2>
              </div>
              <ArtControl name={names[active]} key={names[active]} update={update}/>
            </div>
            <p>{t(edge.condition,conditionRu(edge.condition))}</p>
            <small className="reference"><BookOpen size={15}/>{personal ?
              <a href={edge.source} target="_blank" rel="noreferrer">{edge.reference || edge.source}</a> :
              t('Sample · ','Пример · ')+edge.reference}</small>
            <button className="compare" onClick={()=>compare(names[active])}>
             {t('Compare upgrades','Сравнить улучшения')}<ArrowRight size={17}/></button>
          </div>
          </div>
        </>
      ) : paths && !busy && (!discovery || discovery.status === 'unknown') ? (
        <section className="empty">
          <Orbit />
          <h2>{t('No known path', 'Связь не найдена')}</h2>
          <p>
            {t(
              'The current index cannot establish this interaction. Try one of these examples.',
              'Имеющихся данных недостаточно для подтверждения. Попробуй один из примеров.',
            )}
          </p>
          <div className="row">
            {["Winter's Bite", 'Polcirkeln'].map((n) => (
              <button key={n} onClick={() => choose(n, 'Herald of Ice')}>
                {n} → Herald of Ice
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </>
  )
}

function Evaluation({ report: r }: { report: Stats['report'] }) {
  const { t, fmt, language } = useText(),
    label = useLabel()
  const [split, pick] = useState(r.summary.bilingual ? 'bilingual' : r.summary.unseen ? 'unseen' : r.summary.test ? 'test' : Object.keys(r.summary)[0])
  const [query, filter] = useState(''),
    [misses, toggle] = useState(false)
  const s = r.summary[split],
    key = s.methods.guided ? 'guided' : 'lexical_guided'
  const standard = r.dataset_sha256 === '7e3bced5b9461034336029d5c590339730b78d263403ce7e1effbbeaa7b0bcfd'
  const field = [
    '1a8b4c9bd18a565d3229402775cb4d15feece2c2a74efbf50d4f4c83c2c7494a',
    '71d79641e6144b0a7a9e1a455c3be01e63c4b5e6c34688743dc053735f896d9d',
    'ed45b772647c3faacfc4d750fff3e42a167f7c62cd5fd1b72a316535aeb8e4d0',
    'c362a4ce3a2b8c339e1e5fdb288da8b26128b8a13743f767edaab432a0683682',
  ].includes(r.dataset_sha256)
  const delta = r.comparison?.groups[split]?.recall5
  const en = (c: Case) =>
    field ? fieldText(c.id, c.question) : questionText(c.id, c.question, 'en', standard)
  const ru = (c: Case) => field ? fieldText(c.id, c.question, 'ru') : c.question
  const visible = r.cases.filter(
    (c) =>
      c.split === split &&
      (!misses || c.predicted !== c.route || c.runs[key]?.recall5 < 1 || (c.review && c.review.coverage !== 'full')) &&
      [c.id, c.question, en(c), ru(c), c.route, ...c.targets, ...c.targets.map((v) => v.replaceAll('_', ' '))]
        .join(' ')
        .toLowerCase()
        .includes(query.toLowerCase()),
  )
  const names: Record<string, string> = {
    bm25: 'BM25',
    dense: t('Dense E5', 'Векторный E5'),
    hybrid: t('Hybrid baseline', 'Гибридный поиск'),
    lexical_guided: t('Lexical + rules', 'Лексика и правила'),
    guided: t('Hybrid + rules', 'Гибрид и правила'),
    cross_encoder: t('Cross-encoder', 'Кросс-энкодер'),
  }
  const splits: Record<string, string> = {
    dev: t('Dev', 'Разработка'),
    test: t('Test', 'Тест'),
    diagnostic: t('Diagnostic', 'Диагностика'),
    chat: t('Chat', 'Чат'),
    reddit: 'Reddit',
    holdout: t('Holdout', 'Контроль'),
    fresh: 'Reddit 1.3',
    unseen: 'Reddit 1.4',
    bilingual: 'RU / EN 1.5',
  }
  const pct = (n: number) => fmt(n * 100, 1) + '%'
  return (
    <>
      <div className="bar">
        <p>
          {t('Ranked questions', 'Вопросов для поиска')} {s.ranked} / {s.questions}
        </p>
        <div className="switch">
          {Object.keys(r.summary).map((v) => (
            <button key={v} aria-pressed={split === v} onClick={() => pick(v)}>
              {splits[v] || v}
            </button>
          ))}
        </div>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>{t('Method', 'Метод')}</th>
              <th>Hit@1</th>
              <th>Recall@5</th>
              <th>MRR@10</th>
              <th>{t('Median', 'Медиана')}</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(s.methods).map(([m, v]) => (
              <tr key={m} className={m === key ? 'current' : ''}>
                <td>{names[m] || m}</td>
                <td>{pct(v.hit1)}</td>
                <td>
                  <span className="meter">
                    <i style={{ width: pct(v.recall5) }} />
                  </span>
                  {pct(v.recall5)}
                </td>
                <td>{fmt(v.mrr10, 3)}</td>
                <td>
                  {fmt(v.p50_ms, 1)} {t('ms', 'мс')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="caption">
        {delta && (
          <>
            {r.comparison?.axis === 'corpus'
              ? t('Index change', 'Смена индекса')
              : t('Ranking change', 'Смена алгоритма')}{' · '}
            Recall@5{' '}
            <b>
              {delta.delta > 0 ? '+' : ''}
              {fmt(100 * delta.delta, 2)} {t('pp', 'п. п.')}
            </b>
            {' · '}
            {t('Improved', 'Улучшений')} {delta.improved.length} · {t('Regressed', 'Ухудшений')}{' '}
            {delta.regressed.length}
            <br />
          </>
        )}
        {s.reviewed && <>
          {t('Enough evidence in five excerpts', 'Достаточно данных в пяти фрагментах')}{' '}
          <b>{s.sufficient} / {s.reviewed}</b> · {t('Reviewed cases', 'Проверенные вопросы')} ({names[key]}{r.cases.find(c => c.split === split && c.review)?.review?.reviewer === 'Codex AI' ? ' · Codex AI' : ''})
          <br />
        </>}
        {t('Correct first action', 'Правильно выбрано первое действие')} <b>{pct(s.route_accuracy)}</b> ·{' '}
        {t('Cases scored using', 'Метод для примеров')} {names[key]}
      </p>
      <div className="bar">
        <h2>
          {t('Questions', 'Вопросы')} ({visible.length})
        </h2>
        <div className="row">
          <label className="find">
            <Search size={16} />
            <input
              type="search"
              aria-label={t('Filter cases', 'Поиск по вопросам')}
              placeholder={t('Question or source', 'Вопрос или источник')}
              value={query}
              onChange={(e) => filter(e.target.value)}
            />
          </label>
          <button aria-pressed={misses} onClick={() => toggle(!misses)}>
            {t('Misses only', 'Только ошибки')}
          </button>
        </div>
      </div>
      {visible.map((c) => (
        <details key={c.id}>
          <summary>
            <em>{c.id}</em> {language === 'en' ? en(c) : ru(c)}
          </summary>
          {c.question !== (language === 'en' ? en(c) : ru(c)) && <p lang={language === 'en' ? 'ru' : 'en'}>{c.question}</p>}
          {c.source &&
            /^https:\/\/www\.reddit\.com\/r\/(?:pathofexile2|pathofexile2builds)\/comments\/[a-z0-9]+$/i.test(
              c.source,
            ) && (
              <p>
                <a href={c.source} target="_blank" rel="noreferrer">
                  {t('Adapted from a Reddit discussion', 'По мотивам обсуждения на Reddit')}
                </a>
              </p>
            )}
          <p>
            {t('First action', 'Первое действие')} — {label(c.predicted)}. {t('Expected', 'Ожидалось')} —{' '}
            {label(c.route)}.
          </p>
          {c.review && (
            <p>
              <b>{c.review.coverage === 'full' ? t('Sufficient', 'Достаточно') : t('Evidence gap', 'Не хватает данных')}</b>
              {' · '}{c.review.reviewer} — {language === 'en' ? c.review.en : c.review.ru}
            </p>
          )}
          {c.targets.length > 0 && <b>{c.targets.join(' + ')}</b>}
          {Object.entries(c.runs).map(([name, v]) => (
            <p key={name}>
              {names[name]} ·{' '}
              {v.top.slice(0, 5).map((slug, i) => (
                <span className={c.targets.includes(slug) ? 'hit' : ''} key={slug}>
                  {i ? ' → ' : ''}
                  {slug}
                </span>
              ))}
            </p>
          ))}
        </details>
      ))}
      {!visible.length && <p>{t('No matching questions.', 'По этому запросу вопросов нет.')}</p>}
    </>
  )
}
function Workbench({personal, refresh}: {
  personal: boolean
  refresh: () => void
}) {
  const { t, fmt } = useText(),
    label = useLabel()
  const [question, ask] = useState<string>()
  const [skill, setSkill] = useState(''),
    [setNo, setNumber] = useState('1'),
    [result, save] = useState<Result>(),
    [error, fail] = useState(''),
    [busy, wait] = useState(false)
  const [support, setSupport] = useState(''),
    [original, setOriginal] = useState(''),
    [since, setSince] = useState('')
  const input =
    question ?? t('Which ring converts cold damage to lightning?', 'Какое кольцо переводит холод в молнию?')
  async function run() {
    wait(true)
    fail('')
    save(undefined)
    try {
      const payload = {
            question: input,
            ...(since
              ? { since: new Date(since).toISOString() }
              : skill
                ? {
                    skill,
                    weapon_set: Number(setNo),
                    support: support || undefined,
                    replace_support: original || undefined,
                  }
                : {}),
          }
      save(await call('advise', payload))
    } catch (e) {
      fail(String(e))
    } finally {
      wait(false)
      refresh()
    }
  }
  return (
    <>
      <form
        className="work"
        onSubmit={(e) => {
          e.preventDefault()
          void run()
        }}
      >
        <>
            <p>
              {personal
                ? t(
                    'Check a reference or enter a skill to test a change.',
                    'Проверь справочную информацию или укажи умение для расчёта.',
                  )
                : t(
                    'See which tool Atlas would try first. Your save stays disconnected.',
                    'Узнай, какой инструмент выберет Atlas. Твоё сохранение не используется.',
                  )}
            </p>
            <label>
              {t('Question', 'Вопрос')}
              <input required maxLength={180} value={input} onChange={(e) => ask(e.target.value)} />
            </label>
            {personal && (
              <>
                <label>
                  {t(
                    'Only check sources cached since this date (UTC)',
                    'Учитывать только источники, сохранённые с этой даты (UTC)',
                  )}
                  <input type="date" value={since} onChange={(e) => setSince(e.target.value)} />
                </label>
                {!since && (
                  <>
                    <div className="row">
                      <label>
                        {t('Skill', 'Умение')}
                        <input value={skill} onChange={(e) => setSkill(e.target.value)} />
                      </label>
                      <label>
                        {t('Weapon set', 'Комплект оружия')}
                        <select value={setNo} onChange={(e) => setNumber(e.target.value)}>
                          <option>1</option>
                          <option>2</option>
                        </select>
                      </label>
                    </div>
                    {skill && (
                      <div className="row">
                        <label>
                          {t('Candidate support', 'Новый камень поддержки')}
                          <input value={support} onChange={(e) => setSupport(e.target.value)} />
                        </label>
                        <label>
                          {t('Replace support (optional)', 'Какой камень заменить')}
                          <input value={original} onChange={(e) => setOriginal(e.target.value)} />
                        </label>
                      </div>
                    )}
                  </>
                )}
              </>
            )}
        </>
        <button className="primary" disabled={busy}>
          {busy ? t('Checking…', 'Проверяем…') : t('Check question', 'Проверить вопрос')}
        </button>
        <ErrorText message={error} />
      </form>
      {result && (
        <section aria-live="polite">
          <h2>
            {label(
              result.status === 'routing_only'
                ? result.action!
                : result.status || result.action || t('Result', 'Результат'),
            )}
          </h2>
          {result.status === 'routing_only' && (
            <p>
              {result.action === 'external'
                ? t(
                    'Prices and recent changes require live data.',
                    'Для цен и свежих изменений нужен актуальный внешний источник.',
                  )
                : t(
                    'Demo mode stops after choosing the first action.',
                    'Учебный режим заканчивается на выборе первого действия.',
                  )}
            </p>
          )}
          {result.requires && (
            <p>
              {t('Required fields', 'Нужные поля')} · {result.requires.join(', ')}
            </p>
          )}
          {!!result.warnings?.length && (
            <p role="alert">
              {t(
                'Check the build warnings before using these results.',
                'Перед применением проверь предупреждения о билде.',
              )}{' '}
              ({result.warnings.length})
            </p>
          )}
          {result.trace?.map((v, i) => (
            <p key={i}>
              {v.tool} · {fmt(v.ms, 1)} {t('ms', 'мс')}
            </p>
          ))}
          <details>
            <summary>{t('Inspect evidence', 'Посмотреть исходные данные')}</summary>
            <pre>{JSON.stringify(result, null, 2)}</pre>
          </details>
        </section>
      )}
    </>
  )
}
function Changes({ diff: d }: { diff?: Diff }) {
  const { t } = useText()
  const names: Record<string, string> = {
    added: t('Added', 'Добавлено'),
    removed: t('Removed', 'Удалено'),
    changed: t('Changed', 'Изменено'),
  }
  if (!d)
    return (
      <section className="empty">
        <History />
        <h2>{t('Compare two snapshots', 'Сравнение двух снимков')}</h2>
        <p>
          {t(
            'Save the index before and after refreshing it. Pass both files to the lab to see the differences.',
            'Сохрани индекс до обновления и после него. Передай оба файла при запуске лаборатории.',
          )}
        </p>
        <pre>{'python -m poe2_atlas lab --snapshots before.gz after.gz'}</pre>
      </section>
    )
  return (
    <>
      <p>
        {d.before.site} ({d.before.indexed}) → {d.after.site} ({d.after.indexed})
      </p>
      <h2>
        {Object.entries(d.counts)
          .map(([k, n]) => names[k] + ' ' + n)
          .join(' · ')}
      </h2>
      <p>
        {t(
          'The text can change when a page is reindexed, even without a game patch.',
          'При переиндексации текст может измениться и без обновления игры.',
        )}{' '}
        {d.truncated &&
          t(
            'Showing 100 entries. Filter with changes --query.',
            'Показано 100 записей. Для поиска используй changes --query.',
          )}
      </p>
      {d.patch_matches > 0 && (
        <p className="caption">
          {t('Changes matched to official notes', 'Совпадений с патчноутами')} · {d.patch_matches}
        </p>
      )}
      {d.impact && <section>
        <h3>{t('Potential impact on your build','Возможное влияние на билд')} · {d.impact.total}</h3>
        <p>{d.impact.saved} · {t('Conditional links from the current graph. Damage was not recalculated.',
          'Условные связи по текущему графу. Урон не пересчитывался.')}</p>
        {!d.impact.same_index && <p className="notice">{t('Graph and snapshot timestamps differ.',
          'Даты индекса графа и снимка различаются.')}</p>}
        {d.impact.hits.map((hit,i)=><details key={i}>
          <summary>{hit.target} ({hit.slots.join(', ')}) · {hit.path.length ?
            [hit.path[0].from,...hit.path.map(e=>e.to)].join(' → ') : t('Direct match','Прямое совпадение')}</summary>
          <a href={hit.source} target="_blank" rel="noreferrer">{hit.changed}</a> · {hit.note ?
            <a href={hit.note.url} target="_blank" rel="noreferrer">{t('Patch','Патч')} {hit.note.patch}</a> :
            t('Unconfirmed change','Нет подтверждения в патчноутах')}
          {hit.path.map((e,j)=><p key={j}>{e.from} → {e.to} · {e.condition}</p>)}
        </details>)}
      </section>}
      {d.changes.map((c, i) => (
        <details key={i}>
          <summary>
            {c.name} · {c.kind} · {names[c.status]}
            {c.note && <em> · {t('Patch', 'Патч')} {c.note.patch}</em>}
          </summary>
          {c.note && (
            <p>
              {t(c.note.en, c.note.ru)}{' '}
              <a href={c.note.url} target="_blank" rel="noreferrer">
                {t('Official notes', 'Патчноуты GGG')}
              </a>
            </p>
          )}
          {c.lines.map((l, j) => (
            <p key={j} className={l.startsWith('+') ? 'hit' : ''}>
              {l}
            </p>
          ))}
          <small>
            {c.truncated ? t('Partial diff · ', 'Часть изменений · ') : ''}
            {c.source}
          </small>
        </details>
      ))}
    </>
  )
}
function Traces({ rows }: { rows: Stats['recent'] }) {
  const { t, fmt } = useText(),
    label = useLabel()
  return (
    <>
      <p>
        {t(
          'Last 50 calls. Questions and build data are excluded.',
          'Последние 50 вызовов. Текст вопросов и данные билда не записываются.',
        )}
      </p>
      {rows.length ? (
        <table>
          <thead>
            <tr>
              <th>{t('Tool', 'Инструмент')}</th>
              <th>{t('Status', 'Статус')}</th>
              <th>{t('Duration', 'Время')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((v, i) => (
              <tr key={i}>
                <td>{v.tool}</td>
                <td>{label(v.status)}</td>
                <td>
                  {fmt(v.ms, 1)} {t('ms', 'мс')}
                  {v.queue_ms !== undefined && <div>
                    {t('Queue','Очередь')} {fmt(v.queue_ms,2)} · {t('Run','Расчёт')} {fmt(v.run_ms || 0,2)} {t('ms','мс')}
                  </div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <section className="empty">
          <Activity />
          <p>{t('Run a check to see its timing.', 'Запусти проверку, чтобы увидеть время выполнения.')}</p>
        </section>
      )}
    </>
  )
}

function App({ setLang }: { setLang: (l: Language) => void }) {
  const { t, language, fmt } = useText()
  const [tab, go] = useState<Tab>(location.hash==='#diagnose'?'character':!reader && location.hash==='#loot'?'loot':'graph'),
    [data, set] = useState<Stats>(),
    [offline, fail] = useState(false),
    [open, menu] = useState(false)
  const [images,update]=useState(restoreIcons)
  const [origin,remember]=useState('')
  const help=React.useRef<HTMLDialogElement>(null)
  function navigate(k:Tab) {
    menu(false);go(k);refresh()
    window.scrollTo(0,0)
    requestAnimationFrame(()=>document.querySelector('h1')?.focus({preventScroll:true}))
  }
  useEffect(()=>{
    function keys(e:KeyboardEvent){
      if(e.key==='Escape' && open){
        menu(false);document.querySelector<HTMLButtonElement>('.mobile')?.focus()
      }
      if(e.key==='?' && !(e.target as HTMLElement)?.matches('input,textarea,select'))help.current?.showModal()
    }
    document.addEventListener('keydown',keys)
    return ()=>document.removeEventListener('keydown',keys)
  },[open])
  const tabs: [Tab, string, typeof Orbit][] = [
    ['character', t('Character','Персонаж'), UserRound],
    ['loot', t('Loot','Лут'), PackageOpen],
    ['graph', t('Interactions', 'Связки'), Orbit],
    ['advisor', t('Advisor', 'Советник'), BookOpen],
    ['optimizer', t('Optimizer', 'Оптимизатор'), Scale],
    ['evaluation', t('Evaluation', 'Оценка поиска'), ChartNoAxesColumn],
    ['changes', t('Changes', 'Изменения'), History],
    ['traces', t('Traces', 'Вызовы'), Activity],
  ]
  const title = {
    character: t('Character','Персонаж'),
    loot: t('Loot appraisal','Оценка лута'),
    graph: t('Skill interactions', 'Связки умений'),
    advisor: t('Build advisor', 'Советник по билду'),
    optimizer: t('Build optimizer', 'Оптимизация билда'),
    evaluation: t('Ranking quality', 'Качество поиска'),
    changes: t('Reference changes', 'Изменения справочника'),
    traces: t('Recent calls', 'Последние вызовы'),
  }[tab]
  function refresh() {
    if(reader){set(reader.stats);return}
    fetch('/api/v1/stats')
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((v) => {
        set(v)
        fail(false)
      })
      .catch(() => fail(true))
  }
  const firstView=React.useRef(true)
  useEffect(()=>{
    if(data&&firstView.current){
      firstView.current=false
      if(data.personal&&!location.hash)go(k=>k==='graph'?'character':k)
    }
  },[data])
  useEffect(refresh, [])
  useEffect(() => {
    document.documentElement.lang = language
    document.title = title + ' — Atlas'
    try {
      localStorage.setItem('atlas.language', language)
    } catch {}
  }, [language, title])
  const languages = (
    <div className="languages" role="group" aria-label={t('Language', 'Язык')}>

      {(['en', 'ru'] as const).map((l) => (
        <button key={l} lang={l} aria-pressed={language === l} onClick={() => setLang(l)}>
          {l.toUpperCase()}
        </button>
      ))}
    </div>
  )
  if (!data)
    return (
      <main>
        {languages}
        {offline ? (
          <button onClick={refresh}>{t('Connection failed. Retry', 'Нет соединения. Повторить')}</button>
        ) : (
          t('Opening Atlas…', 'Открываем Atlas…')
        )}
      </main>
    )
  const index = data.report.index
  return (
    <>
      <aside>
        <a className="skip" href="#title">{t('Skip navigation','К содержанию')}</a>
        <div className="brand">
          <Compass />
          <div>
            Atlas<small>{t('PoE 2 Build Lab', 'Лаборатория PoE 2')}</small>
          </div>
          <button
            className="icon mobile"
            aria-label={t('Menu', 'Меню')}
            aria-expanded={open}
            onClick={() => menu(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
        <nav className={open ? 'open' : ''}>
          <small className="navTitle">{t('Workspace','Инструменты')}</small>
          {tabs.filter(([k])=>!reader||['character','graph','optimizer','evaluation'].includes(k)).map(([k, name, Icon]) => (
            <button
              key={k}
              aria-pressed={k === tab}
              onClick={()=>{remember('');navigate(k)}}
            >
              <Icon size={19} />
              {name}
            </button>
          ))}
          <small className="navTitle">{t('Project','Проект')}</small>
          <a target="_blank" rel="noreferrer" href="https://github.com/imejaikin/poe2-atlas/blob/v3.2.0/docs/engineering.md"><BookOpen size={18}/>{t('Case study','Разбор проекта')}<ArrowUpRight size={14}/></a>
          <a target="_blank" rel="noreferrer" href="https://github.com/imejaikin/poe2-atlas"><FileText size={18}/>GitHub<ArrowUpRight size={14}/></a>
        </nav>
        <div className="dataset">
          <Database size={16} />{' '}
          {data.personal&&data.report.profile==='sample'?t('Demo benchmark','Пример теста'):data.report.profile === 'sample'
            ? t('Sample index', 'Учебная база')
            : t('Local index', 'Локальная база')}
          <small>
            {fmt(index.chunks)} {t('passages', 'фрагментов')}
          </small>
          <small>Atlas v3.2.0</small>
        </div>
      </aside>
      <main>
        <header>
          <h1 id="title" tabIndex={-1}>{title}</h1>
          <span>
            {data.personal ? <FileText size={17} /> : <FlaskConical size={17} />}{' '}
            {data.personal ? t('Saved build', 'Сохранённый билд') : t('Demo build', 'Учебный билд')}
          </span>
          {languages}
          <button className="icon" title={t('Help (?)','Справка (?)')} onClick={()=>help.current?.showModal()}><CircleHelp/></button>
        </header>
        <dialog ref={help} aria-labelledby="tips">
          <div className="bar"><h2 id="tips">{t('Using Atlas','Как пользоваться Atlas')}</h2>
            <button className="icon" aria-label={t('Close','Закрыть')} onClick={()=>help.current?.close()}><X/></button></div>
          <p>{t('Pick a node with ← or →. Home and End jump to the endpoints. Expand a condition to read its source.','Выбери узел стрелками ← и →. Home и End переходят к краям цепочки. Раскрой условие, чтобы увидеть источник.')}</p>
          <p>{t('Use the image button next to a selected node to load your own icon. PNG or WebP up to 256 KB stays in this browser.','Кнопкой с картинкой рядом с узлом можно добавить свою иконку. PNG или WebP до 256 КБ останется в браузере.')}</p>
          <p>{data.personal?t('Verify imported values in PoB before changing a build.','Сверяй значения с PoB перед изменениями.'):t('This sample uses synthetic values. Try a zero budget, then raise minimum life to exclude every option.','Здесь учебные данные. Обнули бюджет, затем подними минимум здоровья, чтобы исключить все варианты.')}</p>
          <small>{t('Press ? for help and Esc to close.','Нажми ? для справки и Esc для выхода.')}</small>
          {reader&&<details><summary>{t('Licenses','Лицензии')}</summary><pre>{(document.querySelector('#licenses') as HTMLTemplateElement)?.content.textContent}</pre></details>}
        </dialog>
        {offline && (
          <p role="alert">
            {t('Offline. Showing the last loaded data.', 'Нет связи. Показаны последние загруженные данные.')}
          </p>
        )}
        {tab==='optimizer'&&origin&&<button className="back" onClick={()=>navigate('graph')}>← {origin}</button>}
        <div hidden={tab!=='graph'}>
          <Icons.Provider value={images}>
            <Graph personal={data.personal} refresh={refresh} update={update} compare={n=>{remember(n);navigate('optimizer')}}/>
          </Icons.Provider>
        </div>
        {!reader && <div hidden={tab!=='loot'}><Loot personal={data.personal} api={call} run={args=>call('loot_batch',args)} evaluate={args=>call('price_signal',args)}/></div>}
        {tab === 'loot' ? null : tab === 'character'? <Icons.Provider value={images}>
          <Profile run={call} update={update} load={async()=>await call('character',{}) as unknown as Character}/>
        </Icons.Provider> : tab === 'graph' ? null : tab === 'evaluation' ? (
          <Evaluation report={data.report} />
        ) : tab === 'changes' ? (
          <Changes diff={data.changes} />
        ) : tab === 'traces' ? (
          <Traces rows={data.recent} />
        ) : (
          tab === 'optimizer' ? <Planner sample={data.example} run={async q=>{
            try { return await call('optimize', q) as SearchResult } finally {refresh()}
          }}/> : <Workbench personal={data.personal} refresh={refresh} />
        )}
      </main>
    </>
  )
}
function Root() {
  const [lang, setLang] = useState<Language>(() => {
    try {
      if (localStorage.getItem('atlas.language') === 'ru') return 'ru'
    } catch {}
    return 'en'
  })
  return (
    <Locale.Provider value={lang}>
      <App setLang={setLang} />
    </Locale.Provider>
  )
}
createRoot(document.getElementById('app')!).render(<Root />)
