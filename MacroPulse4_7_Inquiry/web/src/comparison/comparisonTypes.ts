import { type Filter, type Metric, type Snapshot } from '../shared/model.ts'
import { type ProfileItem } from './profileModel.ts'

export type Props = {validFilters?:boolean,ask?:(query:string)=>void,snapshot:Snapshot, filter:Filter, select:(p:Partial<Filter>)=>void}
export type Styles = Record<string,{color:string,width:number,dash:string}>
type Datum = {
  value:number|null, vintage:string|null, evidence_label:string|null, quality_grade:string|null,
  missing_reason:string|null, source:string|null
}
export type Bar = {country:string,period:string,value:number,vintage:string,evidence_label:string,quality_grade:string}
type Cell = Datum & {indexed:number|null,state:string}
export type Profile = {
  annual_values?:Record<string,Partial<Record<Metric,number>>>
  served:number, items:ProfileItem[], bars:Bar[], styles:Styles, warnings:string[],
  history:(Datum & {indicator_id:Metric,period:string,unit:string,frequency:string})[]
}
export type Matrix = {
  adjustments?:string[], blocked?:string, styles:Styles, countries:string[], frequency:string, periods:string[], cells:Cell[][],
  coverage:{country:string,observed:number,source_no_data:number,no_record:number,outside_window:number}[],
  unit:string, raw_unit:string, bars:Bar[], common:string[], cross_currency:boolean, notes:string[],
  eligible:boolean, reason:string, bases:string[], base:string|null,
  presets:{key:string,label:string,countries:string[],help:string}[],
  incomplete:{country:string,year:number,missing_months:number[]}[]
}

export const modes=['Trend','Common period','Indexed','Heatmap'] as const
export type Mode=typeof modes[number]
