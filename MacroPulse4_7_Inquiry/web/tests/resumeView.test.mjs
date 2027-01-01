import test from 'node:test'
import assert from 'node:assert/strict'
import {resumeTarget} from '../src/app/resumeView.ts'
const snapshot={economies:['JPN','DEU'].map(iso=>({iso,cards:['unemployment_rate','cpi_inflation'].map(indicator_id=>({indicator_id,latest:{value:1}}))}))}
const valid=href=>resumeTarget({href,auto:true,batch:'old'},snapshot)
const pair='?page=research&guide=1&country=JPN&pair=unemployment_rate%2Ccpi_inflation'
const view='?page=overview&country=JPN&metric=cpi_inflation&range=5Y'
const match='?page=comparison&country=JPN&metric=cpi_inflation&peer=DEU&cmp_from=2023&cmp_through=2023'
test('the saved guide must still have the right series in both economies',()=>{
  const split=structuredClone(snapshot)
  split.economies[0].cards.pop()
  const resume=href=>resumeTarget({href,auto:false,batch:'old'},split)
  const href=pair+'&yCountry=DEU'
  assert.equal(resume(href)?.href,href)
  for(const url of [pair,href+'&yCountry=DEU',pair+'&yCountry=JPN',pair+'&yCountry=USA'])assert.equal(resume(url),null)
})
test('restoration is restricted to available, canonical, public settings',()=>{
  for(const url of [pair,view,match]){
    assert.equal(valid(url)?.href,url)
    for(const extra of ['&question=private','&country=JPN','&panel=desk','#test'])assert.equal(valid(url+extra),null)
  }
  for(const url of [pair+'&pairFrom=2020&pairTo=2018',match.replace('DEU','ZZZ'),view+'&opt_interval=bad',match.replace('2023','2099'),view.replace('5Y','1Y')])
    assert.equal(valid(url),null)
})
