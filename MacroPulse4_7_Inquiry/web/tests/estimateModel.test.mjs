import test from 'node:test'
import assert from 'node:assert/strict'
import {fittedPreview,interval,thirds} from '../src/research/paired/estimateModel.ts'

test('zero at a bound counts, and tiny positive bounds keep their sign',()=>{
  const row={n:8,ci_low:0,ci_high:1,slope:0.5}
  assert.equal(interval(row).includesZero,true)
  assert.equal(interval({...row,ci_low:0.00001}).includesZero,false)
  assert.equal(interval({...row,ci_low:-1,slope:-0.5,ci_high:0}).includesZero,true)
  for(const patch of [{n:2},{ci_high:null},{ci_low:NaN},{slope:null}])assert.equal(interval({...row,...patch}),null)
})

test('equal groups are based on the actual year of Y with at least three distinct years per group',()=>{
  const points=years=>years.map(year=>({y_period:year+'-01-01'}))
  assert.equal(thirds(points(Array.from({length:24},(_,i)=>2000+i))),'2000-2007,2008-2015,2016-2023')
  assert.equal(thirds(points([2008,2000,2001,2002,2007,2009,2015,2020,2021,2022])),'2000-2006,2007-2019,2020-2022')
  assert.equal(thirds(points([2001,2001,2002,2003,2004,2005,2006,2007,2008])),'')
})

test('each fitted line uses its own pairs and the unrounded slope',()=>{
  const points=[1,2,3,4,5].map(n=>({x_value:n,y_value:9-n,y_period:'200'+n+'-01-01'}))
  const prior=points.slice(1,4).map(p=>({...p,y_value:p.x_value*0.684+1}))
  const study={points,downloads:{'hac.json':JSON.stringify({samples:[
    {sample_id:'main',rows:points},{sample_id:'prior',rows:prior},
  ]})}}
  const period={first:2002,last:2004,n:3,slope:-1,ci_low:-2,ci_high:0}
  const segment=fittedPreview(study,period)
  assert.deepEqual(segment.points,points.slice(1,4))
  assert.equal(segment.y1,7)
  assert.equal(segment.y2,5)
  const lag={lag:1,method:'hac',sample_id:'prior',n:3,slope:0.684,ci_low:0,ci_high:1}
  const fitted=fittedPreview(study,lag)
  assert.deepEqual(fitted.points,prior)
  assert.ok(Math.abs(fitted.y2-fitted.y1-2*lag.slope)<1e-10)
  assert.equal(fittedPreview(study,{...lag,sample_id:'other'}),null)
  assert.equal(fittedPreview(study,{...period,n:4}),null)
})

import {lagSamples} from '../src/research/paired/lagSamples.ts'

// Equally sized fits need not cover the same outcomes. The Python engine
// supplies the refit and intervals. These synthetic bounds test wiring only.
function lagStudy(common=false){
  const date=y=>y+'-01-01'
  const request={mode:'time_series',x_indicator:'unemployment_rate',y_indicator:'cpi_inflation',
    country_order:['USA'],date_range:[date(2019),date(2024)],lag_steps:0,x_transform:'level',y_transform:'level',aggregation:null}
  const x=[1,2,3,null,5,6,7],y=[2,3,14,5,6,8]
  const pairs=lag=>y.flatMap((v,i)=>{
    const when=i+2019, value=x[i+1-lag]
    return value===null?[]:[{country_iso3:'USA',x_period:date(when-lag),y_period:date(when),x_value:value,y_value:v,
      x_unit:'percent',y_unit:'percent_per_year',x_transform:'level',y_transform:'level',frequency:'annual',
      mode:'time_series',aggregation:null,lag_steps:lag}]
  })
  const study={points:pairs(0),request,frequency:'annual',sampleId:'all-0',downloads:{},
    inference:{table:[],common,snapshot:'batch'}}
  for(const method of ['classical','hac']){
    const samples=[0,1].map(lag=>{
      const sample_id=(common?'common-':'all-')+lag
      const omitted=date(lag?2021:2022)
      const rows=pairs(lag).filter(p=>!common||p.y_period!==omitted)
      const slope=common?39/34:lag?79/86:49/43
      const inference={n:rows.length,slope,slope_se:0.1,df:rows.length-2,ci_low:method==='hac'?-.1:0.1,ci_high:2,status:'ok',bandwidth:method==='hac'?1:null}
      study.inference.table.push({lag,method,sample_id,...inference})
      const parameters={...request,countries:['USA'],frequency:'annual',lag_steps:lag,x_unit:'percent',y_unit:'percent_per_year'}
      return {sample_id,rows,parameters,snapshot:'batch',inference,matched_y_periods:rows.map(p=>p.y_period),
        observation_pair_ids:rows.map(p=>sample_id+p.y_period),exclusions:common?[{reason:'outside_common_dates',country_iso3:'USA',x_period:date(lag?2020:2022),y_period:omitted}]:[]}
    })
    study.downloads[method+'.json']=JSON.stringify({version:'inference-v1',covariance:method,common_dates:common,samples:samples.reverse()})
  }
  study.inference.table.reverse()
  return study
}

test('match lags by Y date, retain each X date and refit, independent of table and archive order',()=>{
  for(const common of [false,true]){
    const study=lagStudy(common)
    const {samples,shared,unique}=lagSamples(study)
    assert.deepEqual(shared,['2019-01-01','2020-01-01','2023-01-01','2024-01-01'])
    assert.deepEqual(unique,[['2022-01-01'],['2021-01-01']])
    assert.deepEqual(samples.map(s=>s.points[0].x_period),['2019-01-01','2018-01-01'])
    for(const {hac,classical,points} of samples){
      assert.equal(hac.n,common?4:5)
      assert.equal(hac.slope,classical.slope)
      assert.notEqual(hac.ci_low,classical.ci_low)
      const p=fittedPreview(study,hac,points)
      assert.deepEqual(p.points,points)
      assert.ok(Math.abs((p.y2-p.y1)/(p.right-p.left)-hac.slope)<1e-12)
    }
  }
})

test('invalid, ambiguous or conflicting lag records cannot supply a preview or imply zero common dates',()=>{
  const study=lagStudy()
  const row=study.inference.table[0]
  const original=study.downloads['hac.json']
  function reject(input){
    study.downloads['hac.json']=input
    assert.equal(lagSamples(study),null)
    assert.equal(fittedPreview(study,row),null)
  }
  reject('{')
  for(const change of [
    doc=>doc.covariance='classical',doc=>doc.common_dates=true,doc=>doc.samples.pop(),
    doc=>doc.samples[1].sample_id=doc.samples[0].sample_id,doc=>doc.samples[0].rows.pop(),
    doc=>doc.samples[0].rows[0].country_iso3='JPN',doc=>doc.samples[0].parameters.x_transform='pp_change',
    doc=>doc.samples[0].snapshot='different',doc=>doc.samples[0].rows[0].y_value=18,
    doc=>doc.samples[0].rows[0].x_period='2019-01-01',doc=>doc.samples[0].observation_pair_ids.fill('same'),
    doc=>doc.samples[0].inference.slope=1,doc=>doc.samples[0].inference.slope_se=2,doc=>doc.samples[0].inference.df=99,
  ]){
    const doc=JSON.parse(original)
    change(doc)
    reject(JSON.stringify(doc))
  }
  study.downloads['hac.json']=original
  assert.equal(study.points.length,5)
  assert.equal(JSON.parse(study.downloads['classical.json']).samples.length,2)
})

test('excluded dates must also match the requested window and calendar lag in both archives',()=>{
  for(const patch of [{x_period:'2029-01-01',y_period:'2030-01-01'},{x_period:'2021-01-01'},{country_iso3:'CHN'}]){
    const study=lagStudy(true)
    for(const file of Object.keys(study.downloads)){
      const doc=JSON.parse(study.downloads[file])
      Object.assign(doc.samples[0].exclusions[0],patch)
      study.downloads[file]=JSON.stringify(doc)
    }
    assert.equal(lagSamples(study),null)
  }
})
