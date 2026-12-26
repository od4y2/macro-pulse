// Links describe a public sample. Do not serialize arbitrary query fields, values or drafts.
const pattern=/^[a-f\d]{12}~\d{4}(?:-\d\d-\d\d)?~\d{4}(?:-\d\d-\d\d)?~\d{1,6}(?:,\d{1,6}){0,9}(?:~\d{4}-\d\d-\d\d)?$/
export function reference(params:URLSearchParams){
  const raw=params.get('mp_ref')
  return raw&&params.getAll('mp_ref').length===1&&pattern.test(raw)?raw.split('~'):null
}
export function chartLink(query:string|null,batch:string){
  if(!query)return null
  const p=new URLSearchParams(query)
  const page=p.get('page')
  if(page==='research')return query
  const pair=page==='comparison'
  const frame=document.querySelector<HTMLElement>(pair?'.cmp-result':'.lead .plot,.cmp .plot')
  const chart=frame?.querySelector<SVGSVGElement>('.cmp-chart svg')?.dataset
  const data=frame?.dataset
  if(!data||data.valid==='false')return null
  const common=pair&&data.view==='Common period'?data.period:null
  const start=common||chart?.from||data.from,end=common||chart?.to||data.to
  const n=common?data.n?.split(',').map(()=>common.length===4&&data.frequency==='monthly'?12:1).join(','):chart?.n||data.n
  const raw=[batch.slice(0,12),start,end,n,chart?.period].filter(Boolean).join('~')
  if(!pattern.test(raw))return null
  p.set('mp_ref',raw)
  return '?'+p
}

// The link describes what was seen when it was saved. It must never select
// a period in a new batch or supersede the actual validated comparison basis.
export function sampleText(ref:string[],params:URLSearchParams,zh:boolean,frequency:string|undefined,series:number){
  const [,from,to,n]=ref
  const single=from===to,counts=n.split(',')
  const period=single?from:from+' – '+to
  const bars=single&&params.get('page')==='comparison'&&params.get('opt_mode')==='"Common period"'
  if(bars&&counts.length>1&&counts.length===series){
    if(counts.every(v=>v==='1')){
      if(frequency==='annual')return zh?`选中 ${from.slice(0,4)} 年 · 每个经济体 1 个年度观测值`:
        `Selected year ${from.slice(0,4)} · 1 annual observation per economy`
      return zh?`选中 ${period} · 每个经济体 1 个观测值`:`Selected period ${period} · 1 observation per economy`
    }
    if(frequency==='monthly'&&from.length===4&&counts.every(v=>v==='12'))
      return zh?`选中 ${from} 年 · 每个经济体取 12 个月平均`:`Selected year ${from} · average of 12 months per economy`
  }
  return period+(zh?' · 各序列观测数 ':' · Observations per series ')+counts.join(' / ')
}
