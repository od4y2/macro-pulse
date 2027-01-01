import assert from 'node:assert/strict'
import test from 'node:test'
import {chartRows} from '../src/charts/Freeze.ts'

const records=([head,...rows])=>rows.map(r=>{
  assert.equal(r.length,head.length)
  return Object.fromEntries(head.map((key,i)=>[key,r[i]]))
})

test('chart CSV separates the chosen index, raw base, zero and missing cells',()=>{
  const d={countries:['A','B'],periods:['2022','2023','2024'],frequency:'annual',raw_unit:'constant_local_currency',
    base:'2023',cells:[[0,2,null],[3,4,5]].map(row=>row.map(value=>({
      value,indexed:value==null?null:value*100/row[1],state:value==null?'no_record':'observed'
    })))}
  const rows=records(chartRows({d,view:'Indexed',metric:'gdp_real_level',window:'All',cursor:'2022',highlight:'B'}))
  assert.deepEqual(rows.map(r=>r.value),[0,100,null,75,100,125])
  assert.deepEqual(rows.map(r=>r.base_value),[2,2,2,4,4,4])
  assert.equal(rows[2].state,'no_record')
  assert.equal(rows[2].sample_n,2)
  assert.equal(rows[3].cursor,'2022')
  assert.equal(rows[3].raw,3)
  assert.equal(rows[3].unit,'index')
})

test('annual chart CSV includes only the selected mean and its contributing sample',()=>{
  const periods=Array.from({length:13},(_,i)=>i===12?'2024-01-01':'2023-'+String(i+1).padStart(2,'0')+'-01')
  const countries=['B','A']
  const d={countries,periods,frequency:'monthly',raw_unit:'percent',
    cells:countries.map(()=>periods.map((_,i)=>({value:i,source:i===12?'Other':'Original'}))),
    bars:countries.map(country=>({country,period:'2023',value:5.5}))}
  const rows=records(chartRows({d,view:'Common period',metric:'policy_rate',window:'5Y'}))
  assert.deepEqual(rows.map(r=>r.economy),countries)
  assert.ok(rows.every(r=>r.period==='2023'&&r.sample_n===12&&r.source==='Original'&&r.value===5.5&&
    r.raw===null&&r.aggregation==='annual_mean_12_months'))
})
