import { AnalysisIndex, type AnalysisTool } from './AnalysisIndex.tsx'
import { Loading } from '../shared/Loading.tsx'
import { useInquiry, labDraft } from './Inquiry.tsx'
import { navigate } from '../app/workspaceRoutes.ts'
import {CrossPlan} from '../app/CrossPlan.tsx'
import {GoalPicker} from './GoalPicker.tsx'
import {newGoal,asShared,keepQuestion,originalQuestion,passQuestion,readAnnual,sharedCount,sharedLabel,latestShared,type Objective} from './annualQuestion.ts'
import { ExecutiveLabel } from '../shared/Executive.tsx'
import { jobsTitle } from '../home/jobsTitle.ts'
import { features } from '../shared/features.ts'
import { OkunStudy } from './OkunStudy.tsx'
import { okunHref } from './okun.ts'
import { LaborInsights } from '../workspace/Insights.tsx'
import { insightSnapshot } from '../workspace/insights.ts'
import { factorLink, policyLink } from './studyLinks.ts'
import { Deferred, loadView } from '../app/Deferred.tsx'
import { LaborFigure } from '../home/LaborFigure.tsx'
import { laborGap } from './MeasureNote.tsx'
import { LaborShares } from '../explore/LaborShares.tsx'
import { shareLink } from '../explore/laborShares.ts'
import { Exercise, JudgmentButton } from '../workspace/JudgmentCard.tsx'
import { JournalLink } from '../workspace/JournalLink.tsx'
import type { Labor } from '../workspace/judgment.ts'
import { fromLabor } from '../workspace/judgmentEvidence.ts'
import type { ReactNode } from 'react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { ArrowRight, ChartNoAxesCombined, Download, FlaskConical, ListChecks, MessageCircleQuestion, UsersRound } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { SaveStudy } from './Review.tsx'
import { subjects } from './researchSubjects.ts'
import { RecoveryResult } from '../workspace/RecoveryResult.tsx'
import { IndicatorPlan, SourceCheck } from './IndicatorPlan.tsx'
import { ComparisonForm, PresetForm } from './paired/PairSetup.tsx'
import { EconomyStudy } from './EconomyStudy.tsx'
import { comparisonHref, comparisonRoute, comparisonOffer, comparableYears } from './studyPlan.ts'
import { Country } from './StudyFields.tsx'
import { guideHref, guideRoute, type GuideActions } from './guideRoute.ts'
import { changeDirection, dateLabel, metrics, queryId, type Filter, type Snapshot } from '../shared/model.ts'
import { laborHref, laborRoute, parseQuestion, presetPlan, validYear, type Draft, type Topic } from './studyPlan.ts'
import { markRead, readBefore, storyHref, verifyHref, lastStoryHref, pointDelta } from '../home/storyRoute.ts'
import './studyGuide.css'

const PolicyStudy=loadView(()=>import('./policy/PolicyStudy.tsx').then(m=>m.PolicyStudy))
const FactorStudy=loadView(()=>import('./factors/FactorStudy.tsx').then(m=>m.FactorStudy))
const ReferencePlan=loadView(()=>import('./ReferencePlan.tsx').then(m=>m.ReferencePlan))

type Props = {
  snapshot:Snapshot, filter:Filter, question?:string, onAsk?:(text:string)=>void,
  onStart?:(tool:AnalysisTool)=>void, resumePair?:boolean, resumeFactors?:boolean,
  focusQuestion?:object, factorSearch?:string, onPair?:()=>void, onFactors?:(href:string)=>void,
  onGuideChange?:(href:string,country:string,dirty:boolean)=>void,
  onChart?:(question:string)=>void,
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
  population:['补充表只覆盖 15 岁及以上人口的年度总体比率，未提供所问分组、频率或人数。','This supplement covers overall annual ratios for ages 15+. The requested group, frequency or count is unavailable.'],
  combined:['当前只能分开查看这些指标，暂时无法判断它们之间的关系。请先问其中一项的变化。','These measures are only available separately. Ask about one trend at a time.'],
  scope:['仅能描述历史变化与关联，无法预测、证明因果或保证显著性。','Historical comparisons cannot predict outcomes, prove causation or guarantee significance.'],
  country:['请写明经济体。跨国研究可以比较同一指标，也可以分别写明两国各自的指标。','Name the economies and either one shared measure or one measure for each.'],
  future:['所选期间晚于当前批次的读取年，请选择历史年份。','The period starts after the current batch year. Choose an earlier year.'],
  rate:['利率示例仅支持美国联邦基金有效利率。其他口径请手动核对。','The rate example is limited to US FEDFUNDS. Review other series manually.'],
  period:['请核对年份和顺序。可以写“2020 年后”“2020 年以来”或“2020 至 2024 年”。','Check the dates and their order. Try “after 2020”, “since 2020” or “from 2020 to 2024”.'],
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
    {(['unemployment_rate','youth_unemployment_rate'] as const).map(metric=>
      snapshot.economies.find(e=>e.iso===d.country)?.cards.some(c=>c.indicator_id===metric&&c.latest)&&
      <a className="secondary" key={metric} href={'?'+new URLSearchParams({page:'overview',country:d.country,metric,range:'All'})}>
        {tr(metrics[metric].label)} · {zh?'查原表':'Source table'}</a>)}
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
    {!features.A&&chart}
    {features.A&&<ExecutiveLabel/>}
    <h3 role="status">{d.country} · {d.year-1}–{d.year} · {features.A?jobsTitle(d.changes,zh):direction}</h3>
    {features.A&&chart}
    <table aria-label={zh?'两项失业率的年度变化':'Annual changes in unemployment rates'}>
      <thead><tr><th scope="col">{zh?'人群':'Population'}</th><th scope="col">{d.year}</th><th scope="col">{zh?'较上年':'Annual change'}</th></tr></thead>
      <tbody>
        {(['unemployment_rate','youth_unemployment_rate'] as const).map(metric=>{
          const total=metric==='unemployment_rate'
          const current=d.inputs.find(r=>r.indicator_id===metric&&r.period.slice(0,4)===String(d.year))
          const delta=total?headline:youth
          return <tr key={metric}><th scope="row">{total?(zh?'总体失业率':'Headline unemployment'):(zh?'青年失业率':'Youth unemployment')}</th>
            <td>{current?current.value+'%':'—'}</td><td data-direction={changeDirection(delta)}>{movement(delta)}</td></tr>
        })}
      </tbody>
    </table>
    <p><strong>{zh?'青年减总体的差距':'Youth minus headline gap'} · <span data-direction={changeDirection(gap)}>{movement(gap,true)}</span></strong></p>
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
    <p>{zh?'查看结束年总体和 15–24 岁青年失业率（%），用前一年对照变化与差距。':'See headline and youth (ages 15–24) unemployment rates (%) for the end year, with the preceding year for comparison.'}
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
    {loading && <Loading kind="study" label={zh?'正在核对四个输入…':'Checking four inputs…'}/>}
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
    <p>{zh?'实际 GDP 可以看产出有没有恢复，失业率可以看就业有没有跟上。':'Real GDP tracks output and unemployment gives a view of the labor market.'}</p>
    <form onInput={()=>{confirm(0);onEdit()}} onSubmit={e=>{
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

function EconomyOffer({snapshot,draft:initial,applied,onApply,openChart,question}:{question:string,snapshot:Snapshot,draft:Extract<Draft,{topic:'economies'}>,openChart:()=>void} & GuideActions){
  const {zh,tr}=useLanguage()
  const [run,confirm]=useState(0)
  const [intent,pick]=useState<Objective|undefined>(initial.intent)
  const [match,chooseMatch]=useState<typeof initial>()
  const active=applied?.topic==='economies'?applied:{...initial,intent}
  const count=sharedCount(active,active.period)
  const shared=latestShared(snapshot,[active.country,active.peer],active.metric,count)
  const draft=!applied&&match&&shared.length?{...active,...asShared(active,shared,count)}:active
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
    <h2>{items.map(i=>i.name).join(' / ')} · {tr(metrics[metric].label)}{items[0].latest&&' · '+tr(items[0].latest.unit_display)}</h2>
    <div className="researchChoices">
      <GoalPicker value={draft.intent} change={intent=>{chooseMatch(undefined);pick(intent);if(applied)onApply({...draft,...newGoal(draft,intent)})}}/>
      {!!shared.length&&(match||active.members?.join()!==shared.join())&&<button type="button" onClick={()=>{
        chooseMatch(match?undefined:active)
        if(applied)onApply(match??{...draft,...asShared(draft,shared,count)})
      }}>{match?(zh?'恢复原区间':'Restore dates'):sharedLabel(zh,count,shared.length)}</button>}
    </div>
    {draft.timeMode==='matched'&&<p>{zh?'所选共同年':'Selected shared years'} · {draft.members?.join(', ')}</p>}
    {draft.omit&&<p>{zh?'对照剔除年':'Trial year excluded'} · {draft.omit}</p>}
    {requested && <p>{zh?'提问期间':'Requested years'} · <strong>{requested}</strong></p>}
    <div className="guideGrid">{items.map(({iso,name,latest})=>
      <div className="guideAxis" key={iso}>
        <strong>{name} · {iso}</strong>
        {latest?<span>{zh?'最近观测':'Last observation'} · {tr(dateLabel(latest.period,latest.frequency))}</span>:
          <span>{zh?'未收录该指标':'Indicator unavailable'}</span>}
      </div>
    )}</div>
    {period?.through&&(period.through>snapshot.retrieved.slice(0,4)||draft.timeMode==='calendar'&&period.through===snapshot.retrieved.slice(0,4))?
      <p role="alert">{zh?'比较年份超出本批次，请重新提问。':'Dates exceed this batch. Please review the years.'}</p>:
    !available?<p role="status">{zh?'两国数据缺失或口径不一致，暂不能直接对照。':'Both economies need comparable observations in the same units and frequency.'}</p>:<>
      {common && <p>{zh?'所选日历年内，两国均有记录':'Shared observations within the requested calendar years'}
        {' · '}<strong>{common.length}{zh?' 年':common.length===1?' year':' years'}</strong>
        {common.length>0 && ' · '+(Number(common.at(-1))-Number(common[0])+1===common.length && common.length>1?
          common[0]+'–'+common.at(-1):common.join(zh?'、':', '))}
      </p>}
      <p>{requested?(zh?'按指定日历年比较。缺测年份保留为空，差距只在两国都有数据时计算。':
        'Compare the stated calendar years. Gaps remain empty. Differences require both values.'):
        (zh?'未指定期间，查看所有年份的共同观测。':'No dates specified. Compare all available years.')}</p>
      <div className="labActions">
        <button type="button" className="labPrimary" onClick={()=>{onApply(applied??draft);confirm(i=>i+1)}}>
          {applied?(zh?'重新核对':'Recheck'):(zh?'确认并研究 ':'Confirm and analyze ')+(requested||(zh?'全部年份':'all years'))}
          <ArrowRight size={16}/></button>
        <a className="secondary" href={href} onClick={()=>{passQuestion(href,question);openChart()}}>{zh?'打开跨国比较图':'Open comparison chart'}<ChartNoAxesCombined size={16}/></a>
      </div>
    {!applied&&<details><summary>{zh?'编辑经济体、指标或年份':'Edit economies, measure or years'}</summary>
      <CrossPlan key={href} question={question} initial={draft} snapshot={snapshot}/></details>}
      {applied?.topic==='economies'&&<EconomyStudy key={queryId(snapshot)+run} snapshot={snapshot} plan={applied}
        reveal={run>0||!history.state?.restoreCompare?.offer} onApply={onApply}/>}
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
  const goal=readAnnual(p)
  if(!goal)return null
  const offer:Extract<Draft,{topic:'economies'}>={topic:'economies',country,peer,metric:key as keyof typeof metrics,...goal,
    ...(from&&through?{period:{from,through}}:{})}
  return comparisonOffer(offer,asOf).href===href?offer:null
}

function GuideForm({snapshot,filter,question:initial='',onGuideChange,onChart}:Props){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const countries=snapshot.economies.map(e=>e.iso)
  const link=guideRoute(params,countries)
  const applied=link.status==='valid'?link.plan:undefined
  const launch=link.status==='none'&&(params.get('topic')==='labor'||params.has('laborYear')||params.has('draftYear'))
  const route=laborRoute(params,countries)
  function interpret(text:string){
    const parsed=parseQuestion(text,+snapshot.retrieved.slice(0,4))
    return 'error' in parsed?parsed:{...parsed,country:parsed.topic==='financial_inclusion'||parsed.topic==='shares'&&!parsed.country?filter.country:parsed.country}
  }
  // The landing form hands off the question in memory. Only confirmed settings belong in a link.
  const returning=!!history.state?.restoreCompare?.offer
  const [submitted]=useState(()=>!returning && link.status==='none' && !launch && !params.has('pair') && initial?interpret(initial):null)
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
  const [question,write]=useState(submitted||returning?initial:applied?.topic==='economies'||applied?.topic==='shares'?originalQuestion():labDraft(snapshot))
  const [composing,ime]=useState(false)
  const answer=useInquiry(snapshot,composing||applied||draft&&!submitted?'':question)
  const [savedQuestion,rememberQuestion]=useState('')
  const [problem,report]=useState<Extract<ReturnType<typeof parseQuestion>,{error:string}>|null>(submitted && 'error' in submitted?submitted:null)
  const {clarify,missing,mismatch,denominator}=problem??{}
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
    if(draft?.topic!=='shares'||applied)return
    onGuideChange?.(guideHref(draft),draft.country,false)
    if(question)keepQuestion(question)
  },[draft,applied,onGuideChange,question])
  useLayoutEffect(()=>{
    // Initial hand-off from the lab is a draft, even when it names another economy.
    if(pending)onGuideChange?.(entry,filter.country,true)
  },[pending,entry,filter.country,onGuideChange])
  const actions:GuideActions={
    applied,
    onApply:plan=>{onGuideChange?.(guideHref(plan),plan.country,false);if(plan.topic==='economies'&&question.trim()!==originalQuestion())keepQuestion(question.trim())},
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
    if(question.trim()&&!Object.values(topics).some(labels=>labels.includes(question)))rememberQuestion(question)
    if(topic==='recovery'||topic==='indicators'){
      const prompt=topics[topic][zh?0:1]
      write(prompt)
      prepare(prompt)
      return
    }
    write('')
    choose({topic,country:topic==='labor'||topic==='financial_inclusion'?filter.country:'USA'})
  }
  function renderPlan(plan:Draft){
    const key=queryId(snapshot)
    switch(plan.topic){
      case 'shares':return <LaborShares plan={plan} snapshot={snapshot}/>
      case 'economies':return <EconomyOffer question={question} snapshot={snapshot} draft={plan} openChart={()=>onChart?.(question)} {...actions}/>
      case 'reference':return <Deferred view="reference"><ReferencePlan key={key} snapshot={snapshot} draft={plan} {...actions}/></Deferred>
      case 'comparison':return <ComparisonForm key={key} snapshot={snapshot} draft={plan}/>
      case 'indicators':return <IndicatorPlan key={key} snapshot={snapshot} draft={plan} compare={choose} {...actions}/>
      case 'recovery':return <RecoveryPlan key={key} snapshot={snapshot} draft={plan} {...actions}/>
      case 'labor':return <LaborPlan snapshot={snapshot} draft={plan} confirmed={confirmed} fromStory={fromStory}/>
      default:return <PresetForm snapshot={snapshot} draft={{...plan,topic:plan.topic}}/>
    }
  }
  const examples=<div className="guideExamples">
    {(Object.keys(topics) as Topic[]).map(t=><button key={t} className="secondary" aria-pressed={draft?.topic===t && (!question || topics[t].includes(question))} onClick={()=>example(t)}>{topics[t][zh?0:1]}</button>)}
    <button className="secondary" onClick={()=>{if(question.trim())rememberQuestion(question);write('');choose({topic:'phillips',country:filter.country})}}><ListChecks size={15}/>{zh?'手动配置':'Manual setup'}</button>
  </div>
  const manual=original&&!draft&&!initial&&link.status==='none'&&!launch&&!params.has('pair')&&
    params.get('setup')==='pair'&&params.getAll('setup').length===1&&countries.includes(filter.country)
  if(manual)return <div className="mpLab studyGuide">
    <section className="labBox manualPlan" aria-labelledby="manual-title" onInput={()=>onGuideChange?.(location.search,filter.country,true)}>
      <PresetForm snapshot={snapshot} draft={{topic:'phillips',country:filter.country}} onRun={navigate}/>
    </section>
  </div>
  return <div className="mpLab studyGuide">
    {(link.status==='invalid'||original&&params.has('pair')&&draft?.topic!=='comparison') && <p role="alert" className="notice">
      {zh?'链接中的研究条件无效、重复或互相冲突。请重新输入问题并核对方案。':'The link has invalid, duplicate, or conflicting settings. Enter a question to review a new plan.'}
    </p>}
    {original && launch?<div className="guideTitle">
      <h2>{fromStory?(zh?'核对失业率':'Verify unemployment rates'):(zh?'就业盲区对照':'Youth and headline unemployment')}</h2>
      <a href={'?page=research&guide=1&country='+filter.country}>{zh?'另选研究问题':'Choose another question'}<ArrowRight size={15}/></a>
    </div>:<section className="labBox">
      <h2>{zh?'从一个问题开始':'Start with a question'}</h2>
      <form className="guideAsk" onSubmit={e=>{
        e.preventDefault()
        if(!composing&&question.trim()&&!answer.submit())prepare(question.trim())
      }}>
        <input required onCompositionStart={()=>ime(true)} onCompositionEnd={()=>ime(false)} aria-label={zh?'研究问题（中文或英文）':'Research question in English or Chinese'} maxLength={150}
          placeholder={applied||draft?.topic==='comparison'?(zh?'下方方案已恢复，也可以输入新问题':'Plan restored below. You can also ask a new question.'):topics.recovery[zh?0:1]}
          value={question} onChange={e=>{write(e.target.value);choose(null,!!e.target.value.trim())}}/>
        <button className="labPrimary" disabled={!question.trim()}>{answer.result?(zh?'查看回答':'See answer'):zh?'生成方案':'Prepare plan'}</button>
      </form>
      {answer.result}
      {savedQuestion&&<button className="secondary" onClick={()=>{
        write(savedQuestion);rememberQuestion('');choose(null,true)
        document.querySelector<HTMLInputElement>('.guideAsk input')?.focus()
      }}>{zh?'恢复刚才输入的问题':'Restore my question'}</button>}
      {answer.result?null:problem?.repair?<CrossPlan question={question} initial={problem.repair} snapshot={snapshot}/>:
      mismatch?<div className="guideIssues">
        <p role="status"><strong>{mismatch.label[zh?0:1]}</strong></p>
        {mismatch.lookup&&<SourceCheck lookup={mismatch.lookup} snapshot={snapshot}/>}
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
        <p role="status">{zh?'你更想了解哪方面？已保留国家和时间。':'Which topic? The economy and dates stay the same.'}</p>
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
      {denominator&&<a className="secondary" href={shareLink('e',denominator.country||filter.country,denominator.period)} onClick={e=>passQuestion(e.currentTarget.search,question)}>
        {zh?'查就业人口占比（占 15 岁及以上人口）':'View employed share of the population aged 15+'} →</a>}
      {applied || (submitted && draft) || draft?.topic==='shares' || draft?.topic==='economies' || draft?.topic==='reference' || draft?.topic==='comparison' || problem?<details className="otherExamples">
        <summary>{zh?'其他问题示例与手动配置':'Other examples and manual setup'}</summary>{examples}
      </details>:examples}
    </section>}
    {draft && <section className="labBox" key={step} tabIndex={-1} ref={planBox}>
      {original && launch && route.invalid && <p role="alert">{zh?'链接中的经济体、年份或方法无效，请重新选择后确认。':'Invalid economy, year or method in the link. Review and confirm again.'}</p>}
      {!confirmed && draft.topic!=='shares' && draft.topic!=='comparison' && !requiresConfirmation(draft) && <div className="guideTag">{original&&params.has('draftYear')?(zh?'仅恢复方案 · 待确认':'Plan restored · Review required'):(zh?'待确认':'Awaiting confirmation')}</div>}
      {renderPlan(draft)}
    </section>}
  </div>
}

export function StudyGuide(props:Props){
  if(props.factorSearch)return <Deferred view="factors"><FactorStudy snapshot={props.snapshot} search={props.factorSearch} onPair={props.onPair}/></Deferred>
  const route=new URLSearchParams(location.search)
  if(features.B&&route.has('okun'))return <OkunStudy snapshot={props.snapshot} onGuideChange={props.onGuideChange}/>
  if(route.has('plan'))return <GuideForm {...props}/>
  if(route.get('guide')==='1'&&route.has('policy'))return <Deferred view="policy"><PolicyStudy snapshot={props.snapshot}/></Deferred>
  if(route.get('guide')==='1')return <GuideForm {...props}/>
  return <><StudyHome {...props}/><StudyExamples {...props}/></>
}

const starters=[
  {id:'jobs',label:['美国失业率','US jobless rate'],question:['美国2023年失业率是多少？','What was the US unemployment rate in 2023?']},
  {id:'prices',label:['中日通胀','China vs Japan CPI'],question:['中国和日本过去十年通胀率谁高？','Which had higher inflation over the past ten years, China or Japan?']},
  {id:'cross',label:['物价与利率','US–China pair'],question:['中国的 CPI 和美国的政策利率是否同步？','Do China’s CPI and the US policy rate move together?']},
]

export function StudyHome({snapshot,filter,onAsk,focusQuestion,onStart,resumePair,resumeFactors}:Props){
  const {zh,tr}=useLanguage()
  const [text,write]=useState(()=>labDraft(snapshot))
  const [composing,ime]=useState(false)
  const answer=useInquiry(snapshot,composing?'':text)
  const field=useRef<HTMLInputElement>(null)
  const lastTool=useRef<AnalysisTool|undefined>(undefined)
  useEffect(()=>{
    if(!focusQuestion)return
    const origin=lastTool.current&&document.getElementById('analyze-'+lastTool.current)
    lastTool.current=undefined
    if(origin)origin.focus({preventScroll:true})
    else field.current?.focus({preventScroll:true})
  },[focusQuestion])
  const lang=zh?0:1
  const custom=!!text.trim() && !starters.some(item=>item.question.includes(text))
  const intent=custom?parseQuestion(text,+snapshot.retrieved.slice(0,4)):null
  const plan=intent&&'topic' in intent?intent:null
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const axis=(iso:string,id:keyof typeof metrics)=>name(iso)+' '+tr(metrics[id].label)
  const preview=plan?.topic==='comparison'&&plan.yCountry&&plan.y?
    (zh?'跨国配对 · ':'Cross-country pair · ')+axis(plan.country,plan.x)+' × '+axis(plan.yCountry,plan.y):
    plan?.topic==='economies'?(zh?'跨国比较 · ':'Country comparison · ')+name(plan.country)+' / '+name(plan.peer)+' · '+tr(metrics[plan.metric].label):
      (zh?'生成方案后，可核对国家、年份和指标。':'Review the economy, dates and indicators in your plan.')
  function fill(value:string){
    write(value)
    field.current?.focus({preventScroll:true})
  }
  const guide='?page=research&guide=1&setup=pair&country='+filter.country
  return <section className="mpLab studyGuide studyHome" aria-label={zh?'提问与分析':'Ask & analyze'}>
    {onStart&&<AnalysisIndex resumePair={resumePair} resumeFactors={resumeFactors} start={tool=>{
      if(tool==='overview'||tool==='comparison')answer.remember()
      else lastTool.current=tool
      onStart(tool)
    }}/>}
    <div className="guideTitle">
      <h2 id="study-home">{zh?'中英文提问':'Ask a question'}</h2>
      <a id="analyze-setup" href={guide} onClick={e=>{
        if(!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey&&e.button===0)answer.remember()
      }}>{zh?'自选指标和时段':'Manual setup'}<ArrowRight size={15}/></a>
    </div>
    <form className="guideAsk" onSubmit={event=>{
      event.preventDefault()
      if(!composing&&text.trim()&&!answer.submit())onAsk?.(text.trim())
    }}>
      <input ref={field} onCompositionStart={()=>ime(true)} onCompositionEnd={()=>ime(false)} required aria-label={zh?'研究问题（中文或英文）':'Research question in English or Chinese'} maxLength={150}
        placeholder={zh?'国家、指标、年份':'Country & metric'} value={text} onChange={e=>write(e.target.value)}/>
      <button className="labPrimary" disabled={!text.trim()}>{answer.result?(zh?'查看回答':'See answer'):zh?'生成方案':'Prepare plan'}<ArrowRight size={16}/></button>
    </form>
    {answer.result??(custom?<div className="studyPromptNote">
      <span role="status">{preview}</span>
      <button type="button" onClick={()=>fill('')}>{zh?'清空':'Clear'}</button>
    </div>:<div className="studyPrompts" role="group" aria-label={zh?'填入示例问题':'Insert an example question'}>
      <span>{zh?'示例':'Try'}</span>
      {starters.map(item=><button key={item.id} type="button" data-question={item.id}
        aria-pressed={item.question.includes(text)} title={item.question[lang]}
        onClick={()=>fill(item.question[lang])}>{item.label[lang]}</button>)}
    </div>)}
  </section>
}

export function StudyExamples({snapshot,filter,onFactors}:Props){
  const {zh}=useLanguage()
  function example(e:React.MouseEvent<HTMLAnchorElement>){
    if(!onFactors||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
    e.preventDefault()
    onFactors(e.currentTarget.search)
  }
  const last=new URLSearchParams(lastStoryHref(snapshot.economies,true))
  const same=last.get('country')===filter.country
  const year=same?last.get('year')!:'2023'
  const factors=new URLSearchParams(factorLink)
  factors.set('country',filter.country)
  return <section className="studyGuide studyExamples" aria-labelledby="analysis-topics">
      <h2 id="analysis-topics">{zh?'专题与练习':'Topics and practice'}</h2>
      <a className="quickJobs" href={laborHref(filter.country,year,same)}>
        <UsersRound size={16}/>{zh?'对照总体与青年失业率':'Compare total and youth unemployment'}
        <small>{filter.country} · {+year-1}–{year}{zh?' 示例':' example'}</small>
      </a>
      {features.B&&<a className="okunLink" href={okunHref({country:filter.country,start:'',end:''})}>
        <ChartNoAxesCombined size={16}/>{zh?'检验经济增速与失业率变化的关系':'Test growth against changes in unemployment'}
      </a>}
      <div>
        <a onClick={example} href={'?'+factors}><ChartNoAxesCombined size={16}/>{zh?'增长与就业的多因素分析':'Model growth and employment'}</a>
        <a onClick={example} href={'?'+factors+'&write=1'}>{zh?'先写预期':'Write first'}</a>
      </div>
      <a className="openNotebook" href={comparisonHref(filter.country,presetPlan('phillips'))}>
        <ListChecks size={16}/>{zh?'写分析笔记 · 失业率与通胀':'Analyze unemployment and inflation with notes'}
      </a>
      <a href={policyLink}><FlaskConical size={16}/>{zh?'用合成数据练习政策分析':'Methods exercise · Synthetic data'}</a>
      <a className="topicQuestions" href={'?page=research&guide=1&country='+filter.country}>
        <MessageCircleQuestion size={16}/>{zh?'按主题选问题':'Browse questions by topic'}
      </a>
  </section>
}
