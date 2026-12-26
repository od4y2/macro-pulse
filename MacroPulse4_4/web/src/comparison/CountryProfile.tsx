import { Fragment, useRef, useState } from 'react'
import { ArrowDown, Check, ChevronDown, Clock3, ListChecks } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { dateLabel, metrics, readingDirection, type Metric } from '../shared/model.ts'
import { metricGroups } from '../explore/metricIndex.ts'
import { useOption } from '../shared/route.ts'
import { originalValue, profileChange, profileValue, type ProfileItem } from './profileModel.ts'
import './countryProfile.css'

export function ProfileValue({item}:{item:ProfileItem}){
  const {zh}=useLanguage()
  const v=profileValue(item.latest_value,item.unit,zh)
  return <span className="profileValue" data-direction={readingDirection(item.indicator_id,item.latest_value)}>{v.number}{v.suffix==='%'?'%':v.suffix && <small> {v.suffix}</small>}</span>
}

function ObservationDetails({item:r}:{item:ProfileItem}){
  const {tr,zh}=useLanguage()
  const {coverage:c,change}=r
  const period=(date:string)=>tr(dateLabel(date,r.frequency))
  const span=c.first_observed && c.last_observed ? period(c.first_observed)+' – '+period(c.last_observed) : null
  const notes=[r.reason,r.change_reason,r.survey_note,r.comparability,r.limits].filter(Boolean)
  return <div className="profileDetails">
    <dl>
      <div><dt>{tr('Raw value')}</dt><dd>{originalValue(r.latest_value)}</dd></div>
      <div><dt>{zh?'单位与频率':'Unit and frequency'}</dt><dd>{tr(r.unit_display)} · {tr(r.frequency)}</dd></div>
      <div><dt>{change?.basis==='wave'?(zh?'上次调查':'Previous survey'):zh?'比较基期':'Previous period'}</dt>
        <dd>{change?period(change.prior_period):zh?'不可比':'Not comparable'}</dd></div>
      <div><dt>{tr('Source')}</dt><dd>{tr(r.source || 'Unknown')}</dd></div>
      <div><dt>{zh?'数据状态':'Data status'}</dt><dd>{tr(r.status)}{span && ' · '+span}</dd></div>
      <div><dt>{tr('Coverage')}</dt><dd>{zh?c.observed+' 期有值 · '+c.source_no_data+' 期来源缺失':c.observed+' observed · '+c.source_no_data+' missing at source'}
        {c.no_record>0 && (zh?' · '+c.no_record+' 期无记录':' · '+c.no_record+' without records')}</dd></div>
    </dl>
    {notes.length>0 && <ul>{notes.map((note,i)=><li key={i}>{tr(note)}</li>)}</ul>}
  </div>
}

type Props={
  annualValues?:Record<string,Partial<Record<Metric,number>>>
  items:ProfileItem[], served:number, economy:string, metric:Metric, ids:string[],
  focus:(id:Metric)=>void, toggle:(id:Metric)=>void
}
export function CountryProfile({items,served,economy,metric,ids,focus,toggle,annualValues={}}:Props){
  const {tr,zh}=useLanguage()
  const [expanded,expand]=useState<Metric|null>(null)
  const [editing,edit]=useState(false)
  const [year,selectYear]=useOption<string>('profileYear','',v=>typeof v==='string'&&/^\d{4}$/.test(v))
  const years=Object.keys(annualValues).sort().reverse()
  const fixed=year&&years.includes(year)?year:''
  const display=items.map(r=>{
    if(!fixed)return r
    const value=annualValues[fixed][r.indicator_id]
    return {...r,latest_value:value??null,latest_period:value==null?null:fixed+'-01-01',change:null}
  })
  const control=useRef<HTMLButtonElement>(null)
  const ordered=Object.values(metricGroups(display,item=>item.latest_value!==null)).flat()
  const selected=items.filter(r=>ids.includes(r.indicator_id))
  const current=items.find(r=>r.indicator_id===metric)
  function finish(){
    edit(false)
    control.current?.focus({preventScroll:true})
  }
  function history(){
    const title=document.getElementById('country-history')
    title?.focus({preventScroll:true})
    title?.scrollIntoView({block:'start'})
  }
  return <section className="countryProfile" aria-labelledby="profile-title" onKeyDown={e=>{
    if(e.key!=='Escape')return
    if(editing)finish()
    else if(expanded) {
      document.getElementById('disclose-'+expanded)?.focus({preventScroll:true})
      expand(null)
    }
  }}>
    <table className="profileTable" aria-labelledby="profile-title">
      <colgroup><col/><col/><col/><col/><col/></colgroup>
      <thead>
        <tr className="profileTop"><td colSpan={5}>
          <div className="profileIntro">
            <div><h2 id="profile-title">{tr('Country profile')}<span>{tr(economy)}</span></h2>
              {years.length>0&&<label className="profileCalendar">{zh?'表格年份':'Table year'}
                <select value={fixed} onChange={e=>{selectYear(e.target.value);expand(null)}}>
                  <option value="">{zh?'各项最新值':'Latest per measure'}</option>
                  {years.map(y=><option key={y}>{y}</option>)}
                </select></label>}
              <p aria-live="polite">{editing?(zh?'勾选要加入历史表的指标，主图始终保留。':'Select the series to include. The chart is always included.'):fixed?
                (zh?fixed+' 年 · 仅列当年年值，缺失不补算。':fixed+' · Annual data only. Missing values stay blank.'):
                zh?served+' / '+items.length+' 项有数据 · 各项取最近有效观测':served+' of '+items.length+' available · Latest observation per indicator'}</p>
            </div>
            {!editing&&<button className="sheetJump" onClick={()=>focus(metric)}>{zh?'看主图':'View chart'}<ArrowDown size={15}/></button>}
            <button type="button" className="secondary historyMode" ref={control} aria-pressed={editing}
              onClick={()=>{
                if(editing){finish();return}
                expand(null)
                edit(true)
              }}>
              {editing?<Check size={16}/>:<ListChecks size={16}/>}
              {editing?(zh?'完成选择':'Done'):(zh?'选择历史指标':'Select for history')} · {selected.length}
            </button>
          </div>
        </td></tr>
        <tr className="profileColumns">
          <th scope="col">{tr('Indicator')}</th><th scope="col">{fixed||(zh?'最新值':'Latest value')}</th>
          <th scope="col">{fixed?(zh?'最近观测':'Latest date'):zh?'较上期':'Change'}</th><th scope="col">{tr('Period')}</th>
          <th scope="col">{editing?(zh?'历史表':'History'):(zh?'详情':'Details')}</th>
        </tr>
      </thead>
      <tbody>{ordered.map(r=>{
        const key=r.indicator_id
        const main=metric===key
        const open=expanded===key
        const label=tr(r.name)
        const original=items.find(item=>item.indicator_id===key)!
        const stale=!fixed&&(r.status==='stale'||r.status==='lagging')
        const missing=r.latest_value==null
        const available=Object.hasOwn(metrics,key)
        const active=ids.includes(key)
        return <Fragment key={key}>
          <tr className="profileRow" data-metric={key} aria-current={main} data-selected={editing&&active}>
            <th scope="row">
              <button type="button" className="metricName" disabled={!available || editing} aria-pressed={main}
                aria-label={(zh?'主图显示':'Show on chart ')+label}
                onClick={()=>focus(key)}>
                {available && <i style={{background:metrics[key].ink}}/>}
                <span>{label}</span>{main && <b>{zh?'主图':'Chart'}</b>}
              </button>
            </th>
            <td className="profileLatest">{missing?<span className="profileMissing">{tr('No data')}</span>:<ProfileValue item={r}/>}</td>
            <td className="profileDelta" data-direction={r.change?.direction}>
              {fixed?(original.latest_period?tr(dateLabel(original.latest_period,r.frequency)):'—'):r.change?<>{profileChange(r.change.display,zh)}
                {r.change.basis==='wave' && <small>{zh?'较上次调查':'vs prior survey'}</small>}</>:
                <span className="profileMissing">{missing?'—':zh?'不可比':'No comparison'}</span>}
            </td>
            <td className="profilePeriod">
              {r.latest_period?<time dateTime={r.latest_period}>{tr(dateLabel(r.latest_period,r.frequency))}</time>:'—'}
              {stale && <span className="ageBadge"><Clock3 size={12}/>{zh?tr('stale'):'Older data'}</span>}
            </td>
            <td className="profileAction">{editing?
              main?<span className="locked">{zh?'必选':'Always'}</span>:
              <label><input type="checkbox" checked={active} disabled={!available} aria-label={(zh?'历史表包含':'Include ')+label} onChange={()=>toggle(key)}/></label>:
              <button type="button" id={'disclose-'+key} aria-expanded={open} aria-controls={open?'info-'+key:undefined}
                aria-label={label+(zh?'的口径与覆盖':' details and coverage')} onClick={()=>expand(open?null:key)}>
                <ChevronDown size={17}/>
              </button>}
            </td>
          </tr>
          {open && <tr className="profileInfo"><td colSpan={5} id={'info-'+key}><ObservationDetails item={r}/></td></tr>}
        </Fragment>
      })}</tbody>
    </table>
    <div className="profileSummary">
      <span>{zh?'当前主图':'On chart'}　<strong>{tr(current?.name)}</strong></span>
      <button type="button" onClick={history}>{zh?'查看历史表':'View history'} · {selected.length}<ArrowDown size={15}/></button>
    </div>
  </section>
}
