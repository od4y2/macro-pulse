import { guideHref } from '../research/guideRoute.ts'
import type { Draft } from '../research/studyPlan.ts'

export type SharePlan=Extract<Draft,{topic:'shares'}>
export const shareLabels={
  u:['失业率','Unemployment','SL.UEM.TOTL.ZS'],
  p:['劳动参与率','Labour force participation rate','SL.TLF.CACT.ZS','劳动力参与率 劳参率 LFPR'],
  e:['就业人口占比','Employment-to-population ratio','SL.EMP.TOTL.SP.ZS','就业人口比率 就业人口比例 就业人口比重 就业占比 employment share'],
  check:['失业率下降时，就业人口占比一定会上升吗？','Does lower unemployment always mean a higher employment share?'],
}
export function shareLink(share:SharePlan['share'],country:string,period?:SharePlan['period']){
  return guideHref({topic:'shares',country,share,period})
}

export function shareChoices(term:string){
  const words=(s:string)=>s.normalize('NFKC').toLowerCase().replace('labour','labor').replace(/[-‐–]/g,' ').trim()
  return (['p','e'] as const).filter(k=>words(term).split(/\s+/).every(part=>words(shareLabels[k].join(' ')).includes(part)))
}

export type ShareRow={
  year:number,u?:number,p?:number,e?:number,decline?:boolean,exception?:boolean,
  issue?:string|null,vintage?:string,version?:string
}
export type Ratios={
  country:string,batch_id:string,revision:string|null,retrieved:string,share:string,method:string,
  definition:string,source:string,collected:string,rows:ShareRow[],codes:Record<string,string>
}
export const fields=['u','p','e'] as const

// WDI reports rates to 0.001 pp. With two percent inputs the product
// has at most eight decimal places. Keep the published share separate.
export function shareResidual({u,p,e}:ShareRow){
  if(u==null||p==null||e==null)return
  const implied=+(p*(1-u/100)).toFixed(8)
  return {implied,residual:+(e-implied).toFixed(8)}
}

export function matchesShares(d:Ratios,plan:SharePlan,batch:string){
  const {country,share,period}=plan
  const start=+(period?.from??1991),cutoff=+String(d?.source).slice(0,4)-1
  return d?.method==='ilo-share-v1'&&d.definition==='annual-%-ILOEST-15+-labor-force-vs-population'&&
    country===d.country&&d.share===share&&d.batch_id===batch&&
    fields.every(k=>d.codes?.[k]===shareLabels[k][2])&&Date.parse(d.source)<=Date.parse(d.collected)&&
    Array.isArray(d.rows)&&d.rows.length>0&&d.rows.at(-1)?.year===+(period?.through??Math.max(cutoff,start))&&
    d.rows.every((r,i)=>{
      if(r?.year!==start+i||fields.some(k=>r[k]!==undefined&&
        (r.year>cutoff||!Number.isFinite(r[k])||r[k]!<0||r[k]!>100)))return false
      if(share!=='check'||!i||r.issue)return (!r.issue||typeof r.issue==='string')&&r.decline===undefined&&r.exception===undefined
      const prev=d.rows[i-1]
      return Number.isFinite(Date.parse(r.vintage!))&&typeof r.version==='string'&&!!r.version&&
        [prev,r].every(v=>Math.abs(shareResidual(v)?.residual??1)<=.001501)&&
        r.decline===(r.u!<prev.u!)&&r.exception===(r.decline&&r.e!<=prev.e!)
    })
}
