import { annualRates } from '../shared/evidence.ts'
import type { Economy, Point, Snapshot } from '../shared/model.ts'
import { lensQuery, studyInput, storyHref } from './storyRoute.ts'

export type Mode='pair'|'gap'
export type CrossCell={year:number,code:string,value:number|null,vintage:string|null,issue:string}
export type CrossRow={iso:string,cells:CrossCell[],du:number|null,dy:number|null,dg:number|null,match:boolean|null}
export type Cross=Pick<Snapshot,'batch_id'|'revision'|'retrieved'>&{
  country:string,year:number,mode:Mode,version:1,rows:CrossRow[],hits:string[]|null,n:number
}
export const crossIssues=['','missing','conflict','source','vintage','batch']
const rates=['unemployment_rate','youth_unemployment_rate'] as const
const batchKey=/^[0-9a-f]{64}$/
const digits=(v:number)=>String(v).split('e')

// Align all four decimal inputs before subtraction. Rounding dU and dY
// independently can discard the very last decimal in dY − dU.
function changes(cells:CrossCell[]){
  const parts=cells.map(c=>{
    const [m,e]=digits(c.value!)
    return [BigInt(m.replace('.','')),(m.split('.')[1]?.length??0)-Number(e??0)] as const
  })
  const places=Math.max(...parts.map(p=>p[1]))
  const [u,U,y,Y]=parts.map(([v,k])=>v*10n**BigInt(places-k))
  const num=(v:bigint)=>Number(v+'e'+-places)
  return {du:num(U-u),dy:num(Y-y),dg:num((Y-U)-(y-u))}
}

export function replayCross(rows:CrossRow[],country:string,year:number,mode:Mode){
  const clean=rows.map(({iso,cells})=>{
    const ok=cells.length===4&&cells.every((c,i)=>c.year===year-1+i%2&&!c.issue&&c.value!==null)
    return {iso,cells,...ok?changes(cells):{du:null,dy:null,dg:null},match:null as boolean|null}
  })
  const pattern=(r:CrossRow)=>mode==='gap'?Math.sign(r.dg!):Math.sign(r.du!)*3+Math.sign(r.dy!)
  const ref=clean.find(r=>r.iso===country)
  const group=(r:CrossRow)=>r===ref?0:r.match?1:r.du===null?3:2
  const ready=ref&&ref.du!==null
  if(ready)for(const r of clean)if(r.du!==null)r.match=pattern(r)===pattern(ref)
  clean.sort((a,b)=>group(a)-group(b)||a.iso.localeCompare(b.iso))
  return {rows:clean,n:clean.filter(r=>r.du!==null).length,hits:ready?clean.filter(r=>r.match).map(r=>r.iso):null}
}

// dataset.Batch groups admitted observations by economy and indicator in
// one immutable snapshot. Check any explicit identity on a nested row too.
type Stamp={batch_id?:string,country_iso3?:string,frequency?:string,unit?:string,indicator_id?:string,version?:string,admitted?:boolean}
function cellsFor(s:Snapshot,e:Economy|undefined,year:number){
  return rates.flatMap(metric=>{
    const cards=e?.cards?.filter(c=>c.indicator_id===metric)??[]
    const card=cards[0],v=card?.latest,code=annualRates[metric][0]
    const points=card?.points
    const cells=[year-1,year].map(t=>{
      const rows=points?.filter(p=>p.period?.startsWith(t+'-'))??[]
      const p:(Point&Stamp)|undefined=rows[0]
      const input:CrossCell={year:t,code,value:null,vintage:null,issue:''}
      const fail=(issue:string)=>({...input,issue})
      if(cards.length>1||rows.length>1)return fail('conflict')
      if(!p)return fail('missing')
      const tags=[e,card,v,p].filter(Boolean) as Stamp[]
      if(tags.some(x=>x.batch_id!==undefined&&x.batch_id!==s.batch_id))return fail('batch')
      if(tags.some(x=>x.country_iso3!==undefined&&x.country_iso3!==e?.iso||x.indicator_id!==undefined&&x.indicator_id!==metric||
        x.frequency!==undefined&&x.frequency!=='annual'||x.unit!==undefined&&x.unit!=='percent'||x.admitted===false)||
        p.period!==t+'-01-01'||p.provider!=='world_bank'||p.code!==code||p.evidence_label!=='real')return fail('source')
      if(p.vintage&&/^\d{4}-\d\d-\d\d$/.test(p.vintage)&&Date.parse(p.vintage)<=Date.parse(s.retrieved)&&
        new Date(p.vintage).toISOString().startsWith(p.vintage))input.vintage=p.vintage
      if(p.value===null)return fail('missing')
      if(!v||v.frequency!=='annual'||v.unit!=='percent'||v.source?.system!=='world_bank'||v.source.code!==code||
        !Number.isFinite(p.value)||p.value<0||p.value>100||p.missing_reason)return fail('source')
      if(!input.vintage||p.version!==undefined&&p.version!==input.vintage)return fail('vintage')
      if(p.period===v.period&&(p.value!==v.value||p.vintage!==v.vintage))return fail('conflict')
      return {...input,value:p.value}
    })
    if(cells.every(c=>!c.issue)&&cells[0].vintage!==cells[1].vintage)for(const c of cells)c.issue='vintage'
    return cells
  })
}

export function cross(s:Snapshot,country:string,year:number,mode:Mode,members?:string[]):Cross|null{
  const {batch_id,revision,retrieved,economies}=s
  if(!batchKey.test(batch_id)||!Number.isFinite(Date.parse(retrieved))||!Array.isArray(economies)||!economies.length||
    !Number.isInteger(year)||year<1801||year>2200||!['pair','gap'].includes(mode))return null
  const map=new Map(economies.map(e=>[e.iso,e]))
  const ids=members??[...map.keys()]
  if(map.size!==economies.length||!ids.includes(country)||!ids.every(k=>/^[A-Z]{3}$/.test(k))||new Set(ids).size!==ids.length)return null
  const rows=ids.map(iso=>({iso,cells:cellsFor(s,map.get(iso),year),du:null,dy:null,dg:null,match:null}))
  return {version:1,batch_id,revision,retrieved,country,year,mode,...replayCross(rows,country,year,mode)}
}

export function nearestCross(s:Snapshot,iso:string,year:number){
  const e=s.economies.find(c=>c.iso===iso)
  const years=e?.cards.find(c=>c.indicator_id===rates[0])?.points.map(p=>+p.period.slice(0,4))??[]
  return years.sort((a,b)=>Math.abs(a-year)-Math.abs(b-year)||a-b)
    .find(y=>y!==year&&y>=1801&&y<=2200&&cellsFor(s,e,y).every(c=>!c.issue))
}

export function crossHref(country:string,year:number,mode:Mode='pair',target='',lens='',batch=''){
  const {anchor,resume}=studyInput(new URLSearchParams(storyHref(country,year)+lens),[{iso:country}])
  return storyHref(country,year)+lensQuery(anchor,resume)+'&match='+mode+'&xv=1'+
    (/^[A-Z]{3}$/.test(target)?'&target='+target:'')+(batchKey.test(batch)?'&xb='+batch:'')
}

export function crossInput(s:Snapshot,q:URLSearchParams){
  const {country,year,path,anchor,resume}=studyInput(q,s.economies)
  const mode=q.get('match'),target=q.get('target')??'',pin=q.get('xb')
  if(!path||!q.has('country')||!year||q.get('story')!=='jobs'||q.get('xv')!=='1'||
    mode!=='pair'&&mode!=='gap'||q.has('target')&&!s.economies.some(c=>c.iso===target)||
    pin!==null&&!batchKey.test(pin)||q.has('jobEnd')&&!anchor||q.has('jobFollow')&&!resume||
    [...q.keys()].some(k=>!['story','country','year','jobEnd','jobFollow','match','xv','target','xb'].includes(k)||q.getAll(k).length!==1))return null
  return {country,year,mode:mode as Mode,target,pin,lens:lensQuery(anchor,resume)}
}
