import { annualRates, evidenceStamp } from '../shared/evidence.ts'
import type { Snapshot } from '../shared/model.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { fields, matchesShares, shareLabels, shareLink, shareResidual, type Ratios } from '../explore/laborShares.ts'
import { decade, jobLevels, matchesJobs, type JobsWindow } from '../home/jobsWindow.ts'
import { growthPlan, topicLink, topicSeries, type Topic, type TopicRow } from '../home/topicModel.ts'
import { lensQuery, storyHref } from '../home/storyRoute.ts'
import { comparisonHref } from '../research/studyLinks.ts'
import { growthInputs } from '../research/paired/growthInputs.ts'
import type { Study } from '../research/researchTypes.ts'

export type StudyProps = {snapshot:Snapshot}&(
  {topic:'jobs',country:string,year:number,end:number,follow:boolean,jobs:JobsWindow}|
  {topic:'shares',country:string,year:number,shares:Ratios}|
  {topic:Topic,iso:string,rows:TopicRow[],selected?:number,swapped?:boolean,sample?:string,alternate?:boolean})
type Input=NonNullable<TopicRow['inputs'][number]>&{version?:string,retrieved?:string}
type Row=TopicRow&{issue?:string}
export type StudyData={
  rule:'study/1',topic:StudyProps['topic'],country:string,year:number,start:number,end:number,
  follow:boolean,originalYear?:number,alternate:boolean,swapped:boolean,sample?:string,stamp:ReturnType<typeof evidenceStamp>,rows:Row[],
  supplement?:Pick<Ratios,'definition'|'source'|'collected'>
}
const u=annualRates.unemployment_rate[0],y=annualRates.youth_unemployment_rate[0]
const g=annualRates.gdp_real_growth[0],policy='WS_CBPOL'
const pair=(year:number)=>({from:String(year-1),through:String(year)})
function point(year:number,code:string,value:number,vintage:string,version?:string,retrieved?:string,evidence_label:string|null='real'):Input{
  return {period:year+'-01-01',provider:'world_bank',code,value,vintage,version,retrieved,evidence_label,quality_grade:null,missing_reason:null}
}
export function makeStudy(p:StudyProps):StudyData|undefined{
  const {topic,snapshot}=p
  const base={rule:'study/1' as const,stamp:evidenceStamp(snapshot),follow:false,swapped:false,alternate:false}
  if(p.topic==='jobs'){
    const {jobs:j,year,country,follow}=p
    if(!matchesJobs(j,snapshot,country,year)||j.issues.length)return
    const levels=jobLevels(j,p.end)
    const rows:Row[]=decade(j,p.end).map(([year,a,b],i)=>{
      const [,a0,b0]=levels[i],[,a1,b1]=levels[i+1]
      const inputs=[a0,a1,b0,b1].map((c,k)=>typeof c==='string'?undefined:point(year-1+k%2,k<2?u:y,...c))
      return typeof a==='string'?{year,a:null,b:null,inputs,issue:a}:{year,a,b:b!,inputs}
    })
    if(!rows.length){
      const inputs=j.inputs.map((v,i)=>point(year-1+i%2,i<2?u:y,v.value,v.vintage,
        (v as {version?:string}).version??v.vintage,v.retrieval_time??undefined,v.evidence_label))
      rows.push({year,inputs,a:j.changes.headline,b:j.changes.youth})
    }
    return {...base,topic,country,year,end:p.end,start:rows[0].year,follow,rows}
  }
  if(p.topic==='shares'){
    const {country,year,shares:s}=p
    const {definition,source,collected,revision,retrieved}=s
    const two=s.rows.filter(r=>r.year===year-1||r.year===year)
    const last=two[1]
    if(retrieved!==snapshot.retrieved||revision!==snapshot.revision||!last||last.issue||
      !matchesShares(s,{topic:'shares',country,share:'check',period:{from:String(s.rows[0].year),through:String(s.rows.at(-1)!.year)}},snapshot.batch_id))return
    const rows=two.map(r=>{
      const {implied:a,residual:b}=shareResidual(r)!
      const inputs=fields.map(k=>point(r.year,s.codes[k],r[k]!,k==='u'?last.vintage!:source,k==='u'?last.version:source,k==='u'?undefined:collected))
      return {year:r.year,inputs,a,b}
    })
    return {...base,topic,country,year,start:year-1,end:year,rows,supplement:{definition,source,collected}}
  }
  const {iso:country,selected,rows,sample,alternate=false,swapped=false}=p
  const end=rows.at(-1)?.year
  if(!end||rows.some(r=>r.conflict))return
  return {...base,topic,country,year:selected??end,start:rows[0].year,end,alternate,swapped,sample,rows}
}

// A cell can appear in two adjacent differences. It must have the same
// value and release in both places, including the missing-cell case.
export function validStudy(d:StudyData){
  const {rule,topic,country,year,start,end,follow,alternate,swapped,stamp,rows,sample,supplement:s}=d
  const jobs=topic==='jobs',shares=topic==='shares',prices=topic==='prices',rates=topic==='rates'
  const text=(v:unknown)=>typeof v==='string'&&v.length>0&&v.length<=1024
  if(rule!=='study/1'||!['jobs','shares','prices','growth','rates'].includes(topic)||
    typeof country!=='string'||!/^[A-Z]{3}$/.test(country)||!text(stamp.batch)||stamp.locked!==false||
    !Number.isFinite(Date.parse(stamp.retrieved))||stamp.revision!==null&&!text(stamp.revision)||
    ![year,start,end].every(x=>Number.isInteger(x)&&x>=1801&&x<=2200)||year<start||year>end||
    d.originalYear!==undefined&&(!jobs||d.originalYear!==end)||
    ![follow,alternate,swapped].every(x=>typeof x==='boolean')||!jobs&&follow||(jobs||shares)&&alternate||
    (sample!==undefined&&(topic!=='growth'||!text(sample)||!/^[a-f0-9]{64}$/.test(sample)))||swapped&&!sample||
    !Array.isArray(rows)||!rows.length||!rows.some(r=>r.a!==null&&(prices||r.b!==null))||
    (jobs?(year<=end-10||!(rows.length===10&&start===end-9||rows.length===1&&start===year)):rows.length!==end-start+1)||
    (shares?(!s||year!==end||rows.length!==2||s.definition!=='annual-%-ILOEST-15+-labor-force-vs-population'||
      !(Date.parse(s.source)<=Date.parse(s.collected))||end>=+s.source.slice(0,4)):s!==undefined))return false
  const codes=jobs?[u,u,y,y]:shares?fields.map(k=>shareLabels[k][2]):prices?[annualRates.cpi_inflation[0]]:
    rates?[policy,policy,g,g]:alternate?[g,u]:[g,u,u]
  const offsets=jobs?[-1,0,-1,0]:rates?[-1,0,+alternate,1+ +alternate]:shares||alternate?[]:[0,-1,0]
  const seen=new Map<string,string>()
  let index:number|null=100
  return rows.every(({year:t,a,b,inputs,issue,conflict},i)=>{
    if(t!==start+i||conflict||!Array.isArray(inputs)||inputs.length!==codes.length||
      !inputs.every((p:Input|undefined,j)=>{
        const code=codes[j],month=code===policy
        const period=t+(offsets[j]??0)+(month?'-12-01':'-01-01')
        const key=period+code,value=JSON.stringify(p?[p.value,p.vintage,p.version,p.retrieved,p.evidence_label]:null)
        if(seen.has(key)&&seen.get(key)!==value)return false
        seen.set(key,value)
        return p==null?!shares:p.code===code&&p.provider===(month?'bis':'world_bank')&&p.period===period&&
          Number.isFinite(p.value)&&(!code.startsWith('SL.')||p.value>=0&&p.value<=100)&&
          text(p.vintage)&&/^\d{4}-\d\d-\d\d$/.test(p.vintage!)&&Number.isFinite(Date.parse(p.vintage!))&&
          (!(jobs||shares)||text(p.version))&&(!shares||!j||p.vintage===s!.source&&p.version===s!.source&&p.retrieved===s!.collected)&&
          (!jobs||!p.retrieved||Date.parse(p.retrieved)<=Date.parse(stamp.retrieved))
      }))return false
    if(jobs){
      const admitted=inputs.every((v:Input|undefined)=>!!v&&v.vintage===inputs[0]!.vintage&&v.version===(inputs[0] as Input).version)
      if(!admitted)return text(issue)&&t!==year&&a===null&&b===null
    }
    if(issue!==undefined)return false
    const [x,z,h]=inputs.map(v=>v?.value??null)
    if(prices){
      index=index===null||x===null?null:index*(1+x/100)
      return x===a&&index===b
    }
    if(shares){
      const values=shareResidual({year:t,u:x!,p:z!,e:h!})
      const same=(p:Input,q:Input)=>p.vintage===q.vintage&&p.version===q.version
      return same(inputs[0]!,rows[0].inputs[0]!)&&!!values&&values.implied===a&&values.residual===b&&Math.abs(b)<=.001501
    }
    const diff=(j:number)=>{
      const l=inputs[j],r=inputs[j+1]
      return !l||!r?null:l.vintage===r.vintage?deltaValue(r.value,l.value):NaN
    }
    return (jobs||rates?diff(0):x)===a&&(jobs||rates?diff(2):alternate?z:diff(1))===b
  })
}
function plan(d:StudyData){return growthPlan(d.start,d.end,d.alternate,d.swapped)}
export function studyHref(d:StudyData){
  const {country,topic,year,end,follow}=d
  if(topic==='jobs')return follow&&end===year?'?story=jobs&country='+country:storyHref(country,year)+lensQuery(end>year?end:0,follow)
  if(topic==='shares')return shareLink('check',country,pair(year))
  return d.sample?comparisonHref(country,plan(d)):topicLink(topic,country,year,end,d.alternate)
}
export function studyPath(d:StudyData,s:Snapshot){
  const {country,topic,year}=d
  if(topic==='jobs'||topic==='shares')return '/api/labor?'+new URLSearchParams(topic==='jobs'?
    {country,year:String(year)}:{country,share:'check',...pair(year)})
  if(topic==='rates'&&!s.economies.find(e=>e.iso===country)?.cards.some(c=>c.indicator_id==='policy_rate_international'&&c.points.length))
    return '/api/overview?metric=policy_rate_international'
  if(d.sample)return '/api/research?'+new URLSearchParams({...plan(d),country})
}
export function freshStudy(d:StudyData,snapshot:Snapshot,wire?:unknown){
  const {topic,country,year,start,end,alternate,follow}=d
  if(topic==='jobs'){
    const current=makeStudy({topic,country,year,end,follow,snapshot,jobs:wire as JobsWindow})
    if(current)current.originalYear=d.originalYear
    if(current&&d.rows.length===1){
      current.rows=current.rows.filter(r=>r.year===year)
      current.start=year
    }
    return current
  }
  if(topic==='shares'){
    const shares=wire as Ratios
    if(matchesShares(shares,{topic,country,share:'check',period:pair(year)},snapshot.batch_id))
      return makeStudy({topic,country,year,snapshot,shares})
    return
  }
  if(d.sample){
    const p=growthInputs(wire as Study,snapshot)
    if(p&&p.sample)return makeStudy({...p,selected:year})
    return
  }
  const catalog=(wire as Snapshot|undefined)??snapshot
  if(catalog.cached||catalog.warning||catalog.batch_id!==snapshot.batch_id||catalog.revision!==snapshot.revision||catalog.retrieved!==snapshot.retrieved)return
  const e=catalog.economies.find(c=>c.iso===country)
  if(e)return makeStudy({topic,iso:country,selected:year,snapshot,alternate,rows:topicSeries(e,topic,end,start,alternate)})
}
