import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { useLanguage } from '../../shared/Language.tsx'
import { features } from '../../shared/features.ts'
import { okunHref, validWindow } from '../okun.ts'
import { metrics, type Snapshot } from '../../shared/model.ts'
import { comparisonPlan, comparisonHref, presetPlan, studyHref, type Draft, type Plan, type Preset } from '../studyPlan.ts'
import { explainMetric } from '../IndicatorPlan.tsx'
import { Country, pairWindowHint } from '../StudyFields.tsx'
import { MeasureOptions } from '../MeasureOptions.tsx'
import { PairedStudy, PairSteps, type ComparisonReading } from './PairedStudy.tsx'
import { inspectPair, type PairIssue } from './pairEligibility.ts'

const issues:Record<PairIssue,[string,string]>={
  country:['请补选一个经济体。','Choose an economy to continue.'],
  second:['请为第二个指标选择另一个经济体。','Choose a different economy for the second measure.'],
  missing:['只识别到一项，请补选第二个指标再比较。','One measure identified. Select a second measure to compare.'],
  same:['请选两个不同的指标。','Choose two different measures.'],
  peers:['至少选择两个经济体。','Choose at least two economies.'],
  source:['美国月度 FEDFUNDS 口径未通过核对，请检查经济体与指标。','US monthly FEDFUNDS unavailable. Review the economy and indicators.'],
  unavailable:['所选范围缺少该指标。','An indicator is unavailable in this selection.'],
  currency:['跨国不能直接比较不变价本币 GDP。','Constant local currency levels cannot be pooled across economies.'],
  units:['百分点变化需要百分比指标。','Percentage-point changes require a percentage series.'],
  frequency:['频率不兼容。若一项为年度指标，请选择年均值。','For mixed frequencies, use annual means when one indicator is annual.'],
  order:['开始日期不能晚于结束日期。','Start must precede or equal end.'],
  yearly:['逐年变化需要年度指标。请取消逐年变化或更换指标。','Yearly changes require an annual measure. Uncheck yearly changes or change a measure.'],
}
const transforms={level:'Level (raw)',yoy:'Year-over-year % change',pp_change:'Percentage-point change (1 step)'}

type Props<T extends Preset|'comparison'>={snapshot:Snapshot,draft:Draft & {topic:T}}

function usePairForm({snapshot,draft}:Props<Preset|'comparison'>){
  const {zh}=useLanguage()
  const [country,choose]=useState(draft.country)
  const [plan,set]=useState(()=>draft.topic==='comparison'?comparisonPlan(draft):presetPlan(draft.topic,draft.period))
  const [accepted,accept]=useState(false)
  const {rate,rateOK,issue,...selection}=inspectPair(snapshot.economies,country,plan,draft.topic)
  const comparison=draft.topic==='comparison'
  const ready=!issue && (!rate || accepted)
  const warning=issue && issues[issue][zh?0:1]

  function changeCountry(value:string){
    choose(value)
    accept(false)
  }
  function change(key:string,value:string){
    const measure=key==='x'||key==='y'
    const reset:Plan=measure && comparison ? {annual:'',['t'+key]:'level'} : {}
    set({...plan,...reset,[key]:value})
    if(measure || key==='yCountry')accept(false)
  }
  function field(key:string) {
    return {value:plan[key]??'',onChange:(e:{target:{value:string}})=>change(key,e.target.value)}
  }
  const rateControl=rate && <label className="labCheck">
    <input type="checkbox" required disabled={!rateOK} checked={accepted} onChange={e=>accept(e.target.checked)}/>
    {comparison ? (zh?'确认使用美国月度联邦基金有效利率（FRED · FEDFUNDS）。':'Use monthly US FEDFUNDS.') :
      (zh?'确认使用美国月度联邦基金有效利率（FRED · FEDFUNDS），不替换为 BIS 目标中点。':'Use the US monthly effective federal funds rate (FRED · FEDFUNDS). No BIS target midpoint substitution.')}
  </label>
  return {selection,country,choose,changeCountry,plan,set,change,field,ready,warning,rateControl,accept}
}

export function ComparisonForm({snapshot,draft}:Props<'comparison'>){
  const {tr,zh}=useLanguage()
  const {selection,country,choose,changeCountry,plan,set,change,field,ready,warning,rateControl,accept}=usePairForm({snapshot,draft})
  const {dual,second,economy,other,x,y,mixed,rates}=selection
  const [run,confirm]=useState(0)
  const [previous,remember]=useState<ComparisonReading>()
  const params=new URLSearchParams(location.search)
  const refs=params.getAll('pairRef')
  // A missing pairChanges flag would silently turn the annual change into a level.
  const end=params.get('topicEnd'),level=params.get('topicMode')
  const broken=(end!==null||level!==null)&&(
    refs.length!==1||params.getAll('topicEnd').length!==1||params.getAll('topicMode').length>1||
    (level!==null&&level!=='1')||params.get('pairChanges')!==(level?null:'y')||
    params.get('pair')!=='gdp_real_growth,unemployment_rate'||params.has('pairMean')||params.has('yCountry')||
    params.get('pairTo')!==end||params.get('pairFrom')!==String(Number(end)-9))
  const outdated=broken||refs.length>1||refs.length===1&&refs[0]!==snapshot.batch_id
  function toggleCountries(){
    const next={...plan}
    if(dual)delete next.yCountry
    else next.yCountry=''
    set(next)
    accept(false)
    confirm(0)
  }
  function swap(){
    if(dual)choose(second)
    set({...plan,x:plan.y,y:plan.x,tx:plan.ty,ty:plan.tx,...(dual?{yCountry:country}:{})})
    confirm(0)
  }
  function apply(changes?:boolean,prior?:ComparisonReading,dates?:{start:string,end:string}){
    if(outdated || !ready || (changes && !rates))return
    const tx=changes?'pp_change':'level'
    const active={...plan,...dates,...(changes===undefined?{}:{tx,ty:tx}),annual:mixed?plan.annual:''}
    remember(prior)
    set(active)
    history.replaceState(history.state,'',comparisonHref(country,active))
    confirm(n=>n+1)
  }
  return <div className="pairPlan">
    {!run && <PairSteps/>}
    <div className="guideTitle">
      <h2 id="pair-setup" tabIndex={-1}>{dual?(zh?'跨国指标配对':'Pair measures across economies'):
        (economy?tr(economy.name)+' · ':'')+(zh?'两项指标的同期关系':'Compare two measures over time')}</h2>
      {!run && <span className="guideTag">{zh?'待确认':'Awaiting confirmation'}</span>}
    </div>
    <p>{zh?'只比较两项都有记录的同期数据。可更换指标，年份留空使用全部共同期间。':'Only periods with both values enter the comparison. Edit the measures or leave years blank for all shared periods.'}</p>
    {outdated&&<p role="alert">{broken?(zh?'原专题的年份或变换不完整，请核对重选。':'The original dates or transformations are incomplete. Review the setup.'):zh?'与原专题的数据批次不符，未沿用旧答案。':'The source batch changed. Previous results were not reused.'}
      <a href={comparisonHref(country,plan)}>{zh?'按本批次重选':'Review using this batch'}</a></p>}
    <form onInput={()=>confirm(0)} onSubmit={event=>{event.preventDefault();apply()}}>
      <div className="guideGrid">{['x','y'].map(axis=>{
        const row=axis==='x'?x:y
        const id=plan[axis] as keyof typeof metrics|''
        const delta=plan['t'+axis]==='pp_change'
        return <div key={axis} className={'guideAxis pairAxis '+axis}>
          {dual&&<Country snapshot={snapshot} label={axis.toUpperCase()+' · '+tr('Economy')}
            value={axis==='x'?country:second} select={v=>{
              if(axis==='x')changeCountry(v)
              else change('yCountry',v)
            }}/>}
          <label><span>{axis==='x'?(zh?'第一个指标':'First measure'):(zh?'第二个指标':'Second measure')}</span>
            <select required {...field(axis)}>
              <option disabled value="">{zh?'请选择指标':'Choose a measure'}</option>
              <MeasureOptions economy={axis==='x'?economy:other}/>
            </select>
          </label>
          {id && <span>{explainMetric(id,zh)}</span>}
          {row && <small>{[tr(row.frequency),tr(row.unit_display),row.source.code].join(' · ')}</small>}
          {(rates||delta)&&<button type="button" className="secondary" aria-pressed={delta}
            onClick={()=>{confirm(0);change('t'+axis,delta?'level':'pp_change')}}>
            {axis.toUpperCase()} · {delta?(zh?'本年减上年（百分点）':'Year minus prior (pp)'):(zh?'当年值（%）':'Annual value (%)')}
          </button>}
        </div>
      })}</div>
      <div className="labInputs">
        {!dual&&<Country snapshot={snapshot} value={country} select={changeCountry}/>}
        {['start','end'].map(key=><label key={key}>{key==='start'?(zh?'起始年':'Start year'):(zh?'截止年':'End year')}
          <input type="number" min="1801" max="2200" value={plan[key]?.split('-')[0]??''}
            placeholder={key==='start'?(zh?'最早共同年份':'First shared year'):(zh?'最新共同年份':'Last shared year')}
            onChange={e=>change(key,e.target.value && e.target.value+(key==='start'?'-01-01':'-12-31'))}/>
        </label>)}
      </div>
      {[plan.tx,plan.ty].includes('pp_change')&&<small>{pairWindowHint(plan,zh)}</small>}
      {!run && plan.tx===plan.ty && plan.tx==='pp_change' && <label className="labCheck">
        <input type="checkbox" checked onChange={()=>set({...plan,tx:'level',ty:'level'})}/>
        {zh?'沿用逐年变化对比（百分点），取消后比较当年数值。':'Compare yearly changes in percentage points. Uncheck for annual values.'}</label>}
      {mixed && <label className="labCheck"><input type="checkbox" checked={plan.annual==='1'}
        onChange={e=>change('annual',e.target.checked?'1':'')}/>
        {zh?'将高频指标按年取有效观测的均值，缺失值不补齐。':'Use annual averages of observed higher-frequency data. Missing values are not filled.'}</label>}
      {rateControl}
      {warning && <p role="status">{warning}</p>}
      <div className="labActions">
        <button className="labPrimary" disabled={!ready||outdated}>{run?(zh?'重新分析':'Run again'):(zh?'确认并分析关系':'Confirm and compare')}<ArrowRight size={16}/></button>
        <button type="button" className="secondary" disabled={!plan.y} onClick={swap}>
          {dual?(zh?'互换国家与指标':'Swap series'):(zh?'互换指标':'Swap measures')}
        </button>
        <button type="button" className="secondary" onClick={toggleCountries}>
          {dual?(zh?'改为同国配对':'Use one economy'):(zh?'跨国配对':'Use two economies')}
        </button>
      </div>
    </form>
    {!!run && ready && <PairedStudy key={run} snapshot={snapshot} country={country} plan={plan} rates={rates} apply={apply} previous={previous}/>}
  </div>
}

export function PresetForm({snapshot,draft,onRun}:Props<Preset>&{onRun?:(href:string)=>void}){
  const {tr,zh}=useLanguage()
  const {selection,country,changeCountry,plan,change,field,ready,warning,rateControl}=usePairForm({snapshot,draft})
  const {cross,all,selected,economy,x,y}=selection
  const {topic}=draft
  const preset=presetPlan(topic)
  const title = {phillips:'Phillips curve',okun:'Okun',policy_rate:'Policy rate',financial_inclusion:'Financial inclusion'}
  const samePair=Object.keys(preset).every(key=>plan[key]===preset[key])
  const omitted=draft.omitYear
  const window={country,start:plan.start?.slice(0,4)??'',end:plan.end?.slice(0,4)??''}
  const outside=!!omitted&&((!!window.start&&omitted<window.start)||(!!window.end&&omitted>window.end))
  return <form onSubmit={e=>{
    e.preventDefault()
    if(!ready)return
    const href=studyHref(country,plan)
    if(onRun)onRun(href)
    else location.assign(href)
  }}>
    {onRun?<h2 id="manual-title">{zh?'自选两项指标和时段':'Choose two indicators and a period'}</h2>:
      <h3>{zh?'核对配对方案':'Review paired study'} · {samePair?tr(title[topic]):zh?'自定义':'Custom'}</h3>}
    {onRun?<p>{zh?'选同一经济体的两项指标，查看它们在同期或相隔几期时的相关性。相关不代表因果。':
      'Choose two indicators for one economy. Compare them in the same period or with a lag. Correlation does not establish causation.'}</p>:
      <p>{zh?'历史关联不能证明因果。留空即用全部期间，首页视窗不影响样本。':'Association cannot establish causation. Blank dates use all periods independently of the overview window.'}</p>}
    {topic==='okun'&&samePair&&<p>{zh?'实际 GDP 增速高 1 个百分点时，总体失业率的年度变化平均相差多少个百分点？方向由样本决定。':
      'How does the annual change in headline unemployment differ, in percentage points, when real GDP growth is one percentage point higher? The sign depends on the sample.'}</p>}
    {cross?<fieldset><legend>{tr('Economies at a common period')}</legend>
      <div className="labActions">{all.map(iso=><label key={iso} className="labCheck">
        <input type="checkbox" checked={selected.includes(iso)} onChange={e=>change('peers',all.filter(c=>c===iso?e.target.checked:selected.includes(c)).join(','))}/>{iso}
      </label>)}</div>
      <p>{zh?'取所选经济体都有 Y 的最新共同观测期，再核对 X。缺少配对的经济体会列入排除明细。':'Use the latest common observed Y period. Economies without matches are listed under exclusions.'}</p>
    </fieldset>:<div className="labInputs"><Country snapshot={snapshot} value={country} select={changeCountry}/></div>}
    <div className="guideGrid">{['x','y'].map(axis=>{
      const row=axis==='x'?x:y
      return <div className="guideAxis" key={axis}>
        <label>{axis.toUpperCase()} · {tr('Indicator')}
          <select {...field(axis)}><MeasureOptions economy={cross?undefined:economy}/></select>
        </label>
        <small>{row?[tr(row.frequency),tr(row.unit_display),row.source.code].join(' · '):'—'}</small>
        <label>{axis.toUpperCase()} · {tr('transform')}
          <select {...field('t'+axis)}>{Object.entries(transforms).map(([key,label])=><option value={key} key={key}>{tr(label)}</option>)}</select>
        </label>
      </div>
    })}</div>
    <div className="labInputs">
      <label>{tr('Y from')}<input type="date" {...field('start')}/></label>
      <label>{tr('Y through')}<input type="date" {...field('end')}/></label>
      {!cross&&<label>{tr('Calendar lag')} · X (t − k)<input type="number" required min="0" max="120" {...field('lag')}/></label>}
      <label>{zh?'混频处理':'Mixed frequencies'}<select {...field('annual')}>
        <option value="">{zh?'仅同频':'Same frequency only'}</option>
        <option value="1">{zh?'有效观测年均值':'Annual mean of observations'}</option>
      </select></label>
    </div>
    {!cross&&<p>{pairWindowHint(plan,zh)}</p>}
    {omitted&&<div className="guideIssues">
      <p role="status">{outside?(zh?omitted+' 年不在所选范围内。':omitted+' is outside the selected dates.'):
        (zh?'本次先运行完整样本，未剔除 '+omitted+' 年。仅当原图只标记这一年时，“去掉标记点”才能核对这项要求。':
          'This runs the full sample without dropping '+omitted+'. “Omit marked pairs” checks that year only if it is the sole marked pair.')}</p>
      {features.B&&samePair&&ready&&!outside&&validWindow(window)&&<a className="secondary" href={okunHref(window)}>
        {zh?'核对奥肯逐年剔除 · 专页只在原始年窗内差分':'Review Okun omissions · changes use only the input window'}</a>}
    </div>}
    {cross&&(plan.tx!=='level'||plan.ty!=='level')&&<p>{zh?'差分或同比需要前期观测，缺少基期会损失样本。':'Differencing and year-over-year changes lose observations where the base period is missing.'}</p>}
    {plan.annual==='1' && x?.frequency!==y?.frequency && <p>{zh?'取每年有效月或季度的算术平均，不补缺。配对明细列出每年有效期数。':'Annual arithmetic means use observed months or quarters only. Matched pairs show each year’s contributor count.'}</p>}
    {rateControl}
    {warning && <p role="status">{warning}</p>}
    <div className="labActions"><button className="labPrimary" disabled={!ready}>{onRun?(zh?'查看分析结果':'View analysis'):(zh?'确认并运行研究':'Confirm and run study')}<ArrowRight size={16}/></button></div>
  </form>
}
