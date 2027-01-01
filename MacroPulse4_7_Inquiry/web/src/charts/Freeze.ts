import {annualHeadline} from '../comparison/annualHeadline.ts'
import {auditRows,originalSummary,type AnnualAudit,type RateEvidence} from '../research/annualGap.ts'
import {executiveSummary} from '../comparison/executiveSummary.ts'
import { bilingual } from '../shared/bilingual.ts'
import type { Matrix, Mode } from '../comparison/comparisonTypes.ts'
import { metrics, type Metric, type Snapshot } from '../shared/model.ts'

type Selection={
  fact?:AnnualAudit|RateEvidence,d:Matrix,view:Mode,metric:Metric,window:string,from?:string,to?:string,cursor:string,highlight:string
}
type Row=(string|number|null)[]

export function chartRows({fact,d,view,metric,window,from,to,cursor,highlight}:Selection):Row[]{
  const indexed=view==='Indexed'
  const common=view==='Common period'
  const mean=common&&d.frequency==='monthly'&&d.bars[0].period.length===4
  const rows:Row[]=[['economy','period','value','unit','vintage','metric','view','base',
    'window','source_frequency','aggregation','sample_n','cursor','highlight','source','evidence','quality',
    'state','missing_reason','raw','raw_unit','base_value']]
  const baseIndex=d.periods.indexOf(d.base??'')
  d.countries.forEach((iso,i)=>{
    const series=d.cells[i]
    if(common){
      const b=d.bars[i]
      const inputs=series.filter((_,j)=>mean?d.periods[j].startsWith(b.period+'-'):d.periods[j]===b.period)
      const sources=[...new Set(inputs.map(c=>c.source).filter(Boolean))].join(' | ')
      rows.push([iso,b.period,b.value,d.raw_unit,b.vintage,metric,view,null,window,d.frequency,
        mean?'annual_mean_12_months':'none',inputs.length,null,null,sources,b.evidence_label,b.quality_grade,
        mean?'derived':'observed',null,mean?null:b.value,d.raw_unit,null])
      return
    }
    const visible=(j:number)=>(!from||d.periods[j]>=from)&&(!to||d.periods[j]<=to)
    const count=series.filter((c,j)=>visible(j)&&c.value!=null).length
    series.forEach((c,j)=>visible(j)&&rows.push([iso,d.periods[j],indexed?c.indexed:c.value,indexed?'index':d.raw_unit,
      c.vintage,metric,view,indexed?d.base:null,window,d.frequency,'none',count,cursor,highlight,c.source,
      c.evidence_label,c.quality_grade,c.state,c.missing_reason,c.value,d.raw_unit,indexed?series[baseIndex].value:null]))
  })
  if(from&&to)rows.forEach((row,i)=>row.push(i?from:'visible_from',i?to:'visible_to'))
  return auditRows(rows,1,fact)
}

const css=`
body{font:14px/1.55 system-ui,sans-serif;overflow-wrap:anywhere;margin:4%;color:#191919;font-variant-numeric:tabular-nums}
h1{font-size:20px}h2{font-size:16px;break-after:avoid}
figure{margin:1em 0}svg{display:block;width:100%;max-height:410px;fill:#425769;font:12px sans-serif}
figcaption{display:flex;flex-wrap:wrap;gap:8px 22px}figcaption i{display:inline-block;width:26px;vertical-align:middle;margin-right:6px}
.cmp-bars>div{display:grid;grid-template-columns:22% 1fr 25%;align-items:center;gap:8px;padding:5px 0;break-inside:avoid}
.cmp-bars>div>div{position:relative;height:14px;background:#eef1f3}
.cmp-bars i,.cmp-bars b{position:absolute;height:100%}.cmp-bars i{background:#333;width:1px}
table{border-collapse:collapse;font-size:12px;width:100%}td,th{padding:5px;border-bottom:1px solid #ccc;text-align:left}
thead{background:#eee}tr{break-inside:avoid}section,figure{overflow:auto}
@media print{@page{size:landscape;margin:12mm}*{print-color-adjust:exact}body{margin:0;font-size:11px}
section,figure{overflow:visible}table{font-size:10px;table-layout:fixed}td,th{padding:3px}figure:has(svg){break-inside:avoid}}
`

type Append=(tag:string,text:string,parent?:Element)=>HTMLElement

// The appendix always lists the complete source rows, even when the figure
// is zoomed, indexed, or reduced to a common period.
function appendRawSeries(doc:Document,add:Append,d:Matrix,indexed:boolean,zh:boolean,tr:(s:string)=>string,omit?:string){
  const t=bilingual(zh)
  add('h2',t('完整原始序列','Full raw series')+' · '+tr(d.unit)+' · '+d.raw_unit)
  const table=doc.createElement('table')
  add('section','').append(table)
  const head=table.createTHead().insertRow()
  for(const label of [t('经济体','Economy'),tr('Period'),t('原值','Raw'),...(indexed?[t('指数','Index')]:[]),
    t('状态 / 缺失原因','State / missing reason'),t('来源','Source'),t('数据版本','Vintage'),t('证据 / 质量','Evidence / quality')])add('th',label,head)
  const body=table.createTBody()
  d.countries.forEach((iso,i)=>d.cells[i].forEach((c,j)=>{
    const row=body.insertRow()
    for(const v of [iso,d.periods[j],c.value,...(indexed?[c.indexed]:[]),
      [c.state,c.missing_reason,d.periods[j].slice(0,4)===omit&&t('对照剔除','Excluded by user')].filter(Boolean).join(' · '),c.source,c.vintage,
      [c.evidence_label,c.quality_grade].filter(Boolean).join(' · ')])row.insertCell().textContent=String(v??'—')
  }))
}

export function freeze(selection:Selection,chart:HTMLElement|SVGSVGElement,snapshot:Snapshot,zh:boolean,
  tr:(s:string)=>string,print:boolean){
  const t=bilingual(zh)
  const {d,view,metric,window:span,cursor,highlight}=selection
  const indexed=view==='Indexed'
  const common=view==='Common period'
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const title=['MacroPulse',tr(metrics[metric].label),metric,tr(view),span].join(' · ')
  const doc=chart.ownerDocument
  doc.title=title
  doc.documentElement.lang=t('zh-CN','en')
  const charset=doc.createElement('meta')
  charset.setAttribute('charset','utf-8')
  doc.head.prepend(charset)
  const style=doc.createElement('style')
  style.textContent=css
  doc.head.append(style)
  function add(tag:string,text:string,parent:Element=doc.body){
    const el=doc.createElement(tag)
    el.textContent=text
    parent.append(el)
    return el
  }
  add('h1',title)
  const fact=selection.fact
  if(fact){
    const names=fact.order.map(name),label=tr(metrics[metric].label)
    const s='latest' in fact?executiveSummary(fact,names,label,zh):annualHeadline(fact,names,label,zh)
    add('h2',s.title)
    if(fact.omit)add('p',t('对照样本 · 仅剔除 ','Trial · excluded ')+fact.omit+' · n = '+fact.total.n+' · '+
      t('原共同年 ','Original shared years ')+fact.sample!.join(', '))
    if('latest' in fact&&(fact.origin||fact.omit)){
      const origin=fact.origin
      const before=originalSummary(fact)
      add('p',t('原样本','Original')+' · n = '+before.n+' · '+fact.order.join(' − ')+' · '+before.a+'% − '+before.b+'% ≈ '+before.gap+' pp')
      if(origin)for(const [i,r] of origin.rows.entries())add('p',[r.year,r.a+'%',r.b+'%',...origin.references[i].vintages].join(' · '))
      add('p',t('对照','Trial')+' · n = '+fact.total.n+' · '+fact.total.a+'% − '+fact.total.b+'% ≈ '+fact.total.gap+' pp')
    }
    add('p',[s.text,s.perspective].filter(Boolean).join(' '))
    add('p',[fact.intent??'recent',fact.timeMode, fact.source,fact.rule,
      t('共同年等权，单边缺值排除','Equal weights, shared years only'),fact.rows.map(r=>r.year).join(', '),
      fact.order.join(' − ')+' = '+fact.total.gap+(fact.per100?' /100':' pp'),t('绝对差取差值的绝对值','Absolute gap = |difference|')].filter(Boolean).join(' · '))
  }
  add('p',[tr(indexed?'Index · base = 100':d.unit),tr(d.frequency),d.periods[0]+' – '+d.periods.at(-1),
    d.periods.length+' '+tr('periods'),t('窗口内观测','Window observations'),d.coverage.map(c=>c.country+' n='+c.observed).join(' / ')].join(' · '))
  add('p',[t('获取时间','Retrieved'),snapshot.retrieved,snapshot.frozen?t('冻结快照','Frozen snapshot'):snapshot.cached?t('已缓存','Cached'):'',
    t('版本','Revision'),snapshot.revision??'unpinned',t('批次','Batch'),snapshot.batch_id].filter(Boolean).join(' · '))
  if(snapshot.warning)add('p',tr(snapshot.warning))
  chart.removeAttribute('tabindex')
  if(cursor){
    chart.setAttribute('role','img')
    for(const key of ['aria-valuemin','aria-valuemax','aria-valuenow','aria-valuetext'])chart.removeAttribute(key)
  }
  if(selection.from)add('p',t('图内显示','Visible dates')+' · '+selection.from+' – '+selection.to)
  if(indexed)add('p',d.base+' = 100 · '+tr('Index = 100 × raw value / own base value'))
  if(common){
    const period=d.bars[0].period
    const mean=d.frequency==='monthly'&&period.length===4
    add('p',[tr('Common period'),period,t('每柱样本','Per bar')+' n='+(mean?12:1),
      mean?tr('Annual mean of 12 observed months per economy'):''].filter(Boolean).join(' · '))
    chart.querySelectorAll('img').forEach(el=>el.remove())
    const evidence=chart.querySelector('details')
    if(evidence)evidence.replaceWith(...evidence.querySelectorAll('p'))
    chart.querySelectorAll('strong').forEach((el,i)=>{el.textContent=String(d.bars[i].value)})
  }
  if(view==='Heatmap')add('p',tr('Darker green marks higher raw values on one shared scale. Unshaded cells have no observation in the window.'))
  const figure=add('figure','')
  figure.append(chart)
  if(cursor){
    if(chart.hasAttribute('aria-describedby')){
      add('p',t('圆点为实测值，调查空档不补值。','Dots are observations. Survey gaps are not filled.')).id='cmp-survey-note'
    }
    const legend=add('figcaption',tr('Inspect')+' '+cursor,figure)
    d.countries.forEach((iso,i)=>{
      const {width,dash,color}=d.styles[iso]
      const dashed=chart.querySelectorAll('g[data-series] > path:not(.cmp-bridge)')[i]?.getAttribute('stroke-dasharray')==='7 4'
      const c=d.cells[i][d.periods.indexOf(cursor)]
      const item=add('span',iso+' '+name(iso)+' · '+((indexed?c.indexed:c.value)??'—'),legend)
      if(highlight===iso)item.style.fontWeight='bold'
      const swatch=doc.createElement('i')
      swatch.style.borderTop=width+'px '+(dash==='dot'?'dotted':dash==='dash'||dashed?'dashed':'solid')+' '+color
      item.prepend(swatch)
    })
  }
  for(const note of d.notes)add('p',tr(note))
  appendRawSeries(doc,add,d,indexed,zh,tr,fact?.omit)
  const html='<!doctype html>'+doc.documentElement.outerHTML
  if(print){
    const frame=document.createElement('iframe')
    frame.title=title
    frame.style.cssText='position:fixed;left:-2000px;width:1040px;height:800px'
    frame.onload=()=>{frame.contentWindow?.print();setTimeout(()=>frame.remove(),60000)}
    frame.srcdoc=html
    document.body.append(frame)
  }else{
    const url=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}))
    const a=document.createElement('a')
    a.download='MacroPulse-'+metric+'.html';a.href=url;a.click()
    setTimeout(()=>URL.revokeObjectURL(url),60000)
  }
}
