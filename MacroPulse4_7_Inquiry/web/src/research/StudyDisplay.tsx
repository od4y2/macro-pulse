import { Loading, type LoadingKind } from '../shared/Loading.tsx'
import { recordZipExport } from './exportReceipt.ts'
import { useLanguage } from '../shared/Language.tsx'
import { useState, type FormEvent } from 'react'
import { Download } from 'lucide-react'
import { researchCell } from './researchFormat.ts'
import { type Settings, type Row, type Audit } from './researchTypes.ts'

export function format(n:unknown) {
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
export function Files({items,run}:{items:Settings,run?:string}){
  const {tr}=useLanguage()
  return <div className="labActions">{Object.entries(items).map(([name,value])=>
    <button className="secondary" key={name} onClick={()=>{
      save(name,value)
      if(name==='research.zip'&&run)recordZipExport(run)
    }}><Download size={14}/>{tr(name)}</button>)}</div>
}
type GridProps={rows:Row[],label:string,statistics?:boolean}
export function Grid({rows,label,statistics}:GridProps){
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
export function Records({rows,label,statistics}:GridProps){
  const {tr}=useLanguage()
  const [open,toggle]=useState(false)
  return <details onToggle={e=>toggle(e.currentTarget.open)}><summary>{tr(label)} · {rows.length}</summary>
    {open && <Grid rows={rows} label={label} statistics={statistics}/>}</details>
}
export function Summary({values}:{values:Row}){
  const {tr}=useLanguage()
  return <div className="labStats">{Object.entries(values).map(([key,v])=>
    <div key={key}><small>{tr(key)}</small><strong>{researchCell(key,v)}</strong></div>)}</div>
}
export function Status({loading,error,kind='study'}:{loading:boolean,error:string,kind?:LoadingKind}){
  const {tr}=useLanguage()
  return error?<p role="status">{tr(error)}</p>:loading?<Loading kind={kind} label={tr('Preparing records…')}/>:null
}

export function SourceAudit({data}:{data:Audit}){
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

export function saveProjection(view:string,content:string){
  save('exploratory-'+view+'.csv',content)
}

export function collect(event:FormEvent<HTMLFormElement>) {
  event.preventDefault()
  const result:Settings={}
  new FormData(event.currentTarget).forEach((value,name)=>{
    if(value)result[name]=result[name]?result[name]+','+value:String(value)
  })
  return result
}
