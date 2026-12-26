import assert from 'node:assert/strict'
import test from 'node:test'
import {chartColumns,isSurvey,pairChanges,sameGroup,sharedReading,surveyBridges} from '../src/comparison/comparisonModel.ts'
import {annualGap} from '../src/research/annualGap.ts'

const data={
  countries:['CHN','USA'],periods:['2021','2022','2023'],
  cells:[[{value:5,indexed:100},{value:0,indexed:0},{value:null,indexed:null}],
         [{value:3,indexed:100},{value:9,indexed:300},{value:0,indexed:0}]],
  bars:[{country:'CHN',period:'2021',value:5},{country:'USA',period:'2021',value:3}],
  cross_currency:false,
}

test('pair changes require both exact endpoints and subtract before rounding',()=>{
  assert.equal(pairChanges(data,false),null)
  const d={...data,cells:[[1.1,null,1.105],[2,3,1.9]].map(row=>row.map(value=>({value})))}
  assert.deepEqual(pairChanges(d,false),[0.005,-0.1,0.105])
  const indexed={...data,cross_currency:true,periods:['2021','2022'],cells:data.cells.map(r=>r.slice(0,2))}
  assert.equal(pairChanges(indexed,false),null)
  assert.deepEqual(pairChanges(indexed,true),[-100,200,-300])
})

test('both means have the same denominator and a missing year interrupts a lead',()=>{
  const d={...data,periods:['2019','2020','2021','2022','2023'],frequency:'annual',raw_unit:'percent',
    cells:[[0,-2,0,99,2],[0,1,-1,null,0]].map(row=>row.map(value=>({value})))}
  const study=annualGap(d,'CHN','USA')
  assert.deepEqual(study.total,{n:4,first:'2019',last:'2023',a:0,b:0,gap:0,higher:2,lower:1,tied:1})
  assert.deepEqual(study.missing,['2022'])
  assert.equal(study.run,null)
  const empty=d.cells.map(r=>r.map(()=>({value:null})))
  assert.equal(annualGap({...d,cells:empty},'CHN','USA').total,null)
  empty[0][2].value=-1
  empty[1][2].value=0
  const one=annualGap({...d,cells:empty},'CHN','USA')
  assert.equal(one.total.gap,-1)
  assert.equal(one.tail,null)
  assert.equal(one.run,null)
  assert.equal(annualGap(d,'USA','CHN'),null)
  assert.equal(annualGap(d,'CHN','USA',{from:'2020',through:'2024'}),null)
  for(const invalid of [{periods:['2019','2020','2021','2022','2022']},{frequency:'monthly'},
    {raw_unit:'constant_local_currency'},{cross_currency:true},{blocked:'mismatched units'}])
    assert.equal(annualGap({...d,...invalid},'CHN','USA'),null)
})
test('a preset with the same members should keep the existing order and settings',()=>{
  assert.equal(sameGroup(data.countries,['USA','CHN']),true)
  assert.equal(sameGroup(data.countries,['CHN']),false)
  assert.equal(sameGroup(data.countries,['USA','DEU']),false)
})
test('the last shared observation can predate the chart end and include zero',()=>{
  assert.deepEqual(sharedReading(data,'value'),{period:'2022',readings:[{country:'CHN',value:0},{country:'USA',value:9}]})
  assert.equal(sharedReading({...data,countries:['CHN']},'value'),null)
  assert.equal(sharedReading({...data,cells:[data.cells[0],[{value:null},{value:null},{value:8}]]},'value'),null)
})
test('explicit common-period choices and annual means use the bar values',()=>{
  assert.equal(sharedReading(data,'bars').period,'2021')
  assert.equal(sharedReading({...data,bars:[]},'bars'),null)
  assert.equal(sharedReading({...data,bars:[data.bars[0],{...data.bars[1],period:'2019'}]},'bars'),null)
})
test('local currencies may only be compared using a shared index',()=>{
  const local={...data,cross_currency:true}
  assert.equal(sharedReading(local,'value'),null)
  assert.equal(sharedReading(local,'bars'),null)
  assert.equal(sharedReading(local,'indexed').readings[1].value,300)
})

test('survey navigation skips empty columns and prefers a year shared by all',()=>{
  const d={...data,periods:['2017','2018','2021','2022','2025'],
    cells:[[0,null,7,null,null],[8,null,null,9,null]].map(row=>row.map(value=>({value})))}
  assert.equal(isSurvey('account_ownership_pct'),true)
  assert.equal(isSurvey('digital_payments_made_pct'),true)
  assert.equal(isSurvey('cpi_inflation'),false)
  assert.deepEqual(chartColumns(d,'value',true),{columns:[0,2,3],initial:0})
  assert.deepEqual(chartColumns(d,'value',false),{columns:[0,1,2,3,4],initial:3})
  d.cells[1][0].value=null
  assert.equal(chartColumns(d,'value',true).initial,3)
})
test('each guide ends on a real value of its own series, never on another survey year',()=>{
  const years=['2013','2014','2017','2021','2022','2024','2025']
  const points=values=>values.map(value=>({value,indexed:null}))
  const a=points([null,1,0,3,null,4,null])
  const b=points([null,1,2,null,3,4,null])
  assert.deepEqual(surveyBridges(a,years,'value'),[[1,2],[2,3],[3,5]])
  assert.deepEqual(surveyBridges(b,years,'value'),[[1,2],[2,4],[4,5]])
  assert.deepEqual(surveyBridges(a,years,'indexed'),[])
  assert.deepEqual(surveyBridges(points([1,2,null,null,null,null,null]),years,'value'),[])
})

import {calendarWindow,comparisonBasis,comparisonContext,deltaValue,differences,emptyBasis,surveyGaps} from '../src/comparison/comparisonModel.ts'
import {carryCalendar,comparisonLink} from '../src/explore/exploration.ts'

test('comparison years are closed, validated and separate from legacy windows',()=>{
  const read=search=>calendarWindow(new URLSearchParams(search))
  for(const range of ['All','5Y','10Y'])assert.equal(read('range='+range),undefined)
  const years='cmp_from=2023&cmp_through=2023'
  assert.deepEqual(read(years),{from:'2023',through:'2023'})
  for(const bad of ['cmp_from=2023','cmp_through=2023','cmp_from=2024&cmp_through=2023',
    years+'&cmp_through=2023',years+'&range=All',years+'&opt_interval=2022,2023',
    'cmp_from=1800&cmp_through=2200','cmp_from=1801&cmp_through=2201','cmp_from=199&cmp_through=2023',
  ])assert.equal(read(bad),null,bad)
  const active=new URLSearchParams('page=comparison&'+years)
  const country=new URLSearchParams('page=country&range=5Y')
  carryCalendar(country,active,false)
  assert.equal(calendarWindow(country),undefined)
  assert.equal(country.get('range'),'5Y')
  const back=new URLSearchParams('page=comparison&range=10Y')
  carryCalendar(back,country,false)
  assert.deepEqual(calendarWindow(back),read(years))
  assert.equal(back.has('range'),false)
  const legacy=new URLSearchParams('page=comparison&range=10Y&opt_basis={}')
  carryCalendar(legacy,active,true)
  assert.equal(legacy.toString(),'page=comparison&range=10Y')
})

test('copied conditions strip arbitrary query text, private options and stale peer',()=>{
  const p=new URLSearchParams({page:'comparison',peer:'USA',opt_group:'["JPN","CHN"]',cmp_from:'2016',cmp_through:'2025',question:'secret',opt_study:'secret',opt_mode:'"Trend"'})
  const filter={country:'CHN',metric:'cpi_inflation',range:'10Y'}
  const copy=comparisonLink(p,filter,[{iso:'JPN'},{iso:'CHN'},{iso:'USA'}])
  assert.ok(!copy.includes('secret'))
  assert.deepEqual(Object.fromEntries(new URLSearchParams(copy)),{
    page:'comparison',country:'CHN',metric:'cpi_inflation',cmp_from:'2016',cmp_through:'2025',opt_group:'["JPN","CHN"]',opt_mode:'"Trend"',
  })
})

test('reselecting a rolling range preserves a pinned period, base and annual mean on reload and copy',()=>{
  const economies=[{iso:'JPN'},{iso:'DEU'}]
  for(const [metric,mode,base,period,annual] of [
    ['cpi_inflation','Common period','','2023-01-01',false],
    ['gdp_real_level','Indexed','2022-01-01','',false],
    ['policy_rate','Common period','','2023',true],
  ]){
    const filter={country:'JPN',metric,range:'5Y'}
    const context=JSON.stringify([metric,'5Y',['JPN','DEU']])
    assert.equal(comparisonContext(metric,filter.range,['JPN','DEU']),context)
    const basis={context,annual,base,period}
    const current=new URLSearchParams({page:'comparison',peer:'DEU',...filter,
      opt_basis:JSON.stringify({...basis,note:'private'}),opt_mode:JSON.stringify(mode)})
    const next=new URLSearchParams(current)
    carryCalendar(next,current,true)
    assert.deepEqual(next,current)
    const link=comparisonLink(next,filter,economies)
    const reopened=new URLSearchParams(link)
    assert.equal(link.includes('private'),false)
    assert.equal(reopened.get('opt_mode'),JSON.stringify(mode))
    assert.deepEqual(comparisonBasis(JSON.parse(reopened.get('opt_basis')),context),basis)
    assert.equal(comparisonLink(reopened,filter,economies),link)
    next.set('range','10Y')
    carryCalendar(next,current,true)
    assert.equal(next.has('opt_basis'),false)
    current.set('cmp_from','2019')
    carryCalendar(reopened,current,true)
    assert.equal(reopened.has('opt_basis'),false)
  }
})

test('invalid comparison bases need an explicit reset instead of sharing a different period',()=>{
  const filter={country:'JPN',metric:'cpi_inflation',range:'5Y'}
  const dates={from:'2019',through:'2023'}
  const context=comparisonContext(filter.metric,filter.range,['JPN','DEU'],dates)
  const current=new URLSearchParams({page:'comparison',peer:'DEU',cmp_from:dates.from,cmp_through:dates.through})
  const copy=()=>comparisonLink(current,filter,[{iso:'JPN'},{iso:'DEU'}])
  const basis={...emptyBasis,context,period:'2023-01-01'}
  for(const invalid of [null,{},'bad',{...basis,context:'stale'},{...basis,period:'2024-01-01'},
    {...basis,annual:true},{...basis,base:'private'}, {...basis,base:0}]){
    current.set('opt_basis',JSON.stringify(invalid))
    assert.equal(copy(),null)
  }
  current.set('opt_basis',JSON.stringify(basis))
  assert.deepEqual(JSON.parse(new URLSearchParams(copy()).get('opt_basis')),basis)
  current.append('opt_basis',JSON.stringify(basis))
  assert.equal(copy(),null)
  current.set('opt_basis',JSON.stringify(emptyBasis))
  assert.equal(new URLSearchParams(copy()).has('opt_basis'),false)
})

test('calendar inspection starts at the last common point, gaps and local currency stay unranked',()=>{
  assert.equal(chartColumns(data,'value',false,true).initial,1)
  assert.equal(deltaValue(4.615,2.451),2.164)
  assert.equal(deltaValue(4.67,2.6),2.07)
  assert.deepEqual(differences(data,'2022','CHN','value').map(r=>r.delta),[0,9])
  assert.deepEqual(differences(data,'2022','USA','value').map(r=>r.delta),[-9,0])
  assert.deepEqual(differences(data,'2023','CHN','value').map(r=>r.delta),[null,null])
  assert.deepEqual(differences(data,'2023','USA','value').map(r=>r.delta),[null,0])
  const local={...data,cross_currency:true}
  assert.deepEqual(differences(local,'2022','USA','value'),[])
  assert.deepEqual(differences(local,'2022','USA','indexed').map(r=>r.delta),[-300,0])
  assert.deepEqual(surveyGaps([{value:0},{value:null},{value:10}],['2020','2021','2023'],'value'),[
    {year:2021,previous:0,next:2,missing:2},{year:2022,previous:0,next:2,missing:2},
  ])
})
