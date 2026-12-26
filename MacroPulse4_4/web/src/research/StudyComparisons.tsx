import { useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ArrowDown, ChevronDown, CircleQuestionMark, Info } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { metrics } from '../shared/model.ts'
import type { Study } from './researchTypes.ts'
import { axisLabel } from './paired/pairReading.ts'
import { lagSamples } from './paired/lagSamples.ts'
import { fittedPreview, interval, thirds, type PeriodEstimate, type LagEstimate } from './paired/estimateModel.ts'
import { researchNumber, slopeAmount } from './researchFormat.ts'
import { visitSection } from './StudyFields.tsx'
import './studyComparisons.css'

type Options=Record<string,string>
type Comparison={study:Study,economy:string}
type PanelProps=Comparison & {settings:Options,apply:(patch:Options)=>void,children:ReactNode}
type Item={row:PeriodEstimate|LagEstimate,label:string,lag:number,points?:Study['points'],methodWarning?:string}
type ListProps=Comparison & {items:Item[],periods?:boolean}

function useSeries(study:Study){
  const {zh,tr}=useLanguage()
  const r=study.request
  function name(axis:'x'|'y'){
    const indicator=axis==='x'?r.x_indicator:r.y_indicator
    const label=axisLabel(r,axis,indicator==='health_expenditure_pct_gdp'?
      (zh?'卫生支出占 GDP 比重':'Health spending as a share of GDP'):tr(metrics[indicator].label))
    const transform=axis==='x'?r.x_transform:r.y_transform
    if(transform==='level')return label
    return label+(zh?'（':' (')+tr(study.transforms[transform])+(zh?'）':')')
  }
  const unit=study.frequency==='annual'?['年','year']:study.frequency==='quarterly'?['季','quarter']:['月','month']
  function timing(n:number){
    if(!n)return zh?'同'+unit[0]:'Same '+unit[1]
    return zh?'提前 '+n+' '+unit[0]:n+' '+unit[1]+(n===1?'':'s')+' earlier'
  }
  const when=(n:number)=>n===0?'同'+unit[0]:n===1?'前一'+unit[0]:'前 '+n+' '+unit[0]
  return {x:name('x'),y:name('y'),unit:unit[zh?0:1],timing,when}
}

function FittedLine({study,item,x,y}:{study:Study,item:Item,x:string,y:string}){
  const plot=fittedPreview(study,item.row,item.points)
  if(!plot)return null
  const {points,left,right,low,high,y1,y2}=plot
  const px=(v:number)=>10+224*(v-left)/(right-left)
  const py=(v:number)=>70-64*(v-low)/(high-low)
  return <span className="slopePlot">
    <span>↑ {y}</span>
    <svg viewBox="0 0 244 80" aria-hidden="true">
      <path d="M4 1V76H242" fill="none" stroke="currentColor" opacity=".5"/>
      {points.map((p,i)=><circle key={i} cx={px(p.x_value)} cy={py(p.y_value)} r={2.6}/>)}
      <line x1={px(left)} y1={py(y1)} x2={px(right)} y2={py(y2)} strokeWidth={2.5}/>
    </svg>
    <span>{x} →</span>
  </span>
}

function SlopeReading({study,economy,items,periods,item}:ListProps & {item?:Item}){
  const {zh,tr}=useLanguage()
  const {x,y,unit,timing,when}=useSeries(study)
  const horizontal=(lag:number)=>zh?when(lag)+'的 '+x:x+' ('+timing(lag)+')'
  const vertical=zh?'当'+unit+'的'+y:y+' (current '+unit+')'
  if(!item)return <>
    <strong>{economy} · {zh?'每行分别拟合一条直线':'A separate fitted line for each row'}</strong>
    <span className="slopeAxis">{zh?'横轴':'X axis'}　{periods?horizontal(study.request.lag_steps):x}</span>
    <span className="slopeAxis">{zh?'纵轴':'Y axis'}　{vertical}</span>
    {items.map(({row,lag,label},index)=><span className="slopePair" key={index}>
      <span>{periods?label:zh?'横轴取'+when(lag)+'的数据':timing(lag)+' (X)'}</span>
      <b>{researchNumber(interval(row)?.slope)}</b>
    </span>)}
    {items.some(i=>interval(i.row)) && <span className="slopeHint">{zh?'指向或轻点数字，查看这条直线。':'Hover over or tap a slope to see its fitted line.'}</span>}
  </>
  const fit=interval(item.row)
  if(!fit)return null
  const {slope,includesZero}=fit
  const one=slopeAmount('1',study.axes[0],zh,tr)
  const delta=slopeAmount(researchNumber(Math.abs(slope)),study.axes[1],zh,tr)
  const xAt=horizontal(item.lag)
  return <>
    <strong>{economy} · {item.label} · <span className="slopeLegend">{zh?'拟合线斜率':'Fitted slope'} {researchNumber(slope)}</span></strong>
    <FittedLine study={study} item={item} x={xAt} y={vertical}/>
    {zh?xAt+' 每高 '+one+'，'+vertical+(slope===0?'的估计值不变。':'平均'+(slope>0?'高':'低')+'约 '+delta+'。'):
      'For '+xAt+' higher by '+one+', '+vertical+(slope===0?' is unchanged on the fitted line.':' is about '+delta+(slope>0?' higher':' lower')+' on average.')}
    {(includesZero || item.methodWarning || !periods && item.row.n<5) && <span className="slopeHint">{zh?
      '这组数据还不足以确定关系的方向。':'The direction of this association is uncertain.'}</span>}
  </>
}

function EstimateHelp({term,children,value}:{term:'slope'|'interval',children?:ReactNode,value?:string}){
  const {zh}=useLanguage()
  const id=useId()
  const root=useRef<HTMLSpanElement>(null)
  const tip=useRef<HTMLSpanElement>(null)
  const tappedOpen=useRef(false)
  const [open,setOpen]=useState(false)
  const slope=term==='slope'
  const name=slope?(zh?'斜率':'slope'):(zh?'95% 置信区间':'95% confidence interval')
  useLayoutEffect(()=>{
    const anchor=root.current, bubble=tip.current
    const list=anchor?.closest('.estimateList')
    if(!open || !anchor || !bubble || !list)return
    const place=()=>{
      const r=anchor.getBoundingClientRect()
      const bounds=list.getBoundingClientRect()
      // Keep the other slope buttons reachable while moving between rows.
      const side=value!==undefined && bounds.right-r.right>bubble.offsetWidth+8
      bubble.classList.toggle('side',side)
      if(side){
        bubble.classList.remove('below')
        const center=r.top+r.height/2
        const top=Math.max(8,Math.min(center-bubble.offsetHeight/2,innerHeight-8-bubble.offsetHeight))
        bubble.style.top=top-r.top+'px'
        bubble.style.left='100%'
        bubble.style.setProperty('--pointer',center-top+'px')
        return
      }
      bubble.style.removeProperty('top')
      const center=r.left+r.width/2
      const left=Math.max(bounds.left,Math.min(center-bubble.offsetWidth/2,bounds.right-bubble.offsetWidth))
      bubble.style.left=left-r.left+'px'
      bubble.style.setProperty('--pointer',center-left+'px')
      const above=r.top-bubble.offsetHeight
      const below=r.bottom+bubble.offsetHeight
      const panelTop=list.closest('section')?.getBoundingClientRect().top??0
      bubble.classList.toggle('below',(above<8 && r.top<innerHeight-r.bottom) ||
        (value!==undefined && above<panelTop && below<innerHeight-8))
    }
    const outside=(event:Event)=>{
      if(!(event.target instanceof Element) || anchor.contains(event.target))return
      if(event.type!=='pointerover' || event.target.closest('.estimateHelp'))setOpen(false)
    }
    function escape(event:KeyboardEvent){
      if(event.key==='Escape')setOpen(false)
    }
    place()
    window.addEventListener('resize',place)
    window.addEventListener('scroll',place,true)
    document.addEventListener('pointerdown',outside)
    document.addEventListener('focusin',outside)
    document.addEventListener('pointerover',outside)
    document.addEventListener('keydown',escape)
    return ()=>{
      window.removeEventListener('resize',place)
      window.removeEventListener('scroll',place,true)
      document.removeEventListener('pointerdown',outside)
      document.removeEventListener('focusin',outside)
      document.removeEventListener('pointerover',outside)
      document.removeEventListener('keydown',escape)
    }
  },[open,zh,value])
  return <span className={'estimateHelp'+(value?' slopeHelp':'')} ref={root}
    onPointerEnter={e=>{if(e.pointerType==='mouse')setOpen(true)}}
    onPointerLeave={e=>{if(e.pointerType==='mouse')setOpen(false)}}>
    <button type="button" aria-label={zh?'什么是'+(slope?'':' ')+name+'？':'What is the '+name+'?'}
      aria-describedby={id} onFocus={()=>setOpen(true)} onBlur={()=>setOpen(false)}
      onPointerDown={e=>{tappedOpen.current=e.pointerType==='touch' && open}}
      onClick={e=>setOpen(e.detail===0 || !tappedOpen.current)}>
      {value?<><span className="slopeName">{zh?'斜率':'Slope'}<CircleQuestionMark size={16} aria-hidden="true"/></span>
        <span className="slopeNumber">{value}</span></>:<CircleQuestionMark size={16} aria-hidden="true"/>}
    </button>
    <span className="estimateTip" id={id} ref={tip} role="tooltip" hidden={!open}>
      <span>
        {slope?(open && children):<>
          <span className="estimateMiniRange" aria-hidden="true"><i/></span>
          <strong>{zh?'横线表示斜率的估计范围。':'The line shows a range of plausible slopes.'}</strong>
          {zh?'圆点是估计值，横线越短，估计越精确。如果范围包含 0，就看不准两个数是一起涨跌，还是一个涨、一个跌。':
            'The dot is the estimate. A shorter line means more precision. If the range includes 0, we can’t tell whether the two numbers tend to move together or in opposite directions.'}
        </>}
      </span>
    </span>
  </span>
}

function EstimateList(props:ListProps){
  const {items,periods}=props
  const {zh}=useLanguage()
  const values=items.map(({row})=>interval(row))
  const method=items.some(({row})=>'method' in row&&row.method==='hac')?'HAC':zh?'经典':'Classical'
  const lo=Math.min(0,...values.map(v=>v?.lo??0))
  const hi=Math.max(0,...values.map(v=>v?.hi??0))
  const pos=(n:number)=>hi===lo?50:5+90*(n-lo)/(hi-lo)
  const zero=pos(0)+'%'
  return <div className="estimateList" role="group" aria-label={zh?'斜率与 95% 置信区间':'Slopes and 95% confidence intervals'}>
    <div className="estimateHead">
      <span>{periods?(zh?'实际覆盖年份':'Observed years'):(zh?'取值时间':'Timing')}</span>
      <span>{zh?'斜率':'Slope'}<EstimateHelp term="slope"><SlopeReading {...props}/></EstimateHelp></span>
      <span className="estimateAxis" aria-hidden="true"><span style={{left:zero}}>0</span></span>
      <span>{method} {zh?'95% 区间':'95% CI'}<EstimateHelp term="interval"/></span>
      <span>{zh?'关系方向':'Direction'}</span>
    </div>
    <div role="list">{items.map(({row,label,methodWarning},index)=>{
      const v=values[index]
      const small=!periods&&row.n<5
      const unavailable=row.n<3?(zh?'不足 3 组，无法估计区间':'At least 3 pairs needed'):
        row.status.startsWith('Constant or nearly constant')?(zh?'指标几乎不变，无法估计区间':'Too little variation for an interval'):
        (zh?'无法估计区间，见统计明细':'Interval unavailable. See details.')
      return <div className="estimateRow" role="listitem" key={index}>
        <div className="estimateLabel"><strong>{label}</strong>
          <small className="estimateN">{row.n}{periods?(zh?' 年':' years'):(zh?' 组数据':' pairs')}</small>
        </div>
        {v?<><div className="estimateSlope">
          <EstimateHelp term="slope" value={researchNumber(v.slope)}><SlopeReading {...props} item={items[index]}/></EstimateHelp>
        </div>
          <div className="estimatePlot" aria-hidden="true">
            <i style={{left:zero}}/>
            <span style={{left:pos(v.lo)+'%',width:pos(v.hi)-pos(v.lo)+'%'}}/>
            <b style={{left:pos(v.slope)+'%'}}/>
          </div>
          <div className="estimateBounds"><span>{method} {zh?'95% 区间':'95% CI'}<EstimateHelp term="interval"/></span>{researchNumber(v.lo)} {zh?'至':'to'} {researchNumber(v.hi)}</div>
          <strong className={'estimateSign'+(v.includesZero||methodWarning||small?' uncertain':'')}>
            {small?(zh?'样本过少':'Too few pairs'):methodWarning?(zh?'依赖算法':'Method sensitive'):v.includesZero?(zh?'方向不确定':'Uncertain'):v.slope>0?(zh?'同向':'Positive'):(zh?'反向':'Negative')}
          </strong></>:<span className="estimateMissing">{unavailable}</span>}
      </div>
    })}</div>
  </div>
}

type LagData=NonNullable<ReturnType<typeof lagSamples>>
function LagResults({study,economy,data}:Comparison & {data:LagData}){
  const {zh}=useLanguage()
  const {x,y,timing}=useSeries(study)
  const [method,setMethod]=useState<'hac'|'classical'>('hac')
  const {samples,shared,unique}=data
  const items=samples.map(sample=>{
    const row=sample[method],lag=row.lag,label=timing(lag),points=sample.points
    const a=interval(sample.hac),b=interval(sample.classical)
    if(!a || !b){
      if(!a&&!b)return {row,label,lag,points}
      const missing=!a?'HAC':zh?'经典':'classical'
      const methodWarning=zh?'「'+label+'」无法估计'+missing+'区间，不能用两种算法交叉确认方向。':
        label+' · The '+missing+' interval is unavailable. The two methods cannot confirm the direction together.'
      return {row,label,lag,points,methodWarning}
    }
    if(a.includesZero===b.includesZero)return {row,label,lag,points}
    const methodWarning=zh?
      '「'+label+'」的'+(a.includesZero?' HAC 区间包含 0，经典区间不包含。':'经典区间包含 0，HAC 区间不包含。')+'无法稳妥判断方向。':
      label+' · Only the '+(a.includesZero?'HAC':'classical')+' interval includes zero. Treat the direction as uncertain.'
    return {row,label,lag,points,methodWarning}
  })
  const restricted=study.inference!.common
  const differs=!restricted&&unique.some(d=>d.length>0)
  const sample=items.length===1?(zh?'当前仅显示基准，点击「比较滞后」加入对照。':'Select “Compare lags” to add a second row.'):
    differs?(zh?'两组只有 '+shared.length+' 个共同 Y 期。样本日期不同，斜率差异也可能来自选期。':
      'Shared Y dates · '+shared.length+'. Different dates may also account for differences in slopes.'):
    shared.length?(zh?'两组使用相同的 '+shared.length+' 个 Y 期，各自按滞后期取 X。':
      'Both fits use the same '+shared.length+' Y dates. X dates follow each lag.'):
      (zh?'两组没有共同 Y 期，无法比较。':'No common Y dates to compare.')
  const sameYear=items.find(item=>item.lag===0)
  const fit=sameYear && interval(sameYear.row)
  const explain=fit && sameYear.row.n>=5 && !fit.includesZero && !sameYear.methodWarning && study.frequency==='annual' &&
    study.axes.length===2 && study.axes.every(axis=>axis.startsWith('%')) &&
    study.request.x_transform==='level' && study.request.y_transform==='level'
  return <>
    <div className="estimateTools">
      <span>{sample}</span>
      <div className="methodChoice" role="group" aria-label={zh?'区间算法':'Interval method'}>
        <span>{zh?'区间算法':'Interval method'}</span>
        <button type="button" aria-pressed={method==='hac'} onClick={()=>setMethod('hac')}>HAC</button>
        <button type="button" aria-pressed={method==='classical'} onClick={()=>setMethod('classical')}>{zh?'经典':'Classical'}</button>
      </div>
    </div>
    <EstimateList study={study} economy={economy} items={items}/>
    {items.map(({points,label,lag})=>points.length>0&&<p className="estimateKey lagExample" key={lag}>
      {label} · {zh?'首组配对':'First pair'} · X {points[0].x_period} → Y {points[0].y_period}
    </p>)}
    {items.length===2&&<details className="lagDates"><summary>{zh?'两组共同的 Y 期':'Shared Y dates'} · {shared.length}</summary>
      <p>{shared.join(' · ')||(zh?'没有共同日期。':'No common dates.')}</p>
      {unique.map((dates,i)=>dates.length>0&&<p key={i}>
        {zh?'仅「'+items[i].label+'」能配对的 Y 期':'Y dates available only for '+items[i].label}
        {restricted&&(zh?'（本次已剔除）':' (excluded from these fits)')} · {dates.join(' · ')}
      </p>)}
      <p>{zh?'逐组复算请用下载区的 ':'Recompute each fit from '}<b>{method}.json</b>
        {zh?'，按样本编号核对配对行。ZIP 保留完整基准样本。':' using its sample IDs and paired rows. The ZIP keeps the full benchmark sample.'}</p>
    </details>}
    {items.some(({row})=>row.n>=3&&row.n<5)&&<p className="estimateKey">{zh?
      '不足 5 组的斜率只描述这些观测，无法据此判断关系方向。':
      'With fewer than five pairs, the slope describes these observations only. The direction remains uncertain.'}</p>}
    {explain && <p className="slopeReading">{zh?
      '按同年数据估算，'+x+'每高 1 个百分点，'+y+'平均'+(fit.slope>0?'高':'低')+'约 '+researchNumber(Math.abs(fit.slope))+' 个百分点。':
      'In the same year, a 1 percentage point higher value of '+x+' is associated with '+researchNumber(Math.abs(fit.slope))+' percentage points '+(fit.slope>0?'higher':'lower')+' '+y+' on average.'}</p>}
    {items.some(({row})=>row.n<3) && <p role="status">{zh?'试试缩短提前的时间，或扩大研究日期范围。':'Try a shorter lag or a longer study period.'}</p>}
    {items.map(item=>item.methodWarning && <p key={item.label} className="estimateCaution"><Info size={15}/>{item.methodWarning}</p>)}
    <p className="estimateKey"><span className="plotKey">{zh?'圆点表示斜率，横线表示 95% 置信区间。':'The dot shows the slope. The line shows its 95% interval. '}</span>
      {zh?'区间包含 0 时，方向不确定。提前出现也不能证明因果。':'An interval containing zero leaves the direction uncertain. Timing alone cannot establish cause.'}
      {method==='hac' && (zh?' HAC 区间是近似值。':' HAC intervals are approximate.')}</p>
  </>
}

export function LagComparison({study:d,economy,settings,apply,children}:PanelProps){
  const {zh,tr}=useLanguage()
  const {x,y,unit,timing,when}=useSeries(d)
  const base=d.request.lag_steps
  const [other,setOther]=useState(settings.other||String(base?0:1))
  const [common,setCommon]=useState(settings.other?settings.common==='1':true)
  const [bandwidth,setBandwidth]=useState(settings.bandwidth??'')
  const i=d.inference!
  const data=useMemo(()=>i.notice?null:lagSamples(d),[d,i])
  const duplicate=other!=='' && Number(other)===base
  const dirty=!!settings.other && (other!==settings.other || common!==(settings.common==='1') || bandwidth!==(settings.bandwidth??''))
  const bandwidthError=!!i.notice && i.notice.includes('bandwidth')
  const offset=Number(other)
  const compare=other && !duplicate && Number.isInteger(offset) && offset>=0 && offset<=120
  return <>
    <p className="comparisonQuestion">{zh?
      '用'+when(base)+(compare?'和'+when(offset):'')+'的 '+x+'，'+(compare?'分别':'')+'与当'+unit+'的'+y+'比较。':
      'Start with '+x+' ('+timing(base)+'). Does using a different period change its relationship with current '+y+'?'}</p>
    <form className="lagForm" onSubmit={e=>{
      e.preventDefault()
      if(!duplicate)apply({other,common:other && common?'1':'',bandwidth})
    }}>
      <div className="comparisonBar">
        <label>{zh?x+'提前':x+' lag'}<input type="number" min={0} max={120} name="other" aria-label={zh?x+'提前的期数':tr('Second lag')}
          value={other} onChange={e=>setOther(e.target.value)} placeholder={zh?'无':'Off'}/>{zh?unit:unit+(other==='1'?'':'s')}</label>
        <label className="labCheck"><input type="checkbox" name="common" aria-label={zh?undefined:tr('Common Y dates')}
          checked={common} disabled={!other} onChange={e=>setCommon(e.target.checked)}/>{zh?'只用两组都有的日期':'Use only dates shared by both samples'}</label>
        <button className="labPrimary" disabled={duplicate}>{tr("Compare lags")}</button>
      </div>
      {duplicate?<p role="alert">{zh?'与基准时间相同，请换一个数值。':'Choose a lag different from the baseline.'}</p>:
        dirty && <p role="status">{zh?'设置已修改。点击「比较滞后」更新下方结果。':'Settings changed. Select “Compare lags” to update results.'}</p>}
      <details className="lagOptions" open={bandwidthError || !!settings.bandwidth}>
        <summary>{zh?'高级设置':'Advanced settings'}{bandwidth?' · HAC '+bandwidth:''}</summary>
        <label>{tr("HAC bandwidth")}<input name="bandwidth" type="number" min={0} max={1200}
          value={bandwidth} onChange={e=>setBandwidth(e.target.value)} placeholder={tr('Automatic')}/></label>
        <p>{zh?'带宽留空时自动选择，须小于每组的样本数。清空提前期可只计算基准。':'Leave bandwidth blank for automatic selection. It must be smaller than each sample size. Clear the second lag to run only the baseline.'}</p>
      </details>
    </form>
    {i.notice?<p role="status">{zh?(bandwidthError?'带宽超过可用范围。清空带宽后重新比较。':'请将对照时间设为与基准不同的值。'):i.notice}</p>:!data?
      <p role="status">{zh?'滞后估计与归档配对行无法核对。请重新比较，或在下载区检查原始文件。':
        'The lag estimates could not be verified against the archived pairs. Run the comparison again or inspect the original downloads.'}</p>:<>
      <LagResults study={d} economy={economy} data={data}/>
      {i.warnings.filter(w=>!w.startsWith('The HAC Student-t')).map(w=><p key={w}>{tr(w)}</p>)}
      <details className="statDetails">
        <summary>{zh?'统计明细与残差图':'Statistics and residuals'}</summary>
        <p>{zh?'两种方法使用同一条拟合线。经典方法假设误差相互独立且方差相同，HAC 允许误差在不同时期相关、方差不同。':'Both methods use the same fitted line. Classical errors assume independence and constant variance. HAC allows serial dependence and unequal variance.'}</p>
        <p>{tr('Compare classical and Newey–West standard errors. HAC weights use calendar distance and a Bartlett kernel. These controls affect this panel only.')}</p>
        {children}
      </details>
    </>}
    {d.spans.length>0 && <button type="button" className="compareNext" onClick={()=>visitSection('study-periods')}>
      {zh?'继续看分段比较':'Compare across periods'}<ArrowDown size={15}/></button>}
  </>
}

export function PeriodComparison({study:d,economy,settings,apply,children}:PanelProps){
  const {zh,tr}=useLanguage()
  const {x,y,timing}=useSeries(d)
  const [draft,setDraft]=useState(d.spans.map(pair=>pair.map(String)))
  const bad=draft.findIndex(([a,b])=>a && b && +a>+b)
  const balanced=thirds(d.points)
  const current=d.spans.map(pair=>pair.join('-')).join(',')
  const edited=draft.map(pair=>pair.join('-')).join(',')
  const overlap=d.spans.some(([a,b],j)=>d.spans.slice(0,j).some(([c,e])=>a<=e && b>=c))
  const items=d.windows.map((row,j)=>({row,lag:d.request.lag_steps,label:row.first==null?(zh?'第 '+(j+1)+' 段无数据':'Period '+(j+1)+' has no data'):
    row.first===row.last?String(row.first):row.first+'–'+row.last}))
  const needsYears=items.some(item=>item.row.n<3)
  const last=items.at(-1), end=last && interval(last.row)
  const changed=end && end.includesZero && items.slice(0,-1).some(item=>(interval(item.row)?.slope??0)*end.slope<0)
  return <>
    <p className="comparisonQuestion">{zh?
      '分三个时段看，'+y+'与'+timing(d.request.lag_steps)+'的 '+x+' 之间的关系有变化吗？':
      'Split '+y+' by year. Does its association with '+x+' ('+timing(d.request.lag_steps)+') keep the same direction?'}</p>
    <div className="periodOptions">
      <button type="button" className="secondary" disabled={!balanced} aria-pressed={!!balanced && current===balanced}
        onClick={()=>apply({windows:balanced})}>{zh?'按样本三等分':'Split into equal samples'}</button>
      {settings.windows && <button type="button" className="secondary" onClick={()=>apply({windows:''})}>
        {zh?'恢复默认分段':'Reset periods'}</button>}
      <details className="editPeriods" open={!!d.warning && !balanced}>
        <summary>{zh?'自定义时段':'Custom periods'}<ChevronDown size={15}/></summary>
        <form onSubmit={e=>{e.preventDefault();if(bad<0)apply({windows:edited})}}>
          {draft.map((pair,j)=><fieldset key={j}>
            <legend>{zh?'第 '+(j+1)+' 段':'Period '+(j+1)}</legend>
            <div className="labYears">
              {pair.map((value,k)=><label key={k}>{tr(k?'Through':'From')}
                <input type="number" min={1800} max={2200} required aria-invalid={j===bad}
                  aria-label={tr('Window '+(j+1)+(k?' end':' start'))} name={(k?'e':'s')+j} value={value}
                  onChange={e=>setDraft(draft.map((p,index)=>index===j?p.map((v,t)=>t===k?e.target.value:v):p))}/>
              </label>)}
            </div>
          </fieldset>)}
          <button className="labPrimary" disabled={bad>=0 || current===edited}>{tr('Apply windows')}</button>
          {bad>=0 && <p role="alert">{zh?'第 '+(bad+1)+' 段的起始年不能晚于截止年。':'Period '+(bad+1)+' must start on or before its end year.'}</p>}
        </form>
      </details>
    </div>
    {!balanced && <p>{zh?'有效年份不足 9 年，无法分成各有至少 3 年的三段。请扩大研究范围。':'At least 9 observed years are needed for three groups of 3 or more. Extend the study range.'}</p>}
    {d.warning?<p role="status">{zh?'有一段的起始年晚于截止年。请重新分段或自定义年份。':d.warning}</p>:<>
      <EstimateList study={d} economy={economy} items={items} periods/>
      {overlap && <p className="estimateCaution">{zh?'时段有重叠，部分年份在多段中重复使用。':'Periods overlap. Some years are included more than once.'}</p>}
      {needsYears && balanced && <p>{zh?'有时段不足 3 年，试试按样本三等分。':'A period has fewer than 3 observations. Try equal samples.'}</p>}
      {changed && last?<p className="estimateCaution"><Info size={15}/>{zh?
        last.label+' 年有 '+last.row.n+' 组数据。斜率虽然换了方向，但区间包含 0，无法断定关系反转。':
        last.label+' has '+last.row.n+' pairs. The slope changed sign, but its interval includes zero. This does not establish a reversal.'}</p>:
        <p className="estimateKey">{zh?'先看各段有多少年数据，再看区间是否包含 0。仅凭斜率变化无法断定关系发生了改变。':
          'Check how many years each period covers and whether its interval includes zero. A change in slope alone does not establish a break.'}</p>}
      <p className="estimateKey">{zh?'这里分别估计每段的斜率和区间，未检验这些分段之间的差异。':
        'Slopes and intervals are estimated separately. These rows do not test the differences between segments.'}</p>
      <details className="statDetails">
        <summary>{zh?'分段设置与统计明细':'Period settings and statistics'}</summary>
        <p>{zh?'按基准滞后期配对，采用经典 95% 置信区间。设定范围包含首尾年份，实际覆盖取决于可用数据。':'Uses the baseline lag and classical 95% intervals. Both end years are included. Observed coverage depends on available data.'}</p>
        {children}
      </details>
    </>}
  </>
}
