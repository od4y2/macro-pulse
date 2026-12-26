import { ExecutiveLabel } from '../shared/Executive.tsx'
import { useId, type ReactNode } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { OkunPlot } from './OkunPlot.tsx'
import type { Okun } from './okun.ts'
import { researchNumber } from './researchFormat.ts'
import './okunResult.css'

type Diagnostics = NonNullable<Okun['diagnostics']>
const coefficient = (value:number|null) => researchNumber(value, 6)

function conclusion(study:Okun, zh:boolean){
  if(study.status==='descriptive')return zh?'仅作描述':'Descriptive estimate only'
  switch(study.diagnostics?.direction){
    case 'negative': return zh?'样本显示负向关联':'The sample shows a negative association'
    case 'positive': return zh?'样本方向与预期相反':'The sample points in the opposite direction to the hypothesis'
    case 'inconclusive': return zh?'方向证据不足':'The evidence on direction is inconclusive'
    default: return zh?'无法估计斜率':'The slope cannot be estimated'
  }
}

function OkunNumbers({d,zh}:{d:Diagnostics,zh:boolean}){
  const hasInterval=d.lower!==null && d.upper!==null
  return <>
    <p>{zh
      ? <>按同期拟合，实际 GDP 增速每高 1 个百分点，失业率年度变化的平均差值为 <strong>{coefficient(d.slope)}</strong> 个百分点。</>
      : <>In the same-year fit, a 1 percentage point higher real GDP growth rate corresponds to a difference of <strong>{coefficient(d.slope)}</strong> percentage points in the average annual change in unemployment.</>}</p>
    <dl className="okunNumbers">
      <div><dt>{zh?'同期斜率 β':'Same-year slope β'}</dt><dd>{coefficient(d.slope)}</dd></div>
      <div><dt>{zh?'截距 α（百分点）':'Intercept α (pp)'}</dt><dd>{coefficient(d.intercept)}</dd></div>
      <div><dt>{zh?'HAC 近似 95% 区间':'Approximate 95% HAC interval'}</dt>
        <dd>{hasInterval?<>{coefficient(d.lower)} {zh?'至':'to'} {coefficient(d.upper)}</>:zh?'不可用':'Unavailable'}</dd>
      </div>
      {d.se!==null&&<div><dt>{zh?'HAC 标准误':'HAC standard error'}</dt><dd>{coefficient(d.se)}</dd></div>}
    </dl>
    {hasInterval&&<p className="okunNote">
      {d.direction==='inconclusive'&&(zh?'区间包含零。':'The interval includes zero. ')}
      {zh
        ? '带截距的最小二乘估计。区间采用 Newey–West HAC 标准误、Bartlett 权重、带宽为 1 年、有限样本校正 n/(n−2)，按 β ± 1.96 × SE 计算。有限样本下该区间为近似值。'
        : 'OLS with an intercept. The interval uses β ± 1.96 × SE with Newey–West HAC standard errors, Bartlett weights, a one-year bandwidth, and the n/(n−2) finite-sample correction. Coverage is approximate in finite samples.'}
    </p>}
  </>
}

function OkunChecks({d,n,zh}:{d:Diagnostics,n:number,zh:boolean}){
  const {loo,lag}=d
  const list=(years:number[])=>years.length?years.join(zh?'、':', '):'—'
  const estimate=(value:number|null)=>value===null?(zh?'不可估计':'Unavailable'):coefficient(value)
  const invalidLag=lag.same===null||lag.slope===null
  return <>
    <div className="okunCheck">
      <h4>{zh?'逐年剔除':'Leave one year out'}</h4>
      <p>{zh
        ? '每次只剔除一行已配对数据，保留其余差分。下一年仍会用到该年的失业率原值。这里只检查单年影响，方向判断仍看完整样本区间。'
        : 'Each refit drops one matched row. The next year’s change still uses the original rate if present. This checks single-year influence. Assess direction using the full-sample interval.'}</p>
      <dl className="okunNumbers">
        <div><dt>{zh?'重估斜率范围':'Refitted slope range'}</dt>
          <dd>{loo.min===null||loo.max===null?(zh?'不可用':'Unavailable'):<>{coefficient(loo.min)} {zh?'至':'to'} {coefficient(loo.max)}</>}</dd>
        </div>
        <div><dt>{zh?'符号翻转的剔除年份':'Years whose removal flips the sign'}</dt><dd>{list(loo.flips)}</dd></div>
        <div><dt>{zh?'斜率恰为零的剔除年份':'Years whose removal gives a zero slope'}</dt><dd>{list(loo.zeros)}</dd></div>
        <div><dt>{zh?'无法重估':'Unavailable refits'}</dt><dd>{loo.invalid}</dd></div>
      </dl>
      <details>
        <summary>{zh?'查看每个被剔除年份的斜率':'See the slope after dropping each year'}</summary>
        <div className="labTable okunTable" tabIndex={0} role="region" aria-label={zh?'逐年剔除结果':'Leave-one-year-out results'}>
          <table>
            <thead><tr><th scope="col">{zh?'剔除年份':'Year dropped'}</th><th scope="col">{zh?'重估斜率 β':'Refitted slope β'}</th></tr></thead>
            <tbody>{loo.estimates.map(({year,slope})=><tr key={year}>
              <th scope="row">{year}</th><td>{estimate(slope)}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
    </div>
    <div className="okunCheck">
      <h4>{zh?'探索上年增长与今年失业率变化':'Explore prior-year growth and this year’s change in unemployment'}</h4>
      <p>{zh
        ? <>两种规格都用相同的目标年份，共 <strong>{lag.n}</strong> 年。主规格使用 <strong>{n}</strong> 个配对年。</>
        : <>Both exploratory fits use the same <strong>{lag.n}</strong> target years. The main fit uses <strong>{n}</strong> matched years.</>}</p>
      <dl className="okunNumbers">
        <div><dt>{zh?'用当年增长的斜率':'Slope using growth in the same year'}</dt><dd>{estimate(lag.same)}</dd></div>
        <div><dt>{zh?'用上年增长的斜率':'Slope using growth in the prior year'}</dt><dd>{estimate(lag.slope)}</dd></div>
      </dl>
      {invalidLag&&<p className="okunNote">{zh
        ? '斜率估计需要至少 10 个共同年份，且变量须有足够变异并通过拟合有效性检查。'
        : 'Slope estimates require at least 10 common years, sufficient variation in the variables, and valid fits.'}</p>}
      {lag.years.length>0&&<details>
        <summary>{zh?'核对探索规格的共同样本年份':'Check the common years in the exploratory fits'}</summary>
        <p>{list(lag.years)}</p>
      </details>}
    </div>
  </>
}

export function OkunResult({study,children}:{study:Okun,children?:ReactNode}){
  const {zh}=useLanguage()
  const heading=useId()
  if(study.status==='preview')return null
  const {diagnostics:d,rows,n}=study
  const first=rows[0]?.year,last=rows.at(-1)?.year
  return <section className="okunResult" aria-labelledby={heading}>
    {study.synthetic&&<strong>{zh?'合成演示':'Synthetic demonstration'}</strong>}
    <ExecutiveLabel/>
    <h3 id={heading}>{conclusion(study,zh)}</h3>
    <p className="okunNote">{zh?'实际配对':'Matched sample'} · n = {n}{first!==undefined&&' · '+(first===last?first:first+'–'+last)}</p>
    {!!d?.loo.flips.length&&<p className="okunCaveat"><strong>{zh
      ? '单独剔除 '+d.loo.flips.join('、')+' 中任意一年，斜率都会变号。'
      : 'The slope changes sign when any of the following years is dropped individually ('+d.loo.flips.join(', ')+').'}</strong></p>}
    {d&&<>
      <OkunNumbers d={d} zh={zh}/>

      <div className="okunCheck">
        <h4>{zh?'其他可能解释':'Other possible explanations'}</h4>
        <p>{zh
          ? '劳动参与率、生产率、产业结构或政策都可能影响两者的关系。这项年度研究描述样本关联，因果效应仍未确定。'
          : 'Labor force participation, productivity, industry mix, and policy could all shape the relationship. This study describes an association within the sample. Causal effects remain undetermined.'}</p>
      </div>
    </>}
    {rows.length>0&&<OkunPlot key={study.sampleId??study.batch} rows={rows} zh={zh}/>}
    {d&&<OkunChecks d={d} n={n} zh={zh}/>}
    {children}
  </section>
}
