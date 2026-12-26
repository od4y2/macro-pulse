// Public evidence and private entries stay separate. Only a projection of the former
// can ever cross the advisor boundary.
import type {Metric} from './model.ts'
export type Words = [string,string] // Chinese, English
export const slots = ['judgment','basis','challenge','limit','alternative','check'] as const
export type Slot = typeof slots[number]
export type Choice = {text:Words,refs:string[]}
export type Options = Record<Slot, Record<string,Choice>>
export type Selection = Record<Slot,string|null>
export type Rule = {
  edition:string, idea:string, asOf:string, origin:string[], day:string, limit:number, version:number,
  fingerprint:string, support:Words, weaken:Words
}
export type Packet = {
  schema:'mp-j1', packet_id:string, kind:'labor'|'daily'|'study',
  state:'observed'|'waiting'|'reviewed'|'blocked',
  as_of:string, use:Words, question:Words, target:Words, facts:Record<string,Words>, options:Options,
  route:string, metadata:Record<string,string>, rule?:Rule, blocked?:Words,
  // Strict gates. Local rules always work without a remote service.
  remoteEligible:boolean
}
export type LaborInput = {
  indicator_id:Metric,period:string,value:number,vintage:string,publication:string|null,
  retrieval_time:string|null,quality_grade:string|null,evidence_label:string|null,source:{code:string,system:string},
  unit:string,frequency:string,country_iso3:string,
}
export type Labor = {
  method:string,country:string,year:number,batch_id:string,revision:string|null,retrieved:string,
  latest_year?:number|null,
  issues:{indicator_id:Metric,period:string,reason:string,vintage?:string}[],
  inputs:LaborInput[],changes:{headline:number,youth:number,gap:number},gaps:number[],direction:'same'|'opposite'|'flat',
}
export type Advice = {source:'rule'|'model'|'simulated',packetId:string,selection:Selection,policy:string,shownAt:string}
export type Exposure = 'first'|'interpreted'|'assisted'|'unknown'
export type Note = {
  text:string,reason:string,condition:string,deadline:string,topic:string,
  stance:'agree'|'doubt'|'unsure'|'custom', binding:'manual'|'original',
  status:'draft'|'confirmed',exposure:Exposure, firstSeen:string|null, advice?:Advice
}
export type Followup = {
  id:string, status:'waiting'|'ready'|'missing'|'revision'|'expired'|'manual',
  direction:'support'|'weaken'|'mixed'|'none', detail:Words,
  when:string, route?:string, evidence:string[]
}
export const label=(words:Words,zh:boolean)=>words[zh?0:1]
