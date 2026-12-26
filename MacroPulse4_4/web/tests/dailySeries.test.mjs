import test from 'node:test'
import assert from 'node:assert/strict'
import {fetchEditions,filterEntries,sofrSeries,uniqueRecord} from '../src/daily/dailyModel.ts'
import {backupOf,localDesk,metricWatch,pinWatch,readBackup} from '../src/workspace/deskModel.ts'
import {collectAlerts,groupPins,repeatedEditions} from '../src/workspace/deskAlerts.ts'

const makeEntry=(period,rate,override={})=>({
  version:'v1',id:'nyfed:'+period,period,metric:'sofr',source:'nyfed',org:'纽约联储',region:'美国',
  published:'2026-12-18T10:00:00Z',values:{rate},fact:'SOFR '+rate,urls:['source'],
  metrics:[['有担保隔夜融资利率',rate+'%'],['利率变化','-1 基点']],...override,
})
const previous=makeEntry('2026-12-16',4.18)
const record=makeEntry('2026-12-17',4.17)
const later=makeEntry('2026-12-18',4.19)
const first={edition:'2026-12-19-a',key:'entry/'+record.id,title:'Saved in A'}
const second={...first,edition:'2026-12-20-b',title:'Saved in B'}
const issue=(edition,entries=[record])=>({
  edition,entries,links:[],sources:[{key:'nyfed',status:'正常'}],
  history:[{file:first.edition+'.html'}],cutoff:'2026-12-20T01:00:00Z',
})
const before=issue(first.edition)
const after=issue(second.edition)
const watch=pinWatch(first)
const desk=localDesk(null,[],[first,second])
desk.alerts.enabled=[watch]

test('series use only filtered observations, sorted by period with original units',()=>{
  const nonmatching=makeEntry('2026-12-21',4.2,{org:'其他'})
  const original=[previous,nonmatching,record]
  const matches=filterEntries(original,'美国 SOFR',{org:'纽约联储'})
  const series=sofrSeries(matches)
  assert.deepEqual(matches,[previous,record])
  assert.deepEqual(series.entries,[record,previous])
  assert.equal(series.amounts.get(series.latest),'4.17%')
  assert.equal(series.change,'-1 基点')
  assert.equal(series.latest,record)
  assert.equal(sofrSeries([record]),undefined)
  assert.equal(sofrSeries([record,{...record}]),undefined)
})

test('series leave incomplete, unrelated, or unreliable readings ungrouped',()=>{
  for(const invalid of [{period:null},{id:'another'},{source:''},{org:''},{region:''},{warning:'gap'},
    {provisional:true},{metric:'other'},{metrics:[['有担保隔夜融资利率','412 bp']]},{values:{rate:null}}]){
    assert.equal(sofrSeries([record,{...previous,...invalid}]),undefined)
  }
})

test('E16 groups only matching verified versions and preserves per-edition review keys',()=>{
  const idea={...first,key:'idea/'+record.id}
  const legacy={...first,edition:''}
  const pins=[first,legacy,idea,second,{...idea,edition:second.edition}]
  assert.deepEqual(repeatedEditions(pins),[first.edition,second.edition])
  const archives=new Map([[first.edition,before],[second.edition,after]])
  const groups=groupPins(pins,archives)
  assert.equal(groups.length,pins.length-1)
  assert.deepEqual(groups[0],[first,second])
  assert.notEqual(pinWatch(first),pinWatch(second))
  const backup=backupOf(desk)
  assert.deepEqual(readBackup(backup).pins,[first,second])
  assert.equal('alerts' in JSON.parse(backup),false)
})

test('E16 missing, malformed, ambiguous, failed and revised originals stay separate',()=>{
  const editions=new Map([[first.edition,before]])
  const pins=[first,second]
  assert.equal(groupPins(pins,editions).length,2)
  for(const entries of [[],[record,record],...[undefined,null,'',' ',23].map(version=>[{...record,version}])]){
    const incomplete=issue(second.edition,entries)
    assert.equal(uniqueRecord(incomplete,record.id),undefined)
    editions.set(second.edition,incomplete)
    assert.equal(groupPins(pins,editions).length,2)
    assert.deepEqual(collectAlerts(desk,incomplete,editions).pending,[watch])
  }
  for(const other of [before,{...after,failed:true},issue(second.edition,[{...record,version:'v2'}])]){
    editions.set(second.edition,other)
    assert.equal(groupPins(pins,editions).length,2)
  }
})

test('new days never revise the saved observation, and unavailable coverage remains pending',()=>{
  const editions=new Map([[first.edition,before]])
  const unchanged=collectAlerts(desk,issue(second.edition,[later,record]),editions)
  assert.deepEqual(unchanged.rows,[])
  assert.deepEqual(unchanged.pending,[])
  for(const failed of [{...after,sources:[]},{...after,sources:[{key:'nyfed',status:'失败'}]},undefined]){
    assert.deepEqual(collectAlerts(desk,failed,editions).pending,[watch])
  }
  assert.deepEqual(collectAlerts(desk,after,new Map()).pending,[watch])
  const revised={...record,version:'v2',prior_version:'v1',fact:'Revised'}
  const changes=collectAlerts(desk,issue(second.edition,[later,revised]),editions)
  assert.deepEqual(changes.rows.map(row=>[row.kind,row.watch,row.before,row.after]),[['entry',watch,record.fact,'Revised']])
  assert.deepEqual(changes.pending,[])
})

test('check a matching indicator vintage independently of daily archive failures',()=>{
  const filter={metric:'cpi_inflation',range:'5Y',country:'USA'}
  const enabled=[watch,metricWatch(filter)]
  const data={...desk,indicators:[filter],alerts:{...desk.alerts,enabled}}
  const snapshot=vintage=>({economies:[{iso:filter.country,cards:[
    {indicator_id:filter.metric,latest:{period:'2025',vintage,source:{system:'IMF',code:'CPI'}}},
  ]}]})
  const checks=collectAlerts(data,undefined,new Map(),snapshot('batch-a'))
  assert.deepEqual(checks.pending,[watch])
  data.alerts.baseline=checks.baseline
  const change=collectAlerts(data,undefined,new Map(),snapshot('batch-b'))
  assert.deepEqual(change.rows.map(row=>row.kind),['metric'])
  assert.deepEqual(change.pending,[watch])
  assert.deepEqual(collectAlerts(data,undefined,new Map(),{...snapshot('batch-b'),cached:true}).pending,enabled)
})

test('one read per edition, wrong editions rejected, partial failures leave good archives available',async t=>{
  const requested=[]
  t.mock.method(globalThis,'fetch',async url=>{
    const edition=new URL(url,'http://localhost').searchParams.get('edition')
    requested.push(edition)
    if(edition==='network')throw new Error('unavailable')
    if(edition==='wrong')return Response.json(before)
    return Response.json({...issue(edition),failed:edition==='failed'})
  })
  const ids=[first.edition,'wrong','network','failed',second.edition,first.edition]
  const found=await fetchEditions(ids,new AbortController().signal)
  assert.deepEqual(requested,[...new Set(ids)])
  assert.deepEqual([...found.keys()],[first.edition,second.edition])
})
