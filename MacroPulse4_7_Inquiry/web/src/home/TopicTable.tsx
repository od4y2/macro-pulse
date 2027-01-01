import { useLanguage } from '../shared/Language.tsx'
import type { Snapshot } from '../shared/model.ts'
import { download } from '../comparison/comparisonFormat.ts'
import type { Topic, TopicRow } from './topicModel.ts'
import { SaveStudy } from '../workspace/SaveStudy.tsx'

type Props={topic:Topic,rows:TopicRow[],snapshot:Snapshot,iso:string,selected?:number,swapped?:boolean,sample?:string,alternate?:boolean}

export function GrowthEvidence(props:Props){
  const {zh}=useLanguage()
  const year=props.rows[0].year
  return <><details className="growthInputs">
    <summary>{zh?'核对完整样本 · 逐年复算':'Full sample · annual inputs'}</summary>
    {!props.alternate&&<p>{zh?year+' 年失业率变化需用 '+(year-1)+' 年作基期。缺任一年则不配对。':
      'The '+year+' unemployment change needs '+(year-1)+' as its base. Both years are required.'}</p>}
    <TopicTable {...props}/>
    <p>{zh?'有序样本编号':'Ordered sample ID'} · {props.sample}</p>
  </details>
  {!!props.sample&&props.rows.some(r=>r.a!=null&&r.b!=null)&&<SaveStudy {...props}/>}</>
}

// Show each source year beside the derived value, including unusable rows.
// CSV and screen share the same column order, inputs and release identifiers.
export function TopicTable({topic,rows,snapshot,iso,selected,swapped,sample,alternate}:Props){
  const {zh}=useLanguage()
  const start=rows[0].year,end=rows.at(-1)!.year
  const prices=topic==='prices',rates=topic==='rates',level=topic==='growth'&&alternate
  const lag=alternate?2:1
  const names=prices?['cpi_pct','index_'+(start-1)+'_100']:rates?
    ['dec_prior_pct','dec_pct','growth_t'+(lag-1)+'_pct','growth_t'+lag+'_pct','dec_delta_pp','growth_t'+lag+'_delta_pp']:
    level?['growth_pct','unemployment_pct']:
    ['growth_pct','prior_unemployment_pct','unemployment_pct','unemployment_delta_pp']
  const heads=zh?prices?['涨幅 %','指数 '+(start-1)+'=100']:rates?['上年 12 月 %','12 月 %','增速 t+'+(lag-1)+' %','增速 t+'+lag+' %','利率差（百分点）','增速差（百分点）']:
    level?['增速 %','失业率 %']:
    ['增速 %','上年失业率 %','失业率 %','失业率变化（百分点）']:names.map(k=>k.replaceAll('_',' '))
  const table=rows.map(({year,inputs,a,b,conflict})=>{
    const source=inputs.map(p=>p?[p.period.slice(0,7),p.provider,p.code,p.vintage??'—'].join(' · '):'—').join(' / ')
    const numbers=[year,...inputs.map(p=>p?.value??null),...(rates?[a]:[]),...(level?[]:[b])]
    const status=conflict?'conflict':a!=null&&b!=null?'complete':prices&&a!=null?'broken_chain':'missing'
    return {numbers,source,status}
  })
  const x=names[swapped?names.length-1:rates?4:0],y=names[swapped?0:prices&&!alternate?0:names.length-1]
  function csv(){
    const rule=prices?'I(base)=100, I(t)=I(t-1)*(1+CPI(t)/100)':rates?
      'P(Dec t)-P(Dec t-1), G(t+'+lag+')-G(t+'+(lag-1)+')':
      'Pearson r, G(t) vs '+(level?'U(t)':'U(t)-U(t-1)')
    download(iso+'-'+topic+'-'+start+'-'+end,snapshot,[
      ['year',...names,'input_period_source_vintage','country','from','through','x','y','status','sample_id','selected','lag_years','formula','observation_year',...(prices?['cumulative_pct']:[])],
      ...table.map(({numbers,source,status},i)=>[...numbers,source,iso,start,end,prices?'year':x,y,
        status,sample??'',selected??'',rates?lag:0,rule,rows[i].year+(rates?lag:0),...(prices?[rows[i].b==null?null:rows[i].b!-100]:[])])
    ])
  }
  return <>
    <div className="labActions"><button type="button" className="secondary" onClick={csv}>
      {zh?'下载逐年原值 CSV':'Download annual inputs CSV'} · {iso} {start}–{end}
    </button></div>
    {selected!=null&&<small className="auditHint">{selected} · {zh?'横向滚动看来源与版本':'Scroll across for sources and vintages'} →</small>}
    <div className="labTable topicAudit" role="region" aria-label={zh?'逐年复算':'Annual calculation'} tabIndex={0}>
      <table><thead><tr>{[zh?'年份':'Year',...heads,zh?'原值依次对应的时期、来源及版本':'Period, source and vintage in input order']
        .map(h=><th scope="col" key={h}>{h}</th>)}</tr></thead>
        <tbody>{table.map(({numbers:[year,...values],source,status})=><tr key={year} aria-current={selected===year?'true':undefined}>
          <th scope="row">{year}</th>{values.map((v,i)=><td key={i}>{v??'—'}</td>)}
          <td>{status==='conflict'?(zh?'来源或版本冲突 · ':'Source or vintage conflict · '):status!=='complete'&&(zh?'缺值或断链 · ':'Missing input or broken chain · ')}{source}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <small>{zh?'读取时间与批次':'Retrieved · batch'} · {snapshot.retrieved} · {snapshot.batch_id.slice(0,12)}</small>
  </>
}
