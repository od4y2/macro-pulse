import japanData from '../researchJapan.json' with { type: 'json' }
import trade from '../researchTrade.json' with { type: 'json' }
import wdi from '../researchWdi.json' with { type: 'json' }
import type { Reference, Subject } from './researchSubjects.ts'

type Amounts=Record<string,number>
export type Earlier=Record<string,Amounts>
type Unit='local'|'share'|'growth'|'perThousand'|'children'|'people'|'usd'|'millionYen'
type Annual={unit:Unit,values:Amounts,version:string,source:string,url:string}
export type Request=Reference & {country:string,period?:{from:string,through?:string}}
export type Comparison={year:number,kind:'annual'|'cumulative'|'month',value:number,prior?:number}
type Report=Annual & {rows:Comparison[]}

const catalog:Partial<Record<Subject,[keyof typeof wdi,Unit]>>={
  revenue:['GC.TAX.TOTL.CN','local'], taxShare:['GC.TAX.TOTL.GD.ZS','share'],
  debt:['GC.DOD.TOTL.GD.ZS','share'],births:['SP.DYN.CBRT.IN','perThousand'],
  fertility:['SP.DYN.TFRT.IN','children'], population:['SP.POP.TOTL','people'],
  perCapita:['NY.GDP.PCAP.KD','usd'],exports:['NE.EXP.GNFS.KD.ZG','growth'],
  imports:['NE.IMP.GNFS.KD.ZG','growth'],
}

// Japanese Ministry of Finance general account, million yen. Only actual
// receipts. The total includes stamp revenues. The October release provides
// BOTH sides of each current-period comparison, separately from settlements.
const mof='https://www.mof.go.jp/tax_policy/reference/'
export const settlementLink=(year:number)=>mof+'account/r'+year+'.pdf'
export const japanRelease=japanData.release
type Receipt={annual:Amounts,cumulative:number[],month:number[]}
const japan:Partial<Record<Subject,Receipt>>=japanData.receipts

function annualSeries(subject:Subject,country:string,earlier?:Earlier):Annual|undefined{
  if(country==='CHN'&&(subject==='exports'||subject==='imports')){
    const code=subject==='exports'?'TX_RPCH':'TM_RPCH'
    return {values:trade.years[code],unit:'growth',version:trade.updated,source:'IMF · WEO · '+code,url:'https://data.imf.org/datasets/WEO'}
  }
  const receipts=country==='JPN' && japan[subject]
  if(receipts)return {values:receipts.annual,unit:'millionYen',version:japanData.settled,source:'MOF',url:mof+'account/data.htm'}
  const entry=catalog[subject]
  if(!entry)return
  const [code,unit]=entry
  const data=wdi[code]
  const series:Record<string,Amounts>=data.years
  return {values:{...earlier?.[code],...series[country]},unit,version:data.updated,source:code,url:'https://data.worldbank.org/indicator/'+code}
}

export function referenceReport({country,period,subject,window,month}:Request,earlier?:Earlier):Report|undefined{
  const annual=annualSeries(subject,country,earlier)
  if(!annual)return
  const receipts=country==='JPN' && japan[subject]
  const last=period?.through??period?.from
  if(receipts && window!=='annual' && window!=='unavailable' &&
      (!month || month===japanRelease.month) && (!last || Number(last)===japanRelease.year)){
    const rows:Comparison[]=[]
    for(const kind of ['cumulative','month'] as const){
      if(window!=='latest' && kind!==window)continue
      const [prior,value]=receipts[kind]
      rows.push({kind,year:japanRelease.year,prior,value})
    }
    const file=japanRelease.year+String(japanRelease.month).padStart(2,'0')+'.pdf'
    return {...annual,version:japanRelease.published,url:mof+'taxes_and_stamp_revenues/'+file,rows}
  }
  const rows:Comparison[]=[]
  if(window==='annual' || window==='latest'){
    for(const [year,value] of Object.entries(annual.values)){
      if(period && (year<period.from || (period.through && year>period.through)))continue
      // Never bridge a missing year, even if an older observation is present.
      rows.push({kind:'annual',year:+year,value,prior:annual.values[+year-1]})
    }
  }
  return {...annual,rows:rows.sort((a,b)=>b.year-a.year)}
}

export function changeSincePrior({value,prior}:Comparison,unit:Unit){
  if(prior===undefined)return null
  if(unit==='share'||unit==='growth')return {value:value-prior,unit:'pp'}
  if(prior<=0)return null
  return {value:(value-prior)/prior*100,unit:'%'}
}
