import test from 'node:test'
import assert from 'node:assert/strict'
import { backupOf, localDesk, maxBackupBytes, maxBackupItems, mergeBackup, metricHref, metricKey, metricWatch, pinTarget, readBackup, readResearch, pinWatch } from '../src/workspace/deskModel.ts'
import { collectAlerts } from '../src/workspace/deskAlerts.ts'

const first={key:'entry/source:2026-12-17',title:'First record',edition:'2026-12-18-a'}
const second={...first,title:'Second record',edition:'2026-12-19-b'}
const idea={key:'idea/us-funding',title:'Funding hypothesis',edition:first.edition}
const empty=()=>localDesk(null,[],[])

const rolling={country:'CHN',metric:'unemployment_rate',range:'10Y'}
const custom={...rolling,opt_interval:'2018-01-01,2022-01-01'}

test('saved dates survive backup, preview and restore alongside the original rolling range',()=>{
  const later={...custom,opt_interval:'2019-01-01,2022-01-01'}
  const indicators=[rolling,custom,later]
  const original=localDesk({version:1,indicators:[...indicators,{...custom}]},[],[])
  assert.deepEqual(original.indicators,indicators)
  assert.equal(metricKey(rolling),'["CHN","unemployment_rate","10Y"]')
  assert.equal(metricWatch(rolling),'metric:["CHN","unemployment_rate","10Y"]')
  assert.equal(metricHref(rolling),'?page=country&country=CHN&metric=unemployment_rate&range=10Y')
  const backup=readBackup(backupOf(original))
  const plan=mergeBackup({...empty(),indicators:[rolling]},backup)
  assert.deepEqual([plan.added,plan.repeated,plan.unrecognized],[2,1,0])
  assert.notEqual(plan.changes[1].label,plan.changes[2].label)
  assert.deepEqual(plan.data.indicators,indicators)
  assert.equal(mergeBackup(plan.data,backup).repeated,3)
  assert.deepEqual(Object.fromEntries(new URLSearchParams(metricHref(plan.data.indicators[1]))),{page:'overview',...custom})
})

test('malformed, reversed and out-of-range dates never become a different saved indicator',()=>{
  const invalid=[null,123,[],{},'',custom.opt_interval+',more','2018-01-01,2022-01-01&panel=desk',
    '2022-01-01,2018-01-01','2018-01-01,2018-01-01','2019-02-29,2022-01-01',
    '2019-13-01,2022-01-01','2011-12-01,2022-01-01'].map(opt_interval=>({...rolling,opt_interval}))
  const file={...JSON.parse(backupOf(empty())),indicators:[...invalid,custom]}
  const parsed=readBackup(JSON.stringify(file))
  assert.equal(parsed.unrecognized,invalid.length)
  assert.deepEqual(parsed.indicators,[custom])
  assert.deepEqual(localDesk(file,[],[]).indicators,[custom])
})

test('removal and undo restore just the selected dates and watch, while alerts still use the latest vintage',async t=>{
  const key='macropulse.personal.desk.v2'
  const legacy=metricWatch(rolling),watch=metricWatch(custom)
  const initial={...empty(),indicators:[rolling],alerts:{...empty().alerts,enabled:[legacy]}}
  let raw=JSON.stringify({version:1,...initial})
  globalThis.localStorage={getItem:k=>k===key?raw:null,setItem:(k,v)=>{assert.equal(k,key);raw=v}}
  t.after(()=>{delete globalThis.localStorage})
  const {saveIndicator,removeIndicator,editDesk}=await import('../src/workspace/desk.ts?interval')
  assert.throws(()=>saveIndicator({...rolling,opt_interval:''}),/Invalid saved indicator/)
  await saveIndicator(custom)
  await saveIndicator(custom)
  assert.deepEqual(JSON.parse(raw).indicators,[rolling,custom])
  assert.deepEqual(JSON.parse(raw).alerts.enabled,[legacy])
  await editDesk(d=>({...d,alerts:{...d.alerts,enabled:[legacy,watch]}}))
  await removeIndicator(custom)
  assert.deepEqual(JSON.parse(raw).indicators,[rolling])
  assert.deepEqual(JSON.parse(raw).alerts.enabled,[legacy])
  await saveIndicator(custom,true)
  const data=JSON.parse(raw)
  assert.deepEqual(data.alerts.enabled,[legacy,watch])
  data.alerts.enabled=[watch]
  const snapshot=vintage=>({retrieved:'2026-12-20',economies:[{iso:'CHN',cards:[{indicator_id:custom.metric,
    latest:{period:'2025-01-01',vintage,source:{system:'WDI',code:'SL.UEM.TOTL.ZS'}}}]}]})
  data.alerts.baseline=collectAlerts(data,undefined,new Map(),snapshot('v1')).baseline
  const {rows}=collectAlerts(data,undefined,new Map(),snapshot('v2'))
  assert.deepEqual(rows.map(row=>[row.watch,row.after,row.href]),[[watch,'2025-01-01 · v2',metricHref(custom)]])
})

test('legacy pins keep exact edition and unknown originals, and preserve a manually cleared economy list',()=>{
  const personal=localDesk(null,[],[first,{...first,title:'Duplicate'},second,{title:'Legacy without edition',key:first.key},idea])
  assert.deepEqual(personal.countries,[])
  assert.deepEqual(personal.pins.map(row=>row.title),[first.title,second.title,'Legacy without edition',idea.title])
  assert.equal(pinTarget(personal.pins[2]),null)
  const targets=personal.pins.filter(row=>row.edition).map(row=>new URLSearchParams(pinTarget(row).href))
  assert.deepEqual(targets.map(row=>row.get('edition')),[first.edition,second.edition,first.edition])
  assert.deepEqual(targets.map(row=>row.get('record')),[first.key.slice(6),second.key.slice(6),null])
  assert.equal(targets[2].get('idea'),'us-funding')
})

test('backup preflight separates additions, repetitions, conflicts, and unrecognized items',()=>{
  const current={...empty(),countries:['USA'],pins:[first]}
  const file=JSON.parse(backupOf({...current,countries:['USA','CHN'],pins:[{...first,title:'Conflicting title'},second]}))
  file.indicators=[{country:'USA',metric:'constructor',range:'5Y'}]
  const plan=mergeBackup(current,readBackup(JSON.stringify(file)))
  assert.deepEqual([plan.added,plan.repeated,plan.conflicts,plan.unrecognized],[2,1,1,1])
  assert.deepEqual(plan.data.pins,[first,second])
  assert.deepEqual(current.pins,[first])
  const repeated=mergeBackup(plan.data,readBackup(backupOf(plan.data)))
  assert.deepEqual([repeated.added,repeated.repeated],[0,4])
  assert.throws(()=>readBackup('{"format":"macropulse-personal-workspace","version":2}'))
  assert.throws(()=>readBackup('z'.repeat(maxBackupBytes+1)),/size/)
  assert.throws(()=>readBackup('{"broken":'))
})

test('large workspace backups preserve long Unicode titles and more than 2,000 items',()=>{
  const pins=Array.from({length:2100},(_,index)=>({...first,key:'entry/'+index,title:'读'.repeat(1000)}))
  const exported=backupOf({...empty(),pins})
  assert.ok(new TextEncoder().encode(exported).length>1024*1024)
  const backup=readBackup(exported)
  assert.equal(backup.unrecognized,0)
  assert.deepEqual(mergeBackup(empty(),backup).data.pins,pins)
  const tooLarge=Array.from({length:6000},(_,index)=>({...first,key:'entry/'+index,title:'读'.repeat(1000)}))
  assert.throws(()=>backupOf({...empty(),pins:tooLarge}),/size/)
})

test('workspace export and import enforce the same total item limit',()=>{
  const pins=Array.from({length:maxBackupItems},(_,index)=>({...first,key:'entry/'+index}))
  const exported=backupOf({...empty(),pins})
  assert.equal(readBackup(exported).pins.length,maxBackupItems)
  assert.throws(()=>backupOf({...empty(),pins,countries:['USA']}),/count/)
  assert.throws(()=>readBackup(JSON.stringify({...JSON.parse(exported),countries:['USA']})),/count/)
})

test('study records only accept matching in-app review and rerun parameters',()=>{
  const fields={x:'cpi_inflation',y:'policy_rate',tx:'level',ty:'level',lag:'0'}
  const route='?'+new URLSearchParams({page:'research',country:'USA',opt_study:JSON.stringify(fields)})
  const research={id:'a',name:'My private name',question:'How have the rates moved?',savedAt:'2026-12-19T18:00:00.000Z',
    kind:'regression',options:{...fields,country:'USA',frequency:'annual'},route,reviewRoute:'?page=research&review=1',
    version:{sample_id:'sample',research_run_id:'run'}}
  assert.equal(readResearch(research)?.route,route)
  const axes={...fields,mode:'time_series',yCountry:'USA',annual:'1'}
  const dual={...research,options:{...axes,country:'CHN'},
    route:'?'+new URLSearchParams({page:'research',country:'CHN',opt_study:JSON.stringify(axes)})}
  assert.equal(readResearch(dual)?.options.yCountry,'USA')
  assert.equal(readResearch({...dual,route:dual.route.replace('USA','JPN')}),null)
  assert.equal(readResearch({...research,route:route.replace('USA','CHN')}),null)
  assert.equal(readResearch({...research,route:route+'&country=USA'}),null)
  assert.equal(readResearch({...research,route:route+'&name=private'}),null)
  assert.equal(readResearch({...research,route:'https://example.com/'+route}),null)
  assert.equal(readResearch({...research,reviewRoute:'?page=research&review=0'}),null)
  assert.equal(readResearch({...research,options:{...research.options,secret:'excluded'}}),null)
  const labor={...research,kind:'employment',reviewRoute:undefined,options:{country:'CHN',year:2023},
    route:'?page=research&guide=1&topic=labor&country=CHN&draftYear=2023'}
  assert.ok(readResearch(labor))
  assert.equal(readResearch({...labor,route:labor.route.replace('draftYear','laborYear')}),null)
  const report={...research,reviewRoute:undefined,options:{country:'USA',case:'phillips',period:'2020'},
    route:'?'+new URLSearchParams({page:'research',country:'USA',opt_report:JSON.stringify({case:'phillips',period:'2020'})})}
  assert.ok(readResearch(report))
  const daily={...research,kind:'daily',reviewRoute:undefined,source:first,options:{edition:first.edition,record:first.key.slice(6)},
    route:'?'+new URLSearchParams({page:'research',edition:first.edition,record:first.key.slice(6)})}
  assert.ok(readResearch(daily))
  assert.equal(readResearch({...daily,source:second}),null)
  const exported=backupOf({...empty(),research:[research]})
  assert.equal(readBackup(exported).research[0].name,research.name)
  assert.ok(!new URLSearchParams(readBackup(exported).research[0].route).has('name'))
})

test('same published review evidence retains a stable reminder identity across issues',()=>{
  const watch=pinWatch(idea)
  const data={...empty(),pins:[idea],alerts:{...empty().alerts,enabled:[watch]}}
  const review={edition:second.edition,through:'2026-12-19',state:'支持',update:'New evidence',
    evidence:[first.key.slice(6)],fingerprint:'same-evidence'}
  const later={...review,edition:'2026-12-20-c'}
  const issue=(latest)=>({timelines:[{id:'us-funding',edition:idea.edition,editions:[idea.edition,latest.edition],
    title:idea.title,support:'old support',weaken:'old weaken',reviews:[{state:'初判'},latest]}]})
  const alerts=collectAlerts(data,issue(review),new Map())
  assert.equal(alerts.rows.length,1)
  assert.equal(alerts.rows[0].id,collectAlerts(data,issue(later),new Map()).rows[0].id)
  assert.equal(alerts.rows[0].test.support,'old support')
  assert.deepEqual(collectAlerts(data,issue({...later,evidence:[]}),new Map()).pending,[watch])
  assert.equal(collectAlerts(data,issue({...later,evidence:[]}),new Map()).rows.length,0)
})

test('restore leaves legacy and current data intact after a failed write and merges fresh tab edits',async()=>{
  const storage=new Map([['macropulse.daily.pins.v1',JSON.stringify([first])],['macropulse.watchlist.v1','[]']])
  let full=false
  globalThis.localStorage={
    getItem:key=>storage.get(key)??null,
    setItem:(key,value)=>{if(full)throw Error('quota');storage.set(key,value)},
  }
  const {editDesk,restoreBackup}=await import('../src/workspace/desk.ts')
  const input=readBackup(backupOf({...empty(),pins:[second]}))
  const planned=mergeBackup({...empty(),pins:[first]},input)
  full=true
  assert.equal(restoreBackup(input,planned).done,false)
  assert.equal(storage.size,2)
  full=false
  const otherTab={...empty(),countries:['CAN'],pins:[first]}
  storage.set('macropulse.personal.desk.v2',JSON.stringify({version:1,...otherTab}))
  assert.equal(restoreBackup(input,planned).done,true)
  const recovered=JSON.parse(storage.get('macropulse.personal.desk.v2'))
  assert.deepEqual(recovered.countries,['CAN'])
  assert.deepEqual(recovered.pins,[first,second])
  assert.equal(storage.get('macropulse.watchlist.v1'),'[]')
  const incoming=readBackup(backupOf({...empty(),countries:['CAN']}))
  const before=mergeBackup(recovered,incoming)
  editDesk(data=>({...data,countries:[]}))
  assert.deepEqual([restoreBackup(incoming,before).changed,JSON.parse(storage.get('macropulse.personal.desk.v2')).countries],[true,[]])
  delete globalThis.localStorage
})

test('restore asks again when the lock reveals different additions with unchanged counts',async(t)=>{
  const key='macropulse.personal.desk.v2'
  const stored=countries=>JSON.stringify({version:1,...empty(),countries})
  let saved=stored(['USA'])
  let writes=0, lockCount=0
  globalThis.localStorage={
    getItem:name=>name===key?saved:null,
    setItem:(name,value)=>{assert.equal(name,key);writes++;saved=value},
  }
  globalThis.window={navigator:{locks:{request:async(name,work)=>{
    assert.equal(name,key)
    if(++lockCount===1)saved=stored(['CHN'])
    return work()
  }}}}
  t.after(()=>{delete globalThis.localStorage;delete globalThis.window})
  const {restoreBackup}=await import('../src/workspace/desk.ts?same-count-different-items')
  const input=readBackup(backupOf({...empty(),countries:['USA','CHN']}))
  const planned=mergeBackup({...empty(),countries:['USA']},input)
  const originallyAdded=planned.changes.find(change=>change.kind==='added')
  const result=await restoreBackup(input,planned)
  assert.deepEqual([result.done,result.changed,writes],[false,true,0])
  assert.equal(result.preview.added,planned.added)
  assert.equal(result.preview.repeated,planned.repeated)
  const nowAdded=result.preview.changes.find(change=>change.kind==='added')
  assert.deepEqual([originallyAdded.label,nowAdded.label],['CHN','USA'])
  assert.deepEqual(JSON.parse(saved).countries,['CHN'])
  assert.equal((await restoreBackup(input,result.preview)).done,true)
  assert.deepEqual(JSON.parse(saved).countries,['CHN','USA'])
})

test('an unsuccessful local edit stays in its session even after another tab persists new data',async()=>{
  const storage=new Map()
  let full=true
  globalThis.localStorage={
    getItem:key=>storage.get(key)??null,
    setItem:(key,value)=>{if(full)throw Error('quota');storage.set(key,value)},
  }
  const {editDesk,restoreBackup}=await import('../src/workspace/desk.ts?session-fallback')
  assert.equal(editDesk(data=>({...data,pins:[first]})),false)
  full=false
  const otherTab={...empty(),pins:[second]}
  storage.set('macropulse.personal.desk.v2',JSON.stringify({version:1,...otherTab}))
  assert.equal(editDesk(data=>({...data,pins:[...data.pins,idea]})),false)
  assert.deepEqual(JSON.parse(storage.get('macropulse.personal.desk.v2')).pins,[second])
  const input=readBackup(backupOf({...empty(),countries:['CAN']}))
  assert.equal(restoreBackup(input,mergeBackup({...empty(),pins:[first,idea]},input)).done,false)
  assert.deepEqual(JSON.parse(storage.get('macropulse.personal.desk.v2')).pins,[second])
  delete globalThis.localStorage
})

test('an intermediate archive revision can be reviewed after newer editions omit prior_version',()=>{
  const id='source:2026-12-17'
  const oldest=first.edition
  const revised=second.edition
  const latest='2026-12-20-c'
  const day=(edition,version,fact,prior_version)=>({edition,cutoff:edition.slice(0,10),
    entries:[{id,version,fact,prior_version,urls:['https://example.com/release']}]})
  const originalDay=day(oldest,'v1','Initial')
  const revisedDay=day(revised,'v2','Corrected','v1')
  const latestDay={...day(latest,'v2','Corrected'),history:[latest,revised,oldest].map(edition=>({file:edition+'.html'}))}
  const data={...empty(),pins:[first],alerts:{...empty().alerts,enabled:[pinWatch(first)]}}
  const missing=collectAlerts(data,latestDay,new Map([[oldest,originalDay]]))
  assert.deepEqual(missing.pending,[pinWatch(first)])
  const archives=new Map([[oldest,originalDay],[revised,revisedDay]])
  const result=collectAlerts(data,latestDay,archives)
  assert.equal(result.rows.length,1)
  assert.deepEqual(result.pending,[])
  assert.equal(result.rows[0].before,'Initial')
  assert.equal(result.rows[0].after,'Corrected')
  assert.equal(new URLSearchParams(result.rows[0].href).get('edition'),revised)
})

test('the same hypothesis reminder stays associated with all watched editions',()=>{
  const laterPin={...idea,edition:second.edition}
  const watch=pinWatch(idea), laterWatch=pinWatch(laterPin)
  const data={...empty(),pins:[idea,laterPin],alerts:{...empty().alerts,enabled:[watch,laterWatch]}}
  const issue={timelines:[{id:'us-funding',edition:idea.edition,editions:[idea.edition,laterPin.edition],reviews:[
    {state:'初判'},{edition:laterPin.edition,through:'2026-12-19',state:'支持',update:'New evidence',
      evidence:[first.key.slice(6)],fingerprint:'same-review'},
  ]}]}
  const {rows}=collectAlerts(data,issue,new Map())
  assert.equal(rows.length,1)
  assert.deepEqual(rows[0].watches,[watch,laterWatch])
  const availableAfterUntrack=rows.filter(row=>(row.watches??[row.watch]).includes(laterWatch))
  assert.equal(availableAfterUntrack[0].id,rows[0].id)
})

test('damaged alert lists do not break opening saved work or link to other sites',()=>{
  const desk=localDesk({version:1,pins:[first],alerts:{
    enabled:4,baseline:{'metric:1':'bad'},states:[],rows:[null,{href:'https://example.invalid/'}]
  }},null,null)
  assert.equal(desk.pins[0].edition,first.edition)
  assert.deepEqual(desk.alerts,empty().alerts)
})

test('A05 a late tab cannot roll back a newer review, including legacy baselines',()=>{
  const watch=metricWatch(rolling)
  const desk={...empty(),indicators:[rolling],alerts:{...empty().alerts,enabled:[watch]}}
  const check=(day,vintage)=>collectAlerts(desk,undefined,new Map(),{
    retrieved:day+'T09:00:00Z',batch_id:day.endsWith('01')?'zz':'aa',
    economies:[{iso:rolling.country,cards:[{indicator_id:rolling.metric,
      latest:{period:'2025-01-01',vintage,source:{system:'WDI',code:'SL'}}}]}]})
  const first=check('2026-01-01','2026-01-01')
  Object.assign(desk.alerts,{baseline:first.baseline,observedAt:first.observedAt})
  const second=check('2026-12-20','2026-12-20')
  assert.equal(second.rows.length,1)
  Object.assign(desk.alerts,{baseline:second.baseline,observedAt:second.observedAt})
  assert.deepEqual(localDesk({version:1,...desk}).alerts.observedAt,second.observedAt)
  for(const [day,vintage] of [['2026-01-01','newest'],['2026-12-20','other'],['2026-12-21','2026-01-01']]){
    const stale=check(day,vintage)
    assert.deepEqual(stale.pending,[watch])
    assert.deepEqual(stale.baseline,second.baseline)
    assert.deepEqual(stale.observedAt,second.observedAt)
    assert.deepEqual(stale.rows,[])
  }
  delete desk.alerts.observedAt
  assert.deepEqual(check('2026-01-01','2026-01-01').pending,[watch])
})
