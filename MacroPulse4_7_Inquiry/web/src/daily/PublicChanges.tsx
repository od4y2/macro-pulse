import { ArrowUpRight } from 'lucide-react'
import { Executive } from '../shared/Executive.tsx'
import { useQuery } from '../shared/api.ts'
import { fmt } from '../comparison/comparisonFormat.ts'
import { comparisonHref } from '../research/okun.ts'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, queryId, type Snapshot } from '../shared/model.ts'
import { readPublicChanges, verifiedPrevious, type AnnualBaseline } from './publicChanges.ts'
import './publicChanges.css'

type Reading = ReturnType<typeof readPublicChanges>['readings'][number]
type Year = Reading['fact']['latest']

function values(row: Year, zh: boolean, raw = false) {
  const a = raw ? row.a : fmt(row.a)
  const b = raw ? row.b : fmt(row.b)
  return zh ? `中国 ${a}% · 美国 ${b}%` : `China ${a}% · United States ${b}%`
}

function AnnualReading({ fact, prior, update }: Reading) {
  const { zh, tr } = useLanguage()
  const revised = update?.revised ?? []
  const added = update?.added ?? []
  const years = new Set([...revised, ...added])
  const pp = zh ? '个百分点' : 'pp'
  const evidence = fact.rows.filter(row => years.has(row.year))
  const details = <>
    <h3>{tr(metrics[fact.metric].label)}</h3>
    <p>{fact.first}–{fact.lastYear} · {zh?'共同年':'Shared years'} {fact.rows.length}/10</p>
    {update && prior ? <>
      {added.length > 0 && <p>{zh ? '新增共同观测年份' : 'New shared observation years'} · {added.join(', ')}</p>}
      {revised.length > 0 && <p>{zh ? '修订观测年份' : 'Revised observation years'} · {revised.join(', ')}</p>}
      {update.baseline !== null && (added.length > 0 || update.baseline !== update.old) &&
        <p>{zh ? `${prior.latest.year} 年差距` : `${prior.latest.year} gap`} · {fmt(update.old)} {pp}
          {revised.length > 0 && <> → {fmt(update.baseline)} {pp} ({zh ? '修订后' : 'revised'})</>}
          {update.next !== null && <> → {fmt(update.next)} {pp} ({zh ? '新增共同期' : 'new shared period'})</>}
        </p>}
      <details>
        <summary>{zh ? '核对原始年度值' : 'Check original annual values'}</summary>
        <ul className="dailyPublicEvidence">{evidence.map(row => {
          const original = prior.rows.find(value => value.year === row.year)
          return <li key={row.year}>{row.year} · {original && <>{values(original, zh, true)} → </>}{values(row, zh, true)}</li>
        })}</ul>
      </details>
    </> : <>
      <p>{zh ? '最近共同观测年' : 'Latest shared observation year'} · {fact.latest.year}</p>
      <p>{values(fact.latest, zh)} · {zh ? '差距' : 'Gap'} {fmt(fact.latest.distance)} {pp}</p>
    </>}
    {fact.excluded.filter(r=>r.missing.length===1).map(r=>
      <p key={r.year}>{r.year} · {zh?'等待同期数据':'Awaiting matching data'} · {r.missing[0]}</p>)}
    <p className="dailyPublicSource">{tr(fact.source)}</p>
  </>
  const action = <span className="dailyPublicAction">{zh ? '查看最新比较与原表' : 'Open latest comparison and data'} <ArrowUpRight size={14} aria-hidden="true"/></span>
  const href = comparisonHref(fact)
  return <li className="dailyPublicReading">
    {update && prior
      ? <>{details}<a href={href}>{action}</a></>
      : <a className="dailyPublicCard" href={href}>{details}{action}</a>}
  </li>
}

// A previous comparable batch is required to describe a release as new.
// Without one, summarize the dated evidence and keep the release status separate.
function EditionSummary({readings}:{readings:readonly Reading[]}){
  const {zh,tr}=useLanguage()
  const lead=readings[0]
  if(!lead)return null
  const {fact,update}=lead
  const scope=(zh?'中美 · ':'China / US · ')+tr(metrics[fact.metric].label)
  if(!update)return null
  const revision=update.revised.length>0
  const change=update.fromBaseline
  const title=change==null?(zh?'历史读数有修订，需重新核对原判断':'Revisions call for a fresh look at the historical comparison'):
    zh?'加入下一共同年后，两国差距'+(change>0?'扩大':change<0?'缩小':'持平'):
      'The gap '+(change>0?'widened':change<0?'narrowed':'held steady')+' in the next matched year'
  const text=change==null?(zh?'本次变化来自已发布年份的更新。':'The change concerns previously released years.'):
    (zh?'这次比较以 '+lead.prior!.latest.year+' 年'+(revision?'更新后':'')+'的差距为基准。':
      'The comparison uses the '+(revision?'updated ':'')+'gap in '+lead.prior!.latest.year+' as its baseline.')
  return <Executive scope={scope} synthetic={fact.synthetic} brief={{title,text,span:change==null?
    update.revised.join(', '):lead.prior!.latest.year+' – '+update.added[0]}}/>
}

export function PublicChanges({ snapshot }: { snapshot?: Snapshot }) {
  const { zh } = useLanguage()
  const {data,loading}=useQuery<AnnualBaseline>(snapshot&&!snapshot.cached?'/api/annual-baseline':null,snapshot?queryId(snapshot):'')
  if(loading)return <p role="status">{zh?'核对公开年度批次…':'Checking public annual batches…'}</p>
  const previous=verifiedPrevious(snapshot,data)
  const { state, readings, incomplete } = readPublicChanges(snapshot, previous)
  const status=state!=='latest'?state:snapshot?.cached?'cached':
    data?.status==='missing'&&data.batch_id===snapshot?.batch_id?'latest':'unverified'
  const context=previous?readPublicChanges(snapshot).readings.filter(r=>!readings.some(c=>c.fact.metric===r.fact.metric)):[]
  const message = {
    changes: zh ? '本批有新增或修订的年度观测。' : 'This batch adds or revises annual observations.',
    quiet: zh ? '已核对的公开年度数据与上个可比批次相同。' : 'The annual observations checked match the previous comparable batch.',
    incomplete: zh ? '可比较的年度数据暂无确认的更新，部分序列仍待核对。' : 'No updates are confirmed. Some annual series still need verification.',
    waiting: zh ? '部分年份只有一方有读数，等待另一方同期数据。' : 'Some years have readings from only one side. The matching observations are pending.',
    cached: zh ? '当前来源暂不可用，以下为留存的年度读数。' : 'Current sources are unavailable. These annual readings come from a retained batch.',
    unverified: zh ? '上批资料未能核实，无法判断新增或修订。' : 'The previous batch could not be verified. Additions and revisions are unknown.',
    latest: zh ? '缺少可比历史批次，暂时无法识别新增或修订。' : 'There is no comparable earlier batch to identify additions or revisions.',
    unavailable: zh ? '暂时无法核对公开年度数据。' : 'Public annual data is temporarily unavailable.',
  }[status]
  return <section className="gridTable dailyPublicChanges" aria-labelledby="dailyPublicTitle" data-state={status}>
    <h2 id="dailyPublicTitle">{zh ? '公开年度数据' : 'Public annual data'} · {previous?(zh?'中美批次对照':'China–US batch comparison'):(zh?'中美背景':'China–US background')}</h2>
    {state==='changes'&&<EditionSummary readings={readings}/>}
    <p role="status">{message}{incomplete && (state === 'changes' || state === 'latest') &&
      (zh ? ' 部分序列仍待核对。' : ' Some series still need verification.')}</p>
    {snapshot && state !== 'unavailable' && <p className="dailyPublicSource">
      {zh ? '数据批次' : 'Data batch'} · <code>{snapshot.batch_id.slice(0,12)}</code> · {zh ? '获取于' : 'Retrieved'} <time dateTime={snapshot.retrieved}>{snapshot.retrieved.slice(0, 10)}</time>
      {previous && <> · {zh ? '对比批次' : 'Compared with'} <code>{previous.batch_id.slice(0,12)}</code> · <time dateTime={previous.retrieved}>{previous.retrieved.slice(0,10)}</time></>}
    </p>}
    {readings.length > 0 && <ul className="dailyPublicGrid" role="list">
      {readings.map(reading => <AnnualReading key={reading.fact.metric} {...reading}/>)}
    </ul>}
    {context.length>0&&<details open={status==='waiting'}>
      <summary>{zh?'核对其余年度背景与原表':'Other annual readings and data tables'}</summary>
      <ul className="dailyPublicGrid" role="list">{context.map(r=><AnnualReading key={r.fact.metric} {...r}/>)}</ul>
    </details>}
  </section>
}
