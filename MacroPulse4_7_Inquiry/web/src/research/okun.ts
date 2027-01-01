import {writeAnnual,annualFields,readAnnual} from './annualQuestion.ts'
import { validYear } from './guideRoute.ts'
import type { RateEvidence } from './annualGap.ts'
import { windows } from '../shared/model.ts'

type N=number|null
type Diagnostics={
  intercept:number,slope:number,se:N,lower:N,upper:N,direction:'negative'|'positive'|'inconclusive'|null,
  loo:{min:N,max:N,flips:number[],zeros:number[],invalid:number,estimates:{year:number,slope:N}[]},
  lag:{n:number,years:number[],same:N,slope:N}
}
export type Okun={
  synthetic:boolean,country:string,batch:string,revision:string|null,retrieved:string,method:string,start:N,end:N,n:number,gaps:number[],
  rows:{year:number,g:number,u:number,previous:number,change:number,lag:N}[],
  excluded:{year:number,reasons:string[]}[],
  sources:{indicator:string,system:string,code:string,adjustments?:string[],versions:string[],publications:string[],
    observations:{year:number,vintage:string,version:string,publication:string|null}[]}[],
  status:'preview'|'missing'|'descriptive'|'estimated',reason:string|null,diagnostics:Diagnostics|null,
  formula:string,sampleId:string|null,frequency:'annual',units:{g:string,u:string,change:string}
}
export type OkunPlan={country:string,start:string,end:string}
export function okunHref(plan:OkunPlan,run=false,back=''){
  const q=new URLSearchParams({page:'research',guide:'1',country:plan.country,okun:run?'run':'preview'})
  if(plan.start||plan.end){q.set('start',plan.start);q.set('end',plan.end)}
  if(back)q.set('back',back)
  return '?'+q
}
export function comparisonHref(e:RateEvidence){
  const q=new URLSearchParams({page:'comparison',country:e.order[0],peer:e.order[1],metric:e.metric})
  if(typeof e.window==='string')q.set('range',e.window)
  else {q.set('cmp_from',e.window.from);q.set('cmp_through',e.window.through)}
  writeAnnual(q,e)
  return '?'+q
}
export function questionHref(e:RateEvidence){
  if(e.metric!=='unemployment_rate'&&e.metric!=='gdp_real_growth')return null
  return okunHref({country:e.order[0],start:e.primary.from,end:e.primary.through},false,comparisonHref(e))
}
export function validWindow({start,end}:OkunPlan){
  return !start&&!end||validYear(start)&&validYear(end)&&start<=end
}
function origin(back:string,countries:string[]){
  const p=new URLSearchParams(back)
  const a=p.get('country')??'',b=p.get('peer')??''
  const start=p.get('cmp_from')??'',end=p.get('cmp_through')??''
  return back.startsWith('?')&&p.get('page')==='comparison'&&a!==b&&countries.includes(a)&&countries.includes(b)&&
    ['gdp_real_growth','unemployment_rate'].includes(p.get('metric')??'')&&
    !!readAnnual(p)&&new Set(p.keys()).size===p.size&&[...p.keys()].every(k=>['page','country','peer','metric','range','cmp_from','cmp_through',...annualFields].includes(k))&&
    (p.has('range')?!start&&!end&&windows.some(w=>w===p.get('range')):validYear(start)&&validYear(end)&&start<=end)
}
export function readOkun(p:URLSearchParams,countries:string[]){
  const country=p.get('country')??'',mode=p.get('okun'),back=p.get('back')??''
  const plan={country,start:p.get('start')??'',end:p.get('end')??''}
  if(!countries.includes(country)||new Set(p.keys()).size!==p.size||
    [...p.keys()].some(k=>!['page','guide','country','okun','start','end','back'].includes(k))||
    (mode!=='preview'&&mode!=='run')||p.get('page')!=='research'||p.get('guide')!=='1'||
    !validWindow(plan)||(p.has('start')&&!plan.start)||(p.has('end')&&!plan.end)||back&&!origin(back,countries))return null
  return {plan,run:mode==='run',back}
}
export function okunQuery(plan:OkunPlan,run:boolean){
  const q=new URLSearchParams({country:plan.country,okun:run?'run':'preview'})
  if(plan.start){q.set('start',plan.start);q.set('end',plan.end)}
  return '/api/research?'+q
}
