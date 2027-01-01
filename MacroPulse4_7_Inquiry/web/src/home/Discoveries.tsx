import { useLanguage } from '../shared/Language.tsx'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { fmt } from '../comparison/comparisonFormat.ts'
import type { Economy } from '../shared/model.ts'
import { lensQuery, storyHref } from './storyRoute.ts'
import { topicLink } from './topicModel.ts'
import type { screen } from './discovery.ts'
import { BackToChart } from './BackToChart.tsx'

type SetOfFacts=ReturnType<typeof screen>
export function Discoveries({candidates,e,active,auto,cut}:{candidates:SetOfFacts,e:Economy,active:string,auto:boolean,cut?:number}){
  const {zh,tr}=useLanguage()
  const name=tr(e.name)
  const unit=zh?' 个百分点':' pp'
  const measures=zh?['总体失业率','CPI 涨幅','实际 GDP 增速','12 月政策利率']:
    ['Unemployment','CPI inflation','GDP growth','December rate']
  const rules=zh?['当期读数','可配对','十年高低位','连续变化后转向']:
    ['Reading','Paired','Decade extreme','Reversal']
  function entry(item:SetOfFacts[number]){
    const {key,i,years,end,levels,facts,ready,n,rule}=item
    if(!end)return <div key={key}>{measures[i]} · {zh?'没有可核终点':'Missing endpoint'}</div>
    const now=levels.at(-1)
    const link=(y?:number)=>!y?'?story='+key+'&country='+e.iso:
      key==='jobs'?storyHref(e.iso,y)+lensQuery(y!==end?end!:0,false):topicLink(key,e.iso,y,end)
    const prior=levels.at(-2)
    const d=now!=null&&prior!=null?deltaValue(now,prior):null
    const move=d==null?(zh?'上年缺测':'Prior year missing'):d===0?(zh?'与上年持平':'Unchanged'):
      (zh?d>0?'比上年高 ':'比上年低 ':d>0?'Up ':'Down ')+fmt(Math.abs(d))+unit+(zh?'':' YoY')
    const result=!ready?(zh?'末年配对不足':'Missing end pair'):
      rule===2?facts.high.includes(9)?(zh?'十年最高':'Decade high'):(zh?'十年最低':'Decade low'):rules[rule]
    const locate=(j:number)=><a key={j} id={'extreme-'+key+j} href={link(years[j])}>{years[j]} · {fmt(levels[j])}%
      {now!=null&&<small> ({fmt(deltaValue(levels[j]!,now))}{unit})</small>}</a>
    return <div key={key}>
      {key!==active&&<a className="discoveryLink" id={'discover-'+key} href={link(end)}>
        <b>{name} · {end}　{measures[i]} ↗</b>
        {now!=null?<span>{fmt(now)}%　{move}</span>:
          (zh?'缺当期值，查覆盖':'Missing endpoint · check coverage')}
      </a>}
      <details>
        <summary>{key===active?measures[i]+' · ':''}{result} · {n}/10</summary>
        <p>{years[0]}–{end} · {zh?'水平覆盖':'Observed'} {facts.known}/10 · {zh?'括号为该年减末年':'Difference from end'}</p>
        {facts.high.length>0?<>{facts.known<10&&(zh?'仅已知期 · ':'Observed only · ')}
          {zh?'最高':'High'} {facts.high.map(locate)} {zh?'最低':'Low'} {facts.low.map(locate)}</>:
          (zh?'无可区分的高低位':'No distinct extremes')}
        {facts.turns.map(t=><p key={t.end}>{years[t.start]}–{years[t.end-1]} ({t.end-t.start-1}) · {fmt(t.span)}{unit}
          <a id={'turn-'+key+t.end} href={link(years[t.end])}>{years[t.end]} · {fmt(t.move)}{unit} ↗</a></p>)}
        {levels.some(v=>v==null)&&<p>{zh?'缺测或不可核':'Gaps'} {years.filter((_,k)=>levels[k]==null).join(', ')}</p>}
      </details>
    </div>
  }
  const years=[...new Set(candidates.flatMap(x=>x.years))].sort((a,b)=>b-a)
  return <section id="discoveries" tabIndex={-1} className="discoveryList">
    <h2>{zh?'继续发现':'More to investigate'}</h2>
    <label>{zh?'十年窗末（利率按政策年）':'Decade ending (policy year for rates)'} <select value={cut??''} onChange={ev=>{
      const y=ev.target.value
      history.pushState({},'','?story=home&country='+e.iso+(y?'&topicEnd='+y:''))
      window.dispatchEvent(new PopStateEvent('popstate'))
      window.scrollTo(0,0)
    }}>
      <option value="">{zh?'各题最近':'Latest by study'}</option>
      {years.map(y=><option key={y}>{y}</option>)}
    </select></label>
    <details><summary>{zh?'为什么显示这条？':'Why this study?'}</summary>
      {auto?(zh?'先看末期配对、观测新旧（各题最近按结果年）、十期完整度。连续两次以上同向后转向优先，其次是高低位、配对、覆盖数。平局按就业、物价、增长、利率。':
        'Endpoint pair, latest outcome year in automatic windows, full decade, reversal after at least two moves, extremes, pairing, coverage. Ties follow tab order.'):
        (zh?'沿用所选专题或已核年份。':'Your selected study or verified year takes priority.')}
      <p>{zh?'按本批回看。分数表示十年中有几年可以配对，物价要求指数可连乘。高低和转向只描述该指标，不能推出原因。':
        'Years with complete pairs out of ten, using this vintage. Prices require a connected index. A turn or extreme alone cannot identify causes.'}</p>
    </details>
    {candidates.map(entry)}
    <BackToChart/>
  </section>
}
