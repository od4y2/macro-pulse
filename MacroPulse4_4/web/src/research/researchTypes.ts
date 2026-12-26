import { type PairEvidence } from './paired/PairEvidence.tsx'
import { type Filter, type Metric, type Snapshot } from '../shared/model.ts'
import type { LagEstimate, PeriodEstimate } from './paired/estimateModel.ts'

export type Props = {snapshot: Snapshot, filter: Filter, select: (patch:Partial<Filter>)=>void}
export type LabProps = Omit<Props,'select'> & {openStudy:(href:string)=>void,openCases:()=>void,action?:{target:'pair'|'cases'|'report'|'ask'|'factors'}}
export type Settings = Record<string,string>
export type Row = Record<string,unknown>
export type Pair = Row & {x_value:number, y_value:number, country_iso3:string, y_country_iso3?:string, x_period:string, y_period:string}
type XY = [number,number]
export type Preset = {key:string,label:string,description:string,mode:string,x_indicator:string,y_indicator:string,x_transform:string,y_transform:string,lag_steps:number,aggregation:string|null}
export type Case = {id:string,title:string,question:string}
export type Audit = {publicationDayNotice?:string,notice?:string,admission?:{
  admitted:boolean,indicator_id:string,period:string,subject:string,reasons:string[],publication_eligible:boolean
  publication?:string|null,publication_precision?:string,vintage?:string,value?:number|null,
  first_collected?:string,first_collection_basis?:string,source?:{system:string,code:string}
}[]}
export type Report = Audit & {id:string,html:string,json:string}
export type Study = Audit & {
  evidence?:PairEvidence,sources?:string[][],
  notice?:string, sampleId:string, fit:Row, points:Pair[], axes:string[], frequency:string, line:[XY,XY]|null,
  excluded:Row[], windows:PeriodEstimate[], spans:number[][], warning:string, downloads:Settings,
  presets:Preset[], cases:Case[], transforms:Settings, request:{x_indicator:Metric,y_indicator:Metric,lag_steps:number,aggregation:string|null,
    country_order:string[],y_country_iso3?:string,mode:string,x_transform:string,y_transform:string,date_range?:[string,string]|null},
  inference?:{notice?:string,table:LagEstimate[],warnings:string[],residuals:Row[],common:boolean,snapshot?:string|null},
  stability?:{split:Row, windows:Row[], summary:string,warnings:string[],exploratory:boolean},
}
export type HistoryData = Audit & {
  notice?:string, full:Row[], state:string, groups:number,confirmed:number,nReplay:number,nStored:number,
  history:Row[], exclusions:Row[], stored:Row[], revisions:Row[],evidence:Row[],marks:Row[],
  changes:Row[], deltaUnit:string, released:Row[], unit:string,
  periods:string[], period:string|null, comparison:Row[], timeline:Row[], events:string[],summary:string,
  warnings:string[],downloads:Settings
}

export type StartAnchor={signature:string,initial:Settings,n:number,r:number,first:string,last:string}
