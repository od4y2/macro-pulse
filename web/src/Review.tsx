import {useState} from 'react'
import {Download, FolderCheck, BookmarkPlus} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {saveResearch, useDesk, type ResearchDraft} from './desk.ts'
import {metrics} from './model.ts'
import './research.css'

const max=32*1024*1024
export const reviewRoute='?page=research&review=1'
type Run={
  sample_id:string,research_run_id:string,pairs:number,exclusions:number,slope:number|null,fit_status:string,
  snapshot:string|null,definition:Record<string,string|number|null|string[]>,windows:number,
}
type Comparison={
  incompatible_fields:string[],pairs?:Record<string,number>,same_sample:boolean,same_run:boolean,
  same_sources:boolean,same_exclusions:boolean,same_snapshot:boolean|null,same_windows:boolean,same_csv:boolean,
}
type Audit={runs:Run[],comparison?:Comparison}
async function check<T>(first:Blob,second?:Blob,report=false):Promise<T>{
  if(!first.size||first.size>max||(second&&(!second.size||second.size>max)))throw Error('size')
  const res=await fetch('/api/review'+(report?'?report=1':''),{method:'POST',cache:'no-store',
    headers:{'Content-Type':'application/octet-stream','X-MacroPulse-Intent':'review','X-MacroPulse-Split':String(first.size)},
    body:second?new Blob([first,second]):first,signal:AbortSignal.timeout(45000)})
  if(!res.ok)throw Error(res.status===422?'invalid':'offline')
  return res.json()
}

function problem(reason:unknown,zh:boolean){
  if(reason instanceof Error&&reason.message==='size')return zh?'每份 ZIP 需非空且不超过 32 MiB。':'Choose non-empty ZIPs up to 32 MiB each.'
  if(reason instanceof Error&&reason.message==='invalid')return zh?'复核未通过。文件损坏、被改写或格式不兼容，请重新选择原始研究 ZIP。':'Verification failed. Select an intact, compatible original research ZIP.'
  return zh?'本机复核服务暂时不可用，请重试。':'The local verifier is unavailable. Please retry.'
}

export function SaveStudy({draft,disabled=false}:{draft:ResearchDraft,disabled?:boolean}){
  const {zh}=useLanguage()
  const [state,set]=useState<'saved'|'session'|'invalid'>()
  return <>
    <button className="secondary" disabled={disabled} onClick={()=>{
      try{set(saveResearch(draft).temporary?'session':'saved')}catch{set('invalid')}
    }}><BookmarkPlus size={16}/>{zh?'保存研究方案':'Save study setup'}</button>
    {state&&!disabled&&<small role="status">{state==='session'?(zh?'仅本次页面会话可用。':'Available in this tab only.'):
      state==='invalid'?(zh?'配置不完整，未保存。':'Incomplete setup. Nothing saved.'):
      (zh?'已保存到我的工作台。请另外保留原始文件。':'Saved to My workspace. Keep the original files separately.')}</small>}
  </>
}

export function ReportDownload({file,run,sample}:{file:File|string,run:string,sample:string}){
  const {zh}=useLanguage()
  const [error,setError]=useState<unknown>(null)
  const [busy,setBusy]=useState(false)
  async function download(){
    setError(null)
    setBusy(true)
    try{
      const raw=typeof file==='string'?new Blob([Uint8Array.from(atob(file),ch=>ch.charCodeAt(0))]):file
      const result=await check<{html:string,run:Run}>(raw,undefined,true)
      if(result.run.research_run_id!==run||result.run.sample_id!==sample)throw Error('invalid')
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob([result.html],{type:'text/html;charset=utf-8'}))
      a.download='MacroPulse-'+run.slice(0,12)+'.html'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),4000)
    }catch(err){setError(err)}finally{setBusy(false)}
  }
  return <>
    <button className="secondary" disabled={busy} onClick={download}><Download size={16}/>{busy?(zh?'核验中…':'Verifying…'):(zh?'核验并下载中文报告':'Verify & download Chinese report')}</button>
    {!!error&&<span role="alert">{problem(error,zh)}</span>}
  </>
}

const names:Record<string,string>={
  x_indicator:'X 指标',y_indicator:'Y 指标',x_transform:'X 变换',y_transform:'Y 变换',
  x_unit:'X 单位',y_unit:'Y 单位',mode:'样本模式',countries:'经济体',frequency:'频率',lag_steps:'滞后期数',
  date_range:'Y 限定区间',vintage_policy:'版本策略',aggregation:'聚合',annual_policy:'年度规则',
  same_sources:'来源',same_exclusions:'排除项',same_windows:'区间',same_csv:'CSV',same_snapshot:'上游版本',
  same_run:'运行',same_sample:'样本',added:'新增',removed:'移除',values_changed:'数值修订',metadata_only:'仅元数据变化',
}

function Differences({value:c}:{value:Comparison}){
  const {zh}=useLanguage()
  const label=(key:string)=>zh?names[key]||key:key.replace(/^same_/,'').replaceAll('_',' ')
  return <section className="labBox">
    <h3>{zh?'从第一份到第二份':'From first to second'}</h3>
    {c.incompatible_fields.length>0&&<p role="alert">{zh?'口径不兼容，停止逐行比较。差异项为 ':'Row comparison stopped due to incompatible definitions of '}{c.incompatible_fields.map(label).join(' · ')}</p>}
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
  const [audit,set]=useState<Audit>()
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState<unknown>(null)
  const [target,pick]=useState('')
  const saved=data.research.filter(s=>s.version?.research_run_id&&s.version?.sample_id)
  const expected=saved.find(s=>s.id===target)?.version
  async function verify(){
    if(!first)return
    setBusy(true)
    setError(null)
    set(undefined)
    try{set(await check<Audit>(first,second))}catch(err){setError(err)}finally{setBusy(false)}
  }
  return <div className="mpLab reviewLab">
    <section className="labBox">
      <h2>{zh?'复核研究包':'Verify research ZIPs'}</h2>
      <p>{zh?'选择原始研究 ZIP。在本机内存中重建样本、回归和清单内的区间，逐字节核对两个 CSV 与清单。每份最多 32 MiB。文件不写入工作台。':'Select the original ZIP. Rebuild the sample, fit and included windows in local memory. Both CSVs and the manifest must match byte for byte. Up to 32 MiB per file. No files are saved.'}</p>
      <p>{zh?'核验只确认包内一致性。来源真实性、另存的第二滞后及 HAC 推断需独立核实。':'This checks internal consistency only. Verify source authenticity, separate second-lag and HAC results independently.'}</p>
      {!!saved.length&&<label>{zh?'与已存计算核对（可选）':'Check against saved run (optional)'}<select value={target} onChange={e=>pick(e.target.value)}>
        <option value="">{zh?'只核验文件':'Files only'}</option>
        {saved.map(s=><option key={s.id} value={s.id}>{s.name} · {s.version?.research_run_id?.slice(0,12)} · {s.savedAt}</option>)}
      </select></label>}
      <div className="labInputs">
        {[setFirst,setSecond].map((update,index)=><label key={index}>
          {index?(zh?'第二份 ZIP（可选）':'Second ZIP (optional)'):(zh?'第一份 ZIP':'First ZIP')}
          <input type="file" accept=".zip" disabled={busy} onChange={e=>{update(e.target.files?.[0]);set(undefined);setError(null)}}/>
        </label>)}
      </div>
      <div className="labActions">
        <button className="labPrimary" disabled={!first||busy} onClick={verify}><FolderCheck size={15}/> {busy?(zh?'核验中…':'Verifying…'):second?(zh?'复核并比较':'Verify & compare'):(zh?'复核原结果':'Verify archive')}</button>
        <a href="?page=research">{zh?'打开研究室':'Open research lab'}</a>
      </div>
      {!!error&&<p role="alert">{problem(error,zh)}</p>}
    </section>
    {audit?.comparison&&<Differences value={audit.comparison}/>}
    {audit?.runs.map((r,index)=><section key={index} className="labBox checkedRun">
      <h3>{zh?'核验通过 · 文件 ':'Verified · File '}{index+1}</h3>
      {expected&&<p role="status">{zh?'与所选记录对照':'Compared with saved reference'} · {['sample_id','research_run_id'].map(k=>
        k+' '+(r[k as keyof Run]===expected[k as keyof typeof expected]?(zh?'一致':'matches'):(zh?'不一致':'differs'))).join(' · ')}</p>}
      <p>{zh?'有效配对':'Pairs'} {r.pairs} · {zh?'排除':'Excluded'} {r.exclusions} · {zh?'区间':'Windows'} {r.windows} · {r.slope===null?(zh?'无法估计斜率':'No slope estimate')+' · '+tr(r.fit_status):tr('OLS slope')+' '+r.slope}</p>
      <code>sample_id · {r.sample_id}</code>
      <code>research_run_id · {r.research_run_id}</code>
      <p>{zh?'上游版本':'Upstream revision'} · {r.snapshot||(zh?'未锁定':'Unpinned')}</p>
      <details><summary>{zh?'核对口径':'Check definitions'}</summary>
        <dl>{Object.entries(r.definition).map(([key,v])=><div key={key}><dt>{zh?names[key]:key.replaceAll('_',' ')}</dt>
          <dd>{Array.isArray(v)?v.join(' · '):tr(typeof v==='string'&&Object.hasOwn(metrics,v)?metrics[v as keyof typeof metrics].label:String(v??'—'))}</dd></div>)}</dl>
      </details>
      <ReportDownload file={(index?second:first)!} run={r.research_run_id} sample={r.sample_id}/>
    </section>)}
  </div>
}
