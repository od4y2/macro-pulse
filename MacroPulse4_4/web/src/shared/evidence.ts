import type { Snapshot } from './model.ts'

export function evidenceStamp({batch_id,revision,retrieved}:Pick<Snapshot,'batch_id'|'revision'|'retrieved'>){
  return {batch:batch_id,revision,retrieved,locked:false as const}
}

// Catalog series expressed in percentage units, never fractions or indices.
export const annualRates={
  unemployment_rate:['SL.UEM.TOTL.ZS','percent'],
  youth_unemployment_rate:['SL.UEM.1524.ZS','percent'],
  gdp_real_growth:['NY.GDP.MKTP.KD.ZG','percent_per_year'],
  cpi_inflation:['FP.CPI.TOTL.ZG','percent_per_year'],
} as const
export type Rate=keyof typeof annualRates
export const isRate=(metric:string):metric is Rate=>Object.hasOwn(annualRates,metric)
