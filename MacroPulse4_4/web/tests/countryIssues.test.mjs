import assert from 'node:assert/strict'
import {test} from 'node:test'
import {countryIssues} from '../src/briefing/countryIssues.ts'
import {issueContext} from '../src/briefing/issueContext.ts'
import {pairedHistory} from '../src/briefing/briefingEvidence.ts'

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
      for(const copy of [issue.comparison,issue.period,issue.title,issue.thesis,issue.test,chart.caption,chart.note,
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
  const get=iso=>issueContext(iso,data,chart,true,countryIssues[iso]?.comparison)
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

import {tradeContext} from '../src/briefing/tradeContext.ts'
import trade from '../src/researchTrade.json' with {type:'json'}

test('trade prose requires adjacent years and the contribution link requires its own dated citation',()=>{
  const rows=['TX_RPCH','TM_RPCH'].map((code,i)=>({
    subject:i?'imports':'exports',unit:'%',version:trade.updated,
    source:'IMF · WEO · '+code,points:Object.entries(trade.years[code]).slice(-2),
  }))
  const issue=countryIssues.CHN
  const withoutSource={...issue,sources:issue.sources.map(([label])=>[label,'https://example.org/'])}
  const uncited=tradeContext('CHN',rows,withoutSource,false)
  assert.match(uncited.pace,/6\.70.*7\.64/)
  assert.equal(uncited.cited,false)
  const gap=rows.map(s=>({...s,points:[['2022',99],s.points.at(-1)]}))
  const reading=tradeContext('CHN',gap,issue,false)
  assert.equal(reading.pace,'')
  assert.equal(reading.cited,true)
  rows[1].points.pop()
  assert.equal(tradeContext('CHN',rows,issue,false),undefined)
})
