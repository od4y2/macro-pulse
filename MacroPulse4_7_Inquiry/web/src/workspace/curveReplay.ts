import type { Issue, RecordItem } from '../daily/dailyModel.ts'
import { dailyHref } from '../daily/dailyModel.ts'
import type { Followup, Packet, Words } from './judgment.ts'
import { packetId } from './judgmentEvidence.ts'

type Verdict='support'|'weaken'|'unchanged'|'incomparable'
export const verdicts:Record<Verdict,Words>={
  support:['支持','Supports'],weaken:['削弱','Weakens'],unchanged:['未改变','Unchanged'],
  incomparable:['无法比较','Cannot compare'],
}

// Mixed SOFR evidence does not establish a flat observation. Keep its original
// explanation, and do not reinterpret missing evidence as "unchanged".
export function reviewVerdict(review:Followup):Verdict {
  if(review.status==='ready'&&(review.direction==='support'||review.direction==='weaken'))return review.direction
  if(review.id.startsWith('curve-')&&(review.status==='ready'||review.status==='waiting'))return 'unchanged'
  return 'incomparable'
}

const day=(v:string)=>/^\d{4}-\d\d-\d\d$/.test(v)&&Number.isFinite(Date.parse(v))&&
  new Date(v).toISOString().slice(0,10)===v
const url=(year:string)=>'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value='+year
const bp=(v:number)=>Math.round(v*100)
const precise=(v:number)=>Number.isFinite(v)&&Number.isSafeInteger(bp(v))&&Math.abs(v*100-bp(v))<1e-8

function usable(row:RecordItem,cutoff:number) {
  const first=Date.parse(String(row.first).replace(' ','T')+':00+08:00')
  return row.source==='ust'&&row.metric==='ust'&&row.id==='ust:'+row.day&&day(row.day)&&row.period===row.day&&
    !row.warning&&row.stale===false&&!row.provisional&&/^[0-9a-f]{64}$/.test(row.version??'')&&
    row.urls?.includes(url(row.day.slice(0,4)))&&Number.isFinite(first)&&first<=cutoff&&
    Date.parse(row.day)<=first&&(!row.published||(/(Z|[+-]\d\d:\d\d)$/.test(row.published)&&Date.parse(row.published)<=cutoff))&&
    !!row.values&&precise(row.values.two)&&precise(row.values.ten)&&
    bp(row.values.ten)-bp(row.values.two)===row.values.spread
}

export function curveRows(issue:Issue):RecordItem[] {
  if(issue.failed||!issue.cutoff||!/(Z|[+-]\d\d:\d\d)$/.test(issue.cutoff)||
    !/^\d{4}-\d\d-\d\d-\d{6}-[0-9a-f]{6}$/.test(issue.edition)||
    !Array.isArray(issue.entries)||!Array.isArray(issue.sources))return []
  const sources=issue.sources.filter(s=>s.key==='ust')
  if(sources.length!==1||sources[0].status!=='正常')return []
  const cutoff=Date.parse(issue.cutoff)
  if(!Number.isFinite(cutoff))return []
  const local=new Date(cutoff+8*3600000).toISOString()
  if(!issue.edition.startsWith(local.slice(0,10)+'-'+local.slice(11,19).replaceAll(':','')+'-'))return []
  const rows=issue.entries.filter(r=>r.source==='ust')
  if(rows.length!==sources[0].count||rows.some(r=>!usable(r,cutoff))||new Set(rows.map(r=>r.day)).size!==rows.length)return []
  return rows.sort((a,b)=>a.day.localeCompare(b.day))
}

const signed=(n:number)=>(n>0?'+':'')+n
export function curveReplay(issue:Issue,start:string,end:string,widen:boolean) {
  const rows=curveRows(issue)
  const a=rows.find(r=>r.day===start),b=rows.find(r=>r.day===end)
  if(!a||!b||a.day>=b.day)return null
  const long=bp(b.values.ten)-bp(a.values.ten)
  const short=bp(a.values.two)-bp(b.values.two)
  const shift=long+short
  if(shift!==b.values.spread-a.values.spread)return null
  const verdict:Verdict=shift===0?'unchanged':(shift>0)===widen?'support':'weaken'
  const claim:Words=widen?['10 年期减 2 年期利差扩大','The 10Y minus 2Y spread widened']:
    ['10 年期减 2 年期利差收窄','The 10Y minus 2Y spread narrowed']
  const result:Words=[
    '长端贡献 '+signed(long)+'，短端贡献 '+signed(short)+'，利差变动 '+signed(shift)+' 个基点。',
    'Contributions in bp · 10Y '+signed(long)+', 2Y '+signed(short)+'. Spread change '+signed(shift)+' bp.',
  ]
  const observation=(row:RecordItem):Words=>{
    const line=row.day+' · 10Y '+row.values.ten+'% · 2Y '+row.values.two+'% · '+signed(row.values.spread)+' bp'
    return [line,line]
  }
  const packet:Packet={
    schema:'mp-j1',kind:'daily',packet_id:'',state:'observed',remoteEligible:false,
    route:dailyHref(issue.edition,'entry',b.id),as_of:issue.cutoff!,
    question:[start+' → '+end+' · '+claim[0]+'？',start+' → '+end+' · '+claim[1]+'?'],
    use:['美国财政部 · 原刊历史回看，首次发布时间未核实。','US Treasury · Historical replay. First release time unverified.'],
    target:claim,metadata:{edition:issue.edition,kind:'entry',id:b.id,observed:end,version:b.version!,claim_id:widen?'widen':'narrow',
      origin0:a.id+' · '+a.version,origin1:b.id+' · '+b.version,rule_version:'curve-1'},
    facts:{E1:observation(a),E2:observation(b),K1:result,
      R1:[claim[0]+' · '+verdicts[verdict][0],claim[1]+' · '+verdicts[verdict][1]]},
    options:{judgment:{},basis:{},challenge:{},limit:{},alternative:{},check:{}},
  }
  packet.packet_id=packetId(packet)
  return {a,b,verdict,long,short,shift,packet}
}

export const isCurve=(p:Packet)=>p.kind==='daily'&&p.metadata.rule_version==='curve-1'&&
  p.metadata.id==='ust:'+p.metadata.observed

/** Check the first later paired date only. Score the explicit spread direction,
 * never a user's free text. Reissued editions with identical evidence share an ID. */
export function reviewCurve(p:Packet,latest:Issue):Followup {
  const rows=curveRows(latest)
  const end=p.metadata.observed
  const index=rows.findIndex(r=>r.day===end)
  const anchor=rows[index],next=index<0?undefined:rows[index+1]
  const event=(status:Followup['status'],detail:Words,direction:Followup['direction']='none',evidence:string[]=[]):Followup=>({
    id:'curve-'+packetId([p.packet_id,status,direction,anchor?.version,next?.version,evidence]),
    status,direction,detail,evidence,when:latest.cutoff??'',
    ...(anchor?{route:dailyHref(latest.edition,'entry',(next??anchor).id)}:{}),
  })
  if(!isCurve(p)||!anchor||!Number.isFinite(Date.parse(p.as_of))||Date.parse(p.as_of)>Date.parse(latest.cutoff!)||
    p.packet_id!==packetId({...p,packet_id:''})){
    return event('missing',['无法核实同一基准日和原刊版本。','Original date or version cannot be verified.'])
  }
  const widen=p.metadata.claim_id==='widen'
  if(!widen&&p.metadata.claim_id!=='narrow'){
    return event('manual',['无法核实原方向。','The original direction is unverified.'])
  }
  const base=end+' · 10Y '+anchor.values.ten+'% · 2Y '+anchor.values.two+'% · '+signed(anchor.values.spread)+' bp'
  if(p.metadata.version!==anchor.version||p.facts.E2?.[0]!==base){
    return event('revision',['原止日收益率或版本有变化，请核对原始依据。','Check revised anchor yields or version.'],'none',[base])
  }
  if(!next)return event('waiting',['原止日后尚无共同观测。','No paired observation after the original end date.'],'none',[base])
  const result=curveReplay(latest,end,next.day,widen)!
  return event('ready',[
    '仅核对原止日后第一个共同观测日的利差方向。'+result.packet.facts.R1[0]+'。'+result.packet.facts.K1[0],
    'First paired observation after the original end only. '+result.packet.facts.R1[1]+'. '+result.packet.facts.K1[1],
  ],result.verdict==='unchanged'?'none':result.verdict,[base,result.packet.facts.E2[0],next.version!])
}
