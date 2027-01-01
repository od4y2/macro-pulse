import { bilingual } from '../shared/bilingual.ts'
import { Fragment, type Ref } from 'react'
import { ArrowRight, ArrowUpRight, Fuel, Landmark, Globe2, BriefcaseBusiness, ChartNoAxesCombined } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import type { Issue, PolicyTopic, PolicyView, PolicyWindow, RecordItem } from './dailyModel.ts'
import './policyWatch.css'

type Props={
  issue:Issue, watch:PolicyView, records:Map<string,RecordItem>,
  topicId:string,onTopic:(id:string)=>void,
  windowId:string, bankId:string, onWindow:(id:string)=>void, onBank:(id:string)=>void,
  inspect:(entry:RecordItem)=>void, openIdea:(id:string)=>void,
  selectedId?:string, selectedRow:Ref<HTMLButtonElement>,
}
const publishers:Record<string,[string,string]>={
  fed:['美联储','Federal Reserve'],ecb:['欧洲央行','ECB'],boj:['日本银行','Bank of Japan'],boe:['英格兰银行','Bank of England'],
  ndrc:['国家发展改革委','NDRC'],usdebt:['美国财政部','US Treasury'],
}
const topicInfo:Record<string,[typeof Fuel,string,string,string]>={
  'cn-fuel':[Fuel,'China · Energy','油价调整与市场报价','Fuel pricing and market quotes'],
  'us-debt':[Landmark,'US · Public debt','国债供给与收益率','Supply and yields'],
  'eu-wages':[BriefcaseBusiness,'Euro area · Wages','工资与通胀压力','Wages and inflation'],
  'us-funding':[ChartNoAxesCombined,'US · Funding','利率传导与回购利差','Repo spreads'],
  'usd-yields':[Globe2,'Global · FX','美元与各国货币','Dollar breadth'],
}
export function topicName(t:PolicyTopic,zh:boolean){
  return zh?t.label:topicInfo[t.id]?.[1]??t.label
}
const currencies=['EUR','JPY','GBP','AUD','NZD','CHF','CAD','SEK','NOK']
const roles:Record<string,[string,string]>={
  '背景':['前期背景','Prior context'],
  '边界日':['边界日 · 日内先后未知','Boundary day · order unknown'],
  '公告后尚未生效':['已公告 · 期末尚未生效','Announced · not yet in force'],
  '窗口内公告':['观察期内公告','Announced during this window'],
}
function signed(n:number,digits=2){
  const precision=Math.abs(n)<.01?3:digits
  const value=Math.abs(n).toFixed(precision)
  if(n&&Number(value)===0)return (n<0?'−':'+')+Math.abs(n).toPrecision(2)
  return (n>0?'+':n<0?'−':'')+(n===0?'0':value)
}

function MarketContext({source,w,fx}:{source:string,w:PolicyWindow,fx:RecordItem}){
  const {zh}=useLanguage()
  if(source==='fed')return <p className="policyNote">{zh?
    '同期两年期美债收益率变动 '+signed(w.bp,0)+' 个基点。':
    'US 2-year yield change of '+signed(w.bp,0)+' bp.'}</p>
  const key=source==='ecb'?'EUR':source==='boe'?'GBP':'JPY'
  const currency={EUR:'欧元',GBP:'英镑',JPY:'日元'}[key]
  const gap=signed(fx.values[key]-w.peers[key])
  return <p className="policyNote">{zh?
    '美元对'+currency+'的变动与其余八币中位数相差 '+gap+' 个百分点。':
    'USD vs '+key+' moved '+gap+' pp relative to the other eight’s median.'}</p>
}

function policyStatus(issue:Issue,watch:PolicyView,zh:boolean){
  const t=bilingual(zh)
  if(!watch.decisions.some(d=>d.status!=='待核对'))return t('本期暂无可核实的政策','No verified policies in this edition')
  if(issue.baseline)return t('首期基线','Baseline')
  if(watch.changes.length)return t('新增或修订 ','New or revised ')+watch.changes.length
  return t('已核实的政策中未见新增或修订','No new or revised policies among verified records')
}

export function PolicyWatch({issue,watch,records,topicId,onTopic,windowId,bankId,onWindow,onBank,inspect,openIdea,selectedId,selectedRow}:Props){
  const {zh,tr}=useLanguage()
  const label=bilingual(zh)
  const name=(key:string)=>publishers[key]?.[zh?0:1]??key
  const topics=watch.topics??[]
  const topic=topicId==='all'?undefined:topics.find(t=>t.id===topicId)??topics[0]
  const market=topic?.id==='usd-yields'
  const decisions=watch.decisions.filter(d=>!topic||(market?records.get(d.id)?.metric==='policy':topic.policies.includes(d.id)))
  const w=watch.windows.find(item=>item.fx===windowId)??watch.windows[0]
  const fx=w&&records.get(w.fx)
  const bank=records.get(bankId)?.source
  const issuers=new Map(decisions.map(d=>[records.get(d.id)!.source,d.id]))
  const sterling=issuers.has('boe')
  const moves=w&&fx?[w.median,fx.values.EUR,fx.values.JPY,...(sterling?[fx.values.GBP]:[])]:[]
  const assessment=label('初步判断','Preliminary assessment')
  const scale=Math.max(.01,...moves.map(Math.abs))
  function original(id:string,caption:string){
    return <button className="policyOriginal" ref={selectedId===id?selectedRow:undefined}
      aria-haspopup="dialog" onClick={()=>inspect(records.get(id)!)}>{caption}<ArrowRight size={14}/></button>
  }
  function relatedIdeas(ids:string[]){
    return issue.links.filter(i=>ids.includes(i.id)).map(i=><button key={i.id} className="policyIdea" onClick={()=>openIdea(i.id)}>
      {tr(i.relation)||label('原刊分析','Original analysis')}<ArrowRight size={14}/>
    </button>)
  }
  return <section className="policyWatch" aria-label={label('政策观察','Policy watch')}>
    <div className="policyIndex">
      <div className="between">
        <h2>{label('本期话题','Topics in this edition')} <small>{topics.length}</small></h2>
        <button aria-pressed={!topic} onClick={()=>onTopic('all')}>{label('全部政策','All policies')} · {watch.decisions.length}<ArrowRight size={14}/></button>
      </div>
      <div className="policyTopics" role="group" aria-label={label('选择政策话题','Choose a policy topic')}>
        {topics.map(t=>{
          const info=topicInfo[t.id]
          const Icon=info?.[0]??Landmark
          return <button key={t.id} data-topic={t.id} aria-pressed={t===topic} onClick={()=>onTopic(t.id)}>
            <span><Icon size={15}/>{topicName(t,zh)}</span>
            <strong>{info?.[zh?2:3]??t.title}</strong>
          </button>
        })}
      </div>
      {!topics.length&&<p>{label('本期缺少可核实的话题依据，可查阅下方政策和来源状态。','No verified topics for this edition. See policies and coverage below.')}</p>}
    </div>
    {topic&&!market&&<article className="gridTable policyAnalysis">
      <div className="policyHead">
        <h2>{tr(topic.title)}</h2>
        <small>{topic.observations.length&&topic.summary?assessment:label('数据不足','Insufficient data')}</small>
      </div>
      {!!topic.figures.length&&<div className="policyReadings">
        {topic.figures.map(([label,value],i)=><div key={i}><small>{tr(label)}</small><strong>{tr(value)}</strong></div>)}
      </div>}
      {topic.summary&&<p>{tr(topic.summary)}</p>}
      <div className="policyActions">
        {topic.observations.map(id=>{
          const e=records.get(id)!
          return <Fragment key={id}>{original(id,tr(e.org)+' · '+(e.period??e.day))}</Fragment>
        })}
        {topic.idea&&relatedIdeas([topic.idea])}
      </div>
    </article>}
    {market&&<article className="gridTable policyCompare">
      <div className="policyHead">
        <div>
          <small>{assessment}</small>
          <h2>{tr(w?.title??topic.title)}</h2>
        </div>
        {w&&<select value={w.fx} aria-label={label('观察区间','Observation window')} onChange={e=>onWindow(e.target.value)}>
          {watch.windows.map(item=><option key={item.fx} value={item.fx}>{item.start} – {item.end}</option>)}
        </select>}
      </div>
      {w&&fx?<div className="policyColumns">
        <div>
          <p>{label('美元对九币 · 正值表示美元升值','USD vs nine currencies · Positive means a stronger dollar')}</p>
          {moves.map((n,i)=><div key={i} className="policyBar">
            <span>{(zh?['九币中位数','对欧元','对日元','对英镑']:['Median','vs EUR','vs JPY','vs GBP'])[i]}</span>
            <span aria-hidden="true"><i style={{width:Math.abs(n)/scale*50+'%',left:(n<0?50+n/scale*50:50)+'%'}}/></span>
            <b>{signed(n)}%</b>
          </div>)}
          <p>{label('其余八币的中位数','Median of the other eight')} · {label('剔除欧元','ex EUR')} {signed(w.peers.EUR)}% · {label('剔除日元','ex JPY')} {signed(w.peers.JPY)}%
            {sterling&&<> · {label('剔除英镑','ex GBP')} {signed(w.peers.GBP)}%</>}</p>
          <div className="policyActions">
            {original(w.fx,label('汇率原条','FX record'))}{original(w.ust,label('美债原条','Treasury record'))}
          </div>
        </div>
        <div>
          <div className="policyFigures">
            <div><small>{label('美元升值 / 贬值币种数','USD up / down')}</small><strong>{w.up} / {w.down}</strong></div>
            <div><small>{label('两年期美债收益率','US 2-year yield')}</small><strong>{signed(w.bp,0)} {label('基点','bp')}</strong></div>
          </div>
          <div className="policyActions">{relatedIdeas(w.ideas)}</div>
        </div>
      </div>:<p>{label('本期没有可与决议对照的同期汇率和美债数据。','No comparable FX and Treasury window for these decisions.')}</p>}
      {w?.eur_per_gbp!=null&&<div className="policyPair">
        <strong>{label('英欧对照 · 每英镑可兑欧元','UK and euro area · EUR per GBP')} {signed(w.eur_per_gbp)}%</strong>
      </div>}
      {w&&fx&&<details className="policyCurrencies">
        <summary>{label('查看各币种变动与缺口','Currency detail and gaps')}</summary>
        <div>{currencies.map(k=><span key={k}>{k} <b>{signed(fx.values[k])}%</b></span>)}</div>
        <p>{label('补充币种不计入九币中位数。','Additional currencies are outside the median.')}</p>
        {w.supplement?<div>{Object.entries(w.supplement).map(([k,v])=><span key={k}>{k} <b>{v===null?label('缺数','Missing'):signed(v)+'%'}</b></span>)}</div>:
          <small>{label('本期未收录人民币、韩元、卢比、雷亚尔、墨西哥比索和兰特。','This edition did not archive CNY, KRW, INR, BRL, MXN or ZAR.')}</small>}
      </details>}
    </article>}
    <div className="policySummary" role="status">
      <strong>{policyStatus(issue,watch,zh)}</strong>
      {issue.status.includes('来源补核')&&<span>{tr(issue.status)}</span>}
      {watch.gaps.length>0&&<span>{label('本期未能核实','Unverified')} · {watch.gaps.map(name).join(' / ')}</span>}
      {watch.uncovered.length>0&&<span>{label('尚未覆盖','Not covered')} · {watch.uncovered.map(name).join(' / ')}</span>}
      {watch.upcoming.map(key=>{
        const e=records.get(key)!
        return <button key={key} onClick={()=>{onTopic('all');onBank(key)}}>{label('未来 30 天生效','Effective within 30 days')} · {name(e.source)} {e.effective}</button>
      })}
    </div>
    {topic&&!market?<h3 className="policySources">{label('相关政策原文','Related policies')}</h3>:<div className="policyFilters" role="group" aria-label={label('发布机构','Issuer')}>
      <button aria-pressed={!bank} onClick={()=>onBank('')}>{label('全部机构','All issuers')}</button>
      {[...issuers].map(([key,id])=><button key={key} aria-pressed={key===bank} onClick={()=>onBank(id)}>{name(key)}</button>)}
    </div>}
    <div className="policyList">
      {decisions.map(d=>{
        const e=records.get(d.id)!
        if(bank&&e.source!==bank)return null
        const role=market&&w&&roles[w.roles[d.id]]
        const verified=d.status!=='待核对'
        return <article key={d.id} className="gridTable policyDecision">
          <small>{e.day} · {tr(d.status)}</small>
          <h3>{name(e.source)}</h3>
          {market?<b>{role?role[zh?0:1]:!verified?label('待核对 · 仅供回看','Unverified · archive only'):
            w&&e.day>w.end?label('观察期后公布 · 未关联','Published later · excluded'):
            label('未找到可核实的同期关联','No verified match for this window')}</b>:<b>{tr(e.title)}</b>}
          <p>{tr(e.fact)}</p>
          {e.metric==='policy'&&e.values.change==null&&<small>{label('原刊未列出调整幅度','No change size recorded')}</small>}
          {role&&fx&&<MarketContext source={e.source} w={w} fx={fx}/>}
          <div className="policyActions">
            {original(e.id,label('政策原条','Policy record'))}
            {e.urls[0]?.startsWith('https://')&&<a target="_blank" rel="noreferrer" href={e.urls[0]}>{label('官方原文','Official source')}<ArrowUpRight size={14}/></a>}
            {!topic?.idea&&relatedIdeas(d.ideas)}
          </div>
        </article>
      })}
    </div>
  </section>
}
