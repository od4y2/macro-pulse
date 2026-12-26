import {metrics,series,type Card,type Metric,type Span} from './model.ts'
import {validYear} from './guideRoute.ts'
import {definitionGap, inferInterests, inferSubject, type SuggestedMetric} from './questionIntent.ts'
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
  Reference | {topic:'economies',peer:string,metric:Metric} | {topic:'labor',year?:string} | {topic:Preset|'recovery'} |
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
export {validYear}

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

type Parsed = Draft | {error:'future'|'denominator'|'scope'|'country'|'unsupported'|'rate'|'period'|'coverage'|'combined',clarify?:Common,missing?:Common & {subject:Subject},
  mismatch?:{label:[string,string],known:string[],period?:Period,alternative?:Draft}}
const countries:Record<string,string> = {
  美国:'USA',中国:'CHN',日本:'JPN',巴西:'BRA',德国:'DEU',英国:'GBR',
  印度:'IND',韩国:'KOR',墨西哥:'MEX',南非:'ZAF',
}

// The country directory defines coverage. Intl supplies names only, including
// places outside that directory, so an unserved second country cannot vanish.
const supported:Record<string,string>={US:'USA',CN:'CHN',JP:'JPN',BR:'BRA',DE:'DEU',GB:'GBR',IN:'IND',KR:'KOR',MX:'MEX',ZA:'ZAF'}
const regionCodes='AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ')
const places=new Map<string,string>()
for(const locale of ['zh-CN','en']){
  const names=new Intl.DisplayNames([locale],{type:'region',fallback:'none'})
  for(const code of regionCodes){
    const name=names.of(code)?.toUpperCase().replace(/\s/g,'')
    if(name)places.set(name,supported[code]??'')
  }
}
for(const [name,iso] of Object.entries(countries)){places.set(name,iso);places.set(iso,iso)}
for(const [name,iso] of Object.entries({美國:'USA',中國:'CHN',英国:'GBR',UK:'GBR',US:'USA',美国:'USA',大韩民国:'KOR',美利坚合众国:'USA',中华人民共和国:'CHN',
  'U.S.':'USA','U.K.':'GBR',UNITEDSTATESOFAMERICA:'USA',AMERICA:'USA',BRITAIN:'GBR',KOREA:'KOR',
  CHE:'',CAN:'',FRA:'',AUS:'',SGP:'',台湾:'',香港:'',澳门:'',澳洲:'',欧洲:'',欧盟:'',东南亚:'',北美:'',全球:'',世界各地:'',中美洲:'',中东:'',美洲:''}))places.set(name,iso)
const placePattern=new RegExp([...places.keys()].sort((a,b)=>b.length-a.length).map(name=>
  name.replace(/[.*+?^${()|[\]\\]/g,'\\$&')).join('|'),'gu')
const short:Record<string,string>={中:'中国',美:'美国',日:'日本',英:'英国',德:'德国',韩:'韩国',印:'印度'}
function identifyPlaces(text:string){
  const seen:string[]=[],unknown:string[]=[]
  const rest=text.replace(/(?:[中美日英德韩印]){2,}(?=两国|三国|双方|对比|比较|近|过去|失业|青年|通胀|实际|GDP|CPI|经济|物价|的|[0-9])/g,
    letters=>Array.from(letters,letter=>short[letter]).join(''))
    .replace(placePattern,(place,index,source)=>{
      // Never split a common word such as CONSUMER or INDUSTRY at a code.
      if(/^[A-Z]+$/.test(place)){
        const before=source.slice(0,index),after=source.slice(index+place.length)
        if((/[A-Z]$/.test(before)&&!/(?:GDP|CPI|VS|AND|OF|IN)$/.test(before)) ||
          (/^[A-Z]/.test(after)&&!/^(?:GDP|CPI|VS|AND|UNEMPLOYMENT|INFLATION|NOMINAL|REAL)/.test(after)))return place
      }
      const id=places.get(place)
      if(!seen.length&&!unknown.length&&id){
        const before=source.slice(0,index).replace(/请问|请|对比|比较|\d{4}年?/g,'')
        const candidate=/^([\p{Letter}]{2,12}?)(?:和|与|跟|及|、|VS|AND)$/u.exec(before)?.[1]
        if(candidate&&!/GDP|CPI|失业|通胀|利率|青年|税收/.test(candidate))unknown.push(candidate)
      }
      if(id)seen.push(id);else unknown.push(place)
      return ''
    })
  return {rest,seen,unknown}
}

// "年后" excludes the named year. "年以来" and both ends of a range include it.
// Leave unrecognised modifiers in the question for the topic checks below.
function readPeriod(q:string,asOf:number):{rest:string,period?:Period,recent?:boolean}|null {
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
    return {rest,recent:!completed,period:{from:String(last-length+1),...(completed?{through:String(last)}:{})}}
  }
  const pandemic=/(?:在|自)?(?:新冠)?(?:疫情(?:之后|以后|过后|后|以来)|疫后)/.exec(q)
  if(pandemic){
    if(/\d/.test(q))return null
    return {rest:q.replace(pandemic[0],''),period:{from:pandemic[0].endsWith('后')?'2021':'2020'}}
  }
  const range=/(?:在|从|自)?(\d{4})年?(?:至|到|[-–—~])(\d{4})年?(?:期间|之间)?/.exec(q)
  const since=/(?:在|从|自)?(\d{4})年?(之后|以后|后|以来|起|开始|至今|到现在|到目前为止)/.exec(q)
  const single=/在?(\d{4})(?:年度?|(?=$|[^\d年月日元块]))/.exec(q)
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
  if(/\d/.test(rest) || (!range&&!since&&/(?:至|到)$/.test(q.replace(/[?,。!]/g,''))) || !validYear(match[1]) || !validYear(from) ||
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

// Cross-country questions require an explicit measure. Do not infer a
// population, currency basis, interest rate or second measure by similarity.
const comparable:readonly [RegExp,Metric][]=[
  [/通货膨胀率?|通胀率?|CPI涨幅|CPI增速|CPI|物价涨幅/g,'cpi_inflation'],
  [/青年失业率/g,'youth_unemployment_rate'],
  [/(?:总体|整体)?失业率/g,'unemployment_rate'],
  [/(?:实际)?(?:GDP|国内生产总值|经济)(?:增速|增长率)/g,'gdp_real_growth'],
  [/上网率|互联网使用率/g,'internet_users_pct'],
  [/账户拥有率/g,'account_ownership_pct'],
  [/高等教育毛入学率/g,'tertiary_enrollment'],
  [/医疗卫生支出占GDP(?:的)?比重/g,'health_expenditure_pct_gdp'],
]
function twoEconomies(q:string,seen:string[],asOf:number):Parsed{
  const dated=readPeriod(q,asOf)
  if(!dated)return {error:'period'}
  if(dated.period && +(dated.period.through??dated.period.from)>asOf)return {error:'future'}
  for(const [pattern,metric] of comparable){
    const rest=dated.rest.replace(pattern,'')
    if(rest===dated.rest)continue
    // Leftover qualifiers (e.g. core, monthly, wages, an unlisted country)
    // make a generic comparison misleading. Only allow connective wording.
    if(rest.replace(/请问|请|比较|对比|相比|哪个国家|哪个|哪国|谁|两国|两地|经济体|分别|年度|每年|变化|差异|差距|相差|差|逐年|趋势|情况|如何|怎样|怎么样|多少|更|最|高|低|快|慢|看|与|和|跟|及|比|于|的|从|在|吗|呢|AND|VS|[、,。?!]/g,''))continue
    const period=dated.period?{from:dated.period.from,through:dated.period.through??String(asOf)}:undefined
    return {topic:'economies',country:seen[0],peer:seen[1],metric,...(period?{period}:{})}
  }
  return {error:'country'}
}

export function comparisonOffer(plan:Extract<Draft,{topic:'economies'}>,asOf:number){
  const {country,peer,metric,period}=plan
  const p=new URLSearchParams({page:'comparison',country,peer,metric})
  if(period){
    p.set('cmp_from',period.from)
    p.set('cmp_through',period.through??String(asOf))
  }else p.set('range','All')
  return {range:'All' as const,href:'?'+p}
}

// The overview includes full history for headline cards. Other cards may
// carry only a latest value, in which case coverage is unknown, not zero.
export function comparableYears(cards:(Card|undefined)[],range:Span,period:Period){
  const [first,second]=cards.map(card=>card?.latest?.frequency==='annual' && card.points.length?
    new Set(series(card,range).filter(p=>p.value!==null).map(p=>p.period)):null)
  if(!first || !second)return
  const common=new Set([...first].filter(date=>second.has(date)).map(date=>date.slice(0,4)))
  return [...common].filter(year=>year>=period.from && (!period.through||year<=period.through)).sort()
}

export function parseQuestion(text:string,asOf=new Date().getFullYear()):Parsed {
  let q = text.normalize('NFKC').replace(/\s/g,'').toUpperCase().replace(/COVID-?19|新冠(?:肺炎)?(?:疫情)?/g,'疫情').replaceAll('稅','税')
  if(/就业人口(?:比例|比重|比率|占比)|就业率|就业人口比|劳动(?:力)?参与率|劳参率|EMPLOYMENT-?TO-?POPULATION|LABOU?RFORCEPARTICIPATION/.test(q))return {error:'denominator'}
  if(/预测|明天|明年|未来|接下来|下个月|将来|会继续|还会不会|证明|导致|因果|政策效果|显著/.test(q))return {error:'scope'}
  if(/SOFR|国债利率|国债收益率|贷款|存款|目标|BIS|中点|LPR/.test(q))return {error:'rate'}
  const {rest,seen,unknown}=identifyPlaces(q)
  const country=seen[0]??''
  const detected=readPeriod(rest,asOf)
  const periodHint=detected?.period
  const hint=periodHint && detected?.recent?{...periodHint,through:String(asOf)}:periodHint
  const review=(label:[string,string],alternative?:Draft,error:'country'|'coverage'|'unsupported'|'future'|'period'='country'):Parsed=>
    ({error,mismatch:{label,known:seen,period:hint,alternative}})
  if(unknown.length){
    const names=unknown.join('、')
    const clean=detected?.rest.replace(/比较|对比|相比|差距|两国|与|和|及|跟|VS|AND|[、,]/g,'')
    const suggested=clean && seen.length===1 && !/名义|现价|城镇|调查|登记|核心|季度|月度/.test(clean)?
      suggest(clean,{country,period:hint}):undefined
    return review([names+' 暂未收录，请选择已收录的经济体。',names+' is not covered. Choose a covered economy.'],
      suggested && 'topic' in suggested && suggested.topic==='indicators'?suggested:undefined)
  }
  if(seen.length>2 || seen.length!==new Set(seen).size)return review(['请保留一个或两个不同的经济体。','Choose one or two distinct economies.'])
  q=rest
  const gap=definitionGap(q)
  if(gap)return review(gap,undefined,'unsupported')
  if(seen.length===2){
    if(/名义|现价|NOMINAL/.test(q)&&/GDP|国内生产总值/.test(q))
      return review(['未收录名义 GDP 指标，请核对两国的比较口径。','Nominal GDP is unavailable. Review the definition for both economies.'],undefined,'coverage')
    if(/城镇|调查|登记|农村|城乡/.test(q)&&/失业/.test(q))
      return review(['无法按所问分组比较失业率，请核对两国的比较口径。','This unemployment breakdown is unavailable for comparison.'],undefined,'coverage')
    const result=twoEconomies(rest,seen,asOf)
    if('topic' in result)return result
    if(result.error==='period')return review(['请核对起止年份和先后顺序。','Check the comparison years and their order.'],undefined,'period')
    if(result.error==='future')return review(['超出本批次的读取年份，请改选历史年份。','The dates exceed the batch year. Choose earlier years.'],undefined,'future')
    return review(/平均|累计|总体差/.test(q)?['可按年对照差距，请确认是否要逐年比较。','Specify whether to compare yearly differences.']:
      ['请为这两个经济体指定一个口径一致的年度指标。','Choose one comparable annual measure for these two economies.'])
  }
  if(/名义|现价|NOMINAL/.test(q)&&/GDP|国内生产总值|经济增长/.test(q)){
    const growth=/增速|增长|增幅|GROWTH/.test(q)
    return review([growth?'暂未收录名义 GDP 增速。实际增速扣除了价格变化。':'暂未收录名义 GDP。实际 GDP 使用不变价。',
      growth?'Nominal GDP growth is unavailable. Real growth adjusts for price changes.':'Nominal GDP is unavailable. Real GDP uses constant prices.'],
      detected?{topic:'indicators',country,period:hint,metrics:[growth?'gdp_real_growth':'gdp_real_level'],broad:false}:undefined,'coverage')
  }
  if(/城镇|调查|登记|农村|城乡/.test(q)&&/失业/.test(q))
    return review([(/城镇调查/.test(q)?'未收录城镇调查失业率。':'未收录该分组的失业率。')+'总体失业率覆盖的人群与所问口径不同。','This unemployment breakdown is unavailable. Headline unemployment covers a different population.'],
      detected?{topic:'indicators',country,period:hint,metrics:['unemployment_rate'],broad:false}:undefined,'coverage')
  if(country && /^(?:和|与|跟|及|、|VS|AND)[\p{Letter}]{2,10}(?:的|[0-9]|近|过去|失业率|CPI|GDP|通胀)/u.test(detected?.rest??q))
    return review(['另一个对象尚未确认，请核对国家名称。','The second subject is unclear. Check the economy names.'])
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
  let recent=false
  if(!labor){
    const dated=readPeriod(q,asOf)
    if(!dated)return {error:'period'}
    q=dated.rest
    period=dated.period
    recent=!!dated.recent
  }
  const natural=q
  q=q.replace(/[?,。!]/g,'')
  const context={country,...(period?{period}:{})}
  function recommendation():Parsed {
    const result=suggest(natural,context)
    // A public indicator window such as “近五年” must not expand when the
    // link is opened next year. Preserve the open-ended convention for pairs.
    if(recent && period && 'topic' in result && result.topic==='indicators')
      return {...result,period:{...period,through:String(asOf)}}
    return result
  }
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
  if(!labor && /青年|年轻|毕业|应届/.test(q))return recommendation()
  const other = q.replace(/不同经济体|不同国家|各国|跨国|互联网使用率|上网率|账户拥有率|通货膨胀|通胀|CPI|总体|整体|总失业率|全体|青年|年轻人|失业率?|实际|经济|GDP|增长|增速|放缓|减速|时|联邦基金有效利率|政策利率|利率|FEDFUNDS|请问|的|和|与|在|是|什么|如何|关系|关联|相关|否|同向|有关|吗|也|跟着|同步|变化|下降|上升|了吗|相比|怎样|有/g,'')
  if(topics.length>1 || (labor && other))return {error:'unsupported'}
  if(!topics.length || other)return recommendation()
  const topic=topics[0]
  if(topic==='financial_inclusion'){
    if(period)return {error:'unsupported'}
    return country ? {error:'country'} : {topic,country:''}
  }
  if(topic==='policy_rate' && country && country!=='USA')return {error:'rate'}
  return topic==='labor'?{topic,country,...(year?{year}:{})}:{topic,...context}
}
