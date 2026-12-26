import { bilingual } from '../shared/bilingual.ts'
import { Executive } from '../shared/Executive.tsx'
import { features } from '../shared/features.ts'
import { useState } from 'react'
import { ArrowRight, ExternalLink } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Country, useRevealResult } from './StudyFields.tsx'
import { useQuery } from '../shared/api.ts'
import { changeDirection, queryId, type Snapshot } from '../shared/model.ts'
import type { GuideActions } from './guideRoute.ts'
import { subjects, type Subject, type WindowKind } from './researchSubjects.ts'
import { changeSincePrior, japanRelease, referenceReport, settlementLink, type Earlier, type Request, type Comparison } from './researchReference.ts'

const taxSubjects:Subject[]=['revenue','taxShare','burden','taxRate','incomeTax','corporateTax','consumptionTax','otherTax']
const explanations:Partial<Record<Subject,[string,string]>>={
  taxQuestion:['你想知道政府收了多少钱、个人交了多少税，还是税率有没有调整？','Do you mean tax receipts, what households pay, or the tax rate?'],
  taxRate:['要判断有没有减税，需核对具体税种的税率、扣除规则和生效日期。当前资料没有这些政策记录。','To assess a tax cut, compare rates, deductions and effective dates for the specific tax. These records are unavailable.'],
  burden:['要判断个人是否少交了税，需要同等收入下的应纳税额和扣除规则。当前资料没有个人税负数据。','Household tax changes require liabilities and deductions at comparable incomes. These data are unavailable.'],
  otherTax:['当前没有这个税种或地方政府的单独数据。','Separate figures for this tax or local authority are unavailable.'],
  taxShare:['衡量政府税收相当于经济总量的百分之几。比重下降时，税收金额仍可能增加。','This ratio can fall even when nominal receipts rise.'],
  births:['看每千人中当年出生的婴儿数。若要判断出生总人数，还需要出生人数统计。','Annual births per 1,000 people. A total birth count requires a separate series.'],
  fertility:['按当年各年龄段生育率估算一名女性一生平均生育的子女数。','Expected births per woman at current age-specific rates.'],
  perCapita:['按 2015 年不变美元计算人均产出，不能用来推断个人工资。','Output per person in constant 2015 US dollars. Personal wages can differ.'],
  debt:['看中央政府债务相对 GDP 的规模，不含完整的地方政府口径。','Central government debt relative to GDP. Local government coverage is limited.'],
  exports:['看扣除价格变化后，商品和服务出口比上年增长了多少。增速下降时，出口总量仍可能增加。','The annual change in real exports of goods and services. Slower growth can still mean rising exports.'],
  imports:['看扣除价格变化后，商品和服务进口比上年增长了多少。增速下降时，进口总量仍可能增加。','The annual change in real imports of goods and services. Slower growth can still mean rising imports.'],
}
type Report=NonNullable<ReturnType<typeof referenceReport>>

function QuarterlyDebt({country,batch,period}:{country:string,batch:string,period:Request['period']}){
  const {zh}=useLanguage()
  const [pick,select]=useState('')
  const [attempt,retry]=useState(0)
  const {data,error}=useQuery<Record<string,number>>('/api/supplement?kind=debt&country='+country,batch,attempt)
  if(error)return <button onClick={()=>retry(attempt+1)}>{zh?'重读季度债务表':'Retry quarterly debt'}</button>
  if(!data)return <p role="status">{zh?'读取季度债务表…':'Loading quarterly debt…'}</p>
  const dates=Object.keys(data).filter(d=>!period||(d.slice(0,4)>=period.from&&
    (!period.through||d.slice(0,4)<=period.through))).sort().reverse()
  if(!dates.length)return null
  const q=dates.includes(pick)?pick:dates[0]
  const previous=String(+q.slice(0,4)-1)+q.slice(4)
  const delta=data[previous]==null?null:data[q]-data[previous]
  return <div className="refSeries debtReference">
    <div><strong>{zh?'季度参考 · 中央政府债券和贷款占 GDP 比重':'Quarterly reference · Central government debt securities and loans / GDP'}</strong>
      <select aria-label={zh?'选择季度':'Quarter'} value={q} onChange={e=>select(e.target.value)}>
        {dates.map(d=><option key={d}>{d}</option>)}
      </select><b aria-live="polite">{data[q].toFixed(2)}%</b></div>
    <p>{zh?'较上年同期':'Year over year'} · {previous}　{delta===null?(zh?'缺测':'Missing'):
      <span data-direction={changeDirection(delta)}>{delta>0?'+':''}{Number(delta.toPrecision(3))}{zh?' 个百分点':' pp'}</span>}</p>
    <p>{zh?'D1 按名义价值统计，仅含债券与贷款。和 WDI 年度总债务分开列示。':
      'D1 covers debt securities and loans at nominal value only. The WDI annual debt measure is separate.'}</p>
    <small><a href="https://databank.worldbank.org/embed/d1-central-government-gdp-percent/id/5b855114/tbar/y/dd/y" target="_blank" rel="noreferrer">World Bank · QPSD D1 ↗</a> · 2026-11-13</small>
  </div>
}

function periodLabel(row:Comparison,zh:boolean,japan:boolean,offset=0){
  const year=row.year-offset
  if(row.kind==='annual')return japan?(zh?year+' 财年':'FY '+year):String(year)
  const month=japanRelease.month
  const en=new Date(year,month-1,1).toLocaleString('en-US',{month:'short'})
  if(row.kind==='cumulative')return zh?year+' 年 4–'+month+' 月':'Apr–'+en+' '+year
  return zh?year+' 年 '+month+' 月':en+' '+year
}
function amount(value:number,unit:Report['unit'],zh:boolean){
  const format=(n:number,digits=2)=>n.toLocaleString(zh?'zh-CN':'en-US',{maximumFractionDigits:digits})
  if(unit==='millionYen')return format(value/1e6,3)+(zh?' 万亿日元':' trillion yen')
  const suffix={share:'%',growth:'%',perThousand:'‰',people:zh?' 人':' people',usd:' USD',
    children:zh?' 个孩子 / 女性':' births per woman',local:zh?' 本币单位':' LCU'}
  return format(value,3)+suffix[unit]
}
function ReferenceResults({report,latest,label}:{report:Report,latest:boolean,label:string}){
  const {zh}=useLanguage()
  const ref=useRevealResult(true)
  const japan=report.source==='MOF'
  const foldHistory=latest && !japan && report.rows.length>1
  function compare(row:Comparison){
      const change=changeSincePrior(row,report.unit)
      const current=periodLabel(row,zh,japan)
      const previous=periodLabel(row,zh,japan,1)
      const size=change && Math.abs(change.value)
      const delta=size===null?'':size!==0 && size<0.05?size.toPrecision(2):size.toFixed(change?.unit==='pp'?2:1)
      const direction=change && (change.value>0?(zh?'增加':'Up'):(zh?'减少':'Down'))
      return <div className="referenceRow" key={row.kind+row.year}>
        <div>
          <strong>{current}</strong>
          <span>{amount(row.value,report.unit,zh)}</span>
        </div>
        <div>
          <strong>{previous}</strong>
          <span>{row.prior===undefined?'—':amount(row.prior,report.unit,zh)}</span>
        </div>
        <b data-direction={changeDirection(change?.value)}>{!change?(zh?'缺少可比基数':'No comparable base'):!change.value?(zh?'持平':'Unchanged'):
          direction+' '+delta+(change.unit==='pp'?(zh?' 个百分点':' pp'):'%')}</b>
      </div>
  }
  const row=report.rows[0]
  const delta=changeSincePrior(row,report.unit)
  const up=delta&&delta.value>0
  const reverse=delta&&report.rows.some(r=>r.kind===row.kind&&r.year<row.year&&
    (changeSincePrior(r,report.unit)?.value??0)*delta.value<0)
  const title=zh?label+(!delta?'缺少上年同期基数':!delta.value?'与上年同期持平':up?'高于上年同期':'低于上年同期'):
    label+(!delta?' lacks a comparable baseline':!delta.value?' was unchanged year over year':up?' rose year over year':' fell year over year')
  const text=!delta?(zh?'当前只能核对本期原值。':'Only the level for this period can be checked.'):
    reverse?(zh?'所列往年也出现过反向变化，不能把这次同比变化当作持续趋势。':'An earlier year moved the other way. This change alone does not establish a persistent trend.'):
    report.unit==='growth'?(zh?'这里比较的是增速，增速低于上年时总量仍可能上升。':'These are growth rates. Slower growth can still mean rising output.'):
    report.unit==='share'?(zh?'占比会随分母变化，不能用来判断金额的增减。':'A changing denominator means the share cannot establish how the amount changed.'):
    (zh?'对照使用上年同期作基准，单次同比无法确定长期趋势。':'The comparison uses the same period a year earlier. A single change cannot establish a long-term trend.')
  return <div className="guideResult referenceResult" ref={ref}>
    {features.A&&<Executive scope={label} brief={{title,text,limited:!delta,span:periodLabel(row,zh,japan)}}/>}
    <h3 role="status">{zh?'与上年同期相比':'Compared with the same period one year earlier'}</h3>
    {foldHistory?<>{compare(report.rows[0])}
      <details><summary>{zh?'查看往年数据':'View earlier observations'}</summary>{report.rows.slice(1).map(compare)}</details>
    </>:report.rows.map(compare)}
    {japan && <details>
      <summary>{zh?'核对原值与来源':'Check figures and sources'}</summary>
      {report.rows.map(r=><p key={r.kind+r.year}>{periodLabel(r,zh,true)} · {r.value.toLocaleString('en-US')} /
        {r.prior?.toLocaleString('en-US')??'—'} {zh?'百万日元（本期 / 上年同期）':'million yen (current / prior)'}
        {r.kind==='annual' && [r.year,...(r.prior===undefined?[]:[r.year-1])].map(y=>
          <a key={y} target="_blank" rel="noreferrer" href={settlementLink(y)}>{y} PDF <ExternalLink size={13}/></a>)}</p>)}
    </details>}
  </div>
}

function periodRange(period:Request['period'],zh:boolean){
  if(!period)return ''
  if(period.through===period.from)return period.from
  if(period.through)return period.from+'–'+period.through
  return period.from+(zh?' 年起':' onward')
}

function sourceTitle(japan:boolean,weo:boolean,subject:Subject,zh:boolean){
  if(!japan)return weo?'IMF · WEO':zh?'世界银行年度序列':'World Bank annual series'
  if(subject==='revenue')return zh?'日本一般会计税收及印花收入':'Japan general account tax and stamp receipts'
  return zh?'日本一般会计':'Japan general account'
}

export function ReferencePlan({snapshot,draft,applied,onApply,onEdit}:{snapshot:Snapshot,draft:Request} & GuideActions){
  const {zh,tr}=useLanguage()
  const t=bilingual(zh)
  const restored=applied?.topic==='reference'?applied:undefined
  const initial=restored??draft
  const [country,choose]=useState(initial.country)
  const [subject,select]=useState(initial.subject)
  const [window,setWindow]=useState(initial.window)
  const [confirmed,confirm]=useState(!!restored)
  const isTax=subject==='taxQuestion'||taxSubjects.includes(subject)
  const economy=snapshot.economies.find(e=>e.iso===country)
  const request={...draft,country,subject,window}
  const initialReport=referenceReport(request)
  const weo=!!initialReport?.source.startsWith('IMF')
  const [retry,again]=useState(0)
  const archive=useQuery<Earlier>(economy&&initialReport&&!weo&&initialReport.source!=='MOF'&&
    (!draft.period||Number(draft.period.from)<=2010)?'/api/supplement?kind=history&country='+country:null,queryId(snapshot),retry)
  const report=archive.data?referenceReport(request,archive.data):initialReport
  const japan=report?.source==='MOF'
  const first=report?.rows[0]
  const {period}=draft
  const range=periodRange(period,zh)
  const lang=zh?0:1
  const label=subjects[subject][lang]
  const explanation=explanations[subject]?.[lang]
  return <div className="referencePlan">
    <div className="guideTitle">
      <h2>{economy?tr(economy.name)+' · ':''}{label}</h2>
      <span className="guideTag">{t('补充资料','Supplementary data')}</span>
    </div>
    {isTax && !explanation && <p>{t('比较政府实际收到的税款。要看个人有没有少交税，或政府有没有减税，可以切换下方的口径。',
      'Compare taxes collected by the government. Select a different measure for household burdens or changes in tax policy.')}</p>}
    {explanation && <p>{explanation}</p>}
    {weo&&<p>{t('IMF《世界经济展望》2026 年 10 月版估算，覆盖 1998–2025 年。出口按离岸价、进口按到岸价统计。',
      'October 2026 IMF World Economic Outlook estimates, 1998–2025. Exports FOB and imports CIF.')}</p>}
    {archive.error&&<p role="alert">{t('2010 年前的年表尚未载入。','Pre-2010 data unavailable.')} <button onClick={()=>again(retry+1)}>{t('重试','Retry')}</button></p>}
    <form onChange={()=>{confirm(false);onEdit()}} onSubmit={e=>{
      e.preventDefault()
      if(!first || !economy)return
      onApply(request)
      confirm(true)
    }}>
      <div className="labInputs">
        <Country snapshot={snapshot} value={country} select={choose}/>
        {isTax && <label>{t('你关注的是','Measure')}
          <select value={subject} onChange={e=>select(e.target.value as Subject)}>
            {subject==='taxQuestion' && <option value="taxQuestion" disabled>{label}</option>}
            {taxSubjects.map(key=><option key={key} value={key}>{subjects[key][lang]}</option>)}
          </select>
        </label>}
        {japan && !period && !draft.month && window!=='unavailable' &&
          <label>{t('比较期间','Comparison period')}
            <select value={window} onChange={e=>setWindow(e.target.value as WindowKind)}>
              <option value="latest">{t('最近收录月份及财年累计','Latest month and fiscal year to date')}</option>
              <option value="month">{t('最近收录月份','Latest month')}</option>
              <option value="cumulative">{t('收录财年累计','Fiscal year to date')}</option>
              <option value="annual">{t('完整财年','Completed fiscal years')}</option>
            </select>
          </label>}
      </div>
      {!economy?<p role="status">{t('请选择经济体。','Select an economy.')}</p>:subject==='taxQuestion'?null:!first&&archive.loading?<p role="status">{t('读取早期年表…','Loading earlier data…')}</p>:!first&&archive.error?null:!first?
        <div className="guideIssues" role="status">
          <strong>{tr(economy.name)} · {label} {range} {draft.month && (zh?draft.month+' 月':'month '+draft.month)}</strong>
          <p>{subject==='debt'?t('WDI 年度债务表在所选期间没有数据。','No WDI annual debt figures in this period.'):
            t('当前资料缺少这个口径或期间的数据，无法判断升降。',
              'No observations for this measure or period. The direction is unknown.')}</p>
        </div>:<>
          <p>{sourceTitle(japan,weo,subject,zh)}
            {' · '}{t('数据截至','Data through')} {periodLabel(first.kind==='cumulative'?{...first,kind:'month'}:first,zh,japan)}
            {range && period?.from!==period?.through && ' · '+range}</p>
          {!period && window==='latest' && first.year<Number(snapshot.retrieved.slice(0,4)) &&
            <p role="status">{t('这里仅能比较已公布的历史数据，无法判断今年的变化。','These historical figures do not establish a change this year.')}</p>}
          {!confirmed && <button className="labPrimary">{t('确认并查看同比变化','Confirm and compare')}<ArrowRight size={16}/></button>}
        </>}
    </form>
    {subject==='debt'&&economy&&<QuarterlyDebt key={country} country={country} period={period} batch={queryId(snapshot)}/>}
    {confirmed && report && first && <ReferenceResults label={label} report={report} latest={window==='latest'}/>}
    {report && economy && <p className="referenceSource">
      {tr(economy.name)} · {label} · {t('主库读取 ','Main data read ')}{snapshot.retrieved.slice(0,10)}<br/>
      <a href={report.url} target="_blank" rel="noreferrer">{japan?t('日本财务省','Japan Ministry of Finance'):weo?report.source:'World Bank · WDI · '+report.source}<ExternalLink size={13}/></a>
      {t('资料日期 ','Source date ')}{report.version} · {t('独立存档，刷新主数据不会更新此表。','Separate archive. Refreshing the main data does not update it.')}
      <br/>{t('只作同期对照。首次收录和完整修订链未知，不作当时可得回放。',
        'Period comparison only. First capture and revision history are unknown. No point-in-time replay.')}
    </p>}
  </div>
}
