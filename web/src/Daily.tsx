import {WeeklyLink} from './WeeklyReview.tsx'
import { bilingual } from './messages.ts'
import { useLanguage } from './Language.tsx'
import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import { ArrowLeft, ArrowRight, ArrowUpRight, Bookmark, CalendarDays, Check, ChevronDown, ChevronRight,
  Download, FileText, Globe2, Landmark, Search, UsersRound } from 'lucide-react'
import type { Metric } from './model.ts'
import { Dialog } from './Panels.tsx'
import { DailyChart } from './DailyChart.tsx'
import { fields, filterEntries, dailyTarget, archiveCandidates, archiveDate, recentArchiveReadings, type Field, type Issue, type RecordItem } from './dailyModel.ts'
import { DailyTrial } from './DailyTrial.tsx'
import { DailyReviews, Review, reviewLabel } from './DailyReviews.tsx'
import { usePins } from './desk.ts'
import { pinKey, pinTarget } from './deskModel.ts'
import './daily.css'

export type ReaderActions={find:()=>void}
type Props={
  onResearch?:(ref:{edition:string,kind:'entry'|'idea',id:string},linkedIdea?:string)=>void,
  actions:Ref<ReaderActions>,
  edition:string, choose:(key:string|null)=>void,
  economies:{iso:string,name:string}[], visit:(iso:string, metric?:Metric, page?:'overview'|'provenance')=>void,
}
type Save = (key:string,title:string)=>void
const isoByRegion:Record<string,string>={'中国':'CHN','美国':'USA','日本':'JPN','英国':'GBR','德国':'DEU','巴西':'BRA','印度':'IND','南非':'ZAF','韩国':'KOR','墨西哥':'MEX'}
const sections=['关联与猜想','全部资料','跟踪','来源与覆盖'] as const
type Section=typeof sections[number]

// These are contextual comparisons only. A decision and the subsequent
// observed policy rate, for example, are different series and dates.
function related(item:RecordItem, iso:string):[Metric,string]|null {
  if(item.metric==='policy') return iso==='USA' ? ['policy_rate','联邦基金有效利率'] : ['policy_rate_international','政策利率（BIS）']
  if(item.metric==='jobs') return ['unemployment_rate','失业率']
  if(item.metric==='ppi'||item.metric==='breadth') return ['cpi_inflation','消费价格通胀率']
  if((item.metric==='sofr'||item.metric==='ust') && iso==='USA') return ['policy_rate','联邦基金有效利率']
  return null
}

export function Daily(props:Props) {
  const {tr,zh}=useLanguage()
  const [data,setData]=useState<Issue|null>(null)
  const [error,setError]=useState('')
  const [attempt,retry]=useState(0)
  const {edition,choose}=props
  const query=new URLSearchParams(location.search)
  const missingEdition=(query.has('record')||query.has('idea'))&&(!edition&&!query.get('edition')||query.getAll('edition').length!==1)
  useEffect(()=>{
    if(missingEdition)return
    const controller=new AbortController()
    async function read(){
      try {
        const response=await fetch('/api/daily?edition='+encodeURIComponent(edition),{signal:controller.signal,cache:'no-store'})
        if(controller.signal.aborted) return
        if(response.status===404) {
          setError(edition?'这期日报不在存档中。':'还没有已发布的本地日报。')
          return
        }
        if(!response.ok) throw Error()
        const issue:Issue=await response.json()
        if(!issue.edition || (edition && edition!==issue.edition) || !Array.isArray(issue.entries))throw Error()
        if(!controller.signal.aborted)setData(issue)
      }catch{
        if(!controller.signal.aborted)setError('暂时无法读取日报存档。请确认本机日报目录可用，再重新加载。')
      }
    }
    void read()
    return ()=>controller.abort()
  },[edition,attempt,missingEdition])
  if(!data||missingEdition) return <div className="daily dailyEmpty" lang={zh?"zh-CN":"en"} role="status">
    <FileText size={32}/><h2>{tr("每日宏观观察")}</h2>{!missingEdition&&<p>{tr(error||'正在读取本地存档…')}</p>}
    {error&&edition&&<code>{edition} · {query.get('record')??query.get('idea')}</code>}
    {missingEdition&&<p role="alert">{zh?'请指定唯一的原始期号。':'Specify one original edition.'}</p>}
    {missingEdition&&<button className="secondary" onClick={()=>location.reload()}>{tr('重新加载')}</button>}
    {error && <button className="secondary" onClick={()=>{setError('');retry(n=>n+1)}}>{tr("重新加载")}</button>}
    {(edition||missingEdition) && <button className="secondary" onClick={()=>choose('')}>{tr("查看最新一期")}</button>}
    <button onClick={()=>choose(null)}><ArrowLeft size={15}/>{tr("返回概览")}</button>
  </div>
  return <Reader {...props} data={data}/>
}

function SaveButton({active,onClick}:{active:boolean,onClick:()=>void}){
  const {tr}=useLanguage()
  return <button className="save" aria-pressed={active} onClick={onClick}>
    <Bookmark size={15} fill={active?'currentColor':'none'}/>{tr(active?'已跟踪':'加入跟踪')}
  </button>
}

function ReadingSource({entry}:{entry:RecordItem}){
  const {tr,zh}=useLanguage()
  const {date,kind}=archiveDate(entry)
  const label=kind==='publication'?(zh?'发布':'Published'):kind==='observation'?(zh?'观察期':'Period'):(zh?'记录':'Recorded')
  return <span className="dailyReadingSource">{tr(entry.org)} <b>·</b> <time dateTime={date}>{label} {date}</time>
    {entry.stale&&<><b>·</b>{zh?'沿用存档':'Retained'}</>}</span>
}

function QuietEdition({issue:d,inspect,show}:{issue:Issue,inspect:(entry:RecordItem)=>void,show:(section:Section)=>void}){
  const {zh,tr}=useLanguage()
  const normal=d.sources.filter(s=>s.status==='正常').length
  const checked=d.sources.length>0&&normal===d.sources.length
  const hasUpdates=d.new_count>0||d.revised_count>0
  const state=d.failed?'failed':!d.entries.length?'empty':!checked?'unverified':d.baseline?'baseline':hasUpdates?'unselected':'quiet'
  const messages={
    failed:['最近一次更新未完成','The latest update did not complete','当前保留上次成功归档。','The last successful archive is still available.'],
    empty:['本期没有可展示的资料','No records available for this edition','可查看本期来源状态，或切换到有资料的历史期次。','Check source status or select an earlier edition with records.'],
    unverified:['本期来源核对未完成','Source checks are incomplete','下方为已归档资料。请查看本期来源覆盖。','The material below was archived earlier. See source coverage for this edition.'],
    unselected:['本期没有入选的重点变化','No developments selected for this edition','有资料更新或修订，可在全部资料中查看。','Updates or revisions are available in all records.'],
    baseline:['首期数据概览','Initial readings','首期资料留作后续比较的基准。','This edition sets the baseline for future comparisons.'],
    quiet:[d.entries.length+' 条资料可查',d.entries.length+' records available',d.lead||'已核对的来源未见新增或修订。','No new releases or revisions from checked sources. Earlier questions remain open.'],
  }
  const message=messages[state]
  const readings=recentArchiveReadings(d.entries)
  const documents=readings.length?[]:archiveCandidates(d.entries).slice(0,3)
  return <section className="dailyQuiet" data-state={state} aria-label={zh?'本期更新与近期留档':'Edition update and recent archive'}>
    <div className="dailyQuietLead">
      <div className="dailyQuietMessage">
        <p className="dailyQuietDate"><span/>{zh?'本期 · 上海时间':'Edition · Shanghai time'} <time>{d.stamp}</time></p>
        <h2>{message[zh?0:1]}</h2><p>{message[zh?2:3]}</p>
      </div>
      <button className="dailyQuietCoverage" onClick={()=>show('来源与覆盖')}>
        {d.failed?(zh?'查看归档来源':'Archived sources'):
          (zh?'来源正常':'Sources available')+' '+normal+'/'+d.sources.length}<ArrowRight size={15}/>
      </button>
    </div>
    {(readings.length>0||documents.length>0)&&<div className="dailyReadings">
      <div className="dailyReadingsHead">
        <h3>{readings.length?(zh?'近期数据 · 已归档':'Recent archived readings'):(zh?'近期资料 · 已归档':'Recent archived records')}</h3>
        <button onClick={()=>show('全部资料')}>{zh?`全部 ${d.entries.length} 条资料`:`All ${d.entries.length} records`}<ArrowRight size={15}/></button>
      </div>
      <div className="dailyReadingGrid">
        {readings.map(({entry,quantity,zh:name,en:english})=>{
          const release=entry.metric==='wages'
          const year=entry.values?.year_now
          const label=(zh?name:english)+(release&&Number.isInteger(year)?(zh?` · ${year} 年`:` · ${year}`):'')
          return <button className="dailyReading" key={entry.id} onClick={()=>inspect(entry)}>
            <span className="dailyReadingName">{label}</span><ArrowUpRight size={16} aria-hidden="true"/>
            <strong>{tr(quantity)}</strong>
            <ReadingSource entry={entry}/>
          </button>
        })}
        {documents.map(entry=><button className="dailyReading dailyReadingDocument" key={entry.id} onClick={()=>inspect(entry)}>
          <span className="dailyReadingName">{tr(entry.title)}</span><ArrowUpRight size={16} aria-hidden="true"/>
          <ReadingSource entry={entry}/>
        </button>)}
      </div>
    </div>}
  </section>
}

function Reader({data:d,choose,visit,economies,actions,onResearch}:Props & {data:Issue}){
  const {tr,zh}=useLanguage()
  const [section,setSection]=useState<Section>('关联与猜想')
  const [signal,setSignal]=useState(!d.major.length)
  const [target,setTarget]=useState(()=>dailyTarget(new URLSearchParams(location.search),d))
  const selected=target.entry
  const [expanded,expand]=useState(target.idea?.id || (selected||target.error?'':d.links[0]?.id))
  const openedIdea=useRef<HTMLButtonElement>(null)
  useEffect(()=>{
    if(target.idea){
      openedIdea.current?.focus({preventScroll:true})
      openedIdea.current?.scrollIntoView({block:'center'})
    }
  },[target])
  function locate(kind?:'idea'|'entry',id?:string){
    const url=new URL(location.href)
    const params=url.searchParams
    const switchTarget=!!id && (params.has('record')||params.has('idea'))
    params.delete('record')
    params.delete('idea')
    params.delete('linkedIdea')
    params.set('edition',d.edition)
    if(kind&&id)params.set(kind==='idea'?'idea':'record',id)
    if(url.href!==location.href){
      if(switchTarget)history.pushState(history.state,'',url)
      else history.replaceState(history.state,'',url)
    }
    setTarget(dailyTarget(params,d))
  }
  function inspect(entry:RecordItem){locate('entry',entry.id)}
  function closeRecord(){locate()}
  function openIdea(id:string){
    setSection('关联与猜想')
    expand(id)
    locate('idea',id)
  }
  function explore(iso:string,metric?:Metric,page:'overview'|'provenance'='overview'){
    if(selected) visit(iso,metric,page)
  }
  const {pins,temporary,toggle:save}=usePins()
  const content=useRef<HTMLDivElement>(null)
  const byId=new Map(d.entries.map(e=>[e.id,e]))
  function lookup(ids:string[]){return ids.flatMap(id=>byId.has(id)?[byId.get(id)!]:[])}
  const featured=lookup(signal?d.signals:d.major)
  const quiet=!d.major.length&&!d.signals.length
  const focus=lookup([...d.signals,...d.major])[0]
  const graph=focus&&['wages','breadth','sofr'].includes(focus.metric)?focus:undefined
  const change=d.timelines?.find(t=>t.reviews.length>1&&t.reviews.at(-1)?.edition===d.edition)
  const missing=d.sources.filter(s=>s.status!=='正常')
  const keys=new Set(pins.filter(p=>p.edition===d.edition).map(p=>p.key))
  const toggle:Save=(key,title)=>save({key,title,edition:d.edition})
  const activeTrack=d.timelines?.find(t=>t.id===expanded&&t.editions.includes(d.edition))
  const linked=selected?d.links.filter(i=>i.evidence.includes(selected.id)):[]
  function show(section:Section){
    if(target.idea || target.error) locate()
    setSection(section)
    content.current?.scrollIntoView({block:'start'})
  }
  const input=useRef<HTMLInputElement>(null)
  useImperativeHandle(actions,()=>({
    find(){
      show('全部资料')
      requestAnimationFrame(()=>input.current?.focus())
    },
  }))
  const [text,search]=useState('')
  const [filters,filter]=useState<Partial<Record<Field,string>>>({})
  const matches=filterEntries(d.entries,text,filters,bilingual)
  const counts=[d.links.length,d.entries.length,pins.length,d.sources.length]
  const selectedCountry=selected && economies.find(e=>e.iso===isoByRegion[selected.region])
  const context=selected && selectedCountry && related(selected,selectedCountry.iso)
  const [date,time]=d.stamp.split(' ')
  return <div className="daily" lang={zh?"zh-CN":"en"}>
    <div className="countryBar between">
      <h1>{tr("每日宏观观察")}</h1>
      <div className="actions">
        <label className="issuePicker secondary">
          <CalendarDays size={16}/>
          <select aria-label={tr("选择日报期次（上海时间）")} value={d.edition} onChange={e=>choose(e.target.value)}>
            {d.history.map(item=><option key={item.file} value={item.file.slice(0,-5)}>{tr(item.label)}</option>)}
          </select><ChevronDown size={15}/>
        </label>
        <a className="secondary" aria-label={tr("下载本期离线版")} download href={'/api/daily/download?edition='+encodeURIComponent(d.edition)}>
          <Download size={16}/><span>{zh?"下载本期":"Download (ZH)"}</span>
        </a>
      </div>
    </div>
    {target.error && <p role="alert" className="notice">
      {target.error==='invalid'?(zh?'需指定一期和唯一一条资料或猜想。':'Specify one edition and one entry or question.'):(zh?'原条缺失或编号不唯一。':'The original is missing or its ID is ambiguous.')}
      <button onClick={()=>location.reload()}>{tr("重新加载")}</button>
    </p>}
    {!zh && <small>Untranslated archive text is shown in its original language.</small>}
    {!quiet && d.failed && <p className="notice">{tr("最近一次更新未完成，以下保留上次成功的存档。")}</p>}
    {d.edition!==d.latest && <p className="notice between">{tr("正在阅读历史存档")}<button onClick={()=>choose('')}>{tr("查看最新一期")}<ArrowRight size={14}/></button></p>}
    {missing.length>0 && <p className="notice">{tr("资料缺口")} · {missing.map(s=>tr(s.name)).join(zh?'、':', ')} <button onClick={()=>show('来源与覆盖')}>{tr("查看来源")}</button></p>}
    {quiet?<QuietEdition issue={d} inspect={inspect} show={show}/>:<div className="charts">
      <section className="lead bulletin">
        <div className="period"><span/>{tr("本期要点")}<b>·</b>{tr("上海时间")} {date} {time}</div>
        <h2>{tr((!d.baseline&&focus?focus.fact:d.lead)||'本期没有新的重点变化。')}</h2>
        {focus&&<details className="dailyFocus"><summary>{zh?'对照与其他解释':'Comparison and alternatives'}</summary>
          <button onClick={()=>inspect(focus)}>{tr(focus.why)} <ChevronRight size={13}/></button>
          <button onClick={()=>inspect(focus)}>{tr(focus.caveat)} <ChevronRight size={13}/></button>
          {!d.baseline&&d.lead!==focus.fact&&<p>{tr(d.lead)}</p>}
        </details>}
        {graph && <div className="featureGraph"><DailyChart item={graph}/>
          <button onClick={()=>inspect(graph)}>{tr(graph.org)} · {graph.day} <ChevronRight size={14}/></button>
        </div>}
        <div className="dailyFocus">
          {change&&<button onClick={()=>show('跟踪')}><b>{zh?'上次关注':'Follow-up'}</b>{tr(change.relation)} · {reviewLabel(change.reviews.at(-1)!.state,zh)}</button>}
          {focus&&<button onClick={()=>inspect(focus)}><b>{zh?'下一次看':'Next check'}</b>{tr(focus.next)} <ChevronRight size={13}/></button>}
        </div>
        <div className="leadFoot between">
          <span>{d.baseline && !d.status.includes('首期')?tr('首期基线 · '):''}{tr(d.status)}</span>
          <button onClick={()=>show('来源与覆盖')}>{tr("来源正常")} {d.sources.length-missing.length}/{d.sources.length}<ArrowRight size={14}/></button>
        </div>
      </section>
      <section className="gridTable dailyNews" aria-label={tr("本期动态")}>
        <div className="newsToggle">
          <button aria-pressed={!signal} onClick={()=>setSignal(false)}>{tr("重大变化")} <small>{d.major.length}</small></button>
          <button aria-pressed={signal} onClick={()=>setSignal(true)}>{tr("小信号")} <small>{d.signals.length}</small></button>
        </div>
        <div className="features">{featured.length?featured.map(item=>{
          const Icon=item.metric==='wages'?UsersRound:item.metric==='policy'?Landmark:Globe2
          return <button key={item.id} className="story" onClick={()=>inspect(item)}>
            <span className={'symbol '+item.metric}><Icon size={17}/></span>
            <span><small>{tr(item.region)} · {item.day}{tr(item.stale?' · 沿用上期':'')}</small><strong>{tr(item.title)}</strong></span>
            <ChevronRight size={15}/>
          </button>
        }):<p className="quiet">{tr("本期没有入选的资料。")}</p>}</div>
        <button className="newsAll" onClick={()=>show('全部资料')}>{tr("查看全部")} {d.entries.length} {tr("条资料")}<ArrowRight size={15}/></button>
      </section>
    </div>}
    <WeeklyLink/>
    <a className="dailyStudy" href="?story=jobs&country=CHN&year=2023">
      <span>{zh?'延伸阅读 · 独立专题':'Related study · Independent of this edition'}</span>
      {zh?'总体失业率下降，青年也一样吗？':'Unemployment fell. What about young people?'}<ArrowRight size={16}/>
    </a>
    <div className="dailyContent" ref={content}>
      <div className="dailyTabs" role="group" aria-label={tr("日报栏目")}>
        {sections.map((s,i)=><button key={s} aria-pressed={section===s} onClick={()=>show(s)}>{tr(s)}<span>{counts[i]}</span></button>)}
      </div>
      {temporary && <p className="notice">{tr("浏览器限制本地存储，本次跟踪只能在当前页面保留。")}</p>}
      {section==='关联与猜想' && <div className="ideas">
        {!d.links.length && <p className="quiet">{tr("本期没有足够证据提出新的关联猜想。")}</p>}
        {d.links.map((idea,index)=><article key={idea.id} className="gridTable idea">
          <h3><button aria-expanded={expanded===idea.id} ref={target.idea===idea?openedIdea:undefined}
            onClick={()=>{if(expanded===idea.id){expand('');locate()}else openIdea(idea.id)}}>
            <span className="indexNo">{String(index+1).padStart(2,'0')}</span>{tr(idea.title)}
            <small>{reviewLabel(idea.state,zh)}</small><ChevronDown size={17}/>
          </button></h3>
          {expanded===idea.id && <div className="ideaBody">
            <div className="evidence">
              <small>{d.edition} · {idea.id}</small>
              <div className="between"><h4>{tr("已经观察到")}</h4><SaveButton active={keys.has('idea/'+idea.id)} onClick={()=>toggle('idea/'+idea.id,idea.title)}/></div>
              {onResearch && <button className="researchDaily" onClick={()=>{
                locate('idea',idea.id)
                onResearch({edition:d.edition,kind:'idea',id:idea.id})
              }}>{zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
              {lookup(idea.evidence).map(e=><button key={e.id} onClick={()=>inspect(e)}>
                <span>{tr(e.org)} · {e.day}<ChevronRight size={14}/></span>{tr(e.fact)}
              </button>)}
            </div>
            <div className="interpret">
              <h4>{tr("待验证的猜想")}{idea.relation && ' · '+tr(idea.relation)}</h4>
              <p>{tr(idea.hypothesis)}</p>
              <h4>{tr("另一种解释")}</h4><p>{tr(idea.alternative)}</p>
              <div className="conditions">
                <div><h4>{tr("什么会支持")}</h4><p>{tr(idea.support)}</p></div>
                <div><h4>{tr("什么会削弱")}</h4><p>{tr(idea.weaken)}</p></div>
              </div>
              <p className="nextCheck"><strong>{tr("下一次看")}</strong>{tr(idea.next)}</p>
              {activeTrack && <Review track={activeTrack} review={activeTrack.reviews.at(-1)!} compact/>}
              {!activeTrack && idea.update && <p className="progressNote">{tr(idea.update)}</p>}
            </div>
          </div>}
        </article>)}
      </div>}
      {section==='全部资料' && <section className="gridTable library">
        <div className="libraryFilters">
          <label><Search size={16}/><input ref={input} type="search" aria-label={tr("搜索日报资料")} placeholder={tr("搜索标题、事实或主题")} value={text} onChange={e=>search(e.target.value)}/></label>
          {(Object.keys(fields) as Field[]).map(k=>{
            const options=[...new Set(d.entries.map(e=>e[k]).filter(Boolean))].sort()
            if(k==='day')options.reverse()
            return <select key={k} aria-label={tr(fields[k])} value={filters[k]||''} onChange={e=>filter({...filters,[k]:e.target.value})}>
              <option value="">{tr("全部"+fields[k])}</option>
              {options.map(v=><option key={v} value={v}>{tr(v)}</option>)}
            </select>
          })}
        </div>
        <div className="between libraryCount">
          <span role="status">{matches.length} {tr("条资料")}</span>
          {(text||Object.values(filters).some(Boolean)) && <button onClick={()=>{filter({});search('')}}>{tr("清空筛选")}</button>}
        </div>
        {matches.map(e=><button className="libraryRow" key={e.id} onClick={()=>inspect(e)}>
          <time>{e.day}</time><span>{tr(e.org)}</span><strong>{tr(e.title)}</strong>
          <small>{tr(e.stale?'沿用上期':e.badge)}</small><ChevronRight size={16}/>
        </button>)}
        {!matches.length && <p className="quiet">{tr("没有符合条件的资料，请更换关键词或清空筛选。")}</p>}
      </section>}
      {section==='跟踪' && <div className="tracking">
        <section className="gridTable"><h3>{tr("我的跟踪")}</h3>
          {!pins.length && <p className="quiet">{tr("在猜想或资料详情中点击「加入跟踪」，即可保存在当前浏览器。")}</p>}
          {pins.map(pin=>{
            const ref=pinTarget(pin)
            return <div key={pinKey(pin)} className="tracked">
              {ref?<button onClick={()=>{
                if(ref.edition!==d.edition) location.assign(ref.href)
                else if(ref.kind==='entry')locate('entry',ref.id)
                else openIdea(ref.id)
              }}><span>{tr(pin.title)}<br/><small>{ref.edition} · {ref.id}</small></span><ChevronRight size={14}/></button>:
                <span>{tr(pin.title||pin.key)} · {zh?'待核对':'Needs verification'}</span>}
              <button aria-label={(zh?'取消跟踪 ':'Untrack ')+tr(pin.title)} onClick={()=>save(pin)}><Bookmark size={16} fill="currentColor"/></button>
            </div>
          })}
        </section>
        <section className="gridTable"><h3>{tr("后续要核对的事")}</h3>
          {d.tracking.map((t,i)=><div key={i} className="nextItem"><strong>{tr(t.title)}</strong><p>{tr(t.state)} · {tr(t.detail)}</p></div>)}
          {!d.tracking.length && <p className="quiet">{tr("本期没有到期的复查事项。")}</p>}
        </section>
        <DailyReviews issue={d}/>
      </div>}
      {section==='来源与覆盖' && <section className="gridTable coverage">
        <div className="between"><h3>{tr("本期采集状态")}</h3><small>{tr("新增")} {d.new_count} {tr("· 修订")} {d.revised_count}</small></div>
        {d.sources.map(s=><div className="sourceRow" key={s.key}>
          <strong>{tr(s.name)}</strong><span className={s.status==='正常'?'good':'gap'}>{s.status==='正常'&&<Check size={14}/>}{tr(s.status)}</span>
          <span>{s.count} {tr("条")}</span><small>{tr(s.detail)}</small>
        </div>)}
        <DailyTrial issue={d}/>
      </section>}
    </div>
    <footer>{tr("生成于")} {d.made} {tr("（上海时间） · 期号")} {d.edition}</footer>
    {selected && <Dialog kind="dailyDetails" title={tr("资料详情")} close={closeRecord}>
      <div className="details record">
        <div className="between"><small>{tr(selected.region)} · {tr(selected.topic)} · {tr(selected.org)}</small>
          <SaveButton active={keys.has('entry/'+selected.id)} onClick={()=>toggle('entry/'+selected.id,selected.title)}/>
        </div>
        <h2>{tr(selected.title)}</h2>
        <small>{d.edition} · {selected.id}</small>
        {temporary && <p role="status">{tr("浏览器限制本地存储，本次跟踪只能在当前页面保留。")}</p>}
        <p>{tr(selected.fact)}</p>
        {linked.length>1 && <p>{zh?'请选择要研究的猜想':'Choose the question to research'}</p>}
        {linked.map(idea=><details key={idea.id} className="linkedQuestion" open={linked.length>1 || undefined}>
          <summary>{tr(idea.relation)} · {tr(idea.title)}</summary>
          <h3>{tr("待验证的猜想")}</h3><p>{tr(idea.hypothesis)}</p>
          <h3>{tr("另一种解释")}</h3><p>{tr(idea.alternative)}</p>
          <h3>{tr("什么会支持")}</h3><p>{tr(idea.support)}</p>
          <h3>{tr("什么会削弱")}</h3><p>{tr(idea.weaken)}</p>
          <p>{tr(idea.next)}</p>
          <p>{zh?'本期原判':'Published assessment'} · {reviewLabel(idea.state,zh)} · {tr(idea.update)}</p>
          {linked.length>1 && onResearch && <button className="researchDaily" onClick={()=>onResearch({edition:d.edition,kind:'entry',id:selected.id},idea.id)}>
            {zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
        </details>)}
        {linked.length<=1 && onResearch && <button className="researchDaily"
          onClick={()=>onResearch({edition:d.edition,kind:'entry',id:selected.id},linked[0]?.id)}>
          {zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
        {selected.stale && <p className="notice">{tr("本条沿用上次结果。")}</p>}
        {selected.warning && <p className="notice">{tr(selected.warning)}</p>}
        <DailyChart item={selected}/>
        <h3>{tr("为什么看")}</h3><p>{tr(selected.why)}</p>
        <h3>{tr("另一种解释")}</h3><p>{tr(selected.caveat)}</p>
        <h3>{tr("下一次看")}</h3><p>{tr(selected.next)}</p>
        <h3>{tr("时间与口径")}</h3>
        <dl>
          <dt>{tr("发布时间")}</dt><dd>{selected.published||(zh?'未确认':'Unconfirmed')}</dd>
          {d.cutoff && <><dt>{zh?'证据截止':'Evidence cutoff'}</dt><dd>{d.cutoff}</dd></>}
          {selected.metric==='sofr' && <><dt>{zh?'交易有效日':'Effective trade date'}</dt><dd>{selected.day}</dd></>}
          {selected.effective && <><dt>{tr("生效日")}</dt><dd>{selected.effective}</dd></>}
          {selected.period && <><dt>{tr("观察期")}</dt><dd>{selected.period}</dd></>}
          {selected.start && <><dt>{tr("比较起点")}</dt><dd>{selected.start}</dd></>}
          <dt>{tr("记录日期")}</dt><dd>{selected.day}</dd>
          <dt>{tr("首次收录（上海时间）")}</dt><dd>{selected.first}</dd>
          {selected.provisional && <><dt>{tr("数据版本")}</dt><dd>{tr("含初值")}</dd></>}
        </dl>
        {selected.metric==='sofr'&&selected.values.threshold!=null&&<p>{zh?'单日筛选参考线':'Daily screening threshold'} · {selected.values.threshold} {tr('基点')} {zh?'（跨期复核沿用原线）':'(follow-up uses the original threshold)'}</p>}
        {selected.metrics.map(([label,value])=><div className="between detailMetric" key={label}><span>{tr(label)}</span><b>{tr(value)}</b></div>)}
        <div className="recordLinks">
          {selected.urls.map((url,i)=><a key={url} className="sourceLink" href={url} target="_blank" rel="noopener noreferrer">
            {i?(zh?'对照出处 ':'Reference ')+i:tr('官方原文')}<ArrowUpRight size={15}/></a>)}
        </div>
        {selectedCountry && context && <div className="relatedIndicator">
          <h3>{tr("相关指标 ·")} {tr(selected.region)}</h3>
          <p>{tr("以下链接使用工作台的独立序列，口径和观测期可能与原文不同。浏览器后退可回到本期资料。")}</p>
          <button onClick={()=>explore(selectedCountry.iso,context[0])}>{tr(context[1])}<ArrowRight size={15}/></button>
          <button onClick={()=>explore(selectedCountry.iso,context[0],'provenance')}>{tr("查看指标来源与版本")}<ArrowRight size={15}/></button>
        </div>}
        {selectedCountry && <button className="secondary" onClick={()=>explore(selectedCountry.iso)}>{zh?"查看"+selected.region+"概览":"View "+tr(selected.region)+" overview"}<ArrowRight size={15}/></button>}
      </div>
    </Dialog>}
  </div>
}
