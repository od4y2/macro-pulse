import { useMeasureChoices, PlanChoice } from './MeasureOptions.tsx'
import { canFit } from './paired/pairReading.ts'
import { MeasureNote } from './MeasureNote.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { useEffect, useRef, useState } from 'react'
import { BookOpen, ChevronDown, Play, SlidersHorizontal } from 'lucide-react'
import { useQuery } from '../shared/api.ts'
import { queryId, metrics, dateLabel, type Metric } from '../shared/model.ts'
import './research.css'
import './studio.css'
import { useFields } from '../shared/route.ts'
import { reviewRoute } from './Review.tsx'
import { studyHref } from './studyLinks.ts'
import { pairWindowHint, visitSection } from './StudyFields.tsx'
import { type LabProps, type Settings, type Preset, type Study, type StartAnchor } from './researchTypes.ts'
import { Status, SourceAudit } from './StudyDisplay.tsx'
import { caseCatalogs } from './caseCatalogs.ts'
import { Result } from './paired/PairResults.tsx'

function setup(p:Preset):Settings {
  return {mode:p.mode,x:p.x_indicator,y:p.y_indicator,tx:p.x_transform,ty:p.y_transform,
    lag:String(p.lag_steps),annual:p.aggregation?'1':''}
}
const presetTopics:Record<string,[string,string]>={
  phillips:['失业率与通胀','Unemployment & inflation'],
  okun:['GDP 增速与失业率变化','Growth & unemployment change'],
  policy_rate:['美国利率与通胀','US rates & inflation'],
  financial_inclusion:['上网率与账户拥有率','Internet use & bank accounts'],
}
function Lab({snapshot,filter,openStudy,openCases,action}:LabProps) {
  const {tr,zh}=useLanguage()
  const [country,chooseCountry]=useState(filter.country)
  const [dates,setDates]=useState(false)
  const [more,setMore]=useState(false)
  const [mobile,setMobile]=useState(false)
  const economy=snapshot.economies.find(e=>e.iso===country)
  const [settings,run]=useFields('study',['x','y','yCountry','tx','ty','mode','lag','peers','annual','start','end','windows','bandwidth','common','other','retry'])
  const [draft,edit]=useState<Settings>({})
  const [registry,register]=useState<Pick<Study,'presets'|'transforms'>|null>(null)
  const query=new URLSearchParams({...settings,country:filter.country})
  const {data:d,error,loading}=useQuery<Study>('/api/research?'+query,queryId(snapshot))
  const params=new URLSearchParams(location.search)
  useEffect(()=>{if(d?.cases)caseCatalogs.set(snapshot,d.cases)},[d,snapshot])
  const guided=params.get('fromPair')==='1' && settings.mode==='time_series'
  // A guide hand-off or submitted plan lands on the result. Panel updates keep their own context.
  const destination=useRef(settings.mode?'study-next':'')
  const handled=useRef<LabProps['action']>(undefined)
  useEffect(()=>{
    if(action&&['ask','cases','factors'].includes(action.target)){
      destination.current=''
      return
    }
    if(action&&action!==handled.current){
      if(loading)return
      handled.current=action
      destination.current=''
      if(error||d?.notice)visitSection('study-status')
      else if(action.target==='report')visitSection('study-save')
      else{
        document.getElementById('study-next')?.focus({preventScroll:true})
        window.scrollTo(0,0)
      }
      return
    }
    if(loading || !destination.current)return
    if(destination.current==='study-next'&&!error&&!d?.notice)setMobile(false)
    visitSection(error || d?.notice?'study-status':destination.current)
    destination.current=''
  },[d,error,loading,settings,action])
  const active=registry?{...setup(registry.presets[0]),...settings}:settings
  function matches(plan:Settings){
    if(plan.mode==='time_series'&&country!==filter.country)return false
    return ['mode','x','y','yCountry','tx','ty','lag','annual','start','end','peers'].every(k=>(plan[k]??'')===(active[k]??''))
  }
  function submit(plan:Settings){
    if(plan.mode==='time_series'&&country!==filter.country){
      openStudy(studyHref(country,plan))
      return
    }
    if(d && !d.notice && matches(plan)){
      setMobile(false)
      requestAnimationFrame(()=>visitSection('study-next'))
      return
    }
    destination.current='study-next'
    if(history.state?.pairOrigin)history.replaceState({...history.state,pairOrigin:undefined},'')
    run(error||d?.notice?{...plan,retry:String(Date.now())}:plan)
  }
  function updatePanel(patch:Settings){
    destination.current='windows' in patch?'study-periods':'study-lags'
    run({...settings,...patch})
  }
  if(d && !registry) {
    register({presets:d.presets,transforms:d.transforms})
    const {mode,x,y,yCountry,tx,ty,lag,annual,start,end,peers}= {...setup(d.presets[0]),...settings}
    edit({mode,x,y,tx,ty,lag,annual,start:start??'',end:end??'',...(peers===undefined?{}:{peers}),...(yCountry?{yCountry}:{})})
  }
  const cross=draft.mode==='cross_section'
  const dual=!cross&&draft.yCountry!==undefined
  const other=dual?snapshot.economies.find(e=>e.iso===draft.yCountry):undefined
  const choices=snapshot.economies.map(e=>({value:e.iso,label:tr(e.name)}))
  const measures=useMeasureChoices(cross?undefined:economy)
  const yMeasures=useMeasureChoices(other)
  function sampleMode(value:string){
    const next:Settings={...draft,mode:value==='dual'?'time_series':value}
    if(value==='dual')next.yCountry=''
    else delete next.yCountry
    edit(next)
  }
  function field(name:string){
    return {value:draft[name]??'',onChange:(e:{target:{value:string}})=>edit({...draft,[name]:e.target.value})}
  }
  function applyPreset(key:string){
    const p=registry?.presets.find(p=>p.key===key)
    if(!p)return
    const values=setup(p)
    if(key==='policy_rate'&&country!=='USA'&&snapshot.economies.some(e=>e.iso==='USA')){
      openStudy(studyHref('USA',values))
      return
    }
    edit(values)
    submit(values)
  }
  const peers=draft.peers===undefined?snapshot.economies.map(e=>e.iso):draft.peers.split(',').filter(Boolean)
  const plan:Settings=cross?{...draft,lag:'0'}:{...draft}
  if(!cross)delete plan.peers
  const warning=!dual?'':!other||other.iso===country?(zh?'请为 Y 选择另一个经济体。':'Choose a different economy for Y.'):
    plan.x===plan.y?(zh?'同一指标请使用跨国比较。':'Use country comparison for a single measure.'):
    [plan.x,plan.y].includes('gdp_real_level')?(zh?'跨国配对请选择实际 GDP 增速。':'Select real GDP growth for cross-country pairs.'):
    !economy?.cards.some(c=>c.indicator_id===plan.x&&c.latest)||!other.cards.some(c=>c.indicator_id===plan.y&&c.latest)?
      (zh?'请为各国选择有数据的指标。':'Choose an available measure for each economy.'):''
  const pending=registry && (!matches(plan)||dual&&!other)
  const labels:Record<string,string>=zh?
    {country:'经济体',yCountry:'Y 经济体',mode:'样本类型',x:'X',y:'Y',tx:'X 变换',ty:'Y 变换',start:'起点',end:'截止',lag:'滞后',annual:'年均值',peers:'经济体组'}:
    {country:'Economy',yCountry:'Y economy',mode:'Sample',x:'X',y:'Y',tx:'X transform',ty:'Y transform',start:'Start',end:'End',lag:'Lag',annual:'Annual mean',peers:'Group'}
  const edits=Object.entries(labels).flatMap(([k,label])=>{
    const before=k==='country'?filter.country:active[k]||''
    const after=k==='country'?(cross?filter.country:country):plan[k]||''
    const display=(value:string)=>{
      if(k==='annual')return value==='1'?(zh?'开':'On'):(zh?'关':'Off')
      if(k==='yCountry')return value||(zh?'同 X':'Same as X')
      if((k==='x'||k==='y')&&Object.hasOwn(metrics,value))return tr(metrics[value as Metric].label)
      if(k==='tx'||k==='ty')return tr(registry?.transforms[value]??value)
      if(k==='mode')return value==='cross_section'?(zh?'跨经济体':'Cross section'):(zh?'时间序列':'Time series')
      return value||tr('All')
    }
    return before===after?[]:[label+' · '+display(before)+' → '+display(after)]
  })
  // Store only the public settings and aggregate reference in this navigation
  // entry. A normal run or a new batch must not inherit an old comparison.
  const signature=JSON.stringify([snapshot.batch_id,filter.country,...['mode','x','y','yCountry','tx','ty','lag','annual','end'].map(k=>active[k]||'')])
  const original=history.state?.pairOrigin as StartAnchor|undefined
  const baseline=original?.signature===signature&&original.initial.start!==settings.start?original:undefined
  function recheck(start:string){
    if(!d||pending||!canFit(d.points)||typeof d.fit.pearson_r!=='number')return
    const dates=d.points.map(p=>p.y_period).sort()
    const anchor=baseline??{signature,initial:settings,n:d.points.length,r:d.fit.pearson_r,first:dates[0],last:dates.at(-1)!}
    openStudy(studyHref(filter.country,{...settings,...plan,start}))
    history.replaceState({...history.state,pairOrigin:anchor},'')
  }
  const preset=dual?undefined:registry?.presets.find(p=>Object.entries(setup(p)).every(([k,v])=>plan[k]===v))
  const activeDates=[draft.start||'',draft.end||'']
  const years=!pending&&d?.points?.length&&!cross
    ?[...new Set(d.points.map(p=>p.y_period))].sort().filter((_,i,a)=>!i||i===a.length-1).map(p=>tr(dateLabel(p,d.frequency))).join(' – ')
    :activeDates.some(Boolean)?activeDates.map(v=>v||'…').join(' – '):tr('All')
  const hasResult=d&&!d.notice
  function editDraft(){
    setMobile(true)
    if(['start','end'].some(k=>(active[k]??'')!==(plan[k]??'')))setDates(true)
    if(['tx','ty','lag','annual'].some(k=>(active[k]??'')!==(plan[k]??'')))setMore(true)
    requestAnimationFrame(()=>visitSection('study-setup'))
  }
  return <div className="mpLab researchLab">
    {registry&&<section className="studySetup" data-expanded={mobile||!hasResult} id="study-setup" tabIndex={-1}>
      <button type="button" className="mobilePlan" aria-expanded={mobile||!hasResult} disabled={!hasResult} onClick={()=>setMobile(!mobile)}>
        <SlidersHorizontal size={15}/><span>{zh?'研究条件':'Study settings'} · {cross?(zh?'跨经济体':'Cross section'):dual?country+' / '+(draft.yCountry||'…'):country}
          {pending&&(zh?' · '+edits.length+' 项待应用':' · '+edits.length+' pending')}
          <small>{years} · {plan.tx==='level'&&plan.ty==='level'?(zh?'均为原值':'Levels'):
            'X '+tr(registry.transforms[plan.tx]??plan.tx)+' / Y '+tr(registry.transforms[plan.ty]??plan.ty)}
            {!cross&&(plan.lag==='0'?(zh?' · 同期':' · Same period'):(zh?' · 滞后 ':' · Lag ')+plan.lag)}</small>
        </span>
        <ChevronDown size={15}/>
      </button>
      <div className="planBody">
        <details className="themePresets">
          <summary><span>{zh?'研究主题':'Study topic'}</span>
            <strong>{preset?tr(preset.label):zh?'自定义配对':'Custom pair'}<ChevronDown size={17}/></strong>
          </summary>
          <div className="studyPresets">{registry.presets.map(p=><button type="button" key={p.key}
            aria-pressed={preset===p} onClick={e=>{
              e.currentTarget.closest('details')!.open=false
              applyPreset(p.key)
            }}>
            {tr(p.label)}<small>{presetTopics[p.key]?.[zh?0:1]}</small>
          </button>)}</div>
        </details>
        <form id="study-fields" className="studyFields" tabIndex={-1} onSubmit={e=>{
          e.preventDefault()
          if(warning)return
          if(!pending&&hasResult&&!more&&!dates){
            setMore(true);setDates(true)
            requestAnimationFrame(()=>document.querySelector<HTMLInputElement>('#study-fields input[type=date]')?.focus())
            return
          }
          edit(plan)
          submit(plan)
        }}>
          <div className="studySample">
            <PlanChoice id="plan-mode" label={zh?'样本':'Sample'} value={dual?'dual':draft.mode} onChange={e=>sampleMode(e.target.value)} choices={[
              {value:'time_series',label:zh?'时间序列':'Time series'},
              {value:'dual',label:zh?'跨国配对':'Cross-country pair'},
              {value:'cross_section',label:tr("Cross-section")},
            ]}/>
            {!cross&&<PlanChoice id="plan-country" label={(dual?'X · ':'')+tr("Economy")} flag={country} value={country}
              onChange={e=>chooseCountry(e.target.value)} choices={choices}/>}
            {dual&&<PlanChoice id="plan-y-country" label={labels.yCountry} flag={draft.yCountry} {...field('yCountry')}
              choices={draft.yCountry?choices:[{value:'',label:zh?'请选择':'Choose'},...choices]}/>}
            {cross && <fieldset><legend>{tr("Economies at a common period")}</legend>
              {snapshot.economies.map(e=><label className="labCheck" key={e.iso}>
                <input type="checkbox" checked={peers.includes(e.iso)} onChange={event=>edit({...draft,peers:
                  (event.target.checked?[...peers,e.iso]:peers.filter(c=>c!==e.iso)).join(',')})}/>{e.iso}</label>)}
            </fieldset>}
          </div>
          <button type="button" className="lineField" aria-expanded={dates} onClick={()=>setDates(!dates)}>
            {zh?'时段':'Dates'}<b>{years}</b><ChevronDown size={14}/>
          </button>
          <div hidden={!dates} inert={!dates} className="extraFields">
            <label>{tr("Y from")}<input type="date" {...field('start')}/></label>
            <label>{tr("Y through")}<input type="date" {...field('end')}/></label>
            <small>{cross?(zh?'按 Y 的日期配对，留空使用所有可用期间。':'Use Y dates. Leave blank for all available periods.'):pairWindowHint(plan,zh)}</small>
          </div>
          <h3>{zh?'指标配对':'Measures'}</h3>
          {['x','y'].map(k=><PlanChoice key={k} id={'plan-'+k} choices={dual&&k==='y'?yMeasures:measures} {...field(k)}
            label={zh?(k==='x'?'横轴 X':'纵轴 Y'):k.toUpperCase()+' axis'}/>)}
          <button type="button" className="lineField adjust" aria-expanded={more} onClick={()=>setMore(!more)}>
            {zh?'变换与滞后':'Transforms'}<b>{plan.tx==='level'&&plan.ty==='level'&&!plan.annual?(zh?'原值':'Levels'):(zh?'已变换':'Adjusted')}
            {cross?'':plan.lag==='0'?(zh?' · 同期':' · No lag'):(zh?' · 滞后 ':' · Lag ')+plan.lag}</b><ChevronDown size={14} aria-hidden="true"/>
          </button>
          <div hidden={!more} inert={!more} className="extraFields">
            {['x','y'].map(k=><label key={k}>{k.toUpperCase()} {tr("transform")}<select {...field('t'+k)}>
              {Object.entries(registry.transforms).map(([key,label])=><option key={key} value={key}>{tr(label)}</option>)}
            </select></label>)}
            {!cross&&<label>{tr("Calendar lag")}<input type="number" required min={0} max={120} onInvalid={e=>{
              setMore(true)
              const lag=e.currentTarget
              requestAnimationFrame(()=>lag.focus())
            }} {...field('lag')}/></label>}
            <label className="labCheck"><input type="checkbox" checked={draft.annual==='1'}
              onChange={e=>edit({...draft,annual:e.target.checked?'1':''})}/>{tr("Annual mean for mixed frequencies")}</label>
            {draft.x!==filter.metric&&draft.y!==filter.metric&&<button type="button" className="useMetric" onClick={()=>edit({...draft,x:filter.metric})}>{tr("Use")} {tr(metrics[filter.metric].label)} {tr("as X")}</button>}
          </div>
          <div className="studySubmit" data-pending={pending||undefined}>
            {warning&&<p role="status">{warning}</p>}
            <button className="labPrimary" disabled={loading||!!warning||(cross&&!peers.length)}>
              {pending||!hasResult?<><Play size={14}/>{tr("Run study")}</>:more||dates?(zh?'查看当前结果':'View current result'):
                <>{zh?'调整研究条件':'Edit study settings'}<SlidersHorizontal size={14}/></>}
            </button>
            {pending&&<button type="button" onClick={()=>{chooseCountry(filter.country);edit(active)}}>{zh?'撤销修改':'Discard edits'}</button>}
            <MeasureNote economies={snapshot.economies.filter(e=>cross?peers.includes(e.iso):country===e.iso||e===other)}
              cross={cross} axes={[draft.x,draft.y]} countries={dual?[country,draft.yCountry]:undefined}/>
          </div>
        </form>
        <div className="planLinks"><button type="button" onClick={openCases}><BookOpen size={14}/>{zh?'案例报告':'Case reports'}</button>
          <a href={reviewRoute}>{zh?'复核 ZIP':'Verify ZIP'}</a></div>
      </div>
    </section>}
    <article className="studyArticle">
    {(loading || error || d?.notice) && <div id="study-status" tabIndex={-1}>
      <Status loading={loading} error={error}/>
      {error && <button className="secondary" onClick={()=>{run({retry:String(Date.now())});if(registry)edit(setup(registry.presets[0]))}}>{tr("Reset study")}</button>}
      {d?.notice && <><p className="notice" role="status">{tr(d.notice)}</p><SourceAudit data={d}/></>}
    </div>}
    {d && !d.notice && <Result study={d} settings={settings} country={filter.country} snapshot={snapshot} pending={!!pending} guided={guided} apply={updatePanel}
      edits={edits} editDraft={editDraft} recheck={recheck} baseline={baseline}
      restore={()=>{if(baseline&&!pending)openStudy(studyHref(filter.country,baseline.initial))}}/>}
    </article>
  </div>
}

export function Research(props:LabProps){
  const {zh}=useLanguage()
  const params=new URLSearchParams(location.search)
  const countries=params.getAll('country')
  if(countries.length>1||countries.some(raw=>raw.toUpperCase()!==props.filter.country))
    return <p className="notice" role="alert">{zh?'该研究的经济体未能唯一匹配，请重新选择。':'The study economy could not be uniquely matched. Choose it again.'} <a href="?page=research&guide=1">{zh?'核对方案':'Review setup'}</a></p>
  return <Lab {...props} key={props.snapshot.batch_id}/>
}
