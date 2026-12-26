// These are read-only checks on the original series, never annual study
// parameters. Keep the period in the guide while the source table is opened.
export type SourceLookup={country:string,metric:'gdp_real_level_usa'|'policy_rate_international',period?:string}

export function sourceLookup(text:string,country:string):SourceLookup|undefined{
  if(!country)return
  const terms=text.replace(/请问|查一下|查看|看看|查询|查|是多少|多少|最新|最近|当前|现在|的|在|[?。!,]/g,'')
  if(terms==='国际政策利率'||terms==='政策利率(国际)')return {country,metric:'policy_rate_international'}
  if(country!=='USA')return
  const quarter=/(?:第)?([1-4一二三四])季度?/.exec(terms)
  const year=/\d{4}年?/.exec(terms)
  if(!quarter&&!terms.includes('季度'))return
  const measure=terms.replace(year?.[0]??'','').replace(quarter?.[0]??'季度','')
  if(!/^(?:实际)?(?:GDP|国内生产总值)(?:水平值?)?$/.test(measure))return
  const number=quarter&&(Number(quarter[1])||'〇一二三四'.indexOf(quarter[1]))
  // The date convention for a quarterly observation is its first month.
  const period=year&&number?year[0].slice(0,4)+'-'+String(1+3*(number-1)).padStart(2,'0')+'-01':undefined
  return {country,metric:'gdp_real_level_usa',period}
}

export function measurement(text:string){
  const drop=/(?:去掉|剔除|排除|删去|删除|不含)(\d{4})年?/.exec(text)
  if(!drop&&!/百分点|每(?:提高|高|增加)?\d+(?:\.\d+)?%/.test(text))return
  const body=text.replace(drop?.[0]??'','')
  const unit=/(?<![\d.零一二两三四五六七八九十百千万])(?:1|一)个?百分点/.exec(body)
  const invalid=/[%％]|去掉|排除|剔除|删去|删除|不含/.test(body)||(/百分点/.test(body)&&!unit)
  return {text:body.replace(unit?.[0]??'',''),year:drop?.[1],invalid}
}

// Only the historical growth / change in headline unemployment question
// has this exact slope interpretation. Preserve all unknown qualifiers.
export function describesOkun(rest:string){
  const growth=/(?:实际)?(?:GDP|国内生产总值)(?:增速|增长率?)/
  const jobs=/(?:总体|整体)?失业率?/
  if(!growth.test(rest)||!jobs.test(rest))return false
  const unknown=rest.replace(growth,'').replace(jobs,'')
    .replace(/请问|平均|每年|年度|一年|每|提高|较高|增加|上升|更高|高|下降|降低|减少|相差|会|变化|变动|多少|个百分点|百分点|关系|相关|关联|对应|分别|如何|怎样|什么|成立|仍然|仍|还|是否|吗|呢|有|同年|的|在|和|与|后|时|是|[?,。!]/g,'')
  return !unknown
}
