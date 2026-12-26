import { Executive } from '../shared/Executive.tsx'
import { seriesBrief } from '../shared/seriesBrief.ts'
import { features } from '../shared/features.ts'
import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Country, useRevealResult } from './StudyFields.tsx'
import { useQuery } from '../shared/api.ts'
import { useSupplement } from '../app/useSupplement.ts'
import { compactValue, dateLabel, metrics, queryId, suffix, type Economy, type Metric, type Snapshot } from '../shared/model.ts'
import type { Draft } from './studyPlan.ts'
import type { SuggestedMetric } from './questionIntent.ts'
import type { Observation } from '../workspace/recovery.ts'
import { annualCoverage, fedFundsCard } from './guideCoverage.ts'
import { validYear, type GuideActions } from './guideRoute.ts'
import type { SourceLookup } from './questionQualifiers.ts'

export function SourceCheck({lookup,snapshot}:{lookup:SourceLookup,snapshot:Snapshot}){
  const {zh,tr}=useLanguage()
  const {country,metric,period}=lookup
  const select=(source:Snapshot)=>source.economies.find(e=>e.iso===country)?.cards.find(c=>c.indicator_id===metric)
  const current=select(snapshot)
  const quarterly=metric==='gdp_real_level_usa'
  // A compact catalog can omit history. Only load the requested series for
  // an explicit historical quarter, in the same batch, after question handoff.
  const need=quarterly&&period&&current?.latest&&period<current.latest.period&&!current.points.length
  const extra=useSupplement(snapshot,need?metric:null)
  const card=extra.data?select(extra.data):current
  const latest=card?.latest
  const requested=period?tr(dateLabel(period,'quarterly')):tr(metrics[metric].label)
  if(!card||!latest||latest.frequency!==(quarterly?'quarterly':'monthly')||
    (quarterly?(latest.source.system!=='fred'||latest.source.code!=='GDPC1'||latest.unit!=='billions_chained_2017_usd_saar'):latest.source.system!=='bis')){
    return <p>{requested} · {zh?'这批数据未能核对该序列。':'Series unavailable in this batch.'}</p>
  }
  // A card can contain metadata and the latest value before the user has
  // opened its whole series. Never substitute the latest for a requested date.
  const target=quarterly?period:latest.period
  const matches=card.points.filter(p=>p.period===target&&p.code===latest.source.code&&p.provider===latest.source.system)
  const row=target===latest.period?latest:matches.length===1?matches[0]:null
  const amount=row?.value
  const href='?'+new URLSearchParams({page:'overview',country,metric,range:'All'})
  return <>
    <p role="status">{target?tr(dateLabel(target,latest.frequency)):requested} · {latest.source.system.toUpperCase()} · {latest.source.code} · {extra.loading?
      (zh?'正在核对原值…':'Checking the observation…'):target&&typeof amount==='number'&&Number.isFinite(amount)?
      <strong>{amount.toLocaleString('en-US',{maximumFractionDigits:10})} {tr(latest.unit_display)}</strong>:
      (zh?'请在原表核对所问期间。':'Check the requested dates in the source table.')}</p>
    <a className="secondary" href={href}>{quarterly?(zh?'查看美国季度实际 GDP':'Open quarterly US real GDP'):
      (zh?'查看国际政策利率':'Open international policy rate')} · {country}</a>
  </>
}

const why:Record<SuggestedMetric,[string,string]>={
  unemployment_rate:['找工作难不难，可以参考劳动力中失业者的占比。它无法直接衡量求职花费的时间。','The share of the labor force out of work gives context for job searches. It cannot measure time spent searching.'],
  youth_unemployment_rate:['年轻人找工作，可以看 15–24 岁劳动力中的失业比例。这个年龄组与应届毕业生的范围不同。','For young job seekers, look at unemployment among ages 15–24. This group differs from recent graduates.'],
  cpi_inflation:['用 CPI 年涨幅近似衡量商品涨价速度。它也包含消费服务，无法单独反映商品价格。','Annual CPI inflation approximates price growth. It includes consumer services as well as goods.'],
  gdp_real_growth:['经济发展快慢，可以看剔除价格变化后，产出比上一年增长了多少。','Compare production with the previous year after adjusting for price changes.'],
  gdp_real_level:['经济规模可以看按不变价计算的国内产出，适合同一经济体逐年对照。','Use inflation-adjusted output in local currency to track the size of one economy over time.'],
  health_expenditure_pct_gdp:['看全社会医疗卫生支出占 GDP 的比重。个人看病自付金额需要其他数据。','Health spending as a share of GDP measures national spending. Out-of-pocket costs require separate data.'],
  internet_users_pct:['网络普及程度可以看实际使用互联网的人口占比。','The share of people using the internet indicates how widespread use is.'],
  account_ownership_pct:['看成年人拥有金融机构或移动支付账户的比例。仅调查年份有记录。','This survey measures adults with a financial institution or mobile money account.'],
  digital_payments_made_pct:['看过去一年使用过数字支付收款或付款的成年人占比。','This survey covers adults who made or received digital payments in the past year.'],
  mobile_subscriptions_per100:['看每百人的移动电话订阅数。一人可以有多张卡。','Subscriptions per 100 people include multiple SIMs per person.'],
  tertiary_enrollment:['高等教育毛入学率反映就读规模，可能超过 100%，不能当作录取率。','Gross enrollment can exceed 100%. It cannot tell you the chance of admission.'],
  neet_rate:['看既没在上学或培训、也没有工作的青年占比。','This includes young people outside education, employment and training.'],
  policy_rate:['用美国联邦基金有效利率了解资金成本的背景。个人实际借款利率需另查。','US effective federal funds rates give context on funding conditions. Household borrowing rates require separate data.'],
}
export function explainMetric(id:Metric,zh:boolean){
  return Object.hasOwn(why,id)?why[id as SuggestedMetric][zh?0:1]:''
}

type Selection={snapshot:Snapshot,country:string,from:string,through:string,ids:SuggestedMetric[]}

function IndicatorResults({snapshot,country,from,through,ids,changeYears}:Selection & {
  changeYears:(start:string,end:string)=>void
}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams({country,range:'All',metric:ids[0],indicators:ids.join(',')})
  const {data,error}=useQuery<{history:Observation[]}>('/api/country?'+params,queryId(snapshot))
  const resultRef=useRevealResult(!!data)
  if(error)return <p role="alert">{tr(error)}</p>
  if(!data)return <p role="status">{tr('Loading country profile…')}</p>
  const latestYear=+snapshot.retrieved.slice(0,4)
  const start=String(latestYear-5),end=String(latestYear-1)
  const fullYears=+from===latestYear-4 && +through===latestYear &&
    ids.every(id=>annualCoverage(data.history.filter(row=>row.indicator_id===id),start,end)?.count===5)
  const period=from&&through?from+'–'+through:from?(zh?from+' 年起':'From '+from):through?(zh?'截至 '+through:'Through '+through):''
  function selected(id:SuggestedMetric){
    return data!.history.filter(r=>r.indicator_id===id && r.period.slice(0,4)>=from &&
      (!through || r.period.slice(0,4)<=through)).sort((a,b)=>b.period.localeCompare(a.period))
  }
  const stories=features.A?ids.flatMap(id=>{
    const rows=selected(id).reverse().filter(r=>r.value!=null)
    if(!rows.length||rows.some(r=>r.source!==rows[0].source||r.frequency!==rows[0].frequency||r.unit!==rows[0].unit))return []
    const brief=seriesBrief(id,country,rows.map(r=>({period:r.period,value:r.value!})),p=>tr(dateLabel(p,rows[0].frequency)),zh)
    return brief?[{...brief,measure:tr(metrics[id].label)}]:[]
  }):[]
  const main=stories.find(s=>!s.limited)??stories[0]
  const rest=stories.filter(s=>s!==main).map(s=>s.measure+' · '+s.span+' · '+s.title).join(zh?'。':' · ')
  return <div className="guideResult" ref={resultRef}>
    {main&&<Executive scope={country+' · '+main.measure} brief={{...main,note:rest||main.note}}/>}
    <h3 role="status">{country} · {period && period+' · '}{zh?'所选期间内各指标的最新值':'Latest values within the selected period'}</h3>
    <p>{zh?'链接保留研究条件，重开时按当前批次读取。各项数据的最新时间可能不同。展开可查看原始记录，“—”表示缺失。':'The link retains your settings. Reopening uses the current batch. Latest periods may differ. Expand each series for observations. A dash means missing.'}</p>
    <div className="guideGrid">{ids.map(id=>{
      const history=selected(id)
      const observed=history.filter(r=>r.value!==null)
      const coverage=annualCoverage(history,from,through)
      const latest=observed[0]
      const prior=from?observed.at(-1):observed[1]
      const label=tr(metrics[id].label)
      const value=(r:Observation)=>r.value===null?'—':compactValue(r.value)+suffix(r.unit)
      const date=(r:Observation)=>tr(dateLabel(r.period,r.frequency))
      return <div key={id} className="guideAxis indicatorValues">
        <h3>{label}</h3>
        {coverage && <span>
          {coverage.count}/{coverage.total}{zh?' 年有数据':' years observed'}
          {coverage.missing.length>0 && (coverage.missing.length<=5
            ? (zh?'，缺 ':' · Missing ')+coverage.missing.join(zh?'、':', ')
            : (zh?'，缺 '+coverage.missing.length+' 年':' · '+coverage.missing.length+' missing years'))}
        </span>}
        {latest?<><strong>{prior && prior!==latest && prior.unit===latest.unit && prior.source===latest.source && prior.vintage===latest.vintage &&
          <>{date(prior)} · {value(prior)} → </>}{date(latest)} · {value(latest)}</strong>
          <small>{tr(latest.source??'—')} · {zh?'版本':'Vintage'} {latest.vintage??'—'}</small>
          <details>
            <summary>{zh?'按期查看数据':'View observations'} · {history.length}</summary>
            <div className="labTable"><table aria-label={label}>
              <thead><tr><th>{zh?'期间':'Period'}</th><th>{zh?'数值':'Value'}</th><th>{zh?'版本':'Vintage'}</th></tr></thead>
              <tbody>{history.map(r=><tr key={r.period}><th scope="row">{date(r)}</th>
                <td>{r.value===null?'—':String(r.value)+suffix(r.unit)}</td><td>{r.vintage??'—'}</td></tr>)}</tbody>
            </table></div>
          </details>
          <a href={'?'+new URLSearchParams({page:'overview',country,metric:id,range:'All'})}>
            {zh?'查看全部年份趋势':'View full trend'}<ArrowRight size={15}/>
          </a>
        </>:<p>{zh?'所选期间没有该指标的观测值。':'No observations in the selected period.'}</p>}
      </div>
    })}</div>
    {fullYears && <button type="button" className="secondary" onClick={()=>changeYears(start,end)}>
      {zh?'改看最近五个完整年':'Use five complete years'} · {start}–{end}
    </button>}
  </div>
}

function indicatorWarning(economy:Economy|undefined,rate:boolean,{ids,from,through,snapshot}:Selection,zh:boolean){
  if(!economy)return zh?'请补选经济体。':'Choose an economy.'
  if(!ids.length)return zh?'请至少选择一个指标。':'Choose at least one indicator.'
  if((from&&!validYear(from))||(through&&!validYear(through))||(through&&from>through)){
    return zh?'请核对起止年份和先后顺序。':'Check the years and their order.'
  }
  const batchYear=snapshot.retrieved.slice(0,4)
  if(from>batchYear||through>batchYear)return zh?'所选期间超出当前批次的读取年，请改选历史年份。':'This period exceeds the current batch year. Choose an earlier year.'
  if(rate&&!fedFundsCard(economy))return zh?'该方案仅支持美国月度联邦基金有效利率。':'This plan supports US monthly FEDFUNDS only.'
  return ''
}

export function IndicatorPlan({snapshot,draft,compare,applied,onApply,onEdit}:{
  snapshot:Snapshot,draft:Extract<Draft,{topic:'indicators'}>,compare:(plan:Extract<Draft,{topic:'comparison'}>)=>void
} & GuideActions){
  const {zh,tr}=useLanguage()
  const restored=applied?.topic==='indicators'?applied:undefined
  const initial=restored??draft
  const [country,choose]=useState(initial.country)
  const [from,setFrom]=useState(initial.period?.from??'')
  const [through,setThrough]=useState(initial.period?.through??'')
  const [ids,select]=useState(initial.metrics)
  const [accepted,accept]=useState(false)
  // A shared link can never stand in for explicit agreement to FEDFUNDS.
  const [run,confirm]=useState(restored && !restored.metrics.includes('policy_rate')?1:0)
  const economy=snapshot.economies.find(e=>e.iso===country)
  const rate=ids.includes('policy_rate')
  const selection={snapshot,country,from,through,ids}
  const warning=indicatorWarning(economy,rate,selection,zh)
  const blocked=!!warning||(rate&&!accepted)
  function apply(start:string,end:string){
    if(blocked)return
    const period=start||end?{from:start,...(end?{through:end}:{})}:undefined
    onApply({...draft,country,metrics:ids,period})
    confirm(n=>n+1)
  }
  return <>
    {(!run||warning) && <div className="guideTag">{zh?'待确认':'Awaiting confirmation'}</div>}
    <h3>{zh?'这个问题可以看哪些数据？':'Which indicators fit your question?'}</h3>
    {draft.missingIncome && <div className="guideIssues" role="status">
      {zh?'可以查看物价变化。当前缺少工资或收入数据，因此无法判断收入有没有跟上物价。':'Price changes are available. The catalog lacks wages and income, so it cannot show whether pay kept up with prices.'}
    </div>}
    <p>{draft.broad?(zh?'生活好不好有多种衡量方式。这里可以看就业、物价和经济增长，缺少家庭收入和生活满意度数据。':'Living standards have many dimensions. These indicators cover work, prices and growth. Household income and satisfaction are unavailable.') :
      (zh?'根据你的问法推荐了以下指标。勾选想看的数据，年份留空可查看全部期间。':'Choose the measures that fit your question. Leave years blank for the full history.')}</p>
    <form onInput={()=>{confirm(0);onEdit()}} onSubmit={e=>{e.preventDefault();apply(from,through)}}>
      <div className="guideGrid">{draft.metrics.map(id=>{
        const card=economy?.cards.find(c=>c.indicator_id===id)
        return <label key={id} className="guideAxis indicatorChoice">
          <span className="labCheck"><input type="checkbox" checked={ids.includes(id)}
            onChange={e=>{
              if(id==='policy_rate')accept(false)
              select(e.target.checked?[...ids,id]:ids.filter(k=>k!==id))
            }}/>{tr(metrics[id].label)}</span>
          <span>{why[id][zh?0:1]}</span>
          {card?.latest && <small>{[tr(card.latest.frequency),tr(card.latest.unit_display),card.latest.source.code].join(' · ')}</small>}
        </label>
      })}</div>
      <div className="labInputs">
        <Country snapshot={snapshot} value={country} select={c=>{choose(c);accept(false)}}/>
        <label>{zh?'起始年':'Start year'}<input type="number" min="1801" max="2200" value={from} onChange={e=>setFrom(e.target.value)}/></label>
        <label>{zh?'截止年':'End year'}<input type="number" min="1801" max="2200" value={through} onChange={e=>setThrough(e.target.value)}/></label>
      </div>
      {rate && <label className="labCheck"><input type="checkbox" checked={accepted} required onChange={e=>accept(e.target.checked)}/>
        {zh?'确认使用美国月度联邦基金有效利率（FRED · FEDFUNDS）。':'Use the monthly US effective federal funds rate (FRED · FEDFUNDS).'}</label>}
      {warning && <p role="status">{warning}</p>}
      <div className="labActions"><button className="labPrimary" disabled={blocked}>
        {run?(zh?'重新核对':'Recheck'):(zh?'确认并查看数据':'Confirm and view data')}<ArrowRight size={16}/>
      </button>
      {ids.length>=1 && ids.length<=2 && <button type="button" className="secondary"
        onClick={()=>compare({topic:'comparison',country,x:ids[0],y:ids[1]??'',period:{from,through}})}>
        {ids.length===1?(zh?'添加指标做对比':'Add a measure to compare'):(zh?'分析两项的同期关系':'Compare the two series')}<ArrowRight size={16}/>
      </button>}
      {ids.length>2 && <small>{zh?'勾选其中两项可分析同期关系。':'Select two measures to study their relationship.'}</small>}
      </div>
    </form>
    {!!run && !blocked && <IndicatorResults key={run} {...selection}
      changeYears={(start,end)=>{setFrom(start);setThrough(end);apply(start,end)}}/>}
  </>
}
