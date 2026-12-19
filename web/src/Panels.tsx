import { useLanguage } from './Language.tsx'
import { bilingual } from './messages.ts'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ArrowUpRight, Check, Download, Search, X } from 'lucide-react'
import { Flag, SymbolMark } from './Overview.tsx'
import { dateLabel, compactValue, suffix, metrics, provider, series, type Card, type Economy, type Filter, type Snapshot, type Span } from './model.ts'

export function Dialog({title,close,children,kind}:{title:string,close:()=>void,children:ReactNode,kind:string}) {
  const {tr}=useLanguage()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const el = ref.current!
    const prior = document.activeElement
    el.showModal()
    if(kind==='judgment')el.querySelector<HTMLButtonElement>('.panelHead button')?.focus({preventScroll:true})
    else el.querySelector('input')?.focus()
    return ()=>{
      el.close()
      if(prior instanceof HTMLElement) prior.focus({preventScroll:true})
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

export function Picker({economies,economy,select,search,metric}:{metric:Filter['metric'],economies:Economy[],economy:Economy,select:(f:Partial<Filter>)=>void,search:boolean}) {
  const {tr,zh}=useLanguage()
  const [query,setQuery] = useState('')
  const input=useRef<HTMLInputElement>(null)
  const results = useRef<HTMLDivElement>(null)
  const includes = (s:string) => s.toLowerCase().includes(query.trim().toLowerCase())
  const article=search && !!query.trim() && includes('就业专题 总体失业率下降，青年也一样吗？ 就业 青年失业率 youth unemployment labour study jobs Unemployment fell. What about young people?')
  const found = economies.filter(e=>includes(bilingual(e.name)+' '+e.iso))
  const choices = search ? economy.cards.filter(c=>includes(bilingual(c.title)+' '+bilingual(metrics[c.indicator_id].label)+' '+c.indicator_id)) : []
  return <div className="picker" onKeyDown={e=>{
    const nodes = [...results.current!.querySelectorAll<HTMLButtonElement>('button:enabled')]
    const index = nodes.indexOf(e.target as HTMLButtonElement)
    if(e.key==='Enter' && e.target instanceof HTMLInputElement){
      e.preventDefault()
      nodes[0]?.click()
    }
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      const next = index+(e.key==='ArrowDown'?1:-1)
      if(next<0) e.currentTarget.querySelector('input')?.focus()
      else nodes[Math.min(next,nodes.length-1)]?.focus()
    }
  }}>
    <div className="input"><Search size={17}/><input ref={input} aria-label={tr("Search")} value={query} onChange={e=>setQuery(e.target.value)}
      placeholder={tr(search?'Search economies or indicators…':'Type a country name or code…')}/>
      {query && <button className="icon clearSearch" aria-label={tr("Clear search")} title={tr("Clear search")}
        onClick={()=>{setQuery('');input.current?.focus()}}><X size={16}/></button>}
    </div>
    <div className="results" ref={results}>
      {choices.length>0 && <h4>{tr("Indicators ·")} {tr(economy.name)}</h4>}
      {choices.map(c=><button key={c.indicator_id} aria-current={metric===c.indicator_id} disabled={!c.latest} onClick={()=>select({metric:c.indicator_id})}>
        <SymbolMark metric={c.indicator_id}/>{tr(c.title)}{metric===c.indicator_id && <Check size={16}/>}<small>{tr(c.latest ? compactValue(c.latest.value,c.latest.value_display)+suffix(c.latest.unit) : 'Unavailable')}</small>
      </button>)}
      {found.length>0 && <h4>{tr("Economies")}</h4>}
      {found.map(e=><button key={e.iso} aria-current={e.iso===economy.iso} onClick={()=>select({country:e.iso})}><Flag iso={e.iso}/>{tr(e.name)}
        {e.iso===economy.iso && <Check size={16}/>}<small>{e.iso}</small></button>)}
      {article&&<button onClick={()=>location.assign('?story=jobs&country=CHN&year=2023')}>{zh?'就业专题 · 总体失业率下降，青年也一样吗？':'Study · Unemployment fell. What about young people?'}</button>}
      {!article && !found.length && !choices.length && <p role="status">{tr("No matches. Try a name or a three-letter code.")}</p>}
    </div>
  </div>
}

export function Details({snapshot,economy,card,range,source,download,cached}:{
  snapshot:Snapshot,economy:Economy,card:Card,range:Span,source:boolean,download:()=>void,cached:boolean
}) {
  const {tr}=useLanguage()
  const [evidence,setTab] = useState(source)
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
      <h3>{tr("Local snapshot")}</h3>
      <dl>
        <dt>{tr("Retrieved")}</dt><dd>{new Date(snapshot.retrieved).toISOString().slice(0,19).replace('T',' ')} UTC</dd>
        <dt>{tr("Dataset revision")}</dt><dd>{tr(snapshot.revision ?? 'Unpinned')}</dd>
      </dl>
      {cached && <p className="notice">{tr("Refresh failed. This is the last saved snapshot.")}</p>}
      {!snapshot.revision && <p className="notice">{tr("This local service cannot lock a dataset revision across requests. Values may come from different revisions.")}</p>}
      <p>{tr("The retrieval time and vintage do not indicate an official release date. Use Refresh data to request a new batch.")}</p>
    </> : <>
      <div className="between tableHead"><span>{tr(range==='All'?'All periods':range)} · {tr(l?.frequency)} · {tr(l?.unit_display)}</span>
        <button className="secondary" disabled={!points.length} onClick={download}><Download size={15}/> CSV</button></div>
      {points.length ? <div className="seriesScroll" tabIndex={0} role="region" aria-label={tr(card.title)}><table>
        <thead><tr><th>{tr("Period")}</th><th>{tr("Raw value")}</th><th>{tr("Vintage")}</th></tr></thead>
        <tbody>{points.map(p=><tr key={p.period}>
          <td><time dateTime={p.period}>{tr(dateLabel(p.period,l?.frequency ?? ''))}</time></td><td className={p.value===null?"nullValue":undefined}>{tr(p.value ?? '—')}<small>{tr(p.missing_reason ?? p.evidence_label)} · {tr(p.quality_grade)}</small></td>
          <td>{tr(p.vintage ?? 'Unknown')}<small>{tr(provider(p.provider))} · {p.code}</small></td>
        </tr>)}</tbody>
      </table></div> : <p>{tr(card.unavailable_reason ?? 'No observations.')}</p>}
    </>}
  </div>
}
