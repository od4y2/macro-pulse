import { toChinese, toEnglish } from './labels.ts'
import { archiveEnglish } from './archiveEnglish.ts'

export type Locale='zh'|'en'
const months=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
function localize(locale:Locale, text:string):string{
  const value=text.trim()
  if(!value || !/[a-zA-Z\u4e00-\u9fff]/.test(value))return text
  const dict=locale==='zh'?toChinese:toEnglish
  if(Object.hasOwn(dict,value))return text.replace(value,()=>dict[value])
  if(locale==='en')return /[\u4e00-\u9fff]/.test(value) ? archiveEnglish(value)??text : text
  const quarter=value.match(/^(\d{4}) Q([1-4])$/)
  if(quarter)return quarter[1]+' 年第 '+quarter[2]+' 季度'
  const age=value.match(/^Last observed (\d{4}-\d\d-\d\d) is ([\d.]+) frequency steps before as_of (\d{4}-\d\d-\d\d) \(lagging at >= ([\d.]+) steps\)/)
  if(age)return '截至 '+age[3]+'，最近一次观测为 '+age[1]+'，相隔 '+age[2]+' 个观测周期。达到 '+age[4]+' 个周期时标记为数据较旧，仍保留原值。'
  const peerAge=value.match(/^([A-Z]{3}) (\w+): last observed (\d{4}-\d\d-\d\d) is lagging \(([\d.]+) frequency steps before as_of (\d{4}-\d\d-\d\d)\)/)
  if(peerAge)return peerAge[1]+' 的最近观测为 '+peerAge[3]+'，距 '+peerAge[5]+' 相隔 '+peerAge[4]+' 个观测周期。'
  const usOnly=value.match(/^(gdp_real_level_usa|policy_rate) \(FRED \w+\) .+; for ([A-Z]{3}) use /)
  if(usOnly)return usOnly[1]==='policy_rate'
    ? '联邦基金有效利率仅适用于美国。'+usOnly[2]+' 可查看 BIS 国际政策利率，两种政策工具的口径不同。'
    : 'FRED 季度实际 GDP（GDPC1）只覆盖美国。'+usOnly[2]+' 可选实际 GDP 年增速，或将不变价本币 GDP 转为指数后比较。'
  if(value.startsWith('Supported alternative: gdp_real_growth '))return '可改用两地均有覆盖的实际 GDP 年增速，按共同观测期比较。'
  if(value.startsWith('Supported alternative: policy_rate_international '))return '可改用国际政策利率，比较前请核对两地的利率工具和时间口径。'
  const numbered=value.match(/^Window (\d+) (start|end)$/)
  if(numbered)return '区间 '+numbered[1]+(numbered[2]==='start'?' 开始':' 结束')
  if(value.startsWith('World Bank '))return '世界银行 '+value.slice(11)
  const windows=value.match(/^(\d+) usable ten-year windows\. Latest estimate for (\d+)–(\d+) is (\S+) \(n=(\d+)\)\.$/)
  if(windows)return '共 '+windows[1]+' 个可用的十年区间。最近一期（'+windows[2]+'–'+windows[3]+'）的估计值为 '+windows[4]+'，样本量为 '+windows[5]+'。'
  const timeline=value.match(/^(\d+) timeline event\(s\) for (.+?): (\d+) confirmed publication\(s\), (\d+) revision\(s\), (\d+) stored update\(s\) \(ingestion, never publication\), (\d+) contextual band\(s\)\./)
  if(timeline)return timeline[2]+' 共 '+timeline[1]+' 条记录，包括 '+timeline[3]+' 次确认发布、'+timeline[4]+' 次修订、'+timeline[5]+' 次入库和 '+timeline[6]+' 段背景事件。分别记录观测期、确认发布时间、存档版本和获取时间。优先按确认发布时间排序，缺失时按存档版本排序。仅将与获取时间不同的发布时间计为确认发布，代理时间只标记为入库。缺失值保留原因，重复入库取最新记录，回放不使用截止日后的信息。'
  const pieces=value.split(' · ')
  if(pieces.length>1)return pieces.map(p=>localize(locale,p)).join(' · ')
  const month=value.match(/^([A-Z][a-z]{2}) (\d{4})$/)
  if(month && months.includes(month[1]))return month[2]+'年'+(months.indexOf(month[1])+1)+'月'
  if(value.includes(' pp'))return value.replace(' pp',' 个百分点')
  if(/^No other economy has a comparable observation for /.test(value))return '本次快照中没有其他经济体在该期提供可比数据。'
  if(value.endsWith(' from each series’ last observation'))return '各序列从最后一期往前 '+localize('zh',value.split(' ')[0])
  if(value.includes(' confirmed releases across all dates.'))return value.split(' ')[0]+' 条已确认发布记录。回放覆盖情况为'+localize('zh',value.split(' is ').at(-1)!.slice(0,-1))+'。'
  return text
}
// Localize display values only. Identifiers, request parameters and exports stay canonical.
function build(locale:Locale) {
  return <T,>(value:T):T extends string?string:T =>
    (typeof value==='string'?localize(locale,value):value) as T extends string?string:T
}
export const translate={zh:build('zh'),en:build('en')}
export const bilingual=(value:string)=>translate.zh(value)+' '+translate.en(value)
