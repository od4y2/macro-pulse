import {LaborInsights} from './Insights.tsx'
import {insightSnapshot} from './insights.ts'
import {policyLink,PolicyStudy} from './PolicyStudy.tsx'
import {factorLink,FactorStudy} from './FactorStudy.tsx'
import {LaborFigure} from './LaborFigure.tsx'
import {laborGap} from './MeasureNote.tsx'
import {Exercise, JudgmentButton, JournalLink} from './JudgmentCard.tsx'
import type {Labor} from './judgment.ts'
import {fromLabor} from './judgmentEvidence.ts'
import type {ReactNode} from 'react'
import {useEffect, useLayoutEffect, useRef, useState} from 'react'
import {ArrowRight, ChartNoAxesCombined, Download, FlaskConical, ListChecks, UsersRound} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {translate} from './messages.ts'
import {useQuery} from './api.ts'
import {SaveStudy} from './Review.tsx'
import {ReferencePlan} from './ReferencePlan.tsx'
import {subjects} from './researchSubjects.ts'
import {RecoveryResult} from './RecoveryResult.tsx'
import {IndicatorPlan,explainMetric} from './IndicatorPlan.tsx'
import {PairedStudy,PairSteps,type ComparisonReading} from './PairedStudy.tsx'
import {comparisonPlan,comparisonHref,comparisonRoute,comparisonOffer,comparableYears} from './studyPlan.ts'
import {Country} from './StudyFields.tsx'
import {guideHref,guideRoute,type GuideActions} from './guideRoute.ts'
import {MeasureOptions} from './Research.tsx'
import {dateLabel, metrics, queryId, type Filter, type Snapshot} from './model.ts'
import {laborHref, laborRoute, parseQuestion, presetPlan, studyHref, validYear, type Draft, type Preset, type Topic} from './studyPlan.ts'
import {markRead, readBefore, storyHref, verifyHref, lastStoryHref, pointDelta} from './storyRoute.ts'
import './studyGuide.css'

type Props = {
  snapshot:Snapshot, filter:Filter, question?:string, onAsk?:(text:string)=>void,
  focusQuestion?:object, factorSearch?:string, onPair?:()=>void, onFactors?:(href:string)=>void,
  onGuideChange?:(href:string,country:string,dirty:boolean)=>void,
}
const topics:Record<Topic,[string,string]> = {
  recovery:['美国在 2020 年后经济恢复得怎么样？','How did the US economy recover after 2020?'],
  indicators:['美国工作好找了吗，东西还涨得快吗？','Is it easier to find work in the US? Are prices still rising fast?'],
  labor:['总体与青年失业率如何变化？','How did headline and youth unemployment change?'],
  phillips:['美国失业率与通胀是什么关系？','How are US unemployment and inflation related?'],
  okun:['美国增长放缓时失业率如何变化？','How does unemployment change when US growth slows?'],
  policy_rate:['美国利率与通胀是否同向？','Do US interest rates and inflation move together?'],
  financial_inclusion:['不同国家的上网率和账户拥有率有关吗？','Are internet use and account ownership related across economies?'],
}
const hints={
  denominator:laborGap,
  combined:['当前只能分开查看这些指标，暂时无法判断它们之间的关系。请先问其中一项的变化。','These measures are only available separately. Ask about one trend at a time.'],
  scope:['仅能描述历史变化与关联，无法预测、证明因果或保证显著性。','Historical comparisons cannot predict outcomes, prove causation or guarantee significance.'],
  country:['请填写一个已收录的经济体。跨国比较请写出两个经济体和同一项指标，例如“中国和日本过去十年的通胀率”。','Choose a covered economy. To compare two economies, name both and specify one comparable indicator.'],
  future:['所选期间晚于当前批次的读取年，请选择历史年份。','The period starts after the current batch year. Choose an earlier year.'],
  rate:['利率示例仅支持美国联邦基金有效利率。其他口径请手动核对。','The rate example is limited to US FEDFUNDS. Review other series manually.'],
  period:['请核对年份和顺序。可以写“2020 年后”“2020 年以来”或“2020 至 2024 年”。','Check the dates and their order. Try “2020 年后”, “2020 年以来” or “2020 至 2024 年”.'],
  coverage:['当前资料没有这项数据，无法判断变化。','No data for this measure. A change cannot be established.'],
  unsupported:['暂时无法匹配这组条件。请调整问法，或手动设置指标和期间。','Try rephrasing the question or select the indicators and dates manually.'],
}
const issues:Record<string,[string,string]>={
  missing:['缺少该年度观测','Observation missing'], frequency:['需要年度观测','Annual data required'],
  source:['来源口径不符','Source mismatch'], unit:['单位必须为百分比','Percent unit required'],
  vintage:['归档版本不一致或不可核实','Mismatched or unknown vintage'], conflict:['归档记录冲突','Conflicting archive records'],
  batch:['批次不同','Batch mismatch'],value:['原值无效','Invalid observation'],
}
function LaborResult({data:d,snapshot,chart}:{data:Labor,snapshot:Snapshot,chart:ReactNode}){
  const {zh,tr}=useLanguage()
  const hasAnswer=d.issues.length===0
  useLayoutEffect(()=>{if(hasAnswer)markRead(d.country,d.year)},[hasAnswer,d.country,d.year])
  if(d.issues.length)return <div className="guideIssues" role="status">
    <h3>{zh?'数据不足，无法判断方向或差距':'Insufficient data to compare direction or gaps'}</h3>
    {d.issues.map(issue=><p key={issue.indicator_id+issue.period}>
      {d.country} · {issue.period.slice(0,4)} · {tr(metrics[issue.indicator_id].label)} · {issues[issue.reason]?.[zh?0:1]??issue.reason} {issue.vintage}
    </p>)}
    <p>{zh?'请核对同来源、同版本的四项年值。缺口不会用其他年份或月度序列填补。':'Check all four annual observations from the same source and vintage. Missing values stay missing.'}</p>
  </div>
  const {headline,youth,gap}=d.changes
  const direction=d.direction==='same'?(zh?'两率同向变化':'Both rates moved together'):
    d.direction==='opposite'?(zh?'两率方向相反':'Rates moved in opposite directions'):(zh?'存在零变动':'At least one rate was unchanged')
  function movement(v:number,isGap=false){
    if(!v)return zh?'不变':'Unchanged'
    const action=isGap ? (v>0?(zh?'扩大':'Widened'):(zh?'缩小':'Narrowed')) :
      (v>0?(zh?'上升':'Rose'):(zh?'下降':'Fell'))
    return action+' '+pointDelta(v)+(zh?' 个百分点':' pp')
  }
  function download(){
    const file=new Blob([JSON.stringify({...d,cached:snapshot.cached,warning:snapshot.warning},null,2)],{type:'application/json'})
    const link=document.createElement('a')
    link.href=URL.createObjectURL(file)
    link.download='macropulse-labor-'+d.country+'-'+d.year+'.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1500)
  }
  return <div className="guideResult">
    <div className="readingGrid">
      <div className="readingMain">
    {chart}
    <h3 role="status">{d.country} · {d.year-1}–{d.year} · {direction}</h3>
    <table aria-label={zh?'两项失业率的年度变化':'Annual changes in unemployment rates'}>
      <tbody>
        <tr><th scope="row">{zh?'总体失业率':'Headline unemployment'}</th><td>{movement(headline)}</td></tr>
        <tr><th scope="row">{zh?'青年失业率':'Youth unemployment'}</th><td>{movement(youth)}</td></tr>
      </tbody>
    </table>
    <p><strong>{zh?'青年减总体的差距':'Youth minus headline gap'} · {movement(gap,true)}</strong></p>
    <p>{zh?'总体包含青年，差距不能解释为青年与成年人之差。两年四值只能描述这段时期，无法证明显著性、政策效果或持续趋势。':'Youth are included in the total. This gap is distinct from a youth–adult comparison. Four values cannot establish significance, policy effects or a lasting trend.'}</p>
      </div>
      <div className="readingNote">
        <LaborInsights data={d}/>
    <p>{zh?'归档版本':'Vintage'} {d.inputs[0].vintage} · {d.revision??(zh?'上游未锁定':'Upstream unpinned')} · {zh?'历史复算，首发值未核实':'Historical comparison, initial releases unverified'}</p>
      </div>
    </div>
    <details className="laborSource">
      <summary>{zh?'四个原值、来源与计算公式':'Four inputs, sources and formulas'}</summary>
      <p>{zh?'世界银行发布的 ILO 模型估计，年频百分比。总体按总劳动力计算，青年按 15–24 岁劳动力计算。':'Annual World Bank ILO model estimates. Denominators are the total labor force and the labor force aged 15–24 respectively.'}</p>
      <div className="guideInputs">{d.inputs.map(r=><div key={r.indicator_id+r.period}>
        <strong>{tr(metrics[r.indicator_id].label)} · {r.period.slice(0,4)} · {r.value}%</strong>
        <a target="_blank" rel="noreferrer" href={'https://data.worldbank.org/indicator/'+r.source.code}>{tr('World Bank')} · {r.source.code}</a>
        <span>{zh?'版本':'Vintage'} {r.vintage} · {tr(r.evidence_label??'—')} · {tr(r.quality_grade??'—')}</span>
        <span>{zh?'公开时间':'Published'} · {r.publication??(zh?'无法核实':'Unverified')}</span>
        <span>{zh?'入库时间':'Ingested'} · {r.retrieval_time??'—'}</span>
      </div>)}</div>
      <p>{zh?'两率变动 = 当年率 − 上年率。每年差距 = 青年率 − 总体率。差距变动 = 当年差距 − 上年差距。':'Rate change = current − previous. Gap = youth − headline. Gap change = current gap − previous gap.'}</p>
      <p>{d.year-1} → {d.year} · {d.gaps.join(' → ')} {zh?'个百分点':'pp'} · {zh?'方向按原精度判断':'Direction uses unrounded values'}</p>
      <p>{zh?'本机读取':'Local read'} · {d.retrieved}<br/>{zh?'批次':'Batch'} · {d.batch_id}<br/>{zh?'方法':'Method'} · {d.method}</p>
    </details>
    <div className="labActions">
      <button className="secondary" onClick={download}><Download size={15}/>{zh?'下载复核数据':'Download data'} · JSON</button>
      <JudgmentButton packet={fromLabor(d,snapshot)}/>
      <SaveStudy insights={insightSnapshot(d)} draft={{
        kind:'employment',question:topics.labor[zh?0:1]+' · '+d.country+' '+(d.year-1)+'–'+d.year,
        route:laborHref(d.country,String(d.year),false),options:{country:d.country,year:String(d.year),start_year:d.year-1,end_year:d.year,
          frequency:'annual',unit:'percent',x_indicator:'unemployment_rate',y_indicator:'youth_unemployment_rate',
          source_codes:[...new Set(d.inputs.map(i=>i.source.code))].join(' · '),vintage:d.inputs[0].vintage},
        version:{configuration:d.method,batch_id:d.batch_id,retrieved:d.retrieved,upstream:d.revision??'unknown'},
      }}/>
    </div>
  </div>
}

function LaborPlan({snapshot,draft,confirmed,fromStory}:{snapshot:Snapshot,draft:Extract<Draft,{topic:'labor'}>,confirmed:boolean,fromStory:boolean}){
  const {zh,tr}=useLanguage()
  const [country,choose]=useState(draft.country)
  const [year,edit]=useState(draft.year??'2023')
  const changed=country!==draft.country || year!==(draft.year??'2023')
  const [mode,setMode]=useState<'first'|'analysis'|null>(null)
  const ready=validYear(year) && snapshot.economies.some(e=>e.iso===country)
  const running=confirmed && !changed && ready
  const previouslyRead=ready && readBefore(country,+year)
  const {data,error,loading}=useQuery<Labor>(running||mode?'/api/labor?'+new URLSearchParams({country,year}):null,queryId(snapshot))
  const canSubmit=!running || !!error || !!data?.issues.length
  const chart=running&&data&&!data.issues.length&&
    <div className="labFigure"><LaborFigure data={data} year={data.year} loading={loading}/></div>
  return <>
    {!fromStory&&<h3>{topics.labor[zh?0:1]}</h3>}
    <p>{zh?'按年度比较总体和 15–24 岁青年失业率（%），只计算变化与差距。':'Compare annual headline and youth (ages 15–24) unemployment rates (%) and their gap.'}
      {country==='CHN'&&year==='2023'&&(zh?'中国 2022–2023 年是事后选取的历史示例。':' China in 2022–2023 is a retrospective example.')}</p>
    <form className={fromStory?'labInputs storyInputs':'labInputs'} onSubmit={e=>{
      e.preventDefault()
      if(ready&&canSubmit&&!loading){
        const origin=new URLSearchParams(location.search)
        const query=new URLSearchParams(fromStory?verifyHref(country,+year):laborHref(country,year,true))
        if(origin.get('context')==='daily'&&country===draft.country&&+year<Number(origin.get('edition')?.slice(0,4)))
          for(const key of ['edition','record','context'])query.set(key,origin.get(key)??'')
        location.assign('?'+query)
      }
    }}>
      <Country snapshot={snapshot} value={country} select={v=>{choose(v);setMode(null)}}/>
      <label>{zh?'结束年份':'End year'}
        <input type="number" required min="1801" max="2200" value={year} onChange={e=>{edit(e.target.value);setMode(null)}}/>
      </label>
      {(!fromStory||!running)&&<strong>{validYear(year)?(+year-1)+' → '+year:'—'}</strong>}
      {canSubmit&&<button className="labPrimary" disabled={!ready || loading}>{error||running?tr('Retry'):(zh?'确认并核对':'Confirm comparison')}</button>}
    </form>
    {fromStory&&<a href={storyHref(ready?country:draft.country,+(ready?year:draft.year??'2023'))}>
      {zh?'返回就业专题':'Back to the jobs story'}
    </a>}
    {!running&&<div className="jChoice"><div className="labActions">
      <button className="secondary" disabled={!ready} onClick={()=>setMode('first')}>{zh?'我先判断':'Write first'}</button>
      <button className="secondary" disabled={!ready} onClick={()=>setMode('analysis')}>{zh?'先看辅助分析':'See analysis first'}</button>
      <JournalLink/>
    </div><p>{previouslyRead?(zh?'可用四个原值回顾判断。独立先写需要本机确认此前未看过答案。':'Review your judgment using the four inputs. An independent first response requires a confirmed unread history.'):
      (zh?'先写只显示四个原值。辅助分析来自本地规则，可随时质疑。':'Write first to see only four inputs. You can challenge the local analysis.')}</p></div>}
    {mode&&data&&!data.issues.length&&<Exercise data={data} snapshot={snapshot} mode={mode} close={()=>setMode(null)}/>}
    {changed&&new URLSearchParams(location.search).get('context')==='daily'&&
      <p>{zh?'更换国家或选用刊发年及以后年份，将另开研究。':'Changing economy or moving to the publication year or later detaches the source.'}</p>}
    {confirmed && changed && <p role="status">{zh?'方案已修改，待重新确认。链接仍指向上次核对。':'Changes await confirmation. The link still refers to the previous comparison.'}</p>}
    {!country && <p role="status">{zh?'请补选一个经济体。':'Choose an economy to continue.'}</p>}
    {loading && <p role="status">{zh?'正在核对四个输入…':'Checking four inputs…'}</p>}
    {error && <p role="alert">{tr(error)}</p>}
    {data && (running || (mode && data.issues.length>0)) && <LaborResult chart={!fromStory&&chart} data={data} snapshot={snapshot} key={queryId(snapshot)}/>}
    {fromStory&&chart&&<details className="storyChartReview">
      <summary>{zh?'查看专题对照图':'View the comparison chart'}</summary>
      {chart}
    </details>}
  </>
}

function RecoveryPlan({snapshot,draft,applied,onApply,onEdit}:{snapshot:Snapshot,draft:Draft} & GuideActions){
  const {zh,tr}=useLanguage()
  const latest=snapshot.retrieved.slice(0,4)
  const restored=applied?.topic==='recovery'?applied:undefined
  const initial=restored??draft
  const [country,choose]=useState(initial.country)
  const [from,setFrom]=useState(initial.period?.from??String(+latest-5))
  const [through,setThrough]=useState(initial.period?.through??'')
  const [customBase,setBase]=useState<string|null>(restored?.base??null)
  const [growth,setGrowth]=useState(restored?.growth??true)
  const [prices,setPrices]=useState(restored?.prices??true)
  const [run,confirm]=useState(restored?1:0)
  const base=customBase??(validYear(from)?(from==='2021'?'2019':String(+from-1)):'')
  const warning=!snapshot.economies.some(e=>e.iso===country)?(zh?'请选择经济体。':'Select an economy.') :
    !validYear(from) || !validYear(base) || (!!through && !validYear(through)) ? (zh?'请填写四位数的起始年和基准年，截止年可留空。':'Enter four-digit start and base years. The end year is optional.') :
    base>=from ? (zh?'基准年应早于起始年。':'Choose a base year before the start year.') :
    from>latest || through>latest ? (zh?'此快照只支持历史对照，请选择 '+latest+' 年或更早。':'This snapshot supports historical comparisons through '+latest+'.') :
    through && through<from ? (zh?'截止年不能早于起始年。':'The end year must be on or after the start year.') : ''
  return <>
    {!run && <div className="guideTag">{zh?'待确认':'Awaiting confirmation'}</div>}
    <h3>{zh?'经济复苏对照':'Economic recovery'}</h3>
    <p>{zh?'实际 GDP 可以看产出有没有恢复，失业率可以看就业有没有跟上。你还可以勾选经济增速和物价变化。':'Real GDP tracks output and unemployment gives a view of the labor market. You can also include growth and prices.'}</p>
    <form onChange={()=>{confirm(0);onEdit()}} onSubmit={e=>{
      e.preventDefault()
      if(warning)return
      onApply({topic:'recovery',country,period:{from,...(through?{through}:{})},base,growth,prices})
      confirm(n=>n+1)
    }}>
      <div className="labInputs">
        <Country snapshot={snapshot} value={country} select={choose}/>
        <label>{zh?'基准年':'Base year'}<input type="number" min="1801" max="2199" required value={base} onChange={e=>setBase(e.target.value)}/></label>
        <label>{zh?'起始年':'Start year'}<input type="number" min="1802" max="2200" required value={from} onChange={e=>setFrom(e.target.value)}/></label>
        <label>{zh?'截止年':'End year'}<input type="number" min="1802" max="2200" value={through} placeholder={zh?'最新共同年份':'Latest common year'} onChange={e=>setThrough(e.target.value)}/></label>
      </div>
      <p>{base==='2019' && (from==='2020'||from==='2021') && (zh?'以疫情前的 2019 年为基准，可修改。':'The pre-pandemic 2019 baseline is editable. ')}
        {zh?'截止年留空时，采用实际 GDP 和失业率都有数据的最新年份。':'A blank end year uses the latest year with both real GDP and unemployment.'}</p>
      <div className="labActions">
        <span>{zh?'同时查看':'Also show'}</span>
        <label className="labCheck"><input type="checkbox" checked={growth} onChange={e=>setGrowth(e.target.checked)}/>{tr('Real GDP growth')}</label>
        <label className="labCheck"><input type="checkbox" checked={prices} onChange={e=>setPrices(e.target.checked)}/>{tr('CPI inflation')}</label>
      </div>
      {warning && <p role="status">{warning}</p>}
      <button className="labPrimary" disabled={!!warning}>{run?(zh?'重新核对':'Recheck'):(zh?'确认并对照':'Confirm comparison')}<ArrowRight size={16}/></button>
    </form>
    {!!run && !warning && <p>{zh?'链接保留基准年与对照条件，重开时按当前批次读取。':'The link retains the baseline and settings. Reopening uses the current batch.'}</p>}
    {!!run && !warning && <RecoveryResult key={run} snapshot={snapshot} options={{
      country,base:+base,from:+from,through:through?+through:undefined,growth,prices,
    }}/>}
  </>
}

const transforms={level:'Level (raw)',yoy:'Year-over-year % change',pp_change:'Percentage-point change (1 step)'}
function PairPlan({snapshot,draft}:{snapshot:Snapshot,draft:Draft & {topic:Preset|'comparison'}}){
  const {tr,zh}=useLanguage()
  const [country,choose]=useState(draft.country)
  const [plan,set]=useState(()=>draft.topic==='comparison'?comparisonPlan(draft):presetPlan(draft.topic,draft.period))
  const [run,confirm]=useState(0)
  const [previous,remember]=useState<ComparisonReading>()
  const [accepted,accept]=useState(false)
  const all=snapshot.economies.map(e=>e.iso)
  const cross=plan.mode==='cross_section'
  const selected=cross ? (plan.peers===undefined ? all : plan.peers.split(',').filter(Boolean)) : [country]
  function change(key:string,value:string) {
    const reset=draft.topic==='comparison' && (key==='x'||key==='y')
    set({...plan,...(reset?{annual:'',tx:'level',ty:'level'}:{}),[key]:value})
    if(key==='x'||key==='y')accept(false)
  }
  function field(key:string) {
    return {value:plan[key]??'',onChange:(e:{target:{value:string}})=>change(key,e.target.value)}
  }
  function metadata(key:string) {
    // Use only the selected economies. Never swap a missing US series for BIS.
    for(const iso of selected){
      const data=snapshot.economies.find(e=>e.iso===iso)?.cards.find(c=>c.indicator_id===key)?.latest
      if(data)return data
    }
  }
  const x=metadata(plan.x), y=metadata(plan.y)
  const rate=[plan.x,plan.y].includes('policy_rate')
  const fed=metadata('policy_rate')
  const months=snapshot.economies.find(e=>e.iso==='USA')?.cards.find(c=>c.indicator_id==='policy_rate')?.points??[]
  const rateOK=!rate || (selected.length===1 && selected[0]==='USA' && fed?.frequency==='monthly' &&
    fed.unit==='percent_per_annum' && fed.source.system==='fred' && fed.source.code==='FEDFUNDS' && months.length>0 &&
    months.every(p=>p.code==='FEDFUNDS' && p.provider==='fred'))
  const compatible=x && y && (x.frequency===y.frequency || (plan.annual==='1' && [x.frequency,y.frequency].includes('annual')))
  const badUnit=(plan.tx==='pp_change'&&!x?.unit.startsWith('percent')) || (plan.ty==='pp_change'&&!y?.unit.startsWith('percent'))
  const warning = !cross && !all.includes(country) ? (zh?'请补选一个经济体。':'Choose an economy to continue.') :
    !plan.y ? (zh?'只识别到一项，请补选第二个指标再比较。':'One measure identified. Select a second measure to compare.') :
    plan.x===plan.y && draft.topic==='comparison' ? (zh?'请选两个不同的指标。':'Choose two different measures.') :
    cross && selected.length<2 ? (zh?'至少选择两个经济体。':'Choose at least two economies.') :
    !rateOK ? (zh?'美国月度 FEDFUNDS 口径未通过核对，请检查经济体与指标。':'US monthly FEDFUNDS unavailable. Review the economy and indicators.') :
    !x || !y ? (zh?'所选范围缺少该指标。':'An indicator is unavailable in this selection.') :
    cross && [plan.x,plan.y].includes('gdp_real_level') ? (zh?'跨国不能直接比较不变价本币 GDP。':'Constant local currency levels cannot be pooled across economies.') :
    badUnit ? (zh?'百分点变化需要百分比指标。':'Percentage-point changes require a percentage series.') :
    !compatible ? (zh?'频率不兼容。若一项为年度指标，请选择年均值。':'For mixed frequencies, use annual means when one indicator is annual.') :
    plan.start && plan.end && plan.start>plan.end ? (zh?'开始日期不能晚于结束日期。':'Start must precede or equal end.') : ''
  const ready=!warning && (!rate||accepted)
  if(draft.topic==='comparison'){
    const mixed=x && y && x.frequency!==y.frequency
    const rates=!!(x?.unit.startsWith('percent') && y?.unit.startsWith('percent') && x.frequency==='annual' && y.frequency==='annual')
    const economy=snapshot.economies.find(e=>e.iso===country)
    function apply(changes:boolean,prior?:ComparisonReading,dates?:{start:string,end:string}){
      if(!ready)return
      const tx=changes && rates?'pp_change':'level'
      const active={...plan,...dates,tx,ty:tx,annual:mixed?plan.annual:''}
      remember(prior)
      set(active)
      history.replaceState(history.state,'',comparisonHref(country,active))
      confirm(n=>n+1)
    }
    return <div className="pairPlan">
      {!run && <PairSteps/>}
      <div className="guideTitle">
        <h2 id="pair-setup" tabIndex={-1}>{economy && tr(economy.name)+' · '}{zh?'两项指标的同期关系':'Compare two measures over time'}</h2>
        {!run && <span className="guideTag">{zh?'待确认':'Awaiting confirmation'}</span>}
      </div>
      <p>{zh?'只比较两项都有记录的同期数据。可更换指标，年份留空使用全部共同期间。':'Only periods with both values enter the comparison. Edit the measures or leave years blank for all shared periods.'}</p>
      <form onChange={()=>confirm(0)} onSubmit={event=>{event.preventDefault();apply(plan.tx==='pp_change')}}>
        <div className="guideGrid">{['x','y'].map(axis=>{
          const row=axis==='x'?x:y
          const id=plan[axis] as keyof typeof metrics|''
          return <div key={axis} className={'guideAxis pairAxis '+axis}>
            <label><span>{axis==='x'?(zh?'第一个指标':'First measure'):(zh?'第二个指标':'Second measure')}</span>
              <select required {...field(axis)}>
                <option disabled value="">{zh?'请选择指标':'Choose a measure'}</option>
                <MeasureOptions economy={economy}/>
              </select>
            </label>
            {id && <span>{explainMetric(id,zh)}</span>}
            {row && <small>{[tr(row.frequency),tr(row.unit_display),row.source.code].join(' · ')}</small>}
          </div>
        })}</div>
        <div className="labInputs">
          <Country snapshot={snapshot} value={country} select={v=>{choose(v);accept(false)}}/>
          {['start','end'].map(key=><label key={key}>{key==='start'?(zh?'起始年':'Start year'):(zh?'截止年':'End year')}
            <input type="number" min="1801" max="2200" value={plan[key]?.split('-')[0]??''}
              placeholder={key==='start'?(zh?'最早共同年份':'First shared year'):(zh?'最新共同年份':'Last shared year')}
              onChange={e=>change(key,e.target.value && e.target.value+(key==='start'?'-01-01':'-12-31'))}/>
          </label>)}
        </div>
        {!run && plan.tx==='pp_change' && <label className="labCheck">
          <input type="checkbox" checked onChange={()=>set({...plan,tx:'level',ty:'level'})}/>
          {zh?'沿用逐年变化对比（百分点），取消后比较当年数值。':'Compare yearly changes in percentage points. Uncheck for annual values.'}</label>}
        {mixed && <label className="labCheck"><input type="checkbox" checked={plan.annual==='1'}
          onChange={e=>change('annual',e.target.checked?'1':'')}/>
          {zh?'将高频指标按年取有效观测的均值，缺失值不补齐。':'Use annual averages of observed higher-frequency data. Missing values are not filled.'}</label>}
        {rate && <label className="labCheck"><input type="checkbox" required disabled={!rateOK} checked={accepted} onChange={e=>accept(e.target.checked)}/>
          {zh?'确认使用美国月度联邦基金有效利率（FRED · FEDFUNDS）。':'Use monthly US FEDFUNDS.'}</label>}
        {warning && <p role="status">{warning}</p>}
        <div className="labActions">
          <button className="labPrimary" disabled={!ready}>{run?(zh?'重新分析':'Run again'):(zh?'确认并分析关系':'Confirm and compare')}<ArrowRight size={16}/></button>
          <button type="button" className="secondary" disabled={!plan.y} onClick={()=>{set({...plan,x:plan.y,y:plan.x});confirm(0)}}>
            {zh?'互换指标':'Swap measures'}
          </button>
        </div>
      </form>
      {!!run && ready && <PairedStudy key={run} snapshot={snapshot} country={country} plan={plan} rates={rates} apply={apply} previous={previous}/>}
    </div>
  }
  const preset=presetPlan(draft.topic)
  const title = {phillips:'Phillips curve',okun:'Okun',policy_rate:'Policy rate',financial_inclusion:'Financial inclusion'}
  const samePair=Object.keys(preset).every(key=>plan[key]===preset[key])
  return <form onSubmit={e=>{e.preventDefault();if(ready)location.assign(studyHref(country,plan))}}>
    <h3>{zh?'核对配对方案':'Review paired study'} · {samePair?tr(title[draft.topic]):zh?'自定义':'Custom'}</h3>
    <p>{zh?'历史关联不能证明因果。留空即用全部期间，首页视窗不影响样本。':'Association cannot establish causation. Blank dates use all periods independently of the overview window.'}</p>
    {cross?<fieldset><legend>{tr('Economies at a common period')}</legend>
      <div className="labActions">{all.map(iso=><label key={iso} className="labCheck">
        <input type="checkbox" checked={selected.includes(iso)} onChange={e=>change('peers',all.filter(c=>c===iso?e.target.checked:selected.includes(c)).join(','))}/>{iso}
      </label>)}</div>
      <p>{zh?'取所选经济体都有 Y 的最新共同观测期，再核对 X。缺少配对的经济体会列入排除明细。':'Use the latest common observed Y period. Economies without matches are listed under exclusions.'}</p>
    </fieldset>:<div className="labInputs"><Country snapshot={snapshot} value={country} select={v=>{choose(v);accept(false)}}/></div>}
    <div className="guideGrid">{['x','y'].map(axis=>{
      const row=axis==='x'?x:y
      return <div className="guideAxis" key={axis}>
        <label>{axis.toUpperCase()} · {tr('Indicator')}
          <select {...field(axis)}><MeasureOptions economy={cross?undefined:snapshot.economies.find(e=>e.iso===country)}/></select>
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
    {(plan.tx!=='level'||plan.ty!=='level')&&<p>{zh?'差分或同比需要前期观测，缺少基期会损失样本。':'Differencing and year-over-year changes lose observations where the base period is missing.'}</p>}
    {plan.annual==='1' && x?.frequency!==y?.frequency && <p>{zh?'取每年有效月或季度的算术平均，不补缺。配对明细列出每年有效期数。':'Annual arithmetic means use observed months or quarters only. Matched pairs show each year’s contributor count.'}</p>}
    {rate && <label className="labCheck"><input type="checkbox" required disabled={!rateOK} checked={accepted} onChange={e=>accept(e.target.checked)}/>
      {zh?'确认使用美国月度联邦基金有效利率（FRED · FEDFUNDS），不替换为 BIS 目标中点。':'Use the US monthly effective federal funds rate (FRED · FEDFUNDS). No BIS target midpoint substitution.'}</label>}
    {warning && <p role="status">{warning}</p>}
    <div className="labActions"><button className="labPrimary" disabled={!ready}>{zh?'确认并运行研究':'Confirm and run study'}<ArrowRight size={16}/></button></div>
  </form>
}

function EconomyOffer({snapshot,draft}:{snapshot:Snapshot,draft:Extract<Draft,{topic:'economies'}>}){
  const {zh,tr}=useLanguage()
  const {country,peer,metric,period}=draft
  const {range,href}=comparisonOffer(draft,+snapshot.retrieved.slice(0,4))
  const items=[country,peer].map(iso=>{
    const economy=snapshot.economies.find(e=>e.iso===iso)
    const card=economy?.cards.find(c=>c.indicator_id===metric)
    return {iso,name:economy?tr(economy.name):iso,card,latest:card?.latest}
  })
  const common=period && comparableYears(items.map(i=>i.card),range,period)
  const available=items.every(({latest})=>latest && latest.frequency==='annual' && latest.unit===items[0].latest?.unit)
  const requested=period && (period.through===period.from?period.from:
    period.through?period.from+'–'+period.through:(zh?period.from+' 年起':'From '+period.from))
  return <div className="economyOffer">
    <h2>{items.map(i=>i.name).join(' / ')} · {tr(metrics[metric].label)}</h2>
    {requested && <p>{zh?'提问期间':'Requested years'} · <strong>{requested}</strong></p>}
    <div className="guideGrid">{items.map(({iso,name,latest})=>
      <div className="guideAxis" key={iso}>
        <strong>{name} · {iso}</strong>
        {latest?<span>{zh?'最近观测':'Last observation'} · {tr(dateLabel(latest.period,latest.frequency))}</span>:
          <span>{zh?'未收录该指标':'Indicator unavailable'}</span>}
      </div>
    )}</div>
    {!available?<p role="status">{zh?'两国数据缺失或口径不一致，暂不能直接对照。':'Both economies need comparable observations in the same units and frequency.'}</p>:<>
      {common && <p>{zh?'所选日历年内，两国均有记录':'Shared observations within the requested calendar years'}
        {' · '}<strong>{common.length}{zh?' 年':' years'}</strong>
        {common.length>0 && ' · '+(Number(common.at(-1))-Number(common[0])+1===common.length && common.length>1?
          common[0]+'–'+common.at(-1):common.join(zh?'、':', '))}
      </p>}
      <p>{requested?(zh?'按指定日历年比较。缺测年份保留为空，差距只在两国都有数据时计算。':
        'Compare the stated calendar years. Gaps remain empty. Differences require both values.'):
        (zh?'未指定期间，查看所有年份的共同观测。':'No dates specified. Compare all available years.')}</p>
      <div className="labActions">
        <a className="secondary" href={href}>{requested?(zh?'确认并比较 '+requested:'Compare '+requested):
          (zh?'打开全部年份比较':'Compare all years')}<ArrowRight size={16}/></a>
      </div>
    </>}
  </div>
}

function restoreOffer(countries:string[],asOf:number):Draft|null{
  const href=history.state?.restoreCompare?.offer
  if(typeof href!=='string')return null
  const p=new URLSearchParams(href)
  const country=p.get('country')??'',peer=p.get('peer')??'',key=p.get('metric')??''
  const from=p.get('cmp_from'),through=p.get('cmp_through')
  if(country===peer||!countries.includes(country)||!countries.includes(peer)||!Object.hasOwn(metrics,key))return null
  if((from||through)&&(!from||!through||!validYear(from)||!validYear(through)||from>through||Number(through)>asOf))return null
  const offer:Extract<Draft,{topic:'economies'}>={topic:'economies',country,peer,metric:key as keyof typeof metrics,
    ...(from&&through?{period:{from,through}}:{})}
  return comparisonOffer(offer,asOf).href===href?offer:null
}

function GuideForm({snapshot,filter,question:initial='',onGuideChange}:Props){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const countries=snapshot.economies.map(e=>e.iso)
  const link=guideRoute(params,countries)
  const applied=link.status==='valid'?link.plan:undefined
  const launch=link.status==='none'&&(params.get('topic')==='labor'||params.has('laborYear')||params.has('draftYear'))
  const route=laborRoute(params,countries)
  function interpret(text:string){
    const parsed=parseQuestion(text,+snapshot.retrieved.slice(0,4))
    return 'error' in parsed?parsed:{...parsed,country:parsed.topic==='financial_inclusion'?filter.country:parsed.country}
  }
  // The landing form hands off the question in memory. Only confirmed settings belong in a link.
  const [submitted]=useState(()=>link.status==='none' && !launch && !params.has('pair') && initial?interpret(initial):null)
  const [draft,setDraft]=useState<Draft|null>(()=>link.status==='invalid'?null:applied??(
    submitted && 'topic' in submitted?submitted:
      launch?{topic:'labor',country:countries.includes(route.country)?route.country:'',year:route.year}:
        comparisonRoute(params,countries)??restoreOffer(countries,Number(snapshot.retrieved.slice(0,4)))))
  const [original,keep]=useState(true)
  const [step,next]=useState(submitted?1:0)
  const planBox=useRef<HTMLElement>(null)
  useEffect(()=>{
    if(step && planBox.current){
      planBox.current.focus({preventScroll:true})
      planBox.current.scrollIntoView({block:'nearest'})
    }
  },[step])
  const [question,write]=useState(submitted?initial:'')
  const [savedQuestion,rememberQuestion]=useState('')
  const [problem,report]=useState<Extract<ReturnType<typeof parseQuestion>,{error:string}>|null>(submitted && 'error' in submitted?submitted:null)
  const {clarify,missing,mismatch}=problem??{}
  const alternative=mismatch?.alternative
  const measure=alternative?.topic==='indicators'?alternative.metrics.map(id=>tr(metrics[id].label)).join('、'):''
  const recognized=mismatch?.known.map(iso=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)).join(' / ')
  const economy=missing && snapshot.economies.find(e=>e.iso===missing.country)
  const confirmed=original && launch && route.confirmed
  const fromStory=original && launch && params.getAll('fromStory').length===1 && params.get('fromStory')==='jobs'
  const requiresConfirmation=(value:Draft|null)=>value?.topic==='economies'||value?.topic==='indicators'||value?.topic==='recovery'||value?.topic==='reference'
  const pending=(requiresConfirmation(draft)||!!mismatch) && !applied
  const entry='?page=research&guide=1&country='+filter.country
  useLayoutEffect(()=>{
    // Initial hand-off from the lab is a draft, even when it names another economy.
    if(pending)onGuideChange?.(entry,filter.country,true)
  },[pending,entry,filter.country,onGuideChange])
  const actions:GuideActions={
    applied,
    onApply:plan=>onGuideChange?.(guideHref(plan),plan.country,false),
    onEdit:()=>{if(applied)onGuideChange?.(entry,filter.country,true)},
  }
  function choose(value:Draft|null,typing=false){
    if(history.state?.restoreCompare?.offer)history.replaceState({...history.state,restoreCompare:null},'')
    // Revoke the applied link on the first edit. Subsequent keystrokes stay local.
    if(value || draft || !typing || !question.trim() || params.has('plan') || params.has('pair')){
      onGuideChange?.(entry,filter.country,typing||requiresConfirmation(value))
    }
    keep(false)
    setDraft(value)
    next(n=>n+1)
    report(null)
  }
  function prepare(text:string){
    const parsed=interpret(text)
    if('error' in parsed){choose(null,true);report(parsed);return}
    choose(parsed)
  }
  function example(topic:Topic){
    if(question.trim()&&!Object.values(topics).some(labels=>labels[0]===question))rememberQuestion(question)
    if(topic==='recovery'||topic==='indicators'){
      write(topics[topic][0])
      prepare(topics[topic][0])
      return
    }
    write('')
    choose({topic,country:topic==='labor'||topic==='financial_inclusion'?filter.country:'USA'})
  }
  const examples=<div className="guideExamples">
    {(Object.keys(topics) as Topic[]).map(t=><button key={t} className="secondary" aria-pressed={draft?.topic===t && (!question || question===topics[t][0])} onClick={()=>example(t)}>{topics[t][zh?0:1]}</button>)}
    <button className="secondary" onClick={()=>{if(question.trim())rememberQuestion(question);write('');choose({topic:'phillips',country:filter.country})}}><ListChecks size={15}/>{zh?'手动配置':'Manual setup'}</button>
  </div>
  return <div className="mpLab studyGuide">
    {link.status==='invalid' && <p role="alert" className="notice">
      {zh?'链接中的研究条件无效、重复或互相冲突。请重新输入问题并核对方案。':'The link has invalid, duplicate, or conflicting settings. Enter a question to review a new plan.'}
    </p>}
    {original && launch?<div className="guideTitle">
      <h2>{fromStory?(zh?'核对失业率':'Verify unemployment rates'):(zh?'就业盲区对照':'Youth and headline unemployment')}</h2>
      <a href={'?page=research&guide=1&country='+filter.country}>{zh?'另选研究问题':'Choose another question'}<ArrowRight size={15}/></a>
    </div>:<section className="labBox">
      <h2>{zh?'从一个问题开始':'Start with a question'}</h2>
      <p>{zh?'用平常的话提问，不用先知道指标名。可以写上国家和年份。本机推荐指标，确认后再看数据。':'Ask in everyday Chinese, with an optional economy and dates. We suggest indicators locally and wait for confirmation before showing data.'}</p>
      <form className="guideAsk" onSubmit={e=>{
        e.preventDefault()
        if(question.trim())prepare(question.trim())
      }}>
        <input required aria-label={zh?'中文研究问题':'Question in Chinese'} maxLength={150}
          placeholder={applied||draft?.topic==='comparison'?(zh?'下方方案已恢复，也可以输入新问题':'Plan restored below. You can also ask a new question.'):topics.recovery[0]}
          value={question} onChange={e=>{write(e.target.value);choose(null,!!e.target.value.trim())}}/>
        <button className="labPrimary" disabled={!question.trim()}>{zh?'生成方案':'Prepare plan'}</button>
      </form>
      {savedQuestion&&<button className="secondary" onClick={()=>{
        write(savedQuestion);rememberQuestion('');choose(null,true)
        document.querySelector<HTMLInputElement>('.guideAsk input')?.focus()
      }}>{zh?'恢复刚才输入的问题':'Restore my question'}</button>}
      {mismatch?<div className="guideIssues">
        <p role="status"><strong>{mismatch.label[zh?0:1]}</strong></p>
        {(recognized||mismatch.period)&&<p>{[recognized,mismatch.period && (mismatch.period.from===mismatch.period.through?
          mismatch.period.from:mismatch.period.from+'–'+(mismatch.period.through??(zh?'至今':'present')))].filter(Boolean).join(' · ')}</p>}
        <div className="labActions">
          <button type="button" className="secondary" onClick={()=>document.querySelector<HTMLInputElement>('.guideAsk input')?.focus()}>
            {zh?'修改问题':'Edit question'}</button>
          {alternative&&<button type="button" className="secondary" onClick={()=>choose(alternative)}>
            {problem?.error==='country'?(zh?'仅查'+recognized+' · ':'Only '+recognized+' · '):(zh?'改查':'Use ')}{measure}
          </button>}
        </div>
      </div>:clarify?<div className="guideIssues">
        <p role="status">{zh?'你更想了解哪方面？选一个方向，保留已识别的国家和时间。':'Which aspect interests you? Keep the recognized economy and dates and pick a topic.'}</p>
        <div className="guideExamples">
          <button className="secondary" onClick={()=>choose({...clarify,topic:'recovery'})}>{zh?'经济有没有好转':'Economic recovery'}</button>
          <button className="secondary" onClick={()=>choose({...clarify,topic:'indicators',metrics:['unemployment_rate'],broad:false})}>{zh?'工作好不好找':'Finding a job'}</button>
          <button className="secondary" onClick={()=>choose({...clarify,topic:'indicators',metrics:['cpi_inflation'],broad:false})}>{zh?'东西贵不贵':'Cost of living'}</button>
          <button className="secondary" onClick={()=>choose({...clarify,topic:'indicators',metrics:['unemployment_rate','cpi_inflation','gdp_real_growth'],broad:true})}>{zh?'生活压力大不大':'Household pressures'}</button>
        </div>
      </div>:missing?<div className="guideIssues" role="status">
        <strong>{economy && tr(economy.name)+' · '}{subjects[missing.subject][zh?0:1]}
          {missing.period && ' · '+missing.period.from+(missing.period.through===missing.period.from?'':'–'+(missing.period.through??(zh?'至今':'present')))}</strong>
        <p>{hints.coverage[zh?0:1]}</p>
      </div>:problem && <p role="status">{hints[problem.error][zh?0:1]}</p>}
      {applied || (submitted && draft) || draft?.topic==='economies' || draft?.topic==='reference' || draft?.topic==='comparison' || problem?<details className="otherExamples">
        <summary>{zh?'其他问题示例与手动配置':'Other examples and manual setup'}</summary>{examples}
      </details>:examples}
    </section>}
    {draft && <section className="labBox" key={step} tabIndex={-1} ref={planBox}>
      {original && launch && route.invalid && <p role="alert">{zh?'链接中的经济体、年份或方法无效，请重新选择后确认。':'Invalid economy, year or method in the link. Review and confirm again.'}</p>}
      {!confirmed && draft.topic!=='comparison' && !requiresConfirmation(draft) && <div className="guideTag">{original&&params.has('draftYear')?(zh?'仅恢复方案 · 待确认':'Plan restored · Review required'):(zh?'待确认':'Awaiting confirmation')}</div>}
      {draft.topic==='economies'?<EconomyOffer snapshot={snapshot} draft={draft}/>:
        draft.topic==='reference'?<ReferencePlan key={queryId(snapshot)} snapshot={snapshot} draft={draft} {...actions}/>:
        draft.topic==='comparison'?<PairPlan key={queryId(snapshot)} snapshot={snapshot} draft={draft}/>:
        draft.topic==='indicators'?<IndicatorPlan key={queryId(snapshot)} snapshot={snapshot} draft={draft} compare={choose} {...actions}/>:
        draft.topic==='recovery'?<RecoveryPlan key={queryId(snapshot)} snapshot={snapshot} draft={draft} {...actions}/>:
        draft.topic==='labor'?<LaborPlan snapshot={snapshot} draft={draft} confirmed={confirmed} fromStory={fromStory}/>:
        <PairPlan snapshot={snapshot} draft={{...draft,topic:draft.topic}}/>}
    </section>}
  </div>
}

export function StudyGuide(props:Props){
  if(props.factorSearch)return <FactorStudy snapshot={props.snapshot} search={props.factorSearch} onPair={props.onPair}/>
  const route=new URLSearchParams(location.search)
  if(route.has('plan'))return <GuideForm {...props}/>
  if(route.get('guide')==='1'&&route.has('policy'))return <PolicyStudy snapshot={props.snapshot}/>
  if(route.get('guide')==='1')return <GuideForm {...props}/>
  return <StudyHome {...props}/>
}

// The same Chinese questions go through the local parser in both interface languages.
const starters=[
  {id:'jobs',label:['美国失业率','US jobless rate'],question:'美国2023年失业率是多少？'},
  {id:'prices',label:['中日通胀','China vs Japan CPI'],question:'中国和日本过去十年通胀率谁高？'},
] as const

export function StudyHome({snapshot,filter,onAsk,focusQuestion,onFactors}:Props){
  function example(e:React.MouseEvent<HTMLAnchorElement>){
    if(!onFactors||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
    e.preventDefault()
    onFactors(e.currentTarget.search)
  }
  const {zh}=useLanguage()
  const [text,write]=useState('')
  const field=useRef<HTMLInputElement>(null)
  useEffect(()=>{
    if(focusQuestion)field.current?.focus({preventScroll:true})
  },[focusQuestion])
  const custom=!!text.trim() && !starters.some(item=>item.question===text)
  function fill(value:string){
    write(value)
    field.current?.focus({preventScroll:true})
  }
  const country=translate.zh(snapshot.economies.find(e=>e.iso===filter.country)?.name??filter.country)
  const guide='?page=research&guide=1&country='+filter.country
  const last=new URLSearchParams(lastStoryHref(snapshot.economies))
  const same=last.get('country')===filter.country
  const year=same?last.get('year')!:'2023'
  const factors=new URLSearchParams(factorLink)
  factors.set('country',filter.country)
  return <section className="mpLab studyGuide studyHome" aria-labelledby="study-home">
    <div className="guideTitle">
      <h2 id="study-home">{zh?'想研究什么？':'Ask a question in Chinese'}</h2>
      <a href={guide}>{zh?'更多示例与手动配置':'Examples and manual setup'}<ArrowRight size={15}/></a>
    </div>
    <form className="guideAsk" onSubmit={event=>{
      event.preventDefault()
      if(text.trim())onAsk?.(text.trim())
    }}>
      <input ref={field} required aria-label={zh?'中文研究问题':'Question in Chinese'} maxLength={150}
        placeholder={(zh?'例如，':'e.g. ')+country+'近五年物价涨得快吗？'} value={text} onChange={e=>write(e.target.value)}/>
      <button className="labPrimary" disabled={!text.trim()}>{zh?'生成方案':'Prepare plan'}<ArrowRight size={16}/></button>
    </form>
    {custom?<div className="studyPromptNote">
      <span>{zh?'生成方案后，可核对国家、年份和指标。':'Review the economy, dates and indicators in your plan.'}</span>
      <button type="button" onClick={()=>fill('')}>{zh?'清空':'Clear'}</button>
    </div>:<div className="studyPrompts" role="group" aria-label={zh?'填入示例问题':'Insert a question in Chinese'}>
      <span>{zh?'试填示例':'Try an example'}</span>
      {starters.map(item=><button key={item.id} type="button" data-question={item.id}
        aria-pressed={text===item.question} title={item.question}
        onClick={()=>fill(item.question)}>{item.label[zh?0:1]}</button>)}
    </div>}
    <div className="studyExamples">
      <a className="quickJobs" href={laborHref(filter.country,year,same)}>
        <UsersRound size={16}/>{zh?'快速研究 · 总体与青年失业率':'Quick study · Youth and overall unemployment'}
        <small>{filter.country} · {+year-1}–{year}{zh?' 示例':' example'}</small>
      </a>
      <div>
        <a onClick={example} href={'?'+factors}><ChartNoAxesCombined size={16}/>{zh?'多因素示例 · 增长与就业':'Example · Growth and jobs'}</a>
        <a onClick={example} href={'?'+factors+'&write=1'}>{zh?'先写预期':'Write first'}</a>
      </div>
      <a href={policyLink}><FlaskConical size={16}/>{zh?'合成数据方法练习':'Methods exercise · Synthetic data'}</a>
    </div>
  </section>
}
