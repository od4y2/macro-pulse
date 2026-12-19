import {metrics,type Metric} from './model.ts'
import {inferInterests, inferSubject, type SuggestedMetric} from './questionIntent.ts'
import {identifySubject, referenceWindow, type Reference, type Subject} from './researchSubjects.ts'

// Match the canonical PAIR_PRESETS without starting the default lab request.
export const pairs = {
  phillips: ['unemployment_rate','cpi_inflation'],
  okun: ['gdp_real_growth','unemployment_rate'],
  policy_rate: ['policy_rate','cpi_inflation'],
  financial_inclusion: ['internet_users_pct','account_ownership_pct'],
} as const satisfies Record<string, readonly [Metric,Metric]>
export type Preset = keyof typeof pairs
export type Topic = Preset | 'labor' | 'recovery' | 'indicators'
type Period = {from:string, through?:string}
type Common = {country:string, period?:Period}
export type Draft = Common & (
  Reference | {topic:'labor',year?:string} | {topic:Preset|'recovery'} |
  {topic:'comparison',x:Metric,y:Metric|'',changes?:boolean,annual?:boolean} |
  {topic:'indicators',metrics:SuggestedMetric[],broad:boolean,missingIncome?:boolean}
)
export type Plan = Record<string,string>

export function presetPlan(key:Preset, period?:Period):Plan {
  const [x,y] = pairs[key]
  return {
    mode:key==='financial_inclusion'?'cross_section':'time_series',
    x,y,tx:'level',ty:key==='okun'?'pp_change':'level',lag:'0',
    annual:key==='policy_rate'?'1':'',
    ...(period ? {start:period.from+'-01-01'} : {}),
    ...(period?.through ? {end:period.through+'-12-31'} : {}),
  }
}

export function studyHref(country:string, plan:Plan) {
  return '?'+new URLSearchParams({page:'research',country,opt_study:JSON.stringify(plan)})
}
export function comparisonPlan({x,y,period,changes,annual}:Extract<Draft,{topic:'comparison'}>):Plan{
  const {from,through}=period??{}
  const transform=changes?'pp_change':'level'
  return {mode:'time_series',x,y,tx:transform,ty:transform,lag:'0',annual:annual?'1':'',
    ...(from?{start:from+'-01-01'}:{}),...(through?{end:through+'-12-31'}:{})}
}
// Only an applied configuration is shareable. Restoring a guide URL always
// requires confirmation. No user text, sample rows or data versions in links.
export function comparisonHref(country:string,plan:Plan){
  return '?'+new URLSearchParams({page:'research',guide:'1',country,pair:plan.x+','+plan.y,
    ...(plan.start?{pairFrom:plan.start.slice(0,4)}:{}),...(plan.end?{pairTo:plan.end.slice(0,4)}:{}),
    ...(plan.tx==='pp_change'?{pairChanges:'1'}:{}),...(plan.annual==='1'?{pairMean:'1'}:{})})
}
export function comparisonRoute(params:URLSearchParams,countries:string[]):Extract<Draft,{topic:'comparison'}>|null{
  if(!params.has('pair') || params.get('page')!=='research' || params.get('guide')!=='1' ||
    ['page','guide','country','pair','pairFrom','pairTo','pairChanges','pairMean'].some(k=>params.getAll(k).length>1))return null
  const ids=params.get('pair')!.split(',')
  const [x,y]=ids
  const country=params.get('country')??''
  const from=params.get('pairFrom')??'',through=params.get('pairTo')??''
  const known=(id:string):id is Metric=>Object.hasOwn(metrics,id)
  if(!countries.includes(country)||ids.length!==2||!known(x)||!known(y)||x===y||
    (from&&!validYear(from))||(through&&!validYear(through))||(through&&from>through)||
    ['pairChanges','pairMean'].some(k=>params.has(k)&&params.get(k)!=='1'))return null
  return {topic:'comparison',country,x,y,...(from||through?{period:{from,...(through?{through}:{})}}:{}),
    ...(params.has('pairChanges')?{changes:true}:{}),...(params.has('pairMean')?{annual:true}:{})}
}
export function laborHref(country:string, year:string, confirmed:boolean) {
  return '?'+new URLSearchParams({page:'research', guide:'1', country,
    ...(confirmed ? {laborYear:year,laborMethod:'1'} : {topic:'labor',draftYear:year})})
}
export const validYear = (s:string)=>/^\d{4}$/.test(s) && +s>=1801 && +s<=2200

// A drawer restoration is always a draft. Never read readFilter's fallback
// economy as evidence that the person confirmed that specific country.
export function laborRoute(params:URLSearchParams, countries:string[]) {
  const applied = params.has('laborYear')
  const country = params.get('country')??''
  const year = params.get('draftYear')??params.get('laborYear')??'2023'
  const invalid = !countries.includes(country) || !validYear(year) ||
    ['guide','topic','country','draftYear','laborYear','laborMethod'].some(k=>params.getAll(k).length>1) ||
    (applied && params.has('draftYear')) ||
    (params.has('laborMethod') && params.get('laborMethod')!=='1')
  return {country,year,invalid,confirmed:applied && !invalid && params.get('guide')==='1' && params.get('page')==='research'}
}

type Parsed = Draft | {error:'denominator'|'scope'|'country'|'unsupported'|'rate'|'period'|'coverage'|'combined',clarify?:Common,missing?:Common & {subject:Subject}}
const countries:Record<string,string> = {
  美国:'USA',中国:'CHN',日本:'JPN',巴西:'BRA',德国:'DEU',英国:'GBR',
  印度:'IND',韩国:'KOR',墨西哥:'MEX',南非:'ZAF',
}

// "年后" excludes the named year. "年以来" and both ends of a range include it.
// Leave unrecognised modifiers in the question for the topic checks below.
function readPeriod(q:string,asOf:number):{rest:string,period?:Period}|null {
  const relative=/(今年|去年|前年)|(?:过去|最近|近|这)(\d{1,2}|[一二两三四五六七八九十几])年/.exec(q)
  if(relative){
    const rest=q.replace(relative[0],'')
    if(/\d|今年|去年|前年/.test(rest))return null
    if(relative[1]){
      const year=String(asOf-['今年','去年','前年'].indexOf(relative[1]))
      return {rest,period:{from:year,through:year}}
    }
    const n=relative[2].replace('两','二').replace('几','五')
    const length=Number(n)||'〇一二三四五六七八九十'.indexOf(n)
    if(length<=0)return null
    // "过去" uses complete calendar years. "最近" includes the snapshot year.
    const completed=relative[0].startsWith('过去')
    const last=asOf-Number(completed)
    return {rest,period:{from:String(last-length+1),...(completed?{through:String(last)}:{})}}
  }
  const pandemic=/(?:在|自)?(?:新冠)?(?:疫情(?:之后|以后|过后|后|以来)|疫后)/.exec(q)
  if(pandemic){
    if(/\d/.test(q))return null
    return {rest:q.replace(pandemic[0],''),period:{from:pandemic[0].endsWith('后')?'2021':'2020'}}
  }
  const range=/(?:在|从|自)?(\d{4})年?(?:至|到|[-–—~])(\d{4})年?(?:期间|之间)?/.exec(q)
  const since=/(?:在|从|自)?(\d{4})年?(之后|以后|后|以来|起|开始|至今|到现在|到目前为止)/.exec(q)
  const single=/在?(\d{4})年/.exec(q)
  const match=range??since??single
  if(!match){
    if(/\d/.test(q))return null
    if(/(?:回到|恢复到|比|达到)疫情前|从疫情中/.test(q))return {rest:q,period:{from:'2021'}}
    if(/疫情前/.test(q))return null
    return {rest:q}
  }
  const rest=q.replace(match[0],'')
  const after=match===since && match[2].endsWith('后')
  const from=String(+match[1]+Number(after))
  const through=range?.[2]??(match===single?from:undefined)
  if(/\d/.test(rest) || !validYear(match[1]) || !validYear(from) ||
    (through && (!validYear(through)||through<from)))return null
  return {rest,period:through?{from,through}:{from}}
}

function suggest(text:string,context:Common):Parsed {
  // Offer a draft, never run a study before explicit confirmation.
  if(/核心|环比|滞后|季度|月度|每月|按月|人均/.test(text))return {error:'unsupported'}
  if(/PPI|大宗商品|出厂价|生产者价格|批发价|商品零售价格指数|仅商品|只看商品|不含服务|剔除服务/.test(text))return {error:'coverage'}
  if(/工资|薪水|薪资|收入/.test(text)){
    if(/物价|涨价|通胀|CPI|生活成本|购买力/.test(text)){
      return {topic:'indicators',...context,metrics:['cpi_inflation'],broad:false,missingIncome:true}
    }
    return {error:'coverage'}
  }
  if(/房价|房租|股价|股票|股市|美股|黄金|汇率|油价|房贷|存银行|比特币|出生率/.test(text))return {error:'coverage'}
  const match=inferInterests(text)
  if(!match){
    const vague=/^(?:请问|我想知道)?(?:这个|那个|目前|现在|整体|大概|的)*(?:情况|状况|形势)?(?:怎么样|如何|好不好|怎样)?[?,。!]*$/.test(text)
    return vague?{error:'unsupported',clarify:context}:{error:'unsupported'}
  }
  if(match.kind==='recovery')return {topic:'recovery',...context}
  if(/同比/.test(text) && !match.metrics.includes('cpi_inflation'))return {error:'unsupported'}
  if(match.metrics.includes('policy_rate') && context.country && context.country!=='USA')return {error:'rate'}
  const relates=/关系|相关|关联|联系|有关|相干|联动|同向|反向|同步|同期|一起(?:涨|跌|变动|变化)|对比|比较|越(?!来).+越|影响|伴随|对应/.test(text)
  const joined=/(?:以及|与|和|跟(?!着)|、|时候|时.)/.test(text) && !/了吗|了没|好找吗|贵吗/.test(text)
  if(!match.broad && match.metrics.length<=2 && (relates || (joined && match.metrics.length===2))){
    const [x,y]=match.metrics
    return {topic:'comparison',...context,x,y:y??''}
  }
  return {topic:'indicators',...context,metrics:match.metrics,broad:match.broad}
}

export function parseQuestion(text:string,asOf=new Date().getFullYear()):Parsed {
  let q = text.normalize('NFKC').replace(/\s/g,'').toUpperCase().replace(/COVID-?19|新冠(?:肺炎)?(?:疫情)?/g,'疫情').replaceAll('稅','税')
  if(/就业人口(?:比例|比重|比率|占比)|就业率|就业人口比|劳动(?:力)?参与率|劳参率|EMPLOYMENT-?TO-?POPULATION|LABOU?RFORCEPARTICIPATION/.test(q))return {error:'denominator'}
  if(/预测|明天|明年|未来|接下来|下个月|将来|会继续|还会不会|证明|导致|因果|政策效果|显著/.test(q))return {error:'scope'}
  if(/SOFR|国债利率|国债收益率|贷款|存款|目标|BIS|中点|LPR/.test(q))return {error:'rate'}
  const matches = Object.entries(countries).filter(([name,iso])=>q.includes(name)||q.includes(iso))
  if(matches.length>1 || /加拿大|法国|意大利|西班牙|澳大利亚|澳洲|新加坡|俄罗斯|台湾|香港|欧洲|欧盟|东南亚|北美|全球|世界各地/.test(q))return {error:'country'}
  const [name,country] = matches[0]??['','']
  if(country)q=q.replace(name,'').replace(country,'')
  q=q.replace(/15(?:岁)?(?:至|到|[-–—~])24岁/g,'青年').replace(/\d+(?:元|块钱?)/g,'钱')
  const subject=identifySubject(q)??inferSubject(q)
  if(subject && !(subject==='wages' && /物价|涨价|通胀|CPI|生活成本|购买力/.test(q))){
    if(/各国|不同国家|跨国|不同经济体/.test(q))return {error:'country'}
    if(/关系|相关|有关|关联|同向|联动|影响/.test(q) || /税/.test(q) && /失业率|通胀|物价|利率|经济增长/.test(q))return {error:'combined'}
    const fiscal=q.replace(/4月?(?:至|到|[-–—~])(\d{1,2}月)/,'$1')
    const month=/(\d{1,2})月/.exec(fiscal)
    if(month && (+month[1]<1 || +month[1]>12))return {error:'period'}
    const dates=fiscal.replace(/\d{1,2}月/,'').replace(/财年/g,'年')
      .replace(/(?:跟|和|与|较|比|比起)去年(?:同期)?(?:相比)?|去年同期相比/g,'')
    const dated=readPeriod(dates,asOf)
    if(!dated)return {error:'period'}
    const context={country,subject,...(dated.period?{period:dated.period}:{})}
    if(['homes','rents','wages','energy','stocks','exchange','fiscal'].includes(subject)){
      return {error:'coverage',missing:context}
    }
    const latest=!dated.period || (dated.period.from===String(asOf) && dated.period.through===String(asOf))
    return {topic:'reference',...context,window:referenceWindow(q,latest),...(month?{month:+month[1]}:{})}
  }
  if(/国债/.test(q))return {error:'rate'}
  const labor = /青年|年轻人/.test(q) && /失业/.test(q) && /总体|整体|总失业|全体/.test(q)
  let year:string|undefined
  if(labor){
    const years = q.match(/\d{4}/g)??[]
    if(years.length) {
      year=years.at(-1)
      if(!year || !validYear(year) || years.length>2 || (years.length===2 && +years[0]+1!==+year))return {error:'unsupported'}
      q=q.replace(/\d{4}年?/g,'').replace(/至|到|–|-/,'')
    }
  }
  let period:Period|undefined
  if(!labor){
    const dated=readPeriod(q,asOf)
    if(!dated)return {error:'period'}
    q=dated.rest
    period=dated.period
  }
  const natural=q
  q=q.replace(/[?,。!]/g,'')
  const context={country,...(period?{period}:{})}
  const job=/失业/.test(q), prices=/通胀|通货膨胀|CPI/.test(q)
  const topics:(Preset|'labor')[] = []
  if(labor)topics.push('labor')
  if(job && prices)topics.push('phillips')
  if(job && /增长|GDP|增速/.test(q))topics.push('okun')
  if(prices && /利率|FEDFUNDS/.test(q))topics.push('policy_rate')
  if(/上网率|互联网使用率/.test(q) && /账户拥有率/.test(q) && /各国|不同国家|跨国|不同经济体/.test(q))topics.push('financial_inclusion')
  if(/各国|不同国家|跨国|不同经济体/.test(q) && !topics.includes('financial_inclusion'))return {error:'unsupported'}
  // The Phillips and Okun presets use headline unemployment. Preserve an
  // explicitly named population instead of substituting the preset's series.
  if(!labor && /青年|年轻|毕业|应届/.test(q))return suggest(natural,context)
  const other = q.replace(/不同经济体|不同国家|各国|跨国|互联网使用率|上网率|账户拥有率|通货膨胀|通胀|CPI|总体|整体|总失业率|全体|青年|年轻人|失业率?|实际|经济|GDP|增长|增速|放缓|减速|时|联邦基金有效利率|政策利率|利率|FEDFUNDS|请问|的|和|与|在|是|什么|如何|关系|关联|相关|否|同向|有关|吗|也|跟着|同步|变化|下降|上升|了吗|相比|怎样|有/g,'')
  if(topics.length>1 || (labor && other))return {error:'unsupported'}
  if(!topics.length || other)return suggest(natural,context)
  const topic=topics[0]
  if(topic==='financial_inclusion'){
    if(period)return {error:'unsupported'}
    return country ? {error:'country'} : {topic,country:''}
  }
  if(topic==='policy_rate' && country && country!=='USA')return {error:'rate'}
  return topic==='labor'?{topic,country,...(year?{year}:{})}:{topic,...context}
}
