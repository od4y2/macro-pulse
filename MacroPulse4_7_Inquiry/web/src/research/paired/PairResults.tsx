import { features } from '../../shared/features.ts'
import { ExecutiveLabel } from '../../shared/Executive.tsx'
import { snapshotLabel } from '../../shared/runtime.ts'
import { Notebook } from '../../workspace/Notebook.tsx'
import { PairInsights, usePairSample } from './PairInsights.tsx'
import { axisLabel, canFit, pairScope } from './pairReading.ts'
import { PairAudit } from './PairEvidence.tsx'
import { GrowthEvidence } from '../../home/TopicTable.tsx'
import { growthInputs } from './growthInputs.ts'
import { pairPresentation } from './pairPresentation.ts'
import { useLanguage } from '../../shared/Language.tsx'
import { ArrowDown, ArrowUp } from 'lucide-react'
import { dateLabel, type Snapshot } from '../../shared/model.ts'
import { LagComparison, PeriodComparison } from '../StudyComparisons.tsx'
import { researchCell, researchNumber } from '../researchFormat.ts'
import { useReportDownloads, SaveStudy, reviewRoute, RunIds } from '../Review.tsx'
import { JudgmentButton } from '../../workspace/JudgmentCard.tsx'
import type { Packet } from '../../workspace/judgment.ts'
import { packetId } from '../../workspace/judgmentEvidence.ts'
import { studyHref } from '../studyLinks.ts'
import { visitSection } from '../StudyFields.tsx'
import { type Settings, type Study, type StartAnchor } from '../researchTypes.ts'
import { Files, Grid, Records, Summary, SourceAudit, saveProjection } from '../StudyDisplay.tsx'
import { Scatter, CalendarPlot } from '../StudyCharts.tsx'

function StudyIndex({study,guided}:{study:Study,guided:boolean}){
  const {zh}=useLanguage()
  const targets=[
    ...(study.inference?[['study-lags',zh?'滞后分析':'Compare lags',zh?'一项先变，另一项随后变化吗？':'Does one series lead the other?']]:[]),
    ...(study.spans.length?[['study-periods',zh?'分段比较':'Compare periods',zh?'不同阶段的关系一样吗？':'Does the relationship change over time?']]:[]),
    ['study-save',zh?'保存与报告':'Save and report',zh?'保存到工作台或生成报告':'Save to your workspace or get a report'],
    ['study-files',zh?'导出数据':'Export data',zh?'下载配对数据和复核包':'Download matched pairs and the archive'],
  ]
  if(!guided)return <div className="studySections">
    {[
      ['study-reading',zh?'图表解读':'Reading'],
      ['study-pairs',zh?'配对明细':'Pairs'],
      ...targets.filter(t=>t[0]!=='study-save'&&t[0]!=='study-files'),
      ['study-source',zh?'来源与版本':'Sources'],
      targets.at(-1)!,
    ].map(([id,label])=><button type="button" key={id} aria-label={(zh?'跳到':'Jump to ')+label} onClick={()=>{
      if(id==='study-reading'&&!document.getElementById(id)){
        visitSection('study-source')
        return
      }
      if(id==='study-pairs'){
        const detail=document.querySelector<HTMLDetailsElement>('#study-pairs details')
        if(detail)detail.open=true
      }
      visitSection(id)
    }}>{label}{id==='study-files'&&<ArrowDown size={14}/>}</button>)}
  </div>
  return <section className="labBox studyIndex" id="study-next" tabIndex={-1} aria-labelledby="study-step">
    <div className="between">
      <h2 id="study-step">{guided?(zh?'第 4 步 · 深入研究':'Step 4 · Further research'):(zh?'配对结果':'Study results')}</h2>
      <button type="button" onClick={()=>visitSection('study-setup')}>{zh?'调整研究设置':'Edit study settings'}<ArrowUp size={14}/></button>
    </div>
    <div className="studyTargets">
      {targets.map(([id,title,hint])=><button type="button" key={id} onClick={()=>visitSection(id)}
        aria-label={guided?undefined:(zh?'跳到':'Jump to ')+title} title={hint}>
        <strong>{title}<ArrowDown size={15}/></strong>{guided && <small>{hint}</small>}
      </button>)}
    </div>
  </section>
}

function BackToIndex(){
  const {zh}=useLanguage()
  return <button type="button" className="studyReturn" onClick={()=>visitSection('study-next')}>
    {zh?'返回研究导航':'Back to research options'}<ArrowUp size={14}/></button>
}

function benchmark(study:Study){
  try{
    const data=JSON.parse(study.downloads['manifest.json'])
    if(data.sample_id===study.sampleId&&data.research_run_id&&data.parameters?.x_unit&&data.parameters.y_unit)return data
  }catch{ /* A broken manifest must not take down unrelated samples or their files. */ }
  return {research_run_id:'',parameters:{}}
}

export function Result({study:d,settings,apply,snapshot,country,pending,guided,recheck,edits,baseline,restore,editDraft}:{
  study:Study,settings:Settings,apply:(p:Settings)=>void,snapshot:Snapshot,country:string,pending:boolean
  guided:boolean,recheck:(start:string)=>void
  edits:string[],baseline?:StartAnchor,restore:()=>void,editDraft:()=>void
}){
  const {tr,zh}=useLanguage()
  const {fit:f,stability:s,inference:i,request:r}=d
  const valid=canFit(d.points)&&typeof f.slope==='number'&&Number.isFinite(f.slope)
  const projected=usePairSample(d)
  const {reading,view,chart:plotted,stats}=projected
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const economy=pairScope(r,name)
  const scope=pairScope(r)
  const manifest=benchmark(d)
  const identified=!!manifest.research_run_id
  const report=useReportDownloads({file:d.downloads['research.zip'],run:manifest.research_run_id,sample:d.sampleId,view})
  const applied:Settings={
    mode:r.mode,x:r.x_indicator,y:r.y_indicator,tx:r.x_transform,ty:r.y_transform,
    lag:String(r.lag_steps),annual:r.aggregation?'1':'',start:settings.start??'',end:settings.end??'',
    ...(r.mode==='cross_section'?{peers:r.country_order.join(',')}:{}),
    ...(r.y_country_iso3?{yCountry:r.y_country_iso3}:{}),
    ...(d.spans.length?{windows:d.spans.map(w=>w.join('-')).join(',')}:{}),
  }
  for(const k of ['other','bandwidth','common'])if(settings[k]&&r.mode==='time_series')applied[k]=settings[k]
  const periods=[...new Set(d.points.map(p=>p.y_period))].sort()
  const countries=r.y_country_iso3?[country,r.y_country_iso3]:r.country_order
  const uncovered=countries.filter(iso=>!d.points.some(p=>p.country_iso3===iso||p.y_country_iso3===iso))
  const growth=growthInputs(d,snapshot)
  if(growth===false)return <p role="alert">{zh?'年度原值与本次配对不符，请重新核对。':'Annual inputs do not match these pairs. Review the study.'}</p>
  const labels=pairPresentation(d,snapshot.economies,zh,tr,'insight')
  const question=labels.x+' × '+labels.y
  const span=periods.length?[...new Set([periods[0],periods.at(-1)])].join(' – '):'—'
  const firstChange=r.mode==='time_series'&&r.y_transform==='pp_change'&&d.frequency==='annual'&&periods.length?
    Number(periods[0].slice(0,4)):null
  const axes=axisLabel(r,'x',r.x_indicator)+' ('+r.x_transform+') × '+axisLabel(r,'y',r.y_indicator)+' ('+r.y_transform+')'
  const packet:Packet={
    schema:'mp-j1',packet_id:'',kind:'study',state:'observed',as_of:snapshot.retrieved,remoteEligible:false,
    route:studyHref(country,applied),question:[axes,axes],target:[axes+' · '+span,axes+' · '+span],
    use:['已运行的历史样本。关联无法证明因果或预测。复核原结果需要当时的 ZIP。','Historical association cannot prove causes or predict. Verify with the original ZIP.'],
    facts:{
      E1:['实际 Y 期间 '+span+'，配对 '+d.points.length+'，排除 '+d.excluded.length+'。','Y periods '+span+', '+d.points.length+' pairs, '+d.excluded.length+' exclusions.'],
      E2:['未覆盖经济体 · '+(uncovered.join(', ')||'无'),'Uncovered economies · '+(uncovered.join(', ')||'None')],
      K1:['OLS 斜率 · '+(valid?f.slope:'—'),'OLS slope · '+(valid?f.slope:'—')],
    },
    options:{judgment:{},basis:{},challenge:{},limit:{},alternative:{},check:{}},
    metadata:{...applied,country,frequency:d.frequency,unitX:String(manifest.parameters.x_unit),unitY:String(manifest.parameters.y_unit),
      sample_id:d.sampleId,research_run_id:manifest.research_run_id,batch_id:snapshot.batch_id,upstream:snapshot.revision??'',
      code:manifest.code_sha??'',cached:String(snapshot.cached),peers:countries.join(',')},
  }
  packet.packet_id=packetId(packet)
  const plan={...applied,country,frequency:d.frequency,x_unit:manifest.parameters.x_unit,y_unit:manifest.parameters.y_unit}
  const backToIndex=<BackToIndex/>
  const save=<SaveStudy key={manifest.research_run_id+JSON.stringify(applied)} disabled={pending||!!stats} draft={{kind:'regression',question,
          options:plan,route:studyHref(country,applied),reviewRoute,
          version:{configuration:'pair-1',retrieved:snapshot.retrieved,batch_id:snapshot.batch_id,
            upstream:snapshot.revision??'unknown',code:manifest.code_sha??undefined,sample_id:d.sampleId,
            research_run_id:manifest.research_run_id,report_type:'research-zip'}}}/>
  const tooFew=d.points.length<3
  const notes=r.mode==='time_series'&&r.lag_steps===0&&plotted.points.length>0&&
        plotted.points.every(p=>p.x_period===p.y_period&&p.country_iso3===country&&p.y_country_iso3===r.y_country_iso3)&&
        <Notebook key={JSON.stringify([snapshot.batch_id,d.sampleId,view])}
          context={JSON.stringify([scope,r.x_indicator,r.y_indicator,r.x_transform,r.y_transform,d.frequency,r.aggregation])}
          batch={snapshot.batch_id} sources={d.sources} edit={editDraft}
          title={[scope,question,...d.axes.map(unit=>tr(unit)),tr(d.transforms[r.x_transform]),tr(d.transforms[r.y_transform])].join(' · ')}
          rows={[...plotted.points].sort((a,b)=>a.y_period.localeCompare(b.y_period))}/>
  const chart=<Scatter study={plotted} examples={stats?[]:reading?.examples} editorial/>
  const currentCsv=stats?[(r.y_country_iso3?'x_country_iso3,y_country_iso3':'country_iso3')+',x_period,x_value,y_period,y_value,x_indicator,y_indicator,x_transform,y_transform,lag_steps,frequency,x_aggregation_n,y_aggregation_n,view,full_sample_id',
    ...plotted.points.map(p=>[p.country_iso3,...(p.y_country_iso3?[p.y_country_iso3]:[]),p.x_period,p.x_value,p.y_period,p.y_value,r.x_indicator,r.y_indicator,
      r.x_transform,r.y_transform,r.lag_steps,d.frequency,p.x_aggregation_n,p.y_aggregation_n,view,d.sampleId].join(','))].join('\r\n')+'\r\n':''
  const actions=!identified?<p role="status">{zh?'基准清单无法核对。原始文件仍可下载，请重新运行后保存或生成报告。':
    'The benchmark manifest could not be verified. Original downloads remain available. Run again before saving or generating a report.'}</p>:<>{save}
          {pending?<button type="button" className="getReport" onClick={()=>visitSection('study-save')}>
            <ArrowDown size={15}/>{zh?'查看上次报告':'Last report'}
          </button>:report.primary}</>
  const sections=guided?undefined:<StudyIndex study={d} guided={false}/>
  return <>
    {guided&&<StudyIndex study={d} guided/>}
    <section className="studyResult">
      <div className="studyFront" id={guided?undefined:'study-next'} tabIndex={-1}>
        <div className="studyJumps">
          <span>{features.A&&reading&&<><ExecutiveLabel/>　</>}{r.mode==='cross_section'?(zh?'跨经济体':'Cross section'):economy}　/　{tr(d.frequency)}　/　{plotted.points.length}{zh?' 组配对':' pairs'}{stats&&(zh?' · 探索性对照':' · Check')}</span>
          {!features.A&&actions}
        </div>
        {pending&&<p className="notice" role="status">{zh?'下方结果和下载仍对应上次运行。新参数尚未应用。':'Results and downloads below refer to the last run. New settings are pending.'}</p>}
        {d.evidence?.all.synthetic&&<strong className="notice">{zh?'合成数据练习 · 仅用于演示方法':'Synthetic practice data · For demonstration only'}</strong>}
        {baseline&&<div className="originalWindow">
          <span>{zh?'初始样本':'Original'} · {tr(dateLabel(baseline.first,d.frequency))}–{tr(dateLabel(baseline.last,d.frequency))}
           　{baseline.n}{zh?' 组':' pairs'} · r = {researchNumber(baseline.r,3)}
           　{zh?'较初始少 '+(baseline.n-d.points.length)+' 组':(baseline.n-d.points.length)+' fewer pairs'}</span>
          <button type="button" disabled={pending} onClick={restore}>{zh?'还原初始样本':'Restore original sample'}</button>
        </div>}
        <div className="labFit">
          {reading?<PairInsights study={d} reading={reading} economies={snapshot.economies} figure={<>{chart}{notes}</>} projection={projected} locked={pending}
            recheck={pending?undefined:recheck} sections={sections}/>:<>
            <h2>{question}</h2>
            {tooFew?<p role="status">{zh?'少于 3 组配对，无法可靠判断相关性。请扩大区间或增加经济体。':'Fewer than three pairs. Widen the period or add economies to assess correlation.'}</p>:f.pearson_r==null&&<p role="status">{zh?'配对样本不足或指标没有变化，无法计算相关系数。':'Not enough variation or pairs to calculate correlation.'}</p>}
            {chart}{notes}{sections}
          </>}
        </div>
        {features.A&&<div className="studyJumps">{actions}</div>}
      </div>

      {stats&&<div className="projectionNote">
        <p>{zh?'图中对照随报告一起导出。用图中配对 CSV 可复算对照斜率。下方推断、报告主估计、原始 ZIP 和保存方案沿用完整样本。':'The report includes this check. Recompute its slope with the plotted pairs CSV. Inference, the main report estimate, the ZIP and saved settings use the full sample.'}</p>
        <button type="button" className="secondary" onClick={()=>saveProjection(view,currentCsv)}>{zh?'下载图中配对 CSV':'Download plotted pairs CSV'}</button>
        <Records statistics rows={plotted.points} label={zh?'图中配对':'Plotted pairs'}/>
      </div>}
      <h3 id="study-source" tabIndex={-1}>{question}{stats&&(zh?' · 完整样本':' · Full sample')}</h3>
      <p>{countries.join(' · ')}　{r.mode==='time_series'&&<>{zh?'所选 Y 期间':'Requested Y dates'} {applied.start||(zh?'最早':'First')} – {applied.end||(zh?'最新':'Last')} · </>}
        {zh?'实际 Y 期间':'Actual Y periods'} {span} · n = {d.points.length}</p>
      <p>X · {tr(d.transforms[r.x_transform])} · {tr(d.axes[0])}　Y · {tr(d.transforms[r.y_transform])} · {tr(d.axes[1])}</p>
      {growth&&<GrowthEvidence {...growth}/>}
      {firstChange!==null&&<p>{zh?firstChange+' 年的 Y 变化使用 '+(firstChange-1)+' 年作基期。差分完成后才按 Y 日期筛选。':
        'The '+firstChange+' change in Y uses '+(firstChange-1)+' as its base. Y dates are filtered after differencing.'}</p>}
      {r.mode==='cross_section'&&<p>{zh?'共同期':'Common period'} {span} · {zh?'未覆盖经济体':'Uncovered economies'} {uncovered.join(' · ')||(zh?'无':'None')}</p>}
      <p>{tr(d.frequency)} {tr("· X at t −")} {tr(d.request.lag_steps)}{tr(", Y at t · Latest stored vintages ·")} {d.excluded.length} {tr("excluded")}</p>
      {d.request.aggregation&&<p>{tr("Annual means use observed members only. Each pair records its contributing observation count.")}</p>}
      {!reading&&d.evidence&&<PairAudit evidence={d.evidence.all} sources={d.sources}/>}
      {tooFew?<Summary values={{Pairs:f.n}}/>:!valid?<p role="status">{zh?'至少一项指标缺少变化，无法解读斜率。':'At least one measure lacks variation. No slope is shown.'}</p>:
        <Summary values={{Pairs:f.n,'OLS slope':f.slope,[zh?'经典 95% 下限':'Classical 95% lower']:f.slope_ci_low,[zh?'经典 95% 上限':'Classical 95% upper']:f.slope_ci_high,'R²':f.r_squared}}/>}
      <SourceAudit data={d}/>
      <div className="labActions" id="study-save" tabIndex={-1}>
        {pending&&<strong className="pendingReport">{zh?'下载的是上次运行的报告。要使用新参数，请先运行研究。':'Reports use the last run. Run the study to apply your edits.'}</strong>}
        {pending&&<div className="pendingChanges">
          <strong>{zh?'本次尚未应用':'Pending changes'}</strong>
          <ul>{edits.map(change=><li key={change}>{change}</li>)}</ul>
          <button type="button" onClick={editDraft}>{zh?'返回修改条件':'Review draft'}</button>
          <p>{zh?'继续下载仅包含上次运行及当时的图表对照。':'Continue to download the last run and its displayed comparison.'}</p>
        </div>}
        <JudgmentButton packet={packet} disabled={!identified||pending||!!stats}/>
        {identified&&report.formats}
        {backToIndex}
      </div>
      <details className="runVersion">
        <summary>{zh?'运行标识与数据版本':'Run identifiers and data versions'}</summary>
        <p>{snapshot.retrieved} · {tr(snapshotLabel(snapshot))}</p>
        <code>batch_id · {snapshot.batch_id}</code>
        <code>{zh?'上游版本':'Upstream revision'} · {snapshot.revision||(zh?'上游未锁定':'Unpinned')}</code>
        {identified&&<RunIds key={manifest.research_run_id} sample={d.sampleId} run={manifest.research_run_id}/>}
        <code>code_sha · {manifest.code_sha||'—'}</code>
      </details>
      <div className="labFit studyBenchmark">
        <div className={reading?'pairBenchmark':''}>
          <h4>{tr("Benchmark fit")}</h4>
          <dl>{['intercept','pearson_r','slope_std_err','df','status'].map(k=>
            <div key={k}><dt>{tr(k.replaceAll('_',' '))}</dt><dd>{!valid&&!['df','status'].includes(k)?'—':tr(researchCell(k,f[k]))}</dd></div>)}</dl>
          <p>{tr("Classical intervals assume independent, equal-variance errors. Trends and serial dependence can distort them. Associations do not establish cause.")}</p>
          <small>{tr("Sample ID")}</small><code>{tr(d.sampleId)}</code>
        </div>
      </div>
      {valid?<Records statistics rows={[f]} label="Fit details"/>:
        <small>{zh?'至少需要 3 组配对，且两项指标均有变化。CSV 和 ZIP 保留原始计算值，仅供核验。':'At least three pairs and variation in both measures are required. Raw calculations in the CSV and ZIP are retained for verification.'}</small>}
      <div id="study-pairs" tabIndex={-1}><Records statistics rows={d.points} label="Matched pairs"/></div>
      <Records statistics rows={d.excluded} label="Excluded rows"/>
    </section>
    {i && <section className="labBox comparisonPanel" id="study-lags" tabIndex={-1}>
      <div className="between"><h3>{zh?'滞后分析':'Lag comparison'}</h3>{backToIndex}</div>
      <LagComparison study={d} economy={economy} settings={settings} apply={apply}>
        {!i.notice && <>
          <Grid statistics rows={i.table} label="Standard errors"/>
          <CalendarPlot rows={i.residuals} field="residual" label="OLS residuals · primary lag, transformed Y units"/>
          <Records statistics rows={i.residuals} label="Residuals at the primary lag"/>
        </>}
      </LagComparison>
    </section>}
    {d.spans.length>0 && <section className="labBox comparisonPanel" id="study-periods" tabIndex={-1}>
      <div className="between"><h3>{tr("Period comparison")}</h3>{backToIndex}</div>
      <PeriodComparison study={d} economy={economy} settings={settings} apply={apply}>
        <Grid statistics rows={d.windows} label="Window estimates"/>
      </PeriodComparison>
    </section>}
    {s && <section className="labBox">
      <h3>{tr("US Phillips curve · 2008 split")}</h3>
      <p>{tr(s.exploratory?'Exploratory date range. ':'')}{tr(s.summary)}</p>
      <Summary values={{'Before 2008':s.split.before_slope,'From 2008':s.split.after_slope,'Chow F':s.split.chow_f,'Joint p':s.split.chow_p,'Slope p':s.split.interaction_p}}/>
      <p>{tr(s.split.status==='ok'?'The classical Chow test covers both intercept and slope. The HAC interaction test covers the slope alone.':String(s.split.status))}</p>
      <CalendarPlot rows={s.windows} field="slope" label="Ten-year trailing slopes · bars show 95% HAC intervals"/>
      <Records statistics label="Split test" rows={[s.split]}/>
      <Records statistics label="Rolling ten-year slopes and HAC intervals" rows={s.windows}/>
      {s.warnings.map(w=><p key={w}>{tr(w)}</p>)}
    </section>}
    <section className="labBox" id="study-files" tabIndex={-1}>
      <div className="between"><h3>{tr("Download this study")}</h3>{backToIndex}</div>
      <p>{tr("The ZIP contains both CSVs and the manifest for the benchmark sample. Separate files preserve the sensitivity checks.")}</p>
      <p>{zh?'ZIP 标注原序列单位。配对表的值已变换，复算时直接用 x_value 和 y_value。':
        'ZIP units describe the source series. The paired values already include the transforms. Fit x_value and y_value directly.'}
        {' '}X · {tr(d.axes[0])}　Y · {tr(d.axes[1])}</p>
      {identified&&(!manifest.snapshot||!manifest.code_sha)&&<small>{zh?'可以复算表内结果，清单未同时锁定上游版本和代码版本。':
        'The table can be recomputed. The manifest does not pin both the upstream and code revisions.'}</small>}
      {stats&&<p>{zh?'以下均为完整样本文件。图中对照另存为':'Files below contain the full run. Save the selected check separately as '}
        <button type="button" className="secondary" onClick={()=>saveProjection(view,currentCsv)}>{'exploratory-'+view+'.csv'}</button></p>}
      <Files items={d.downloads} run={manifest.research_run_id}/>
    </section>
  </>
}
