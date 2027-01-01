import { useRef, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { groups, inventory, pack, previewTransfer, restoreTransfer } from './transfer.ts'
import { maxBackupBytes } from './deskModel.ts'

export function LocalTransfer(){
  const {zh}=useLanguage()
  const labels=zh?['比较与研究判断','旧版判断','工作台及提醒','多因素历史','剔除一年对照研究','专题与五年对照','同年就业对照（4.7）']:
    ['Comparison and study judgments','Legacy judgments','Workspace and reminders','Factor history','One-year exclusions','Topics and five-year trials','Same-year jobs (4.7)']
  const [counts,setCounts]=useState<ReturnType<typeof inventory>>([])
  const [chosen,setChosen]=useState<typeof groups>([])
  const [preview,setPreview]=useState<ReturnType<typeof previewTransfer>>()
  const [message,report]=useState('')
  const [busy,setBusy]=useState(false)
  const job=useRef(0)
  const readable=groups.filter((_,i)=>!!counts[i])
  const all=readable.length>0&&readable.every(k=>chosen.includes(k))
  const names=(keys:typeof groups)=>keys.map(k=>labels[groups.indexOf(k)]).join(', ')||'—'
  const invalid=zh?'文件损坏、版本不符、超限或存储不可读。原档未改动。':'Invalid, unsupported or oversized file, or unreadable storage. Originals unchanged.'
  async function inspect(file?:File){
    const ticket=++job.current
    setPreview(undefined);report('')
    if(!file)return
    try{
      if(file.size>maxBackupBytes)throw Error()
      const raw=await file.text()
      if(ticket===job.current)setPreview(previewTransfer(raw))
    }catch{if(ticket===job.current)report(invalid)}
  }
  function download(){
    try{
      const raw=pack(chosen,counts)
      const link=document.createElement('a')
      link.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
      link.download='MacroPulse-local.json'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),30000)
      report(zh?'已请求下载，请核对文件与清单。':'Download requested. Check the file against the inventory.')
    }catch{setCounts(inventory());setChosen([]);report(invalid)}
  }
  return <details className="jUi localTransfer" onToggle={e=>{
    if(e.currentTarget.open)setCounts(inventory())
    else if(!busy){job.current++;setChosen([]);setPreview(undefined);report('')}
  }}>
    <summary>{zh?'本机迁移 · 备份与恢复':'Local transfer · Back up and restore'}</summary>
    <div className="jBackup">
      <p>{zh?'明文文件，仅在本机处理。勾选后含原问、私密解释、证据和复查记录。未选只导出计数。':
        'Plain text, processed locally. Selected records include private words, evidence and review history. Otherwise only counts are exported.'}</p>
      <label className="jCheck"><input type="checkbox" checked={all} disabled={!readable.length}
        onChange={()=>setChosen(all?[]:readable)}/>{zh?'选择所有可读私人记录':'Include all readable private records'}</label>
      {groups.map((k,i)=><label className="jCheck" key={k}><input type="checkbox" checked={chosen.includes(k)} disabled={!counts[i]}
        onChange={()=>setChosen(chosen.includes(k)?chosen.filter(x=>x!==k):[...chosen,k])}/>
        {labels[i]} · {counts[i]===null?(zh?'不可读':'Unreadable'):(chosen.includes(k)?counts[i]:0)+' / '+(counts[i]??0)}</label>)}
      <small>{zh?'已选 / 可读。仅含已落盘记录，不含草稿缓存、原 ZIP 和周稿。16 MiB，最多 10,000 项。':
        'Selected / readable. Persisted records only. Excludes session drafts, ZIPs and weekly notes. 16 MiB, 10,000 items.'}</small>
      {!!counts[6]&&<small>{zh?'切回 4.6 时，请先单独勾选并下载同年就业对照，带回 4.7。另导一份不含它的文件给旧版。':
        'For 4.6, first export same-year jobs alone and keep that file for 4.7. Export the rest separately for the older version.'}</small>}
      <button type="button" onClick={download}>{zh?'导出迁移文件':'Download transfer file'}</button>
      <label>{zh?'预检迁移文件（单项旧文件仍用原入口）':'Preview transfer file (use original controls for standalone backups)'}
        <input type="file" accept=".json,application/json" disabled={busy} onChange={e=>{void inspect(e.target.files?.[0]);e.target.value=''}}/></label>
      {preview&&<div className="transferPreview">
        <small>{zh?'新增 / 重复 / 同 ID 冲突 / 无法识别。只添加新记录。':'New / duplicate / conflicting ID / invalid. Only new records will be added.'}</small>
        {preview.map(s=><p key={s.name}>{names([s.name])} · {[s.added,s.repeated,s.conflicts,s.unrecognized].join(' / ')}</p>)}
        {!preview.length&&<p>{zh?'仅含计数':'Counts only'}</p>}
        <div className="jRow">
          <button type="button" disabled={busy||!preview.some(s=>s.added)} onClick={async()=>{
            setBusy(true)
            const {done,failed}=await restoreTransfer(preview)
            report((zh?'已读回核对 ':'Read back and verified ')+names(done)+
              (failed.length?(zh?'。未完成，请重新预检续导。':' · Incomplete. Preview again to resume. ')+names(failed):''))
            setPreview(undefined);setCounts(inventory());setBusy(false)
          }}>{zh?'仅恢复新增项':'Restore new records only'}</button>
          <button type="button" disabled={busy} onClick={()=>setPreview(undefined)}>{zh?'取消':'Cancel'}</button>
        </div>
      </div>}
      {message&&<p role="status">{message}</p>}
    </div>
  </details>
}
