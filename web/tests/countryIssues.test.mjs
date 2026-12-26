import assert from 'node:assert/strict'
import {test} from 'node:test'
import {countryIssues} from '../src/countryIssues.ts'
import {issueContext} from '../src/issueContext.ts'
import {pairedHistory} from '../src/briefingEvidence.ts'

test('every supported country has a distinct bilingual lead, exhibit and traceable analysis',()=>{
  const codes=['BRA','CHN','DEU','GBR','IND','JPN','KOR','MEX','USA','ZAF']
  assert.deepEqual(Object.keys(countryIssues).sort(),codes)
  const issues=Object.values(countryIssues)
  for(const i of [0,1]){
    for(const field of ['title','thesis','test']){
      assert.equal(new Set(issues.map(issue=>issue[field][i])).size,codes.length)
    }
    for(const issue of issues){
      const {chart,sections,sources}=issue
      const refs=[chart.source,...sections.flatMap(s=>s.refs)]
      assert.ok(sections.length>=2 && sections.every(s=>s.refs.length))
      assert.ok(chart.rows.length>=2 && chart.rows.every(([,n])=>Number.isFinite(n)))
      assert.ok(Math.max(...chart.rows.map(([,v])=>Math.abs(v)))>0)
      assert.deepEqual([...new Set(refs)].sort(),sources.map((_,i)=>i+1))
      for(const [,url] of sources)assert.equal(new URL(url).protocol,'https:')
      for(const copy of [issue.period,issue.title,issue.thesis,issue.test,chart.caption,chart.note,
        ...chart.rows.map(([label])=>label),...sources.map(([label])=>label),
        ...sections.flatMap(s=>[s.title,s.body,s.reasoning])]){
        assert.ok(copy[i]?.trim().length)
        if(i===1)assert.doesNotMatch(copy[i],/[\u4e00-\u9fff]/)
      }
    }
  }
})

test('dated themes use fresh, same-year local measures without splicing a gap or mixing rate types',()=>{
  const row=(key,values)=>({key,year:2025,source:'world_bank',value:values.at(-1),
    history:new Map(values.map((v,i)=>[2023+i,v]))})
  const g=row('gdp_real_growth',[1,1,1]),c=row('cpi_inflation',[2,2,2]),u=row('unemployment_rate',[5,6,7])
  const data={gdp_real_growth:g,cpi_inflation:c,unemployment_rate:u}
  const chart={g,other:c,pairs:pairedHistory(g,c)}
  const get=iso=>issueContext(iso,data,chart,true)
  assert.match(get('CHN').note,/3.03%.*6.12%/)
  assert.match(get('USA').note,/5%.*7%/)
  assert.equal(get('USA').chart.other,u)
  assert.equal(get('CHN').chart.other,c)
  assert.equal(get('ZZZ').note,null)
  u.year=2024
  assert.equal(get('USA').note,null)
  c.history.delete(2024)
  assert.equal(get('CHN').note,null)
})
