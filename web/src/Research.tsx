import {MeasureNote} from './MeasureNote.tsx'
import { useLanguage } from './Language.tsx'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowDown, ArrowUp, Download } from 'lucide-react'
import { useQuery } from './api.ts'
import { queryId, metrics, type Filter, type Metric, type Snapshot } from './model.ts'
import './research.css'
import {LagComparison, PeriodComparison} from './StudyComparisons.tsx'
import type {LagEstimate, PeriodEstimate} from './estimateModel.ts'
import {researchCell, researchNumber} from './researchFormat.ts'
import { useFields } from './route.ts'
import { ReportDownload, SaveStudy, reviewRoute } from './Review.tsx'
import {JudgmentButton} from './JudgmentCard.tsx'
import type {Packet} from './judgment.ts'
import {packetId} from './judgmentEvidence.ts'
import { studyHref } from './studyPlan.ts'
import { visitSection } from './StudyFields.tsx'

type Props = {snapshot: Snapshot, filter: Filter, select: (patch:Partial<Filter>)=>void}
type Settings = Record<string,string>
type Row = Record<string,unknown>
type Pair = Row & {x_value:number, y_value:number, country_iso3:string, x_period:string, y_period:string}
type XY = [number,number]
type Preset = {key:string,label:string,description:string,mode:string,x_indicator:string,y_indicator:string,x_transform:string,y_transform:string,lag_steps:number,aggregation:string|null}
type Case = {id:string,title:string,question:string}
type Audit = {publicationDayNotice?:string,notice?:string,admission?:{
  admitted:boolean,indicator_id:string,period:string,subject:string,reasons:string[],publication_eligible:boolean
}[]}
type Report = Audit & {id:string,html:string,json:string}
export type Study = Audit & {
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
function Files({items}:{items:Settings}){
  const {tr}=useLanguage()
  return <div className="labActions">{Object.entries(items).map(([name,value])=>
    <button className="secondary" key={name} onClick={()=>save(name,value)}><Download size={14}/>{tr(name)}</button>)}</div>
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
function Options(){
  const {tr}=useLanguage()
  return Object.entries(metrics).map(([id,m])=><option value={id} key={id}>{tr(m.label)}</option>)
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

export function Scatter({study:d}:{study:Study}){
  const {tr}=useLanguage()
  if(!d.points.length)return <p>{tr("No matching pairs. Check the dates, lag, frequencies and exclusions below.")}</p>
  const xs=d.points.map(p=>p.x_value), ys=d.points.map(p=>p.y_value)
  d.line?.forEach(([x,y])=>{xs.push(x);ys.push(y)})
  const xmin=Math.min(...xs), xmax=Math.max(...xs), ymin=Math.min(...ys), ymax=Math.max(...ys)
  const px=(x:number)=>xmax===xmin?354:90+530*(x-xmin)/(xmax-xmin)
  const py=(y:number)=>ymax===ymin?150:266-232*(y-ymin)/(ymax-ymin)
  const labelX=metrics[d.request.x_indicator].label+' · '+d.axes[0]
  const labelY=metrics[d.request.y_indicator].label+' · '+d.axes[1]
  return <div className="labPlot">
    <p>Y · {tr(labelY)}</p>
    <svg role="img" aria-label={tr(labelY+' against '+labelX+'. Exact values in Matched pairs.')} viewBox="0 0 668 310">
      {[0,.25,.5,.75,1].map(t=>{
        const x=xmin+t*(xmax-xmin), y=ymin+t*(ymax-ymin)
        return <g key={t}>
          {(t===0 || ymin!==ymax) && <><line x1={81} x2={630} y1={py(y)} y2={py(y)} stroke="#365563"/>
          <text x={74} y={py(y)+5} textAnchor="end">{researchNumber(y)}</text></>}
          {(t===0 || xmin!==xmax) && <text x={px(x)} y={294} textAnchor="middle">{researchNumber(x)}</text>}
        </g>
      })}
      {d.line && <line x1={px(d.line[0][0])} y1={py(d.line[0][1])} x2={px(d.line[1][0])} y2={py(d.line[1][1])} stroke="#ffb873" strokeWidth={2.3}/>}
      {d.points.map((p,i)=><circle key={i} cx={px(p.x_value)} cy={py(p.y_value)} r={5} fill="#56e6bd" fillOpacity={.78}>
        <title>{p.country_iso3} · X {tr(p.x_period)} = {researchNumber(p.x_value)} · Y {tr(p.y_period)} = {researchNumber(p.y_value)}</title>
      </circle>)}
    </svg>
    <p>X · {tr(labelX)}</p>
    <small>{d.points.length} {tr("matched pairs")}{tr(d.line?' · Orange line shows the descriptive OLS fit':'')}</small>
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

function Cases({cases,country,snapshot}:{cases:Case[],country:string,snapshot:Snapshot}){
  const {tr}=useLanguage()
  const batch_id=queryId(snapshot)
  const [selection,set]=useFields('report',['case','period','cutoff','base','lag'])
  const c=cases.find(r=>r.id===selection.case)
  const {data:d,error,loading}=useQuery<Report>(c?'/api/research?'+new URLSearchParams({...selection,country}):null,batch_id)
  return <details className="labBox" open={c?true:undefined}>
    <summary>{tr("One-click research reports")}</summary>
    <div className="labActions">{cases.map(r=><button key={r.id} className="secondary"
      aria-pressed={r.id===c?.id} onClick={()=>set({case:r.id})}>{tr(r.title)}</button>)}</div>
    {c && <>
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
    </>}
  </details>
}
function StudyIndex({study}:{study:Study}){
  const {zh}=useLanguage()
  const targets=[
    ...(study.inference?[['study-lags',zh?'滞后分析':'Compare lags',zh?'一项先变，另一项随后变化吗？':'Does one series lead the other?']]:[]),
    ...(study.spans.length?[['study-periods',zh?'分段比较':'Compare periods',zh?'不同阶段的关系一样吗？':'Does the relationship change over time?']]:[]),
    ['study-save',zh?'保存与报告':'Save and report',zh?'保存到工作台或生成报告':'Save to your workspace or get a report'],
    ['study-files',zh?'导出数据':'Export data',zh?'下载配对数据和复核包':'Download matched pairs and the archive'],
  ]
  return <section className="labBox studyIndex" id="study-next" tabIndex={-1} aria-labelledby="study-step">
    <div className="between">
      <h2 id="study-step">{zh?'第 4 步 · 深入研究':'Step 4 · Further research'}</h2>
      <button type="button" onClick={()=>visitSection('study-setup')}>{zh?'调整研究设置':'Edit study settings'}<ArrowUp size={14}/></button>
    </div>
    <div className="studyTargets">
      {targets.map(([id,title,hint])=><button type="button" key={id} onClick={()=>visitSection(id)}>
        <strong>{title}<ArrowDown size={15}/></strong><small>{hint}</small>
      </button>)}
    </div>
  </section>
}

function BackToIndex(){
  const {zh}=useLanguage()
  return <button type="button" className="studyReturn" onClick={()=>visitSection('study-next')}>
    {zh?'返回研究导航':'Back to research options'}<ArrowUp size={14}/></button>
}

function Result({study:d,settings,apply,snapshot,country,pending,guided}:{
  study:Study,settings:Settings,apply:(p:Settings)=>void,snapshot:Snapshot,country:string,pending:boolean
  guided:boolean
}){
  const {tr,zh}=useLanguage()
  const {fit:f,stability:s,inference:i,request:r}=d
  const economy=tr(snapshot.economies.find(e=>e.iso===country)?.name??country)
  const manifest=JSON.parse(d.downloads['manifest.json'])
  const applied:Settings={
    mode:r.mode,x:r.x_indicator,y:r.y_indicator,tx:r.x_transform,ty:r.y_transform,
    lag:String(r.lag_steps),annual:r.aggregation?'1':'',start:settings.start??'',end:settings.end??'',
    ...(r.mode==='cross_section'?{peers:r.country_order.join(',')}:{}),
    ...(d.spans.length?{windows:d.spans.map(w=>w.join('-')).join(',')}:{}),
  }
  for(const k of ['other','bandwidth','common'])if(settings[k]&&r.mode==='time_series')applied[k]=settings[k]
  const periods=[...new Set(d.points.map(p=>p.y_period))].sort()
  const annualRates=d.request.aggregation?d.points.flatMap(p=>{
    const count=r.x_indicator==='policy_rate'?p.x_aggregation_n:r.y_indicator==='policy_rate'?p.y_aggregation_n:null
    return typeof count==='number'?[{period:r.x_indicator==='policy_rate'?p.x_period:p.y_period,count}]:[]
  }):[]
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
      K1:['OLS 斜率 · '+(f.slope??'—'),'OLS slope · '+(f.slope??'—')],
    },
    options:{judgment:{},basis:{},challenge:{},limit:{},alternative:{},check:{}},
    metadata:{...applied,country,frequency:d.frequency,unitX:String(manifest.parameters.x_unit),unitY:String(manifest.parameters.y_unit),
      sample_id:d.sampleId,research_run_id:manifest.research_run_id,batch_id:snapshot.batch_id,upstream:snapshot.revision??'',
      code:manifest.code_sha??'',cached:String(snapshot.cached),peers:r.country_order.join(',')},
  }
  packet.packet_id=packetId(packet)
  const plan={...applied,country,frequency:d.frequency,x_unit:manifest.parameters.x_unit,y_unit:manifest.parameters.y_unit}
  const backToIndex=guided && <BackToIndex/>
  return <>
    {guided && <StudyIndex study={d}/>}
    <section className="labBox">
      <h3>{question}</h3>
      {pending&&<p className="notice" role="status">{zh?'下方结果和下载仍对应上次运行。新参数尚未应用。':'Results and downloads below refer to the last run. New settings are pending.'}</p>}
      <p>{r.country_order.join(' · ')}　{zh?'实际 Y 期间':'Actual Y periods'} {span} · X {tr(d.transforms[r.x_transform])} · Y {tr(d.transforms[r.y_transform])}</p>
      {r.mode==='cross_section'&&<p>{zh?'共同期':'Common period'} {span} · {zh?'未覆盖经济体':'Uncovered economies'} {uncovered.join(' · ')||(zh?'无':'None')}</p>}
      <p>{tr(d.frequency)} {tr("· X at t −")} {tr(d.request.lag_steps)}{tr(", Y at t · Latest stored vintages ·")} {d.excluded.length} {tr("excluded")}</p>
      {d.request.aggregation && <p>{tr("Annual means use observed members only. Each pair records its contributing observation count.")}</p>}
      {annualRates.length>0&&<details><summary>{zh?'联邦基金有效利率 · 各年纳入月份数':'FEDFUNDS · Months contributing to each annual mean'}</summary>
        <p>{annualRates.map(p=>p.period.slice(0,4)+' ('+p.count+'/12)').join(' · ')}</p>
      </details>}
      {f.slope==null?<p role="status">{zh?'有效配对不足或 X 无变动，无法估计斜率。':'Insufficient pairs or no X variation for a slope.'} {tr(String(f.status))}</p>:
        <Summary values={{Pairs:f.n,'OLS slope':f.slope,'95% lower':f.slope_ci_low,'95% upper':f.slope_ci_high,'R²':f.r_squared}}/>}
      <div className="labActions" id="study-save" tabIndex={-1}>
        <JudgmentButton packet={packet} disabled={pending}/>
        <SaveStudy key={manifest.research_run_id+JSON.stringify(applied)} disabled={pending} draft={{kind:'regression',question,
          options:plan,route:studyHref(country,applied),reviewRoute,
          version:{configuration:'pair-1',retrieved:snapshot.retrieved,batch_id:snapshot.batch_id,
            upstream:snapshot.revision??'unknown',code:manifest.code_sha??undefined,sample_id:d.sampleId,
            research_run_id:manifest.research_run_id,report_type:'research-zip'}}}/>
        <ReportDownload file={d.downloads['research.zip']} run={manifest.research_run_id} sample={d.sampleId}/>
        <a href={reviewRoute}>{zh?'复核原结果':'Verify archive'}</a>
        {backToIndex}
      </div>
      <details className="runVersion">
        <summary>{zh?'运行标识与数据版本':'Run identifiers and data versions'}</summary>
        <p>{snapshot.retrieved} · {snapshot.cached?tr('Saved snapshot'):tr('Local snapshot')}</p>
        <code>batch_id · {snapshot.batch_id}</code>
        <code>{zh?'上游版本':'Upstream revision'} · {snapshot.revision||(zh?'上游未锁定':'Unpinned')}</code>
        <code>research_run_id · {manifest.research_run_id}</code>
        <code>code_sha · {manifest.code_sha||'—'}</code>
      </details>
      <div className="labFit">
        <Scatter study={d}/>
        <div>
          <h4>{tr("Benchmark fit")}</h4>
          <dl>{['intercept','pearson_r','slope_std_err','df','status'].map(k=>
            <div key={k}><dt>{tr(k.replaceAll('_',' '))}</dt><dd>{tr(researchCell(k,f[k]))}</dd></div>)}</dl>
          <p>{tr("Classical intervals assume independent, equal-variance errors. Trends and serial dependence can distort them. Associations do not establish cause.")}</p>
          <small>{tr("Sample ID")}</small><code>{tr(d.sampleId)}</code>
        </div>
      </div>
      <Records statistics rows={[f]} label="Fit details"/>
      <Records statistics rows={d.points} label="Matched pairs"/>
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
      <Files items={d.downloads}/>
    </section>
  </>
}

function setup(p:Preset):Settings {
  return {mode:p.mode,x:p.x_indicator,y:p.y_indicator,tx:p.x_transform,ty:p.y_transform,
    lag:String(p.lag_steps),annual:p.aggregation?'1':''}
}
function Lab({snapshot,filter}:Props) {
  const {tr}=useLanguage()
  const [settings,run]=useFields('study',['x','y','tx','ty','mode','lag','peers','annual','start','end','windows','bandwidth','common','other','retry'])
  const [draft,edit]=useState<Settings>({})
  const [registry,register]=useState<Pick<Study,'presets'|'cases'|'transforms'>|null>(null)
  const query=new URLSearchParams({...settings,country:filter.country})
  const {data:d,error,loading}=useQuery<Study>('/api/research?'+query,queryId(snapshot))
  const guided=new URLSearchParams(location.search).get('fromPair')==='1' && settings.mode==='time_series'
  // Only a guide hand-off jumps past setup. Later panel updates return to the control that started them.
  const destination=useRef(guided?'study-next':'')
  useEffect(()=>{
    if(d && !d.notice && destination.current){
      visitSection(destination.current)
      destination.current=''
    }
  },[d,guided,settings])
  function updatePanel(patch:Settings){
    destination.current='windows' in patch?'study-periods':'study-lags'
    run({...settings,...patch})
  }
  if(d && !registry) {
    register({presets:d.presets,cases:d.cases,transforms:d.transforms})
    const {mode,x,y,tx,ty,lag,annual,start,end,peers}= {...setup(d.presets[0]),...settings}
    edit({mode,x,y,tx,ty,lag,annual,start:start??'',end:end??'',...(peers===undefined?{}:{peers})})
  }
  const cross=draft.mode==='cross_section'
  function field(name:string){
    return {value:draft[name]??'',onChange:(e:{target:{value:string}})=>edit({...draft,[name]:e.target.value})}
  }
  function applyPreset(p:Preset) {
    const values=setup(p)
    edit(values)
    run(values)
  }
  const peers=draft.peers===undefined?snapshot.economies.map(e=>e.iso):draft.peers.split(',').filter(Boolean)
  const active=registry?{...setup(registry.presets[0]),...settings}:settings
  const pending=registry && Object.keys(draft).some(k=>(draft[k]||'')!==(active[k]||''))
  return <div className="mpLab">
    {registry && <>
      <section className="labBox">
        <div className="between" id="study-setup" tabIndex={-1}>
          <h2>{tr("Research lab")}</h2>
          {guided && d && !d.notice && <BackToIndex/>}
        </div>
        <p>{tr("Pair X with Y by calendar period. A preset runs immediately. Study dates and transformations are independent of the overview window.")}</p>
        <div className="labActions">
          {registry.presets.map(p=><button className="secondary" key={p.key} title={tr(p.description)}
            aria-pressed={Object.entries(setup(p)).every(([k,v])=>v===draft[k])} onClick={()=>applyPreset(p)}>{tr(p.label)}</button>)}
        </div>
        <form onSubmit={e=>{e.preventDefault();destination.current=guided?'study-next':'';run(draft)}}>
          <div className="labActions">
            <button type="button" className="secondary" onClick={()=>edit({...draft,x:filter.metric})}>{tr("Use")} {tr(metrics[filter.metric].label)} {tr("as X")}</button>
          </div>
          <div className="labInputs">
            <label>{tr("Sample mode")}<select {...field('mode')}>
              <option value="time_series">{tr("Time series ·")} {filter.country}</option>
              <option value="cross_section">{tr("Cross-section")}</option>
            </select></label>
            <label>{tr("Calendar lag")}<input type="number" required min={0} max={120} disabled={cross} {...field('lag')} value={cross?'0':draft.lag}/></label>
            {['x','y'].map(k=><label key={k}>{k.toUpperCase()} {tr("indicator")}<select {...field(k)}><Options/></select></label>)}
            {['x','y'].map(k=><label key={k}>{k.toUpperCase()} {tr("transform")}<select {...field('t'+k)}>
              {Object.entries(registry.transforms).map(([key,label])=><option key={key} value={key}>{tr(label)}</option>)}
            </select></label>)}
            <label>{tr("Y from")}<input type="date" {...field('start')}/></label>
            <label>{tr("Y through")}<input type="date" {...field('end')}/></label>
          </div>
          <MeasureNote economy={snapshot.economies.find(e=>e.iso===filter.country)} axes={[draft.x,draft.y]}/>
          {cross && <fieldset><legend>{tr("Economies at a common period")}</legend>
            <div className="labActions">{snapshot.economies.map(e=><label className="labCheck" key={e.iso}>
              <input type="checkbox" checked={peers.includes(e.iso)} onChange={event=>edit({...draft,peers:
                (event.target.checked?[...peers,e.iso]:peers.filter(c=>c!==e.iso)).join(',')})}/>{e.iso}</label>)}</div>
          </fieldset>}
          <div className="labActions">
            <label className="labCheck"><input type="checkbox" checked={draft.annual==='1'}
              onChange={e=>edit({...draft,annual:e.target.checked?'1':''})}/>{tr("Annual mean for mixed frequencies")}</label>
            <button className="labPrimary" disabled={cross && !peers.length}>{tr("Run study")}</button>
            {pending && <small>{tr("Settings changed. Run to update the results.")}</small>}
          </div>
        </form>
      </section>
      <Cases cases={registry.cases} country={filter.country} snapshot={snapshot}/>
    </>}
    <Status loading={loading} error={error}/>
    {error && <button className="secondary" onClick={()=>{run({retry:String(Date.now())});if(registry)edit(setup(registry.presets[0]))}}>{tr("Reset study")}</button>}
    {d && <SourceAudit data={d}/>}
    {d && (d.notice?<p className="notice" role="status">{tr(d.notice)}</p>:
      <Result study={d} settings={settings} country={filter.country} snapshot={snapshot} pending={!!pending} guided={guided} apply={updatePanel}/>)}
  </div>
}

export function Research(props:Props){
  const {zh}=useLanguage()
  const params=new URLSearchParams(location.search)
  const countries=params.getAll('country')
  if(countries.length>1||countries.some(raw=>raw.toUpperCase()!==props.filter.country))
    return <p className="notice" role="alert">{zh?'该研究的经济体未能唯一匹配，请重新选择。':'The study economy could not be uniquely matched. Choose it again.'} <a href="?page=research&guide=1">{zh?'核对方案':'Review setup'}</a></p>
  return <Lab {...props} key={props.snapshot.batch_id}/>
}

function History({snapshot,filter,select}:Props){
  const {tr}=useLanguage()
  const [filters,set]=useFields('history',['cutoff','from','to','event','period'])
  const query=new URLSearchParams({...filters,country:filter.country,metric:filter.metric})
  const {data:d,error,loading}=useQuery<HistoryData>('/api/provenance?'+query,queryId(snapshot))
  return <div className="mpLab">
    <section className="labBox" key={filters.cutoff||"latest"}>
      <h2>{tr("Provenance & historical replay")}</h2>
      <p>{tr("A stored vintage records the archive date. Public replay uses confirmed releases only. An ingestion timestamp by itself cannot establish publication.")}</p>
      <form className="labInputs" onSubmit={e=>set({...filters,cutoff:'',...collect(e)})}>
        <label>{tr("Indicator")}<select value={filter.metric} onChange={e=>select({metric:e.target.value as Metric})}><Options/></select></label>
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
