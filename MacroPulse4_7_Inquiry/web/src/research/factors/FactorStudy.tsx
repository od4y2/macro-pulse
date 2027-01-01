import { Loading } from '../../shared/Loading.tsx'
import { bilingual } from '../../shared/bilingual.ts'
import { navigate } from '../../app/workspaceRoutes.ts'
import { factorLink } from '../studyLinks.ts'
import { FactorExtension } from './FactorExtension.tsx'
import { useFactorHistory } from './factorState.ts'
import { factorReviewHref } from './factorRecheck.ts'
import { download } from '../studyDownload.ts'
import { recordExport } from '../exportReceipt.ts'
import { useLayoutEffect, useState } from 'react'
import { ArrowUpRight, Download, RefreshCw } from 'lucide-react'
import { useLanguage } from '../../shared/Language.tsx'
import { useQuery } from '../../shared/api.ts'
import { queryId, type Snapshot } from '../../shared/model.ts'
import { Country } from '../StudyFields.tsx'
import { FactorResults, type Run } from './FactorResults.tsx'
import { WeeklyReview } from '../../workspace/WeeklyReview.tsx'
import { weeklyHref } from '../../workspace/weekly.ts'
import { JournalLink } from '../../workspace/JournalLink.tsx'
import { InsightReading, InsightChanges } from '../../workspace/InsightReview.tsx'
import { archiveInsights } from '../../workspace/insightHistory.ts'
import {
    compareRuns, confirm, follow, savedAnalysis, getHistory, latestConfirmed, privateBackup, previewPrivate,
    type FactorHistory, type FactorRun, type FactorVersion
} from './factorHistory.ts'
import './factorStudy.css'

const title=(zh:boolean)=>zh?'经济增长，就业机会也增加了吗？':'When output grows, do jobs follow?'
export function FactorShelf({records}:{records:FactorHistory[]}){
  const {zh}=useLanguage()
  return <>{records.map(record=>{
    const {original,id,reviews}=record
    const latest=latestConfirmed(record).run
    return <article key={id} className="deskItem">
    <h3>{title(zh)}</h3>
    <p>{original.run.country} · {original.run.start}–{latest.end} · {zh?'复核':'Reviews'} {reviews.filter(v=>!v.note?.draft).length}</p>
    <div className="deskActions">
      <a className="deskPrimary" href={weeklyHref(original.run)+'&archive=1'}>{zh?'按原期复查':'Review original'}<ArrowUpRight size={14}/></a>
      <a className="deskLink" href={factorReviewHref(record)}>{zh?'核对修订与可追加年份':'Check revisions and complete years'}</a>
    </div>
  </article>})}</>
}

export function FactorBackup(){
  const {zh}=useLanguage()
  const [feedback,say]=useState('')
  const [preview,setPreview]=useState<ReturnType<typeof previewPrivate>>()
  const [busy,lock]=useState(false)
  const failed=zh?'无法读写或本机记录有变化，请重新预检。原记录保留。':'Storage or version conflict. Original records retained. Preview again.'
  return <div className="factorBackup">
    <button type="button" className="factorPrivate deskButton" onClick={()=>{
      try{download('private-factor-history',privateBackup());recordExport('factors')}catch{say(failed)}
    }}><Download size={15}/>{zh?'私有备份 · 含多因素判断原话':'Private backup · Includes personal notes'}</button>
    <label>{zh?'恢复多因素私有备份':'Restore private factor backup'}
      <input type="file" accept=".json" disabled={busy} onChange={async e=>{
        const file=e.currentTarget.files?.[0]
        e.currentTarget.value=''
        if(!file)return
        lock(true);say('');setPreview(undefined)
        try{
          if(file.size>6*1024*1024)throw Error()
          setPreview(previewPrivate(await file.text()))
        }catch{say(failed)}finally{lock(false)}
      }}/>
    </label>
    {preview&&<div className="factorRestore">
      <p>{zh?'多因素预检 · 新增':'Factor preview · New'} {preview.added} · {zh?'扩展':'Extended'} {preview.extended} ·
        {' '}{zh?'重复':'Duplicates'} {preview.repeated} · {zh?'冲突':'Conflicts'} {preview.conflicts}</p>
      {!!preview.conflicts&&<p role="alert">{zh?'版本不一致，整份文件暂停恢复。':'Conflicting versions. No studies will be restored.'}</p>}
      <button type="button" className="deskButton factorRestoreConfirm" disabled={busy||preview.conflicts>0||!preview.added&&!preview.extended}
        onClick={async()=>{
          lock(true)
          try{
            const n=(await preview.confirm()).length
            say((zh?'已恢复，重新打开研究页查看。共 ':'Restored. Reopen the study. Total ')+n)
          }catch{say(failed)}finally{setPreview(undefined);lock(false)}
        }}>{zh?'确认恢复多因素记录':'Restore factor studies'}</button>
      <button type="button" className="deskButton" disabled={busy} onClick={()=>setPreview(undefined)}>{zh?'取消':'Cancel'}</button>
    </div>}
    {feedback&&<p role="status">{feedback}</p>}
  </div>
}

function Original({version}:{version:FactorVersion}){
  const {zh}=useLanguage()
  const {run,note}=version
  const analysis=savedAnalysis(version)
  return <article className="factorArchive">
    <h3>{zh?'当时的记录':'As saved'} · {version.savedAt.slice(0,10)}</h3>
    <p>{run.country} · {run.start}–{run.end} · {run.batch_id} · {run.rows.length} {zh?'年':'years'}</p>
    {analysis?<InsightReading archive={analysis}/>:<p>{zh?'此版本未存分析快照。':'No analysis snapshot on this version.'}</p>}
    {note?<><p>{note.draft?(zh?'草稿 · ':'Draft · '):''}
      {note.exposure==='first'?(zh?'先写后看':'Written first'):(zh?'看后判断':'Written after reading')}</p>
      <blockquote>{note.text}</blockquote></>:<p>{zh?'只关注了问题':'Following without a note'}</p>}
    <details><summary>{zh?'保存时的证据与计算':'Saved evidence and estimates'}</summary>
      <pre>{JSON.stringify(run,null,2)}</pre>
    </details>
  </article>
}

function Changes({base,latest}:{base:FactorRun,latest:FactorRun|Error}){
  const {zh}=useLanguage()
  const diff=compareRuns(base,latest)
  const labels=zh?{new:'新增有效年份',revision:'同年原值有修订',flat:'新增期持平',unchanged:'没有新证据',missing:'原可比期出现缺口',failed:'获取失败，保留原记录'}:
    {new:'New years',revision:'Revised readings',flat:'New period, unchanged values',unchanged:'No new evidence',missing:'Missing evidence',failed:'Retrieval failed. Original retained.'}
  return <div className="factorDiff" role="status" data-status={diff.status}>
    <strong>{zh?'与上次确认的版本相比 · ':'Since last confirmation · '}{labels[diff.status]}</strong>
    {([['new',diff.newYears],['revision',diff.revisedYears],['flat',diff.flatYears],['missing',diff.missingYears]] as const)
      .map(([key,years])=>!!years.length&&<p key={key}>{labels[key]} · {years.join(', ')}</p>)}
    {diff.status!=='failed'&&<a href="#factor-evidence">{zh?'核查样本与相关解释':'Review the affected sample and interpretation'}</a>}
  </div>
}

function studyHref(country:string,start:string,end:string,writeFirst:boolean){
  const params=new URLSearchParams({page:'research',guide:'1',factors:'1',country,start,end})
  if(writeFirst)params.set('write','1')
  return '?'+params
}

export function FactorStudy({snapshot,search=location.search,onPair}:{snapshot:Snapshot,search?:string,onPair?:()=>void}){
  const {zh}=useLanguage()
  const q=new URLSearchParams(search)
  const country=q.get('country')??'USA',start=q.get('start')??'1992',end=q.get('end')??'2025'
  const id=['growth-jobs-1',country,start,end].join('-')
  const valid=snapshot.economies.some(e=>e.iso===country)&&[start,end].every(y=>/^\d{4}$/.test(y)&&+y>=1801&&+y<=2200)&&
    +end>=+start&&+end-+start<100&&['country','start','end','factors'].every(key=>q.getAll(key).length<=1)&&q.get('factors')==='1'
  if(!valid)return <p role="alert">{zh?'无效的多因素研究参数。':'Invalid study parameters.'} <a href={factorLink}>{zh?'打开示例':'Open example'}</a></p>
  const privateView=q.get('archive')==='1',writeFirst=q.get('write')==='1'
  // Opening the workspace changes the URL, but owns neither this draft nor its request.
  return <Study key={JSON.stringify([id,privateView,writeFirst])} {...{snapshot,country,start,end,id,privateView,writeFirst,onPair}}/>
}

// Keep unsaved writing in this tab's memory only, separate from saved evidence and public links.
const pendingNotes=new Map<string,string>()

function Study({snapshot,country,start,end,id,privateView,writeFirst,onPair}:{
  snapshot:Snapshot,country:string,start:string,end:string,id:string,privateView:boolean,writeFirst:boolean,onPair?:()=>void
}){
  const {zh,tr}=useLanguage()
  const t=bilingual(zh)
  const [iso,choose]=useState(country)
  const [from,setFrom]=useState(start),[to,setTo]=useState(end)
  const noteKey=queryId(snapshot)+'/'+id+(privateView?'/archive':'')
  const [note,write]=useState(()=>pendingNotes.get(noteKey)??'')
  const records=useFactorHistory()
  const history=records?.find(record=>record.id===id)
  const [feedback,say]=useState('')
  const [busy,busyNow]=useState(false)
  const blind=writeFirst&&!history
  const [archive,setArchive]=useState(privateView)
  const [open,reveal]=useState(!blind)
  const url=studyHref(country,start,end,writeFirst)
  const {data,error,loading}=useQuery<Run&FactorRun>(privateView?null:'/api/research?'+new URLSearchParams({factors:'1',country,start,end}),queryId(snapshot))
  const run=data?.id===id&&data.schema==='mp-factors-1'&&data.batch_id===snapshot.batch_id?data:null
  const exposure='macropulse.factor.seen.'+id
  const unseen=()=>{try{return localStorage.getItem(exposure)===null&&!getHistory(id)}catch{return false}}
  const hasNote=!!note.trim()
  useLayoutEffect(()=>{
    if(open&&run){try{localStorage.setItem(exposure,'read')}catch{/* A blocked store cannot claim a first response. */}}
  },[open,run,exposure])
  async function store(draft=false){
    if(!run||busy)return
    busyNow(true)
    try{
      const exposure=(!open&&unseen()?'first':'read') as 'first'|'read'
      const entry=hasNote?{text:note,exposure,draft}:null
      if(history)await confirm(id,run,entry,history)
      else await follow(run,entry)
      pendingNotes.delete(noteKey)
      write('')
      reveal(true)
      say(t('已保存在本机工作台的研究栏。','Saved in Workspace → Research on this device.'))
    }catch{say(t('保存失败，保留输入。请检查本机空间或其他标签页更新。','Could not save. Input retained. Check storage and other tabs.'))}
    finally{busyNow(false)}
  }
  // A private draft is a saved version, never a confirmation of changed evidence.
  const confirmed=history?.reviews.filter(v=>!v.note?.draft)??[]
  const prior=history&&latestConfirmed(history,+end)
  const versions=history?[history.original,...history.reviews]:[]
  const [index,pick]=useState(0)
  const current=versions[index]
  const before=prior&&savedAnalysis(prior)
  const after=run&&archiveInsights(run)
  const latest=run?.rows.at(-1)
  const failed=!!error||(!loading&&!run&&!privateView)||snapshot.cached
  const disabled=!run||busy||failed||!records
  const editor=<section className="factorEditor">
    <h3>{!open?t('先写下你的预期','Write your expectation first'):t('继续跟踪这个问题','Follow this question')}</h3>
    <p>{t('原话和草稿仅存于本机。可以不写判断，直接关注。','Your words and drafts stay on this device. Following needs no note.')}</p>
    <textarea className="factorNote" aria-label={t('个人判断','Personal note')} maxLength={5000} value={note}
      placeholder={t('哪些新证据会改变你的看法？','What evidence would change your view?')} onChange={e=>{pendingNotes.delete(noteKey);write(e.target.value)}}/>
    <div className="factorActions">
      <button className={history?'factorConfirm':'factorFollow'} disabled={disabled} onClick={()=>void store()}>
        {history?t('确认复核并保留原版','Save review and keep original'):hasNote?t('保存判断并关注','Save and follow'):t('只关注问题','Follow question')}</button>
      {hasNote&&<button disabled={disabled} onClick={()=>void store(true)}>{t('保存本机草稿','Save private draft')}</button>}
      {!open&&<button onClick={()=>reveal(true)}>{t('先看结果','Read results first')}</button>}
      <JournalLink/>
    </div>
    {feedback&&<p role="status">{feedback}</p>}
  </section>
  return <article className="factorStudy growthStudy">
    <div className="factorHead">
      <small>{t('增长与就业','Growth and jobs')}</small>
      <h2>{title(zh)}</h2>
      <p>{t('把实际 GDP 增长、通胀与失业率的年度变化放在同一组年份里比较。',
        'Compare real GDP growth, inflation and annual jobless rate changes.')}</p>
      <form className="factorSetup" onSubmit={e=>{
        e.preventDefault()
        if(note)pendingNotes.set(noteKey,note)
        else pendingNotes.delete(noteKey)
        navigate(studyHref(iso,from,to,writeFirst))
      }}>
        <Country snapshot={snapshot} value={iso} select={choose}/>
        <label>{t('起始年','From')}<input type="number" required min={1801} max={2200} value={from} onChange={e=>setFrom(e.target.value)}/></label>
        <label>{t('截止年','Through')}<input type="number" required min={+from} max={Math.min(+from+99,2200)} value={to} onChange={e=>setTo(e.target.value)}/></label>
        <button>{t('重新分析','Apply')}</button>
      </form>
      {(iso!==country||from!==start||to!==end)&&<p role="status">{t('尚未应用修改。当前结果为 ','Pending edits. Showing ')}{country} · {start}–{end}</p>}
    </div>
    {records===null&&<p role="alert">{t('无法读取本机版本，未改动原记录。','Local history unreadable. Original retained.')}</p>}
    {history&&<section className="factorHistory">
      <div className="factorActions">
        <button className="factorOriginal" onClick={()=>{pick(0);setArchive(true)}}>{t('按原期复查','Review original')}</button>
        <button className="factorLatest" onClick={()=>location.assign(url)}><RefreshCw size={15}/>{t('按原截止年重算','Recalculate original cutoff')}</button>
        <span>{t('本机版本','Local versions')} · {versions.length}</span>
      </div>
      {!archive&&!loading&&prior&&<Changes base={prior.run} latest={!failed&&run?run:new Error()}/>}
      {!archive&&open&&run&&!failed&&<FactorExtension history={history} snapshot={snapshot} shown={run}/>}
      {!archive&&open&&!failed&&before&&after&&<details>
        <summary>{t('比较保存时的分析与当前版本回算','Compare saved analysis with a current-version recalculation')}</summary>
        <InsightReading archive={before}/>
        <InsightChanges before={before} after={after}/>
      </details>}
      {archive&&current&&<>
        <select value={index} aria-label={t('记录版本','Saved version')} onChange={e=>pick(+e.target.value)}>
          {versions.map((v,i)=><option key={i} value={i}>{i+1} · {v.savedAt}</option>)}
        </select>
        <Original version={current}/>
      </>}
    </section>}
    {privateView&&!history&&<p role="alert">{t('本机找不到该版本。','No local version.')} <a href={url}>{t('打开当前样本','Use current sample')}</a></p>}
    {error&&<p role="alert">{tr(error)}</p>}
    {loading&&<Loading kind="study" label={t('正在对齐共同年份…','Matching common years…')}/>}
    {failed&&!archive&&<p role="alert">{t('无法核实当前批次，暂停更新。','Current batch unverified. Updates paused.')}</p>}
    {!archive&&run&&<>
      {open&&<>
        <FactorResults run={run}/>
        <section className="factorRead">
          <h3>{t('增长来自更多人工作，还是人均产出提高？','More people working, or more output per worker?')}</h3>
          <p>{t('用工扩张应伴随就业人数增加。工时延长或每小时产出提高，也能让经济增长。分辨这些解释，需要就业人数、总工时和单位工时产出。',
            'Hiring should raise employment counts. Longer hours or higher hourly productivity can also raise output. Compare employment, hours and output per hour.')}</p>
          <p>{t('就业人口占比以对应年龄人口为分母。劳动参与率看其中有多少人参加劳动市场，失业率只看劳动力。退出求职也可能降低失业率。收入、税收与分配还需分别取证。',
            'Employment and participation shares use the relevant population. The unemployment rate uses only the labour force. People leaving the labour force can lower it. Income, taxation and distribution require separate evidence.')}</p>
          <p>{t('最近共同年份','Latest common year')} · {latest?.year??'—'}　{t('三组年值补齐或任一原值修订时复核。','Revisit when all three series update or any observation is revised.')}</p>
          <div className="factorActions">
            <button className="factorPublic" onClick={()=>download(id,JSON.stringify(run,null,2))}><Download size={16}/>{t('公开结果与样本 · JSON','Public sample and estimates · JSON')}</button>
            <a href={'?page=research&lab=pair&country='+country} onClick={event=>{
              if(onPair&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey){event.preventDefault();onPair()}
            }}>{t('指标配对','Pair study')}</a>
          </div>
        </section>
      </>}
      {editor}
      {open&&!failed&&<WeeklyReview run={run} previous={confirmed.length?history?.original.run:null}/>}
    </>}
    {history&&<FactorBackup/>}
  </article>
}
