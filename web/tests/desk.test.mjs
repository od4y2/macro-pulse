import test from 'node:test'
import assert from 'node:assert/strict'
import { backupOf, localDesk, mergeBackup, pinTarget, readBackup, readResearch, pinWatch } from '../src/deskModel.ts'
import { collectAlerts } from '../src/deskAlerts.ts'

const first={key:'entry/source:2026-12-17',title:'First record',edition:'2026-12-18-a'}
const second={...first,title:'Second record',edition:'2026-12-19-b'}
const idea={key:'idea/us-funding',title:'Funding hypothesis',edition:first.edition}
const empty=()=>localDesk(null,[],[])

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
  assert.throws(()=>readBackup('z'.repeat(1024*1024+1)),/size/)
  assert.throws(()=>readBackup('{"broken":'))
})

test('study records only accept matching in-app review and rerun parameters',()=>{
  const fields={x:'cpi_inflation',y:'policy_rate',tx:'level',ty:'level',lag:'0'}
  const route='?'+new URLSearchParams({page:'research',country:'USA',opt_study:JSON.stringify(fields)})
  const research={id:'a',name:'My private name',question:'How have the rates moved?',savedAt:'2026-12-19T18:00:00.000Z',
    kind:'regression',options:{...fields,country:'USA',frequency:'annual'},route,reviewRoute:'?page=research&review=1',
    version:{sample_id:'sample',research_run_id:'run'}}
  assert.equal(readResearch(research)?.route,route)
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
  const {editDesk,restoreBackup}=await import('../src/desk.ts')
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

test('an unsuccessful local edit stays in its session even after another tab persists new data',async()=>{
  const storage=new Map()
  let full=true
  globalThis.localStorage={
    getItem:key=>storage.get(key)??null,
    setItem:(key,value)=>{if(full)throw Error('quota');storage.set(key,value)},
  }
  const {editDesk,restoreBackup}=await import('../src/desk.ts?session-fallback')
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
