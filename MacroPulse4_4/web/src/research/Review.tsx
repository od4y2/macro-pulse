import { hosted } from '../shared/runtime.ts'
import { archiveInsights } from '../workspace/insightHistory.ts'
import { lazy, Suspense, useLayoutEffect, useRef, useState } from 'react'
import { Download, FolderCheck, BookmarkPlus } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { saveResearch, useDesk, type ResearchDraft } from '../workspace/desk.ts'
import { findResearch, researchResultKey } from '../workspace/deskModel.ts'
import { metrics } from '../shared/model.ts'
import type { PairView } from './paired/pairReading.ts'
import type { PairEvidence } from './paired/PairEvidence.tsx'
import { researchNumber } from './researchFormat.ts'
import { exportWorkspace } from './exportReceipt.ts'
import './research.css'

const max=32*1024*1024
const PairAudit=lazy(()=>import('./paired/PairEvidence.tsx').then(module=>({default:module.PairAudit})))
export { reviewRoute } from './sourceRoute.tsx'
type Run={
  evidence?:PairEvidence,sources?:string[][],segments?:{name:string,first:number|null,last:number|null,n:number,slope:number|null}[],
  sample_id:string,research_run_id:string,pairs:number,exclusions:number,slope:number|null,fit_status:string,
  snapshot:string|null,code_sha?:string|null,definition:Record<string,string|number|null|string[]>,windows:number,
}
type Comparison={
  incompatible_fields:string[],pairs?:Record<string,number>,same_sample:boolean,same_run:boolean,
  conditions?:string[],changes?:{key:string[],before:number[]|null,after:number[]|null}[],
  same_sources:boolean,same_exclusions:boolean,same_snapshot:boolean|null,same_windows:boolean,same_csv:boolean,
}
type Audit={runs:Run[],comparison?:Comparison}
type Format='pdf'|'html'
const reportQuery={audit:'',pdf:'?report=pdf',html:'?report=1'}

async function requestReview(first:Blob,second?:Blob,format:Format|'audit'='audit',signal?:AbortSignal,view:PairView='all'){
  const timeout=AbortSignal.timeout(45000)
  if(!first.size||first.size>max||(second&&(!second.size||second.size>max)))throw Error('size')
  const res=await fetch('/api/review'+reportQuery[format],{method:'POST',cache:'no-store',redirect:'error',
    headers:{'Content-Type':'application/octet-stream','X-MacroPulse-Intent':'review','X-MacroPulse-Processing':'memory-only','X-MacroPulse-Split':String(first.size),'X-MacroPulse-View':view},
    body:second?new Blob([first,second]):first,signal:signal?AbortSignal.any([signal,timeout]):timeout})
  if(!res.ok){
    if(res.status===422)throw Error('invalid')
    if(res.status===413)throw Error('size')
    if(format==='pdf'&&res.status===503)throw Error('pdf')
    throw Error('offline')
  }
  return res
}

function problem(reason:unknown,zh:boolean){
  if(reason instanceof Error&&reason.message==='size')return zh?'每份 ZIP 需非空且不超过 32 MiB。':'Choose non-empty ZIPs up to 32 MiB each.'
  if(reason instanceof Error&&reason.message==='invalid')return zh?'复核未通过。文件损坏、被改写或格式不兼容，请重新选择原始研究 ZIP。':'Verification failed. Select an intact, compatible original research ZIP.'
  if(reason instanceof Error&&reason.message==='pdf')return zh?'PDF 排版失败，请稍后重试或先下载 HTML。':'PDF rendering failed. Retry later or download HTML.'
  return zh?'复核服务暂时繁忙，请稍后重试。':'The verifier is unavailable. Please retry.'
}

export function SaveStudy({draft:input,disabled=false,insights}:{draft:ResearchDraft,disabled?:boolean,insights?:unknown}){
  const draft=insights?{...input,analysis:archiveInsights({insights})}:input
  const {zh}=useLanguage()
  const {data,temporary}=useDesk()
  const [invalid,setInvalid]=useState('')
  const [tooLarge,setTooLarge]=useState(false)
  const existing=findResearch(data.research,draft)
  const key=researchResultKey(draft)
  return <>
    <button type="button" className="secondary" disabled={disabled||!!existing} onClick={async()=>{
      setInvalid('')
      try{await saveResearch(draft)}catch{setInvalid(key)}
    }}><BookmarkPlus size={16}/>{existing?(temporary?(zh?'本页临时保存':'Saved in this tab'):(zh?'已保存此版本':'Version saved')):(zh?'保存研究方案':'Save study setup')}</button>
    {!disabled&&existing&&temporary&&<>
      <small role="status">{zh?'刷新后会丢失，请先导出工作台。':'Export your workspace before reloading this tab.'}</small>
      <button type="button" className="secondary" onClick={()=>{
        try{exportWorkspace(data);setTooLarge(false)}catch{setTooLarge(true)}
      }}>{zh?'导出工作台':'Export workspace'}</button>
      {tooLarge&&<small role="alert">{zh?'当前工作台过大，无法导出。':'The current workspace is too large to export.'}</small>}
    </>}
    {!disabled&&existing&&!temporary&&<small role="status">{zh?'已保存到我的工作台。请另外保留原始文件。':'Saved to My workspace. Keep the original files separately.'}</small>}
    {!disabled&&!existing&&invalid===key&&<small role="alert">{zh?'保存失败，请检查配置并重试。':'Could not save. Check the setup and try again.'}</small>}
  </>
}

async function verifiedReport(response:Response,format:Format,run:string,sample:string,view:PairView){
  if(format==='html'){
    const result:{html:string,run:Run,view?:PairView}=await response.json()
    if((result.view??'all')!==view||result.run.research_run_id!==run||result.run.sample_id!==sample||
      !result.html.includes(run)||!result.html.includes(sample))throw Error('invalid')
    return new Blob([result.html],{type:'text/html;charset=utf-8'})
  }
  if((response.headers.get('X-MacroPulse-View')??'all')!==view||
    response.headers.get('X-MacroPulse-Run')!==run||response.headers.get('X-MacroPulse-Sample')!==sample)
    throw Error('invalid')
  const pdf=await response.blob()
  if(pdf.type!=='application/pdf'||await pdf.slice(0,5).text()!=='%PDF-'||
    !(await pdf.slice(-32).text()).trimEnd().endsWith('%%EOF'))throw Error('pdf')
  return pdf
}

type ReportFiles={file:File|string,run:string,sample:string,view?:PairView}

function ReportDownload(props:ReportFiles){
  return useReportDownloads(props).formats
}

function RecheckedSample({file,run}:{file:File,run:Run}){
  const {zh}=useLanguage()
  const [view,choose]=useState<PairView>('all')
  const selected=run.evidence?.[view]
  return <>
    {selected?.synthetic&&<strong>{zh?'合成数据练习 · 仅用于演示方法':'Synthetic practice data · For demonstration only'}</strong>}
    <p>{zh?'复核从完整样本开始。ZIP 未记录原网页解读和筛选，以下为当前版本重算结果。':
      'Review starts with the full sample. This version rebuilds the reading from the ZIP, which stores no past text or viewing choices.'}</p>
    {(run.evidence?.marked||run.evidence?.later)&&<label>{zh?'复核和报告中的样本':'Sample for review and reports'}
      <select value={view} onChange={e=>choose(e.target.value as PairView)}>
        <option value="all">{zh?'完整样本':'Full sample'}</option>
        {run.evidence.marked&&<option value="marked">{zh?'仅去掉标记点':'Omit marked pairs'}</option>}
        {run.evidence.later&&<option value="later">{zh?'起点后移五年':'Shift start by five years'}</option>}
      </select>
    </label>}
    {selected&&<details><summary>{zh?'复核图中证据':'Check plotted evidence'} · n = {selected.n} · r = {researchNumber(selected.r,3)}</summary>
      <Suspense fallback={<p role="status">{zh?'正在整理证据…':'Preparing evidence…'}</p>}>
        <PairAudit evidence={selected} sources={run.sources}/>
      </Suspense>
    </details>}
    <div className="labActions">
      <ReportDownload file={file} run={run.research_run_id} sample={run.sample_id} view={view}/>
    </div>
  </>
}

export function RunIds({sample,run}:{sample:string,run:string}){
  const {zh}=useLanguage()
  const [state,copy]=useState<'done'|'manual'>()
  const ids=['sample_id · '+sample,'research_run_id · '+run]
  return <>
    {ids.map(id=><code key={id}>{id}</code>)}
    <button type="button" className="secondary" onClick={async()=>{
      try{await navigator.clipboard.writeText(ids.join('\n'));copy('done')}catch{copy('manual')}
    }}>{zh?'复制两个编号':'Copy both IDs'}</button>
    {state&&<small role="status">{state==='manual'?(zh?'请选中上方编号手动复制。':'Select the IDs above and copy manually.'):
      (zh?'已复制样本和运行编号。':'Sample and run IDs copied.')}</small>}
  </>
}

// Both entry points verify the same run and share a single in-flight request.
export function useReportDownloads({file,run,sample,view='all'}:ReportFiles){
  const {zh}=useLanguage()
  const [error,setError]=useState<unknown>(null)
  const [busy,setBusy]=useState<Format>()
  const [fromHeader,setFromHeader]=useState(false)
  const pending=useRef<AbortController|null>(null)
  // A different study or ZIP must not receive an earlier download.
  useLayoutEffect(()=>{
    setBusy(undefined)
    setError(null)
    return ()=>{pending.current?.abort();pending.current=null}
  },[file,run,sample,view])
  async function download(format:Format,header=false){
    if(pending.current)return
    setFromHeader(header)
    const request=new AbortController()
    pending.current=request
    setBusy(format)
    setError(null)
    try{
      const raw=typeof file==='string'?new Blob([Uint8Array.from(atob(file),ch=>ch.charCodeAt(0))]):file
      const response=await requestReview(raw,undefined,format,request.signal,view)
      const report=await verifiedReport(response,format,run,sample,view)
      if(request.signal.aborted)return
      const a=document.createElement('a')
      a.href=URL.createObjectURL(report)
      a.download='MacroPulse-'+run.slice(0,12)+(view==='all'?'':'-'+view)+'.'+format
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),4000)
    }catch(err){
      if(!request.signal.aborted)setError(err)
    }finally{
      if(pending.current===request){pending.current=null;setBusy(undefined)}
    }
  }
  const failure=!!error&&<span role="alert">{problem(error,zh)}</span>
  const primary=<>
    <button type="button" className="getReport" disabled={!!busy} onClick={()=>download('pdf',true)}>
      <Download size={15}/>{busy==='pdf'?(zh?'正在生成 PDF…':'Preparing PDF…'):(zh?'下载 PDF 报告':'Download PDF (ZH)')}
    </button>
    {fromHeader&&failure}
  </>
  const formats=<>
    {(['pdf','html'] as const).map(format=>{
      const name=format.toUpperCase()
      return <button key={format} type="button" className="secondary" disabled={!!busy}
        onClick={()=>download(format)}><Download size={16}/>
        {busy===format?(zh?'正在核验并生成 '+name+'…':'Preparing '+name+'…'):
          (zh?'核验并下载中文报告（'+name+'）':'Verify & download Chinese report ('+name+')')}
      </button>
    })}
    {!fromHeader&&failure}
  </>
  return {primary,formats}
}

const names:Record<string,string>={
  x_indicator:'X 指标',y_indicator:'Y 指标',x_transform:'X 变换',y_transform:'Y 变换',
  x_unit:'X 单位',y_unit:'Y 单位',mode:'样本模式',countries:'经济体',frequency:'频率',lag_steps:'滞后期数',
  date_range:'Y 限定区间',vintage_policy:'版本策略',aggregation:'聚合',annual_policy:'年度规则',
  y_country_iso3:'Y 经济体',same_sources:'来源',same_exclusions:'排除项',same_windows:'区间',same_csv:'CSV',same_snapshot:'上游版本',
  same_run:'运行',same_sample:'样本',added:'新增',removed:'移除',values_changed:'数值修订',metadata_only:'仅元数据变化',
}

function Differences({value:c}:{value:Comparison}){
  const {zh}=useLanguage()
  const [limit,more]=useState(25)
  const label=(key:string)=>zh?names[key]||key:key.replace(/^same_/,'').replaceAll('_',' ')
  const counts=c.pairs
  const changed=counts&&counts.added+counts.removed+counts.values_changed
  const conditions=c.conditions?.map(label).join(' · ')
  return <section className="labBox">
    <h3>{zh?'从第一份到第二份':'From first to second'}</h3>
    {conditions&&<p>{zh?'筛选条件变化':'Changed filters'} · {conditions}</p>}
    {c.incompatible_fields.length>0&&<p role="alert">{zh?'口径不兼容，停止逐行比较。差异项为 ':'Row comparison stopped due to incompatible definitions of '}{c.incompatible_fields.map(label).join(' · ')}</p>}
    {counts&&<p className="diffReading">
      {changed?(zh?'有 '+changed+' 组配对新增、移除或数值变化。':'Added, removed or revised pairs: '+changed+'. '):
        (zh?'两份的配对日期与数值相同。':'Paired dates and values are unchanged. ')}
      {c.same_snapshot===false&&(zh?'上游版本不同。':'Upstream revisions differ. ')}
      {!c.same_windows&&(zh?'分段设置不同。':'Window settings differ. ')}
      {!c.same_sources&&(zh?'来源记录不同。':'Source records differ. ')}
      {counts.metadata_only>0&&(zh?counts.metadata_only+' 组仅元数据变化。':counts.metadata_only+' metadata-only changes.')}
    </p>}
    {!!c.changes?.length&&<details>
      <summary>{zh?'查看配对差异':'Inspect changed pairs'} · {c.changes.length}</summary>
      <div className="labTable" tabIndex={0}>
        <table><thead><tr><th>{zh?'经济体':'Economy'}</th><th>X / Y {zh?'期间':'dates'}</th>
          <th>{zh?'第一份':'First'} X / Y</th><th>{zh?'第二份':'Second'} X / Y</th><th>{zh?'变动':'Change'}</th></tr></thead>
          <tbody>{c.changes.slice(0,limit).map(({key:[iso,x,y],before,after})=>
            <tr key={[iso,x,y].join('/')}>
              <th>{iso}</th><td>{x} / {y}</td><td>{before?.join(' / ')??'—'}</td><td>{after?.join(' / ')??'—'}</td>
              <td>{label(!before?'added':!after?'removed':before.join()===after.join()?'metadata_only':'values_changed')}</td>
            </tr>)}</tbody>
        </table>
      </div>
      {c.changes.length>limit&&<button className="secondary" type="button" onClick={()=>more(limit+25)}>{zh?'显示更多':'Show more'}</button>}
    </details>}
    <dl>{Object.entries(c).filter(([key])=>key.startsWith('same_')).map(([key,v])=>
      <div key={key}><dt>{label(key)}</dt><dd>{v===null?(zh?'未知':'Unknown'):v?(zh?'一致':'Same'):(zh?'不同':'Different')}</dd></div>)}</dl>
    {c.pairs&&<div className="labStats">{Object.entries(c.pairs).map(([key,n])=><div key={key}>{label(key)}<strong>{n}</strong></div>)}</div>}
  </section>
}

export function Review(){
  const {zh,tr}=useLanguage()
  const {data}=useDesk()
  const [first,setFirst]=useState<File>()
  const [second,setSecond]=useState<File>()
  const [verified,set]=useState<{audit:Audit,first:File,second?:File}>()
  const audit=verified&&first===verified.first&&second===verified.second?verified.audit:undefined
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState<unknown>(null)
  const [target,pick]=useState('')
  const saved=data.research.filter(s=>s.version?.research_run_id&&s.version?.sample_id)
  const expected=saved.find(s=>s.id===target)?.version
  async function verify(){
    if(!first)return
    setBusy(true)
    setError(null)
    try{
      const response=await requestReview(first,second)
      set({audit:await response.json(),first,second})
    }catch(err){setError(err)}finally{setBusy(false)}
  }
  return <div className="mpLab reviewLab">
    <section className="labBox" id="review-report" tabIndex={-1}>
      <h2>{zh?'复核研究包':'Verify research ZIPs'}</h2>
      <p>{zh?'导入并复核 ZIP 后可下载 PDF 或 HTML。还没有 ZIP？打开研究室运行配对研究，在「保存与报告」里选择格式。':'Verify a ZIP to download a PDF or HTML report. Without a ZIP, run a paired study in the research lab and choose a format under Save and report.'}</p>
      {hosted?
        <p>{zh?'点复核或下载报告时，原始 ZIP 会发送至本站服务器，在内存中重建样本、回归和分段，逐字节核对 CSV 与清单。每份最多 32 MiB。不保存、不发给 AI，请勿上传敏感资料。':'Verify and report downloads send the original ZIP to this server for in-memory reconstruction of the sample, fit and windows. Both CSVs and the manifest must match byte for byte. Up to 32 MiB each. No storage or AI use. Avoid sensitive data.'}</p>:
        <p>{zh?'选择原始研究 ZIP。在本机内存中重建样本、回归和清单内的区间，逐字节核对两个 CSV 与清单。每份最多 32 MiB。文件不写入工作台。':'Select the original ZIP. Rebuild the sample, fit and included windows in local memory. Both CSVs and the manifest must match byte for byte. Up to 32 MiB per file. No files are saved.'}</p>}
      <p>{zh?'核验只确认包内一致性。来源真实性、另存的第二滞后及 HAC 推断需独立核实。':'This checks internal consistency only. Verify source authenticity, separate second-lag and HAC results independently.'}</p>
      {!!saved.length&&<label>{zh?'与已存计算核对（可选）':'Check against saved run (optional)'}<select value={target} onChange={e=>pick(e.target.value)}>
        <option value="">{zh?'只核验文件':'Files only'}</option>
        {saved.map(s=><option key={s.id} value={s.id}>{s.name} · {s.version?.research_run_id?.slice(0,12)} · {s.savedAt}</option>)}
      </select></label>}
      <div className="labInputs">
        {[setFirst,setSecond].map((update,index)=><label key={index}>
          {index?(zh?'第二份 ZIP（可选）':'Second ZIP (optional)'):(zh?'第一份 ZIP':'First ZIP')}
          <input type="file" accept=".zip" disabled={busy} onChange={e=>{update(e.target.files?.[0]);setError(null)}}/>
          {audit&&<small>{(index?second:first)?.name}</small>}
        </label>)}
      </div>
      <div className="labActions">
        <button className="labPrimary" disabled={!first||busy} onClick={verify}><FolderCheck size={15}/> {busy?(zh?'核验中…':'Verifying…'):second?(zh?'复核并比较':'Verify & compare'):(zh?'复核原结果':'Verify archive')}</button>
        <a href="?page=research">{zh?'打开研究室':'Open research lab'}</a>
      </div>
      {!!error&&<p role="alert">{problem(error,zh)}</p>}
      {verified&&!audit&&<details className="lastAudit">
        <summary>{zh?'上次通过的核验结果':'Previous successful verification'}</summary>
        {verified.audit.runs.map((r,i)=><p key={i}>{(i?verified.second:verified.first)?.name} · {r.pairs}{zh?' 组配对':' pairs'}
          <code>{r.sample_id}</code></p>)}
        <button className="secondary" disabled={busy} onClick={()=>{
          setFirst(verified.first)
          setSecond(verified.second)
          setError(null)
          document.querySelectorAll<HTMLInputElement>('.reviewLab input[type=file]').forEach(input=>{input.value=''})
        }}>{zh?'恢复上次核验结果':'Restore verified results'}</button>
      </details>}
    </section>
    {audit?.comparison&&<Differences value={audit.comparison}/>}
    {audit?.runs.map((r,index)=><section key={index} className="labBox checkedRun">
      <h3>{zh?'核验通过 · 文件 ':'Verified · File '}{index+1}</h3>
      {expected&&<p role="status">{zh?'与所选记录对照':'Compared with saved reference'} · {['sample_id','research_run_id'].map(k=>
        k+' '+(r[k as keyof Run]===expected[k as keyof typeof expected]?(zh?'一致':'matches'):(zh?'不一致':'differs'))).join(' · ')}</p>}
      <p>{zh?'有效配对':'Pairs'} {r.pairs} · {zh?'排除':'Excluded'} {r.exclusions} · {zh?'区间':'Windows'} {r.windows} · {r.pairs<3?(zh?'少于 3 组配对，仅展示观测值。':'Fewer than three pairs. Observations only.'):r.slope===null?(zh?'指标缺少变化，无法解读斜率。':'Insufficient variation for a slope.'):tr('OLS slope')+' '+researchNumber(r.slope)}</p>
      <details><summary>{zh?'核对与复制完整编号':'Check and copy full IDs'}</summary>
        <RunIds key={r.research_run_id} sample={r.sample_id} run={r.research_run_id}/>
      </details>
      <p>{zh?'上游版本':'Upstream revision'} · {r.snapshot||(zh?'未锁定':'Unpinned')}</p>
      <p>{zh?'归档代码版本':'Archived code revision'} · {r.code_sha||(zh?'未锁定':'Unpinned')}</p>
      <details><summary>{zh?'核对口径':'Check definitions'}</summary>
        <dl>{Object.entries(r.definition).map(([key,v])=><div key={key}><dt>{zh?names[key]:key.replaceAll('_',' ')}</dt>
          <dd>{Array.isArray(v)?v.join(' · '):tr(typeof v==='string'&&Object.hasOwn(metrics,v)?metrics[v as keyof typeof metrics].label:String(v??'—'))}</dd></div>)}</dl>
        {r.segments?.map((s,i)=><p key={i}>{s.name} · {s.first??'—'}–{s.last??'—'} · n = {s.n} · {tr('OLS slope')} {researchNumber(s.slope)}</p>)}
      </details>
      <RecheckedSample key={r.research_run_id} file={(index?second:first)!} run={r}/>
    </section>)}
  </div>
}
