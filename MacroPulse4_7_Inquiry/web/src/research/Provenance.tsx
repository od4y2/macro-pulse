import { MeasureOptions } from './MeasureOptions.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { queryId, metrics, type Metric } from '../shared/model.ts'
import { useFields } from '../shared/route.ts'
import { Country } from './StudyFields.tsx'
import { type Props, type HistoryData } from './researchTypes.ts'
import { Files, Grid, Records, Summary, Status, SourceAudit, collect } from './StudyDisplay.tsx'
import { CalendarPlot } from './StudyCharts.tsx'

function History({snapshot,filter,select}:Props){
  const {tr,zh}=useLanguage()
  const [filters,set]=useFields('history',['cutoff','from','to','event','period'])
  const query=new URLSearchParams({...filters,country:filter.country,metric:filter.metric})
  const {data:d,error,loading}=useQuery<HistoryData>('/api/provenance?'+query,queryId(snapshot))
  return <div className="mpLab">
    <section className="labBox" key={filters.cutoff||"latest"}>
      <h2>{tr("Provenance & historical replay")}</h2>
      <p>{tr("A stored vintage records the archive date. Public replay uses confirmed releases only. An ingestion timestamp by itself cannot establish publication.")}</p>
      <form className="labInputs" onSubmit={e=>set({...filters,cutoff:'',...collect(e)})}>
        <Country snapshot={snapshot} value={filter.country} select={country=>select({country})} allowEmpty={false}/>
        <label>{tr("Indicator")}<select value={filter.metric} onChange={e=>select({metric:e.target.value as Metric})}><MeasureOptions economy={snapshot.economies.find(e=>e.iso===filter.country)}/></select></label>
        <label>{tr("Through UTC day")}<input name="cutoff" type="date" defaultValue={filters.cutoff??''}/></label>
        <button className="labPrimary">{tr("Replay")}</button>
        <button className="secondary" type="reset" onClick={()=>set({})}>{tr("Latest & reset")}</button>
      </form>
    </section>
    <Status kind="list" loading={loading} error={error}/>
    {error && <button className="secondary" onClick={()=>set({})}>{tr("Reset all replay filters")}</button>}
    {d && <SourceAudit data={d}/>}
    {d?.notice && <section className="labBox"><p role="status">{tr(d.notice)}</p>
      {d.full && <Grid rows={d.full} label="Conflicting vintages"/>}</section>}
    {d && !d.notice && <>
      <section className="labBox">
        <h3>{tr(metrics[filter.metric].label)} · {tr(filters.cutoff||'Latest')}</h3>
        <Summary values={{Periods:d.groups,'Public by cutoff':d.nReplay,'Stored by cutoff':d.nStored,'Multiple vintages':d.periods.length}}/>
        <details className="readingTimeline">
          <summary>{zh?'逐期核对发布日期与入库时间':'Check release and collection dates'} · {filter.country}</summary>
          <p>{zh?'采集时间 ':'Collected '}{snapshot.retrieved} · {zh?'回放只使用已确认、截至所选日期可公开查到的版本。':'Replay includes only confirmed releases available by the cutoff.'}</p>
          <div tabIndex={0}>
            {d.admission?.slice().sort((a,b)=>b.period.localeCompare(a.period)||String(b.vintage).localeCompare(String(a.vintage))).map((r,i)=>{
              const publication=r.publication_eligible&&r.publication
              const released=publication&&d.history.some(h=>h.period===r.period&&h.status==='ok'&&h.selected_vintage===r.vintage)
              const unknown=zh?'未核实':'Unknown'
              return <article key={i}>
                <b>{r.period} · {r.source?.code} · {r.value??'—'}</b>
                <span>{zh?'公开日期 ':'Publication '}{publication?(r.publication_precision==='date'?publication.slice(0,10):publication):unknown}
                  {' · '}{r.first_collection_basis==='reported'?(zh?'首次入库 ':'First collected '):(zh?'存档入库记录 ':'Archived collection ')}{r.first_collected||unknown}</span>
                <span>{zh?'资料版本 ':'Vintage '}{r.vintage||unknown} · {released?(zh?'已用于回放':'Selected for replay'):!publication?
                  (zh?'公开日期未核实，无法还原':'Release unverified. Replay unavailable.'):
                  (zh?'该版本未纳入本次回放':'Version excluded from this replay')}</span>
              </article>
            })}
          </div>
        </details>
        <p>{tr(d.state==='unavailable'?'Historical replay unavailable. No confirmed publication timestamps for this series.':
          d.confirmed+' confirmed releases across all dates. Replay coverage is '+d.state+'.')}</p>
        <CalendarPlot rows={d.released} field="value" label={'Public replay · '+d.unit}/>
        <Records rows={d.history} label="Public replay"/>
        <Records rows={d.exclusions} label="Replay exclusions"/>
        <Records rows={d.stored} label="Stored archive"/>
        <Files items={d.downloads}/>
      </section>
      <section className="labBox">
        <h3>{tr("Revision explorer · full archive")}</h3>
        {d.periods.length ? <>
          <label>{tr("Observation period")}<select value={d.period??''} onChange={e=>set({...filters,period:e.target.value})}>
            {d.periods.map(t=><option key={t}>{t}</option>)}
          </select></label>
          <p>{tr("Compare the day before release, first confirmed release and later revision. An unavailable cutoff cannot establish a historical value.")}</p>
          <Grid rows={d.comparison} label="Three-point replay"/>
        </>:<p>{tr("There are no periods with multiple stored vintages to compare.")}</p>}
        <CalendarPlot rows={d.changes} field="delta" label={'Latest minus first stored value · '+d.deltaUnit}/>
        <Records label="Revision history" rows={d.revisions}/>
        <Records label="Release evidence" rows={d.evidence}/>
        <Records label="Vintage counts and changes" rows={d.marks}/>
        <Records label="All stored observations" rows={d.full}/>
      </section>
      <section className="labBox">
        <h3>{tr("Economic timeline")}</h3>
        <p>{tr("This list spans the full archive. Timeline filters apply separately from the replay cutoff.")}</p>
        <form className="labInputs" onSubmit={e=>set({...filters,from:'',to:'',event:'',...collect(e)})}>
          <label>{tr("Event type")}<select name="event" defaultValue={filters.event??''}>
            <option value="">{tr("All events")}</option>{d.events.map(e=><option key={e} value={e}>{tr(e.replaceAll('_',' '))}</option>)}
          </select></label>
          <label>{tr("From")}<input name="from" type="date" defaultValue={filters.from??''}/></label>
          <label>{tr("Through")}<input name="to" type="date" defaultValue={filters.to??''}/></label>
          <button className="secondary">{tr("Filter events")}</button>
        </form>
        <p>{tr(d.summary)}</p>
        {d.warnings.map(w=><p key={w}>{tr(w)}</p>)}
        <Grid label="Economic timeline" rows={d.timeline}/>
      </section>
    </>}
  </div>
}
export function Provenance(props:Props){
  return <History {...props} key={[props.filter.country,props.filter.metric,props.snapshot.batch_id].join('.')}/>
}
