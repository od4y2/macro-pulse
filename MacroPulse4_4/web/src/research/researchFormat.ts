// Display only. Fits, interval checks and downloads use the original numbers.
const fixed = (digits:number) => new Intl.NumberFormat('en-US', {
  useGrouping:false, minimumFractionDigits:digits, maximumFractionDigits:digits,
})
const formats = [0, 1, 2, 3].map(fixed)

// A one-unit difference between rates is measured in percentage points.
// The stored series and the values in a plot still use their original units.
export function slopeAmount(n:string,axis:string,zh:boolean,tr:(label:string)=>string){
  if(axis.startsWith('%')||axis==='YoY %'||axis==='change in pp'){
    return n+(zh?' 个百分点':n==='1'?' percentage point':' percentage points')
  }
  return n+' '+tr(axis)
}

export function researchNumber(value:unknown, decimals=2):string {
  if(typeof value!=='number') return String(value ?? '—')
  if(!Number.isFinite(value)) return '—'
  const digits = Number.isInteger(decimals) && decimals>=0 && decimals<=20 ? decimals : 2
  // Preserve the sign of a tiny estimate or interval endpoint that would round to zero.
  if(value!==0 && Math.abs(value)<0.5 * 10**-digits) {
    return Math.abs(value)<0.0001 ? value.toExponential(1).replace('.0e','e') : String(+value.toPrecision(2))
  }
  return (formats[digits] ?? fixed(digits)).format(value===0 ? 0 : value)
}

const integers = new Set([
  'first','last','year','period','lag','lag_steps','df','bandwidth','n','count','pairs',
  'periods','public_by_cutoff','stored_by_cutoff','multiple_vintages',
])

export function researchCell(key:string, value:unknown):string {
  if(typeof value!=='number' || !Number.isFinite(value)) return researchNumber(value)
  const field = key.toLowerCase().replaceAll(' ','_')
  if(Number.isInteger(value) && (integers.has(field) || field.startsWith('n_') || /_(year|count|n)$/.test(field))) {
    return String(value)
  }
  if(/(^|_)p(_?value)?$/.test(field)) return value>=0 && value<0.001 ? '<0.001' : researchNumber(value,3)
  if(['pearson_r','r_squared','r²'].includes(field)) return researchNumber(value,3)
  return researchNumber(value)
}
