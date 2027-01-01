import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {annualMoves,canFit,commonPairs,contributions,displayedCorrelation,fixedSpending,readPairs} from '../src/research/paired/pairReading.ts'
import {guideFinding,guidePeriods,pairPresentation} from '../src/research/paired/pairPresentation.ts'
import {translate} from '../src/shared/messages.ts'
const {fixtures,numeric}=JSON.parse(readFileSync(new URL('./mp313.json',import.meta.url)))
const rows=[[1,1],[2,4],[3,2],[5,5]].map(([x_value,y_value],i)=>({country_iso3:'USA',x_period:String(2010+i),y_period:String(2011+i),x_value,y_value}))
test('stale current and previous fits require at least three finite pairs and both axes varying',()=>{
 for(const invalid of [[],rows.slice(0,1),rows.slice(0,2),rows.map(p=>({...p,x_value:0.1})),rows.map(p=>({...p,y_value:2})),[...rows,{...rows[0],x_value:NaN}]]){
   assert.equal(canFit(invalid),false)
   assert.equal(displayedCorrelation(invalid,1),null)
 }
 assert.equal(displayedCorrelation(rows.slice(0,3),0),0)
 for(const invalid of [null,NaN,Infinity,1.1,'1'])assert.equal(displayedCorrelation(rows,invalid),null)
})
test('covariance contributions preserve actual lagged calendar pairs and opposing signs',()=>{
 const r=contributions(rows)
 assert.equal(r.positive,true)
 assert.equal(r.count,2)
 assert.equal(r.example.row.x_period,'2011')
 assert.equal(r.example.row.y_period,'2012')
 assert.equal(r.example.value,-.75)
 assert.equal(contributions(rows.map(p=>({...p,y_value:-p.y_value}))).positive,false)
})
test('suppress tiny, duplicate, constant and missing samples',()=>{
 for(const a of [rows.slice(0,2),[...rows,rows[0]],rows.map(p=>({...p,x_value:1})),[...rows,{...rows[0],y_value:NaN}]]){
   assert.equal(contributions(a),null)
 }
})

function annual(values,lag=0){
  return values.map(([x_value,y_value],i)=>({country_iso3:'USA',x_value,y_value,
    x_period:(2000+i-lag)+'-01-01',y_period:(2000+i)+'-01-01'}))
}
function source(points,lag_steps=0,cross=false){
  const n=points.length
  const x=points.map(p=>p.x_value),y=points.map(p=>p.y_value)
  const sum=a=>a.reduce((s,v)=>s+v,0)
  const dot=(a,b)=>n*sum(a.map((v,i)=>v*b[i]))-sum(a)*sum(b)
  return {points,frequency:'annual',
    request:{country_order:[...new Set(points.map(p=>p.country_iso3))],lag_steps,mode:cross?'cross_section':'time_series'},
    fit:{n,pearson_r:dot(x,y)/Math.sqrt(dot(x,x)*dot(y,y))}}
}
const values=[[1,30],[2,28],[3,26],...Array.from({length:14},(_,i)=>[10+i%4,i%5])]

test('pair presentation keeps guide labels distinct from transformed axes and evidence endpoints',()=>{
  const study={frequency:'quarterly',request:{country_order:['USA'],y_country_iso3:'CAN',lag_steps:2,
    x_indicator:'unemployment_rate',y_indicator:'internet_users_pct',x_transform:'pp_change',y_transform:'yoy'}}
  const countries=[{iso:'USA',name:'United States'}]
  const guide=pairPresentation(study,countries,false,translate.en,'guide')
  const insight=pairPresentation(study,countries,false,translate.en,'insight')
  assert.equal(guide.x,'United States Unemployment')
  assert.equal(insight.x,'United States Change in Unemployment')
  assert.equal(insight.y,'CAN YoY change in Internet use')
  assert.equal(insight.earlier,' (2 quarters earlier)')
  assert.equal(guide.range('2024-01-01','2024-03-01'),'2024 Q1')
  assert.equal(insight.range('2024-01-01','2024-03-01'),'2024 Q1–2024 Q1')
  const annual=pairPresentation({...study,frequency:'annual'},countries,true,translate.zh,'insight')
  assert.equal(annual.dated('2024-01-01'),'2024 年')
  assert.equal(annual.earlier,'前 2 年的')
})

test('pair presentation keeps the original range when the plot omits endpoints',()=>{
  const original=annual(values).reverse()
  const selected=original.slice(1,-2)
  const range=(a,b)=>a.slice(0,4)+'–'+b.slice(0,4)
  const periods=guidePeriods(selected,original,range)
  assert.equal(periods.span,'2002–2015')
  assert.equal(periods.originalSpan,'2000–2016')
  assert.equal(periods.lastYear,2015)
  assert.notEqual(periods.rows[0],selected[0])
  assert.equal(guideFinding(4,.8,false,'X','Y',true).direction,'')
  assert.equal(guideFinding(5,-.1,true,'X','Y',false).explanation,
    'Larger changes in X tended to coincide with smaller changes in Y.')
})

test('aligned dates cannot combine readings for different second economies',()=>{
  const pair=source(annual(values).map(p=>({...p,y_country_iso3:'CHN'})))
  pair.request.y_country_iso3='CHN'
  assert.equal(readPairs(pair).n,values.length)
  const other=pair.points.map(p=>({...p,y_country_iso3:'JPN'}))
  assert.equal(readPairs({...pair,points:other}),null)
  assert.equal(commonPairs(pair.points,other).n,0)
})

test('rank correlation uses midranks for ties and requires five pairs, including after omission',()=>{
  const points=annual([[5,80],[3,50],[3,100],[7,80],[8,60]])
  const ranks=annual([[3,3.5],[1.5,1],[1.5,5],[4,3.5],[5,2]])
  const reading=readPairs(source(points))
  assert.ok(Math.abs(reading.rho-source(ranks).fit.pearson_r)<1e-12)
  assert.equal(readPairs(source(points.slice(1))).rho,null)
  const reduced=readPairs(source(annual([[1,2],[2,3],[3,3],[4,5],[6,6]]))).excluding
  assert.equal(reduced.rho,null)
})

test('calendar moves keep flat observations separate and the share threshold follows the selected axis',()=>{
  const input=annual([[10,1],[10,2],[12,1],[9,2],[8,3],[11,5],[10,6]])
  const result=annualMoves(input.filter((_,i)=>i!==3).reverse())
  assert.deepEqual([result.n,result.up,result.down,result.opposite,result.flat],[4,1,0,2,1])
  assert.equal(result.moves.some(row=>row.from==='2002'),false)
  assert.equal(annualMoves(annual(values,1)),null)
  assert.equal(annualMoves(input.slice(0,4)),null)
  const x=fixedSpending(result,'x_value'),y=fixedSpending(result,'y_value')
  assert.equal(x.from,'2004')
  assert.equal(x.to,'2005')
  assert.ok(Math.abs((1+x.gdp/100)*x.b-x.a)<1e-12)
  assert.equal(y.gdp,-40)
  const falling=annualMoves(annual([[5,0],[4,0],[2,0],[2,0],[2,0]]))
  assert.equal(fixedSpending(falling,'x_value').gdp,100)
  assert.equal(fixedSpending(falling,'y_value'),null)
})

test('fixed five-calendar-year comparison keeps missing years and the original lagged X observations',()=>{
  const data=annual(values,1).filter((_,i)=>i!==2&&i!==5).reverse()
  const original=structuredClone(data)
  const result=readPairs(source(data,1))
  assert.equal(result.first,'2000-01-01')
  assert.equal(result.comparison.first,'2006-01-01')
  assert.equal(result.comparison.n,11)
  const expected=source(data.filter(p=>p.y_period>='2005-01-01'),1).fit.pearson_r
  assert.ok(Math.abs(result.comparison.r-expected)<1e-12)
  assert.equal(result.examples.length,1)
  assert.equal(result.examples[0].x_period,'1999-01-01')
  assert.equal(result.examples[0].y_period,'2000-01-01')
  assert.deepEqual(data,original)
})
test('group only consecutive annual observations in the same quadrant, with no invented dates',()=>{
  const data=annual(values)
  const result=readPairs(source(data))
  assert.deepEqual(result.examples,data.slice(0,3))
  assert.equal(result.r<0,true)
  assert.equal(readPairs(source(data.filter((_,i)=>i!==1))).examples.length,1)
  const otherSide=data.map((p,i)=>i===1?{...p,x_value:19,y_value:-20}:p)
  assert.equal(readPairs(source(otherSide)).examples.length,1)
})
test('no shortened estimate for sparse or constant second periods, no directional claim for zero correlation',()=>{
  assert.equal(readPairs(source(annual(values.slice(0,14)))).comparison,null)
  assert.equal(readPairs(source(annual(values.map(([x,y],i)=>[i>=5?10:x,y])))).comparison,null)
  const neutral=readPairs(source(annual([[-2,4],[-1,1],[0,0],[1,1],[2,4]])))
  assert.equal(neutral.r,0)
  assert.equal(neutral.opposite,null)
  assert.deepEqual(neutral.examples,[])
})
test('use calendar months, not a fixed row count, for higher-frequency pairs',()=>{
  const dates=Array.from({length:89},(_,i)=>new Date(Date.UTC(2000,3+i,1)).toISOString().slice(0,10))
  const pts=dates.map((y_period,i)=>({country_iso3:'USA',x_period:y_period,y_period,x_value:i,y_value:3*i+1}))
    .filter((_,i)=>i%10!==2)
  const result=readPairs({...source(pts),frequency:'monthly'})
  assert.equal(result.comparison.first,'2005-04-01')
  assert.equal(result.comparison.n,26)
  assert.equal(result.examples.length,1)
})
test('cross sections compare the strongest single omission and never remove a year',()=>{
  const points=annual([[1,1],[2,2],[3,3],[4,4],[5,5],[10,-3]]).map((p,i)=>({...p,
    country_iso3:['CHN','DEU','JPN','MEX','KOR','USA'][i],x_period:'2021-01-01',y_period:'2021-01-01'}))
  const result=readPairs(source(points,0,true))
  assert.equal(result.comparison.kind,'without')
  assert.equal(result.comparison.omitted,points[5])
  assert.equal(result.examples[0],points[5])
  assert.ok(Math.abs(result.comparison.r-1)<1e-12)
  assert.equal(readPairs(source(points.slice(0,5),0,true)).comparison,null)
  assert.equal(readPairs(source([...points.slice(1),{...points[0],x_period:'2020-01-01',y_period:'2020-01-01'}],0,true)),null)
})
test('mismatched counts, coefficients, periods, economies and duplicates cannot produce a reading',()=>{
  const data=annual(values)
  const study=source(data)
  for(const invalid of [
    {...study,fit:{...study.fit,n:2}},{...study,fit:{...study.fit,pearson_r:-.2}},
    {...study,fit:{...study.fit,pearson_r:null}}, {...study,frequency:'unknown'},
    {...study,request:{...study.request,country_order:['JPN']}},
    source(data,1),source([...data,data[0]]),source(data.slice(0,2)),source(data.map(p=>({...p,y_value:1}))),
  ])assert.equal(readPairs(invalid),null)
})

test('N01–02 marked years and forward calendar cuts start from the unmodified original',()=>{
  const points=fixtures.china.rows.map(([year,x_value,y_value])=>({
    x_period:year+'-01-01',y_period:year+'-01-01',country_iso3:'CHN',x_value,y_value}))
  const clone=structuredClone(points)
  const summary=readPairs(source(points))
  assert.deepEqual(summary.examples.map(p=>Number(p.y_period.slice(0,4))),[1993,1994,1995])
  assert.equal(summary.r.toFixed(3),'-0.500')
  const later=readPairs(source(summary.later.rows.map(t=>t.row)))
  for(const [check,n,r,year] of [[summary.excluding,32,'-0.209',1991],[summary.later,30,'0.018',1996],[later.later,25,'0.064',2001]]){
    assert.equal(check.rows.length,n)
    assert.equal(check.r.toFixed(3),r)
    assert.equal(check.rows[0].row.y_period,year+'-01-01')
    const [[x,y],[u,v]]=check.line
    // Independent closed form on the unrounded CSV coordinates, after the cut.
    const sum=f=>check.rows.reduce((s,{row:p})=>s+f(p),0)
    const sx=sum(p=>p.x_value),sy=sum(p=>p.y_value)
    const expected=(n*sum(p=>p.x_value*p.y_value)-sx*sy)/(n*sum(p=>p.x_value**2)-sx*sx)
    assert.ok(Math.abs(check.slope-expected)<1e-10)
    assert.ok(Math.abs(check.meanY-(y+(v-y)/(u-x)*(check.meanX-x)))<1e-10)
  }
  assert.deepEqual(points,clone)
})
test('counts, examples and centered products follow the plotted sample, original marks stay fixed',()=>{
  const points=fixtures.china.rows.map(([year,x_value,y_value])=>({
    x_period:year+'-01-01',y_period:year+'-01-01',country_iso3:'CHN',x_value,y_value}))
  const full=readPairs(source([...points].reverse()))
  const subset=full.excluding
  assert.deepEqual(full.examples.map(p=>p.y_period.slice(0,4)),['1993','1994','1995'])
  assert.deepEqual(subset.examples.map(p=>p.y_period.slice(0,4)),['1992'])
  for(const [sample,rows,count] of [
    [full,points,10],
    [subset,points.filter(p=>!full.examples.includes(p)),13],
    [full.later,points.slice(5),null],
  ]){
    const mean=key=>rows.reduce((sum,p)=>sum+p[key],0)/rows.length
    const x=mean('x_value'),y=mean('y_value')
    assert.equal(sample.n,rows.length)
    assert.ok(Math.abs(sample.meanX-x)<1e-12)
    assert.ok(Math.abs(sample.meanY-y)<1e-12)
    if(count===null){
      assert.equal(sample.direction,'near')
      assert.equal(sample.opposite,null)
      assert.deepEqual(sample.examples,[])
      continue
    }
    assert.equal(sample.direction,'negative')
    const product=p=>(p.x_value-x)*(p.y_value-y)
    const opposing=rows.filter(p=>product(p)>0)
    assert.equal(sample.opposite.count,count)
    assert.equal(sample.opposite.count,opposing.length)
    const strongest=opposing.sort((a,b)=>product(b)-product(a))[0]
    assert.equal(sample.opposite.example.row,strongest)
    assert.ok(Math.abs(sample.opposite.example.value-product(strongest))<1e-12)
  }
})

test('a small full or reduced sample retains its coefficient without directional evidence',()=>{
  const rows=annual([[1,2],[2,4],[3,6],[4,8],[5,10]])
  const full=readPairs(source(rows))
  assert.equal(full.direction,'positive')
  for(const sample of [full.excluding,readPairs(source(rows.slice(0,4))),readPairs(source(rows.slice(0,3)))]){
    assert.ok(Math.abs(sample.r-1)<1e-12)
    assert.equal(sample.direction,'small')
    assert.equal(sample.opposite,null)
    assert.deepEqual(sample.examples,[])
  }
})

test('N03 all countries remain inspectable, including close estimates and undefined correlations',()=>{
  const rows=fixtures.cross2024.rows.map(([country_iso3,x_value,y_value])=>({
    x_period:'2024-01-01',y_period:'2024-01-01',country_iso3,x_value,y_value}))
  const check=readPairs(source(rows,0,true))
  const expected=numeric.find(c=>c.id==='N03')
  assert.equal(check.checks.length,10)
  for(const [iso,r] of expected.leaveOneOut.rows){
    const item=check.checks.find(t=>t.omitted.country_iso3===iso)
    assert.equal(item.n,9)
    assert.ok(Math.abs(item.r-r)<=expected.absTolerance)
  }
  const partial=readPairs(source(rows.map((p,i)=>({...p,x_value:i===0?1:2})),0,true))
  assert.equal(partial.checks.filter(t=>t.r===null).length,1)
  assert.equal(partial.comparison,null)
  const tied=readPairs(source(rows.map((p,i)=>({...p,x_value:i%5,y_value:(i%5)%3})),0,true))
  const shifts=tied.checks.map(t=>Math.abs(t.r-tied.r))
  assert.ok(shifts.filter(v=>Math.abs(v-Math.max(...shifts))<1e-7).length>=2)
})
test('date intersection compares only exactly matched X and Y dates and economies',()=>{
  const base=annual(values)
  const reduced=base.slice(1).filter((_,i)=>i!==2).map(p=>({...p,y_value:p.x_value*2}))
  const check=commonPairs(base,reduced)
  assert.deepEqual(check.lost,[base[0],base[3]])
  assert.equal(check.n,reduced.length)
  assert.ok(Math.abs(check.current-1)<1e-12)
  assert.equal(commonPairs(base,annual(values,1)).n,0)
  assert.equal(commonPairs(base,reduced.map(p=>({...p,country_iso3:'CAN'}))).n,0)
})
