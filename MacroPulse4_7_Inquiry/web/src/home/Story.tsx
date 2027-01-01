import { Loading } from '../shared/Loading.tsx'
import { crossHref } from './cross.ts'
import { screen } from './discovery.ts'
import { Discoveries } from './Discoveries.tsx'
import { SaveStudy } from '../workspace/SaveStudy.tsx'
import { ResumeStudy } from '../workspace/ResumeStudy.tsx'
import { DefaultPage } from './DefaultPage.tsx'
import { localFrozen, snapshotLabel } from '../shared/runtime.ts'
import { Markets, MacroBoard } from './MacroBoard.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { FactorReturn } from '../research/factors/FactorReturn.tsx'
import { validYear } from '../research/guideRoute.ts'
import { WeeklyLink } from '../workspace/WeeklyReview.tsx'
import { useMemo, lazy, Suspense, useLayoutEffect, useRef, useState } from 'react'
import { ArrowRight, Check, ChartNoAxesCombined, ChevronLeft, ChevronRight, Link2 } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { features } from '../shared/features.ts'
import { dateLabel, metrics, queryId, readingDirection, suffix, type Economy, type Snapshot } from '../shared/model.ts'
import { Change, SymbolMark } from '../explore/Overview.tsx'
import { LaborFigure } from './LaborFigure.tsx'
import { JobsHistory, JobsContext, JobsExamples, jobsAnswer, JobsValues, JobsAvailable, JobsFinding, JobsIssues, StoryReading, type JobsData } from './JobsReading.tsx'
import { directionSummary, headlinePrompt } from './jobsSummary.ts'
import { adjacentPair, decade, matchesJobs, type JobsWindow } from './jobsWindow.ts'
import { lastStoryHref, lensQuery, homeStory, topics, studyInput, jobTrendHref, laborWindow, markRead, rememberStory, storyHref, verifyHref } from './storyRoute.ts'

const TopicStudy=lazy(()=>import('./Topic.tsx'))

function KeyReadings({economy,cached}:{economy:Economy,cached:boolean}){
  const {tr,zh}=useLanguage()
  const href='?page=overview&country='+economy.iso
  const c=economy.cards.find(c=>c.indicator_id==='policy_rate'),l=c?.latest

  return <section className="keyReadings" aria-labelledby="key-readings">
    <div className="between">
      <h2 id="key-readings">{tr(economy.name)} · {cached?(zh?'缓存读数':'Saved readings'):zh?'最新指标':'Latest indicators'}</h2>
      <a href={href+'&catalog=1'}>{zh?'查看全部指标':'All indicators'}<ArrowRight size={15}/></a>
    </div>
    {c&&l&&<div className="keyReadingGrid">
        <a href={href+'&metric='+c.indicator_id} className="readingLink">
          <span className="keyLabel"><SymbolMark metric={c.indicator_id}/>{tr(metrics[c.indicator_id].label)}<ChevronRight size={15}/></span>
          <span className="keyValue"><b data-direction={readingDirection(c.indicator_id,l.value)}>{l.value_display}{suffix(l.unit)}</b><time dateTime={l.period}>{tr(dateLabel(l.period,l.frequency))}</time></span>
          <span className="keyChange">{zh?'较上期':'Change'} <Change card={c}/></span>
        </a>
    </div>}
  </section>
}

export function Story({snapshot,ask,loading:fetching,recent:historyLink}:{recent:{current:string|null},ask:(q:string,example:string)=>void,snapshot:Snapshot,loading?:boolean}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const auto=params.get('story')==='home'||!params.size
  const home=auto||params.get('home')==='1'
  const scope=home?'&home=1':''
  // Keep a bare history entry tied to the verified selection it opened with.
  const bare=!params.size
  const saved=bare?(history.state?.rootStudy??lastStoryHref(snapshot.economies)):''
  useLayoutEffect(()=>{
    if(bare&&!history.state?.rootStudy)history.replaceState({...history.state,rootStudy:saved},'')
  },[bare,saved])
  const manual=bare&&saved!=='?story=jobs'
  const automatic=auto&&!manual
  const cut=params.get('topicEnd')
  const invalid=automatic&&!!params.size&&(['story','country','topicEnd'].some(k=>params.getAll(k).length>1)||
    params.has('year')||cut!==null&&(!validYear(cut)||cut>snapshot.retrieved.slice(0,4)))
  const input=studyInput(bare?new URLSearchParams(saved):params,snapshot.economies)
  const country=input.country
  const economy=snapshot.economies.find(e=>e.iso===country)
  const until=!invalid&&cut&&validYear(cut)&&cut<=snapshot.retrieved.slice(0,4)?Number(cut):
    !automatic&&homeStory(bare?new URLSearchParams(saved):params)==='jobs'?input.anchor||input.year||undefined:undefined
  const choices=useMemo(()=>economy?screen(economy,until):[],[economy,until])
  const winner=automatic&&choices[0]?.ready?choices[0].key:undefined
  const topic=winner??homeStory(params)??'jobs'
  const jobs=topic==='jobs'
  const {year:requested,path,anchor,resume}=automatic&&until&&jobs?studyInput(new URLSearchParams(storyHref(country,until)),snapshot.economies):input
  const lens=lensQuery(anchor,resume)
  const findings=jobs&&features.A
  const [revealed,reveal]=useState(params.get('layout')!=='partial')
  const [share,copy]=useState('')
  const name=economy?.name
  const headline=economy?.cards.find(c=>c.indicator_id==='unemployment_rate')?.latest
  const latest=headline?.period.slice(0,4)
  const windowed=!!(jobs&&path&&localFrozen(snapshot))
  const [attempt,retry]=useState(0)
  // Published editions need the checked timeline too. Only a local frozen
  // snapshot can answer a neighbouring year before the server confirms it.
  const historyRequested=!!(jobs&&path&&snapshot.frozen&&!snapshot.cached)
  const query=useQuery<JobsWindow>(jobs&&!invalid?path:null,queryId(snapshot),attempt,historyRequested)
  const mismatch=!!path&&jobs&&!query.loading&&!query.error&&(!query.data||!matchesJobs(query.data,snapshot,country,requested))
  const prior=useRef<JobsWindow|null>(null)
  const year=requested??(!mismatch&&query.data?query.data.year:
    windowed&&query.loading&&prior.current?.country===country?prior.current.latest_year??0:0)
  const valid=!!path&&(!jobs||!!year)
  const topicYears={...history.state?.topicYears}
  if(valid){
    const key=topic+'-'+country,end=params.get('topicEnd')??''
    topicYears[key]=requested??undefined
    if(jobs){
      topicYears[key+'-window']=lens
      topicYears[key+'-origin']=history.state?.jobOrigin
    }
    topicYears[key+'-mode']=!jobs&&params.getAll('topicMode').length===1&&params.get('topicMode')==='1'
    // The selected year is a cursor. Only the pinned endpoint determines the price base.
    topicYears[key+'-end']=!jobs&&params.getAll('topicEnd').length===1&&validYear(end)&&
      end<=snapshot.retrieved.slice(0,4)?Number(end):undefined
  }
  function tabHref(key:typeof topics[number]){
    const iso=economy?.iso??country
    // An untouched tab inherits a pinned window. A previously visited tab can
    // have an explicit "latest" (undefined) of its own, so test for presence.
    const id=key+'-'+iso
    const inherit=!Object.hasOwn(topicYears,id)&&until
    const selected=inherit?requested??(key==='jobs'?inherit:undefined):topicYears[id]
    const end=inherit||topicYears[id+'-end']
    const windowQuery=inherit&&selected<inherit?lensQuery(inherit,false):topicYears[id+'-window']
    return '?story='+key+'&country='+iso+scope+(Number.isInteger(selected)?'&year='+selected:'')+
      (key==='jobs'?windowQuery??'':'')+
      (key!=='jobs'&&Number.isInteger(end)&&validYear(String(end))?'&topicEnd='+end:'')+
      (key!=='jobs'&&topicYears[id+'-mode']===true?'&topicMode=1':'')
  }
  const error=mismatch?'Request failed. Check your selection.':query.error
  useLayoutEffect(()=>{
    if(!windowed||error||fetching)prior.current=null
    else if(query.data)prior.current=query.data
  },[windowed,error,fetching,query.data])
  const d=error?null:query.loading&&!fetching&&windowed?adjacentPair(prior.current,snapshot,country,year):query.data
  const historyData=query.loading&&windowed&&!fetching&&prior.current?.country===country&&
    prior.current.batch_id===snapshot.batch_id?prior.current:!error?query.data:null
  const loading=query.loading&&!d
  // Partial layout can show the headline, but only a revealed pair counts as read.
  const complete=d&&!d.issues.length&&d.inputs.length===4?d:null
  const reading=revealed?complete:null
  const confirmed=query.loading?null:reading
  // A failed read must not relabel or export a previous year as the new one.
  const lastReading=useRef<{data:JobsData,lens:string,origin?:number}|null>(null)
  const previous=error&&revealed?lastReading.current:null
  const trend=jobs&&valid&&revealed?jobTrendHref(country,year,Number(latest??year)):''
  const latestPair=d?.latest_year
  const lastYear=Math.max(laborWindow.last,latestPair??0)
  const [revision,setRevision]=useState(false)
  // A provisional pair cannot update the exposure or return histories.
  useLayoutEffect(()=>{
    if(confirmed)markRead(confirmed.country,confirmed.year)
  },[confirmed?.country,confirmed?.year])
  useLayoutEffect(()=>{
    if(!confirmed)return
    lastReading.current={data:confirmed,lens,origin:history.state?.jobOrigin}
    historyLink.current=rememberStory(confirmed.country,confirmed.year,requested===null,lens)
    try{
      const key='macropulse.reading.jobs.'+country+'.'+year
      const id=JSON.stringify(confirmed.inputs.map(r=>[r.value,r.vintage]))
      const prev=localStorage.getItem(key)
      setRevision(!!prev&&prev!==id)
      localStorage.setItem(key,id)
    }catch{setRevision(false)}
  },[confirmed,historyLink,requested,lens])
  function choose(y:number|null,iso=country,windowQuery='',origin?:number){
    const url=(y===null?'?story=jobs&country='+iso:storyHref(iso,y))+windowQuery+scope+(params.get('layout')==='partial'?'&layout=partial':'')
    if(url===location.search&&!error)return
    history.pushState({...history.state,jobOrigin:origin,restoreCompare:undefined},'',url)
    copy('')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  const selectedLink=requested===null?'?story=jobs&country='+country:storyHref(country,year)+lens
  const storyURL=location.origin+'/'+selectedLink+scope
  // Publish the same verified link in this render. A parent state update
  // would mount the entire dashboard a second time on every read.
  const recent=confirmed?selectedLink:historyLink.current
  const end=anchor||year
  function inspect(y:number,restore=false){
    if(y===year)return
    // Arrows and chart points inspect the same ten changes. Only cross an
    // edge by moving the window minimally. The slider sets its end directly.
    if(y>end||y<=end-10)return choose(y,country,y>end?'':lensQuery(y+9,false))
    const follow=resume||requested===null
    choose(y===end&&follow?null:y,country,y===end?'':lensQuery(end,follow),
      restore?undefined:history.state?.jobOrigin??year)
  }
  const actions=confirmed&&<div className="storyActions">
    <a className="storyAction" data-study-pair={storyHref(country,year)} href={verifyHref(country,year)}>{zh?'核对失业率差距':'Check the gap'}<ArrowRight size={18}/></a>
    <a className="storyTrend" data-study-pair={storyHref(country,year)} href={trend}><ChartNoAxesCombined size={17}/>{zh?'看失业率趋势':'View trend'}</a>
    {findings&&<a href="#discoveries">{zh?'继续发现':'More studies'} ↓</a>}
  </div>
  const context=valid&&findings&&revealed?<JobsContext country={country} year={year} end={end}
    data={confirmed?query.data:null} snapshot={snapshot}/>:null
  const examples=economy&&revealed&&<JobsExamples ask={ask} snapshot={snapshot}/>
  const local=['localhost','127.0.0.1','[::1]'].includes(location.hostname)
  const linkHint=local?(zh?'复制本机链接，仅在这台设备运行服务时可用':'Copy link for this device while the service is running'):(zh?'复制专题链接':'Copy study link')
  const more=economy&&revealed&&<Discoveries e={economy} candidates={jobs&&(!historyData||!decade(historyData,end).length)?choices.filter(c=>c.key!==topic):choices} auto={automatic} active={topic} cut={until}/>
  const controls=(<div className="storyPlace">
          <label className="storyCountry">
          {name&&<Flag iso={country}/>}
          <select aria-label={zh?'选择经济体':'Economy'} value={name?country:''} onChange={e=>{
            if(!automatic)return choose(path?requested:null,e.target.value,path?lens:'')
            history.pushState({},'','?story=home&country='+e.target.value+(until?'&topicEnd='+until:''))
            window.dispatchEvent(new PopStateEvent('popstate'))
          }}>
            {!name&&<option value="" disabled>—</option>}
            {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
          </select></label>
          {valid?<div className="yearButtons" role="group" aria-label={zh?'查看相邻年份':'Inspect adjacent years'}>
            <button type="button" aria-label={zh?'上一年':'Previous year'} disabled={year<=laborWindow.first} onClick={()=>inspect(year-1)}><ChevronLeft size={18}/></button>
            <span><span className="yearStart">{year-1} → </span>{year}</span>
            <button type="button" aria-label={zh?'下一年':'Next year'} disabled={year>=lastYear} onClick={()=>inspect(year+1)}><ChevronRight size={18}/></button>
          </div>:<span>—</span>}
        </div>)
  const timing=(valid&&revealed&&<div className="storyWindow">
          {!findings&&reading&&<span>{directionSummary(reading.direction,zh)}</span>}
          {requested===null&&latestPair?<strong>{zh?'最新可比年':'Latest shared years'}</strong>:
            latestPair?!(anchor&&resume)&&<a href={'?story=jobs&country='+country}>{zh?'本批最新同期 ':'Latest in batch '}{latestPair-1}–{latestPair}</a>:
              latestPair===null&&<span>{zh?'没有两组数据都可比的相邻年份。':'No consecutive years are comparable for both rates.'}</span>}
        </div>)
  if(invalid||!economy)return <p role="alert">{zh?'发现条件无效。':'Invalid discovery parameters.'} <a href="?story=home">{zh?'返回首页':'Home'}</a></p>
  return <article className="storySheet"  data-discovery={home||undefined} data-jobs-findings={findings||undefined}>
    {!location.search&&<FactorReturn snapshot={snapshot} home/>}
    {home&&revealed&&<Markets snapshot={snapshot} country={economy}/>}
    {automatic&&!winner&&<p role="status">{zh?'末期配对不足，请核对覆盖或换窗。':'No complete endpoint. Check coverage or change the window.'}</p>}
    <div className="marketFloor">
    <div className="feature">
    {revealed&&<div className="topicTabs" role="navigation" aria-label={zh?'首页专题':'Home studies'}>
      {topics.map((key,i)=><a key={key} aria-current={topic===key?'page':undefined} href={tabHref(key)}
        onClick={e=>{
          if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return
          e.preventDefault()
          if(key===topic&&!automatic)return
          const position={selector:'.topicTabs [aria-current=page]',y:window.scrollY}
          history.replaceState({...history.state,restoreCompare:position},'')
          const returns={...history.state?.studyPositions,[topic+'-'+country]:position}
          history.pushState({board:history.state?.board,jobGroup:history.state?.jobGroup,topicYears,jobOrigin:topicYears[key+'-'+country+'-origin'],
            studyPositions:returns,restoreCompare:returns[key+'-'+country]},'',e.currentTarget.search)
          window.dispatchEvent(new PopStateEvent('popstate'))
        }}>{(zh?['就业','通胀','增长','利率']:['Jobs','Prices','Growth','Rates'])[i]}</a>)}
      {home&&<span id="resume-slot"/>}
    </div>}
    {!jobs?<Suspense fallback={<Loading kind="study"/>}>
      {fetching&&topic==='rates'?<Loading kind="study" label={zh?'读取利率…':'Loading rates…'}/>:<TopicStudy ask={ask} key={topic} snapshot={snapshot} economy={economy} topic={topic} home={home}/>}
      {revealed&&<ResumeStudy snapshot={snapshot}/>}
      {more}
      <div className="storyStamp"><DefaultPage/></div>
    </Suspense>:<>
    <div className="storyMeta">
      <span><span>{requested===null?(zh?'本批最新':'Batch latest'):resume?(zh?'跟随本批窗末':'Follow batch'):(zh?'本批回看':'Fixed year')}<small className="batchDate">{zh?'读取 ':'Read '}{snapshot.retrieved?.slice(0,10)||'—'}</small></span>{valid&&<span className="storyDate">· {tr(name!)} {year-1}–{year}</span>}</span>
      <span className="storyRule"/>
      <a className="storyCatalog" href={'?page=overview&country='+country+'&metric=gdp_real_growth&catalog=1'}>
        {zh?'查其他指标':'All indicators'}<ArrowRight size={15} aria-hidden="true"/>
      </a>
      <button disabled={!confirmed} title={linkHint} aria-label={share==='ok'?(zh?'已复制':'Copied'):linkHint}
        onClick={async()=>{try{await navigator.clipboard.writeText(storyURL);copy('ok')}catch{copy(storyURL)}}}>
        {share==='ok'?<Check size={15}/>:<Link2 size={15}/>}{share==='ok'?(zh?'已复制':'Copied'):local?(zh?'复制本机链接':'Copy local link'):(zh?'复制链接':'Copy link')}
      </button>
    </div>
    {share&&share!=='ok'&&<input aria-label={zh?'专题链接':'Study link'} readOnly value={share} onFocus={e=>e.target.select()}/>}
    {confirmed&&revision&&<p role="status" className="notice">{zh?'上次阅读后，原值或资料版本已更新。请重新核对差距。':'Inputs or vintage changed since your last visit. Recheck the gap.'}</p>}
    {findings&&revealed&&<>
      <div className="jobsParams">{controls}{requested!==null&&timing}</div>
      {loading&&!historyData?<Loading kind="study" label={zh?'核对失业率…':'Checking unemployment…'}/>:<>
        <JobsFinding data={reading} name={name?tr(name):country} loading={loading}>
          <button id="study-ask" data-ask={!query.loading&&!fetching&&d?JSON.stringify({country,year,end,topic,follow:resume||requested===null,batch:snapshot.batch_id}):undefined} onClick={()=>ask('','quick')}>{zh?'提问':'Ask'}</button>
          {confirmed&&query.data&&<SaveStudy key={country+year+'-'+end} snapshot={snapshot} topic="jobs" country={country} year={year} end={end} follow={resume||requested===null} jobs={query.data}/>}
        </JobsFinding>
        {!reading&&d&&!query.loading&&<div className="jobTools">
          <button id="study-ask" data-ask={JSON.stringify({country,year,end,topic,follow:resume||requested===null,batch:snapshot.batch_id})} onClick={()=>ask('','quick')}>{zh?'提问':'Ask'}</button>
          <a href="#missing-values">{zh?'核对已知值及缺口':'Check available values and gaps'}</a></div>}
        {query.loading&&reading&&<small role="status">{zh?'核实中…':'Confirming…'}</small>}
        {valid&&<JobsHistory data={historyData} origin={history.state?.jobOrigin} follow={resume||requested===null} end={end} selected={year} snapshot={snapshot} loading={query.loading} confirmed={!!d&&!query.loading&&!fetching}
          select={inspect} setEnd={choose}>{actions}
          {d&&!fetching&&!query.loading&&<a className="matchLink" id="jobCross" href={crossHref(country,year,'pair','',lens,snapshot.batch_id)}>
            {zh?'比较两组变化':'Compare both rates'} <span>{year} · {zh?'其他经济体':'Other economies'} →</span>
          </a>}</JobsHistory>}
      </>}
      <ResumeStudy snapshot={snapshot}/>
      <div className="nearby">{context}{examples}</div>

    </>}
    <div key="hero" className="storyHero" data-partial={!revealed}>
      <div className="storyCopy">
        {(!findings||!revealed)&&controls}
        {(!findings||!revealed)&&<h1 tabIndex={-1}>{headlinePrompt(complete?.changes.headline,zh)}<br/>{zh?'青年也一样吗？':'What about young people?'}</h1>}
        {!findings&&timing}
        <div className="storySummary" aria-live="polite">
        {!findings&&reading&&jobsAnswer(reading.changes,zh,false)}
        {!findings&&actions}
        {(complete||findings&&!!d?.available_inputs?.length)&&!revealed&&<button className="storyAction" onClick={()=>reveal(true)}>{zh?'展开青年数据':'Reveal youth data'}<ArrowRight size={19}/></button>}
        </div>
      </div>
      <div className="storyPlot" id="missing-values" tabIndex={-1} aria-busy={loading}>
        {loading&&findings&&!historyData&&revealed?null:valid?<LaborFigure data={findings?d:complete} year={year} choose={choose} partial={!revealed} loading={loading} alignedByDefault={findings}/>:loading&&<p role="status">{zh?'正在核对四个年值…':'Checking the four observations…'}</p>}
        {!complete&&!loading&&
          <div role="alert"><p>{!path?(zh?'链接的国家或年份无效，请重新选择。':'Invalid or repeated economy or year. Choose again.'):error?tr(error):zh?'这组年份缺少同来源、同版本的可比数据。没有用其他年份补齐。':'A comparable pair of years from one source and vintage is unavailable.'}</p>
          {path&&<button className="secondary retryJobs" onClick={()=>retry(n=>n+1)}>{zh?'重新核对':'Retry'}</button>}
          {previous&&<div className="storyEvidence">
            <p>{zh?'上次成功读取的失业率':'Last available unemployment rates'} · {previous.data.country} · {previous.data.year-1}–{previous.data.year}</p>
            <button onClick={()=>choose(previous.data.year,previous.data.country,previous.lens,previous.origin)}>{zh?'回到已核实年份':'Return to verified year'}</button>
            <JobsValues year={previous.data.year} inputs={previous.data.inputs} gaps={previous.data.gaps}/>
            <small>{zh?'资料读取时间':'Data retrieved'} · {previous.data.retrieved} · {previous.data.batch_id.slice(0,12)}</small>
          </div>}
          {!findings&&d?.issues.some(i=>i.reason==='vintage'||i.reason==='conflict')&&<p>{zh?'原始版本不明或存在冲突，未推算。':'Unverified or conflicting versions. No estimate produced.'}</p>}
          {findings&&d?<JobsIssues issues={d.issues}/>:d?.issues.map(i=><p key={i.indicator_id+i.period}>{i.indicator_id} · {i.period} · {i.reason}</p>)}
          <a className="secondary" href={'?story=jobs&country='+economy.iso}>{zh?'看最新可比年':'Latest comparable pair'}</a></div>}
        {findings&&revealed&&d&&d.issues.length>0&&<JobsAvailable data={d}/>}
      </div>
    </div>
    {findings&&more}
    <div className="storyStamp">
      {(!findings||complete)&&<span>{zh?'世界银行 · ILO 模型估计':'World Bank · ILO model estimates'}{complete?(zh?' · 来源版本 ':' · Vintage ')+(complete.inputs[0].vintage||'—'):''}</span>}
      {findings?(complete&&<span>{zh?'上游版本未锁定':'Upstream vintage unpinned'}</span>):
        <span>{!localFrozen(snapshot)&&(snapshot.frozen||snapshot.cached?tr(snapshotLabel(snapshot)):zh?'历史资料':'Historical data')+' · '}{snapshot.revision?(zh?'批次已锁定':'Pinned'):(zh?'上游版本未锁定':'Upstream unpinned')}</span>}
      <DefaultPage/>
    </div>
    {economy&&valid&&revealed&&<div className="storyTypes">
      {findings?headline&&<span className="storyHeadlineReading">
        {snapshot.cached||snapshot.frozen?(zh?'总体失业率 · 存档最新读数':'Overall unemployment · latest in archive'):
          (zh?'总体失业率 · 最新指标':'Overall unemployment · latest reading')} <time dateTime={headline.period}>{tr(dateLabel(headline.period,headline.frequency))}</time> <b>{headline.value.toFixed(3)}{suffix(headline.unit)}</b>
      </span>:<span>{zh?'专题 ':'Study '}{year-1}–{year}{latest&&(' · '+(zh?'总体最新 ':'Latest headline ')+latest)}</span>}

      <a href={trend}>{zh?'查失业率':'Explore unemployment'}</a>
      <a href={'?page=comparison&country='+country+'&metric=unemployment_rate'}>{zh?'跨国比较':'Compare economies'}</a>
      {reading&&<a href="#jobs-why">{zh?'为什么两组走势不同？':'Why might the rates differ?'}</a>}
    </div>}
    </>}
    {jobs&&reading&&<StoryReading d={reading} snapshot={snapshot} findings={findings}/>}
    </div>
    {economy&&valid&&revealed&&<MacroBoard related={<>{context}{examples}</>} jobs={findings} key={country+topic} snapshot={snapshot} country={country}/>}
    </div>
    {!home&&economy&&revealed&&<Markets snapshot={snapshot} country={economy}/>}
    {economy&&valid&&revealed&&<KeyReadings economy={economy} cached={snapshot.cached}/>}

    {!jobs&&examples&&<div className="nearby">{examples}</div>}
    {recent&&(!jobs||recent!==selectedLink)&&recent!=='?story=jobs'&&<a className="lastJob" href={recent}>{zh?'继续上次就业研究':'Resume jobs study'} · {new URLSearchParams(recent).get('country')} {new URLSearchParams(recent).get('year')}</a>}
    <WeeklyLink/>
    <div className="storyEnd"><a href={'?page=overview&metric='+({jobs:'unemployment_rate',prices:'cpi_inflation',rates:'policy_rate_international',growth:'gdp_real_growth'}[topic])+'&country='+country}>{zh?'直接查数':'Browse indicators'}<ArrowRight size={15}/></a>
      <a className="classicLink" href={jobs&&location.search&&valid?'/classic/?'+new URLSearchParams({origin:'story',country,year:String(year)}):'/classic/'}>{zh?'经典界面':'Classic dashboard'}</a></div>
    {localFrozen(snapshot)&&<small>{tr(snapshotLabel(snapshot))} · {snapshot.retrieved.slice(0,10)}
      {query.loading&&d&&<span role="status">{zh?' · 正在核对批次…':' · Checking the batch…'}</span>}
    </small>}
  </article>
}
