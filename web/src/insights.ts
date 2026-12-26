/** Language-independent evidence stored with an applied research result. */
type CandidateWindow = {
  n:number, estimate?:number, se?:number,
  sensitivity?:{
    omitted:number[], n:number, estimate:number|null, reason:'unavailable'|'direction'|'magnitude',
  },
}
export type Candidate = {
  term:'growth'|'lag_growth'|'inflation', status:string,
  windows:CandidateWindow[],
}
export type InsightSnapshot = {
  rules:string, definition:string, country:string, start:number, end:number, batch:string,
  source:string|null, collected:string|null, facts:Record<string,number>,
  finding:'labor'|'factors', issue:string|null, focus:number|null,
  years:number[], declines:number[], exceptions:number[], unusual:number[],
  candidates:Candidate[], split:number|null,
}

const object=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
const years=(v:unknown):v is number[]=>Array.isArray(v)&&v.every(Number.isInteger)

function validRefit(w:CandidateWindow,c:Candidate,index:number,s:InsightSnapshot){
  const check=w.sensitivity
  if(check===undefined)return true // Earlier snapshots only recorded the decision.
  if(!object(check)||s.split===null||c.status!=='sensitive'||!w.estimate||
    !years(check.omitted)||!check.omitted.length)return false
  const first=index?s.split+2:s.start,last=index?s.end:s.split
  const year=check.omitted[0]
  const count=year<last&&s.years.includes(year+1)?2:1
  if(year<first||year>last||!s.years.includes(year)||check.omitted.length!==count||
    (count===2&&check.omitted[1]!==year+1)||check.n!==w.n-count||check.n<0)return false
  if(check.estimate===null)return check.reason==='unavailable'
  if(!Number.isFinite(check.estimate))return false
  if(check.estimate*w.estimate<=0)return check.reason==='direction'
  const ratio=check.estimate/w.estimate
  return check.reason==='magnitude'&&(ratio<.5||ratio>1.5)
}

export function insightSnapshot(data:unknown):InsightSnapshot|null {
  if(!object(data)||!object(data.insights))return null
  const s=data.insights
  if(s.rules!=='jobs-1'||typeof s.definition!=='string'||typeof s.country!=='string'||
    typeof s.batch!=='string'||!Number.isInteger(s.start)||!Number.isInteger(s.end)||
    (s.source!==null&&typeof s.source!=='string')||(s.collected!==null&&typeof s.collected!=='string')||
    !object(s.facts)||!Object.values(s.facts).every(Number.isFinite)||
    (s.finding!=='labor'&&s.finding!=='factors')||(s.issue!==null&&typeof s.issue!=='string')||
    !years(s.years)||!years(s.exceptions)||!years(s.declines)||!years(s.unusual)||
    (s.focus!==null&&!s.years.includes(s.focus as number))||(s.split!==null&&!Number.isInteger(s.split))||
    !Array.isArray(s.candidates)||!s.candidates.every(c=>object(c)&&typeof c.status==='string'&&
      ['growth','lag_growth','inflation'].includes(String(c.term))&&Array.isArray(c.windows)&&
      c.windows.every(w=>object(w)&&Number.isInteger(w.n)&&
        (w.estimate===undefined||(Number.isFinite(w.estimate)&&Number.isFinite(w.se))))))return null
  if((data.country!==undefined&&s.country!==data.country)||(data.batch_id!==undefined&&s.batch!==data.batch_id)||
    (data.year!==undefined&&(s.finding!=='labor'||s.end!==data.year))||
    (data.start!==undefined&&(s.finding!=='factors'||s.start!==data.start||s.end!==data.end)))return null
  const snapshot=s as InsightSnapshot
  return snapshot.candidates.every(c=>c.windows.every((w,j)=>validRefit(w,c,j,snapshot)))?snapshot:null
}

export const fmt=(n:number)=>n&&Math.abs(n)<.0005?n.toPrecision(3):String(+n.toFixed(3))
export const change=(s:InsightSnapshot,key:string,y:number)=>s.facts[key+'.'+y]-s.facts[key+'.'+(y-1)]
export function movement(n:number,zh:boolean){
  if(n===0)return zh?'持平':'held steady'
  const direction=zh?(n>0?'上升':'下降'):(n>0?'rose ':'fell ')
  return direction+fmt(Math.abs(n))+(zh?' 个百分点':' pp')
}

export function refitSummary(w:CandidateWindow,later:boolean,zh:boolean){
  const check=w.sensitivity
  if(!check||w.estimate===undefined)return ''
  const [year,next]=check.omitted
  const count='n = '+w.n+' → '+check.n
  const original='β = '+fmt(w.estimate)
  const after=check.estimate===null?'':' → '+fmt(check.estimate)
  if(zh){
    const result=check.reason==='unavailable'?'无法重新估计':
      check.reason==='direction'?(check.estimate===0?'系数降至零':'系数变号'):'系数幅度变化超过一半'
    return (later?'后段':'前段')+'首次未通过检查的是 '+year+' 年。'+
      (next?next+' 年以它为基期，两年一起剔除':'仅剔除这一年')+'后，'+result+'（'+original+after+'，'+count+'）。'
  }
  const result=check.reason==='unavailable'?'the model could not be refitted':
    check.reason==='direction'?(check.estimate===0?'the coefficient reached zero':'the coefficient changed sign'):
    'the coefficient changed in magnitude by more than half'
  return (later?'Later':'Earlier')+' window · The first failed check was for '+year+'. '+
    (next?'The following year, '+next+', uses it as a base. With both years omitted':'With only that year omitted')+
    ', '+result+' ('+original+after+', '+count+').'
}

type PaceRow={year:number,growth:number,lag_growth:number,delta:number}
type AnnualInput={country_iso3:string,indicator_id:string,period:string,value:number,
  evidence_label:string,unit:string,frequency:string}

// Use the same observations as the downloaded evidence, with no gap filling.
export function briefingPace(country:string,observations:readonly AnnualInput[]){
  const growth=new Map<number,number>(),jobs=new Map<number,number>()
  for(const r of observations){
    if(r.country_iso3!==country||r.evidence_label!=='real'||r.frequency!=='annual'||
      !/^\d{4}-01-01$/.test(r.period)||!Number.isFinite(r.value))continue
    const series=r.indicator_id==='gdp_real_growth'&&r.unit==='percent_per_year'?growth:
      r.indicator_id==='unemployment_rate'&&r.unit==='percent'?jobs:null
    if(!series)continue
    const year=Number(r.period.slice(0,4))
    if(series.has(year))return null
    series.set(year,r.value)
  }
  const rows:PaceRow[]=[],unmatched:number[]=[]
  for(const year of [...new Set([...growth.keys(),...jobs.keys()])].sort((a,b)=>a-b)){
    const g=growth.get(year),lag=growth.get(year-1),u=jobs.get(year),prior=jobs.get(year-1)
    if(g===undefined||lag===undefined||u===undefined||prior===undefined)unmatched.push(year)
    else rows.push({year,growth:g,lag_growth:lag,delta:u-prior})
  }
  const groups=growthPace(rows)
  return groups&&{...groups,unmatched}
}
// A display guard for descriptive means only. Both model fits keep all common years.
const minPaceYears=3
export function growthPace(rows:readonly PaceRow[]){
  if(!rows.length||rows.some(r=>!Number.isInteger(r.year)||![r.growth,r.lag_growth,r.delta].every(Number.isFinite)))return null
  const slower:PaceRow[]=[], steady:PaceRow[]=[], nonpositive:number[]=[]
  for(const row of rows){
    if(row.growth<=0)nonpositive.push(row.year)
    else if(row.growth<row.lag_growth)slower.push(row)
    else steady.push(row)
  }
  const compare=Math.min(slower.length,steady.length)>=minPaceYears
  const summarize=(group:PaceRow[])=>({
    years:group.map(row=>row.year),
    mean:compare?group.reduce((sum,row)=>sum+row.delta,0)/group.length:null,
  })
  return {slower:summarize(slower),steady:summarize(steady),nonpositive}
}

export function paceSummary({slower,steady}:NonNullable<ReturnType<typeof growthPace>>,zh:boolean){
  const a=slower.years.length,b=steady.years.length
  if(slower.mean===null||steady.mean===null)return zh?
    '正增长年份中，增速放缓 '+a+' 年，持平或加快 '+b+' 年。至少一组不足 '+minPaceYears+' 年，暂不比较均值。':
    'Years with positive growth · Slower '+a+' · Steady or faster '+b+'. At least one group has fewer than '+minPaceYears+' years, so means are withheld.'
  return zh?'正增长年份中，增速放缓的 '+a+' 年，失业率平均'+movement(slower.mean,true)+
    '。增速持平或加快的 '+b+' 年，失业率平均'+movement(steady.mean,true)+'。':
    'Among years of positive growth, unemployment '+movement(slower.mean,false)+' on average when growth slowed ('+a+
    ' years). It '+movement(steady.mean,false)+' on average when growth held steady or accelerated ('+b+' years).'
}

export function insightSummary(s:InsightSnapshot,zh:boolean):string {
  const y=s.focus
  if(y===null)return zh?'没有可核对的共同年份。':'No common year to check.'
  if(s.finding==='factors'){
    if(s.issue)return zh?'缺少同口径就业数据，无法检验失业率下降时就业占比是否上升。':
      'Comparable employment data are unavailable. A lower unemployment rate alone cannot establish a higher employment share.'
    if(!s.declines.length)return zh?'共同样本中没有失业率下降的年份。':'Unemployment never fell in the common sample.'
    return zh?'失业率下降的 '+s.declines.length+' 年里，就业人口占比有 '+s.exceptions.length+' 年没有上升。':
      'In '+s.exceptions.length+' of the '+s.declines.length+' years when unemployment fell, the employment share did not rise.'
  }
  const u=movement(change(s,'u',y),zh)
  if(s.issue)return zh?'失业率'+u+'。缺少可比证据，无法判断就业人口占比是否上升。':
    'Unemployment '+u+'. Comparable evidence is insufficient to assess the employment share.'
  const e=movement(change(s,'e',y),zh)
  return zh?'失业率'+u+'，就业人口占比'+e+'。':'Unemployment '+u+'. The employment share '+e+'.'
}

// An archive can preserve an older reading without all the current fields.
// Live analysis needs both endpoints and the exact applied observation years.
export function hasEvidence(s:InsightSnapshot) {
  const facts=s.facts
  const present=(key:string,y:number)=>Object.hasOwn(facts,key+'.'+y)
  const factor=s.finding==='factors'
  if(!s.years.length)return s.focus===null
  if(!s.focus||!s.issue&&(!s.source||!s.collected))return false
  const years=factor?s.years:[s.end]
  if(!factor&&(s.start!==s.end-1||s.focus!==s.end))return false
  return years.every(y=>y>=s.start&&y<=s.end&&(!factor||present('g',y))&&
    [y-1,y].every(t=>present('u',t)&&(!!s.issue||present('p',t)&&present('e',t))))
}

export function context(s:InsightSnapshot,y:number,zh:boolean) {
  if(s.issue||!hasEvidence(s))return ''
  const p=change(s,'p',y),u=change(s,'u',y),e=change(s,'e',y)
  const move=movement(p,zh)
  const intro=zh?'劳动参与率'+move:'Participation '+move
  if(p<0&&u<0)return intro+(e<=0?
    (zh?'，抵消了失业率下降对就业占比的正向影响。':', offsetting the arithmetic gain from lower unemployment.'):
    (zh?'，抵消了部分就业占比增幅。':', limiting the gain in the employment share.'))
  if(p>0&&u<0)return intro+(zh?'，与失业率下降一起推高了就业占比。':'. Both higher participation and lower unemployment lift the employment share.')
  if(p>0&&u>0)return intro+(zh?'。更多人进入劳动力市场，可能同时推高求职人数和就业人数。':
    '. Labor force entry could raise both job-seeker and employment counts.')
  if(p<0&&u>0)return intro+(zh?'，与失业率上升一起压低了就业占比。':'. Falling participation and higher unemployment both reduce the employment share.')
  return intro+(zh?'。占比变化还需对照人口变动。':'. Check population changes alongside the ratio.')
}
