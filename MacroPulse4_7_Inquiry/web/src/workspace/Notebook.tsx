import { bilingual } from '../shared/bilingual.ts'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { activate, freeze, planKey, reopen, validSample, version, type Saved, type Sample, type Entry } from './notebookArchive.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { useLanguage } from '../shared/Language.tsx'
import { initialTask, analyze, defaultPlan, validWindow, interpret, eligible, review, type Note, type Task } from './notebookModel.ts'
import './notebook.css'

type Props=Sample&{expanded?:boolean,context?:string,edit?:()=>void}
const number=(v:number|null)=>researchNumber(v,4)
const read=(p:Sample['rows'][number])=>p.y_period+' · '+p.x_value+' / '+p.y_value

function Report({note}:{note:Note}){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const [audit,setAudit]=useState<Awaited<ReturnType<typeof interpret>>>()
  const [open,toggle]=useState(false)
  useEffect(()=>{
    let active=true
    interpret(note).then(result=>{if(active)setAudit(result)})
    return ()=>{active=false}
  },[note])
  const {full,left,right,verdict}=note
  const first=full.rows[0],last=full.rows.at(-1)!
  const direction={
    missing:t('不足三组或变异不足','Too few pairs or insufficient variation'),
    small:t('不足五组，不判方向','Under five pairs, no direction assigned'),
    near:t('线性相关接近零','Near-zero correlation'),
    positive:t('正相关','Positive correlation'),negative:t('负相关','Negative correlation')
  }
  const interpretation={
    aligned:{
      check:t('若换分界期后两段变号，稳定关系的判断就不再成立。','Opposite signs after moving the split would undermine a stable relationship.'),
      explanation:t('两段方向一致，仍需换分界期核对。','The signs agree. Check another split for sensitivity.'),
    },
    reversed:{
      check:t('若移动分界期后反转消失，先核对边界年份，不能认定结构变化。','If another split removes the reversal, inspect boundary dates before inferring a structural change.'),
      explanation:t('两段相关方向相反，全期系数会掩盖这种差异。','The sign reverses across segments. The pooled coefficient hides this difference.'),
    },
    unclear:{
      check:t('两段各需至少五组、有变异且 |r| ≥ 0.1，才比较方向。','Compare signs only with variation, at least five pairs and |r| ≥ 0.1 on each side.'),
      explanation:t('至少一段不足五组、变异不足或相关接近零，无法判断方向是否一致。','One segment has fewer than five pairs, little variation or near-zero correlation. Direction is inconclusive.'),
    },
  }[verdict]
  return <article>
    {note.revision&&<p><strong>{t('合成修订','Synthetic revision')}</strong> · {last.y_period} Y {note.original} → {last.y_value}</p>}
    <p className="noteThesis"><strong>[2] {direction[full.direction]}</strong> · n = {full.rows.length} · r = {number(full.r)}<br/>
      {interpretation.check}</p>
    <p><strong>[1] {t('观测 · 首末期','Observed endpoints')}</strong><br/>{read(first)}
      {full.rows.length>1&&<> → {read(last)}<br/>{t('首末差（百分数相减为百分点）','Net change (rates in percentage points)')} · ΔX {number(last.x_value-first.x_value)} / ΔY {number(last.y_value-first.y_value)}</>}</p>
    {[full,left,right].map((s,i)=>s.rows.length>0&&<p key={i}>
      <strong>[{i+2}] {(zh?['全期','前段','后段']:['Full','Earlier','Later'])[i]}</strong> · {s.rows[0].y_period} – {s.rows.at(-1)!.y_period}
      <br/>n = {s.rows.length} · r = {number(s.r)} · {direction[s.direction]}
      {s.opposite?<><br/>{t('最大反向贡献','Largest opposing contribution')} · {read(s.opposite.row)}</>:
        s.opposite===undefined&&<><br/>{t('没有反向贡献','No opposing contribution')}</>}
    </p>)}
    <p>{audit!=='verified'&&<strong>{audit==='invalid'? t('回复异常','Invalid reply'):audit==='unavailable'?t('超时或离线','Timeout or unavailable'):t('本地模板','Local template')} · </strong>}
      {left.rows.length?'[3–4]':'[4]'} {interpretation.explanation} {t('这是描述性比较。共同冲击可能同时影响两项，相关无法证明因果。','Descriptive comparison only. A shared shock could affect both series. Correlation does not establish causation.')}</p>
    <button type="button" aria-expanded={open} onClick={()=>toggle(!open)}>{t('核对原值与公式','Inspect values and formula')}</button>
    {open&&<section>
      <p>[1] X / Y · {t('仅用同期配对，缺期不补。','Matched dates only. Gaps remain missing.')}</p>
      <p>[2–4] {t('各段分别去均值，按与 r 异号的最大绝对乘积找反例。','Center within each period. The largest absolute product opposing r identifies the counterexample.')}
        <br/>x = X − X̄ · y = Y − Ȳ<br/>r = Σ(xy) / √(Σx² × Σy²)</p>
      <pre>{full.rows.map((p,i)=>(i<left.rows.length?'[3] ':'[4] ')+read(p)).join('\n')}</pre>
    </section>}
  </article>
}

type ReviewProps={task:Task,applied:Note,batch:string,rows:Sample['rows'],onChange:(task:Task)=>void}

// Review limits and saved reports belong to the confirmed plan. Changing modes
// must leave both the task and the unconfirmed window in the parent notebook.
function ReviewTask({task,applied,batch,rows,onChange}:ReviewProps){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const ready=task.status==='ready',cancelled=task.status==='cancelled'
  const revised=task.reports.find(r=>r.note.revision)?.note
  const revisedR=revised?.full.r
  const configure=(patch:Partial<Task>)=>onChange({...task,...patch})
  return <>
    <p>{t('仅手动复查。合成修订在区间末期将 Y 增加 0.1 个原单位。各方案分别计次。','Manual only. Synthetic replay adds 0.1 axis units to the final Y. Limits apply per plan.')}</p>
    <fieldset disabled={!ready||!!task.reports.length}>
      <legend>{t('首次复查后锁定条件','Settings lock after first review')}</legend>
      <label>{t('数据源','Source')}<select value={task.source} onChange={e=>configure({source:e.target.value as Task['source'],trigger:'any'})}>
        <option value="both">{t('图表与合成副本','Chart and synthetic copy')}</option>
        <option value="base">{t('仅图表','Chart only')}</option>
        <option value="synthetic">{t('仅合成副本','Synthetic only')}</option>
      </select></label>
      <label>{t('触发条件','Trigger')}<select value={task.trigger} onChange={e=>configure({trigger:e.target.value as Task['trigger']})}>
        <option value="any">{t('任一新版本','Any new version')}</option>
        <option value="revision" disabled={task.source==='base'}>{t('仅修订','Revisions only')}</option>
      </select></label>
      <label>{t('频率','Frequency')}<select value={task.cadence} onChange={e=>configure({cadence:e.target.value as Task['cadence']})}>
        <option value="perVersion">{t('每版一次','Once per version')}</option><option value="once">{t('仅一次','Once only')}</option>
      </select></label>
      <label>{t('报告上限','Report limit')}<select value={task.quota} onChange={e=>configure({quota:+e.target.value})}><option>1</option><option>2</option></select></label>
    </fieldset>
    <div>
      <button type="button" disabled={cancelled} onClick={()=>configure({status:ready?'paused':'ready'})}>{ready?t('暂停','Pause'):t('继续','Resume')}</button>
      <button type="button" disabled={cancelled} onClick={()=>configure({status:'cancelled'})}>{t('取消任务','Cancel')}</button>
    </div>
    <div>{[false,true].map(revision=>{
      const id=version(batch,applied,revision)
      return <button type="button" key={id} disabled={!eligible(task,id,revision)}
        onClick={()=>onChange(review(task,id,applied,rows,revision))}>
        {revision?t('回放合成修订','Replay synthetic revision'):t('复查当前版','Review current')}</button>
    })}</div>
    <div role="status">{task.reports.length}/{task.quota} · {zh?{paused:'暂停',ready:'就绪',cancelled:'已取消'}[task.status]:task.status}</div>
    {revised&&<p className="noteThesis">
      {t('原版 → 合成修订','Original → Synthetic')}<br/>
      [1] Y {revised.original} → {revised.full.rows.at(-1)!.y_value}<br/>
      [2] r {number(applied.full.r)} → {number(revised.full.r)}
      {applied.full.r!=null&&revisedR!=null&&<> · Δr {number(revisedR-applied.full.r)}</>}<br/>
      [3–4] {applied.verdict===revised.verdict?t('分段判断未变','Segment verdict unchanged'):t('分段判断已变，请核对新旧报告','Segment verdict changed. Compare reports.')}
    </p>}
    {task.reports.map(({id,note},i)=><details key={id}>
      <summary>v{i+1} · {note.revision?t('合成修订','Synthetic revision'):t('原版','Original')} · r = {number(note.full.r)}</summary>
      <small>{id}</small><Report note={note}/>
    </details>)}
  </>
}

function Notes({rows:live,batch:batchId,title:caption,sources:refs,edit,context}:Props){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const storageKey='mp4.notebook.1.'+(context??caption)
  const [loaded,load]=useState<Saved>()
  const {rows,batch,title,sources}=loaded??{rows:live,batch:batchId,title:caption,sources:refs}
  const [mode,set]=useState('Analyst')
  const [chart,setChart]=useState(()=>analyze(rows,defaultPlan(rows.length)))
  const [entries,change]=useState<Entry[]>([{note:chart,task:initialTask,memo:''}])
  const [draft,update]=useState(chart.plan)
  const [archives,list]=useState<Saved[]>([])
  const [message,status]=useState('')
  const [unsaved,mark]=useState(false)
  const [pending,request]=useState<{trigger:HTMLButtonElement,saved?:Saved}>()
  const heading=useRef<HTMLElement>(null)
  const cancel=useRef<HTMLButtonElement>(null)
  useLayoutEffect(()=>{if(pending)cancel.current?.focus()},[pending])
  const {note:applied,task,memo}=entries[0]
  const valid=validWindow(draft,rows.length)
  const dirty=planKey(applied.plan)!==planKey(draft)
  function apply(plan:Note['plan']){
    request(undefined)
    status('')
    change(activate(entries,rows,plan))
    update(plan)
    mark(true)
  }
  function write(patch:Partial<Entry>){
    request(undefined)
    change([{...entries[0],...patch},...entries.slice(1)])
    mark(true)
    status('')
  }
  function archive(save:boolean){
    request(undefined)
    try{
      const versions:Saved[]=JSON.parse(localStorage.getItem(storageKey)??'[]')
      if(!Array.isArray(versions))throw Error()
      if(save){
        const next=freeze({batch,title,sources,rows},entries,mode)
        const same=versions[0]?.fingerprint===next.fingerprint
        if(!same)localStorage.setItem(storageKey,JSON.stringify([next,...versions]))
        list([])
        mark(false)
        const count=versions.length+(same?0:1)
        status(zh?'本机已保存 · '+count+' 版':'Saved locally · v'+count)
      }else{
        list(versions)
        status(versions.length?'':t('这组指标尚无本机笔记。','No local notes for this pair.'))
      }
    }catch{status(t('存储不可用，原记录未改。请保存 JSON。','Storage unavailable. Existing records unchanged. Save JSON.'))}
  }
  function switchTo(trigger:HTMLButtonElement,saved?:Saved){
    if(unsaved||dirty)request({trigger,saved})
    else restore(saved)
  }
  function restore(saved?:Saved){
    request(undefined)
    try{
      const points=saved?.rows??live
      const original=analyze(points,defaultPlan(points.length))
      const journal=saved?reopen(saved):[{note:original,task:initialTask,memo:''}]
      load(saved)
      setChart(original)
      change(journal)
      set(saved?.mode??'Analyst')
      update(journal[0].note.plan)
      mark(false)
      status('')
      list([])
      heading.current?.focus()
    }catch{status(t('副本无效，保留当前笔记。','Invalid copy. Current notes retained.'))}
  }
  function cancelSwitch(){
    request(undefined)
    pending?.trigger.focus()
  }
  const check=pending&&<div className="noteSwitch" role="group" aria-label={t('切换笔记','Switch notes')}
    onKeyDown={event=>{
      if(event.key==='Escape'){event.preventDefault();event.stopPropagation();cancelSwitch()}
    }}>
    <p role="alert">{t('放弃未保存的修改，切换笔记？','Discard unsaved edits and switch notes?')} {pending.trigger.textContent}</p>
    <button type="button" ref={cancel} onClick={cancelSwitch}>{t('取消','Cancel')}</button>
    <button type="button" onClick={()=>restore(pending.saved)}>{t('放弃修改并切换','Discard edits and switch')}</button>
  </div>
  function download(){
    const pack={schema:'MacroPulse notes v1',mode,title,batch,sources,chart,applied,task,memo,
      method:'Matched pairs only. Pearson r after centering per segment. Zero-based start, split and end. Simulated revision adds 0.1 to the final Y.'}
    const href=URL.createObjectURL(new Blob([JSON.stringify(pack,null,2)],{type:'application/json'}))
    const a=document.createElement('a')
    a.href=href
    a.download='MacroPulse-'+mode+'-'+batch.slice(0,12)+'.json'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(href),60000)
  }
  return <>
    {loaded&&<p className="noteThesis">{t('本机副本 · 使用保存时的样本','Local copy · Frozen sample')} · {new Date(loaded.time).toLocaleString()}
      <br/><button type="button" onClick={e=>switchTo(e.currentTarget)}>{t('返回当前图表样本','Return to live chart sample')}</button></p>}
    {!pending?.saved&&check}
    <strong tabIndex={-1} ref={heading}>{title}</strong>
    <small>{t('数据版本','Data version')} · {batch}</small>
    {[0,1].map(i=><small key={i}>{i?'Y':'X'} · {sources?.[i]?.join(' / ')||t('来源未提供','Source unavailable')}</small>)}
    <div className="noteModes">{['Analyst','Researcher','Agent'].map(m=><button type="button" key={m} aria-pressed={mode===m} onClick={()=>{request(undefined);set(m)}}>{m}</button>)}</div>
    <p role="status">{dirty?t('草稿未应用，沿用已确认区间','Draft unapplied. Using confirmed window'):t('已应用区间','Applied window')} · {applied.full.rows[0].y_period} – {applied.full.rows.at(-1)!.y_period}
      <br/>{t('后段首期','Later period starts')} · {applied.right.rows[0].y_period} · n = {applied.full.rows.length}</p>
    {mode==='Researcher'&&<>
      <p>{t('按已载入的同期样本分段比较皮尔逊相关系数。仅在笔记中重算，原图不变。','Compare Pearson correlations across matched periods. The chart stays unchanged.')}</p>
      <div>{(['start','split','end'] as const).map((field,i)=><label key={field}>
        {(zh?['起始期','后段首期','截止期']:['Start','Later period starts','End'])[i]}
        <select value={draft[field]} onChange={e=>{request(undefined);update({...draft,[field]:+e.target.value})}}>
          {rows.map((p,j)=><option key={j} value={j}>{p.y_period}</option>)}
        </select></label>)}
      </div>
      {!valid&&<p role="alert">{t('后段首期应晚于起始期，且不超过截止期。','Split after the start and no later than the end.')}</p>}
      <div><button type="button" disabled={!valid} onClick={()=>apply(draft)}>{t('确认并分段复算','Confirm and recalculate')}</button>
        {edit&&!loaded&&<button type="button" onClick={edit}>{t('编辑时段并确认重算','Edit dates and confirm rerun')}</button>}</div>
    </>}
    {mode==='Agent'?<ReviewTask task={task} applied={applied} batch={batch} rows={rows} onChange={task=>write({task})}/>:
      <Report key={planKey(applied.plan)} note={applied}/>}
    {entries.length>1&&<label>{t('切换已确认方案','Confirmed plans')}
      <select value="0" onChange={e=>apply(entries[+e.target.value].note.plan)}>
        {entries.map(({note},i)=><option key={planKey(note.plan)} value={i}>
          {note.full.rows[0].y_period} – {note.full.rows.at(-1)!.y_period} · {note.right.rows[0].y_period}
        </option>)}
      </select></label>}
    <label>{t('我的判断与复查条件','My interpretation and checks')}
      <textarea rows={3} value={memo} onChange={e=>write({memo:e.target.value})}/>
    </label>
    <small>{t('本机保存全部已确认方案、样本和任务。JSON 仅含当前方案及判断。','Local copies include all confirmed plans, samples and tasks. JSON includes the current plan and note.')}</small>
    <div>
      <button type="button" onClick={()=>archive(true)}>{t('保存本机笔记','Save notes locally')}</button>
      <button type="button" onClick={()=>archive(false)}>{t('重开本机笔记','Reopen local notes')}</button>
      <button type="button" onClick={download}>{t('保存笔记与样本 JSON','Save notes and sample JSON')}</button>
    </div>
    {message&&<p role="status">{message}</p>}
    {archives.length>0&&<div>{archives.map((record,i)=><button key={i} type="button" onClick={e=>record?switchTo(e.currentTarget,record):status(t('副本无效','Invalid copy'))}>
      v{archives.length-i} · {new Date(record?.time).toLocaleString()}
    </button>)}</div>}
    {pending?.saved&&check}
  </>
}

export function Notebook(props:Props){
  const {zh}=useLanguage()
  const [started,start]=useState(!!props.expanded)
  const rows=[...props.rows].sort((a,b)=>a.y_period.localeCompare(b.y_period))
  const valid=props.batch&&validSample(rows)
  const key=started&&JSON.stringify([props.context??props.title,props.batch,rows[0]?.country_iso3,rows.map(p=>[p.y_period,p.x_value,p.y_value])])
  return <details className="mpNotes notebook" open={props.expanded} onToggle={e=>{if(e.currentTarget.open)start(true)}}>
    <summary>{zh?'研究笔记 · 离线':'Research notes · Offline'}
      {!valid&&<small>{zh?'需要同频、同期、每期唯一的有效配对和版本。':'Provide unique, matched observations of the same frequency and a data version.'}</small>}
    </summary>
    {started&&valid&&<Notes key={key||undefined} {...props} rows={rows}/>}
  </details>
}
