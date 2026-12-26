import type { Economy, Metric } from '../shared/model.ts'
import { bilingual, translate } from '../shared/messages.ts'
import { coreCards, matchesIndicator, orderedCards, type ComparisonCatalog } from '../explore/metricIndex.ts'

const normalize=(value:string)=>value.normalize('NFKC').trim().toLowerCase().replaceAll('失業','失业').replace(/\s+/g,' ')
const names=(e:Economy)=>[e.iso,translate.zh(e.name),translate.en(e.name),
  ...(e.iso==='USA'?['us','u.s.','u.s']:[])].map(normalize)

// The shortcut opens the relevant report options, never a download.
const reportAliases=new Set([
  'pdf','pdf报告','pdf下载','下载pdf','导出pdf','下载报告','报告下载','导出报告','报告导出',
  '研究报告','研究报告下载','下载研究报告','导出研究报告','报告pdf','下载pdf报告',
  'report','report download','download report','export report','download pdf','export pdf','pdf report','research report',
])
export function reportQuery(query:string){
  const term=normalize(query)
  return reportAliases.has(term)||reportAliases.has(term.replaceAll(' ',''))
}

// Match a complete country name or code. Allow adjacent Chinese characters,
// while avoiding the likes of "IND" inside "indicator".
function splitCountry(query:string, economies:Economy[]){
  let first:{economy:Economy,rest:string,index:number}|undefined
  for(const economy of economies){
    for(const name of names(economy)){
      if(!name)continue
      const index=query.indexOf(name)
      if(index<0)continue
      const before=query.slice(0,index),after=query.slice(index+name.length)
      if(/[a-z]/.test(name)&&(/[a-z0-9_]$/.test(before)||/^[a-z0-9_]/.test(after)))continue
      if(!first||index<first.index)first={economy,rest:(before+' '+after).trim(),index}
    }
  }
  return first
}

// Strip only framing words. Keep dates, qualifiers (such as 核心), other
// economies and unknown words so we cannot offer a different series silently.
function measureText(rest:string){
  return rest.replace(/[?。！!]$/,'').trim()
    .replace(/^的?\s*(?:最新|最近|当前|目前)的?\s*/,'')
    .replace(/^的\s*/,'').replace(/(?:是多少|有多高|多少)$/,'').trim()
}

export type QuickAction =
  | {kind:'saved'|'ranking'|'sofr'|'fred'|'rate'|'compare'}
  | {kind:'pair',first:Economy,second:Economy,metric?:Metric}

// Match whole commands. Never silently reduce a pair to one economy.
export function quickAction(text:string,economies:Economy[]):QuickAction|undefined{
  const query=normalize(text)
  const compact=query.replaceAll(' ','')
  if(/^(?:我的收藏|收藏指标|已收藏指标|myfavorites|savedindicators)$/.test(compact))return {kind:'saved'}
  if(/^(?:指标排名|同期排名|rankings?|peerranking)$/.test(compact))return {kind:'ranking'}
  if(/^(?:地区对比|跨国对比|比较经济体|comparecountries)$/.test(compact))return {kind:'compare'}
  if(/^(?:美国|us)?sofr$/.test(compact))return {kind:'sofr'}
  if(compact==='fred')return {kind:'fred'}
  if(/^(?:美联储利率|美国联邦基金利率|fedrate)$/.test(compact))return {kind:'rate'}
  const names:Record<string,string>={美:'美国',日:'日本',英:'英国',德:'德国'}
  const expanded=query.replace(/^中([美日英德])(?=两国|对比|比较|的|通胀|失业|青年|实际|cpi|\s|$)/,(_,iso:string)=>'中国和'+names[iso])
  const left=splitCountry(expanded,economies)
  if(!left)return
  const right=splitCountry(left.rest,economies.filter(e=>e!==left.economy))
  if(!right)return
  const rest=right.rest.replace(/两国|比较|对比|与|和|、|的|及|跟|\bvs\.?|\s/g,'')
  const [first,second]=[left.economy,right.economy]
  if(!rest)return {kind:'pair',first,second}
  const measure=measureText(rest).replace(/(?:谁|哪个国家|哪国)更?[高低]$/,'')
  const ids:Partial<Record<string,Metric>>={cpi:'cpi_inflation',cpi涨幅:'cpi_inflation',通胀:'cpi_inflation',通胀率:'cpi_inflation',通货膨胀率:'cpi_inflation',失业率:'unemployment_rate',青年失业率:'youth_unemployment_rate',实际gdp增速:'gdp_real_growth'}
  if(Object.hasOwn(ids,measure))return {kind:'pair',first,second,metric:ids[measure]}
}

export function lookupCatalog(raw:string,economies:Economy[],current:Economy,search:boolean,comparison?:ComparisonCatalog){
  const query=normalize(raw)
  const match=search && query ? splitCountry(query,economies) : undefined
  const target=match?.economy??current
  const found=match
    ? match.rest?[]:[target]
    : economies.filter(e=>normalize(bilingual(e.name)+' '+e.iso).includes(query))
  const catalog=search&&!match?comparison:undefined
  const rest=match?.rest??query
  const measure=measureText(rest)||rest
  const choices=!search ? [] : !query ? catalog?.groups.core??coreCards(target.cards)
    : (catalog?Object.values(catalog.groups).flat():orderedCards(target.cards))
      .filter(card=>matchesIndicator(card,measure))
  return {query,target,found,choices,catalog}
}
