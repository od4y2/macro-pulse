import { useRef, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import type { RateEvidence } from '../research/annualGap.ts'
import { interpretRate } from '../research/rateInterpretation.ts'
import { researchNumber } from '../research/researchFormat.ts'

function Calculation({e}:{e:RateEvidence}){
  const {zh}=useLanguage()
  const [a,b]=e.order
  const {latest,move,streak}=e
  const {context}=interpretRate(e)
  const unit=zh?' 个百分点':' pp'
  const since=streak&&streak.steps>0?streak.start.year:move?.before.year??latest.year
  return <>
    <p>{zh?'高低看有符号差值，距离取绝对值。年度变化只与相邻上年比较。':'The signed difference shows order. Distance uses its absolute value. Changes use adjacent years only.'}</p>
    <p>{latest.year} · |{latest.a} − {latest.b}| = {latest.distance}{unit}
      {move&&<> · {latest.distance} − {move.before.distance} = {move.delta}{unit}</>}</p>
    {context.kind==='early'&&<p>
      {zh?'按共同年份数量分段，先取前半段作为参照，再从末年逐年往前核对，直到差距不再满足同一条件。':
        'Use the first half of the matched years as a reference. Work back from the end while the same comparison holds.'}<br/>
      {e.total.first}–{context.through} {context.smaller?(zh?'最小差距':'minimum gap'):(zh?'最大差距':'maximum gap')} {researchNumber(context.edge,4)}{unit}
      {' · '}{context.from===latest.year?latest.year:context.from+'–'+latest.year}
      {' '}{context.smaller?(zh?'最大差距':'maximum gap'):(zh?'最小差距':'minimum gap')} {researchNumber(context.recent,4)}{unit}
    </p>}
    <table>
      <caption>{e.total.first}–{e.total.last} · {zh?'原值（%）与差距（百分点），标出本次涉及的年份':'Raw rates (%) and gaps (pp). Highlight marks the years behind the finding.'}</caption>
      <thead><tr><th>{zh?'年':'Year'}</th><th>{a}</th><th>{b}</th><th>{a}−{b}</th><th>{zh?'距离':'Distance'}</th></tr></thead>
      <tbody>{e.rows.toReversed().map(r=><tr key={r.year} data-relevant={r.year>=since||undefined}>
        <th scope="row">{r.year}</th><td>{r.a}</td><td>{r.b}</td><td>{r.gap}</td><td>{r.distance}</td>
      </tr>)}</tbody>
    </table>
    {!!e.excluded.length&&<p>{zh?'缺值，未配对':'Unmatched, missing'} · {e.excluded.map(r=>r.year+' '+r.missing.join('/')).join(', ')}</p>}
    <p>{e.source} · {e.metric} · {e.adjustment} · {zh?'年度原值，先计算再舍入。':'Annual levels, rounded only for display.'}</p>
    <small>{zh?'资料版本':'Vintages'} · {[...new Set(e.references.flatMap(r=>r.vintages))].map(v=>v??'—').join(', ')}
      <br/>{zh?'批次':'Batch'} {e.stamp.batch.slice(0,12)} · {zh?'读取':'Read'} {e.stamp.retrieved} · {e.rule}<br/>
      {zh?'上游版本未锁定，重开链接会读取届时可用的批次。':'Upstream releases are not pinned. Links reopen the available batch.'}</small>
  </>
}

function Means({e,names}:{e:RateEvidence,names:string[]}){
  const {zh}=useLanguage()
  const {sensitivity:s,total:t,run}=e
  const signed=(x:number,places=4)=>(x>0?'+':'')+researchNumber(x,places)
  const unit=zh?' 个百分点':' pp'
  return <>
    <p>{t.n}{zh?' 个共同年等权。':' matched years, equally weighted. '}
      {e.sameRoundedMean?(zh?'按当前精度，两国均值均约为 ':'Both means round to ')+researchNumber(t.a)+'%':
        names[0]+' '+researchNumber(t.a)+'% · '+names[1]+' '+researchNumber(t.b)+'%'}<br/>
      {names[0]} − {names[1]} ≈ <b>{signed(t.gap,6)}{unit}</b></p>
    <p>{zh?names[0]+'较高 '+t.higher+' 年，'+names[1]+'较高 '+t.lower+' 年，持平 '+t.tied+' 年。':
      names[0]+' higher in '+t.higher+' years, '+names[1]+' in '+t.lower+', ties in '+t.tied+'. '}
      {run&&<>{run.first}–{run.last} · {names[run.gap>0?0:1]}{zh?'每年都更高。':' higher every year.'}</>}</p>
    {s?<><strong>{s.crosses?(zh?'去掉不同年份会改变均值排序。':'The mean ranking depends on which year is omitted.'):
      (zh?'本项检查未发现均值排序翻转。':'No reversal in this check.')}</strong>
      <p>{zh?'逐年剔除后的平均差范围 ':'Range of mean differences after omitting one year at a time '}
        {signed(s.min)} – {signed(s.max)}{unit}。
        {zh?'例如，去掉 ':' For example, omit '}{t.first} → {signed(s.results[0].gap)}{unit}</p>
      {!!s.flips.length&&<p>{zh?'去掉以下年份之一会翻转':'Omissions reversing the order'} · {s.flips.join(', ')}</p>}
      {!!s.zeros.length&&<p>{zh?'去掉后持平':'Omissions resulting in ties'} · {s.zeros.join(', ')}</p>}
      <details><summary>{zh?'查看全部逐年结果':'All leave-one-out means'}</summary>
        <table><thead><tr><th>{zh?'剔除年':'Omitted'}</th><th>{zh?'平均差（百分点）':'Mean difference (pp)'}</th></tr></thead>
          <tbody>{s.results.map(r=><tr key={r.year}><th scope="row">{r.year}</th><td>{signed(r.gap,6)}</td></tr>)}</tbody>
        </table>
      </details>
      <small>{zh?'这里只检查均值排序，不检验最近的连续变化，也不能证明统计显著。':
        'This checks the ranking of means only. It does not test the recent run or statistical significance.'}</small>
    </>:<p>{zh?'至少需要 3 个共同年才能检查均值排名。':'At least three shared years are needed for this check.'}</p>}
  </>
}

export function Challenge({e,names}:{e:RateEvidence,names:string[]}){
  const {zh}=useLanguage()
  const [show,set]=useState<'values'|'means'|null>(null)
  const opener=useRef<HTMLButtonElement|null>(null)
  function close(){
    set(null)
    opener.current?.focus()
  }
  return <>
    {(['values','means'] as const).map(key=><button key={key} type="button" aria-expanded={show===key}
      aria-controls="gap-detail" onClick={event=>{
        opener.current=event.currentTarget
        set(show===key?null:key)
      }}>{key==='values'?(zh?'看怎么算的':'Check the calculation'):(zh?'均值排名可靠吗？':'Check the mean ranking')}</button>)}
    <div className="gapDetail" id="gap-detail" hidden={!show} onKeyDown={event=>{
      if(event.key==='Escape'){event.stopPropagation();close()}
    }}>
      {show&&<><button type="button" onClick={close}>{zh?'收起并返回':'Close and return'}</button>
        {show==='values'?<Calculation e={e}/>:<Means e={e} names={names}/>}</>}
    </div>
  </>
}
