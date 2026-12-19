import {useLayoutEffect,useState} from 'react'
import {ArrowUpRight,Download,RefreshCw} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {useQuery} from './api.ts'
import {queryId,type Snapshot} from './model.ts'
import {Country} from './StudyFields.tsx'
import {FactorResults,type Run} from './FactorResults.tsx'
import {WeeklyReview} from './WeeklyReview.tsx'
import {weeklyHref} from './weekly.ts'
import {JournalLink} from './JudgmentCard.tsx'
import {compareRuns,confirm,follow,getHistory,listHistory,privateBackup,restorePrivate,
  type FactorHistory,type FactorRun,type FactorVersion} from './factorHistory.ts'
import './factorStudy.css'

export const factorLink='?page=research&guide=1&factors=1&country=USA&start=1992&end=2025'
const title=(zh:boolean)=>zh?'经济增长，就业机会也增加了吗？':'When output grows, do jobs follow?'
const download=(name:string,raw:string)=>{
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
  link.download=name+'.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1500)
}

export function factorList(){
  try{return listHistory()}catch{return []}
}
export function FactorShelf({records}:{records:FactorHistory[]}){
  const {zh}=useLanguage()
  return <>{records.map(({id,original,reviews})=><article key={id} className="deskItem">
    <h3>{title(zh)}</h3>
    <p>{original.run.country} · {original.run.start}–{original.run.end} · {zh?'复核':'Reviews'} {reviews.length}</p>
    <div className="deskActions">
      <a className="deskPrimary" href={weeklyHref(original.run)+'&archive=1'}>{zh?'按原期复查':'Review original'}<ArrowUpRight size={14}/></a>
      <a className="deskLink" href={weeklyHref(original.run)}>{zh?'用现值重算':'Recalculate'}</a>
    </div>
  </article>)}</>
}

export function FactorBackup(){
  const {zh}=useLanguage()
  const [feedback,say]=useState('')
  const failed=zh?'读取失败或版本冲突。原记录保留。':'Read error or version conflict. Original records retained.'
  return <div className="factorBackup">
    <button type="button" className="factorPrivate deskButton" onClick={()=>{
      try{download('private-factor-history',privateBackup())}catch{say(failed)}
    }}><Download size={15}/>{zh?'私有备份 · 含多因素判断原话':'Private backup · Includes personal notes'}</button>
    <label>{zh?'恢复多因素私有备份':'Restore private factor backup'}
      <input type="file" accept=".json" onChange={async e=>{
        const file=e.currentTarget.files?.[0]
        e.currentTarget.value=''
        if(!file)return
        try{
          if(file.size>6*1024*1024)throw Error()
          const raw=await file.text()
          const n=(await restorePrivate(raw)).length
          say((zh?'已恢复，重新打开研究页查看。共 ':'Restored. Reopen the study. Total ')+n)
        }catch{say(failed)}
      }}/>
    </label>
    {feedback&&<p role="status">{feedback}</p>}
  </div>
}

function Original({version}:{version:FactorVersion}){
  const {zh}=useLanguage()
  const {run,note}=version
  return <article className="factorArchive">
    <h3>{zh?'当时的记录':'As saved'} · {version.savedAt.slice(0,10)}</h3>
    <p>{run.country} · {run.start}–{run.end} · {run.batch_id} · {run.rows.length} {zh?'年':'years'}</p>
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

export function FactorStudy({snapshot}:{snapshot:Snapshot}){
  const {zh}=useLanguage()
  const q=new URLSearchParams(location.search)
  const country=q.get('country')??'USA',start=q.get('start')??'1992',end=q.get('end')??'2025'
  const id=['growth-jobs-1',country,start,end].join('-')
  const valid=snapshot.economies.some(e=>e.iso===country)&&[start,end].every(y=>/^\d{4}$/.test(y)&&+y>=1801&&+y<=2200)&&
    +end>=+start&&+end-+start<100&&['country','start','end','factors'].every(key=>q.getAll(key).length<=1)&&q.get('factors')==='1'
  if(!valid)return <p role="alert">{zh?'无效的多因素研究参数。':'Invalid study parameters.'} <a href={factorLink}>{zh?'打开示例':'Open example'}</a></p>
  return <Study key={id+location.search} {...{snapshot,country,start,end,id}}/>
}

function Study({snapshot,country,start,end,id}:{snapshot:Snapshot,country:string,start:string,end:string,id:string}){
  const {zh,tr}=useLanguage()
  const [iso,choose]=useState(country)
  const [from,setFrom]=useState(start),[to,setTo]=useState(end)
  const [note,write]=useState('')
  const [history,save]=useState(()=>{try{return getHistory(id)}catch{return null}})
  const [feedback,say]=useState('')
  const [busy,busyNow]=useState(false)
  const params=new URLSearchParams(location.search)
  const privateView=params.get('archive')==='1'
  const blind=params.get('write')==='1'&&!history
  const [archive,setArchive]=useState(privateView)
  const [open,reveal]=useState(!blind)
  const url='?'+new URLSearchParams({page:'research',guide:'1',factors:'1',country,start,end})
  const {data,error,loading}=useQuery<Run&FactorRun>(privateView?null:'/api/research?'+new URLSearchParams({factors:'1',country,start,end}),queryId(snapshot))
  const run=data?.id===id&&data.schema==='mp-factors-1'&&data.batch_id===snapshot.batch_id?data:null
  const exposure='macropulse.factor.seen.'+id
  const unseen=()=>{try{return localStorage.getItem(exposure)===null&&!getHistory(id)}catch{return false}}
  useLayoutEffect(()=>{
    if(open&&run){try{localStorage.setItem(exposure,'read')}catch{/* A blocked store cannot claim a first response. */}}
  },[open,run,exposure])
  async function store(draft=false){
    if(!run||busy)return
    busyNow(true)
    try{
      const exposure=(!open&&unseen()?'first':'read') as 'first'|'read'
      const entry=note.trim()?{text:note,exposure,draft}:null
      const next=history?await confirm(id,run,entry):await follow(run,entry)
      save(next)
      write('')
      reveal(true)
      say(zh?'已保存在本机工作台的研究栏。':'Saved in Workspace → Research on this device.')
    }catch{say(zh?'保存失败，保留输入。请检查本机空间或其他标签页更新。':'Could not save. Input retained. Check storage and other tabs.')}
    finally{busyNow(false)}
  }
  const prior=history?.reviews.at(-1)??history?.original
  const versions=history?[history.original,...history.reviews]:[]
  const [index,pick]=useState(0)
  const current=versions[index]
  const latest=run?.rows.at(-1)
  const failed=!!error||(!loading&&!run&&!privateView)||snapshot.cached
  const editor=<section className="factorEditor">
    <h3>{!open?(zh?'先写下你的预期':'Write your expectation first'):(zh?'继续跟踪这个问题':'Follow this question')}</h3>
    <p>{zh?'原话和草稿仅存于本机。可以不写判断，直接关注。':'Your words and drafts stay on this device. Following needs no note.'}</p>
    <textarea className="factorNote" aria-label={zh?'个人判断':'Personal note'} maxLength={5000} value={note}
      placeholder={zh?'哪些新证据会改变你的看法？':'What evidence would change your view?'} onChange={e=>write(e.target.value)}/>
    <div className="factorActions">
      <button className={history?'factorConfirm':'factorFollow'} disabled={!run||busy||failed} onClick={()=>void store()}>
        {history?(zh?'确认复核并保留原版':'Save review and keep original'):note.trim()?(zh?'保存判断并关注':'Save and follow'):(zh?'只关注问题':'Follow question')}</button>
      {note.trim()&&<button disabled={!run||busy||failed} onClick={()=>void store(true)}>{zh?'保存本机草稿':'Save private draft'}</button>}
      {!open&&<button onClick={()=>reveal(true)}>{zh?'先看结果':'Read results first'}</button>}
      <JournalLink/>
    </div>
    {feedback&&<p role="status">{feedback}</p>}
  </section>
  return <article className="factorStudy">
    <div className="factorHead">
      <small>{zh?'研究室　/　增长与就业':'Research lab　/　Growth and jobs'}</small>
      <h2>{title(zh)}</h2>
      <p>{zh?'把实际 GDP 增长、通胀与失业率的年度变化放在同一组年份里比较。':'Compare real GDP growth, inflation and yearly movements in unemployment over the same years.'}</p>
      <form className="factorSetup" onSubmit={e=>{
        e.preventDefault()
        location.assign('?'+new URLSearchParams({page:'research',guide:'1',factors:'1',country:iso,start:from,end:to}))
      }}>
        <Country snapshot={snapshot} value={iso} select={choose}/>
        <label>{zh?'起始年':'From'}<input type="number" required min={1801} max={2200} value={from} onChange={e=>setFrom(e.target.value)}/></label>
        <label>{zh?'截止年':'Through'}<input type="number" required min={+from} max={Math.min(+from+99,2200)} value={to} onChange={e=>setTo(e.target.value)}/></label>
        <button>{zh?'重新分析':'Apply'}</button>
      </form>
      {(iso!==country||from!==start||to!==end)&&<p role="status">{zh?'尚未应用修改，结果对应原参数。':'Results reflect the last applied parameters.'}</p>}
    </div>
    {history&&<section className="factorHistory">
      <div className="factorActions">
        <button className="factorOriginal" onClick={()=>{pick(0);setArchive(true)}}>{zh?'按原期复查':'Review original'}</button>
        <button className="factorLatest" onClick={()=>location.assign(url)}><RefreshCw size={15}/>{zh?'用现值重算':'Recalculate'}</button>
        <span>{zh?'本机版本':'Local versions'} · {versions.length}</span>
      </div>
      {!archive&&!loading&&prior&&<Changes base={prior.run} latest={!failed&&run?run:new Error()}/>}
      {archive&&current&&<>
        <select value={index} aria-label={zh?'记录版本':'Saved version'} onChange={e=>pick(+e.target.value)}>
          {versions.map((v,i)=><option key={i} value={i}>{i+1} · {v.savedAt}</option>)}
        </select>
        <Original version={current}/>
      </>}
    </section>}
    {privateView&&!history&&<p role="alert">{zh?'本机找不到该版本。':'No local version.'} <a href={url}>{zh?'打开当前样本':'Use current sample'}</a></p>}
    {error&&<p role="alert">{tr(error)}</p>}
    {loading&&<p role="status">{zh?'正在对齐共同年份…':'Matching common years…'}</p>}
    {failed&&!archive&&<p role="alert">{zh?'无法核实当前批次，暂停更新。':'Current batch unverified. Updates paused.'}</p>}
    {!archive&&run&&<>
      {open&&<>
        <FactorResults run={run}/>
        <section className="factorRead">
          <h3>{zh?'增长来自更多人工作，还是人均产出提高？':'More people working, or more output per worker?'}</h3>
          <p>{zh?'用工扩张应伴随就业人数增加。工时延长或每小时产出提高，也能让经济增长。分辨这些解释，需要就业人数、总工时和单位工时产出。':'Hiring should raise employment counts. Longer hours or higher hourly productivity can also raise output. Compare employment, hours and output per hour.'}</p>
          <p>{zh?'就业人口占比以对应年龄人口为分母。劳动参与率看其中有多少人参加劳动市场，失业率只看劳动力。退出求职也可能降低失业率。收入、税收与分配还需分别取证。':'Employment and participation shares use the relevant population. The unemployment rate uses only the labour force. People leaving the labour force can lower it. Income, taxation and distribution require separate evidence.'}</p>
          <p>{zh?'最近共同年份':'Latest common year'} · {latest?.year??'—'}　{zh?'三组年值补齐或任一原值修订时复核。':'Revisit when all three series update or any observation is revised.'}</p>
          <div className="factorActions">
            <button className="factorPublic" onClick={()=>download(id,JSON.stringify(run,null,2))}><Download size={16}/>{zh?'公开结果与样本 · JSON':'Public sample and estimates · JSON'}</button>
            <a href={'?page=research&guide=1&country='+country}>{zh?'双指标研究':'Paired study'}</a>
          </div>
        </section>
      </>}
      {editor}
      {open&&!failed&&<WeeklyReview run={run} previous={history?.reviews.length?history.original.run:null}/>}
    </>}
    {history&&<FactorBackup/>}
  </article>
}
