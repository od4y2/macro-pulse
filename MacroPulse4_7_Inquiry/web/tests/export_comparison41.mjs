// Test-only adapter. Pass the frozen CSV as an argument, never the answer file.
import { readFileSync } from 'node:fs'
import { rateEvidence } from '../src/research/annualGap.ts'

const [header,...lines]=readFileSync(process.argv[2],'utf8').trim().split(/\r?\n/)
const order=header.split(',').slice(1)
const values=lines.map(line=>line.split(','))
const evidence=rateEvidence({
  frequency:'annual',raw_unit:'percent',countries:order,periods:values.map(r=>r[0]),
  cells:order.map((_,i)=>values.map(row=>({value:Number(row[i+1]),source:'World Bank SL.UEM.TOTL.ZS'})))
},order,'unemployment_rate',{batch_id:'a1c8c2cd8ba8',revision:null,retrieved:'2026-12-22'},'10Y')
const {total,latest,move,streak,sensitivity}=evidence
const omit=y=>sensitivity.results.find(r=>r.year===y).gap
console.log(JSON.stringify({comparison:{
  n:total.n,mean_gap:total.gap,china_higher:total.higher,usa_higher:total.lower,
  last_gap:latest.distance,prev_gap:move.before.distance,abs_change:move.delta,
  run_steps:streak.steps,run_start:Number(streak.start.year),run_start_gap:streak.start.distance,
  delta_china:move.a,delta_usa:move.b,loo_min:sensitivity.min,loo_max:sensitivity.max,
  omit_2015:omit('2015'),omit_2020:omit('2020')
}}))
