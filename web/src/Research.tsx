import {PairInsights,usePairSample} from './PairInsights.tsx'
import {recordZipExport} from './exportReceipt.ts'
import {canFit,type Matched} from './pairReading.ts'
import {PairAudit,type PairEvidence} from './PairEvidence.tsx'
import {MeasureNote} from './MeasureNote.tsx'
import { useLanguage } from './Language.tsx'
import { useEffect, useRef, useState, type ChangeEventHandler, type FormEvent } from 'react'
import { ArrowDown, ArrowUp, ArrowLeft, ArrowRight, BookOpen, ChevronDown, Download, Play, SlidersHorizontal } from 'lucide-react'
import { useQuery } from './api.ts'
import {metricOrder, orderedCards} from './metricIndex.ts'
import { queryId, metrics, dateLabel, type Economy, type Filter, type Metric, type Snapshot } from './model.ts'
import './research.css'
import './studio.css'
import { Flag, EconomyOption } from './Flag.tsx'
import {LagComparison, PeriodComparison} from './StudyComparisons.tsx'
import type {LagEstimate, PeriodEstimate} from './estimateModel.ts'
import {researchCell, researchNumber} from './researchFormat.ts'
import { useFields } from './route.ts'
import { useReportDownloads, SaveStudy, reviewRoute, RunIds } from './Review.tsx'
import {JudgmentButton} from './JudgmentCard.tsx'
import type {Packet} from './judgment.ts'
import {packetId} from './judgmentEvidence.ts'
import { studyHref } from './studyPlan.ts'
import { Country, visitSection } from './StudyFields.tsx'

type Props = {snapshot: Snapshot, filter: Filter, select: (patch:Partial<Filter>)=>void}
type LabProps = Omit<Props,'select'> & {openStudy:(href:string)=>void,openCases:()=>void,action?:{target:'pair'|'cases'|'report'|'ask'|'factors'}}
type Settings = Record<string,string>
type Row = Record<string,unknown>
type Pair = Row & {x_value:number, y_value:number, country_iso3:string, x_period:string, y_period:string}
type XY = [number,number]
type Preset = {key:string,label:string,description:string,mode:string,x_indicator:string,y_indicator:string,x_transform:string,y_transform:string,lag_steps:number,aggregation:string|null}
type Case = {id:string,title:string,question:string}
type Audit = {publicationDayNotice?:string,notice?:string,admission?:{
  admitted:boolean,indicator_id:string,period:string,subject:string,reasons:string[],publication_eligible:boolean
  publication?:string|null,publication_precision?:string,vintage?:string,value?:number|null,
  first_collected?:string,first_collection_basis?:string,source?:{system:string,code:string}
}[]}
type Report = Audit & {id:string,html:string,json:string}
export type Study = Audit & {
  evidence?:PairEvidence,sources?:string[][],
  notice?:string, sampleId:string, fit:Row, points:Pair[], axes:string[], frequency:string, line:[XY,XY]|null,
  excluded:Row[], windows:PeriodEstimate[], spans:number[][], warning:string, downloads:Settings,
  presets:Preset[], cases:Case[], transforms:Settings, request:{x_indicator:Metric,y_indicator:Metric,lag_steps:number,aggregation:string|null,
    country_order:string[],mode:string,x_transform:string,y_transform:string},
  inference?:{notice?:string,table:LagEstimate[],warnings:string[],residuals:Row[],common:boolean},
  stability?:{split:Row, windows:Row[], summary:string,warnings:string[],exploratory:boolean},
}
type HistoryData = Audit & {
  notice?:string, full:Row[], state:string, groups:number,confirmed:number,nReplay:number,nStored:number,
  history:Row[], exclusions:Row[], stored:Row[], revisions:Row[],evidence:Row[],marks:Row[],
  changes:Row[], deltaUnit:string, released:Row[], unit:string,
  periods:string[], period:string|null, comparison:Row[], timeline:Row[], events:string[],summary:string,
  warnings:string[],downloads:Settings
}

function format(n:unknown) {
  return typeof n==='number' ? String(+n.toPrecision(5)) : String(n ?? '—')
}
function save(name:string,content:string){
  const ext = name.split('.').at(-1)!
  const mime:Settings={csv:'text/csv;charset=utf-8',json:'application/json',zip:'application/zip',html:'text/html;charset=utf-8'}
  const payload = ext==='zip' ? Uint8Array.from(atob(content),s=>s.charCodeAt(0)) : content
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([payload],{type:mime[ext]}))
  link.download='macropulse-'+name
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1500)
}
function Files({items,run}:{items:Settings,run?:string}){
  const {tr}=useLanguage()
  return <div className="labActions">{Object.entries(items).map(([name,value])=>
    <button className="secondary" key={name} onClick={()=>{
      save(name,value)
      if(name==='research.zip'&&run)recordZipExport(run)
    }}><Download size={14}/>{tr(name)}</button>)}</div>
}
type GridProps={rows:Row[],label:string,statistics?:boolean}
function Grid({rows,label,statistics}:GridProps){
  const {tr,zh}=useLanguage()
  const [exact,setExact]=useState(false)
  const [count,show]=useState(50)
  if(!rows.length)return <p>{tr("No rows in this selection.")}</p>
  const keys=[...new Set(rows.flatMap(r=>Object.keys(r)))]
  const numeric=new Set(keys.filter(k=>rows.some(r=>typeof r[k]==='number')))
  return <>
    {statistics && <label className="labCheck"><input type="checkbox" checked={exact} onChange={e=>setExact(e.target.checked)}/>
      {zh?'显示原始精度和完整编号':'Show full precision and IDs'}</label>}
    <div className="labTable" tabIndex={0} role="region" aria-label={tr(label)}>
      <table aria-label={tr(label)}><thead><tr>{keys.map(k=><th key={k} className={numeric.has(k)?'labNumber':''}>{tr(k.replaceAll('_',' '))}</th>)}</tr></thead>
        <tbody>{rows.slice(0,count).map((r,i)=><tr key={i}>{keys.map(k=>{
          const raw=r[k], shorten=statistics && !exact
          const value=typeof raw==='object' && raw!==null?JSON.stringify(raw):
            shorten && k==='sample_id' && typeof raw==='string'?raw.slice(0,8)+'…':
            shorten?researchCell(k,raw):String(raw??'—')
          return <td key={k} className={numeric.has(k)?'labNumber':''}>{tr(value)}</td>
        })}</tr>)}</tbody>
      </table>
      {rows.length>count && <button className="secondary" onClick={()=>show(count+100)}>{tr("Show more ·")} {rows.length-count} {tr("left")}</button>}
    </div>
  </>
}
function Records({rows,label,statistics}:GridProps){
  const {tr}=useLanguage()
  const [open,toggle]=useState(false)
  return <details onToggle={e=>toggle(e.currentTarget.open)}><summary>{tr(label)} · {rows.length}</summary>
    {open && <Grid rows={rows} label={label} statistics={statistics}/>}</details>
}
function Summary({values}:{values:Row}){
  const {tr}=useLanguage()
  return <div className="labStats">{Object.entries(values).map(([key,v])=>
    <div key={key}><small>{tr(key)}</small><strong>{researchCell(key,v)}</strong></div>)}</div>
}
type Choice={value:string,label:string}
function useMeasureChoices(economy?:Economy):Choice[]{
  const {tr}=useLanguage()
  const available=orderedCards(economy?.cards??[]).filter(c=>c.latest).map(c=>c.indicator_id)
  // Keep the full catalogue selectable for cross-country setups and restored links.
  return [...new Set([...available,...metricOrder])].map(value=>({
    value,label:tr(metrics[value].label)+(economy&&!available.includes(value)?' · '+tr('No data'):''),
  }))
}
function options(choices:Choice[]){
  return choices.map(({value,label})=><option value={value} key={value}>{label}</option>)
}
export function MeasureOptions({economy}:{economy?:Economy}){
  return options(useMeasureChoices(economy))
}

// The native picker covers the row. Its visible value can wrap without a tooltip.
function PlanChoice({id,label,value,choices,onChange,flag}:{
  id:string,label:string,value:string,choices:Choice[],onChange:ChangeEventHandler<HTMLSelectElement>,flag?:string
}){
  return <label className="lineField">
    <span>{label}</span>
    <b aria-hidden="true">{flag&&<Flag iso={flag}/>}{choices.find(c=>c.value===value)?.label??'—'}</b>
    <ChevronDown size={14} aria-hidden="true"/>
    <select id={id} value={value} onChange={onChange}>
      {flag?choices.map(c=><EconomyOption key={c.value} iso={c.value} name={c.label}/>):options(choices)}
    </select>
  </label>
}
function collect(event:FormEvent<HTMLFormElement>) {
  event.preventDefault()
  const result:Settings={}
  new FormData(event.currentTarget).forEach((value,name)=>{
    if(value)result[name]=result[name]?result[name]+','+value:String(value)
  })
  return result
}
function Status({loading,error}:{loading:boolean,error:string}){
  const {tr}=useLanguage()
  return error || loading ? <p role="status">{tr(error||'Preparing records…')}</p> : null
}

export function Scatter({study:d,examples=[],editorial=false}:{study:Study,examples?:Matched[],editorial?:boolean}){
  const {tr,zh}=useLanguage()
  if(!d.points.length)return <p>{tr("No matching pairs. Check the dates, lag, frequencies and exclusions below.")}</p>
  const xs=d.points.map(p=>p.x_value), ys=d.points.map(p=>p.y_value)
  const line=canFit(d.points)?d.line:null
  line?.forEach(([x,y])=>{xs.push(x);ys.push(y)})
  const xmin=Math.min(...xs), xmax=Math.max(...xs), ymin=Math.min(...ys), ymax=Math.max(...ys)
  const px=(x:number)=>xmax===xmin?354:90+530*(x-xmin)/(xmax-xmin)
  const py=(y:number)=>ymax===ymin?150:266-232*(y-ymin)/(ymax-ymin)
  const labelX=metrics[d.request.x_indicator].label+' · '+d.axes[0]
  const labelY=metrics[d.request.y_indicator].label+' · '+d.axes[1]
  const highlighted=d.request.mode==='cross_section'?examples[0]?.country_iso3:
    examples.filter((_,i)=>i===0||i===examples.length-1).map(p=>tr(dateLabel(p.y_period,d.frequency))).join('–')
  const point=editorial?examples.reduce<Matched|undefined>((best,p)=>!best||p.y_value>best.y_value?p:best,undefined):undefined
  const tag=point&&(d.request.mode==='cross_section'?point.country_iso3:tr(dateLabel(point.y_period,d.frequency)))
  return <div className="labPlot">
    {editorial?<div className="figureCaption">
      <strong>{tr(labelY)}</strong><span>{zh?'实际观测':'Observations'}</span>
      {line&&<span>{zh?'拟合线':'OLS fit'}</span>}
    </div>:<p>Y · {tr(labelY)}</p>}
    <svg role="img" aria-label={tr(labelY+' against '+labelX+'. Exact values in Matched pairs.')} viewBox="0 0 668 310">
      {[0,.25,.5,.75,1].map(t=>{
        const x=xmin+t*(xmax-xmin), y=ymin+t*(ymax-ymin)
        return <g key={t}>
          {(t===0 || ymin!==ymax) && <><line x1={81} x2={630} y1={py(y)} y2={py(y)} stroke="#365563"/>
          <text x={74} y={py(y)+5} textAnchor="end">{researchNumber(y)}</text></>}
          {(t===0 || xmin!==xmax) && <text x={px(x)} y={294} textAnchor="middle">{researchNumber(x)}</text>}
        </g>
      })}
      {line && <line x1={px(line[0][0])} y1={py(line[0][1])} x2={px(line[1][0])} y2={py(line[1][1])} stroke="#ffb873" strokeWidth={2.3}/>}
      {d.points.map((p,i)=><circle key={i} cx={px(p.x_value)} cy={py(p.y_value)} r={5} fill="#56e6bd" fillOpacity={.78}>
        <title>{p.country_iso3} · X {tr(p.x_period)} = {researchNumber(p.x_value)} · Y {tr(p.y_period)} = {researchNumber(p.y_value)}</title>
      </circle>)}
      {examples.map(p=><ellipse key={p.country_iso3+p.y_period} className="pairHighlight" cx={px(p.x_value)} cy={py(p.y_value)}
        rx={10} ry={10} fill="none" stroke="white" strokeWidth={2} pointerEvents="none"/>)}
      {point&&<g className="pointNote" transform={'translate('+px(point.x_value)+','+py(point.y_value)+')'} pointerEvents="none">
        <path d={(px(point.x_value)>358?'M-13 0 l-24 -15 h-19':'M13 0 l24 -15 h19')} fill="none"/>
        <text x={px(point.x_value)>358?-62:62} y={-11} textAnchor={px(point.x_value)>358?'end':'start'}>{tag} · {researchNumber(point.y_value)}{d.axes[1].startsWith('%')?'%':''}</text>
      </g>}
    </svg>
    <p>{!editorial&&'X · '}{tr(labelX)}</p>
    {!editorial&&<small>{d.points.length} {tr("matched pairs")}{tr(line?' · Orange line shows the descriptive OLS fit':'')}
      {highlighted&&<> · {zh?'白圈标出 ':examples.length===1?'White ring marks ':'White rings mark '}{highlighted}{zh&&d.frequency==='annual'&&d.request.mode==='time_series'?' 年':''}</>}
    </small>}
  </div>
}

function CalendarPlot({label,rows,field}:{label:string,rows:Row[],field:string}){
  const {tr}=useLanguage()
  const points=rows.flatMap(r=>{
    const raw=r[field]
    if(typeof raw!=='number')return []
    const stamp=String(r.period??r.end)
    const month=Number(stamp.slice(0,4))*12+Number(stamp.slice(5,7)||1)
    const lo=typeof r.ci_low==='number'?r.ci_low:raw
    const hi=typeof r.ci_high==='number'?r.ci_high:raw
    return [{month,stamp,raw,lo,hi}]
  })
  if(!points.length)return null
  const start=points[0], end=points[points.length-1]
  const number=field==='slope'||field==='residual'?researchNumber:format
  const floor=Math.min(0,...points.map(p=>p.lo)), ceil=Math.max(0,...points.map(p=>p.hi))
  const py=(v:number)=>floor===ceil?85:154-136*(v-floor)/(ceil-floor)
  const px=(m:number)=>start.month===end.month?375:90+550*(m-start.month)/(end.month-start.month)
  return <div className="labCalendar">
    <p>{tr(label)}</p>
    <svg viewBox="0 0 674 196" role="img" aria-label={tr(label)}>
      {[...new Set([floor,ceil,0])].map(v=><g key={v}>
        <text x={79} y={py(v)+4} textAnchor="end">{number(v)}</text>
        <line x1={84} x2={646} y1={py(v)} y2={py(v)} stroke={v===0?'#8498a5':'#d2dce2'}/>
      </g>)}
      {points.map(p=><g key={p.stamp}>
        <title>{p.stamp} · {number(p.raw)}</title>
        {p.lo!==p.hi && <line x1={px(p.month)} x2={px(p.month)} y1={py(p.lo)} y2={py(p.hi)} stroke="#7ca6cc" strokeWidth={2}/>}
        {(field==='delta'||field==='residual') && <line x1={px(p.month)} x2={px(p.month)} y1={py(0)} y2={py(p.raw)} stroke="#447486"/>}
        <circle cx={px(p.month)} cy={py(p.raw)} r={points.length>100?2:4} fill="#08755d"/>
      </g>)}
      <text x={88} y={182}>{start.stamp}</text>
      {start!==end && <text x={642} y={182} textAnchor="end">{end.stamp}</text>}
    </svg>
  </div>
}

function SourceAudit({data}:{data:Audit}){
  const {zh}=useLanguage()
  const records=data.admission
  if(!records?.length)return null
  const denied=records.filter(r=>!r.admitted)
  const limited=records.filter(r=>r.admitted&&!r.publication_eligible).length
  return <div className="sourceAudit">
    {data.publicationDayNotice && <p>{zh?'按官方发布日期对照，不能确定日内时点。存档版本日和本地首次收录日分别列示。':'Official release days do not establish intraday timing. Stored vintages and first collection are listed separately.'}</p>}
    {!!limited && <p>{zh?('有 '+limited+' 条来源记录缺少确切发布时间，仅按观测期描述，无法证明当时已知。'):
      limited+' source records lack verified release timing. Use them for historical description only.'}</p>}
    <details>
      <summary>{zh?'核对所选序列的来源与版本':'Inspect source and version records'} · {records.length}</summary>
      <p>{zh?'含缺值和旧版本。实际样本以计算结果为准。':'Includes gaps and prior versions. See results for the actual sample.'}</p>
      {denied.slice(0,5).map((r,i)=><code key={i}>{r.subject} · {r.indicator_id} · {r.period} · {r.reasons.join(', ')}</code>)}
      <button className="secondary" type="button" onClick={()=>save('admission.json',JSON.stringify(records,null,2))}>
        <Download size={14}/>{zh?'下载资料记录':'Download source records'}</button>
    </details>
  </div>
}

// The pair response already includes these public descriptors. Never cache
// an actual report or carry a registry across snapshot changes.
const caseCatalogs=new WeakMap<Snapshot,Case[]>()

type LibraryProps={
  country:string,snapshot:Snapshot,openCase:(id?:string)=>void,leave:()=>void,backLabel:string
}

export function CaseLibrary(props:LibraryProps){
  const {country,snapshot}=props
  const {zh}=useLanguage()
  const link=new URLSearchParams(location.search)
  const report=link.get('opt_report')
  const valid=link.getAll('country').length<=1&&(!link.has('country')||link.get('country')?.toUpperCase()===country)
  const cached=caseCatalogs.get(snapshot)
  const {data,error,loading}=useQuery<{cases:Case[]}>(valid&&!cached?'/api/research?country='+country+'&catalog=cases':null,queryId(snapshot))
  const cases=cached??data?.cases
  useEffect(()=>{if(data?.cases)caseCatalogs.set(snapshot,data.cases)},[data,snapshot])
  const last=useRef('')
  return <section className="mpLab caseLibrary" aria-label={zh?'案例库':'Cases'}>
    {!valid?<p role="alert">{zh?'请重新选择研究经济体。':'Choose a study economy.'}</p>:
      error||loading?<Status loading={loading} error={error}/>:
      cases&&<CasePage key={report===null?'index':'report'} {...props} cases={cases}
        detail={report!==null} last={last}/>}
  </section>
}

function CasePage({cases,detail,last,country,snapshot,backLabel,leave,openCase}:LibraryProps&{
  cases:Case[],detail:boolean,last:{current:string}
}){
  const {tr,zh}=useLanguage()
  const [selection,set]=useFields('report',['case','period','cutoff','base','lag'])
  const c=cases.find(r=>r.id===selection.case)
  const {data:d,error,loading}=useQuery<Report>(c?'/api/research?'+new URLSearchParams({...selection,country}):null,queryId(snapshot))
  const heading=useRef<HTMLHeadingElement>(null)
  useEffect(()=>{
    const card=!detail&&last.current?document.getElementById('case-'+last.current):null
    if(card){
      card.focus({preventScroll:true})
      card.scrollIntoView({block:'nearest'})
    }else{
      heading.current?.focus({preventScroll:true})
      window.scrollTo(0,0)
    }
  },[])
  if(!detail)return <>
    <button className="labReturn" onClick={leave}><ArrowLeft size={16}/>{backLabel}</button>
    <h2 ref={heading} tabIndex={-1}>{zh?'案例库':'Cases'}</h2>
    <p>{zh?'选择一个问题，查看数据来源、调整参数或下载报告。每个案例使用题目中的经济体。':
      'Choose a question to review sources, adjust settings or download the report. Each case uses the economies in its question.'}</p>
    <div className="caseGrid">{cases.map((r,i)=><button key={r.id} type="button" className="caseCard"
      id={'case-'+r.id} onClick={()=>{last.current=r.id;openCase(r.id)}}>
      <span><small>{String(i+1).padStart(2,'0')}</small>{tr(r.title)}<ArrowRight size={18}/></span>
      <span>{tr(r.question)}</span>
    </button>)}</div>
  </>
  return <>
    <button type="button" className="labReturn caseBack" onClick={()=>openCase()}>
      <ArrowLeft size={16}/>{zh?'返回案例库':'Back to cases'}</button>
    <h2 ref={heading} tabIndex={-1}>{c?tr(c.title):zh?'未找到这个案例':'Case unavailable'}</h2>
    {c&&<div className="labBox caseReports">
      <h3>{tr(c.question)}</h3>
      <form className="labInputs" key={c.id} onSubmit={event=>set({...collect(event),case:c.id})}>
        {c.id==='policymakers_knew' ? <>
          <label>{tr("Quarter start")}<input type="date" name="period" defaultValue={selection.period}/></label>
          <label>{tr("Public cutoff (UTC)")}<input type="date" name="cutoff" defaultValue={selection.cutoff}/></label>
        </> : c.id==='us_china_gdp' ?
          <label>{tr("Base year start")}<input type="date" name="base" defaultValue={selection.base}/></label> :
          <label>{tr("Calendar lag")}<input type="number" name="lag" min={0} max={120} defaultValue={selection.lag??(c.id==='rates_inflation'?1:0)}/></label>}
        <button className="secondary">{tr("Update report")}</button>
      </form>
      <Status loading={loading} error={error}/>
      {d && <SourceAudit data={d}/>}
      {d?.notice && <p role="status">{tr(d.notice)}</p>}
      {d && !d.notice && !loading && !error && <>
        <p>{tr("Report ·")} {tr("· Uses the economies named in the case")}</p>
        <code>report_id · {d.id}</code>
        <div className="labActions">
          <SaveStudy key={d.id} draft={{kind:'regression',question:tr(c.question),options:{country,...selection},
            route:'?'+new URLSearchParams({page:'research',country,opt_report:JSON.stringify(selection)}),
            version:{configuration:'case-1',report_id:d.id,report_type:'case',retrieved:snapshot.retrieved,
              batch_id:snapshot.batch_id,upstream:snapshot.revision??'unknown'}}}/>
        </div>
        <Files items={{[c.id+'.html']:d.html,[c.id+'.json']:d.json}}/>
        <iframe sandbox="" srcDoc={d.html} title={tr(c.title+' report')}/>
      </>}
    </div>}
  </>
}
function StudyIndex({study,guided}:{study:Study,guided:boolean}){
  const {zh}=useLanguage()
  const targets=[
    ...(study.inference?[['study-lags',zh?'滞后分析':'Compare lags',zh?'一项先变，另一项随后变化吗？':'Does one series lead the other?']]:[]),
    ...(study.spans.length?[['study-periods',zh?'分段比较':'Compare periods',zh?'不同阶段的关系一样吗？':'Does the relationship change over time?']]:[]),
    ['study-save',zh?'保存与报告':'Save and report',zh?'保存到工作台或生成报告':'Save to your workspace or get a report'],
    ['study-files',zh?'导出数据':'Export data',zh?'下载配对数据和复核包':'Download matched pairs and the archive'],
  ]
  if(!guided)return <div className="studySections">
    {[
      ['study-reading',zh?'图表解读':'Reading'],
      ['study-pairs',zh?'配对明细':'Pairs'],
      ...targets.filter(t=>t[0]!=='study-save'&&t[0]!=='study-files'),
      ['study-source',zh?'来源与版本':'Sources'],
      targets.at(-1)!,
    ].map(([id,label])=><button type="button" key={id} aria-label={(zh?'跳到':'Jump to ')+label} onClick={()=>{
      if(id==='study-reading'&&!document.getElementById(id)){
        visitSection('study-source')
        return
      }
      if(id==='study-pairs'){
        const detail=document.querySelector<HTMLDetailsElement>('#study-pairs details')
        if(detail)detail.open=true
      }
      visitSection(id)
    }}>{label}{id==='study-files'&&<ArrowDown size={14}/>}</button>)}
  </div>
  return <section className="labBox studyIndex" id="study-next" tabIndex={-1} aria-labelledby="study-step">
    <div className="between">
      <h2 id="study-step">{guided?(zh?'第 4 步 · 深入研究':'Step 4 · Further research'):(zh?'配对结果':'Study results')}</h2>
      <button type="button" onClick={()=>visitSection('study-setup')}>{zh?'调整研究设置':'Edit study settings'}<ArrowUp size={14}/></button>
    </div>
    <div className="studyTargets">
      {targets.map(([id,title,hint])=><button type="button" key={id} onClick={()=>visitSection(id)}
        aria-label={guided?undefined:(zh?'跳到':'Jump to ')+title} title={hint}>
        <strong>{title}<ArrowDown size={15}/></strong>{guided && <small>{hint}</small>}
      </button>)}
    </div>
  </section>
}

function BackToIndex(){
  const {zh}=useLanguage()
  return <button type="button" className="studyReturn" onClick={()=>visitSection('study-next')}>
    {zh?'返回研究导航':'Back to research options'}<ArrowUp size={14}/></button>
}

function Result({study:d,settings,apply,snapshot,country,pending,guided,recheck,edits,baseline,restore,editDraft}:{
  study:Study,settings:Settings,apply:(p:Settings)=>void,snapshot:Snapshot,country:string,pending:boolean
  guided:boolean,recheck:(start:string)=>void
  edits:string[],baseline?:StartAnchor,restore:()=>void,editDraft:()=>void
}){
  const {tr,zh}=useLanguage()
  const {fit:f,stability:s,inference:i,request:r}=d
  const valid=canFit(d.points)&&f.slope!=null
  const projected=usePairSample(d)
  const {reading,view,chart:plotted,stats}=projected
  const economy=tr(snapshot.economies.find(e=>e.iso===country)?.name??country)
  const manifest=JSON.parse(d.downloads['manifest.json'])
  const report=useReportDownloads({file:d.downloads['research.zip'],run:manifest.research_run_id,sample:d.sampleId,view})
  const applied:Settings={
    mode:r.mode,x:r.x_indicator,y:r.y_indicator,tx:r.x_transform,ty:r.y_transform,
    lag:String(r.lag_steps),annual:r.aggregation?'1':'',start:settings.start??'',end:settings.end??'',
    ...(r.mode==='cross_section'?{peers:r.country_order.join(',')}:{}),
    ...(d.spans.length?{windows:d.spans.map(w=>w.join('-')).join(',')}:{}),
  }
  for(const k of ['other','bandwidth','common'])if(settings[k]&&r.mode==='time_series')applied[k]=settings[k]
  const periods=[...new Set(d.points.map(p=>p.y_period))].sort()
  const uncovered=r.country_order.filter(iso=>!d.points.some(p=>p.country_iso3===iso))
  const question=tr(metrics[r.x_indicator].label)+' × '+tr(metrics[r.y_indicator].label)
  const span=periods.length?[...new Set([periods[0],periods.at(-1)])].join(' – '):'—'
  const axes=r.x_indicator+' × '+r.y_indicator
  const packet:Packet={
    schema:'mp-j1',packet_id:'',kind:'study',state:'observed',as_of:snapshot.retrieved,remoteEligible:false,
    route:studyHref(country,applied),question:[axes,axes],target:[axes+' · '+span,axes+' · '+span],
    use:['已运行的历史样本。关联无法证明因果或预测。复核原结果需要当时的 ZIP。','Historical association cannot prove causes or predict. Verify with the original ZIP.'],
    facts:{
      E1:['实际 Y 期间 '+span+'，配对 '+d.points.length+'，排除 '+d.excluded.length+'。','Y periods '+span+', '+d.points.length+' pairs, '+d.excluded.length+' exclusions.'],
      E2:['未覆盖经济体 · '+(uncovered.join(', ')||'无'),'Uncovered economies · '+(uncovered.join(', ')||'None')],
      K1:['OLS 斜率 · '+(valid?f.slope:'—'),'OLS slope · '+(valid?f.slope:'—')],
    },
    options:{judgment:{},basis:{},challenge:{},limit:{},alternative:{},check:{}},
    metadata:{...applied,country,frequency:d.frequency,unitX:String(manifest.parameters.x_unit),unitY:String(manifest.parameters.y_unit),
      sample_id:d.sampleId,research_run_id:manifest.research_run_id,batch_id:snapshot.batch_id,upstream:snapshot.revision??'',
      code:manifest.code_sha??'',cached:String(snapshot.cached),peers:r.country_order.join(',')},
  }
  packet.packet_id=packetId(packet)
  const plan={...applied,country,frequency:d.frequency,x_unit:manifest.parameters.x_unit,y_unit:manifest.parameters.y_unit}
  const backToIndex=<BackToIndex/>
  const save=<SaveStudy key={manifest.research_run_id+JSON.stringify(applied)} disabled={pending||!!stats} draft={{kind:'regression',question,
          options:plan,route:studyHref(country,applied),reviewRoute,
          version:{configuration:'pair-1',retrieved:snapshot.retrieved,batch_id:snapshot.batch_id,
            upstream:snapshot.revision??'unknown',code:manifest.code_sha??undefined,sample_id:d.sampleId,
            research_run_id:manifest.research_run_id,report_type:'research-zip'}}}/>
  const tooFew=d.points.length<3
  const chart=<Scatter study={plotted} examples={stats?[]:reading?.examples} editorial/>
  const currentCsv=stats?['country_iso3,x_period,x_value,y_period,y_value,x_indicator,y_indicator,x_transform,y_transform,lag_steps,frequency,x_aggregation_n,y_aggregation_n,view,full_sample_id',
    ...plotted.points.map(p=>[p.country_iso3,p.x_period,p.x_value,p.y_period,p.y_value,r.x_indicator,r.y_indicator,
      r.x_transform,r.y_transform,r.lag_steps,d.frequency,p.x_aggregation_n,p.y_aggregation_n,view,d.sampleId].join(','))].join('\r\n')+'\r\n':''
  const sections=guided?undefined:<StudyIndex study={d} guided={false}/>
  return <>
    {guided&&<StudyIndex study={d} guided/>}
    <section className="studyResult">
      <div className="studyFront" id={guided?undefined:'study-next'} tabIndex={-1}>
        <div className="studyJumps">
          <span>{r.mode==='cross_section'?(zh?'跨经济体':'Cross section'):economy}　/　{tr(d.frequency)}　/　{plotted.points.length}{zh?' 组配对':' pairs'}{stats&&(zh?' · 探索性对照':' · Check')}</span>
          {save}
          {pending?<button type="button" className="getReport" onClick={()=>visitSection('study-save')}>
            <ArrowDown size={15}/>{zh?'查看上次报告':'Last report'}
          </button>:report.primary}
        </div>
        {pending&&<p className="notice" role="status">{zh?'下方结果和下载仍对应上次运行。新参数尚未应用。':'Results and downloads below refer to the last run. New settings are pending.'}</p>}
        {d.evidence?.all.synthetic&&<strong className="notice">{zh?'合成数据练习 · 仅用于演示方法':'Synthetic practice data · For demonstration only'}</strong>}
        {baseline&&<div className="originalWindow">
          <span>{zh?'初始样本':'Original'} · {tr(dateLabel(baseline.first,d.frequency))}–{tr(dateLabel(baseline.last,d.frequency))}
           　{baseline.n}{zh?' 组':' pairs'} · r = {researchNumber(baseline.r,3)}
           　{zh?'较初始少 '+(baseline.n-d.points.length)+' 组':(baseline.n-d.points.length)+' fewer pairs'}</span>
          <button type="button" disabled={pending} onClick={restore}>{zh?'还原初始样本':'Restore original sample'}</button>
        </div>}
        <div className="labFit">
          {reading?<PairInsights study={d} reading={reading} economies={snapshot.economies} figure={chart} projection={projected} locked={pending}
            recheck={pending?undefined:recheck} sections={sections}/>:<>
            <h2>{question}</h2>
            {tooFew?<p role="status">{zh?'少于 3 组配对，无法可靠判断相关性。请扩大区间或增加经济体。':'Fewer than three pairs. Widen the period or add economies to assess correlation.'}</p>:f.pearson_r==null&&<p role="status">{zh?'配对样本不足或指标没有变化，无法计算相关系数。':'Not enough variation or pairs to calculate correlation.'}</p>}
            {chart}{sections}
          </>}
        </div>
      </div>
      {stats&&<div className="projectionNote">
        <p>{zh?'图中对照随报告一起导出。下方推断、原始 ZIP 和保存方案沿用完整样本。':'The report includes this check. Inference, the ZIP and saved settings refer to the full run.'}</p>
        <button type="button" className="secondary" onClick={()=>saveProjection(view,currentCsv)}>{zh?'下载图中配对 CSV':'Download plotted pairs CSV'}</button>
        <Records statistics rows={plotted.points} label={zh?'图中配对':'Plotted pairs'}/>
      </div>}
      <h3 id="study-source" tabIndex={-1}>{question}{stats&&(zh?' · 完整样本':' · Full sample')}</h3>
      <p>{r.country_order.join(' · ')}　{zh?'实际 Y 期间':'Actual Y periods'} {span} · X {tr(d.transforms[r.x_transform])} · Y {tr(d.transforms[r.y_transform])}</p>
      {r.mode==='cross_section'&&<p>{zh?'共同期':'Common period'} {span} · {zh?'未覆盖经济体':'Uncovered economies'} {uncovered.join(' · ')||(zh?'无':'None')}</p>}
      <p>{tr(d.frequency)} {tr("· X at t −")} {tr(d.request.lag_steps)}{tr(", Y at t · Latest stored vintages ·")} {d.excluded.length} {tr("excluded")}</p>
      {d.request.aggregation&&<p>{tr("Annual means use observed members only. Each pair records its contributing observation count.")}</p>}
      {!reading&&d.evidence&&<PairAudit evidence={d.evidence.all} sources={d.sources}/>}
      {tooFew?<Summary values={{Pairs:f.n}}/>:!valid?<p role="status">{zh?'至少一项指标缺少变化，无法解读斜率。':'At least one measure lacks variation. No slope is shown.'}</p>:
        <Summary values={{Pairs:f.n,'OLS slope':f.slope,'95% lower':f.slope_ci_low,'95% upper':f.slope_ci_high,'R²':f.r_squared}}/>}
      <SourceAudit data={d}/>
      <div className="labActions" id="study-save" tabIndex={-1}>
        {pending&&<strong className="pendingReport">{zh?'下载的是上次运行的报告。要使用新参数，请先运行研究。':'Reports use the last run. Run the study to apply your edits.'}</strong>}
        {pending&&<div className="pendingChanges">
          <strong>{zh?'本次尚未应用':'Pending changes'}</strong>
          <ul>{edits.map(change=><li key={change}>{change}</li>)}</ul>
          <button type="button" onClick={editDraft}>{zh?'返回修改条件':'Review draft'}</button>
          <p>{zh?'继续下载仅包含上次运行及当时的图表对照。':'Continue to download the last run and its displayed comparison.'}</p>
        </div>}
        <JudgmentButton packet={packet} disabled={pending||!!stats}/>
        {report.formats}
        {backToIndex}
      </div>
      <details className="runVersion">
        <summary>{zh?'运行标识与数据版本':'Run identifiers and data versions'}</summary>
        <p>{snapshot.retrieved} · {snapshot.cached?tr('Saved snapshot'):tr('Local snapshot')}</p>
        <code>batch_id · {snapshot.batch_id}</code>
        <code>{zh?'上游版本':'Upstream revision'} · {snapshot.revision||(zh?'上游未锁定':'Unpinned')}</code>
        <RunIds key={manifest.research_run_id} sample={d.sampleId} run={manifest.research_run_id}/>
        <code>code_sha · {manifest.code_sha||'—'}</code>
      </details>
      <div className="labFit studyBenchmark">
        <div className={reading?'pairBenchmark':''}>
          <h4>{tr("Benchmark fit")}</h4>
          <dl>{['intercept','pearson_r','slope_std_err','df','status'].map(k=>
            <div key={k}><dt>{tr(k.replaceAll('_',' '))}</dt><dd>{!valid&&!['df','status'].includes(k)?'—':tr(researchCell(k,f[k]))}</dd></div>)}</dl>
          <p>{tr("Classical intervals assume independent, equal-variance errors. Trends and serial dependence can distort them. Associations do not establish cause.")}</p>
          <small>{tr("Sample ID")}</small><code>{tr(d.sampleId)}</code>
        </div>
      </div>
      {valid?<Records statistics rows={[f]} label="Fit details"/>:
        <small>{zh?'至少需要 3 组配对，且两项指标均有变化。CSV 和 ZIP 保留原始计算值，仅供核验。':'At least three pairs and variation in both measures are required. Raw calculations in the CSV and ZIP are retained for verification.'}</small>}
      <div id="study-pairs" tabIndex={-1}><Records statistics rows={d.points} label="Matched pairs"/></div>
      <Records statistics rows={d.excluded} label="Excluded rows"/>
    </section>
    {i && <section className="labBox comparisonPanel" id="study-lags" tabIndex={-1}>
      <div className="between"><h3>{zh?'滞后分析':'Lag comparison'}</h3>{backToIndex}</div>
      <LagComparison study={d} economy={economy} settings={settings} apply={apply}>
        {!i.notice && <>
          <Grid statistics rows={i.table} label="Standard errors"/>
          <CalendarPlot rows={i.residuals} field="residual" label="OLS residuals · primary lag, transformed Y units"/>
          <Records statistics rows={i.residuals} label="Residuals at the primary lag"/>
        </>}
      </LagComparison>
    </section>}
    {d.spans.length>0 && <section className="labBox comparisonPanel" id="study-periods" tabIndex={-1}>
      <div className="between"><h3>{tr("Period comparison")}</h3>{backToIndex}</div>
      <PeriodComparison study={d} economy={economy} settings={settings} apply={apply}>
        <Grid statistics rows={d.windows} label="Window estimates"/>
      </PeriodComparison>
    </section>}
    {s && <section className="labBox">
      <h3>{tr("US Phillips curve · 2008 split")}</h3>
      <p>{tr(s.exploratory?'Exploratory date range. ':'')}{tr(s.summary)}</p>
      <Summary values={{'Before 2008':s.split.before_slope,'From 2008':s.split.after_slope,'Chow F':s.split.chow_f,'Joint p':s.split.chow_p,'Slope p':s.split.interaction_p}}/>
      <p>{tr(s.split.status==='ok'?'The classical Chow test covers both intercept and slope. The HAC interaction test covers the slope alone.':String(s.split.status))}</p>
      <CalendarPlot rows={s.windows} field="slope" label="Ten-year trailing slopes · bars show 95% HAC intervals"/>
      <Records statistics label="Split test" rows={[s.split]}/>
      <Records statistics label="Rolling ten-year slopes and HAC intervals" rows={s.windows}/>
      {s.warnings.map(w=><p key={w}>{tr(w)}</p>)}
    </section>}
    <section className="labBox" id="study-files" tabIndex={-1}>
      <div className="between"><h3>{tr("Download this study")}</h3>{backToIndex}</div>
      <p>{tr("The ZIP contains both CSVs and the manifest for the benchmark sample. Separate files preserve the sensitivity checks.")}</p>
      {stats&&<p>{zh?'以下均为完整样本文件。图中对照另存为':'Files below contain the full run. Save the selected check separately as '}
        <button type="button" className="secondary" onClick={()=>saveProjection(view,currentCsv)}>{'exploratory-'+view+'.csv'}</button></p>}
      <Files items={d.downloads} run={manifest.research_run_id}/>
    </section>
  </>
}

function setup(p:Preset):Settings {
  return {mode:p.mode,x:p.x_indicator,y:p.y_indicator,tx:p.x_transform,ty:p.y_transform,
    lag:String(p.lag_steps),annual:p.aggregation?'1':''}
}
const presetTopics:Record<string,[string,string]>={
  phillips:['失业率与通胀','Unemployment & inflation'],
  okun:['GDP 增速与失业率变化','Growth & unemployment change'],
  policy_rate:['美国利率与通胀','US rates & inflation'],
  financial_inclusion:['上网率与账户拥有率','Internet use & bank accounts'],
}
function saveProjection(view:string,content:string){
  save('exploratory-'+view+'.csv',content)
}

type StartAnchor={signature:string,initial:Settings,n:number,r:number,first:string,last:string}

function Lab({snapshot,filter,openStudy,openCases,action}:LabProps) {
  const {tr,zh}=useLanguage()
  const [country,chooseCountry]=useState(filter.country)
  const [dates,setDates]=useState(false)
  const [more,setMore]=useState(false)
  const [mobile,setMobile]=useState(false)
  const economy=snapshot.economies.find(e=>e.iso===country)
  const [settings,run]=useFields('study',['x','y','tx','ty','mode','lag','peers','annual','start','end','windows','bandwidth','common','other','retry'])
  const [draft,edit]=useState<Settings>({})
  const [registry,register]=useState<Pick<Study,'presets'|'transforms'>|null>(null)
  const query=new URLSearchParams({...settings,country:filter.country})
  const {data:d,error,loading}=useQuery<Study>('/api/research?'+query,queryId(snapshot))
  const params=new URLSearchParams(location.search)
  useEffect(()=>{if(d?.cases)caseCatalogs.set(snapshot,d.cases)},[d,snapshot])
  const guided=params.get('fromPair')==='1' && settings.mode==='time_series'
  // A guide hand-off or submitted plan lands on the result. Panel updates keep their own context.
  const destination=useRef(settings.mode?'study-next':'')
  const handled=useRef<LabProps['action']>(undefined)
  useEffect(()=>{
    if(action&&['ask','cases','factors'].includes(action.target)){
      destination.current=''
      return
    }
    if(action&&action!==handled.current){
      if(loading)return
      handled.current=action
      destination.current=''
      if(error||d?.notice)visitSection('study-status')
      else if(action.target==='report')visitSection('study-save')
      else{
        document.getElementById('study-next')?.focus({preventScroll:true})
        window.scrollTo(0,0)
      }
      return
    }
    if(loading || !destination.current)return
    if(destination.current==='study-next'&&!error&&!d?.notice)setMobile(false)
    visitSection(error || d?.notice?'study-status':destination.current)
    destination.current=''
  },[d,error,loading,settings,action])
  const active=registry?{...setup(registry.presets[0]),...settings}:settings
  function matches(plan:Settings){
    if(plan.mode==='time_series'&&country!==filter.country)return false
    return ['mode','x','y','tx','ty','lag','annual','start','end','peers'].every(k=>(plan[k]??'')===(active[k]??''))
  }
  function submit(plan:Settings){
    if(plan.mode==='time_series'&&country!==filter.country){
      openStudy(studyHref(country,plan))
      return
    }
    if(d && !d.notice && matches(plan)){
      setMobile(false)
      requestAnimationFrame(()=>visitSection('study-next'))
      return
    }
    destination.current='study-next'
    if(history.state?.pairOrigin)history.replaceState({...history.state,pairOrigin:undefined},'')
    run(error||d?.notice?{...plan,retry:String(Date.now())}:plan)
  }
  function updatePanel(patch:Settings){
    destination.current='windows' in patch?'study-periods':'study-lags'
    run({...settings,...patch})
  }
  if(d && !registry) {
    register({presets:d.presets,transforms:d.transforms})
    const {mode,x,y,tx,ty,lag,annual,start,end,peers}= {...setup(d.presets[0]),...settings}
    edit({mode,x,y,tx,ty,lag,annual,start:start??'',end:end??'',...(peers===undefined?{}:{peers})})
  }
  const cross=draft.mode==='cross_section'
  const measures=useMeasureChoices(cross?undefined:economy)
  function field(name:string){
    return {value:draft[name]??'',onChange:(e:{target:{value:string}})=>edit({...draft,[name]:e.target.value})}
  }
  function applyPreset(key:string){
    const p=registry?.presets.find(p=>p.key===key)
    if(!p)return
    const values=setup(p)
    if(key==='policy_rate'&&country!=='USA'&&snapshot.economies.some(e=>e.iso==='USA')){
      openStudy(studyHref('USA',values))
      return
    }
    edit(values)
    submit(values)
  }
  const peers=draft.peers===undefined?snapshot.economies.map(e=>e.iso):draft.peers.split(',').filter(Boolean)
  const plan:Settings=cross?{...draft,lag:'0'}:{...draft}
  if(!cross)delete plan.peers
  const pending=registry && !matches(plan)
  const labels:Record<string,string>=zh?
    {country:'经济体',mode:'样本类型',x:'X',y:'Y',tx:'X 变换',ty:'Y 变换',start:'起点',end:'截止',lag:'滞后',annual:'年均值',peers:'经济体组'}:
    {country:'Economy',mode:'Sample',x:'X',y:'Y',tx:'X transform',ty:'Y transform',start:'Start',end:'End',lag:'Lag',annual:'Annual mean',peers:'Group'}
  const edits=Object.entries(labels).flatMap(([k,label])=>{
    const before=k==='country'?filter.country:active[k]||''
    const after=k==='country'?(cross?filter.country:country):plan[k]||''
    const display=(value:string)=>{
      if(k==='annual')return value==='1'?(zh?'开':'On'):(zh?'关':'Off')
      if((k==='x'||k==='y')&&Object.hasOwn(metrics,value))return tr(metrics[value as Metric].label)
      if(k==='tx'||k==='ty')return tr(registry?.transforms[value]??value)
      if(k==='mode')return value==='cross_section'?(zh?'跨经济体':'Cross section'):(zh?'时间序列':'Time series')
      return value||tr('All')
    }
    return before===after?[]:[label+' · '+display(before)+' → '+display(after)]
  })
  // Store only the public settings and aggregate reference in this navigation
  // entry. A normal run or a new batch must not inherit an old comparison.
  const signature=JSON.stringify([snapshot.batch_id,filter.country,...['mode','x','y','tx','ty','lag','annual','end'].map(k=>active[k]||'')])
  const original=history.state?.pairOrigin as StartAnchor|undefined
  const baseline=original?.signature===signature&&original.initial.start!==settings.start?original:undefined
  function recheck(start:string){
    if(!d||pending||!canFit(d.points)||typeof d.fit.pearson_r!=='number')return
    const dates=d.points.map(p=>p.y_period).sort()
    const anchor=baseline??{signature,initial:settings,n:d.points.length,r:d.fit.pearson_r,first:dates[0],last:dates.at(-1)!}
    openStudy(studyHref(filter.country,{...settings,...plan,start}))
    history.replaceState({...history.state,pairOrigin:anchor},'')
  }
  const preset=registry?.presets.find(p=>Object.entries(setup(p)).every(([k,v])=>plan[k]===v))
  const activeDates=[draft.start||'',draft.end||'']
  const years=!pending&&d?.points?.length&&!cross
    ?[...new Set(d.points.map(p=>p.y_period))].sort().filter((_,i,a)=>!i||i===a.length-1).map(p=>tr(dateLabel(p,d.frequency))).join(' – ')
    :activeDates.some(Boolean)?activeDates.map(v=>v||'…').join(' – '):tr('All')
  const hasResult=d&&!d.notice
  function editDraft(){
    setMobile(true)
    if(['start','end'].some(k=>(active[k]??'')!==(plan[k]??'')))setDates(true)
    if(['tx','ty','lag','annual'].some(k=>(active[k]??'')!==(plan[k]??'')))setMore(true)
    requestAnimationFrame(()=>visitSection('study-setup'))
  }
  return <div className="mpLab researchLab">
    {registry&&<section className="studySetup" data-expanded={mobile||!hasResult} id="study-setup" tabIndex={-1}>
      <button type="button" className="mobilePlan" aria-expanded={mobile||!hasResult} disabled={!hasResult} onClick={()=>setMobile(!mobile)}>
        <SlidersHorizontal size={15}/><span>{zh?'研究条件':'Study settings'} · {cross?(zh?'跨经济体':'Cross section'):country}
          {pending&&(zh?' · '+edits.length+' 项待应用':' · '+edits.length+' pending')}
          <small>{years} · {plan.tx==='level'&&plan.ty==='level'?(zh?'均为原值':'Levels'):
            'X '+tr(registry.transforms[plan.tx]??plan.tx)+' / Y '+tr(registry.transforms[plan.ty]??plan.ty)}
            {!cross&&(plan.lag==='0'?(zh?' · 同期':' · Same period'):(zh?' · 滞后 ':' · Lag ')+plan.lag)}</small>
        </span>
        <ChevronDown size={15}/>
      </button>
      <div className="planBody">
        <details className="themePresets">
          <summary><span>{zh?'研究主题':'Study topic'}</span>
            <strong>{preset?tr(preset.label):zh?'自定义配对':'Custom pair'}<ChevronDown size={17}/></strong>
          </summary>
          <div className="studyPresets">{registry.presets.map(p=><button type="button" key={p.key}
            aria-pressed={preset===p} onClick={e=>{
              e.currentTarget.closest('details')!.open=false
              applyPreset(p.key)
            }}>
            {tr(p.label)}<small>{presetTopics[p.key]?.[zh?0:1]}</small>
          </button>)}</div>
        </details>
        <form id="study-fields" className="studyFields" tabIndex={-1} onSubmit={e=>{
          e.preventDefault()
          if(!pending&&hasResult&&!more&&!dates){
            setMore(true);setDates(true)
            requestAnimationFrame(()=>document.querySelector<HTMLInputElement>('#study-fields input[type=date]')?.focus())
            return
          }
          edit(plan)
          submit(plan)
        }}>
          <div className="studySample">
            <PlanChoice id="plan-mode" label={zh?'样本':'Sample'} {...field('mode')} choices={[
              {value:'time_series',label:zh?'时间序列':'Time series'},
              {value:'cross_section',label:tr("Cross-section")},
            ]}/>
            {!cross&&<PlanChoice id="plan-country" label={tr("Economy")} flag={country} value={country}
              onChange={e=>chooseCountry(e.target.value)} choices={snapshot.economies.map(e=>({value:e.iso,label:tr(e.name)}))}/>}
            {cross && <fieldset><legend>{tr("Economies at a common period")}</legend>
              {snapshot.economies.map(e=><label className="labCheck" key={e.iso}>
                <input type="checkbox" checked={peers.includes(e.iso)} onChange={event=>edit({...draft,peers:
                  (event.target.checked?[...peers,e.iso]:peers.filter(c=>c!==e.iso)).join(',')})}/>{e.iso}</label>)}
            </fieldset>}
          </div>
          <button type="button" className="lineField" aria-expanded={dates} onClick={()=>setDates(!dates)}>
            {zh?'时段':'Dates'}<b>{years}</b><ChevronDown size={14}/>
          </button>
          <div hidden={!dates} inert={!dates} className="extraFields">
            <label>{tr("Y from")}<input type="date" {...field('start')}/></label>
            <label>{tr("Y through")}<input type="date" {...field('end')}/></label>
            <small>{zh?'按 Y 的日期配对，留空使用所有可用期间。':'Use Y dates. Leave blank for all available periods.'}</small>
          </div>
          <h3>{zh?'指标配对':'Measures'}</h3>
          {['x','y'].map(k=><PlanChoice key={k} id={'plan-'+k} choices={measures} {...field(k)}
            label={zh?(k==='x'?'横轴 X':'纵轴 Y'):k.toUpperCase()+' axis'}/>)}
          <button type="button" className="lineField adjust" aria-expanded={more} onClick={()=>setMore(!more)}>
            {zh?'变换与滞后':'Transforms'}<b>{plan.tx==='level'&&plan.ty==='level'&&!plan.annual?(zh?'原值':'Levels'):(zh?'已变换':'Adjusted')}
            {cross?'':plan.lag==='0'?(zh?' · 同期':' · No lag'):(zh?' · 滞后 ':' · Lag ')+plan.lag}</b><ChevronDown size={14} aria-hidden="true"/>
          </button>
          <div hidden={!more} inert={!more} className="extraFields">
            {['x','y'].map(k=><label key={k}>{k.toUpperCase()} {tr("transform")}<select {...field('t'+k)}>
              {Object.entries(registry.transforms).map(([key,label])=><option key={key} value={key}>{tr(label)}</option>)}
            </select></label>)}
            {!cross&&<label>{tr("Calendar lag")}<input type="number" required min={0} max={120} onInvalid={e=>{
              setMore(true)
              const lag=e.currentTarget
              requestAnimationFrame(()=>lag.focus())
            }} {...field('lag')}/></label>}
            <label className="labCheck"><input type="checkbox" checked={draft.annual==='1'}
              onChange={e=>edit({...draft,annual:e.target.checked?'1':''})}/>{tr("Annual mean for mixed frequencies")}</label>
            {draft.x!==filter.metric&&draft.y!==filter.metric&&<button type="button" className="useMetric" onClick={()=>edit({...draft,x:filter.metric})}>{tr("Use")} {tr(metrics[filter.metric].label)} {tr("as X")}</button>}
          </div>
          <div className="studySubmit" data-pending={pending||undefined}>
            <button className="labPrimary" disabled={loading||(cross&&!peers.length)}>
              {pending||!hasResult?<><Play size={14}/>{tr("Run study")}</>:more||dates?(zh?'查看当前结果':'View current result'):
                <>{zh?'调整研究条件':'Edit study settings'}<SlidersHorizontal size={14}/></>}
            </button>
            {pending&&<button type="button" onClick={()=>{chooseCountry(filter.country);edit(active)}}>{zh?'撤销修改':'Discard edits'}</button>}
            <MeasureNote economies={snapshot.economies.filter(e=>cross?peers.includes(e.iso):country===e.iso)}
              cross={cross} axes={[draft.x,draft.y]}/>
          </div>
        </form>
        <div className="planLinks"><button type="button" onClick={openCases}><BookOpen size={14}/>{zh?'案例报告':'Case reports'}</button>
          <a href={reviewRoute}>{zh?'复核 ZIP':'Verify ZIP'}</a></div>
      </div>
    </section>}
    <article className="studyArticle">
    {(loading || error || d?.notice) && <div id="study-status" tabIndex={-1}>
      <Status loading={loading} error={error}/>
      {error && <button className="secondary" onClick={()=>{run({retry:String(Date.now())});if(registry)edit(setup(registry.presets[0]))}}>{tr("Reset study")}</button>}
      {d?.notice && <><p className="notice" role="status">{tr(d.notice)}</p><SourceAudit data={d}/></>}
    </div>}
    {d && !d.notice && <Result study={d} settings={settings} country={filter.country} snapshot={snapshot} pending={!!pending} guided={guided} apply={updatePanel}
      edits={edits} editDraft={editDraft} recheck={recheck} baseline={baseline}
      restore={()=>{if(baseline&&!pending)openStudy(studyHref(filter.country,baseline.initial))}}/>}
    </article>
  </div>
}

export function Research(props:LabProps){
  const {zh}=useLanguage()
  const params=new URLSearchParams(location.search)
  const countries=params.getAll('country')
  if(countries.length>1||countries.some(raw=>raw.toUpperCase()!==props.filter.country))
    return <p className="notice" role="alert">{zh?'该研究的经济体未能唯一匹配，请重新选择。':'The study economy could not be uniquely matched. Choose it again.'} <a href="?page=research&guide=1">{zh?'核对方案':'Review setup'}</a></p>
  return <Lab {...props} key={props.snapshot.batch_id}/>
}

function History({snapshot,filter,select}:Props){
  const {tr,zh}=useLanguage()
  const [filters,set]=useFields('history',['cutoff','from','to','event','period'])
  const query=new URLSearchParams({...filters,country:filter.country,metric:filter.metric})
  const {data:d,error,loading}=useQuery<HistoryData>('/api/provenance?'+query,queryId(snapshot))
  return <div className="mpLab">
    <section className="labBox" key={filters.cutoff||"latest"}>
      <h2>{tr("Provenance & historical replay")}</h2>
      <p>{tr("A stored vintage records the archive date. Public replay uses confirmed releases only. An ingestion timestamp by itself cannot establish publication.")}</p>
      <form className="labInputs" onSubmit={e=>set({...filters,cutoff:'',...collect(e)})}>
        <Country snapshot={snapshot} value={filter.country} select={country=>select({country})} allowEmpty={false}/>
        <label>{tr("Indicator")}<select value={filter.metric} onChange={e=>select({metric:e.target.value as Metric})}><MeasureOptions economy={snapshot.economies.find(e=>e.iso===filter.country)}/></select></label>
        <label>{tr("Through UTC day")}<input name="cutoff" type="date" defaultValue={filters.cutoff??''}/></label>
        <button className="labPrimary">{tr("Replay")}</button>
        <button className="secondary" type="reset" onClick={()=>set({})}>{tr("Latest & reset")}</button>
      </form>
    </section>
    <Status loading={loading} error={error}/>
    {error && <button className="secondary" onClick={()=>set({})}>{tr("Reset all replay filters")}</button>}
    {d && <SourceAudit data={d}/>}
    {d?.notice && <section className="labBox"><p role="status">{tr(d.notice)}</p>
      {d.full && <Grid rows={d.full} label="Conflicting vintages"/>}</section>}
    {d && !d.notice && <>
      <section className="labBox">
        <h3>{tr(metrics[filter.metric].label)} · {tr(filters.cutoff||'Latest')}</h3>
        <Summary values={{Periods:d.groups,'Public by cutoff':d.nReplay,'Stored by cutoff':d.nStored,'Multiple vintages':d.periods.length}}/>
        <details className="readingTimeline">
          <summary>{zh?'逐期核对发布日期与入库时间':'Check release and collection dates'} · {filter.country}</summary>
          <p>{zh?'本机读取 ':'Read locally '}{snapshot.retrieved} · {zh?'回放只使用已确认、截至所选日期可公开查到的版本。':'Replay includes only confirmed releases available by the cutoff.'}</p>
          <div tabIndex={0}>
            {d.admission?.slice().sort((a,b)=>b.period.localeCompare(a.period)||String(b.vintage).localeCompare(String(a.vintage))).map((r,i)=>{
              const publication=r.publication_eligible&&r.publication
              const released=publication&&d.history.some(h=>h.period===r.period&&h.status==='ok'&&h.selected_vintage===r.vintage)
              const unknown=zh?'未核实':'Unknown'
              return <article key={i}>
                <b>{r.period} · {r.source?.code} · {r.value??'—'}</b>
                <span>{zh?'公开日期 ':'Publication '}{publication?(r.publication_precision==='date'?publication.slice(0,10):publication):unknown}
                  {' · '}{r.first_collection_basis==='reported'?(zh?'首次入库 ':'First collected '):(zh?'存档入库记录 ':'Archived collection ')}{r.first_collected||unknown}</span>
                <span>{zh?'资料版本 ':'Vintage '}{r.vintage||unknown} · {released?(zh?'已用于回放':'Selected for replay'):!publication?
                  (zh?'公开日期未核实，无法还原':'Release unverified. Replay unavailable.'):
                  (zh?'该版本未纳入本次回放':'Version excluded from this replay')}</span>
              </article>
            })}
          </div>
        </details>
        <p>{tr(d.state==='unavailable'?'Historical replay unavailable. No confirmed publication timestamps for this series.':
          d.confirmed+' confirmed releases across all dates. Replay coverage is '+d.state+'.')}</p>
        <CalendarPlot rows={d.released} field="value" label={'Public replay · '+d.unit}/>
        <Records rows={d.history} label="Public replay"/>
        <Records rows={d.exclusions} label="Replay exclusions"/>
        <Records rows={d.stored} label="Stored archive"/>
        <Files items={d.downloads}/>
      </section>
      <section className="labBox">
        <h3>{tr("Revision explorer · full archive")}</h3>
        {d.periods.length ? <>
          <label>{tr("Observation period")}<select value={d.period??''} onChange={e=>set({...filters,period:e.target.value})}>
            {d.periods.map(t=><option key={t}>{t}</option>)}
          </select></label>
          <p>{tr("Compare the day before release, first confirmed release and later revision. An unavailable cutoff cannot establish a historical value.")}</p>
          <Grid rows={d.comparison} label="Three-point replay"/>
        </>:<p>{tr("There are no periods with multiple stored vintages to compare.")}</p>}
        <CalendarPlot rows={d.changes} field="delta" label={'Latest minus first stored value · '+d.deltaUnit}/>
        <Records label="Revision history" rows={d.revisions}/>
        <Records label="Release evidence" rows={d.evidence}/>
        <Records label="Vintage counts and changes" rows={d.marks}/>
        <Records label="All stored observations" rows={d.full}/>
      </section>
      <section className="labBox">
        <h3>{tr("Economic timeline")}</h3>
        <p>{tr("This list spans the full archive. Timeline filters apply separately from the replay cutoff.")}</p>
        <form className="labInputs" onSubmit={e=>set({...filters,from:'',to:'',event:'',...collect(e)})}>
          <label>{tr("Event type")}<select name="event" defaultValue={filters.event??''}>
            <option value="">{tr("All events")}</option>{d.events.map(e=><option key={e} value={e}>{tr(e.replaceAll('_',' '))}</option>)}
          </select></label>
          <label>{tr("From")}<input name="from" type="date" defaultValue={filters.from??''}/></label>
          <label>{tr("Through")}<input name="to" type="date" defaultValue={filters.to??''}/></label>
          <button className="secondary">{tr("Filter events")}</button>
        </form>
        <p>{tr(d.summary)}</p>
        {d.warnings.map(w=><p key={w}>{tr(w)}</p>)}
        <Grid label="Economic timeline" rows={d.timeline}/>
      </section>
    </>}
  </div>
}
export function Provenance(props:Props){
  return <History {...props} key={[props.filter.country,props.filter.metric,props.snapshot.batch_id].join('.')}/>
}
