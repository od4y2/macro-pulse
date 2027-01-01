import { insightVersion, readLaborArchive, type InsightArchive } from './insightHistory.ts'
import type { Pin } from '../daily/dailyModel.ts'
import { validCalendar, metrics, windows, type Filter } from '../shared/model.ts'
import { validInterval } from '../explore/exploreInterval.ts'

export type ResearchDraft = {
  question: string
  kind: 'employment' | 'regression' | 'daily'
  options: Record<string,string | number | boolean>
  route: string
  reviewRoute?: string
  source?: Pin
  analysis?: InsightArchive
  version?: Partial<Record<'configuration' | 'retrieved' | 'batch_id' | 'upstream' | 'code' | 'sample_id' | 'research_run_id' | 'report_id' | 'report_type',string>>
}
export type SavedResearch = ResearchDraft & {id:string,name:string,savedAt:string}
export type SavedFilter = Filter & {opt_interval?:string,opt_calendar?:string}
export type Reminder = {
  id:string, watch:string, watches?:string[], title:string, when:string, before:string, after:string, evidence:string[],
  href:string, kind:'idea'|'entry'|'metric', test?:{support:string,weaken:string},
}
type Alerts = {
  enabled:string[], lastChecked:string, baseline:Record<string,string>, observedAt?:Record<string,string>,
  rows:Reminder[], states:Record<string,{mode:'read'|'later'|'closed',until?:number}>,
}
export type DeskData = {
  countries:string[], pins:Pin[], indicators:SavedFilter[], research:SavedResearch[], alerts:Alerts,
}
const emptyAlerts = ():Alerts=>({enabled:[],lastChecked:'',baseline:{},rows:[],states:{}})
const backupType = 'macropulse-personal-workspace'
export const maxBackupMiB = 16
export const maxBackupBytes = maxBackupMiB * 1024 * 1024
export const maxBackupItems = 10_000
export const defaultCountries = ['USA','CHN','JPN','DEU','GBR']

const record = (value:unknown):value is Record<string,unknown>=>
  typeof value==='object' && value!==null && !Array.isArray(value)
const str = (value:unknown,limit=240):value is string=>
  typeof value==='string' && value.trim().length>0 && value.length<=limit
const iso = (value:unknown):value is string=>typeof value==='string' && /^[A-Z0-9]{3}$/.test(value)
const token = (value:string)=>/^[a-zA-Z0-9_:.+~/-]+$/.test(value)
const day = (value:unknown):value is string=>str(value,40) && /^\d{4}-\d\d-\d\dT/.test(value) && Number.isFinite(Date.parse(value))

export function pinKey(pin:Pin) {
  return JSON.stringify([pin.edition,pin.key,pin.edition && pin.key ? '' : pin.title])
}
export function pinTarget(pin:Pin) {
  const pair=/^(entry|idea)\/(.+)$/.exec(pin.key)
  if(!pair || !pin.edition || !token(pin.edition))return null
  const kind=pair[1] as 'entry'|'idea'
  return {edition:pin.edition,kind,id:pair[2],href:'?'+new URLSearchParams({
    daily:'1',edition:pin.edition,[kind==='entry'?'record':'idea']:pair[2],
  })}
}
// Keep the exact three-field key for existing watch settings and baselines.
export function metricKey({country,metric,range,opt_interval,opt_calendar}:SavedFilter){
  if(opt_calendar)return JSON.stringify([country,metric,range,opt_interval,opt_calendar])
  return JSON.stringify(opt_interval?[country,metric,range,opt_interval]:[country,metric,range])
}
export function metricHref({country,metric,range,opt_interval,opt_calendar}:SavedFilter){
  const query=new URLSearchParams({page:opt_interval?'overview':'country',country,metric,range})
  if(opt_calendar)query.set('opt_calendar',opt_calendar)
  if(opt_interval)query.set('opt_interval',opt_interval)
  return '?'+query
}
export function metricRange({range,opt_interval,opt_calendar}:SavedFilter,tr:(value:string)=>string=value=>value){
  return opt_interval?tr(range)+' · '+opt_interval.replace(',',' – '):opt_calendar??tr(range)
}
export const pinWatch = (pin:Pin)=>'pin:'+pinKey(pin)
export const metricWatch = (filter:SavedFilter)=>'metric:'+metricKey(filter)

function readPin(value:unknown, legacy=false):Pin|null {
  if(!record(value))return null
  const key=typeof value.key==='string' && value.key.length<=512 ? value.key : ''
  const edition=typeof value.edition==='string' && value.edition.length<=240 ? value.edition : ''
  const title=typeof value.title==='string' && value.title.length<=1200 ? value.title : ''
  const pin={key,edition,title}
  if(legacy)return key || edition || title ? pin : null
  return (title || key) && ['key','edition','title'].every(field=>typeof value[field]==='string' && value[field]===pin[field as keyof Pin]) ? pin : null
}
export function readSavedFilter(value:unknown):SavedFilter|null {
  if(!record(value))return null
  const {country,metric,range,opt_interval}=value
  if(!iso(country) || typeof metric!=='string' || !Object.hasOwn(metrics,metric) || !windows.includes(range as Filter['range']))return null
  const filter:SavedFilter={country,metric:metric as Filter['metric'],range:range as Filter['range']}
  if(value.opt_calendar!==undefined){
    if(!validCalendar(value.opt_calendar,filter.range))return null
    filter.opt_calendar=value.opt_calendar
  }
  if(opt_interval!==undefined){
    if(!validInterval(opt_interval,filter.range))return null
    filter.opt_interval=opt_interval
  }
  return filter
}

const studyFields=['mode','x','y','yCountry','tx','ty','lag','peers','annual','start','end','windows','bandwidth','common','other'] as const
const reportFields=['case','period','cutoff','base','lag'] as const
const optionalDefinition=['vintage','frequency','aggregation','transform','unit','method','start_year','end_year','startYear','endYear','definition','countries','economies','x_indicator','y_indicator','x_transform','y_transform','lag_steps','date_range','x_unit','y_unit','vintage_policy','annual_policy','case','scope','source_codes']
const optionFields=new Set<string>([...studyFields,...reportFields,...optionalDefinition,'country','year','edition','record','idea','linkedIdea'])

function researchRoute(value:unknown,kind:ResearchDraft['kind'],options:Record<string,unknown>,source?:Pin):value is string {
  if(!str(value,2200) || !value.startsWith('?') || /[\r\n#]/.test(value))return false
  const query=new URLSearchParams(value)
  const fields=[...query.keys()]
  if(new Set(fields).size!==fields.length || query.get('page')!=='research')return false
  if(kind==='employment')
    return fields.every(key=>['page','guide','topic','country','draftYear'].includes(key)) &&
      query.get('guide')==='1' && query.get('topic')==='labor' &&
      iso(options.country) && query.get('country')===options.country &&
      /^\d{4}$/.test(String(options.year)) && query.get('draftYear')===String(options.year)
  if(kind==='daily'){
    const entry=str(options.record,512), idea=str(options.idea,512)
    if(entry===idea || !str(options.edition) || !token(options.edition))return false
    const key=entry?'record':'idea'
    const ref=source && pinTarget(source)
    return fields.every(field=>['page','edition',key,'linkedIdea'].includes(field)) &&
      query.get('edition')===options.edition && query.get(key)===options[key] &&
      (query.get('linkedIdea')??undefined)===options.linkedIdea &&
      (!source || (ref?.edition===options.edition && ref?.id===options[key] && ref.kind===(entry?'entry':'idea')))
  }
  const mode=query.has('opt_report')?'opt_report':'opt_study'
  if(!fields.every(key=>['page','country',mode].includes(key)) ||
    !iso(options.country) || query.get('country')!==options.country)return false
  const allowed:readonly string[]=mode==='opt_report'?reportFields:studyFields
  try{
    const study:unknown=JSON.parse(query.get(mode)??'')
    if(!record(study) || (mode==='opt_report' && !str(study.case)))return false
    if('yCountry' in study&&(!iso(study.yCountry)||study.yCountry===options.country||study.mode!=='time_series'||'peers' in study))return false
    if(mode==='opt_study'&&(!['x','y','tx','ty','lag'].every(key=>str(study[key]))||
      !Object.hasOwn(metrics,String(study.x))||!Object.hasOwn(metrics,String(study.y))))return false
    return Object.entries(study).every(([key,field])=>allowed.includes(key) &&
      typeof field==='string' && field.length<180 && Object.hasOwn(options,key) && String(options[key])===field) &&
      allowed.every(key=>!Object.hasOwn(options,key) || String(options[key])===(study[key]??''))
  }catch{return false}
}

const versionKeys=['configuration','retrieved','batch_id','upstream','code','sample_id','research_run_id','report_id','report_type'] as const
export function readResearch(value:unknown):SavedResearch|null {
  if(!record(value))return null
  const {id,name,savedAt,question,kind,options,route,reviewRoute,source,version}=value
  if(!str(id,128) || !token(id) || !str(name,160) || !day(savedAt) || !str(question,1200) ||
      (kind!=='employment' && kind!=='regression' && kind!=='daily') || !record(options))return null
  if(reviewRoute!==undefined && reviewRoute!=='?page=research&review=1')return null
  const fields=Object.entries(options)
  if(fields.length>45 || fields.some(([key,field])=>!optionFields.has(key) ||
      !(['string','number','boolean'].includes(typeof field)) ||
      (typeof field==='string' && field.length>500) || (typeof field==='number' && !Number.isFinite(field))))return null
  const pin=source===undefined ? undefined : readPin(source)
  if(pin===null || !researchRoute(route,kind,options,pin) || (version!==undefined && !record(version)))return null
  const versions:NonNullable<SavedResearch['version']>={}
  if(version)for(const key of versionKeys){
    const item=version[key]
    if(item!==undefined && typeof item!=='string')return null
    if(str(item,240))versions[key]=item
  }
  const analysis=value.analysis===undefined?undefined:
    kind==='employment'?readLaborArchive(value.analysis,String(options.country),Number(options.year),versions.batch_id):null
  if(analysis===null)return null
  return {id,name,savedAt,question,kind,analysis,options:Object.fromEntries(fields) as SavedResearch['options'],route,reviewRoute,source:pin,version:versions}
}

// Labels, routes, local names and timestamps are presentation metadata. Preserve
// the order of peers and windows because some estimates use the first peer.
function researchPlanKey({kind,options}:ResearchDraft) {
  const fields=Object.keys(options).sort().flatMap(key=>{
    let value=String(options[key]).trim()
    if(!value)return []
    if(key==='source_codes')value=[...new Set(value.split('·').map(s=>s.trim()))].sort().join('·')
    if(['peers','windows','countries','economies'].includes(key))value=value.split(',').map(s=>s.trim()).join(',')
    if(['lag','lag_steps','bandwidth','year'].includes(key)&&/^-?\d+(?:\.\d+)?$/.test(value)&&Number.isFinite(+value))value=String(+value)
    return [[key,value]]
  })
  return JSON.stringify([kind,fields])
}

export function researchResultKey(study:ResearchDraft) {
  const v=study.version??{}
  // A refresh of the very same batch is not a new version.
  const strong=v.batch_id||v.sample_id||v.research_run_id||v.report_id
  const version=versionKeys.map(k=>k==='retrieved'&&strong?null:v[k]??null)
  return JSON.stringify([researchPlanKey(study),version,insightVersion(study.analysis)])
}

export function findResearch(rows:SavedResearch[],draft:ResearchDraft) {
  const key=researchResultKey(draft)
  return rows.find(row=>researchResultKey(row)===key)
}

function list<T>(value:unknown,read:(row:unknown)=>T|null):T[] {
  return Array.isArray(value) ? value.flatMap(row=>{const parsed=read(row);return parsed===null?[]:[parsed]}) : []
}
function unique<T>(items:T[],key:(item:T)=>string) {
  const byKey=new Map<string,T>()
  for(const item of items)if(!byKey.has(key(item)))byKey.set(key(item),item)
  return [...byKey.values()]
}
const identity = (item:string)=>item
const researchKey = (study:SavedResearch)=>study.id
const readCountry = (item:unknown)=>iso(item)?item:null

function readAlerts(value:unknown):Alerts {
  const result=emptyAlerts()
  if(!record(value))return result
  const strings=(values:unknown):values is string[]=>Array.isArray(values)&&values.every(v=>typeof v==='string')
  if(strings(value.enabled))result.enabled=[...new Set(value.enabled)]
  if(day(value.lastChecked))result.lastChecked=value.lastChecked
  if(record(value.baseline))for(const [id,raw] of Object.entries(value.baseline)){
    if(!id.startsWith('metric:')||typeof raw!=='string')continue
    try{
      const fields:unknown=JSON.parse(raw)
      if(strings(fields)&&fields.length===4)result.baseline[id]=raw
    }catch{ /* Re-baseline invalid entries on the next successful check. */ }
  }
  if(record(value.observedAt))for(const [id,at] of Object.entries(value.observedAt)){
    if(result.baseline[id]&&id.startsWith('metric:')&&day(at))(result.observedAt??={})[id]=at
  }
  if(record(value.states))for(const [id,item] of Object.entries(value.states)){
    if(!id.startsWith('[')||!record(item))continue
    const {mode,until}=item
    if(mode==='read'||mode==='closed')result.states[id]={mode}
    if(mode==='later'&&typeof until==='number'&&Number.isFinite(until))result.states[id]={mode,until}
  }
  result.rows=list(value.rows,(row):Reminder|null=>{
    if(!record(row)||!['id','watch','title','when','before','after','href'].every(k=>typeof row[k]==='string')||
      !strings(row.evidence)||typeof row.href!=='string'||!row.href.startsWith('?')||
      (row.watches!==undefined&&!strings(row.watches))||
      (row.kind!=='entry'&&row.kind!=='idea'&&row.kind!=='metric'))return null
    if(row.test!==undefined&&(!record(row.test)||typeof row.test.support!=='string'||typeof row.test.weaken!=='string'))return null
    return row as Reminder
  })
  return result
}

export function localDesk(value:unknown,oldCountries:unknown,oldPins:unknown):DeskData {
  const current=record(value) && value.version===1 ? value : {}
  const countries=Array.isArray(current.countries)?current.countries:oldCountries
  const pins=Array.isArray(current.pins)?current.pins:oldPins
  return {
    countries:Array.isArray(countries)?unique(list(countries,readCountry),identity):[...defaultCountries],
    pins:unique(list(pins,item=>readPin(item,true)),pinKey),
    indicators:unique(list(current.indicators,readSavedFilter),metricKey),
    research:unique(list(current.research,readResearch),researchKey),
    alerts:readAlerts(current.alerts),
  }
}

export function backupOf(data:DeskData) {
  const {countries,pins,indicators,research}=data
  checkBackupCount(countries.length+pins.length+indicators.length+research.length)
  const raw=JSON.stringify({format:backupType,version:1,countries,pins,indicators,research},null,2)
  checkBackupSize(raw)
  return raw
}
export type Backup = Omit<DeskData,'alerts'> & {unrecognized:number}

function checkBackupSize(raw:string) {
  if(new TextEncoder().encode(raw).length>maxBackupBytes)throw new Error('size')
}

function checkBackupCount(count:number) {
  if(count>maxBackupItems)throw new Error('count')
}

export function readBackup(raw:string):Backup {
  checkBackupSize(raw)
  const value:unknown=JSON.parse(raw)
  if(!record(value) || value.format!==backupType || value.version!==1)throw new Error('version')
  const {countries,pins,indicators,research}=value
  if(!Array.isArray(countries) || !Array.isArray(pins) || !Array.isArray(indicators) || !Array.isArray(research))throw new Error('shape')
  const count=countries.length+pins.length+indicators.length+research.length
  checkBackupCount(count)
  const parsed={countries:list(countries,readCountry),pins:list(pins,item=>readPin(item)),
    indicators:list(indicators,readSavedFilter),research:list(research,readResearch)}
  return {...parsed,unrecognized:count-
    parsed.countries.length-parsed.pins.length-parsed.indicators.length-parsed.research.length}
}

function comparable(value:unknown) {
  return JSON.stringify(value,(_key,field:unknown)=>record(field)?
    Object.fromEntries(Object.entries(field).sort(([a],[b])=>a.localeCompare(b))):field)
}

export function mergeBackup(current:DeskData,input:Backup) {
  const changes:{kind:'added'|'repeated'|'conflicts',label:string,item:string}[]=[]
  function merge<T>(collection:keyof Omit<DeskData,'alerts'>,before:T[],incoming:T[],key:(row:T)=>string,
    label:(row:T)=>string,version?:(row:T)=>string) {
    const rows=new Map(before.map(row=>[key(row),row]))
    const known=new Map(version?before.map(row=>[version(row),row]):[])
    for(const row of incoming){
      const ref=key(row)
      const item=JSON.stringify([collection,ref])
      if(!rows.has(ref) && version && known.has(version(row))){
        const sameName=label(known.get(version(row))!)===label(row)
        changes.push({kind:sameName?'repeated':'conflicts',label:label(row),item})
      }else if(!rows.has(ref)){
        if(version)known.set(version(row),row)
        rows.set(ref,row)
        changes.push({kind:'added',label:label(row),item})
      }else{
        const kind=comparable(rows.get(ref))===comparable(row)?'repeated':'conflicts'
        changes.push({kind,label:label(row),item})
      }
    }
    return [...rows.values()]
  }
  const data={...current,
    countries:merge('countries',current.countries,input.countries,identity,identity),
    pins:merge('pins',current.pins,input.pins,pinKey,row=>[row.title || row.key,row.edition].filter(Boolean).join(' · ')),
    indicators:merge('indicators',current.indicators,input.indicators,metricKey,row=>[row.country,metrics[row.metric].label,metricRange(row)].join(' · ')),
    research:merge('research',current.research,input.research,researchKey,row=>row.name,researchResultKey),
  }
  const counts={added:0,repeated:0,conflicts:0}
  for(const change of changes)counts[change.kind]++
  return {data,...counts,changes,unrecognized:input.unrecognized}
}

export type BackupPreview = Omit<ReturnType<typeof mergeBackup>,'data'>
