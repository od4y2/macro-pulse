import { localFrozen, published, snapshotLabel } from '../shared/runtime.ts'
import { Deferred, loadView } from './Deferred.tsx'
import { Flag } from '../shared/Flag.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { bilingual } from '../shared/messages.ts'
import { lookupCatalog, reportQuery, quickAction, type QuickAction } from './lookup.ts'
import { coverageLabel, type ComparisonCatalog } from '../explore/metricIndex.ts'
import { destinations, searchTerms, type Destination } from './navigation.ts'
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowUpRight, Check, CornerDownLeft, Download, Search, X } from 'lucide-react'
import { SymbolMark } from '../explore/Overview.tsx'
import { metrics, dateLabel, compactValue, suffix, provider, readingDirection, series, type Card, type Economy, type Filter, type Snapshot, type Span } from '../shared/model.ts'

// Keep typing, keyboard focus and ordinary lookup independent of the question parser.
const Command=loadView(()=>import('./Command.tsx').then(m=>m.Command))

// Only one native modal can be active. Keep suspended editors mounted so a
// keyboard search never loses an unsaved note, its selection, or its scroll.
const panels:HTMLDialogElement[]=[]
export function Dialog({title,close,children,kind}:{title:string,close:()=>void,children:ReactNode,kind:string}) {
  const {tr}=useLanguage()
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(()=>{
    const el = ref.current!
    const prior = document.activeElement
    const parent=panels.at(-1)
    const body=parent?.querySelector('.dialogContent')
    const top=body?.scrollTop
    parent?.close()
    panels.push(el)
    el.showModal()
    if(kind==='judgment'||kind==='crossProof')el.querySelector<HTMLButtonElement>('.panelHead button')?.focus({preventScroll:true})
    else el.querySelector('input')?.focus()
    return ()=>{
      const active=panels.at(-1)===el
      panels.splice(panels.indexOf(el),1)
      el.close()
      if(!active)return
      const previous=panels.at(-1)
      if(previous?.isConnected)previous.showModal()
      if(prior instanceof HTMLElement&&prior.isConnected&&(!previous||previous.contains(prior))){
        prior.focus({preventScroll:true})
      }
      if(previous===parent&&body&&top!=null)body.scrollTop=top
    }
  },[kind])
  return <dialog className={kind} ref={ref} aria-label={tr(title)}
    onCancel={e=>{e.preventDefault();close()}} onClick={e=>{if(e.target===ref.current)close()}}>
    <div className="dialogContent">
      <div className="between panelHead"><h2>{tr(title)}</h2><button className="icon" aria-label={tr("Close")} onClick={close}><X size={20}/></button></div>
      {children}
    </div>
  </dialog>
}

export function Picker({snapshot,scope,economies,economy,activeCountry,select,search,metric,visit,findReport,catalog,runQuick,initialQuery,onQuestion,onEdit}:{
  snapshot?:Snapshot,scope?:Filter,initialQuery?:string,onEdit?:(q:string)=>void,runQuick:(intent:QuickAction)=>void,onQuestion:(question:string)=>void,
  metric?:Filter['metric'],economies:Economy[],economy:Economy,select:(f:Partial<Filter>)=>void,
  activeCountry?:string,catalog?:ComparisonCatalog,
  search:boolean,visit:(target:Destination)=>void,findReport:()=>void,
}) {
  const {tr,zh}=useLanguage()
  const [raw,setQuery] = useState(initialQuery??'')
  useLayoutEffect(()=>{if(search)onEdit?.(raw)},[raw,search,onEdit])
  const [composing,ime]=useState(false)
  const input=useRef<HTMLInputElement>(null)
  const results=useRef<HTMLDivElement>(null)
  const {query,target,found,choices:matches,catalog:comparison}=lookupCatalog(raw,economies,economy,search,catalog)
  const action=search?quickAction(query,economies):undefined
  const choices=action?[]:activeCountry||comparison||query?matches:[]
  const unemploymentOptions=choices.some(c=>c.indicator_id==='youth_unemployment_rate')&&choices.some(c=>c.indicator_id==='unemployment_rate')
  const names=action?.kind==='pair'?[tr(action.first.name),tr(action.second.name)].join(' · '):''
  const label=action?.kind==='pair'?names+' · '+(action.metric?tr(metrics[action.metric].label):zh?'选择比较指标':'Choose a measure'):
    action?.kind==='saved'?(zh?'我的收藏 · 国家与指标':'Saved economies and indicators'):
    action?.kind==='ranking'?(zh?'同期排名 · 查看可比经济体':'Peer ranking · comparable economies'):
    action?.kind==='sofr'?(zh?'美国 SOFR · 本期日报资料':'US SOFR · records in this issue'):
    action?.kind==='compare'?(zh?'跨国比较 · 选择经济体':'Compare economies'):''
  const bySource=action?.kind==='fred'||action?.kind==='rate'
  const fromFed=bySource?economies.flatMap(e=>e.cards.filter(c=>c.latest?.source.system==='fred'&&
    (action.kind==='fred'||c.indicator_id==='policy_rate')).map(c=>({e,c}))):[]
  const report=search && reportQuery(query)
  const links:Destination[]=!search||action ? [] : !query ? ['research','comparison','daily','desk']
    : (Object.keys(destinations) as Destination[]).filter(id=>{
      const terms=(bilingual(destinations[id][0])+' '+searchTerms[id]).toLowerCase()
      return query.split(' ').every(word=>terms.includes(word))
    })
  const countries=found.length>0 && <>
    <h4>{catalog?(zh?'打开单国概览':'Open an economy overview'):tr("Economies")}</h4>
    {found.map(e=><button key={e.iso} aria-current={e.iso===activeCountry||undefined} onClick={()=>select({country:e.iso})}>
      <Flag iso={e.iso}/>{tr(e.name)}{e.iso===activeCountry && <Check size={16}/>}<small>{e.iso}</small>
    </button>)}
  </>
  return <div className="picker" onKeyDown={e=>{
    if((e.target as Element).closest('.cmdPlan,.cmdExamples'))return
    if(composing||e.nativeEvent.isComposing || e.nativeEvent.keyCode===229)return
    const nodes=[...results.current!.querySelectorAll<HTMLButtonElement>('button:enabled')]
    const index=nodes.indexOf(e.target as HTMLButtonElement)
    if(e.key==='Enter' && e.target===input.current){
      e.preventDefault()
      const plan=results.current?.querySelector('.cmdPlan')
      if(plan?.classList.contains('inquiry')){
        plan.querySelector<HTMLButtonElement>('.askNext')?.click()
        ;(plan as HTMLElement).focus()
      }
      else if(plan)(plan.querySelector('a')??plan.querySelector('select'))?.focus()
      else nodes[0]?.click()
    }
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      const next=index+(e.key==='ArrowDown'?1:-1)
      if(next<0)input.current?.focus()
      else nodes[Math.min(next,nodes.length-1)]?.focus()
    }
  }}>
    <div className="input"><Search size={17}/><input ref={input} aria-label={tr("Search")} value={raw}
      onCompositionStart={()=>ime(true)} onCompositionEnd={e=>{ime(false);setQuery(e.currentTarget.value)}}
      onChange={e=>{setQuery(e.target.value);results.current?.scrollTo(0,0)}}
      placeholder={search?(zh?'输入「日本 CPI」、国家代码或功能名':'Try “Japan CPI”, a code or a page'):tr('Type a country name or code…')}/>
      {raw && <button className="icon clearSearch" aria-label={tr("Clear search")} title={tr("Clear search")}
        onClick={()=>{setQuery('');results.current?.scrollTo(0,0);input.current?.focus()}}><X size={16}/></button>}
    </div>
    <div className="results" ref={results}>
      {search&&snapshot&&<Deferred view="question"><Command snapshot={snapshot} scope={scope} text={composing?'':raw} fill={s=>{setQuery(s);input.current?.focus()}}/></Deferred>}
      {action&&label&&<button data-search={action.kind} onClick={()=>runQuick(action)}>
        <Search size={16}/>{label}<CornerDownLeft size={14}/></button>}
      {bySource&&<>
        <h4>{zh?'美国 · FRED':'US · FRED'}</h4>
        {economy.iso!=='USA'&&<p className="searchScope">{tr(economy.name)}{zh?'暂无 FRED 序列。选中下列结果后打开美国数据。':' has no FRED series here. Selecting a result opens US data.'}</p>}
        {action.kind==='rate'&&<p className="searchScope">{zh?'联邦基金有效利率为市场实际成交利率，不代表联储目标区间。':'The effective federal funds rate reflects transactions. The target range is a separate measure.'}</p>}
        {fromFed.map(({e,c})=><button key={e.iso+c.indicator_id} data-search={action.kind} onClick={()=>select({country:e.iso,metric:c.indicator_id})}>
          <Flag iso={e.iso}/>{tr(e.name)} · {c.indicator_id==='policy_rate'?(zh?'联邦基金有效利率':'Effective federal funds rate'):tr(c.title)}
          <small>FRED · {c.latest?.source.code}</small></button>)}
        {!fromFed.length&&<p role="status">{zh?'当前快照没有该来源的可用记录。':'No matching records in this snapshot.'}</p>}
      </>}
      {report&&<button onClick={findReport}><Download size={18}/>
        {zh?'报告下载 · PDF 与 HTML':'Download reports · PDF and HTML'}<CornerDownLeft size={14}/></button>}
      {query && countries}
      {choices.length>0 && <h4>{tr("Indicators ·")} {comparison?tr('Comparison view'):tr(target.name)+(zh?' · 最新可用值':' · Latest available')}</h4>}
      {unemploymentOptions&&query.includes('失业')&&<p className="searchScope">{zh?'总体涵盖全部劳动力，青年仅看 15–24 岁劳动力。':'Overall covers the full labor force. Youth covers ages 15–24.'}</p>}
      {choices.length>0&&catalog&&query&&<p className="searchScope">{comparison?(zh?'更换指标，保留所选经济体。':'Keep the comparison group.'):(zh?'打开单国数据，返回可恢复原比较组。':'Open a single economy. Back restores the comparison.')}</p>}
      {choices.length>0&&/gdp\s*增长率/i.test(query)&&<p className="searchScope">{zh?'可查实际 GDP 增速，暂未收录名义增速。':'Real GDP growth is available. Nominal growth is unavailable.'}</p>}
      {choices.length>0&&/yoy|同比/i.test(query)&&<p className="searchScope">{zh?'这里提供年度 CPI 涨幅，未提供月度同比。':'Annual CPI inflation is available. Monthly rates are unavailable.'}</p>}
      {choices.map(c=>{
        const current=metric===c.indicator_id && (!!comparison||target.iso===activeCountry)
        const l=c.latest
        return <button key={c.indicator_id} data-choice={c.indicator_id} aria-current={current} disabled={!l}
            onClick={()=>select(comparison?{metric:c.indicator_id}:{metric:c.indicator_id,country:target.iso})}>
          <SymbolMark metric={c.indicator_id}/>{c.indicator_id==='unemployment_rate'?(zh?'总体失业率':'Overall unemployment rate'):tr(c.title)}{current && <Check size={16}/>}
          <small>{comparison?coverageLabel(comparison,c.indicator_id,zh):l?<><b>{compactValue(l.value,l.value_display)}{tr(suffix(l.unit)||' '+l.unit_display)}</b>
            <time>{tr(dateLabel(l.period,l.frequency))}</time></>:tr('Unavailable')}</small>
        </button>
      })}
      {links.length>0 && <h4>{zh?'前往':'Go to'}</h4>}
      {links.map(key=>{
        const [name,Icon]=destinations[key]
        return <button key={key} onClick={()=>visit(key)}><Icon size={18}/>{tr(name)}<CornerDownLeft size={14}/></button>
      })}
      {!query && countries}
      {!action && !report && !links.length && !found.length && !choices.length && <>
        <p className="noMatch" role="status">{search&&query&&raw.length<=150?
          (zh?'目录中没有匹配项。':'No exact catalog match.'):
          tr("No matches. Try a name or a three-letter code.")}</p>
        {search&&query&&(raw.length<=150?<button data-search="ask" onClick={()=>onQuestion(raw)}>
          {zh?'用原句提问':'Ask this question'}<CornerDownLeft size={14}/></button>
          :<p className="searchScope">{zh?'请将中英文问题缩短到 150 字以内。':'Keep your question to 150 characters or less.'}</p>)}
      </>}
    </div>
    <div className="pickerKeys"><kbd>↑</kbd><kbd>↓</kbd>{zh?'选择':'Move'} <kbd>↵</kbd>{zh?'打开':'Open'} <kbd>Esc</kbd>{zh?'关闭':'Close'}</div>
  </div>
}

export function Details({snapshot,economy,card,range,custom,source,download,cached}:{
  snapshot:Snapshot,economy:Economy,card:Card,range:Span,custom?:boolean,source:boolean,download:()=>void,cached:boolean
}) {
  const {tr,zh}=useLanguage()
  const [evidence,showSource] = useState(source)
  function setTab(sources:boolean){
    showSource(sources)
    // A tab switch replaces the current overlay. Forward can restore the last tab.
    const state=history.state
    if(state?.mpOrigin===location.search&&(state.mpOverlay==='table'||state.mpOverlay==='sources')){
      history.replaceState({...state,mpOverlay:sources?'sources':'table'},'')
    }
  }
  const frozen=localFrozen(snapshot)
  const points = series(card,range).toReversed()
  const l=card.latest
  const link=l?.source_url
  return <div className="details">
    <div className="context"><Flag iso={economy.iso}/>{tr(economy.name)} · {tr(card.title)}</div>
    <div className="tabs">
      <button aria-pressed={!evidence} onClick={()=>setTab(false)}>{tr("Data table")}</button>
      <button aria-pressed={evidence} onClick={()=>setTab(true)}>{tr("Sources & notes")}</button>
    </div>
    {evidence ? <>
      {l && <><h3>{tr("Latest observation")}</h3>
        {custom&&points.length>0&&points[0].period!==l.period&&<p>{zh?
          '这里显示该指标的最新值。所选区间的各期读数见数据表。':
          'This is the latest reading for the series. See the data table for the selected window.'}</p>}
        <dl>
          <dt>{tr("Period")}</dt><dd>{tr(dateLabel(l.period,l.frequency))} · {tr(l.frequency)}</dd>
          <dt>{tr("Series")}</dt><dd>{card.indicator_id}</dd>
          <dt>{tr("Value")}</dt><dd>{l.value} {tr(l.unit_display)}</dd>
          <dt>{tr("Provider")}</dt><dd>{tr(provider(l.source.system))} · {l.source.code}</dd>
          <dt>{tr("Vintage")}</dt><dd>{tr(l.vintage ?? 'Unknown')}</dd>
          <dt>{tr("Evidence")}</dt><dd>{tr(l.evidence_label ?? 'Unknown')}</dd>
          <dt>{tr("Quality")}</dt><dd>{tr(l.quality_grade ?? 'Unknown')}</dd>
          <dt>{tr("Freshness")}</dt><dd>{tr(card.freshness)}</dd>
        </dl>
        {link && /^https:\/\/(data\.worldbank\.org|fred\.stlouisfed\.org)\//.test(link) &&
          <a className="sourceLink" href={link} target="_blank" rel="noreferrer">{tr("Open original series")} <ArrowUpRight size={16}/></a>}
        <p>{tr("Change uses consecutive periods. Differences between percentages use percentage points (pp). Gaps stay empty. The window counts back from each indicator’s last observed period.")}</p>
      </>}
      <h3>{tr(snapshotLabel(snapshot))}</h3>
      <dl>
        <dt>{tr("Retrieved")}</dt><dd>{new Date(snapshot.retrieved).toISOString().slice(0,19).replace('T',' ')} UTC</dd>
        {(published(snapshot)||frozen||cached)&&<><dt>{frozen||cached?(zh?'快照批次':'Snapshot batch'):(zh?'本站批次':'Site batch')}</dt><dd>{snapshot.batch_id.slice(0,12)}</dd></>}
        <dt>{tr("Dataset revision")}</dt><dd>{tr(snapshot.revision ?? 'Unpinned')}</dd>
      </dl>
      {cached && <p className="notice">{tr("Refresh failed. This is the last saved snapshot.")}</p>}
      {!snapshot.revision && !published(snapshot) && !frozen && !cached && <p className="notice">{tr("This local service cannot lock a dataset revision across requests. Values may come from different revisions.")}</p>}
      {frozen||cached?<p>{frozen?(zh?
        '重读冻结快照只读取本机这批数据，不会获取新批次。':'Rereading the frozen snapshot loads the same local batch without fetching new data.'):
        (zh?'正在显示留存读数，重试后请核对批次。':'These are retained readings. Check the batch after retrying.')}
        {zh?' 获取时间和序列版本不能确定官方发布日期。':' Retrieval time and vintage do not establish the official release date.'}
        {!snapshot.revision&&(zh?' 采集时未锁定上游版本。':' The source revision was not pinned at collection.')}</p>:
        published(snapshot)?<p>{zh?
        '同一批次的数值固定。采集日期与各指标的统计期、官方发布日期可能不同。':
        'Values are fixed within this edition. Collection dates may differ from observation periods and official release dates.'}
        {!snapshot.revision&&(zh?' 采集时未锁定上游版本。':' The source revision was not pinned at collection.')}</p>:
        <p>{tr("The retrieval time and vintage do not indicate an official release date. Use Refresh data to request a new batch.")}</p>}
    </> : <>
      <div className="between tableHead"><span>{custom&&l&&points.length?[points.at(-1)!,points[0]].map(p=>tr(dateLabel(p.period,l.frequency))).join(' – '):tr(range==='All'?'All periods':range)} · {tr(l?.frequency)} · {tr(l?.unit_display)}</span>
        <button className="secondary" disabled={!points.length} onClick={download}><Download size={15}/> CSV</button></div>
      {points.length ? <div className="seriesScroll" tabIndex={0} role="region" aria-label={tr(card.title)}><table>
        <thead><tr><th>{tr("Period")}</th><th>{tr("Raw value")}</th><th>{tr("Vintage")}</th></tr></thead>
        <tbody>{points.map(p=><tr key={p.period}>
          <td><time dateTime={p.period}>{tr(dateLabel(p.period,l?.frequency ?? ''))}</time></td><td className={p.value===null?"nullValue":undefined}><span data-direction={readingDirection(card.indicator_id,p.value)}>{tr(p.value ?? '—')}</span><small>{tr(p.missing_reason ?? p.evidence_label)} · {tr(p.quality_grade)}</small></td>
          <td>{tr(p.vintage ?? 'Unknown')}<small>{tr(provider(p.provider))} · {p.code}</small></td>
        </tr>)}</tbody>
      </table></div> : <p>{tr(card.unavailable_reason ?? 'No observations.')}</p>}
    </>}
  </div>
}
