import { features } from '../shared/features.ts'
import { ExecutiveLabel } from '../shared/Executive.tsx'
import { hosted } from '../shared/runtime.ts'
import { type ReactNode } from 'react'
import { ArrowDownRight, ArrowUpRight, ChevronDown, ScanSearch } from 'lucide-react'
import { useBrief } from './BriefTopics.tsx'
import { IssueLead, IssueSections, IssueTest } from './CountryIssue.tsx'
import { Crosshair, usePlotWindow } from '../charts/PlotWindow.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { dateLabel, metrics, provider } from '../shared/model.ts'
import { issueContext } from './issueContext.ts'
import type { PolicyNote, Reading } from './briefingEvidence.ts'
import { percent, type BriefingStory } from './briefingStory.ts'

const precise=new Intl.NumberFormat('en-US',{maximumFractionDigits:5})

function History({chart}:{chart:BriefingStory['chart']}){
  const {zh,tr}=useLanguage()
  const {pairs,g,other}=chart
  const zoom=usePlotWindow(pairs.length)
  const {cursor:index,lo:start,hi:end,move:pick}=zoom
  if(pairs.length<3)return null
  const selected=pairs[index]
  const values=pairs.flatMap(p=>[p.a,p.b])
  const lo=Math.floor(Math.min(0,...values)),hi=Math.max(1,Math.ceil(Math.max(...values)))
  const x=(i:number)=>34+(i-start)*298/(end-start)
  const y=(v:number)=>12+105*(hi-v)/(hi-lo)
  const name=(r:Reading)=>tr(metrics[r.key].label)
  const detail=(p:typeof selected)=>p.year+' · '+name(g)+' '+percent(p.a)+' · '+name(other)+' '+percent(p.b)
  return <figure className="brHistory">
    <figcaption aria-live="polite">
      <strong>{selected.year}</strong>
      <span>{name(g)} <b>{percent(selected.a)}</b></span>
      <span>{name(other)} <b>{percent(selected.b)}</b></span>
    </figcaption>
    <svg viewBox="0 0 348 132" {...zoom.slider(zh?'历史对照':'Historical context',detail(selected),x)}>
      {(lo<0 && hi>0?[hi,0,lo]:[hi,hi/2,lo]).map(t=><g key={t}>
        <line x1={34} x2={332} y1={y(t)} y2={y(t)} stroke={t===0?'#75969e':'#3a555f'} strokeDasharray={t===0?'':'3 4'}/>
        <text x={26} y={y(t)+4} textAnchor="end" fill="#b6cdd2" fontSize={11}>{t}</text>
      </g>)}
      <Crosshair x={x(index)} y={y(selected.a)} top={5} bottom={125} left={34} right={332}/>
      {(['a','b'] as const).map((key,k)=><g key={key} stroke={k?'#ffc67a':'#69e5c3'}>
        <polyline fill="none" strokeWidth={2.4} strokeLinejoin="round" points={pairs.map((p,i)=>i<start||i>end?'':x(i)+','+y(p[key])).join(' ')}/>
        {pairs.map((p,i)=>i>=start&&i<=end&&<circle key={i} cx={x(i)} cy={y(p[key])} r={i===index?4.5:2.7}
          fill={i===index?(k?'#ffc67a':'#69e5c3'):'#112b38'} strokeWidth={1.7}/>)}
      </g>)}
    </svg>
    <div className="brYears" role="group" aria-label={zh?'选择年份查看读数':'Select year to inspect values'}>
      {pairs.map((p,i)=>i>=start&&i<=end&&<button type="button" key={p.year} aria-pressed={i===index} aria-label={detail(p)}
        onClick={()=>pick(i)} onFocus={()=>pick(i)}>{p.year}</button>)}
    </div>
    {zoom.controls(i=>String(pairs[i].year))}
  </figure>
}

type Props={
  country:string, iso:string, story:BriefingStory, update:PolicyNote|null, children?:ReactNode, inspect:(item:Reading|PolicyNote)=>void
}
export function BriefingArticle({iso,country,story,children,inspect,update}:Props){
  const {zh,tr}=useLanguage()
  const {title,summary,chart,year,angles,gap}=story
  const {issue,topic}=useBrief()
  if(topic!=='feature')return <>{children}</>
  const refs=[...new Set(angles.flatMap(a=>a.refs))]
  const sources=[...new Set(refs.map(r=>tr(provider(r.source))))].join(' · ')
  const readings=Object.fromEntries(refs.map(r=>[r.key,r]))
  const context=issueContext(iso,readings,chart,zh,issue?.comparison)
  const localHistory=<History key={iso+year} chart={context.chart}/>
  return <article className="brArticle">
    {issue?<IssueLead country={country} issue={issue}/>:<div className="brLead" data-graph={chart.pairs.length>=3}>
      <div className="briefReading">
        <b>{features.A&&<><ExecutiveLabel/>　</>}{country}　/　{year}{zh?' 年度观察':' in review'}</b>
        <h2>{zh?title.split('，').map((part,i)=><span key={i}>{part}{i===0 && title.includes('，')?'，':''}</span>):title}</h2>
        <p>{summary}</p>
        <span>{zh?'数据来自 ':'Data from '}{sources}</span>
      </div>
      {localHistory}
    </div>}
    {issue&&<div className="brAnalysis">
      <IssueSections issue={issue}/>
      <div className="brSide">
        <IssueTest issue={issue}/>
        {context.chart.pairs.length>=3&&<div className="brTrend">
          <p>{zh?'历史对照':'Historical context'} · {sources} · {context.chart.pairs[0].year}–{year}</p>
          {localHistory}
          {context.note&&<p className="brTrendNote">{context.note}</p>}
        </div>}
      </div>
    </div>}
    {issue&&<div className="brLocalTitle">
      <h2>{hosted?(zh?'指标对照':'Indicator comparison'):(zh?'本地数据对照':'Local evidence')} · {country}</h2>
      <small>{zh?'专题引用的外部资料保留原刊日期。下方指标按各自的统计期更新，核对和下载仅覆盖这些观测值。':
        'External sources retain their original dates. Checks and downloads cover only the observations below, which update independently.'}</small>
    </div>}
    {children}
    <div className={'brAnalysis'+(issue?' brLocalAnalysis':'')}>
      <div className="brAngles">
        {angles.map((a,i)=><section key={a.refs.map(r=>r.key).join('/')}>
          <div className="brSectionTag"><span>0{i+1}</span> {a.label}{issue||a.refs[0].year!==year?' · '+a.refs[0].year:''}</div>
          {!issue&&<h3>{a.title}</h3>}
          <p>{a.observation}</p>
          {!issue&&<p>{a.meaning}</p>}
          <details className="brDetails">
            <summary>{zh?'查看口径与依据':'Methods and sources'} <ChevronDown size={14}/></summary>
            <p>{a.method}</p>
            {a.inputs && a.inputs.length>1 && <table>
              <caption>{zh?'计算采用未取整的原值，表内最多显示五位小数。':'Calculations use unrounded inputs. Table values show up to five decimal places.'}</caption>
              <thead><tr>
                <th scope="col">{zh?'年份':'Year'}</th>
                {a.refs.slice(0,2).map(r=><th scope="col" key={r.key}>{tr(metrics[r.key].label)} (%)</th>)}
              </tr></thead>
              <tbody>{a.inputs.map(pair=><tr key={pair.year}>
                <th scope="row">{pair.year}</th><td>{precise.format(pair.a)}</td><td>{precise.format(pair.b)}</td>
              </tr>)}</tbody>
            </table>}
            {a.refs.map(r=><button key={r.key} aria-controls={r.claim?'br-claim-'+r.claim:undefined}
              type="button" onClick={()=>inspect(r)}>
              <span>{tr(metrics[r.key].label)} · {r.year}<small>{tr(provider(r.source))} · {r.code}</small></span>
              <strong>{percent(r.value)}</strong>{r.claim?<ArrowDownRight size={16}/>:<ArrowUpRight size={16}/>}
            </button>)}
          </details>
        </section>)}
      </div>
      <div className="brSide">
        {update&&<section className="brMonthly">
          <div className="brSectionTag">{zh?'月度补充':'Monthly update'}　/　{tr(dateLabel(update.period,'monthly'))}</div>
          <h3>{zh?'政策利率':'Policy rate'}　{percent(update.value)}</h3>
          {!issue&&<p>{zh?'想知道每月还款会不会变，先看贷款采用固定还是浮动利率，再查下一次调整日期。银行给出的利率可能与政策利率不同。':
            'For monthly payments, check whether the loan has a fixed or variable rate and when it resets. A lender’s rate can differ from the policy rate.'}</p>}
          <button type="button" aria-controls={update.claim?'br-claim-'+update.claim:undefined} onClick={()=>inspect(update)}>
            {zh?'查阅国际清算银行数据':'Check BIS data'} <ArrowDownRight size={15}/>
          </button>
        </section>}
        {!issue&&<div className="brWatch">
          <h3><ScanSearch size={19}/>{zh?'接下来观察什么':'What to watch'}</h3>
          <p>{zh?'下面是验证判断的线索，需另查数据。':'These checks need additional evidence.'}</p>
          {angles.map(a=><div key={a.refs.map(r=>r.key).join('/')}>
            <strong>{a.label}</strong>
            <p>{a.watch}</p>
          </div>)}
        </div>}
        {gap&&<div className="brGap"><strong>{zh?'数据缺口':'Coverage gap'}</strong><p>{gap}</p></div>}
      </div>
    </div>
  </article>
}
