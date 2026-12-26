import { archiveEnglish } from '../shared/archiveEnglish.ts'
import { dailyHref, type DailyReview, type DailyTimeline, type Idea, type Issue, type RecordItem } from '../daily/dailyModel.ts'
import type { Choice, Followup, Labor, Packet, Words } from './judgment.ts'
import type { Snapshot } from '../shared/model.ts'
import { laborHref } from '../research/studyLinks.ts'
import { validYear } from '../research/guideRoute.ts'

// Local identity only. Daily evidence keeps the original server fingerprint too.
export function packetId(value:unknown):string {
  const text=JSON.stringify(value,(_,item)=>item && typeof item==='object' && !Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(k=>[k,item[k]])) : item)
  let hash=14695981039346656037n
  for(const byte of new TextEncoder().encode(text))hash=BigInt.asUintN(64,(hash^BigInt(byte))*1099511628211n)
  return 'mp-j1-'+hash.toString(16).padStart(16,'0')
}

function choice(zh:string,en:string,...refs:string[]):Choice {return {text:[zh,en],refs}}
function blank(kind:Packet['kind'],route:string,as_of:string,metadata:Packet['metadata']):Packet {
  return {schema:'mp-j1',packet_id:'',kind,route,as_of,metadata,state:'blocked',remoteEligible:false,
    question:['',''],target:['',''],use:['',''],facts:{},
    options:{judgment:{},basis:{},challenge:{},limit:{},alternative:{},check:{}}}
}
function finish(p:Packet,zh?:string,en?:string) {
  if(zh && en)p.blocked=[zh,en]
  p.packet_id=packetId(p)
  return p
}
function day(value?:string):value is string {
  return !!value && /^\d{4}-\d\d-\d\d$/.test(value) && Number.isFinite(Date.parse(value)) &&
    new Date(value).toISOString().slice(0,10)===value
}
function timestamp(value?:string):value is string {
  return typeof value==='string' && day(value.slice(0,10)) && /^.{10}T(?:[01]\d|2[0-3]):\d\d(:\d\d(\.\d{1,9})?)?(Z|[+-]\d\d:\d\d)$/.test(value)
    && Number.isFinite(Date.parse(value))
}
// Date.parse truncates the microsecond precision of Python edition cutoffs.
function instant(stamp:string) {
  const fraction=stamp.match(/\.(\d+)/)?.[1]??''
  return BigInt(Date.parse(stamp))*1000000n+BigInt(fraction.padEnd(9,'0').slice(3))
}
function serviceTime(raw:string) {
  // Offset-less database timestamps use UTC (analysis/publication.py).
  const stamp=raw.replace(' ','T')
  return /T\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(stamp)?stamp+'Z':stamp
}
function only<T>(values:T[]){return values.length===1 ? values[0] : undefined}
function amount(n:number){return n!==0 && Math.abs(n)<0.001 ? String(n) : n.toFixed(3)}
function signed(n:number){return (n<0?'−':n>0?'+':'')+amount(Math.abs(n))}
function movement(n:number):Words {return n>0?['上升','rose']:n<0?['下降','fell']:['不变','was unchanged']}

export function fromLabor(data:Labor,snapshot:Snapshot):Packet {
  const {country,year,batch_id,method,revision,retrieved,inputs,gaps,changes}=data
  const period=`${year-1}–${year}`, scope=country+' · '+period
  const p=blank('labor',laborHref(country,String(year),true),retrieved,{
    country,period,batch_id,method,revision:revision||'',cached:String(snapshot.cached),
  })
  p.question=['总体与青年失业率都下降了吗？','Did headline and youth unemployment both fall?']
  p.target=[scope+'，总体和青年失业率均下降。',scope+' · Both headline and youth unemployment fell.']
  p.use=['历史复算，首发值未核实。'+(!revision?'上游未锁定。':'')+(snapshot.cached?'使用旧缓存。':''),
    'Historical comparison. Initial releases unverified.'+(!revision?' Upstream unpinned.':'')+(snapshot.cached?' Cached batch.':'')]
  if(!batch_id || snapshot.batch_id!==batch_id || snapshot.revision!==revision || snapshot.retrieved!==retrieved || !timestamp(retrieved))
    return finish(p,'批次、版本或读取时间不一致，请按原配置刷新。','Batch, revision or read time mismatch. Refresh with the same settings.')
  const economy=only(snapshot.economies.filter(e=>e.iso===country))
  if(!economy || !validYear(String(year)) || method!=='labor-v1')
    return finish(p,'无法核实经济体、相邻年度或方法。','Cannot verify the economy, adjacent years or method.')
  if(data.issues?.length) {
    const reason=data.issues.map(i=>[i.indicator_id,i.period,i.reason,i.vintage].filter(Boolean).join(' · ')).join(' / ')
    return finish(p,'原始年值未通过核对。'+reason,'Annual inputs did not pass checks. '+reason)
  }
  if(inputs?.length!==4 || !day(inputs[0]?.vintage) || inputs.some(i=>i.vintage!==inputs[0].vintage))
    return finish(p,'需要同一归档版本的四个年值。','Four annual observations from one vintage are required.')
  const readDay=new Date(retrieved).toISOString().slice(0,10)
  if(inputs[0].vintage>readDay || year>Number(inputs[0].vintage.slice(0,4)))
    return finish(p,'归档版本晚于读取时间或早于观测期。','Vintage after the read date or before the observation period.')
  p.metadata.vintage=inputs[0].vintage
  const rows=[]
  for(const [metric,code] of [['unemployment_rate','SL.UEM.TOTL.ZS'],['youth_unemployment_rate','SL.UEM.1524.ZS']]){
    const card=economy.cards?.find(c=>c.indicator_id===metric)
    for(const y of [year-1,year]){
      const r=only(inputs.filter(i=>i.indicator_id===metric&&i.period===y+'-01-01'))
      if(!r || r.country_iso3!==country || r.unit!=='percent' || r.frequency!=='annual' ||
        r.source?.system!=='world_bank' || r.source.code!==code || !Number.isFinite(r.value) || r.value<0 || r.value>100 ||
        ('batch_id' in r && r.batch_id!==batch_id))
        return finish(p,`${y} · ${code} 缺值或经济体、分母来源、单位、频率、批次不符。`,
          `${y} · ${code} missing or inconsistent economy, denominator series, unit, frequency or batch.`)
      const ingested=r.retrieval_time?serviceTime(r.retrieval_time):null
      const published=r.publication?serviceTime(r.publication):null
      if((ingested && (!timestamp(ingested) || instant(ingested)>instant(retrieved))) ||
        (published && (!timestamp(published) || !ingested || instant(published)>=instant(ingested))))
        return finish(p,`${y} · ${code} 公开、入库或读取时序无法核实。`,
          `${y} · ${code} inconsistent publication, ingestion or batch read time.`)
      // Overview omits the points of unselected secondary indicators.
      if(card?.points?.length) {
        const point=only(card.points.filter(x=>x.period===r.period))
        if(!point || point.value!==r.value || point.vintage!==r.vintage || point.code!==code || point.provider!==r.source.system)
          return finish(p,'原始年值与本批快照不符。','The annual observation differs from the batch snapshot.')
      }
      rows.push(r)
      p.metadata['row'+rows.length]=[code,y,r.value,r.quality_grade,r.evidence_label].map(x=>x??'—').join(' · ')
      p.metadata['published'+rows.length]=published||''
      p.metadata['ingested'+rows.length]=ingested||''
    }
  }
  const [a,b,c,d]=rows.map(r=>r.value)
  const {headline:h,youth:y,gap:g}=changes??{}
  // Use labor-v1 outputs. Reject crossed or truncated responses before describing them.
  const consistent=(x:number,v:number)=>Number.isFinite(x)&&Math.abs(x-v)<1e-10
  if(gaps?.length!==2 || !consistent(h,b-a)|| !consistent(y,d-c) || !consistent(gaps[0],c-a) ||
    !consistent(gaps[1],d-b) || !consistent(g,y-h) || Math.sign(h)!==Math.sign(b-a) || Math.sign(y)!==Math.sign(d-c) ||
    data.direction!==(h===0||y===0?'flat':Math.sign(h)===Math.sign(y)?'same':'opposite'))
    return finish(p,'无法核实 labor-v1 的方向或差距结果。','Unverified direction or gap in the labor-v1 result.')
  p.state='observed'
  const hd=movement(h),yd=movement(y)
  const gap:Words=g>0?['扩大','widened']:g<0?['缩小','narrowed']:['不变','was unchanged']
  p.facts={
    E1:[`世界银行 ILO 模型估计，按总劳动力计算。SL.UEM.TOTL.ZS · ${amount(a)}% → ${amount(b)}%。`,
      `World Bank ILO model estimates, total labor force. SL.UEM.TOTL.ZS · ${amount(a)}% → ${amount(b)}%.`],
    E2:[`同源，按 15–24 岁劳动力计算。总体包含青年。SL.UEM.1524.ZS · ${amount(c)}% → ${amount(d)}%。`,
      `Same source, labor force aged 15–24. Youth are included in the total. SL.UEM.1524.ZS · ${amount(c)}% → ${amount(d)}%.`],
    K1:[`总体${hd[0]}（${signed(h)} 个百分点），青年${yd[0]}（${signed(y)} 个百分点）。`,
      `Headline unemployment ${hd[1]} (${signed(h)} pp). Youth unemployment ${yd[1]} (${signed(y)} pp).`],
    K2:[`青年减总体的差距${gap[0]}，${amount(gaps[0])} → ${amount(gaps[1])} 个百分点，变动 ${signed(g)} 个百分点。`,
      `The youth minus headline gap ${gap[1]}, ${amount(gaps[0])} → ${amount(gaps[1])} pp, a change of ${signed(g)} pp.`],
    G1:['四个年值不含招聘量和劳动力构成，无法判断成因或长期趋势。','Four values omit hiring and workforce composition. They cannot establish causes or lasting trends.'],
  }
  const result:Words=[`总体${hd[0]}，青年${yd[0]}。`,`Headline unemployment ${hd[1]} and youth unemployment ${yd[1]}.`]
  p.options={
    judgment:{J1:choice(...result,'K1'),J2:choice(result[0]+'青年减总体的差距'+gap[0]+'。',result[1]+' The gap '+gap[1]+'.','K1','K2')},
    basis:{B1:choice('分别核对两组的方向。','Compare each rate separately.','E1','E2','K1'),B2:choice('同时查看两率变化与差距。','Compare both changes and the gap.','K1','K2')},
    challenge:{},
    limit:{L1:choice('总体含青年，差距不能解释为青年与非青年之差。','The total includes youth, so this cannot measure a youth–adult difference.','E2'),
      L2:choice('两年四值无法确定成因。','Four values cannot establish causes.','G1')},
    alternative:{H1:choice('青年劳动力构成可能变化，尚未核实。','Youth workforce composition may have changed. This is unverified.','G1'),
      H2:choice('青年招聘需求也可能变化，尚未核实。','Hiring demand for youth may also have changed. This is unverified.','G1')},
    check:{N1:choice('对照同期青年劳动参与率和劳动力构成。','Check youth labor force participation and composition for both years.','G1'),
      N2:choice('核对同期青年招聘或新入职数据。','Check vacancies or new hires for youth in both years.','G1')},
  }
  if(y>=0 || h>=0) p.options.challenge.C1=y>=0 ?
    choice('青年失业率'+yd[0]+'，反驳两率均下降。','Youth unemployment '+yd[1]+', contradicting a fall in both rates.','E2','K1'):
    choice('总体失业率'+hd[0]+'，反驳两率均下降。','Headline unemployment '+hd[1]+', contradicting a fall in both rates.','E1','K1')
  return finish(p)
}

const title='美联储决议后，高价回购与一般交易的利差会扩大吗？'
const claim:Words=['若只是利率整体调整，利差就不应持续扩大。',
  'If rates simply adjusted across the market, the upper-tail spread should not widen persistently.']
const editionId=(s:string)=>/^\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}$/.test(s)
const sameIds=(a?:string[],b?:string[])=>!!a && !!b && a.length===b.length && a.every((v,i)=>v===b[i])
const fingerprint=(s:string)=>/^[0-9a-f]{64}$/.test(s)
const shanghaiDay=(stamp:string)=>new Date(Date.parse(stamp)+8*3600000).toISOString().slice(0,10)
// Daily runner derives the edition key and cutoff from one Shanghai timestamp.
// Reposts can advance the edition without appending a new review.
function editionAt(edition:string,cutoff?:string):cutoff is string {
  if(!editionId(edition) || !timestamp(cutoff))return false
  const local=new Date(Date.parse(cutoff)+8*3600000).toISOString()
  return edition.startsWith(local.slice(0,10)+'-'+local.slice(11,19).replaceAll(':','')+'-')
}
export function isOriginalClaim(p:Packet):boolean {
  return p.kind==='daily' && p.state==='waiting' && p.rule?.idea==='us-funding' && sameIds(p.target,claim)
}
const directions:Record<string,Followup['direction']>={'支持':'support','削弱':'weaken','证据混合':'mixed'}
const stateEn=(s:string)=>({支持:'support',削弱:'weaken',证据混合:'mixed',待验证:'pending',已过期:'expired',
  资料不足:'missing evidence',待复核:'needs review'}[s]??'unknown')
const actions:Record<Followup['direction'],Words>={
  support:['原刊复核支持原推论。','The published review supports the original claim.'],
  weaken:['原刊复核削弱原推论。','The published review weakens the original claim.'],
  mixed:['原刊复核认为证据混合。','The published review found mixed evidence.'],
  none:['尚不能核定原推论。','The original claim is still open.'],
}

// A missing publication time permits an archive-only reading. Never substitute
// the observation day, first intake or edition cutoff for the public release.
function visible(r:RecordItem,cutoff:string) {
  if(!day(r.day) || r.day>shanghaiDay(cutoff))return false
  const pub=r.published
  if(!pub)return true
  if(day(pub))return Date.parse(pub+'T00:00:00'+(r.source==='nbs'?'+08:00':'Z'))+86400000<=Date.parse(cutoff)
  return timestamp(pub)&&instant(pub)<=instant(cutoff)
}
function record(d:Issue,id:string) {
  const rows=d.entries.filter(r=>r.id===id)
  const row=rows[0]
  if(row && rows.every(r=>r===row||packetId(row)===packetId(r)))return row
}
function usable(d:Issue,r:RecordItem|undefined):r is RecordItem {
  return !!r && timestamp(d.cutoff) && visible(r,d.cutoff) && !r.warning && r.stale===false &&
    r.urls?.[0]?.startsWith('https://') && only(d.sources?.filter(s=>s.key===r.source)??[])?.status==='正常'
}
function identity(i:Idea,original:Idea) {
  return i.id===original.id && i.title===original.title && i.hypothesis===original.hypothesis &&
    i.support===original.support && i.weaken===original.weaken && i.as_of===original.as_of &&
    sameIds(i.origin,original.origin) && i.test?.day===original.test?.day && i.test?.limit===original.test?.limit
}
function funding(t:DailyTimeline) {
  if(!t.test || !t.origin || !t.evidence || !t.reviews)return false
  const {day:anchor,limit}=t.test
  if(t.id!=='us-funding'|| t.title!==title || !t.hypothesis?.endsWith('。'+claim[0]) ||
    t.rule_version!==1 || t.state!=='待验证' || t.revised || !editionId(t.edition) ||
    !day(t.as_of) || t.as_of!==t.through || !day(anchor) || anchor>t.as_of ||
    limit===undefined || !Number.isFinite(limit) || limit<0 || Object.keys(t.test).length!==2)return false
  const [policy,before,end]=t.origin
  const first=t.reviews[0]
  return t.origin.length===3 && policy.startsWith('fed:') && before.startsWith('nyfed:') &&
    end==='nyfed:'+anchor && before<end && t.origin.every(id=>t.evidence.includes(id)) &&
    t.support===`随后三个有效日，高价端利差均不超过 ${limit} 个基点（本次观察前 60 个有效日的第 90 百分位）。` &&
    t.weaken===`三天中至少两天利差高于 ${limit} 个基点，且当天 SOFR 变动不超过 2 个基点。` &&
    first?.edition===t.edition && timestamp(first.cutoff) && first.through===shanghaiDay(first.cutoff) && first.through===t.as_of && first.state==='待验证' && !first.gap &&
    first.archivedState===first.state && fingerprint(first.fingerprint)
}

// Only inspect the backend's reviewed days and published state. Never compute
// support or weakening from prices in the browser.
function reviewAt(t:DailyTimeline,cutoff:string,edition:string) {
  if(!editionAt(edition,cutoff))return
  const visibleReviews=t.reviews.filter(r=>timestamp(r.cutoff)&&instant(r.cutoff)<=instant(cutoff))
  const r=visibleReviews.at(-1)
  const position=t.editions.indexOf(edition)
  if(!r || visibleReviews[0]!==t.reviews[0] || visibleReviews.some((v,i)=>
    !editionAt(v.edition,v.cutoff) || !fingerprint(v.fingerprint) || v.through!==shanghaiDay(v.cutoff) ||
    (v.edition===edition && instant(v.cutoff)!==instant(cutoff)) ||
    (position>=0 && t.editions.indexOf(v.edition)>position) ||
    (i>0 && instant(v.cutoff)<instant(visibleReviews[i-1].cutoff))))return
  return r
}
function validated(d:Issue,t:DailyTimeline,r:DailyReview,i:Idea) {
  const scored=Object.hasOwn(directions,r.state)
  const added=(ids:string[])=>ids.filter(id=>!t.origin.includes(id))
  if(!timestamp(d.cutoff) || !t.editions.includes(d.edition) || !t.editions.includes(r.edition) ||
    r.gap || r.state!==r.archivedState || r.state!==i.state || i.through!==shanghaiDay(d.cutoff) ||
    i.revised || !identity(i,t) || !i.evidence.length || !sameIds(added(i.evidence),added(r.evidence)) ||
    (!scored && r.state!=='待验证') || r.days.length>3 || (scored && r.days.length!==3))return false
  const anchor=t.test.day!
  for(const id of new Set([...t.origin,...r.evidence])) {
    const row=record(d,id)
    if(!usable(d,row) || !visible(row,r.cutoff) || row.badge==='修订' || row.region!=='美国')return false
    if(t.origin.includes(id) && !visible(row,t.reviews[0].cutoff))return false
    if(id===t.origin[0]) {
      if(row.source!=='fed' || row.metric!=='policy')return false
    } else if(row.source!=='nyfed' || row.metric!=='sofr' || id!=='nyfed:'+row.day ||
      (row.day===anchor && row.values.threshold!==t.test.limit))return false
  }
  return validDays(d,r,anchor,scored)
}
function validDays(d:Issue,r:DailyReview,anchor:string,scored:boolean) {
  return r.days.length<=3 && r.days.every((v,n)=>{
    const row=record(d,v.id)
    return day(v.day) && v.day>(n?r.days[n-1].day:anchor) && v.day<=r.through &&
      Date.parse(v.day)-Date.parse(anchor)<=8*86400000 && ![0,6].includes(new Date(v.day).getUTCDay()) &&
      v.id==='nyfed:'+v.day && usable(d,row) && row.day===v.day && row.source==='nyfed' && row.metric==='sofr' && row.region==='美国' &&
      visible(row,r.cutoff) && Number.isFinite(v.tail) && Number.isFinite(v.change) &&
      row.values.tail===v.tail && row.values.change===v.change && (!scored || r.evidence.includes(v.id))
  })
}
function dayLines(r:DailyReview) {
  return r.days.map(v=>`${v.day} · P99 − SOFR ${v.tail} bp · ΔSOFR ${v.change} bp`)
}
function baseline(row:RecordItem) {
  const data=Object.entries(row.values).filter(([k])=>['lower','upper','change','rate','tail','threshold'].includes(k))
    .sort(([a],[b])=>a.localeCompare(b,'en')).map(([k,n])=>k+' '+n+(['lower','upper','rate'].includes(k)?'%':' bp'))
  return [row.id,row.version,...data].filter(Boolean).join(' · ')
}

export function fromDaily(d:Issue,entry:RecordItem|undefined,idea:Idea|undefined,route:string):Packet {
  const id=entry?.id??idea?.id??'', kind=entry?'entry':'idea'
  const p=blank('daily','',d.cutoff??'',{edition:d.edition,kind,id,linked_idea:entry?idea?.id??'':''})
  const params=new URLSearchParams(route), linked=params.get('linkedIdea')
  const match=entry?d.entries.filter(e=>e.id===id):d.links.filter(i=>i.id===id)
  const key=entry?'record':'idea'
  const ref=only<RecordItem|Idea>(match)
  if(!editionId(d.edition) || !id || !ref || packetId(ref)!==packetId(entry??idea) ||
    !route.startsWith('?') || params.get('page')!=='research' || params.get('edition')!==d.edition ||
    params.get(key)!==id || params.size!==(linked===null?3:4) || (linked!==null && (!entry || linked!==idea?.id)) ||
    (entry && idea && (!idea.evidence.includes(id) ||
      (linked===null && d.links.filter(i=>i.evidence.includes(id)).length!==1) ||
      packetId(only(d.links.filter(i=>i.id===idea.id)))!==packetId(idea))))
    return finish(p,'原条、期号或关联猜想无法唯一核对。','The edition, original reference or linked question is ambiguous.')
  p.route=route
  p.question=[idea?.title||ref.title,archiveEnglish(idea?.title||ref.title)??'Read the archived question in the source edition.']
  p.use=['原刊留档，只按本期截止核对。未确认公开时刻的资料仅表明原刊已收录。',
    'Archived edition at its cutoff. Inclusion alone cannot establish public release time.']
  if(!editionAt(d.edition,d.cutoff))return finish(p,'原刊期号与截止时间不符或缺少时区。','Edition and cutoff mismatch or missing time zone.')
  if(entry && usable(d,entry)){
    p.metadata.published=entry.published??''
    p.metadata.version=entry.version??''
    p.metadata.observed=entry.period||entry.day
    p.facts.X2=[entry.title+' · '+entry.id,(archiveEnglish(entry.title)??'Original entry')+' · '+entry.id]
  }
  if(!idea || idea.id!=='us-funding')return finish(p,'原条缺少可自动核对的 SOFR 原推论，仅作背景。','No verified SOFR claim for this reference. Context only.')
  const t=only(d.timelines?.filter(t=>t.id===idea.id&&t.editions?.includes(d.edition))??[])
  if(!t || !funding(t) || !identity(idea,t) || d.rule_version!==1)
    return finish(p,'无法还原首期推论、原线或规则版本。','The original claim, threshold or rule version cannot be verified.')
  const review=reviewAt(t,d.cutoff,d.edition)
  p.target=[...claim]
  if(!review || !validated(d,t,review,idea)){
    const status=review?.gap??'evidence'
    return finish(p,`原刊与程序记录待核（${status}），缺少有效来源或判据不一致。`,
      `Archive check required (${status}). Missing sources or conflicting review.`)
  }
  const anchor=t.test.day!, limit=t.test.limit!, direction=directions[review.state]??'none'
  const [,before,end]=t.origin.map((id,n)=>{
    const row=record(d,id)!
    p.metadata['origin'+n]=baseline(row)
    p.metadata['published'+n]=row.published??''
    return row
  })
  if(![before.values.rate,end.values.rate,before.values.tail,end.values.tail].every(Number.isFinite))
    return finish(p,'首期 SOFR 或利差值不全。','Missing original SOFR rates or spreads.')
  Object.assign(p.metadata,{through:idea.through,as_of:t.as_of,first_edition:t.edition,rule_version:String(t.rule_version),
    fingerprint:review.fingerprint,claim_id:packetId(t.hypothesis),cutoff:t.reviews[0].cutoff})
  const pending=direction==='none'
  p.state=pending?'waiting':'reviewed'
  const support:Words=[t.support,`All three subsequent valid days have a spread at or below ${limit} bp.`]
  const weaken:Words=[t.weaken,`On at least two days the spread exceeds ${limit} bp and |ΔSOFR| is at most 2 bp.`]
  if(pending)p.rule={edition:t.edition,idea:t.id,asOf:t.as_of!,origin:[...t.origin],day:anchor,limit,version:t.rule_version,
    fingerprint:t.reviews[0].fingerprint,support,weaken}
  const rates=`${before.day} → ${anchor} · SOFR ${before.values.rate}% → ${end.values.rate}% · P99 − SOFR ${before.values.tail} → ${end.values.tail}`
  const progress=review.days.length+'/3', lines=dayLines(review).join(' / ')
  p.facts.E1=['纽约联储同一序列。'+rates+' 个基点。','One NY Fed series. '+rates+' bp.']
  p.facts.R1=[`${anchor} 后 8 日内，原线 ${limit} 个基点。随后三个有效日均不超线才支持。至少两天超线且当日 SOFR 变动绝对值不超过 2 个基点则削弱，其余齐备为混合。`,
    `First three valid days within eight days after ${anchor}. ${support[1]} This supports the claim. ${weaken[1]} This weakens it. Other complete outcomes are mixed.`]
  p.facts.K1=[`原刊核对 ${progress}，${review.state}。${lines}`,`Published review ${progress}, ${stateEn(review.state)}. ${lines}`]
  p.facts.X1=['月度 FEDFUNDS 无法替代 SOFR 日频分布。','Monthly FEDFUNDS cannot stand in for the daily SOFR distribution.']
  p.facts.G1=['缺少抵押品供求的独立证据。','No independent evidence of collateral supply and demand.']
  const o=p.options
  o.judgment.J1=choice(...actions[direction],'R1','K1')
  o.basis.B1=choice('按原线核对后续有效日和同日变动。','Check valid days and corresponding moves against the original threshold.','R1','K1')
  if(direction==='weaken')o.challenge.C1=choice('超线和当日变动同时满足削弱条件。','Repeated breaches and small same-day moves meet the weakening criterion.','K1','R1')
  o.limit.L1=choice('首期变化无法替代后续三日，也不能证明成因。','Initial changes cannot substitute for subsequent days or establish causes.','E1','R1')
  o.limit.L2=choice('不能代入月度联邦基金利率。','Do not substitute the monthly federal funds rate.','X1')
  o.alternative.H1=choice('抵押品供求可能影响回购，尚未核实。','Collateral supply and demand could affect repo rates. This is unverified.','G1')
  o.check.N1=choice((pending?'等待并核对后续三个有效日。':'保留原线和复核结果。')+'另查同期抵押品供求。',
    (pending?'Await the full three-day check. ':'Keep the original threshold and review. ')+'Check collateral supply and demand separately.','R1','K1','G1')
  return finish(p)
}

// The caller must explicitly bind the same-direction claim. A saved version
// supplies the remaining part of the event key in the personal journal.
export function reviewDaily(packet:Packet,latest:Issue):Followup {
  const rule=packet.rule, cutoff=latest.cutoff
  const key=rule && [rule.edition,rule.idea,rule.origin,rule.asOf,rule.day,rule.limit,rule.version,rule.fingerprint]
  function event(status:Followup['status'],detail:Words,r?:DailyReview,evidence:string[]=[],
    direction:Followup['direction']='none'):Followup {
    return {id:packetId([key,status,r?.fingerprint,r?.gap,direction]),status,direction,detail,evidence,
      when:r?.cutoff??cutoff??'',...(r&&rule?{route:dailyHref(r.edition,'idea',rule.idea)}:{})}
  }
  if(!rule || !isOriginalClaim(packet) || packet.packet_id!==packetId({...packet,packet_id:''}))
    return event('manual',['原推论未绑定或证据包已变更，需手动复盘。','Unbound claim or changed packet. Review manually.'])
  if(!editionAt(latest.edition,cutoff) || !timestamp(packet.as_of) || instant(cutoff)<instant(packet.as_of))
    return event('missing',['所选期次早于原判或无法核实截止时刻。','The selected edition predates the claim or lacks a verified cutoff.'])
  const t=only(latest.timelines?.filter(t=>t.edition===rule.edition && t.id===rule.idea &&
    t.as_of===rule.asOf && sameIds(t.origin,rule.origin))??[])
  if(!t)return event('missing',['无法定位同一首期和原始依据，不能借用同名猜想。','Missing original edition or source set. A reused ID cannot replace it.'])
  if(!funding(t) || t.rule_version!==rule.version || t.test.day!==rule.day || t.test.limit!==rule.limit ||
    t.reviews[0].fingerprint!==rule.fingerprint || t.reviews[0].cutoff!==packet.metadata.cutoff ||
    packetId(t.hypothesis)!==packet.metadata.claim_id || t.support!==rule.support[0] || t.weaken!==rule.weaken[0])
    return event('manual',['首期依据、原题或原判据已变化，需手动核对。','Original evidence, claim or criteria changed. Review manually.'])
  const r=reviewAt(t,cutoff,latest.edition)
  const previous=reviewAt(t,packet.as_of,packet.metadata.edition)
  if(!r || !previous || previous.fingerprint!==packet.metadata.fingerprint ||
    !t.editions.includes(packet.metadata.edition))
    return event('missing',['无法重建原判时的可见证据。','The evidence at the original cutoff cannot be reconstructed.'])
  const current=only(latest.links.filter(i=>i.id===rule.idea))
  if(current && (current.as_of!==rule.asOf || !sameIds(current.origin,rule.origin) || current.hypothesis!==t.hypothesis || current.title!==t.title))
    return event('manual',['本期同名猜想已换题或更换依据，保留原判。','The reused ID has a different claim or source set. Keep the original judgment.'])
  const archived:Words=[`原刊「${r.archivedState||'无记录'}」，程序「${r.state}」。`,
    `Archive “${stateEn(r.archivedState)}”, program “${stateEn(r.state)}”. `]
  const changed:string[]=[]
  t.origin.forEach((id,n)=>{
    const row=record(latest,id)
    const old=packet.metadata['origin'+n]
    if(usable(latest,row) && visible(row,r.cutoff) && old && baseline(row)!==old)changed.push(old+' → '+baseline(row))
  })
  if(r.gap==='revision' || changed.length || current?.revised){
    const verified=validDays(latest,r,rule.day,false)?dayLines(r):[]
    return event('revision',[archived[0]+'依据有修订，保留原线，待人工核对。',
      archived[1]+'Revised evidence. Keep the original threshold pending review.'],r,changed.length?changed:verified)
  }
  if(r.gap==='rule' || latest.rule_version!==rule.version || current && !identity(current,t)){
    const replacement=current?.test
    const limits=day(replacement?.day) && replacement.day<=r.through && Number.isFinite(replacement.limit)?[`v${rule.version} · ${rule.day} · ${rule.limit} bp → v${latest.rule_version??'—'} · ${replacement.day} · ${replacement.limit} bp`]:[]
    return event('manual',[archived[0]+'判据变更，不能替换原线。',archived[1]+'Changed criteria cannot replace the original threshold.'],r,limits)
  }
  if(r.gap==='expired' || r.state==='已过期')
    return event('expired',[archived[0]+'已过原期限，不追加观察。',archived[1]+'The original window expired.'],r)
  if(r.gap==='source' || r.gap==='evidence' || !current)
    return event('missing',[archived[0]+'来源或证据缺失，无法核对。',archived[1]+'Sources or evidence missing.'],r)
  if(!validated(latest,t,r,current))
    return event('manual',[archived[0]+'资料、判据或已发布方向不一致。',archived[1]+'Evidence, criteria or published states conflict.'],r)
  const lines=dayLines(r)
  if(r.state==='待验证'){
    const unchanged=r.fingerprint===packet.metadata.fingerprint
    return event('waiting',[(unchanged?'尚无新增证据。':'原刊仍待验证。')+`已核对 ${lines.length}/3 个有效日。`,
      (unchanged?'No new evidence. ':'Publication pending. ')+`${lines.length}/3 valid days checked.`],r,lines)
  }
  if(r.fingerprint===packet.metadata.fingerprint || instant(r.cutoff)<=instant(packet.as_of))
    return event('manual',['不能将已有材料当作新证据。','Existing material cannot count as new evidence.'],r)
  const direction=directions[r.state]
  return event('ready',[`${actions[direction][0]}原线 ${rule.limit} 个基点。检验的是「${claim[0]}」`,
    `${actions[direction][1]} Original threshold ${rule.limit} bp. ${claim[1]}`],r,lines,direction)
}
