import { cross, crossHref, crossIssues, replayCross, type Cross } from '../home/cross.ts'
import { annualRates } from '../shared/evidence.ts'
import type { Snapshot } from '../shared/model.ts'

// A fixed comparison is independent of the ten-year lens. On review its
// original roster is still the denominator, even if today's catalogue differs.
export type CrossProof=Cross&{target:string,roster?:string[]}
const members=(d:Cross)=>d.rows.map(r=>r.iso)
const iso=(s:string)=>typeof s==='string'&&/^[A-Z]{3}$/.test(s)
const list=(v:string[])=>Array.isArray(v)&&v.length>0&&v.every(iso)&&new Set(v).size===v.length
const codes=[annualRates.unemployment_rate[0],annualRates.youth_unemployment_rate[0]]
const same=(a:unknown,b:unknown)=>JSON.stringify(a)===JSON.stringify(b)
export const crossLink=(d:CrossProof)=>crossHref(d.country,d.year,d.mode,d.target,'',d.batch_id)

export function validCross(d:CrossProof){
  const {country,year,mode,rows,hits,n,retrieved,target,roster}=d
  if(d.version!==1||!Number.isInteger(year)||year<1801||year>2200||!['pair','gap'].includes(mode)||
    typeof d.batch_id!=='string'||!/^[a-f0-9]{64}$/.test(d.batch_id)||typeof retrieved!=='string'||
    !Number.isFinite(Date.parse(retrieved))||d.revision!==null&&typeof d.revision!=='string'||
    !Array.isArray(rows)||!list(members(d))||rows[0].iso!==country||target!==''&&!members(d).includes(target)||
    roster!==undefined&&!list(roster))return false
  for(const {cells} of rows){
    if(!Array.isArray(cells)||cells.length!==4||!cells.every(({year:t,code,vintage,issue,value},i)=>
      t===year-1+i%2&&code===codes[i>>1]&&crossIssues.includes(issue)&&
      (vintage===null||typeof vintage==='string'&&/^\d{4}-\d\d-\d\d$/.test(vintage)&&Date.parse(vintage)<=Date.parse(retrieved)&&new Date(vintage).toISOString().startsWith(vintage))&&
      (value===null?!!issue:!!vintage&&Number.isFinite(value)&&value>=0&&value<=100&&(!issue||issue==='vintage'))))return false
    for(const i of [0,2]){
      const a=cells[i],b=cells[i+1]
      if(!a.issue&&!b.issue&&a.vintage!==b.vintage)return false
    }
  }
  // Rebuild signs and membership from the four archived percentages. Never
  // accept an edited total simply because its numerator is plausible.
  const expected=replayCross(rows,country,year,mode)
  return n===expected.n&&same(hits,expected.hits)&&rows.every(({iso,du,dy,dg,match},i)=>{
    const r=expected.rows[i]
    return iso===r.iso&&du===r.du&&dy===r.dy&&dg===r.dg&&match===r.match
  })
}

function roster(d:CrossProof){return d.roster??members(d).sort()}
export function compareCross(d:CrossProof,s:Snapshot){
  const ids=members(d)
  const now=cross(s,d.country,d.year,d.mode,ids)
  if(!now||s.economies.some(e=>ids.includes(e.iso)&&['unemployment_rate','youth_unemployment_rate']
    .some(id=>!e.cards.find(c=>c.indicator_id===id)?.points.length))||
    [d,now].some(x=>x.rows.some(r=>r.cells.some(c=>c.issue&&c.issue!=='missing'))))return
  const data:CrossProof={...now,target:d.target,roster:s.economies.map(e=>e.iso).sort()}
  if(!validCross(data))return
  const current={kind:'cross' as const,data}
  const revised=data.rows.filter(r=>{
    const old=d.rows.find(a=>a.iso===r.iso)!
    return r.cells.some((c,i)=>c.value!==old.cells[i].value||c.vintage!==old.cells[i].vintage)
  }).map(r=>r.iso)
  if(!same(roster(d),roster(data)))revised.push('N')
  return {kind:revised.length?'revised' as const:'unchanged' as const,revised,current}
}

export function crossTitle(d:CrossProof,zh:boolean){
  return (zh?'参照 ':'Reference ')+d.country+' · '+d.year+' · '+(d.mode==='pair'?(zh?'失业率两组方向':'Both unemployment directions'):
    zh?'失业率差值变化（青年减总体）':'Change in unemployment gap (youth − overall)')+(d.target?(zh?' · 定位 ':' · Focus ')+d.target:'')
}
function pattern(d:CrossProof,zh:boolean){
  const {du,dy,dg}=d.rows[0]
  const sign=(v:number|null)=>v===null?'—':(zh?['降','平','升']:['down','flat','up'])[Math.sign(v)+1]
  return d.mode==='pair'?sign(du)+' / '+sign(dy):sign(dg)
}
export function crossResult(d:CrossProof,zh:boolean){
  return d.hits?pattern(d,zh)+' · '+d.hits.length+'/'+d.n+' · '+d.hits.join(', '):
    zh?'参照缺值，不计算符合数':'Reference incomplete. No match count.'
}
export function crossChanges(a:CrossProof,b:CrossProof,zh:boolean){
  const lines:string[]=[],delta:string[]=[]
  const rate=(n:number|null)=>n===null?'—':n+'%'
  const groups:string[][]=[[],[],[],[]]
  for(const r of a.rows){
    const next=b.rows.find(x=>x.iso===r.iso)!
    r.cells.forEach((c,i)=>{
      const v=next.cells[i]
      if(c.value!==v.value){
        const group=i<2?(zh?'总体':'Overall'):(zh?'青年':'Youth')
        const action=c.value===null?(zh?'补齐':'added'):v.value===null?(zh?'缺失':'missing'):(zh?'修订':'revised')
        lines.push([r.iso,c.year,group,action,rate(c.value),'→',rate(v.value)].join(' '))
      }
    })
    if(r.dg!==next.dg)delta.push(r.iso+' Δ(Y−U) '+(r.dg??'—')+' → '+(next.dg??'—')+(zh?' 个百分点':' pp'))
    if((r.dg===null)!==(next.dg===null))groups[next.dg===null?1:0].push(r.iso)
    if(a.hits&&b.hits&&!!r.match!==!!next.match)groups[next.match?2:3].push(r.iso)
  }
  const old=roster(a),now=roster(b)
  groups.push(now.filter(x=>!old.includes(x)),old.filter(x=>!now.includes(x)))
  const labels=zh?['新可比','不再可比','加入','退出','清单新增','清单移除']:
    ['Now comparable','No longer comparable','Joined','Left','Listed','Delisted']
  groups.forEach((g,i)=>{if(g.length)delta.push(labels[i]+' · '+g.join(', '))})
  const versions=(d:CrossProof)=>[...new Set(d.rows.flatMap(r=>r.cells.flatMap(c=>c.vintage?[c.vintage]:[])))].sort().join(', ')
  if(versions(a)!==versions(b))delta.push((zh?'来源版本 ':'Vintages ')+versions(a)+' → '+versions(b))
  if(pattern(a,zh)!==pattern(b,zh))delta.push((zh?'参照方向 ':'Reference ')+pattern(a,zh)+' → '+pattern(b,zh))
  else if(!groups.slice(0,4).some(g=>g.length)&&a.hits&&b.hits)delta.push(zh?'参照方向与成员未变':'Reference and members unchanged')
  delta.push((zh?'按原清单复算 ':'Original roster ')+crossResult(a,zh)+' → '+crossResult(b,zh))
  return [...lines,...delta]
}
