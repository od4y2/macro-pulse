import { dateLabel, type Filter, type Snapshot } from '../shared/model.ts'

const decimals=new Intl.NumberFormat('en-US',{maximumFractionDigits:3})
export const fmt = (n:number|null) => n==null ? '—' : n!==0 && Math.abs(n)<.001?String(+n.toPrecision(3)):decimals.format(n)
export const stamp = (p:string,f:string) => p.length===4 ? p : dateLabel(p,f)
export const toggle = (list:string[],id:string) => list.includes(id) ? list.filter(x=>x!==id) : [...list,id]
export const fields = (filter:Filter) => ({country:filter.country,metric:filter.metric,range:filter.range})

export function download(name:string, snapshot:Snapshot, rows:(string|null|number)[][]){
  const csv = rows.map((r,i)=>[...r,i?snapshot.retrieved:'retrieved_utc',i?snapshot.revision??'unpinned':'revision',i?snapshot.batch_id:'local_batch']
    .map(v=>'"'+(typeof v==='string' && /^[\t\r=+@-]/.test(v)?"'":"")+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n')
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url
  a.download=name+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
