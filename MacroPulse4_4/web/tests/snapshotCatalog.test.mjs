import assert from 'node:assert/strict'
import test from 'node:test'
import { snapshotCatalog } from '../src/app/snapshotCatalog.ts'

const source={system:'provider',code:'example'}
const point={period:'2023-01-01',value:0,provider:source.system,code:source.code}
const latest={period:point.period,value:0,unit:'percent',frequency:'annual',source}
const card={indicator_id:'gdp_real_growth',title:'Growth',latest,change:null,
  points:[{...point,period:'2022-01-01',value:null},point]}
const catalog=(...cards)=>({schema:2,batch_id:'test',retrieved:'2024-01-01T00:00:00Z',
  economies:[{iso:'USA',name:'United States',cards}]})

test('admit zero, gaps and deferred observations without leaking unknown cards into recovery',()=>{
  const deferred={...card,indicator_id:'internet_users_pct',points:[]}
  const input=catalog({indicator_id:'future_metric'},card,deferred)
  const accepted=snapshotCatalog(input)
  assert.deepEqual(accepted,catalog(card,deferred))
  assert.equal(accepted.economies[0].cards[0].points,card.points)
  assert.equal(input.economies[0].cards.length,3)
})

test('reject malformed known series before they can replace a working snapshot',()=>{
  for(const bad of [null, {...card,points:null}, {...card,points:[null]},
    {...card,points:[{...point,value:'0'}]}, {...card,latest:{...latest,source:null}},
    {...card,latest:{...latest,value:null}}, {...card,change:{direction:'up'}}]){
    assert.equal(snapshotCatalog(catalog(bad)),null)
  }
  const {economies}=catalog(card)
  for(const bad of [null, {...catalog(card),batch_id:3}, {...catalog(card),economies:[...economies,...economies]},
    catalog(card,card),catalog({indicator_id:'unknown'}),{...catalog(card),economies:[null]}]){
    assert.equal(snapshotCatalog(bad),null)
  }
})

test('pinned supplements require both a valid catalog and the same freshness identity',()=>{
  const current=catalog({...card,points:[]})
  const supplement={...catalog({indicator_id:'future_metric'},card),cached:false,frozen:true,
    revision:null,warning:'',extension:{version:3}}
  const accepted=snapshotCatalog(supplement,'test')
  assert.deepEqual(accepted.economies[0].cards,[card])
  assert.equal(accepted.economies[0].cards[0].points,card.points)
  assert.deepEqual(accepted.extension,supplement.extension)
  const saved={...supplement,cached:true,warning:'saved'}
  assert.equal(snapshotCatalog(saved,'saved.test').cached,true)
  for(const response of [null,{batch_id:'test'},{...supplement,batch_id:'older'},saved,
    {...supplement,economies:[{iso:'USA',name:'United States',cards:null}]}]){
    assert.equal(snapshotCatalog(response,'test')??current,current)
  }
})

test('legacy omissions remain valid but malformed display, source and status fields do not',()=>{
  const cpi={...card,indicator_id:'cpi_inflation',latest:{...latest,value:1.2}}
  assert.deepEqual(snapshotCatalog(catalog(cpi)),catalog(cpi))
  for(const bad of [{cached:'false'},{frozen:1},{warning:{}},{revision:[]}])
    assert.equal(snapshotCatalog({...catalog(card),...bad}),null)
  for(const bad of [{value_display:1},{unit_display:{}},{source_label:false},{source_url:[]},{vintage:1}])
    assert.equal(snapshotCatalog(catalog({...cpi,latest:{...cpi.latest,...bad}})),null)
  for(const bad of [{display:[]},{quality_grade:1},{missing_reason:false},{evidence_label:{}}])
    assert.equal(snapshotCatalog(catalog({...card,points:[{...point,...bad}]})),null)
  for(const bad of [{adjustments:[1]},{change_reason:[]},{unavailable_reason:{}},{freshness:false}])
    assert.equal(snapshotCatalog(catalog({...card,...bad})),null)
})
