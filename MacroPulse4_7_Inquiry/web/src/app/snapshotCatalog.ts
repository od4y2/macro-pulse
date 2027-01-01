import { metrics, queryId, type Card, type Economy, type Snapshot } from '../shared/model.ts'

type Fields=Record<string,unknown>
const record=(value:unknown):value is Fields=>!!value&&typeof value==='object'&&!Array.isArray(value)
const text=(value:unknown):value is string=>typeof value==='string'&&value.length>0
// Older catalogs omit some metadata. Explicit null is valid only for nullable fields.
const optionalText=(value:unknown)=>value===undefined||typeof value==='string'
const nullableText=(value:unknown)=>value===null||optionalText(value)
const optionalFlag=(value:unknown)=>value===undefined||typeof value==='boolean'

function validChange(change:unknown){
  return change==null||record(change)&&text(change.prior_period)&&text(change.change_display)&&
    text(change.prior_value_display)&&text(change.direction)&&['up','down','unchanged'].includes(change.direction)
}

function provenance(row:Fields){
  return nullableText(row.vintage)&&nullableText(row.evidence_label)&&nullableText(row.quality_grade)
}

function validPoint(point:unknown){
  return record(point)&&text(point.period)&&(point.value===null||Number.isFinite(point.value))&&
    text(point.provider)&&text(point.code)&&validChange(point.change)&&provenance(point)&&
    optionalText(point.display)&&nullableText(point.missing_reason)
}

function validLatest(latest:unknown){
  return latest===null||record(latest)&&Number.isFinite(latest.value)&&text(latest.period)&&
    text(latest.unit)&&text(latest.frequency)&&record(latest.source)&&text(latest.source.system)&&
    text(latest.source.code)&&provenance(latest)&&optionalText(latest.value_display)&&
    optionalText(latest.unit_display)&&optionalText(latest.source_label)&&nullableText(latest.source_url)
}

function validCard(card:Fields):card is Card {
  // Empty arrays are intentional for series whose observations load on demand.
  const {points,adjustments}=card
  return text(card.title)&&validLatest(card.latest)&&validChange(card.change)&&
    optionalText(card.freshness)&&nullableText(card.change_reason)&&nullableText(card.unavailable_reason)&&
    (adjustments===undefined||Array.isArray(adjustments)&&adjustments.every(a=>typeof a==='string'))&&
    Array.isArray(points)&&points.every(validPoint)
}

function validHeader(data:unknown):data is Omit<Snapshot,'economies'>&{economies:unknown[]} {
  return record(data)&&data.schema===2&&text(data.batch_id)&&text(data.retrieved)&&
    Number.isFinite(Date.parse(data.retrieved))&&optionalFlag(data.cached)&&optionalFlag(data.frozen)&&
    optionalText(data.warning)&&nullableText(data.revision)&&Array.isArray(data.economies)&&data.economies.length>0
}

// Admit a complete catalog before the renderer, recovery or saved-view code sees
// it. Future indicators are ignored without interpreting their wire format.
export function snapshotCatalog(data:unknown,expectedBatch?:string):Snapshot|null {
  if(!validHeader(data))return null
  const economies:Economy[]=[]
  const seen=new Set<string>()
  for(const economy of data.economies){
    if(!record(economy)||!text(economy.iso)||!/^[A-Z0-9]{3}$/.test(economy.iso)||seen.has(economy.iso)||
      !text(economy.name)||!Array.isArray(economy.cards))return null
    seen.add(economy.iso)
    const cards:Card[]=[]
    const ids=new Set<string>()
    for(const card of economy.cards){
      if(!record(card)||!text(card.indicator_id))return null
      const id=card.indicator_id
      if(!Object.hasOwn(metrics,id))continue
      if(ids.has(id)||!validCard(card))return null
      ids.add(id)
      cards.push(card)
    }
    if(!cards.length)return null
    economies.push({...economy,iso:economy.iso,name:economy.name,cards})
  }
  const catalog={...data,economies}
  return expectedBatch===undefined||queryId(catalog)===expectedBatch?catalog:null
}
